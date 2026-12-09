#!/usr/bin/env python3
"""Check the pinned Python/R environment without installing or changing it."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tools', action='store_true', help='also require the external acquisition executables')
    args = parser.parse_args()
    expected_python = (ROOT / '.python-version').read_text().strip()
    issues = []
    result = dict(python=platform.python_version(), platform=platform.platform(), packages={})
    if result['python'] != expected_python:
        issues.append('tested Python version is ' + expected_python)
    for line in (ROOT / 'requirements.txt').read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        name, expected = line.split('==')
        try:
            observed = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            observed = None
        result['packages'][name] = observed
        if observed != expected:
            issues.append(f'{name}: expected {expected}, found {observed}')
    expression = '''
      lock <- jsonlite::fromJSON("renv.lock", simplifyVector=FALSE)
      versions <- lapply(names(lock$Packages), function(p)
        tryCatch(utils::packageDescription(p)$Version, error=function(e) NA_character_))
      names(versions) <- names(lock$Packages)
      cat(jsonlite::toJSON(list(R=as.character(getRversion()), packages=versions,
          BLAS=unname(extSoftVersion()[["BLAS"]]), LAPACK=La_version(),
          locale=Sys.getlocale()), auto_unbox=TRUE))
    '''
    try:
        process = subprocess.run(['Rscript', '--vanilla', '-e', expression], cwd=ROOT,
                                 capture_output=True, text=True, timeout=30, check=True)
        result['statistical_runtime'] = runtime = json.loads(process.stdout)
        lock = json.loads((ROOT / 'renv.lock').read_text())
        if runtime['R'] != lock['R']['Version']:
            issues.append('R version differs from renv.lock')
        for name, record in lock['Packages'].items():
            if runtime['packages'].get(name) != record['Version']:
                issues.append(f'R package {name}: expected {record["Version"]}')
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        issues.append('R environment check failed: ' + str(exc))
    if args.tools:
        result['tools'] = {}
        for name in ('minimap2', 'bwa', 'samtools', 'kraken2', 'kraken2-build', 'blastn', 'makeblastdb'):
            path = shutil.which(name)
            result['tools'][name] = path
            if path is None:
                issues.append('missing executable: ' + name)
    result.update(status='PASS' if not issues else 'ENVIRONMENT_MISMATCH', issues=issues)
    print(json.dumps(result, indent=2))
    return bool(issues)


if __name__ == '__main__':
    sys.exit(main())
