"""Bounded local argv execution and per-stage Linux resource accounting."""
from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import tempfile
import time
from guard_v4 import check_write, demand, POLICY, RUNTIME, capped_limit


@contextmanager
def admission(argv, outdir, stage):
    """Cooperative checkout lock keyed by physical reference components."""
    import fcntl
    from guard_v4 import identity
    if stage not in ('kraken2', 'blastn'):
        yield
        return
    flag = '--db' if stage == 'kraken2' else '-db'
    db = Path(argv[argv.index(flag)+1]).resolve()
    if stage == 'kraken2':
        components = [db/n for n in ('hash.k2d','opts.k2d','taxo.k2d')]
    else:
        from compatibility import blast_components
        components = sorted(blast_components(db))
    physical = sorted({(p.stat().st_dev, p.stat().st_ino) for p in components})
    # Lock each physical component: aliases and overlapping DBs cannot evade admission.
    from contextlib import ExitStack
    with ExitStack() as stack:
        for dev, ino in physical:
            path = check_write(RUNTIME/'admission'/(identity([dev,ino])+'.lock'))
            path.parent.mkdir(parents=True, exist_ok=True)
            f = stack.enter_context(path.open('a+'))
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError('physical reference busy in another process using this checkout') from exc
        with check_write(Path(outdir)/'admission.jsonl').open('a') as f:
            f.write(json.dumps(dict(stage=stage,physical_components=physical,threads_max=4,memory_limit=POLICY['address_space_bytes']))+'\n')
        yield


def append(outdir, row):
    with check_write(Path(outdir) / 'timing.jsonl').open('a') as f:
        f.write(json.dumps(row, allow_nan=False) + '\n')


def run_measured(argv, outdir, stage, stdout=None, *, cwd=None, env=None):
    argv = list(map(str, argv))
    outdir = check_write(Path(outdir) / 'resource').parent
    demand('/' not in stage and stage not in ('.', '..'), 'invalid stage')
    threads = 1
    for flag in ('-t', '--threads', '-num_threads'):
        if flag in argv:
            threads = int(argv[argv.index(flag) + 1])
    demand(1 <= threads <= 4, 'thread budget exceeded')
    # R rejects TMPDIR containing spaces even when all argv paths are quoted.
    # Use a private checkout temporary directory; outputs may still contain spaces.
    # Guard the complete path before mkdir and again before child allocation.
    temp_root = check_write(RUNTIME/'runtime_tmp')
    demand(not any(c.isspace() for c in str(temp_root)),
           'R temporary path contains whitespace; place the checkout in a path without spaces')
    temp_root.mkdir(parents=True, exist_ok=True)
    # Own the directory before any later guard/log/setup operation can fail.
    with tempfile.TemporaryDirectory(dir=check_write(temp_root), prefix='child_') as temp_name:
        temp_path = check_write(temp_name)
        child_env = dict(os.environ, **(env or {}))
        child_env.update(TMPDIR=str(temp_path), TMP=str(temp_path), TEMP=str(temp_path))
        for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
            child_env[k] = '1'
        with check_write(outdir / 'commands.jsonl').open('a') as f:
            f.write(json.dumps(dict(stage=stage, argv=argv)) + '\n')
        start = time.monotonic()
        usage = None
        exit_code = None
        target_path = check_write(stdout or outdir / (stage + '.stdout.txt'))
        def child_setup():
            for kind, requested in ((resource.RLIMIT_AS, POLICY['address_space_bytes']),
                                    (resource.RLIMIT_CPU, POLICY['timeout_seconds'])):
                cap = capped_limit(requested, resource.getrlimit(kind)[0])
                resource.setrlimit(kind, (cap, cap))
        try:
            with admission(argv, outdir, stage), target_path.open('x+') as target, check_write(outdir / (stage + '.stderr.txt')).open('x') as err:
                proc = subprocess.Popen(argv, stdout=target, stderr=err, cwd=cwd or outdir,
                                        env=child_env, start_new_session=True, preexec_fn=child_setup)
                try:
                    while True:
                        pid, status, usage = os.wait4(proc.pid, os.WNOHANG)
                        if pid:
                            break
                        demand(time.monotonic() - start < POLICY['timeout_seconds'], 'child timeout')
                        time.sleep(.02)
                    proc.returncode = exit_code = os.waitstatus_to_exitcode(status)
                    # Terminate any surviving grandchildren before releasing the run lock.
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    if exit_code:
                        raise subprocess.CalledProcessError(exit_code, argv)
                    target.seek(0)
                    return target.read() if stdout is None else None
                except BaseException:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    if proc.returncode is None:
                        _, status, usage = os.wait4(proc.pid, 0)
                        proc.returncode = exit_code = os.waitstatus_to_exitcode(status)
                    raise
        finally:
            append(outdir, dict(stage=stage, kind='subprocess', wall_seconds=time.monotonic()-start,
                               cpu_user_seconds=usage.ru_utime if usage else None,
                               cpu_system_seconds=usage.ru_stime if usage else None,
                               max_rss_kib=usage.ru_maxrss if usage else None, threads=threads, exit_code=exit_code,
                               rss_scope='Linux wait4 child/subtree peak; not additive'))


@contextmanager
def measure_python(outdir, stage, threads=1, children=False):
    start = time.monotonic()
    a = resource.getrusage(resource.RUSAGE_SELF)
    ok = False
    try:
        yield
        ok = True
    finally:
        b = resource.getrusage(resource.RUSAGE_SELF)
        append(outdir, dict(stage=stage, kind='python', wall_seconds=time.monotonic()-start,
                           cpu_user_seconds=b.ru_utime-a.ru_utime, cpu_system_seconds=b.ru_stime-a.ru_stime,
                           max_rss_kib=b.ru_maxrss, threads=threads, success=ok,
                           rss_scope='parent lifetime high-water; may precede this step'))
