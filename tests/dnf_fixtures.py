"""Real data-only RPMs and repository metadata, entirely in a disposable tree."""
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


class DnfFixture:
    application = 'sysworkspace-fixture-application'
    dependency = 'sysworkspace-fixture-dependency'

    def __init__(self, signed=False):
        self.temp = tempfile.TemporaryDirectory(prefix='sysworkspace-dnf-fixture-')
        self.root = Path(self.temp.name)
        for folder in ('BUILD', 'BUILDROOT', 'RPMS', 'SOURCES', 'SPECS', 'SRPMS',
                       'repository', 'empty-repos', 'installroot', 'gnupg'):
            (self.root / folder).mkdir(mode=0o700)
        self.env = dict(os.environ, GNUPGHOME=str(self.root / 'gnupg'))
        self.packages = []
        self.key = None
        try:
            if signed:
                self.generate_key()
            for package in (self.dependency, self.application):
                self.build(package)
            self.metadata()
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.key:
            subprocess.run(['gpgconf', '--homedir', str(self.root / 'gnupg'), '--kill', 'gpg-agent'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        self.temp.cleanup()

    def generate_key(self):
        subprocess.run(['gpg', '--batch', '--pinentry-mode', 'loopback', '--passphrase', '',
            '--quick-generate-key', 'Sysworkspace RPM Fixture <rpm-fixture@example.invalid>', 'ed25519', 'sign', '0'],
            env=self.env, capture_output=True, check=True, timeout=30)
        listing = subprocess.check_output(['gpg', '--batch', '--with-colons', '--list-secret-keys'],
            env=self.env, stderr=subprocess.DEVNULL).decode()
        self.key = next(row.split(':')[9] for row in listing.splitlines() if row.startswith('fpr:'))
        public = subprocess.check_output(['gpg', '--batch', '--armor', '--export', self.key], env=self.env)
        (self.root / 'fixture-public-key.asc').write_bytes(public)

    def build(self, package, version='1'):
        dependency = 'Requires: ' + self.dependency + ' >= 1\n' if package == self.application else ''
        spec = f'''Name: {package}
Version: {version}
Release: 1
Summary: Disposable sysworkspace fixture
License: MIT
BuildArch: noarch
AutoReqProv: no
{dependency}
%description
Data-only fixture; never installed on the host.
%install
mkdir -p %{{buildroot}}/usr/share/{package}
printf 'fixture\\n' > %{{buildroot}}/usr/share/{package}/fixture.txt
%files
/usr/share/{package}/fixture.txt
'''
        source = self.root / 'SPECS' / (package + '.spec')
        source.write_text(spec)
        subprocess.run(['rpmbuild', '-bb', '--define', '_topdir ' + str(self.root),
            '--define', '_binary_payload w9.gzdio', str(source)], capture_output=True, check=True, timeout=60)
        rpm = self.root / 'RPMS/noarch' / f'{package}-{version}-1.noarch.rpm'
        if self.key:
            # Process-local macros and disposable GNUPGHOME: never user keys,
            # global RPM policy, real task commits or a YubiKey interaction.
            script = '''import rpm,sys
rpm.addMacro('_openpgp_sign_id',sys.argv[1])
rpm.addMacro('_gpg_sign_cmd_extra_args','--batch --pinentry-mode loopback')
rpm.addSign(sys.argv[2])
'''
            subprocess.run(['/usr/bin/python3', '-I', '-c', script, self.key, str(rpm)],
                env=self.env, capture_output=True, check=True, timeout=30)
        destination = self.root / 'repository' / rpm.name
        shutil.copy2(rpm, destination)
        self.packages.append(dict(name=package, version=version, path=destination))
        return destination

    def metadata(self):
        packages = []
        for package in self.packages:
            name, version, rpm = package['name'], package['version'], package['path']
            requires = ('<rpm:requires><rpm:entry name="' + self.dependency +
                '" flags="GE" epoch="0" ver="1"/></rpm:requires>') if name == self.application else ''
            packages.append(f'''<package type="rpm"><name>{name}</name><arch>noarch</arch>
<version epoch="0" ver="{version}" rel="1"/>
<checksum type="sha256" pkgid="YES">{hashlib.sha256(rpm.read_bytes()).hexdigest()}</checksum>
<summary>Fixture</summary><description>Fixture</description><packager>Fixture</packager>
<url>https://fixture.example.invalid/</url><time file="1" build="1"/>
<size package="{rpm.stat().st_size}" installed="8" archive="8"/>
<location href="{rpm.name}"/><format><rpm:license>MIT</rpm:license><rpm:vendor>Fixture</rpm:vendor>
<rpm:group>Unspecified</rpm:group><rpm:buildhost>fixture.example.invalid</rpm:buildhost>
<rpm:sourcerpm>{name}-{version}-1.src.rpm</rpm:sourcerpm><rpm:provides>
<rpm:entry name="{name}" flags="EQ" epoch="0" ver="{version}" rel="1"/>
</rpm:provides>{requires}</format></package>''')
        raw = ('<?xml version="1.0" encoding="UTF-8"?><metadata xmlns="http://linux.duke.edu/metadata/common" '
               'xmlns:rpm="http://linux.duke.edu/metadata/rpm" packages="' + str(len(packages)) + '">' +
               ''.join(packages) + '</metadata>').encode()
        folder = self.root / 'repository/repodata'
        folder.mkdir(exist_ok=True)
        compressed = gzip.compress(raw)
        (folder / 'primary.xml.gz').write_bytes(compressed)
        (folder / 'repomd.xml').write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<repomd xmlns="http://linux.duke.edu/metadata/repo"><revision>1</revision><data type="primary">
<checksum type="sha256">{hashlib.sha256(compressed).hexdigest()}</checksum>
<open-checksum type="sha256">{hashlib.sha256(raw).hexdigest()}</open-checksum>
<location href="repodata/primary.xml.gz"/><timestamp>1</timestamp><size>{len(compressed)}</size>
<open-size>{len(raw)}</open-size></data></repomd>''')

    def sandbox(self, command, *, writable=(), root_user=False):
        sandbox = ['bwrap', '--ro-bind', '/', '/', '--tmpfs', '/tmp', '--bind', str(self.root), str(self.root),
                   '--dev', '/dev', '--proc', '/proc', '--unshare-net', '--unshare-pid', '--die-with-parent']
        for path in writable:
            sandbox += ['--bind', str(path), str(path)]
        if root_user:
            sandbox += ['--unshare-user', '--uid', '0', '--gid', '0', '--cap-add', 'CAP_SYS_CHROOT']
        return sandbox + command

    def run(self, command, *, installroot=None, writable=(), **kwargs):
        """Add ONLY isolated installroot and fixture repository to the real CLI."""
        position = command.index('/usr/bin/dnf5')
        extra = [part for path in writable for part in ('--bind', str(path), str(path))]
        command = (command[:position] + ['--bind', str(self.root), str(self.root), *extra] +
            command[position:position + 1] + ['--releasever=44', '--installroot=' + str(installroot or self.root / 'installroot'),
                '--setopt=reposdir=' + str(self.root / 'empty-repos'),
                '--repofrompath=fixture,file://' + str(self.root / 'repository')] + command[position + 1:])
        return subprocess.run(command, **kwargs)
