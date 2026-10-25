"""Read-only adapter boundaries and non-interactive CLI classification contract."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
import test_experience_analysis as fixtures
from workstation_core.experience import cli
from workstation_core.experience.model import Context
from workstation_core.experience.observations import DEFERRED_PROBES, Observations, Unavailable, dns_servers, power_profile
from workstation_core.experience.read_service import ReadService

ROOT = Path(__file__).resolve().parents[1]


class AnalysisAdapterTests(unittest.TestCase):
    def setUp(self):
        self.service = ReadService(Context(ROOT, Path.home().absolute()))
        self.observations = Observations(self.service)

    def test_automatic_queries_do_not_invoke_firewalld_or_effective_ssh_and_zone_verifier(self):
        with patch('workstation_core.audit.probes', side_effect=AssertionError('Unrequested probe')), \
                patch('workstation_core.verification.observe', side_effect=AssertionError('Unrequested verifier')):
            for name in DEFERRED_PROBES:
                with self.assertRaises(Unavailable):
                    self.observations.probe(name)
            with self.assertRaises(Unavailable):
                self.observations.verify(dict(verifier='zone'))

    def test_power_profile_neither_activates_service_nor_allows_interactive_authorization(self):
        value = dict(type='v', data=[dict(type='s', data='balanced')])
        with patch('workstation_core.audit.command', return_value=json.dumps(value)) as command:
            self.assertEqual(power_profile(), 'balanced')
        argv = command.call_args.args[0]
        self.assertIn('--auto-start=no', argv)
        self.assertIn('--allow-interactive-authorization=no', argv)
        self.assertEqual(argv[-1], 'ActiveProfile')
        with patch('workstation_core.audit.command', return_value='{"type":"s","data":["balanced"]}'):
            with self.assertRaises(Unavailable):
                power_profile()

    def test_alternate_home_refuses_mixed_native_reads_without_sudo(self):
        with tempfile.TemporaryDirectory() as home:
            observations = Observations(ReadService(Context(ROOT, Path(home))))
            with patch('workstation_core.audit.command', side_effect=AssertionError('Native call')), \
                    patch('workstation_core.experience.observations.rpm_records', side_effect=AssertionError('RPM call')):
                for method, args in ((observations.rpm, ({'example'},)), (observations.flatpak, ()),
                        (observations.units, (False,)), (observations.probe, ('kernel',)),
                        (observations.tools, ('uv',)), (observations.system, ({},))):
                    with self.assertRaises(Unavailable):
                        method(*args)

    def test_passive_dns_retains_ipv4_and_ipv6_without_resolution_or_daemon_start(self):
        value = dict(type='v', data=[dict(type='a(iiay)', data=[
            [0, 2, [192, 0, 2, 53]], [3, 10, [32, 1, 13, 184, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 53]]])])
        with patch('workstation_core.audit.command', return_value=json.dumps(value)) as command:
            rows = dns_servers()['servers']
        self.assertEqual([r['family'] for r in rows], ['ipv4', 'ipv6'])
        self.assertEqual([r['address'] for r in rows], ['192.0.2.53', '2001:db8::35'])
        argv = command.call_args.args[0]
        self.assertIn('--auto-start=no', argv)
        self.assertIn('--allow-interactive-authorization=no', argv)
        self.assertEqual(argv[-1], 'DNS')
        for row in ([True, 2, [1, 2, 3, 4]], [0, 2, [1, 2, 3]], [0, 10, [0] * 15 + [True]]):
            value['data'][0]['data'] = [row]
            with patch('workstation_core.audit.command', return_value=json.dumps(value)), self.assertRaises(Unavailable):
                dns_servers()

    def test_rpm_metadata_filters_to_selected_names_and_does_not_read_application_data(self):
        with patch('workstation_core.experience.observations.rpm_records', return_value=[
                'example-0:1-1.noarch', 'unselected\t0:2-preview.1-1.x86_64',
                'gpg-pubkey\t0:abcd-ef.(none)']) as records:
            rows = self.observations.rpm({'example'})
        self.assertEqual([row['name'] for row in rows], ['example'])
        records.assert_called_once_with()

    def test_procedure_reader_refuses_private_paths_and_external_links(self):
        from workstation_core.experience.analysis_documents import read_procedure
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'docs').mkdir()
            (root / 'docs/RECOVERY.md').write_text('# Procedure\n')
            self.assertEqual(read_procedure(root, 'docs/RECOVERY.md#selected'), '# Procedure\n')
            (root / 'docs/external.md').symlink_to('/private-data-never-read')
            for name in ('/etc/passwd', '../private.md', 'local/notes.md', 'docs/external.md'):
                with self.subTest(name=name), self.assertRaises((OSError, ValueError)):
                    read_procedure(root, name)

    def test_selected_system_read_is_bounded_and_does_not_follow_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'policy'
            path.write_bytes(b'a' * 32)
            with patch.object(system.root_helper, 'managed_target', return_value=path):
                with self.assertRaisesRegex(ValueError, 'read limit'):
                    system.live(str(path), {}, limit=16)
                self.assertEqual(system.live(str(path), {}, limit=32), b'a' * 32)
                path.unlink()
                path.symlink_to('/private-target-not-read')
                self.assertIs(system.live(str(path), {}, limit=16), system.SYMLINK)


class AnalysisCLITests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.AnalysisTests('test_home_difference_has_decision_evidence_owner_and_exact_correction')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.parser = argparse.ArgumentParser()
        cli.add_parsers(self.parser.add_subparsers(dest='command', required=True))

    def call(self, *args):
        parsed = self.parser.parse_args(['analyze', '--target-home', str(self.fixture.home), *args])
        output = io.StringIO()
        with patch.object(cli, 'ReadService', return_value=self.fixture.service), contextlib.redirect_stdout(output):
            status = cli.handle(parsed, self.fixture.root)
        return status, output.getvalue()

    def test_json_has_shared_model_without_tui_and_decisions_are_not_errors(self):
        before = {name for name in sys.modules if name.startswith('workstation_core.experience.tui')}
        status, output = self.call('--json')
        data = json.loads(output)
        self.assertEqual(status, 0)
        self.assertEqual(data['operation'], 'guided-analysis')
        self.assertEqual(data['counts']['difference'], 1)
        self.assertTrue(data['findings'][0]['actions'])
        self.assertNotIn('private-fixture', output)
        self.assertEqual({name for name in sys.modules if name.startswith('workstation_core.experience.tui')}, before)
        status, output = self.call()
        self.assertIn('Consequência:', output)
        self.assertIn('Próximo passo:', output)
        self.assertEqual(status, 0)

    def test_missing_approved_requirement_and_unavailable_observation_have_separate_exit_codes(self):
        self.fixture.observations.installed = []
        status, output = self.call('--domain', 'packages', '--json')
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(output)['counts']['problem'], 1)
        with patch.object(self.fixture.observations, 'probe', side_effect=PermissionError):
            status, output = self.call('--domain', 'storage', '--json')
        self.assertEqual(status, 2)
        self.assertEqual(json.loads(output)['counts']['unknown'], 1)

    def test_help_does_not_collect_or_start_authentication(self):
        with patch.object(cli, 'ReadService', side_effect=AssertionError('Service on help')), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                self.parser.parse_args(['analyze', '--help'])
        self.assertEqual(error.exception.code, 0)
        self.assertFalse(self.fixture.observations.calls)
