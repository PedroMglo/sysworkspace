"""Stable sudo RP identity and selective SYSTEM recovery, using a disposable root."""
from pathlib import Path
import shlex
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import system_root
import test_system_root as fixtures

TARGET = '/etc/pam.d/sudo-yubikey'


def selected_transaction():
    tx = system.transaction(['yubikey'], compile_selinux=False)
    tx['files'] = [entry for entry in tx['files'] if entry['path'] == TARGET]
    if tx['actions'] != [{'kind': 'daemon-reload', 'group': '*', 'watch': ['/etc/systemd/']}]:
        raise ValueError('Unexpected group actions require a new review')
    # The generic reload watches systemd; this selection contains only PAM.
    tx['actions'] = []
    if len(tx['files']) != 1:
        raise ValueError('Expected one sudo PAM file and no system actions')
    return tx


class SudoOriginTests(unittest.TestCase):
    def test_source_pins_verified_origin_without_weakening_user_presence(self):
        lines = system.wanted(TARGET).decode().splitlines()
        auth = [shlex.split(line) for line in lines if line.startswith('auth ')]
        self.assertEqual(len(auth), 1)
        self.assertEqual(auth[0][:3], ['auth', 'required', 'pam_u2f.so'])
        for option in ('origin=pam://fedora', 'appid=pam://fedora',
                       'authfile=/etc/u2f_mappings', 'userpresence=1', 'cue'):
            self.assertEqual(auth[0].count(option), 1)
        self.assertNotIn('nouserok', auth[0])

    def test_exact_target_apply_backup_idempotence_and_rollback_preserve_other_auth(self):
        case = fixtures.RootTests('test_apply_writes_backs_up_and_is_idempotent')
        case.setUp()
        self.addCleanup(case.tearDown)
        target = case.p(TARGET)
        target.parent.mkdir(parents=True)
        original = b'# synthetic previous input\nauth required pam_u2f.so cue\n'
        target.write_bytes(original)
        target.chmod(0o644)
        other = case.p('/etc/pam.d/sudo-password')
        other.write_bytes(b'password fallback preserved\n')
        tx = selected_transaction()
        self.assertEqual([entry['path'] for entry in tx['files']], [TARGET])
        self.assertEqual(tx['actions'], [])
        self.assertEqual(system_root.apply(case.env, tx), 0)
        self.assertEqual(target.read_bytes(), system.wanted(TARGET))
        first, journal = case.journal()
        self.assertEqual(len(journal['files']), 1)
        backup = case.root / first['dir'].lstrip('/') / 'files/etc/pam.d/sudo-yubikey'
        self.assertEqual(backup.read_bytes(), original)
        self.assertEqual(system_root.apply(case.env, tx), 0)
        self.assertEqual(system_root.rollback(case.env, first['dir']), 0)
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(other.read_bytes(), b'password fallback preserved\n')


if __name__ == '__main__':
    unittest.main()
