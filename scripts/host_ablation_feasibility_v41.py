"""PORT-A3: read-only census of retained host decisions; never rescore calls.

Run only against a pre-existing A3 method lock. All writes stay in its new
results directory. This module imports no pipeline or classifier driver.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time

from legacy_adapter import arm as canonical_arm


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def snapshot(path):
    s = path.stat()
    return dict(bytes=s.st_size, mtime_ns=s.st_mtime_ns, inode=s.st_ino)


def rows(path):
    with Path(path).open(newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def dump(path, obj):
    with path.open('x') as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write('\n')


def table(path, data):
    require(bool(data), 'Empty output table: ' + str(path))
    with path.open('x', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), delimiter='\t')
        w.writeheader()
        w.writerows(data)


class Reader:
    """Hash the bytes actually parsed and check file metadata before/after."""
    def __init__(self, root):
        self.root, self.files = root, {}

    def lines(self, path):
        before, h = snapshot(path), hashlib.sha256()
        with path.open('rb') as f:
            for number, line in enumerate(f, 1):
                h.update(line)
                yield number, line
        require(snapshot(path) == before, 'Source changed during read: ' + str(path))
        self.files[str(path.relative_to(self.root))] = dict(
            **before, sha256=h.hexdigest(), read_mode='full_content')


def primary_record(line):
    """Return a primary record, rejecting lengths lost to hard clipping."""
    if line.startswith(b'@'):
        return None
    f = line.rstrip(b'\r\n').split(b'\t', 11)
    require(len(f) >= 11, 'Malformed SAM row')
    flag = int(f[1])
    if flag & 2304:
        return None
    require(f[9] != b'*' and b'H' not in f[5], 'Primary SAM sequence incomplete')
    require(bool(flag & 4) == (f[2] == b'*'), 'Unexpected FLAG/RNAME combination')
    return f[0], flag, len(f[9]), f[2], f[4], f[5]


def sam_partition(path, reader, previous=None):
    # Positive length = retained/unmapped; negative = mapped/removed.
    data, witnesses, witness_kinds = {}, [], set()
    h = {'mapped': hashlib.sha256(), 'unmapped': hashlib.sha256()}
    stat = dict(primary_reads=0, input_bases=0, input_ge200=0,
                mapped_reads=0, mapped_bases=0, mapped_ge200=0,
                unmapped_reads=0, unmapped_bases=0, unmapped_ge200=0,
                nonprimary_records=0)
    for line_number, line in reader.lines(path):
        r = primary_record(line)
        if r is None:
            if not line.startswith(b'@'):
                stat['nonprimary_records'] += 1
            continue
        rid, flag, length, ref, mapq, cigar = r
        require(rid not in data, 'Duplicate primary SAM Read-ID')
        if previous is not None:
            require(previous.get(rid) == length, 'BWA input not minimap2-unmapped or length drift')
        unmapped = bool(flag & 4)
        data[rid] = length if unmapped else -length
        kind = 'unmapped' if unmapped else 'mapped'
        stat['primary_reads'] += 1
        stat['input_bases'] += length
        stat['input_ge200'] += int(length >= 200)
        stat[kind + '_reads'] += 1
        stat[kind + '_bases'] += length
        stat[kind + '_ge200'] += int(length >= 200)
        h[kind].update(rid + b'\t' + str(length).encode() + b'\n')
        witness_kind = kind + ('_ge200' if length >= 200 else '_lt200')
        if witness_kind not in witness_kinds:
            witness_kinds.add(witness_kind)
            witnesses.append(dict(source=str(path.relative_to(reader.root)), line=line_number,
                                  read_id=rid.decode(), flag=flag, reference=ref.decode(),
                                  mapq=int(mapq), cigar=cigar.decode(), length=length,
                                  witness_kind=witness_kind))
    for kind in h:
        stat[kind + '_ordered_id_length_sha256'] = h[kind].hexdigest()
    return data, stat, witnesses


def classification_ids(path, reader, allowed, kraken):
    seen, lines = set(), 0
    for _, line in reader.lines(path):
        f = line.rstrip(b'\r\n').split(b'\t', 4 if kraken else 1)
        require(len(f) >= (5 if kraken else 2), 'Malformed classification row')
        rid = f[1] if kraken else f[0]
        require(rid in allowed, 'Classifier contains an unexpected/host-removed Read-ID')
        if kraken:
            require(rid not in seen and int(f[3]) == allowed[rid], 'Kraken ID/length mismatch')
        seen.add(rid)
        lines += 1
    if kraken:
        require(seen == allowed.keys(), 'Kraken assignment coverage differs from eligible pool')
    return dict(rows=lines, unique_read_ids=len(seen), host_removed_ids=0)


def verify_library(root, meta, reader, expected_stages):
    lib = meta['library_id']
    source = root / 'revision/wp4/s07k_v4/tdpcs' / lib
    conf = json.loads((source / 'resolved_config.json').read_text())
    require(canonical_arm(conf['arm']) == 'tdpcs' and conf['host_policy'] == 'minimap2_then_bwa', 'Source policy drift')
    require(conf['min_length'] == 200 and conf['length_policy'] == 'fixed' and conf['blast_policy'] == 'all', 'Search policy drift')
    commands = {r['stage']: r['argv'] for r in map(json.loads, (source / 'commands.jsonl').read_text().splitlines())}
    for stage, input_name in [('minimap2', 'pre_host.fastq'), ('bwa', 'minimap_unmapped.fastq'), ('kraken2', 'eligible.fa')]:
        require(commands[stage][-1] == str(source / input_name), 'Recorded command input drift: ' + stage)
    require(conf['host_reference'] in commands['minimap2'] and conf['host_reference'] in commands['bwa'], 'Host assembly drift')
    require(commands['blastn'][commands['blastn'].index('-query')+1] == str(source/'blast_query.fa'), 'Recorded BLAST input drift')
    mm, ms, mw = sam_partition(source / 'minimap.sam', reader)
    bwa, bs, bw = sam_partition(source / 'bwa.sam', reader, mm)
    require(bs['primary_reads'] == ms['unmapped_reads'], 'Incomplete BWA input partition')
    final = {r: n for r, n in bwa.items() if n > 0}
    eligible = {r: n for r, n in final.items() if n >= 200}
    short = {r: n for r, n in final.items() if 100 <= n < 200}
    want = expected_stages[lib]
    for stage, count, bases in [('pre_host_qc', ms['primary_reads'], ms['input_bases']),
                                ('post_minimap', ms['unmapped_reads'], ms['unmapped_bases']),
                                ('post_bwa', len(final), sum(final.values())),
                                ('eligible', len(eligible), sum(eligible.values()))]:
        require((count, bases) == want[stage], 'S10 census mismatch: ' + lib + '/' + stage)
    require(len(final) == int(meta['post_host_pre_length']) and len(eligible) == int(meta['eligible_ge200']), 'S09 exposure mismatch')
    manifest = {}
    for number, line in reader.lines(source / 'read_manifest.csv'):
        if number == 1:
            require(line.rstrip(b'\r\n') == b'read_id,read_length,eligible', 'Unexpected manifest schema')
            continue
        rid, length, keep = line.rstrip(b'\r\n').split(b',')
        require(rid not in manifest and int(keep) == int(int(length) >= 200), 'Invalid manifest ID/eligibility')
        manifest[rid] = int(length)
    require(manifest == final, 'Final manifest not equal to BWA-unmapped pool')
    query = set()
    for number, line in reader.lines(source / 'blast_query_ids.csv'):
        if number == 1:
            require(line.startswith(b'read_id,blast_queried,'), 'Query schema drift')
            continue
        rid, queried, reason = line.rstrip(b'\r\n').split(b',')
        require(queried == b'1' and rid not in query, 'Invalid query entry')
        query.add(rid)
    require(query == eligible.keys(), 'BLAST query IDs differ from own eligible pool')
    coverage = []
    specifications = [('primary_kraken2', source / 'kraken.tsv', eligible, True),
                      ('primary_blastn', source / 'blast.tsv', eligible, False)]
    shortdir = root / 'revision/wp8/short_100_199_s15/evidence' / lib
    extraction = json.loads((shortdir / 'EXTRACTION.json').read_text())
    require(Path(extraction['source_fastq']) == source / 'bwa_unmapped.fastq', 'Short evidence source drift')
    require(not json.loads((shortdir / 'SEARCH_SETTINGS.json').read_text())['new_host_pass'], 'Unexpected short host pass')
    specifications.extend([('short_kraken2', shortdir / 'kraken.tsv', short, True),
                           ('short_blastn', shortdir / 'blast.tsv', short, False)])
    native = root / 'revision/wp4/s07k_v4/epi2me/native' / lib
    params = json.loads((native / 'params.json').read_text())
    require(Path(params['fastq']) == root / 'revision/wp4/s07k_v4/eligible' / lib / (lib + '.fastq'), 'EPI2ME input path drift')
    specifications.append(('epi2me_raw_assignments', native / 'reads_assignments' / (lib + '_lineages.kraken2.assignments.tsv'), eligible, True))
    for label, path, allowed, is_kraken in specifications:
        coverage.append(dict(library_id=lib, evidence=label, source=str(path.relative_to(root)),
                             **classification_ids(path, reader, allowed, is_kraken)))
    # Check hashes recorded by the historical report receipt for the parsed files.
    receipt = json.loads((root / 'revision/wp4/s07k_v4/reports' / lib / 'RECEIPT.json').read_text())
    for name in ['read_manifest.csv', 'kraken.tsv', 'blast.tsv', 'blast_query_ids.csv']:
        actual = reader.files[str((source / name).relative_to(root))]['sha256']
        require(actual == receipt['files'][name], 'Historical receipt hash mismatch: ' + lib + '/' + name)
    record = dict(library_id=lib, donor_id=meta['donor_id'], flowcell_id=meta['flowcell_id'],
                  bucket=meta['bucket'], is_control=meta['is_control'], paired_control=meta['paired_control'],
                  qc_pool_reads=ms['primary_reads'], qc_pool_ge200=ms['input_ge200'],
                  minimap_removed_reads=ms['mapped_reads'], minimap_removed_ge200=ms['mapped_ge200'],
                  minimap_only_reads=ms['unmapped_reads'], minimap_only_ge200=ms['unmapped_ge200'],
                  additional_bwa_removed_reads=bs['mapped_reads'], additional_bwa_removed_ge200=bs['mapped_ge200'],
                  baseline_reads=len(final), baseline_ge200=len(eligible),
                  no_host_added_reads=ms['primary_reads']-len(final),
                  no_host_added_ge200=ms['input_ge200']-len(eligible),
                  minimap_removed_bases=ms['mapped_bases'], additional_bwa_removed_bases=bs['mapped_bases'],
                  no_host_added_ge200_query_bases=sum(-n for n in mm.values() if n <= -200) + sum(-n for n in bwa.values() if n <= -200),
                  minimap_only_added_ge200_query_bases=sum(-n for n in bwa.values() if n <= -200),
                  missing_h10_microbial_assignments=bs['mapped_ge200'],
                  missing_h00_microbial_assignments=ms['mapped_ge200']+bs['mapped_ge200'],
                  primary_nonprimary_records=ms['nonprimary_records'], bwa_nonprimary_records=bs['nonprimary_records'],
                  id_partition_gate='PASS', source_receipt_gate='PASS')
    partitions = [dict(library_id=lib, pass_name='minimap2', **ms), dict(library_id=lib, pass_name='additional_bwa_after_minimap2', **bs)]
    witnesses = [dict(library_id=lib, **w) for w in mw + bw]
    return record, partitions, witnesses, coverage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', required=True, type=Path)
    args = parser.parse_args()
    root = args.project_root.resolve(strict=True)
    a3 = root / 'revision/port/A3'
    require(not any(p.is_symlink() for p in [a3, *a3.parents]), 'Symlinked A3 output path')
    lockpath = a3 / 'A3_METHOD_LOCK.json'
    lock = json.loads(lockpath.read_text())
    require(sha(lockpath) == (a3 / 'A3_METHOD_LOCK.sha256').read_text().split()[0], 'Method lock hash drift')
    require(lock['scope'] == 'descriptive_saved_read_census_only', 'Wrong analysis lock')
    require(sha(__file__) == lock['audit_code_sha256'], 'Audit code differs from lock')
    before = json.loads((a3 / 'inputs/SOURCE_METADATA_BEFORE.json').read_text())
    for name, info in before.items():
        require(snapshot(root / name) == info['stat'], 'Source changed since lock: ' + name)
        if 'sha256' in info:
            require(sha(root / name) == info['sha256'], 'Locked source hash drift: ' + name)
    output = a3 / 'results'
    output.mkdir(exist_ok=False)
    # Hard resource bounds apply to this process and all work is single-threaded.
    resource.setrlimit(resource.RLIMIT_AS, (12 * 1024**3, 12 * 1024**3))
    signal.alarm(1500)
    start = time.monotonic()
    reader = Reader(root)
    metadata = rows(root / 'revision/wp5/controls_s09/LIBRARY_DENOMINATORS.tsv')
    require(len(metadata) == 48 and len({r['library_id'] for r in metadata}) == 48, 'Unexpected library census')
    stages = {}
    for r in rows(root / 'revision/wp5/depth_host_qc_s10/STAGE_QC.tsv'):
        stages.setdefault(r['library_id'], {})[r['stage']] = (int(r['reads']), int(r['bases']))
    records, partitions, witnesses, coverage = [], [], [], []
    for meta in metadata:
        r, p, w, c = verify_library(root, meta, reader, stages)
        records.append(r); partitions.extend(p); witnesses.extend(w); coverage.extend(c)
        print(json.dumps(dict(library=meta['library_id'], gate='PASS', seconds=round(time.monotonic()-start, 3))), flush=True)
    after = {}
    for name, info in before.items():
        current = snapshot(root / name)
        require(current == info['stat'], 'Source changed since lock: ' + name)
        after[name] = dict(stat=current)
        if 'sha256' in info:
            digest = sha(root / name)
            require(digest == info['sha256'], 'Locked source changed: ' + name)
            after[name]['sha256'] = digest
    table(output / 'PER_LIBRARY_HOST_ACCOUNTING.tsv', records)
    table(output / 'SAM_PARTITIONS.tsv', partitions)
    table(output / 'READ_WITNESSES.tsv', witnesses)
    table(output / 'CLASSIFICATION_COVERAGE.tsv', coverage)
    dump(output / 'PARSED_SOURCE_HASHES.json', reader.files)
    dump(output / 'SOURCE_METADATA_AFTER.json', after)
    numeric = [k for k, v in records[0].items() if isinstance(v, int)]
    strata = []
    for bucket in ['all', 'c0', 'c1', 'c2', 'c3', 'c4', 'c5']:
        subset = [r for r in records if bucket == 'all' or r['bucket'] == bucket]
        strata.append(dict(population=bucket, libraries=len(subset), **{k: sum(r[k] for r in subset) for k in numeric}))
    table(output / 'STRATUM_HOST_ACCOUNTING.tsv', strata)
    elapsed = time.monotonic()-start
    signal.alarm(0)
    dump(output / 'AUDIT_RESULT.json', dict(status='PASS', method_lock_sha256=sha(lockpath),
         libraries=len(records), classification_files=len(coverage), census_only=True,
         new_classifications=0, new_host_passes=0, fits=0, outer_accuracy_evaluations=0,
         source_stat_checks='PASS', locked_source_hash_checks='PASS',
         historical_receipt_checks='PASS', seconds=elapsed,
         cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime,
         peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
         threads=1, nice=os.getpriority(os.PRIO_PROCESS, 0), address_space_limit_bytes=12*1024**3))
    print(json.dumps(dict(status='PASS', seconds=elapsed)), flush=True)


if __name__ == '__main__':
    main()
