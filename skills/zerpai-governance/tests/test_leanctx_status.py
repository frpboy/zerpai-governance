import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('leanctx_status', Path(__file__).resolve().parents[1] / 'scripts' / 'leanctx_status.py')
status = importlib.util.module_from_spec(spec)
spec.loader.exec_module(status)
SAMPLE = 'Security posture RELAXED\n  Path jail       enforced  (project root)\n  Shell gating    warn  (violations logged, never blocked)\n  .env / secrets  on  (masked)\n'

class StatusTests(unittest.TestCase):
    def test_warning(self):
        self.assertEqual(status.parse_status(SAMPLE), {'path_jail':'enforced','shell_gating':'warn','secret_redaction':'on'})
    def test_enforce(self):
        self.assertEqual(status.parse_status(SAMPLE.replace('warn ', 'enforced '))['shell_gating'], 'enforce')
    def test_ansi(self):
        self.assertEqual(status.parse_status(SAMPLE.replace('warn', '\x1b[33mwarn\x1b[0m'))['shell_gating'], 'warn')
    def test_unknown(self):
        self.assertEqual(status.parse_status('different format')['path_jail'], 'unknown')
    def test_conflicting(self):
        self.assertEqual(status.parse_status(SAMPLE + '\nShell gating off\n')['shell_gating'], 'unknown')
    @patch.object(status.shutil, 'which', return_value=None)
    @patch.object(status.subprocess, 'run')
    def test_missing(self, run, which):
        self.assertEqual(status.inspect()['status'], 'NOT_FOUND')
        run.assert_not_called()
    @patch.object(status.shutil, 'which', return_value='lean-ctx.exe')
    @patch.object(status.subprocess, 'run')
    def test_read_only_command(self, run, which):
        run.return_value = subprocess.CompletedProcess([], 0, SAMPLE, '')
        self.assertEqual(status.inspect()['status'], 'OBSERVED')
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0], ['lean-ctx.exe','security','status'])
        self.assertIs(run.call_args.kwargs['shell'], False)
    @patch.object(status.shutil, 'which', return_value='lean-ctx.exe')
    @patch.object(status.subprocess, 'run', side_effect=subprocess.TimeoutExpired('lean-ctx', 15))
    def test_timeout(self, run, which):
        self.assertEqual(status.inspect()['status'], 'UNKNOWN')
    @patch.object(status.shutil, 'which', return_value='lean-ctx.exe')
    @patch.object(status.subprocess, 'run')
    def test_denied(self, run, which):
        run.return_value = subprocess.CompletedProcess([], 1, '', 'denied')
        self.assertEqual(status.inspect()['status'], 'UNKNOWN')
        run.assert_called_once()
    def test_relaxed_other_controls(self):
        fields = status.parse_status(SAMPLE.replace('enforced', 'off').replace('on  ', 'off  '))
        self.assertEqual(fields['path_jail'], 'off')
        self.assertEqual(fields['secret_redaction'], 'off')

if __name__ == '__main__':
    unittest.main()
