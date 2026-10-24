"""The native firewalld parser gates candidate zones before transaction writes."""
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import system_root as sr
from workstation_core import catalog, coverage, queries

TARGET = '/etc/firewalld/zones/tailscale.xml'
OTHER = '/etc/firewalld/zones/FedoraWorkstation.xml'
ZONE = b'<zone><service name="ssh"/></zone>\n'


def entry(path, data):
    return dict(path=path, group='network', mode='0o644', owner='root:root',
                sha256=hashlib.sha256(data).hexdigest(), content_b64=base64.b64encode(data).decode())


class Crash(BaseException):
    """A simulated abrupt process interruption, outside normal exception recovery."""


class FirewalldPreflightTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.calls, self.staged = [], []
        self.parser_result, self.parser_error = 0, None
        self.output = io.StringIO()
        self.env = sr.Env(self.root, run=self.command,
                          ids=lambda owner: (os.getuid(), os.getgid()), out=self.output)

    def command(self, argv, cwd=None, timeout=None):
        self.calls.append(argv)
        if argv[0] == '/usr/bin/bwrap':
            self.assertEqual(timeout, 30)
            for option in ('--unshare-all', '--new-session', '--die-with-parent', '--clearenv'):
                self.assertIn(option, argv)
            self.assertNotIn('--share-net', argv)
            self.assertNotIn('--bind', argv)
            self.assertEqual(argv[argv.index('--cap-drop') + 1], 'ALL')
            self.assertEqual(argv[argv.index('--uid') + 1], '0')
            self.assertEqual(argv[argv.index('--gid') + 1], '0')
            mounts = [argv[i + 1:i + 3] for i, word in enumerate(argv) if word == '--ro-bind']
            self.assertEqual(mounts[:2], [['/usr', '/usr'], ['/etc/protocols', '/etc/protocols']])
            self.assertEqual(len(mounts), 3)
            self.assertEqual(mounts[2][1], '/work')
            self.assertIn('/run', argv)
            self.assertEqual(argv[-5:], ['--', '/usr/bin/firewall-offline-cmd', '--system-config=/work',
                                         '--default-config=/usr/lib/firewalld', '--check-config'])
            work = Path(mounts[2][0])
            self.assertEqual(stat.S_IMODE(work.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE((work / 'zones').stat().st_mode), 0o700)
            files = {str(p.relative_to(work)): p.read_bytes() for p in work.rglob('*') if p.is_file()}
            self.assertEqual(files.pop('firewalld.conf'), b'DefaultZone=public\n')
            self.assertTrue(all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in work.rglob('*') if p.is_file()))
            self.staged.append((work, files))
            if self.parser_error:
                raise self.parser_error
            return SimpleNamespace(returncode=self.parser_result, stdout='PRIVATE_RULE', stderr='PRIVATE_RULE')
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    def payload(self):
        return dict(version=2, user='fixture', groups=['network'], files=[
            entry('/etc/app/first.conf', b'first'), entry(TARGET, ZONE), entry(OTHER, b'<zone/>\n')], actions=[])

    def test_selected_candidates_share_one_private_read_only_parser_before_destination_or_backup(self):
        errors, desired = sr.preflight(self.env, self.payload())
        self.assertEqual(errors, [])
        self.assertEqual(set(desired), {'/etc/app/first.conf', TARGET, OTHER})
        self.assertEqual(len(self.staged), 1)
        self.assertEqual(self.staged[0][1], {'zones/tailscale.xml': ZONE, 'zones/FedoraWorkstation.xml': b'<zone/>\n'})
        self.assertFalse(self.staged[0][0].exists())
        self.assertFalse(self.env.p('/etc').exists())
        self.assertFalse(self.env.p(sr.BACKUPS).exists())

    def test_native_rejection_missing_tool_and_timeout_block_every_write_without_rule_output(self):
        for result, error in [(1, None), (0, FileNotFoundError('PRIVATE_RULE')),
                              (0, sr.subprocess.TimeoutExpired('PRIVATE_RULE', 30))]:
            self.parser_result, self.parser_error = result, error
            with self.subTest(result=result, error=type(error).__name__), self.assertRaises(sr.StepError):
                sr.apply(self.env, self.payload())
            self.assertFalse(self.env.p('/etc').exists())
            self.assertFalse(self.env.p(sr.BACKUPS).exists())
            self.assertFalse(self.staged[-1][0].exists())
        self.assertIn('firewall-offline-cmd --check-config', self.output.getvalue())
        self.assertNotIn('PRIVATE_RULE', self.output.getvalue())

    def test_invalid_names_xml_entities_nul_and_bounds_fail_before_staging_or_commands(self):
        inputs = [{}, {TARGET: b'x' * (1024 * 1024 + 1)}, {TARGET: b'\0'}, {TARGET: b'<zone>'},
                  {TARGET: b'<!DOCTYPE zone [<!ENTITY value "expansion">]><zone>&value;</zone>'},
                  {TARGET: b'<!DOCTYPE zone SYSTEM "file:///etc/private"><zone/>'},
                  {TARGET: b'<?xml version="1.0"?><!DOCTYPE zone><zone/>'}]
        inputs += [{p: ZONE} for p in ('/etc/another/zone.xml', '/etc/firewalld/zones/../zone.xml',
                   '/etc/firewalld/zones/bad.name.xml', '/etc/firewalld/zones/' + 'a' * 18 + '.xml')]
        inputs += [{f'/etc/firewalld/zones/z{i}.xml': ZONE for i in range(33)},
                   {f'/etc/firewalld/zones/z{i}.xml': b'x' * (1024 * 1024) for i in range(5)}]
        with patch.object(sr.tempfile, 'TemporaryDirectory', side_effect=AssertionError('No staging')):
            for candidates in inputs:
                with self.subTest(names=list(candidates)):
                    self.assertFalse(sr.verify_firewalld_zones(self.env, candidates))
        self.assertFalse(self.calls)

    def test_invalid_zone_filename_is_rejected_by_preflight_instead_of_bypassing_validation(self):
        payload = self.payload()
        payload['files'][1]['path'] = '/etc/firewalld/zones/' + 'a' * 18 + '.xml'
        with self.assertRaises(sr.StepError):
            sr.apply(self.env, payload)
        self.assertFalse(self.env.p('/etc').exists())
        self.assertFalse(self.staged)

    def test_non_zone_files_do_not_acquire_a_parser_or_new_actions(self):
        payload = self.payload()
        payload['files'] = [entry('/etc/firewalld/firewalld.conf', b'fixture'),
                            entry('/etc/firewalld/zones/zone.xml.old', b'fixture')]
        with patch.object(sr, 'verify_firewalld_zones', side_effect=AssertionError('No zones')):
            errors, desired = sr.preflight(self.env, payload)
        self.assertFalse(errors)
        self.assertEqual(len(desired), 2)
        self.assertFalse(self.staged)

    def test_plan_uses_same_selected_sources_and_preview_claims_no_preflight(self):
        expected = {f['path']: system.wanted(f['path']) for f in system.files_for(['network'])
                    if sr.firewalld_zone_target(f['path'])}
        with patch.object(system, 'diff', return_value=[]), patch.object(system, 'predict', return_value=[]), \
                patch.object(system, 'last_transaction', return_value=None), \
                patch.object(sr, 'verify_firewalld_zones', return_value=False) as verify, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.plan(['network']), 1)
        self.assertEqual(verify.call_args.args[1], expected)
        self.assertIn('sem reload', output.getvalue())
        with patch.object(sr, 'verify_firewalld_zones', side_effect=AssertionError('Preview only')), \
                patch.object(system.subprocess, 'run', side_effect=AssertionError('Preview only')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(system.apply(['network'], dry=True), 0)
        self.assertFalse(json.loads(output.getvalue())['preflight_performed'])
        self.assertTrue(all('content_b64' not in row for row in json.loads(output.getvalue())['files']))

    def test_parser_prerequisites_are_explicit_reconstruction_requirements_without_installation(self):
        manifest = json.loads((system.ROOT / 'manifests/packages.json').read_text())
        self.assertIn('bubblewrap', manifest['grupos']['gestao']['pacotes'])
        self.assertTrue(manifest['grupos']['gestao']['omissao'])
        self.assertIn('firewalld', manifest['grupos']['desktop-base']['pacotes'])
        self.assertEqual(len([row for row in manifest['installed'] if row['name'] == 'bubblewrap']), 1)
        self.assertFalse(self.calls)

    def test_external_firewall_inputs_are_queryable_without_becoming_managed_or_inspected(self):
        with patch.object(sr.subprocess, 'run', side_effect=AssertionError('Offline catalog only')):
            data = catalog.build()
            parent = catalog.resolve(data, 'firewall')
            external = catalog.resolve(data, 'firewalld-platform')
            paths = coverage.paths(system.ROOT, data, resource='firewall')
            with self.assertRaisesRegex(ValueError, 'no declared HOME targets'):
                queries.home_plan_selection(system.ROOT, 'firewall')
        self.assertEqual((parent['manager'], parent['classification']), ('system', 'MANAGED'))
        self.assertEqual((external['manager'], external['classification']), ('external', 'EXTERNAL'))
        self.assertFalse(external['declarative'])
        self.assertIn(external['id'], catalog.members(data, parent['id']))
        references = [r for r in paths['external_locations'] if r['resource'] == external['id']]
        self.assertEqual({r['target'] for r in references}, set(external['configuration_locations']))
        self.assertTrue(all(r['source'] is None and r['manager'] == 'external' for r in references))
        self.assertEqual(parent['procedure'], external['procedure'])
        payload = system.transaction(['network'], compile_selinux=False)
        self.assertFalse({r['path'] for r in payload['files']} & set(external['configuration_locations']))
        self.assertEqual({r['path'] for r in payload['files'] if sr.firewalld_zone_target(r['path'])}, {TARGET, OTHER})

    def test_existing_private_backup_rollback_and_interruption_keep_existing_engine_contract(self):
        path = self.env.p(TARGET)
        path.parent.mkdir(parents=True)
        original = b'<zone><short>Private local fixture</short></zone>\n'
        path.write_bytes(original)
        path.chmod(0o600)
        self.assertEqual(sr.apply(self.env, self.payload()), 0)
        first = sr.last(self.env)
        self.assertEqual(path.read_bytes(), ZONE)
        backup = self.env.p(first['dir']) / 'files/etc/firewalld/zones/tailscale.xml'
        self.assertEqual(backup.read_bytes(), original)
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
        self.assertEqual(sr.rollback(self.env), 0)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        with patch.object(sr.Transaction, 'apply_actions', side_effect=Crash), self.assertRaises(Crash):
            sr.apply(self.env, self.payload())
        self.assertEqual(path.read_bytes(), ZONE)
        self.assertEqual(sr.recover(self.env), 0)
        self.assertEqual(path.read_bytes(), original)
        self.assertFalse(self.env.p('/etc/app/first.conf').exists())
        self.assertFalse(self.env.p(OTHER).exists())
        self.assertFalse(any(argv[0] in ('firewall-cmd', 'firewall-offline-cmd') for argv in self.calls))

    @unittest.skipUnless(shutil.which('bwrap') and shutil.which('firewall-offline-cmd'), 'native sandbox/parser unavailable')
    def test_native_parser_accepts_sources_and_rejects_unknown_service_invalid_port_and_shared_interface(self):
        candidates = {f['path']: system.wanted(f['path']) for f in system.files_for(['network'])
                      if sr.firewalld_zone_target(f['path'])}
        native = sr.Env(self.root)
        self.assertTrue(sr.verify_firewalld_zones(native, candidates))
        for data in (b'<zone><service name="sysworkspace-no-such-service"/></zone>',
                     b'<zone><port port="70000" protocol="tcp"/></zone>'):
            with self.subTest(data=data):
                self.assertFalse(sr.verify_firewalld_zones(native, {TARGET: data}))
        duplicate = b'<zone><interface name="fixture0"/></zone>'
        self.assertFalse(sr.verify_firewalld_zones(native, {TARGET: duplicate, OTHER: duplicate}))
        self.assertFalse(self.env.p('/etc').exists())


if __name__ == '__main__':
    unittest.main()
