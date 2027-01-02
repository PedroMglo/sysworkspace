"""Root adapter on a fake system; selected data, failure and legacy isolation."""
from copy import deepcopy
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from test_experience import git, synthetic_repository
import system_root
import packages
from workstation_core import package_execution as execution, package_review as reviews
from workstation_core.package_preparation import STATE, Request
from workstation_core.package_transactions import digest, inspect_directory, records_state
from workstation_core.experience.versioning import index_entry


class PackageExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='sysworkspace-package-root-')
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.home, self.root, self.target = base / 'account', base / 'repo', base / 'system'
        for path in (self.home, self.root, self.target):
            path.mkdir(mode=0o700)
        self.owner = reviews.Owner(os.getuid(), os.getgid(), self.home)
        self.manifest = dict(fedora=44, architecture='x86_64', grupos={'apps': dict(pacotes=['example'], omissao=False)},
                             manual_packages=[], requirements={}, sistema=[], installed=[], comandos={})
        self.metadata = dict(schema=1, package_domains={'apps': 'packages'})
        self.capture = dict(schema=1, packages=[dict(pattern='kernel(?:-.*)?', kind='base')])
        (self.root / 'manifests').mkdir()
        for relative, data in zip(reviews.AUTHORITIES, (self.manifest, self.metadata, self.capture)):
            (self.root / relative).write_text(json.dumps(data, indent=2) + '\n')
        self.revision = synthetic_repository(self.root, reviews.AUTHORITIES)
        self.directory = self.home / STATE / 'plans' / uuid.uuid4().hex
        self.directory.mkdir(parents=True, mode=0o700)
        self.directory.parent.chmod(0o700)
        self.directory.parent.parent.chmod(0o700)
        (self.directory / 'transaction/packages').mkdir(parents=True, mode=0o700)
        self.raw = dict(version='1.0', rpms=[dict(nevra='example-1-1.noarch', action='Install', reason='User',
                        repo_id='@stored_transaction(fedora)', package_path='./packages/example-1-1.noarch.rpm')])
        (self.directory / 'transaction/transaction.json').write_text(json.dumps(self.raw))
        (self.directory / 'transaction/packages/example-1-1.noarch.rpm').write_bytes(b'fake selected RPM')
        self.inspect = lambda path: 'example-0:1-1.noarch'
        self.before = ['distribution-base-0:1-1.noarch']
        self.records = list(self.before)
        self.request = Request('example', 'fedora', 'example-0:1-1.noarch')
        native = dict(schema=1, operation='install-global-rpm', status='prepared',
            preparation_directory=str(self.directory), request=self.request.data(),
            inspection=inspect_directory(self.directory / 'transaction', 'example', 'fedora', inspect_rpm=self.inspect),
            rpm_state=records_state(self.before), captured_at='2026-10-25T00:00:00+00:00')
        self.native = dict(native, token=digest({k: v for k, v in native.items() if k != 'captured_at'}))
        context = dict(schema=1, checkout=str(self.root), revision=self.revision,
            engine_sha256=reviews.engine_fingerprint(),
            package_manifest_sha256=hashlib.sha256((self.root / reviews.AUTHORITIES[0]).read_bytes()).hexdigest(),
            package_index=index_entry(self.root, reviews.AUTHORITIES[0]), profile='original',
            intent='permanent', group='apps', version_policy='exact', purpose='Personal application')
        for name, value in (('plan.json', self.native), ('context.json', context)):
            (self.directory / name).write_text(json.dumps(value))
            (self.directory / name).chmod(0o600)
        self.env = system_root.Env(root=self.target)
        self.calls = []
        self.native_code = 0
        self.signature_ok = True
        self.race = None
        self.record_guards = 0
        self.record_busy = False
        self.record_race = None
        for target, value in [('freedesktop_os_release', dict(ID='fedora', VERSION_ID='44')), ('machine', 'x86_64')]:
            mock = patch('workstation_core.package_review.platform.' + target, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)

    def run_native(self, argv, **kwargs):
        self.calls.append(argv)
        if argv[0] == '/usr/bin/rpm':
            text = ''.join(row.rsplit('-', 2)[0] + '\t' + '-'.join(row.rsplit('-', 2)[1:]) + '\n' for row in self.records)
            return subprocess.CompletedProcess(argv, 0, text.encode(), b'')
        if argv[0] == '/usr/bin/rpmkeys':
            if self.race:
                self.race()
            return subprocess.CompletedProcess(argv, 0 if self.signature_ok else 1, b'', b'private native diagnostic')
        if argv[0] == '/usr/bin/dnf5':
            self.assertIn('--setopt=localpkg_gpgcheck=True', argv)
            self.assertFalse(any('ignore-' in part or 'skip-' in part or 'nogpgcheck' in part for part in argv))
            if self.native_code == 0:
                self.records.append('example-0:1-1.noarch')
            return subprocess.CompletedProcess(argv, self.native_code)
        raise AssertionError('Unexpected command')

    def review(self):
        return reviews.review(self.owner, self.directory, root=self.target,
            state_reader=lambda: records_state(self.records), inspect_rpm=self.inspect)

    def execute(self, plan=None, ack=False):
        plan = plan or self.review()
        return execution.execute(system_root, self.env, self.owner, self.directory, plan['token'], ack,
            run=self.run_native, inspect_rpm=self.inspect, native_locked=self.record_guard,
            native_locations=lambda *args, **kwargs: dict(schema=1, dnf_persistdir='/var/lib/dnf',
                rpm_lock='/usr/lib/sysimage/rpm/.rpm.lock',
                runtime_rpms=['dnf5-0:5-1.x86_64', 'libdnf5-0:5-1.x86_64', 'python3-libdnf5-0:5-1.x86_64', 'rpm-libs-0:6-1.x86_64']))

    @contextmanager
    def record_guard(self, root, values):
        with self.assertRaises(system_root.StepError), system_root.locked(self.env):
            pass
        self.record_guards += 1
        if self.record_busy:
            raise ValueError('Native lock busy')
        if self.record_race:
            self.record_race()
        yield

    def test_interrupted_applied_marker_is_finalized_without_replaying_dnf(self):
        from workstation_core import package_history
        plan = self.review()
        original = system_root.write_json
        active = self.env.p(execution.ACTIVE)
        def fail(path, value, mode=0o644):
            if path == active and value.get('status') == 'applied':
                raise OSError('Fixture final marker failure')
            return original(path, value, mode)
        with patch.object(system_root, 'write_json', side_effect=fail), self.assertRaises(OSError):
            self.execute(plan)
        journal = self.env.p(execution.STATE) / self.directory.name / 'journal.json'
        before = journal.read_bytes()
        self.assertEqual(json.loads(before)['status'], 'applied')
        self.assertTrue(package_history.operation(journal, self.owner.uid, root=self.target)['requires_review'])
        with self.assertRaisesRegex(ValueError, 'Finalizar'):
            execution.completed_installation(self.owner, journal, root=self.target)
        with self.assertRaises(system_root.StepError):
            system_root.package_guard(self.env)
        result = self.execute(plan)
        self.assertEqual(result['status'], 'already-applied')
        self.assertTrue(result['operation_records_changed'])
        self.assertTrue(result['verified'])
        self.assertFalse(result['machine_changed'])
        self.assertEqual(result['finalization'], 'finished')
        self.assertEqual(journal.read_bytes(), before)
        self.assertEqual(json.loads(active.read_text())['status'], 'applied')
        system_root.package_guard(self.env)
        self.assertEqual(execution.completed_installation(self.owner, journal, root=self.target)['record']['status'], 'applied')
        self.assertFalse(self.execute(plan)['operation_records_changed'])
        self.assertEqual(self.record_guards, 1)
        self.assertEqual(sum(cmd[0] == '/usr/bin/dnf5' for cmd in self.calls), 1)

    def test_applied_retry_preserves_another_or_absent_active_marker(self):
        plan = self.review()
        self.execute(plan)
        active = self.env.p(execution.ACTIVE)
        other = dict(operation_id='e' * 32, status='needs-review')
        active.write_text(json.dumps(other))
        self.assertFalse(self.execute(plan)['operation_records_changed'])
        self.assertEqual(json.loads(active.read_text()), other)
        active.unlink()
        self.assertFalse(self.execute(plan)['operation_records_changed'])
        self.assertFalse(active.exists())
        self.assertEqual(self.record_guards, 0)
        self.assertEqual(sum(cmd[0] == '/usr/bin/dnf5' for cmd in self.calls), 1)

    def test_busy_or_changed_native_state_blocks_applied_marker_finalization(self):
        plan = self.review()
        self.execute(plan)
        active = self.env.p(execution.ACTIVE)
        active.write_text(json.dumps(dict(operation_id=self.directory.name, status='running')))
        before = active.read_bytes()
        self.record_busy = True
        with self.assertRaisesRegex(ValueError, 'busy'):
            self.execute(plan)
        self.record_busy = False
        self.record_race = lambda: self.records.append('concurrent-installation-0:1-1.noarch')
        with self.assertRaisesRegex(ValueError, 'finalização'):
            self.execute(plan)
        self.assertEqual(active.read_bytes(), before)
        self.assertEqual(sum(cmd[0] == '/usr/bin/dnf5' for cmd in self.calls), 1)

    def test_selected_installation_records_actual_outcome_and_idempotent_repeat(self):
        personal = self.home / 'personal'
        personal.write_text('keep')
        legacy = self.env.p(system_root.STATE) / 'last.json'
        legacy.parent.mkdir(parents=True)
        legacy.write_text(json.dumps(dict(status='done', dir='/old/transaction')))
        before_legacy = legacy.read_bytes()
        plan = self.review()
        result = self.execute(plan)
        self.assertEqual(result['status'], 'applied')
        self.assertTrue(result['verified'])
        self.assertTrue(result['machine_changed'])
        self.assertEqual(result['versioning'], 'pending')
        self.assertEqual(legacy.read_bytes(), before_legacy)
        self.assertEqual(personal.read_text(), 'keep')
        journal = json.loads(Path(result['journal']).read_text())
        self.assertEqual(journal['kind'], 'native-rpm-operation')
        self.assertNotIn('purpose', journal)
        result = self.execute(plan)
        self.assertEqual(result['status'], 'already-applied')
        self.assertFalse(result['machine_changed'])
        self.assertEqual(sum(cmd[0] == '/usr/bin/dnf5' for cmd in self.calls), 1)

    def test_authentication_delay_source_or_index_change_invalidates_without_installing(self):
        plan = self.review()
        self.race = lambda: (self.root / reviews.AUTHORITIES[1]).write_text('{}')
        with self.assertRaisesRegex(ValueError, 'revisão mudou'):
            self.execute(plan)
        self.assertFalse(any(cmd[0] == '/usr/bin/dnf5' for cmd in self.calls))

    def test_new_container_runtime_installation_needs_explicit_critical_ack(self):
        self.metadata['package_domains']['apps'] = 'containers'
        (self.root / reviews.AUTHORITIES[1]).write_text(json.dumps(self.metadata))
        plan = self.review()
        self.assertEqual(plan['critical'][0]['domain'], 'containers')
        with self.assertRaisesRegex(ValueError, 'críticos'):
            self.execute(plan)
        self.assertFalse(any(cmd[0] == '/usr/bin/dnf5' for cmd in self.calls))
        outcome = self.execute(plan, ack=True)
        self.assertEqual(outcome['status'], 'applied')
        self.assertTrue(json.loads(Path(outcome['journal']).read_text())['critical_acknowledged'])

    def test_package_source_changed_after_preparation_is_refused(self):
        plan = self.review()
        path = self.root / reviews.AUTHORITIES[0]
        path.write_text(path.read_text() + '\n')
        with self.assertRaisesRegex(ValueError, 'manifesto mudou'):
            self.execute(plan)

    def test_offline_update_is_preserved_and_blocks_native_execution(self):
        state = self.target / reviews.OFFLINE_STATE
        state.parent.mkdir(parents=True)
        body = '[offline-transaction-state]\nstatus = "download-complete"\nstate_version=2\n'
        state.write_text(body)
        plan = self.review()
        self.assertFalse(plan['ready'])
        self.assertEqual(plan['offline'], dict(pending=True, status='download-complete'))
        with self.assertRaisesRegex(ValueError, 'offline'):
            self.execute(plan)
        self.assertEqual(state.read_text(), body)
        self.assertTrue(all(cmd[0] == '/usr/bin/rpm' and '-qa' in cmd for cmd in self.calls))

    def test_offline_permission_failure_is_unknown_not_absence(self):
        original = Path.lstat
        def restricted(path, *args, **kwargs):
            if str(path) == str(self.target / reviews.OFFLINE_STATE):
                raise PermissionError('private native state')
            return original(path, *args, **kwargs)
        with patch.object(Path, 'lstat', restricted):
            self.assertEqual(reviews.offline_state(self.target), dict(pending=True, status='unavailable'))

    def test_native_etc_offline_marker_blocks_work_without_dnf_state(self):
        packages = self.target / 'staged'
        packages.mkdir()
        marker = self.target / 'etc/system-update'
        marker.parent.mkdir(exist_ok=True)
        marker.symlink_to(packages, target_is_directory=True)

        plan = self.review()
        self.assertEqual(plan['offline'], dict(pending=True, status='scheduled'))
        self.assertFalse(plan['ready'])
        with self.assertRaisesRegex(ValueError, 'offline'):
            self.execute(plan)
        self.assertEqual(marker.readlink(), packages)
        self.assertTrue(all(cmd[0] == '/usr/bin/rpm' and '-qa' in cmd for cmd in self.calls))

    def test_offline_state_with_unsupported_types_still_blocks_native_execution(self):
        path = self.target / reviews.OFFLINE_STATE
        path.parent.mkdir(parents=True)
        for data in ('offline-transaction-state = "ready"\n',
                     '[offline-transaction-state]\nstatus = ["ready"]\n'):
            with self.subTest(data=data):
                path.write_text(data)
                self.assertEqual(reviews.offline_state(self.target), dict(pending=True, status='unknown'))
                self.assertFalse(self.review()['ready'])

    def test_another_staged_manifest_version_is_not_replaced_or_applied(self):
        plan = self.review()
        path = self.root / reviews.AUTHORITIES[0]
        original = path.read_bytes()
        path.write_bytes(original + b'\n')
        git(self.root, 'add', '--', reviews.AUTHORITIES[0])
        path.write_bytes(original)
        index = (self.root / '.git/index').read_bytes()
        with self.assertRaisesRegex(ValueError, 'staged'):
            self.execute(plan)
        self.assertEqual((self.root / '.git/index').read_bytes(), index)

    def test_critical_scope_needs_specific_acknowledgement(self):
        path = self.root / reviews.AUTHORITIES[1]
        data = deepcopy(self.metadata)
        data['package_domains']['apps'] = 'networking'
        path.write_text(json.dumps(data))
        plan = self.review()
        self.assertEqual(plan['critical'][0]['package'], 'example')
        with self.assertRaisesRegex(ValueError, 'críticos'):
            self.execute(plan)
        self.assertEqual(self.execute(plan, ack=True)['status'], 'applied')

    def test_untrusted_signature_never_starts_dnf_or_imports_a_key(self):
        self.signature_ok = False
        with self.assertRaisesRegex(ValueError, 'assinatura'):
            self.execute()
        self.assertFalse(any(cmd[0] == '/usr/bin/dnf5' or '--import' in cmd for cmd in self.calls))
        signature = next(cmd for cmd in self.calls if cmd[0] == '/usr/bin/rpmkeys')
        self.assertIn('_pkgverify_level all', signature)

    def test_native_failure_never_claims_machine_unchanged_or_automatic_rollback(self):
        self.native_code = 1
        result = self.execute()
        self.assertEqual(result['status'], 'needs-review')
        self.assertIsNone(result['machine_changed'])
        self.assertFalse(result['verified'])
        with self.assertRaisesRegex(system_root.StepError, 'pendente'):
            system_root.package_guard(self.env)
        self.assertNotIn('private native diagnostic', json.dumps(result))

    def test_wrong_home_links_and_corrupt_review_refused(self):
        plan = self.review()
        with self.assertRaises(ValueError):
            execution.execute(system_root, self.env, reviews.Owner(os.getuid(), os.getgid(), self.root),
                              self.directory, plan['token'], run=self.run_native, inspect_rpm=self.inspect)
        (self.directory / 'execution.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'revisão'):
            self.execute(plan)

    def test_same_legacy_system_lock_serializes_native_package_writes(self):
        plan = self.review()
        with system_root.locked(self.env), self.assertRaises(system_root.StepError):
            self.execute(plan)
        self.assertFalse(any(cmd[0] == '/usr/bin/dnf5' for cmd in self.calls))

    def test_pending_native_operation_blocks_new_legacy_file_apply_before_preflight(self):
        self.native_code = 1
        self.execute()
        with patch('system_root.preflight', side_effect=AssertionError('Pending native operation bypassed')):
            with self.assertRaisesRegex(system_root.StepError, 'pendente'):
                system_root.apply(self.env, {})

    def test_unreadable_native_record_is_not_treated_as_no_pending_operation(self):
        active = self.env.p(execution.ACTIVE)
        active.parent.mkdir(parents=True)
        active.write_text('{')
        with patch('system_root.preflight', side_effect=AssertionError('Malformed native record ignored')):
            with self.assertRaisesRegex(system_root.StepError, 'ilegível'):
                system_root.apply(self.env, {})

    def test_request_cannot_claim_another_version_than_the_stored_rpm(self):
        native = deepcopy(self.native)
        native['request']['candidate'] = 'example-0:2-1.noarch'
        native['token'] = digest({k: v for k, v in native.items() if k not in ('token', 'captured_at')})
        (self.directory / 'plan.json').write_text(json.dumps(native))
        with self.assertRaisesRegex(ValueError, 'escolha explícita'):
            self.review()

    def test_code_update_after_preparation_invalidates_before_authentication_or_native_write(self):
        with patch('workstation_core.package_review.engine_fingerprint', return_value='changed-code'), \
                self.assertRaisesRegex(ValueError, 'código do gestor mudou'):
            self.review()
        self.assertEqual(self.calls, [])


class PackageBridgeTests(unittest.TestCase):
    def test_only_explicit_scoped_apply_invokes_native_sudo_and_returns_structured_outcome(self):
        outcome = dict(schema=1, status='applied', verified=True, machine_changed=True)
        def runner(argv, **kwargs):
            self.assertEqual(argv[:4], ['/usr/bin/sudo', '/usr/bin/python3', '-I', str(packages.ROOT / 'scripts/system_root.py')])
            self.assertIn('package-apply', argv)
            self.assertIn('--ack-critical', argv)
            self.assertNotIn('--force', argv)
            self.assertIsNone(kwargs['stderr'])  # Native prompt is not captured.
            return subprocess.CompletedProcess(argv, 0, json.dumps(outcome))
        self.assertEqual(packages.apply_prepared('/exact/operation', 'a' * 64, True, run=runner), outcome)

    def test_bad_token_never_authenticates_and_unverified_native_output_stays_unknown(self):
        with self.assertRaises(ValueError):
            packages.apply_prepared('/exact/operation', '--bad', run=lambda *a, **k: self.fail('Unexpected sudo'))
        outcome = packages.apply_prepared('/exact/operation', 'a' * 64,
            run=lambda *a, **k: subprocess.CompletedProcess([], 2, 'unstructured native output'))
        self.assertEqual(outcome['status'], 'outcome-unknown')
        self.assertIsNone(outcome['machine_changed'])


@unittest.skipUnless(all(shutil.which(name) for name in ('dnf5', 'rpmbuild', 'bwrap', 'gpg', 'gpgconf')),
                     'Native root adapter integration requires Fedora tools')
class NativePackageExecutionTests(unittest.TestCase):
    def test_real_root_adapter_installs_signed_packages_only_in_disposable_namespace(self):
        from functools import partial
        from dnf_fixtures import DnfFixture
        from workstation_core.package_preparation import Preparation
        from workstation_core.package_transactions import rpm_records
        fixture = DnfFixture(signed=True)
        self.addCleanup(fixture.close)
        case = PackageExecutionTests('test_selected_installation_records_actual_outcome_and_idempotent_repeat')
        case.setUp()
        self.addCleanup(case.doCleanups)
        def sandbox(command, **kwargs):
            return subprocess.run(fixture.sandbox(command, writable=[case.home, case.root, case.target], root_user=True), **kwargs)
        capability = sandbox(['/usr/bin/true'], capture_output=True)
        if capability.returncode:
            self.skipTest('Root user namespace unavailable')
        imported = sandbox(['/usr/bin/rpmkeys', '--root', str(case.target), '--import', str(fixture.root / 'fixture-public-key.asc')], capture_output=True)
        self.assertEqual(imported.returncode, 0)
        preparation = Preparation(case.home, runner=partial(fixture.run, installroot=case.target, writable=[case.target]),
            state_reader=lambda: records_state(rpm_records(root=case.target, run=sandbox)))
        native = preparation.prepare(Request(fixture.application, 'fixture', fixture.application + '-0:1-1.noarch'), download=True)
        self.assertEqual(native['status'], 'prepared')
        context = json.loads((case.directory / 'context.json').read_text())
        directory = Path(native['preparation_directory'])
        preparation.save_context(directory, context)
        plan = reviews.review(case.owner, directory, root=case.target,
            state_reader=lambda: records_state(rpm_records(root=case.target, run=sandbox)))
        self.assertTrue(plan['ready'])
        script = '''import sys,json
sys.path.insert(0,sys.argv[1])
from pathlib import Path
import system_root
from workstation_core.package_review import Owner
from workstation_core.package_execution import execute,completed_installation
result=execute(system_root,system_root.Env(root=sys.argv[3]),Owner(0,0,Path(sys.argv[2])),Path(sys.argv[4]),sys.argv[5])
proof=completed_installation(Owner(0,0,Path(sys.argv[2])),result['journal'],root=Path(sys.argv[3]))
result['intent_bound']=proof['context']['intent']=='permanent'
print(json.dumps(result))
'''
        command = ['/usr/bin/python3', '-I', '-c', script, str(Path(__file__).resolve().parents[1] / 'scripts'),
                   str(case.home), str(case.target), str(directory), plan['token']]
        installed = sandbox(command, capture_output=True, timeout=60)
        self.assertEqual(installed.returncode, 0, installed.stderr.decode()[-1500:])
        result = json.loads(installed.stdout)
        self.assertEqual(result['status'], 'applied', result)
        self.assertTrue(result['verified'])
        self.assertTrue(result['intent_bound'])
        repeated = sandbox(command, capture_output=True, timeout=60)
        self.assertEqual(repeated.returncode, 0, repeated.stderr.decode()[-1500:])
        self.assertEqual(json.loads(repeated.stdout)['status'], 'already-applied')
        records = rpm_records(root=case.target, run=sandbox)
        self.assertIn(fixture.application + '-0:1-1.noarch', records)
        self.assertIn(fixture.dependency + '-0:1-1.noarch', records)
        self.assertEqual(subprocess.run(['/usr/bin/rpm', '-q', fixture.application], capture_output=True).returncode, 1)


if __name__ == '__main__':
    unittest.main()
