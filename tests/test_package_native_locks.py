"""Real libdnf5 exclusion in disposable roots; no host locks or authentication."""
import importlib.util
import json
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import package_native_locks as native
from workstation_core.package_transactions import RPM_OPTIONS


@unittest.skipUnless(importlib.util.find_spec('libdnf5') and shutil.which('rpm') and shutil.which('bwrap'),
                     'Native DNF Python API/RPM/Bubblewrap unavailable')
class NativePackageLockTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='sysworkspace-native-lock-fixture-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / 'empty-home'
        self.home.mkdir(mode=0o700)
        self.values = native.locations(self.root, self.home)
        self.rpm = self.root / self.values['rpm_lock'].lstrip('/')
        self.rpm.parent.mkdir(parents=True, exist_ok=True)
        self.rpm.write_text('preserved-lock-content')

    def holder(self, script, *args):
        child = subprocess.Popen(['/usr/bin/python3', '-I', '-c', script, *map(str, args)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        def cleanup():
            if child.poll() is None:
                child.communicate(b'x', timeout=5)
        self.addCleanup(cleanup)
        self.assertTrue(select.select([child.stdout], [], [], 5)[0], 'Native fixture did not start')
        self.assertEqual(child.stdout.readline(), b'ready\n')
        return child

    def test_native_dnf_writer_blocks_and_unlock_keeps_the_persistent_inode(self):
        lock = self.root / self.values['dnf_persistdir'].lstrip('/') / 'system-repo.lock'
        inode = lock.stat().st_ino
        child = self.holder('''import libdnf5.base,sys
b=libdnf5.base.Base();c=b.get_config()
c.get_installroot_option().set(sys.argv[1]);c.get_persistdir_option().set(sys.argv[2])
assert b.lock_system_repo()
print('ready',flush=True);sys.stdin.buffer.read(1)
b.unlock_system_repo()
''', self.root, self.values['dnf_persistdir'])
        with self.assertRaisesRegex(ValueError, 'ocupado'), native.locked(self.root, self.values):
            pass
        child.communicate(b'x', timeout=5)
        with native.locked(self.root, self.values):
            self.assertEqual(lock.stat().st_ino, inode)
        self.assertEqual(lock.stat().st_ino, inode)
        self.assertEqual(self.rpm.read_text(), 'preserved-lock-content')

    def test_runtime_upgrade_requires_manual_proof_instead_of_guessing_old_locks(self):
        changed = [value.replace('-0:', '-1:') for value in self.values['runtime_rpms']]
        with patch.object(native, 'runtime_identity', return_value=changed), \
                self.assertRaisesRegex(ValueError, 'atualizado'), native.locked(self.root, self.values):
            pass
        self.assertEqual(self.rpm.read_text(), 'preserved-lock-content')

    def test_rpm_write_lock_blocks_and_read_queries_work_under_review_exclusion(self):
        child = self.holder('''import fcntl,sys
with open(sys.argv[1],'r+') as f:
 fcntl.lockf(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
 print('ready',flush=True);sys.stdin.buffer.read(1)
''', self.rpm)
        with self.assertRaisesRegex(ValueError, 'RPM está em curso'), native.locked(self.root, self.values):
            pass
        child.communicate(b'x', timeout=5)
        def sandbox(command, **kwargs):
            return subprocess.run(['bwrap', '--ro-bind', '/', '/', '--tmpfs', '/tmp', '--bind', str(self.root), str(self.root),
                '--dev', '/dev', '--proc', '/proc', '--unshare-net', '--unshare-pid', '--die-with-parent',
                '--unshare-user', '--uid', '0', '--gid', '0', '--cap-add', 'CAP_SYS_CHROOT', *command], **kwargs)
        initialized = sandbox(['/usr/bin/rpm', *RPM_OPTIONS, '--root', str(self.root), '--initdb'],
            capture_output=True, timeout=10)
        self.assertEqual(initialized.returncode, 0, initialized.stderr.decode()[-500:])
        with native.locked(self.root, self.values):
            queried = sandbox(['/usr/bin/rpm', *RPM_OPTIONS, '--root', str(self.root), '-qa'], capture_output=True, timeout=10)
            self.assertEqual(queried.returncode, 0)
            self.assertEqual(queried.stdout, b'')  # This fixture was explicitly initialized empty.
        self.assertEqual(self.rpm.read_text(), 'preserved-lock-content')

    def test_native_child_surviving_its_helper_still_blocks_review(self):
        # The subreaper is confined to this disposable supervisor process, so
        # its orphan fixture is reaped and no process-global host policy changes.
        script = '''import ctypes,json,os,signal,subprocess,sys
sys.path.insert(0,sys.argv[1])
from pathlib import Path
from workstation_core.package_native_locks import locked
if ctypes.CDLL(None).prctl(36,1,0,0,0)!=0:raise RuntimeError('fixture subreaper unavailable')
holder="""import libdnf5.base,signal,sys
b=libdnf5.base.Base();c=b.get_config()
c.get_installroot_option().set(sys.argv[1]);c.get_persistdir_option().set(sys.argv[2])
assert b.lock_system_repo()
print('ready',flush=True);signal.pause()
"""
helper="""import subprocess,sys
p=subprocess.Popen([sys.executable,'-I','-c',sys.argv[1],sys.argv[2],sys.argv[3]],stdout=subprocess.PIPE)
assert p.stdout.readline().strip()==b'ready'
print(p.pid,flush=True);sys.stdin.buffer.read(1)
"""
root=Path(sys.argv[2]);values=json.loads(sys.argv[3])
p=subprocess.Popen([sys.executable,'-I','-c',helper,holder,str(root),values['dnf_persistdir']],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
pid=int(p.stdout.readline());p.kill();p.wait(timeout=5)
busy=False
try:
 try:
  with locked(root,values):pass
 except ValueError:busy=True
finally:
 os.kill(pid,signal.SIGTERM);os.waitpid(pid,0)
with locked(root,values):pass
print(json.dumps(dict(helper_terminated=p.returncode is not None,native_child_excluded=busy,released_after_exit=True)))
'''
        result = subprocess.run(['/usr/bin/python3', '-I', '-c', script,
            str(Path(__file__).resolve().parents[1] / 'scripts'), str(self.root), json.dumps(self.values)],
            capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr.decode()[-1000:])
        self.assertEqual(json.loads(result.stdout), dict(helper_terminated=True, native_child_excluded=True, released_after_exit=True))
