"""Revision-v4.1 write, resource and immutable-input guards (Linux)."""
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
from contextlib import contextmanager
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
PB = PROJECT / 'revision/port/B41'
RUNTIME = ROOT / 'runs/.runtime'
VERSION = (ROOT / 'VERSION').read_text().strip()
NAME = 'Revision-v' + VERSION
DEFAULT_RESOURCES = dict(input_bytes=3_000_000_000,
                         address_space_bytes=15_000_000_000, timeout_seconds=1740)
POLICY = dict(threads_max=4, address_space_bytes=15_000_000_000,
              timeout_seconds=1740, no_network=True, no_automatic_install=True)
RUN_ROOTS = (ROOT / 'runs', PB)


def demand(ok, message):
    if not ok:
        raise ValueError(message)


def now():
    return datetime.now(timezone.utc).isoformat()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def unique(rows, key, label):
    result = {}
    for row in rows:
        k = key(row)
        demand(k not in result, 'duplicate ' + label + ': ' + str(k))
        result[k] = row
    return result


def check_write(path):
    raw = Path(path).absolute()
    # Refuse symlinks even when their current destination would be writable.
    for part in [raw, *raw.parents]:
        demand(not part.is_symlink(), 'symlink in output path')
    p = raw.resolve()
    allowed = (*RUN_ROOTS, ROOT / 'tests/.tmp')
    demand(any(p.is_relative_to(r) and p != r for r in allowed), 'protected output: ' + str(p))
    demand('.git' not in p.parts, 'git metadata is not a run target')
    return p


def new_output(path, sources=()):
    p = check_write(path)
    demand(not p.exists(), 'output already exists: ' + str(p))
    for src in sources:
        q = Path(src).resolve()
        demand(not (p == q or p.is_relative_to(q) or q.is_relative_to(p)), 'input/output overlap')
    return p


def atomic_json(path, value):
    p = check_write(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + '.writing')
    check_write(tmp)
    # Exclusive temporary file prevents stale-file and symlink replacement.
    with tmp.open('x') as f:
        json.dump(value, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)


def table(path, rows, fields=None, delimiter='\t'):
    p = check_write(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    rows = list(rows)
    fields = fields or list(dict.fromkeys(k for row in rows for k in row))
    with p.open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter=delimiter, lineterminator='\n')
        w.writeheader()
        for row in rows:
            w.writerow({k: json.dumps(v, separators=(',', ':')) if isinstance(v, (list, dict)) else v for k, v in row.items()})


def deadline_exceeded(signum, frame):
    """Raise through active subprocess/lock contexts so their cleanup runs."""
    raise TimeoutError('Pipeline invocation wall deadline exceeded')


def resource_settings(value=None):
    """Resolve explicit positive budgets without changing process limits."""
    value = {} if value is None else value
    demand(isinstance(value, dict) and not set(value) - DEFAULT_RESOURCES.keys(),
           'unknown resource settings; use input_bytes, address_space_bytes, timeout_seconds')
    result = dict(DEFAULT_RESOURCES, **value)
    for key, amount in result.items():
        maximum = 2**31 - 1 if key == 'timeout_seconds' else 2**63 - 1
        demand(type(amount) is int and 0 < amount <= maximum,
               'resource ' + key + ' must be a positive integer within the OS limit')
    return result


def capped_limit(requested, current):
    """Respect an inherited scheduler/container/parent limit."""
    return min(requested, current) if current != resource.RLIM_INFINITY else requested


def limits(threads=1, resources=None):
    demand(type(threads) is int and 1 <= threads <= 4, 'threads must be 1..4')
    settings = resource_settings(resources)
    POLICY.update({k: settings[k] for k in ('address_space_bytes', 'timeout_seconds')})
    for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
        os.environ[key] = '1'
    cap = POLICY['address_space_bytes']
    old = resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(resource.RLIMIT_AS, (capped_limit(cap, old[0]), old[1]))
    os.nice(max(0, 10 - os.getpriority(os.PRIO_PROCESS, 0)))
    signal.signal(signal.SIGALRM, deadline_exceeded)
    signal.alarm(POLICY['timeout_seconds'])
    return dict(requested=settings, effective_address_space_bytes=resource.getrlimit(resource.RLIMIT_AS)[0],
                threads_max=4, invocation_wall_seconds=settings['timeout_seconds'],
                child_cpu_seconds=settings['timeout_seconds'])


@contextmanager
def run_lock(out):
    """Cooperative lock inside the new run; held for the complete transaction."""
    import fcntl
    p = check_write(Path(out) / 'RUN.lock')
    with p.open('x') as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        f.write(str(os.getpid()) + '\n')
        f.flush()
        yield


class Bound:
    """Hash each input once, reject changed bytes/stat on every later access."""
    def __init__(self, manifest, maximum_bytes=3_000_000_000):
        demand(type(maximum_bytes) is int and maximum_bytes > 0, 'positive input budget required')
        self.manifest_path = Path(manifest).resolve()
        self.manifest = json.loads(self.manifest_path.read_text())
        self.entries = unique(self.manifest['files'], lambda e: str(self.resolve(e['path'])), 'manifest input')
        demand(all(type(e['size_bytes']) is int and e['size_bytes'] >= 0 for e in self.entries.values()),
               'manifest sizes must be nonnegative integers')
        demand(sum(e['size_bytes'] for e in self.entries.values()) <= maximum_bytes, 'input budget exceeded')
        self.opened, self.verified = set(), {}

    def resolve(self, path):
        p = Path(path)
        return (self.manifest_path.parent / p).resolve() if not p.is_absolute() else p.resolve()

    def path(self, path):
        p = self.resolve(path)
        demand(str(p) in self.entries, 'unbound source: ' + str(p))
        e = self.entries[str(p)]
        stat = p.stat()
        signature = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
        if str(p) not in self.verified:
            demand(stat.st_size == e['size_bytes'] and sha(p) == e['sha256'], 'source hash/size mismatch: ' + str(p))
            self.verified[str(p)] = signature
        demand(signature == self.verified[str(p)], 'source changed during run: ' + str(p))
        self.opened.add(str(p))
        return p

    def js(self, path):
        return json.loads(self.path(path).read_text())

    def rows(self, path):
        p = self.path(path)
        with p.open() as f:
            return list(csv.DictReader(f, delimiter=',' if p.suffix == '.csv' else '\t'))

    def verify_all(self):
        for p in self.entries:
            self.path(p)
        return dict(status='PASS', files=len(self.verified), manifest_sha256=sha(self.manifest_path))
