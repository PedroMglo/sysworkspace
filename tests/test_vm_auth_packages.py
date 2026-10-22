"""Signed, offline prerequisites never become a host or general RPM installer."""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'automation/testing'))
import fedora_vm
import vm_auth_packages as auth
import vm_common as vm
import vm_guest as guest
import vm_runtime as runtime

RUN_ID = '3' * 32
BASE = ['base-system\t0:1-1.fc44.x86_64']


@contextlib.contextmanager
def fixture(existing=(), api=auth):
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        document = json.loads((vm.ROOT / 'automation/testing' / api.MANIFEST).read_text())
        blobs = {}
        for value in document['packages']:
            raw = (value['name'] + ' public fixture').encode()
            value.update(size=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            target = root / 'local' / api.STAGING / value['filename']
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            blobs[value['filename']] = raw
        path = root / 'automation/testing' / api.MANIFEST
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(document))
        values = document['packages']
        current = set(BASE) | {api.expected(v) for v in values if v['name'] in existing}
        calls = []
        fail = {'install': False, 'signature': False, 'identity': False}

        def execute(argv):
            calls.append(argv)
            if '-qa' in argv:
                return '\n'.join(sorted(current)) + '\n'
            if '-qp' in argv:
                value, = [v for v in values if v['filename'] == Path(argv[-1]).name]
                return 'outside-pinned-scope\t0:1-1.fc44.x86_64\n' if fail['identity'] else api.expected(value) + '\n'
            if '--checksig' in argv:
                if Path(argv[-1]).read_bytes() != blobs[Path(argv[-1]).name]:
                    raise AssertionError('Signature must verify a pinned private snapshot')
                if fail['signature']:
                    return 'digest only'
                return 'key fingerprint: abcd: OK'
            if argv[0] == '/usr/bin/dnf':
                assert '--disablerepo=*' in argv
                assert api.protect(BASE + [api.expected(v) for v in values if v['name'] in existing]) in argv
                if 'install' in argv:
                    assert '--setopt=localpkg_gpgcheck=1' in argv
                    assert '--setopt=install_weak_deps=False' in argv
                    snapshots = argv[argv.index('install') + 1:]
                    assert len(snapshots) == len(api.NAMES)
                    assert all(Path(p).read_bytes() == blobs[Path(p).name] for p in snapshots)
                    assert all(stat.S_IMODE(Path(p).stat().st_mode) == 0o600 for p in snapshots)
                    if fail['install']:
                        current.add(api.expected(values[0]))
                        raise ValueError('simulated partial guest package transaction')
                    current.update(api.expected(v) for v in values)
                elif 'remove' in argv:
                    assert '--setopt=clean_requirements_on_remove=False' in argv
                    names = argv[argv.index('remove') + 1:]
                    current.difference_update(row for row in list(current) if row.split('\t')[0] in names)
                else:
                    raise AssertionError('Only offline install/remove is allowed')
                return ''
            raise AssertionError('Unexpected guest command: ' + repr(argv))

        with patch.object(guest, 'ROOT', root), patch.object(api, 'JOURNAL', root / 'private/packages.json'), \
                patch.object(guest, 'guard') as guard, patch.object(guest, 'execute', side_effect=execute), \
                patch.object(vm, 'environment', return_value={'signer_fingerprint': 'ABCD'}):
            yield root, values, current, calls, fail, guard


