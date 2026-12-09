"""Lossless supplement packaging; no analysis, fitting or document conversion.

Sources and archive member names are explicit. Verification checks the declared
delivery set as well as hashes, so a valid but incomplete ZIP cannot pass.
"""
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def safe_member(name):
    p = PurePosixPath(name)
    if not name or p.is_absolute() or '..' in p.parts or '\\' in name:
        raise ValueError(f'Unsafe archive member: {name}')
    return name


def file_schema(path):
    """Literal headers/keys and counts only; never infer units or missing values."""
    path = Path(path)
    if path.suffix in ('.csv', '.tsv'):
        with path.open(newline='') as stream:
            rr = csv.reader(stream, delimiter='\t' if path.suffix == '.tsv' else ',')
            headers = next(rr)
            records = 0
            for records, row in enumerate(rr, 1):
                if len(row) != len(headers):
                    raise ValueError(f'Ragged source {path}, data record {records}')
        return dict(format=path.suffix[1:], headers_in_source_order=headers,
                    rows=records, columns=len(headers))
    if path.suffix == '.json':
        value = json.loads(path.read_text())
        keys = set()

        def walk(v, prefix='$'):
            if isinstance(v, dict):
                for key, child in v.items():
                    location = prefix + '.' + key
                    keys.add(location)
                    walk(child, location)
            elif isinstance(v, list):
                for child in v:
                    walk(child, prefix + '[]')

        walk(value)
        return dict(format='json', top_level=type(value).__name__,
                    top_level_records=len(value) if isinstance(value, list) else None,
                    field_paths=sorted(keys))
    return dict(format=path.suffix.lstrip('.'), semantics='Source documentation')


def make_archive(directory, target):
    """No-clobber deterministic archive and exhaustive internal hash manifest."""
    directory, target = Path(directory), Path(target)
    if target.exists() or (directory / 'MANIFEST.sha256').exists():
        raise FileExistsError(target)
    members = sorted(p for p in directory.rglob('*') if p.is_file())
    if target.is_relative_to(directory) and target in members:
        raise ValueError('Archive cannot contain itself')
    manifest = directory / 'MANIFEST.sha256'
    with manifest.open('x') as stream:
        for path in members:
            stream.write(sha256(path) + '  ' + path.relative_to(directory).as_posix() + '\n')
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(members + [manifest]):
            name = safe_member(path.relative_to(directory).as_posix())
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 6, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            with path.open('rb') as src, archive.open(info, 'w', force_zip64=True) as dst:
                for chunk in iter(lambda: src.read(1024 * 1024), b''):
                    dst.write(chunk)


def verify_delivery(archive_path, required_sources):
    """required_sources maps actual archive members to immutable source paths."""
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate archive members')
        for name in names:
            safe_member(name)
        manifest = {}
        for line in archive.read('MANIFEST.sha256').decode().splitlines():
            expected, name = line.split('  ', 1)
            if name in manifest:
                raise ValueError('Duplicate manifest member')
            manifest[name] = expected
        if set(names) != set(manifest) | {'MANIFEST.sha256'}:
            raise ValueError('Manifest membership differs from archive')
        missing = set(required_sources) - set(names)
        if missing:
            raise ValueError(f'Declared attachments missing: {sorted(missing)}')
        checks = []
        for name, expected in manifest.items():
            h = hashlib.sha256()
            with archive.open(name) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(chunk)
            if h.hexdigest() != expected:
                raise ValueError(f'Manifest hash mismatch: {name}')
            if name in required_sources:
                if sha256(required_sources[name]) != expected:
                    raise ValueError(f'Source hash mismatch: {name}')
                checks.append(dict(member=name, sha256=expected, status='PASS'))
        return dict(status='PASS', archive_members=len(names),
                    declared_sources_checked=len(checks), sources=checks)
