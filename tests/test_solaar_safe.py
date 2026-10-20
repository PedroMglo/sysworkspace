"""solaar-safe com systemctl/pgrep/notify-send/solaar simulados: o OpenLogi volta sempre."""
from repo_sources import source as repo_source
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
import unittest

SCRIPT = repo_source('.local/bin/solaar-safe')

SYSTEMCTL = '''#!/bin/sh
echo "$*" >> "$STATE_DIR/log"
case "$*" in
  "--user is-active --quiet graphical-session.target") [ -e "$STATE_DIR/session" ] ;;
  "--user is-active --quiet openlogi-agent.service") [ -e "$STATE_DIR/active" ] ;;
  "--user stop openlogi-agent.service") [ -e "$STATE_DIR/stuck" ] || rm -f "$STATE_DIR/active" ;;
  "--user start openlogi-agent.service") [ -e "$STATE_DIR/nostart" ] || touch "$STATE_DIR/active" ;;
esac
'''
SOLAAR = '''#!/bin/sh
[ -e "$STATE_DIR/active" ] && touch "$STATE_DIR/conflict"
touch "$STATE_DIR/ran"
[ -e "$STATE_DIR/hang" ] && exec sleep 10
exit "${SOLAAR_RC:-0}"
'''


class SolaarSafeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        bin_ = self.d / 'bin'
        bin_.mkdir()
        for name, body in (('systemctl', SYSTEMCTL), ('solaar', SOLAAR), ('pgrep', '#!/bin/sh\nexit 1\n'),
                           ('notify-send', '#!/bin/sh\necho "$*" >> "$STATE_DIR/notes"\n')):
            (bin_ / name).write_text(body)
            (bin_ / name).chmod(0o755)
        self.env = {'PATH': f'{bin_}:/usr/bin:/bin', 'STATE_DIR': str(self.d), 'SOLAAR_BIN': str(bin_ / 'solaar')}
        (self.d / 'session').touch()
        (self.d / 'active').touch()

    def run_script(self, **env):
        return subprocess.run([str(SCRIPT)], env={**self.env, **env}, capture_output=True, text=True, timeout=10)

    def flag(self, name):
        return (self.d / name).exists()

    def test_agent_stopped_during_solaar_and_restored(self):
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.flag('ran'))
        self.assertFalse(self.flag('conflict'))
        self.assertTrue(self.flag('active'))

    def test_restored_when_solaar_fails_and_rc_kept(self):
        r = self.run_script(SOLAAR_RC='3')
        self.assertEqual(r.returncode, 3)
        self.assertTrue(self.flag('active'))

    def test_inactive_agent_is_left_alone(self):
        (self.d / 'active').unlink()
        self.assertEqual(self.run_script().returncode, 0)
        self.assertFalse(self.flag('active'))
        self.assertNotIn('start', (self.d / 'log').read_text())

    def test_stop_failure_does_not_open_solaar(self):
        (self.d / 'stuck').touch()
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertFalse(self.flag('ran'))
        self.assertIn('Não foi possível parar', (self.d / 'notes').read_text())

    def test_failed_restart_is_reported(self):
        (self.d / 'nostart').touch()
        r = self.run_script()
        self.assertEqual(r.returncode, 1)
        self.assertIn('não voltou a arrancar', (self.d / 'notes').read_text())

    def test_logout_skips_restart(self):
        (self.d / 'session').unlink()
        self.assertEqual(self.run_script().returncode, 0)
        self.assertNotIn('start openlogi', (self.d / 'log').read_text())

    def test_sigterm_restores_agent(self):
        (self.d / 'hang').touch()
        p = subprocess.Popen([str(SCRIPT)], env=self.env, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            if self.flag('ran'):
                break
            time.sleep(0.05)
        self.assertFalse(self.flag('active'))
        os.killpg(p.pid, signal.SIGTERM)
        self.assertEqual(p.wait(timeout=10), 143)
        self.assertTrue(self.flag('active'))

    def test_missing_solaar(self):
        r = self.run_script(SOLAAR_BIN=str(self.d / 'nada'))
        self.assertEqual(r.returncode, 1)
        self.assertTrue(self.flag('active'))


if __name__ == '__main__':
    unittest.main()
