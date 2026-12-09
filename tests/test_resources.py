"""Exercise configurable budgets through the CLI and real child processes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from guard_v4 import ROOT
from fixture_v4 import build, js


class ResourceBudgets(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=ROOT / 'tests/.tmp')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.config = build(self.root)

    def cli(self, config, *args):
        js(self.root / 'config.json', config)
        return subprocess.run([sys.executable, '-B', ROOT / 'scripts/tdpcs_v4.py',
                               '--config', self.root / 'config.json', *args],
                              capture_output=True, text=True, timeout=30)

    def test_bad_budgets_rejected_by_plan_without_creating_output(self):
        for value in (None, [], {'typo': 10}, {'input_bytes': -1}, {'input_bytes': True},
                      {'address_space_bytes': 0}, {'timeout_seconds': 1.5},
                      {'timeout_seconds': 2**31}):
            with self.subTest(value=value):
                result = self.cli(dict(self.config, resources=value), '--plan')
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(Path(self.config['output']).exists())

    def test_input_budget_is_enforced_and_larger_budgets_preserve_calls(self):
        low = dict(self.config, output=str(self.root / 'too_small'), resources={'input_bytes': 1})
        result = self.cli(low)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('input budget exceeded', result.stderr)
        self.assertEqual(json.loads((self.root / 'too_small/STATUS.json').read_text())['status'], 'STOP_REQUIRED')
        self.assertFalse((self.root / 'too_small/arms').exists())
        baseline = self.cli(self.config)
        self.assertEqual(baseline.returncode, 0, baseline.stderr)
        settings = dict(input_bytes=6_000_000_000, address_space_bytes=32_000_000_000, timeout_seconds=3600)
        larger = dict(self.config, output=str(self.root / 'larger'), resources=settings)
        result = self.cli(larger)
        self.assertEqual(result.returncode, 0, result.stderr)
        for arm in self.config['arms']:
            name = Path('arms') / arm / 'controls/NC4_MIN3/CALLS.tsv'
            self.assertEqual((Path(self.config['output']) / name).read_bytes(),
                             (self.root / 'larger' / name).read_bytes())
        receipt = json.loads((self.root / 'larger/RESOURCE_LIMITS.json').read_text())
        self.assertEqual(receipt['requested'], settings)
        self.assertLessEqual(receipt['effective_address_space_bytes'], settings['address_space_bytes'])

    def test_child_respects_lower_inherited_memory_limit(self):
        script = self.root / 'probe.py'
        script.write_text(
            'import json,resource,sys\n'
            f'sys.path.insert(0,{str(ROOT / "scripts")!r})\n'
            'from runtime_log import run_measured\n'
            'from guard_v4 import POLICY\n'
            'resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))\n'
            'POLICY["address_space_bytes"]=32000000000\n'
            'command=[sys.executable,"-B","-c",'
            '"import json,resource; print(json.dumps(resource.getrlimit(resource.RLIMIT_AS)))"]\n'
            'print(run_measured(command,sys.argv[1],"probe"))\n')
        result = subprocess.run([sys.executable, '-B', script, self.root],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [536870912, 536870912])

    def test_configured_invocation_deadline_reaches_child_cleanup(self):
        script = self.root / 'deadline.py'
        script.write_text(
            'import sys\n'
            f'sys.path.insert(0,{str(ROOT / "scripts")!r})\n'
            'from guard_v4 import limits\n'
            'from runtime_log import run_measured\n'
            'limits(1,{"timeout_seconds":1})\n'
            'run_measured([sys.executable,"-B","-c","import time; time.sleep(20)"],sys.argv[1],"timeout")\n')
        result = subprocess.run([sys.executable, '-B', script, self.root],
                                capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('invocation wall deadline exceeded', result.stderr)
        timing = json.loads((self.root / 'timing.jsonl').read_text())
        self.assertEqual(timing['exit_code'], -9)