class AuthenticationPackageTests(TestCase):
    def test_all_entrypoints_refuse_host_before_any_manifest_file_or_command(self):
        with patch.object(auth, 'packages', side_effect=AssertionError('No reads')), \
                patch.object(vm, 'safe', side_effect=AssertionError('No path reads')), \
                patch.object(guest, 'execute', side_effect=AssertionError('No process')):
            for action in (auth.install, auth.rollback, auth.module_check):
                with self.subTest(action=action.__name__), self.assertRaisesRegex(ValueError, 'only runs'):
                    action(RUN_ID)

    def test_manifest_has_fixed_architecture_packages_and_cannot_expand_shared_runtime(self):
        original = json.loads((vm.ROOT / 'automation/testing/authentication-packages.json').read_text())
        for field, bad in [('name', 'pamu2fcfg'), ('evra', '0:1-1.fc44.i686'),
                           ('url', 'https://example.com/private'), ('filename', '../private.rpm'),
                           ('size', True), ('sha256', 'unverified')]:
            with fixture() as (root, *_):
                doc = copy.deepcopy(original)
                doc['packages'][0][field] = bad
                (root / 'automation/testing/authentication-packages.json').write_text(json.dumps(doc))
                with self.subTest(field=field), self.assertRaises(ValueError):
                    auth.packages(root)
        with fixture() as (root, values, *_):
            for bad in (dict(schema=True, packages=values), dict(schema=1, packages=values[::-1]),
                        dict(schema=1, packages=values + values[:1]), dict(schema=1, packages=None)):
                (root / 'automation/testing/authentication-packages.json').write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    auth.packages(root)
            (root / 'automation/testing/runtime-packages.json').write_text(json.dumps(original))
            with self.assertRaises(ValueError):
                runtime.packages(root)

    def test_complete_bundle_hash_signature_and_safe_paths_precede_checkpoint_and_dnf(self):
        for kind in ('hash', 'signature', 'identity', 'symlink'):
            with self.subTest(kind=kind), fixture() as (root, values, _, calls, fail, _):
                source = root / 'local/authentication-rpms' / values[-1]['filename']
                if kind == 'hash':
                    source.write_bytes(b'bad')
                elif kind == 'symlink':
                    source.unlink()
                    source.symlink_to(root / 'private.rpm')
                else:
                    fail[kind] = True
                with self.assertRaises(ValueError):
                    auth.install(RUN_ID)
                self.assertFalse(auth.JOURNAL.exists())
                self.assertFalse(any(c[0] == '/usr/bin/dnf' for c in calls))

    def test_bootstrap_idempotence_and_recovery_preserve_existing_package_and_full_baseline(self):
        with fixture(existing=('libcbor',)) as (root, values, current, calls, _, guard):
            baseline = set(current)
            first = auth.install(RUN_ID)
            self.assertTrue(first['changed'])
            self.assertEqual(first['added_packages'], ['libfido2', 'pam-u2f', 'pamtester'])
            self.assertFalse(auth.install(RUN_ID)['changed'])
            self.assertEqual(sum(c[0] == '/usr/bin/dnf' and 'install' in c for c in calls), 1)
            result = auth.rollback(RUN_ID)
            self.assertEqual(result['removed_only_added_packages'], ['libfido2', 'pam-u2f', 'pamtester'])
            self.assertEqual(current, baseline)
            self.assertTrue(auth.rollback(RUN_ID)['original_package_inventory_restored'])
            self.assertEqual(sum(c[0] == '/usr/bin/dnf' and 'remove' in c for c in calls), 1)
            self.assertFalse(list((root / 'local/authentication-rpms').iterdir()))
            self.assertTrue(all(call.args == (RUN_ID,) and call.kwargs == {'root_phase': True}
                                for call in guard.call_args_list))
            with self.assertRaises(ValueError):
                auth.install(RUN_ID)

    def test_no_upgrades_or_independent_rpm_changes_are_reconciled(self):
        with fixture() as (_, _, current, calls, *_):
            current.add('libfido2\t0:0.1-1.fc44.x86_64')
            with self.assertRaisesRegex(ValueError, 'different version'):
                auth.install(RUN_ID)
            self.assertFalse(any(c[0] == '/usr/bin/dnf' for c in calls))
        for stage in ('installed', 'rolled-back', 'reinstalled'):
            with self.subTest(stage=stage), fixture() as (_, values, current, calls, *_):
                auth.install(RUN_ID)
                if stage != 'installed':
                    auth.rollback(RUN_ID)
                current.add(auth.expected(values[-1]) if stage == 'reinstalled'
                            else 'independent\t0:1-1.fc44.x86_64')
                previous = len(calls)
                with self.assertRaisesRegex(ValueError, 'after recovery' if stage == 'reinstalled' else 'independently'):
                    auth.rollback(RUN_ID)
                self.assertFalse(any(c[0] == '/usr/bin/dnf' for c in calls[previous:]))

    def test_prepared_partial_transaction_can_remove_only_its_added_subset(self):
        with fixture() as (_, values, current, _, fail, _):
            fail['install'] = True
            with self.assertRaisesRegex(ValueError, 'partial'):
                auth.install(RUN_ID)
            self.assertEqual(json.loads(auth.JOURNAL.read_text())['phase'], 'prepared')
            self.assertIn(auth.expected(values[0]), current)
            result = auth.rollback(RUN_ID)
            self.assertEqual(result['removed_only_added_packages'], ['libcbor'])
            self.assertEqual(current, set(BASE))

    def test_checkpoint_identity_mode_symlink_and_baseline_version_fail_closed(self):
        for kind in ('run-id', 'mode', 'symlink', 'version'):
            with self.subTest(kind=kind), fixture() as (root, _, _, calls, *_):
                auth.install(RUN_ID)
                data = json.loads(auth.JOURNAL.read_text())
                if kind == 'mode':
                    auth.JOURNAL.chmod(0o644)
                elif kind == 'symlink':
                    auth.JOURNAL.unlink()
                    auth.JOURNAL.symlink_to(root / 'unrelated-private')
                else:
                    if kind == 'run-id':
                        data['run_id'] = '4' * 32
                    else:
                        data['before'] = sorted(data['before'] + ['libfido2\t0:0.1-1.fc44.x86_64'])
                    auth.JOURNAL.write_text(json.dumps(data))
                before = len(calls)
                with self.assertRaises(ValueError):
                    auth.rollback(RUN_ID)
                self.assertEqual(len(calls), before)

    def test_module_check_verifies_hash_and_loader_symbols_without_pam_calls(self):
        with tempfile.TemporaryDirectory() as directory:
            module = Path(directory) / 'pam_u2f.so'
            raw = b'public module fixture'
            module.write_bytes(raw)
            native_stat = Path.stat

            def metadata(path, *args, **kwargs):
                if path == module:
                    info = list(native_stat(path, *args, **kwargs))
                    info[0], info[4] = stat.S_IFREG | 0o644, 0
                    return os.stat_result(info)
                return native_stat(path, *args, **kwargs)

            def execute(argv):
                if argv[0] == '/usr/bin/rpm':
                    return 'A\t8\nF\t' + str(module) + '\t' + hashlib.sha256(raw).hexdigest() + '\n'
                if argv[0] == '/usr/bin/python3':
                    self.assertIn('ctypes.CDLL', argv[-1])
                    self.assertNotIn('pam_start', argv[-1])
                    self.assertNotIn('pam_authenticate(', argv[-1])
                    self.assertNotIn('pam_sm_authenticate(', argv[-1])
                else:
                    self.assertEqual(argv[:2], ['matchpathcon', '-V'])
                return ''

            with patch.object(guest, 'guard'), patch.object(auth, 'MODULE', module), \
                    patch.object(Path, 'stat', metadata), patch.object(guest, 'execute', side_effect=execute):
                result = auth.module_check(RUN_ID)
                self.assertTrue(result['native_loader_resolved_symbols'])
                self.assertFalse(result['pam_authentication_invoked'])
                module.write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    auth.module_check(RUN_ID)

    def test_preview_exposes_auth_bundle_without_fetch_or_changing_other_scenarios(self):
        with patch.object(fedora_vm, 'credentials_and_seed', side_effect=AssertionError('No credentials')), \
                patch.object(auth, 'prepare', side_effect=AssertionError('No prepare')), \
                patch.object(vm, 'run', side_effect=AssertionError('No process')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'authentication']), 0)
        plan = json.loads(output.getvalue())
        self.assertFalse(plan['execute'])
        self.assertEqual([p['name'] for p in plan['scenario_package_artifacts']], list(auth.NAMES))
        with patch.object(auth, 'packages', side_effect=AssertionError('No authentication data')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fedora_vm.main(['--scenario', 'journald']), 0)
        self.assertEqual(json.loads(output.getvalue())['scenario_package_artifacts'], [])

    def test_host_preparation_requires_artifacts_before_download_or_signature_without_fetch(self):
        with fixture() as (root, *_), patch.object(vm, 'fetch') as fetch, patch.object(vm, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'missing'):
                auth.prepare(root, root / 'cache')
            fetch.assert_not_called()
            run.assert_not_called()

    def test_missing_auth_bundle_stops_controller_before_keys_or_vm_launch(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(fedora_vm, 'ROOT', Path(directory)), \
                patch.object(fedora_vm.os, 'geteuid', return_value=1000), \
                patch.object(fedora_vm, 'export_index', return_value='a' * 40), \
                patch.object(vm, 'verified_base', return_value=Path('/public/image')), \
                patch.object(runtime, 'prepare', return_value=[]), \
                patch.object(auth, 'prepare', side_effect=ValueError('Pinned authentication RPM missing')), \
                patch.object(vm, 'run', return_value='b' * 40), \
                patch.object(fedora_vm, 'credentials_and_seed') as keys, \
                patch.object(fedora_vm.subprocess, 'Popen') as launch, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(fedora_vm.main(['--scenario', 'authentication', '--run', '--accel', 'tcg']), 1)
        keys.assert_not_called()
        launch.assert_not_called()


if __name__ == '__main__':
    main()
