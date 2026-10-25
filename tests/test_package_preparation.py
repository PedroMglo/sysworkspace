"""Structured DNF plan, exact candidates and real isolated native resolution."""
from copy import deepcopy
from functools import partial
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core.package_preparation import Preparation, Request
from workstation_core.package_transactions import identity, inspect_directory, parse_transaction


class PackageContractTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(version='1.0', rpms=[dict(nevra='example-app-1.2-3.fc44.x86_64', action='Install',
            reason='User', repo_id='@stored_transaction(updates)', package_path='./packages/example-app.rpm'),
            dict(nevra='dependency-0:2-1.noarch', action='Install', reason='Dependency',
                 repo_id='@stored_transaction(fedora)', package_path='./packages/dependency.rpm')])

    def parse(self, data=None):
        return parse_transaction(json.dumps(self.data if data is None else data).encode(), 'example-app', 'updates')

    def test_exact_origin_and_canonical_identity_preserve_dependencies(self):
        rows = self.parse()
        self.assertEqual(rows[0]['nevra'], 'example-app-0:1.2-3.fc44.x86_64')
        self.assertEqual(rows[1]['reason'], 'Dependency')
        self.assertEqual(rows[1]['repository'], 'fedora')
        self.assertEqual(identity('example-app-0:1.2-3.fc44.x86_64')['name'], 'example-app')

    def test_unknown_schema_removals_groups_aliases_and_source_changes_refused(self):
        variants = []
        for field, value in [('version', '2.0'), ('groups', ['everything'])]:
            data = deepcopy(self.data)
            data[field] = value
            variants.append(data)
        for field, value in [('action', 'Remove'), ('repo_id', '@stored_transaction(other)'),
                             ('nevra', 'other-1-1.x86_64'), ('group_id', 'all')]:
            data = deepcopy(self.data)
            data['rpms'][0][field] = value
            variants.append(data)
        for value in ('../../private.rpm', '/etc/private.rpm', 'packages/nested/file.rpm', 'packages/--option.rpm'):
            data = deepcopy(self.data)
            data['rpms'][0]['package_path'] = value
            variants.append(data)
        for data in variants:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.parse(data)

    def test_upgrades_keep_before_version_but_cross_name_obsoletions_refused(self):
        self.data['rpms'][0]['action'] = 'Upgrade'
        old = dict(nevra='example-app-0:1.0-1.fc44.x86_64', action='Replaced', reason='User', repo_id='@System')
        self.data['rpms'].append(old)
        self.assertEqual(self.parse()[-1]['repository'], '@System')
        old['nevra'] = 'unrelated-1-1.x86_64'
        with self.assertRaisesRegex(ValueError, 'remoção separada'):
            self.parse()

    def test_requests_never_expand_provides_or_protected_ownership(self):
        for request in [Request('example-app', 'updates', 'other-1-1.x86_64'),
                        Request('example-app', 'updates*', 'example-app-1-1.x86_64'),
                        Request('example-app', 'updates', 'example-app-1-1.x86_64', ('example-app',))]:
            with self.assertRaises(ValueError):
                request.validate()

    def test_duplicate_json_fields_and_non_string_actions_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'duplicados'):
            parse_transaction(b'{"version":"1.0","version":"2.0","rpms":[]}', 'example-app', 'updates')
        self.data['rpms'][0]['action'] = ['Install', 'Remove']
        with self.assertRaises(ValueError):
            self.parse()

    def test_artifacts_are_exact_regular_files_and_headers_not_trusted_from_json(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'packages').mkdir()
            (root / 'transaction.json').write_text(json.dumps(self.data))
            for row in self.data['rpms']:
                (root / row['package_path']).write_bytes(b'fixture bytes')
            names = {'example-app.rpm': 'example-app-0:1.2-3.fc44.x86_64', 'dependency.rpm': 'dependency-0:2-1.noarch'}
            data = inspect_directory(root, 'example-app', 'updates', inspect_rpm=lambda path: names[path.name])
            self.assertEqual(len(data['artifacts']), 2)
            with self.assertRaisesRegex(ValueError, 'cabeçalho'):
                inspect_directory(root, 'example-app', 'updates', inspect_rpm=lambda path: 'other-0:1-1.noarch')
            (root / 'packages/example-app.rpm').unlink()
            (root / 'packages/example-app.rpm').symlink_to(root / 'packages/dependency.rpm')
            with self.assertRaises(ValueError):
                inspect_directory(root, 'example-app', 'updates', inspect_rpm=lambda path: names[path.name])


@unittest.skipUnless(all(shutil.which(name) for name in ('dnf5', 'rpmbuild', 'bwrap', 'gpg', 'gpgconf')),
                     'Native DNF integration requires Fedora tools and bubblewrap')
class NativePackagePreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        check = subprocess.run(['bwrap', '--ro-bind', '/', '/', '--unshare-net', '/usr/bin/true'], capture_output=True)
        if check.returncode:
            raise unittest.SkipTest('Read-only bubblewrap namespace unavailable')
        from dnf_fixtures import DnfFixture
        cls.fixture = DnfFixture(signed=True)
        cls.addClassCleanup(cls.fixture.close)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='sysworkspace-preparation-home-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.installroot = self.fixture.root / ('installroot-' + uuid.uuid4().hex)
        self.installroot.mkdir()
        self.addCleanup(shutil.rmtree, self.installroot)
        self.state = dict(sha256='fixture-rpm-state', count=1)
        self.preparation = Preparation(self.home, runner=partial(self.fixture.run, installroot=self.installroot),
                                       state_reader=lambda: dict(self.state))

    def test_native_replay_checks_signatures_in_private_root_and_strictly_refuses_repeat(self):
        plan = self.preparation.prepare(Request(self.fixture.application, 'fixture',
            self.fixture.application + '-0:1-1.noarch'), download=True)
        transaction = Path(plan['preparation_directory']) / 'transaction'
        key = self.fixture.root / 'fixture-public-key.asc'
        sandbox = partial(self.fixture.sandbox, writable=[self.home], root_user=True)
        subprocess.run(sandbox(['/usr/bin/rpmkeys', '--root', str(self.installroot), '--import', str(key)]),
            capture_output=True, check=True)
        for artifact in plan['inspection']['artifacts']:
            verified = subprocess.run(sandbox(['/usr/bin/rpmkeys', '--root', str(self.installroot),
                '--define', '_pkgverify_level all', '--checksig', str(transaction / artifact['path'])]), capture_output=True)
            self.assertEqual(verified.returncode, 0)
        command = ['/usr/bin/dnf5', '--no-plugins', '--releasever=44', '--installroot=' + str(self.installroot),
            '--setopt=reposdir=' + str(self.fixture.root / 'empty-repos'), '--setopt=logdir=' + str(self.home / 'logs'),
            '--setopt=cachedir=' + str(self.home / 'cache'), '--setopt=gpgcheck=True',
            '--setopt=localpkg_gpgcheck=True', '--cacheonly', 'replay', str(transaction), '--assumeyes']
        result = subprocess.run(sandbox(command), capture_output=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stderr.decode()[-1000:])
        installed = subprocess.check_output(sandbox(['/usr/bin/rpm', '--root', str(self.installroot), '-qa', '--qf', '%{NAME}\n']))
        self.assertEqual(set(installed.decode().splitlines()), {'gpg-pubkey', self.fixture.application, self.fixture.dependency})
        repeated = subprocess.run(sandbox(command), capture_output=True, timeout=40)
        self.assertNotEqual(repeated.returncode, 0)
        self.assertEqual(subprocess.run(['/usr/bin/rpm', '-q', self.fixture.application], capture_output=True).returncode, 1)

    def test_real_dnf_resolves_downloads_signed_artifacts_and_never_installs_host(self):
        before = subprocess.check_output(['/usr/bin/rpm', '-q', self.fixture.application], stderr=subprocess.DEVNULL) \
            if subprocess.run(['/usr/bin/rpm', '-q', self.fixture.application], capture_output=True).returncode == 0 else None
        self.assertIsNone(before)
        request = Request(self.fixture.application, 'fixture', self.fixture.application + '-0:1-1.noarch')
        data = self.preparation.prepare(request, download=True)
        self.assertEqual(data['status'], 'prepared', data)
        self.assertFalse(data['machine_changed'])
        self.assertEqual({r['name'] for r in data['inspection']['rows']}, {self.fixture.application, self.fixture.dependency})
        self.assertEqual(len(data['inspection']['artifacts']), 2)
        self.assertEqual(json.loads((Path(data['preparation_directory']) / 'plan.json').read_text()), data)
        self.assertEqual(subprocess.run(['/usr/bin/rpm', '-q', self.fixture.application], capture_output=True).returncode, 1)
        # Query/signature policy checks happen against an isolated keyring only.
        for artifact in data['inspection']['artifacts']:
            rpm = Path(data['preparation_directory']) / 'transaction' / artifact['path']
            result = subprocess.run(['/usr/bin/rpmkeys', '--define', '_pkgverify_level all', '--checksig', str(rpm)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)  # Fixture key is not imported globally.

    def test_real_candidate_query_returns_identities_not_human_output_or_magic_latest(self):
        result = self.preparation.candidates(self.fixture.application, 'fixture', download_metadata=True)
        self.assertEqual(result['status'], 'queried', result)
        self.assertEqual(result['candidates'], [dict(package=self.fixture.application,
            candidate=self.fixture.application + '-0:1-1.noarch', evra='0:1-1.noarch', architecture='noarch', repository='fixture')])

    def test_real_repository_query_exports_only_public_identity_without_network(self):
        result = self.preparation.repositories()
        self.assertEqual(result['status'], 'queried')
        self.assertEqual(result['repositories'], [dict(id='fixture', name='fixture', enabled=True)])

    def test_cache_failure_is_unknown_and_sandbox_root_is_read_only(self):
        result = self.preparation.candidates(self.fixture.application, 'fixture')
        self.assertEqual(result['status'], 'metadata-unavailable')
        self.assertIn('não prova ausência', result['reason'])
        cache, job = self.preparation.allocate()
        command = self.preparation.command(cache, job, ['repo', 'list'], False)
        self.assertIn('--unshare-net', command)
        self.assertEqual(command[:4], ['bwrap', '--ro-bind', '/', '/'])
        self.assertNotIn('sudo', command)
        self.assertEqual(os.stat(job).st_mode & 0o777, 0o700)


if __name__ == '__main__':
    unittest.main()
