"""Session startup must wait for the tray without opening a database in tests."""
from repo_sources import source as repo_source
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load():
    loader = SourceFileLoader('keepassxc_tray_ready', str(repo_source('.local/bin/keepassxc-tray-ready')))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


class KeepassSessionTests(unittest.TestCase):
    def setUp(self):
        self.mod = load()

    def test_other_desktop_keeps_normal_xdg_autostart(self):
        with patch.dict(self.mod.os.environ, {'XDG_CURRENT_DESKTOP': 'GNOME'}), patch.object(self.mod, 'wait_tray') as wait:
            self.assertEqual(self.mod.main(), 0)
            wait.assert_not_called()

    def test_hyprland_waits_for_host(self):
        with patch.dict(self.mod.os.environ, {'XDG_CURRENT_DESKTOP': 'Hyprland'}), patch.object(self.mod, 'wait_tray', return_value=True) as wait:
            self.assertEqual(self.mod.main(), 0)
            wait.assert_called_once()

    def test_false_host_is_not_ready(self):
        result = subprocess.CompletedProcess([], 0, 'b false\n', '')
        with patch.object(self.mod.time, 'monotonic', side_effect=[0, 1, 31]), \
                patch.object(self.mod.time, 'sleep'), patch.object(self.mod.subprocess, 'run', return_value=result):
            self.assertFalse(self.mod.wait_tray())

    def test_bus_failure_then_ready(self):
        ready = subprocess.CompletedProcess([], 0, 'b true\n', '')
        with patch.object(self.mod.time, 'monotonic', side_effect=[0, 1, 2]), \
                patch.object(self.mod.time, 'sleep'), \
                patch.object(self.mod.subprocess, 'run', side_effect=[subprocess.TimeoutExpired('busctl', 2), ready]) as run:
            self.assertTrue(self.mod.wait_tray())
            self.assertEqual(run.call_count, 2)
            self.assertFalse(run.call_args.kwargs.get('shell', False))

    def test_real_bus_does_not_get_called_in_timeout_case(self):
        with patch.object(self.mod.time, 'monotonic', side_effect=[0, 31]), \
                patch.object(self.mod.subprocess, 'run') as run:
            self.assertFalse(self.mod.wait_tray())
            run.assert_not_called()

    def test_dropin_orders_dms_and_runs_waiter(self):
        text = (repo_source('.config/systemd/user/app-org.keepassxc.KeePassXC@autostart.service.d/10-tray-ready.conf')).read_text()
        self.assertIn('After=dms.service', text)
        self.assertIn('ExecStartPre=%h/.local/bin/keepassxc-tray-ready', text)
        self.assertNotIn('ExecStart=', text)


if __name__ == '__main__':
    unittest.main()
