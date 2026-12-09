#!/usr/bin/env python3
"""Run the supported v4 suite from any CWD; persist exact method/suite counts."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import unittest
from guard_v4 import ROOT, atomic_json, limits


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--result',required=True)
    args=p.parse_args()
    limits(1)
    (ROOT/'tests/.tmp').mkdir(exist_ok=True)
    os.environ.update(TMPDIR=str(ROOT/'tests/.tmp'),TMP=str(ROOT/'tests/.tmp'),TEMP=str(ROOT/'tests/.tmp'),PYTHONDONTWRITEBYTECODE='1')
    started=time.monotonic()
    suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'),pattern='test_*.py')
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    failed=len(result.failures)+len(result.errors)
    atomic_json(args.result,dict(passed=result.testsRun-failed-len(result.skipped),failed=failed,skipped=len(result.skipped),
                tests_run=result.testsRun,seconds=time.monotonic()-started,
                counting='one Python unittest method = one test; four methods each execute an R suite; internal R assertions and 43 P2 fixtures are additional, not inflated into test count',
                failures=[name.id() for name,_ in result.failures+result.errors]))
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':
    sys.exit(main())
