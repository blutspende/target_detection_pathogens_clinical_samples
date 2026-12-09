"""Temp-path regressions using real guards and only synthetic filesystem targets."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import guard_v4
import runtime_log


class RuntimeTempProtection(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory(dir=guard_v4.ROOT / 'tests/.tmp')
        self.addCleanup(fixture.cleanup)
        self.base = Path(fixture.name)
        self.allowed = self.base / 'allowed'
        self.outside = self.base / 'denied'
        self.out = self.allowed / 'out'
        self.port = self.allowed / 'port'
        self.out.mkdir(parents=True)
        self.outside.mkdir()
        # Narrow the real guard to synthetic roots. Never alter the shared PB.
        for target, value in (
            ('guard_v4.ROOT', self.base / 'guard_root'),
            ('guard_v4.RUN_ROOTS', (self.allowed,)),
            ('runtime_log.PB', self.port),
        ):
            p = patch(target, value)
            p.start()
            self.addCleanup(p.stop)
        self.temp_root = self.port / 'runtime_tmp'
        self.child = [sys.executable, '-B', '-c',
                      'import json,os,pathlib; '
                      'p=pathlib.Path(os.environ["TMPDIR"]); '
                      '(p/"sentinel").write_text("synthetic child"); '
                      'print(json.dumps(dict(tmpdir=str(p),tmp=os.environ["TMP"],'
                      'temp=os.environ["TEMP"],exists=p.is_dir())))']

    def assert_rejected_before_allocation(self, message):
        with patch('runtime_log.tempfile.TemporaryDirectory',
                   wraps=tempfile.TemporaryDirectory) as allocate, \
             patch('runtime_log.subprocess.Popen', wraps=subprocess.Popen) as start:
            with self.assertRaisesRegex(ValueError, message):
                runtime_log.run_measured(self.child, self.out, 'probe')
            allocate.assert_not_called()
            start.assert_not_called()
        self.assertEqual(list(self.outside.iterdir()), [])
        self.assertEqual(list(self.out.iterdir()), [])

    def retained_temp_factory(self):
        # Retain the objects so GC/finalizers cannot hide missing explicit cleanup.
        original = tempfile.TemporaryDirectory
        allocated = []

        def create(*args, **kwargs):
            temp = original(*args, **kwargs)
            allocated.append(temp)
            self.addCleanup(temp.cleanup)
            return temp

        return allocated, patch('runtime_log.tempfile.TemporaryDirectory', side_effect=create)

    def assert_cleaned(self, allocated):
        self.assertEqual(len(allocated), 1)
        self.assertFalse(Path(allocated[0].name).exists())
        self.assertEqual(list(self.temp_root.iterdir()), [])

    def assert_temp_symlink_rejected(self, destination):
        self.port.mkdir()
        destination.mkdir(exist_ok=True)
        self.temp_root.symlink_to(destination, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            guard_v4.check_write(self.temp_root / 'probe')
        self.assert_rejected_before_allocation('symlink')
        self.assertEqual(list(destination.iterdir()), [])

    def test_runtime_tmp_symlink_rejected_before_allocation(self):
        self.assert_temp_symlink_rejected(self.outside)

    def test_runtime_tmp_symlink_to_allowed_destination_also_rejected(self):
        self.assert_temp_symlink_rejected(self.allowed / 'safe_destination')

    def test_parent_symlink_rejected_before_nested_directory_creation(self):
        link = self.allowed / 'linked_parent'
        link.symlink_to(self.outside, target_is_directory=True)
        with patch('runtime_log.PB', link / 'not_created' / 'port'):
            self.assert_rejected_before_allocation('symlink')

    def test_unapproved_temp_root_rejected_before_directory_creation(self):
        with patch('runtime_log.PB', self.outside / 'not_created' / 'port'):
            self.assert_rejected_before_allocation('protected output')

    def test_new_child_directory_checked_and_cleaned_before_launch(self):
        allocated, factory = self.retained_temp_factory()
        original = guard_v4.check_write

        def reject_child(path):
            p = original(path)
            if p.parent == self.temp_root and p.name.startswith('child_'):
                self.assertTrue(p.is_dir())
                raise ValueError('synthetic child guard rejection')
            return p

        with factory, patch('runtime_log.check_write', side_effect=reject_child), \
             patch('runtime_log.subprocess.Popen', wraps=subprocess.Popen) as start:
            with self.assertRaisesRegex(ValueError, 'synthetic child guard rejection'):
                runtime_log.run_measured(self.child, self.out, 'probe')
            start.assert_not_called()
        self.assert_cleaned(allocated)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_private_temp_environment_and_success_cleanup(self):
        allocated, factory = self.retained_temp_factory()
        with factory:
            result = json.loads(runtime_log.run_measured(
                self.child, self.out, 'probe', env=dict(TMPDIR='/ignored', TMP='/ignored', TEMP='/ignored')))
        self.assertTrue(result['exists'])
        self.assertEqual(result['tmpdir'], result['tmp'])
        self.assertEqual(result['tmpdir'], result['temp'])
        self.assertEqual(Path(result['tmpdir']).parent, self.temp_root)
        self.assert_cleaned(allocated)

    def test_command_log_error_cleans_private_temp_before_return(self):
        (self.out / 'commands.jsonl').mkdir()
        allocated, factory = self.retained_temp_factory()
        with factory, patch('runtime_log.subprocess.Popen', wraps=subprocess.Popen) as start:
            with self.assertRaises(IsADirectoryError):
                runtime_log.run_measured(self.child, self.out, 'probe')
            start.assert_not_called()
        self.assert_cleaned(allocated)

    def test_stdout_guard_error_cleans_private_temp_before_return(self):
        allocated, factory = self.retained_temp_factory()
        with factory, patch('runtime_log.subprocess.Popen', wraps=subprocess.Popen) as start:
            with self.assertRaisesRegex(ValueError, 'protected output'):
                runtime_log.run_measured(self.child, self.out, 'probe', stdout=self.outside / 'blocked.txt')
            start.assert_not_called()
        self.assert_cleaned(allocated)
        self.assertEqual(list(self.outside.iterdir()), [])

    def test_failed_child_cleans_private_temp_and_records_exit(self):
        allocated, factory = self.retained_temp_factory()
        with factory:
            with self.assertRaises(subprocess.CalledProcessError):
                runtime_log.run_measured([sys.executable, '-B', '-c', 'raise SystemExit(7)'], self.out, 'failed')
        self.assert_cleaned(allocated)
        self.assertEqual(json.loads((self.out / 'timing.jsonl').read_text())['exit_code'], 7)
