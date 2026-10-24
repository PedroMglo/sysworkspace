"""Vendor path origins are opt-in, bounded RPM metadata rather than content reads."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import effective_units as live, unit_configuration, unit_provenance as provenance
from test_effective_units import fixture, response

VENDOR = '/usr/lib/systemd/system/service.d/10-vendor.conf'
PROVIDER = dict(package='systemd', summary='System and Service Manager')


class UnitProvenanceTests(unittest.TestCase):
    def test_supported_paths_are_canonical_and_in_the_selected_vendor_manager(self):
        for path in (VENDOR, '/usr/lib/systemd/system/example.service',
                     '/usr/lib/systemd/system/example.service.d/20-settings.conf'):
            self.assertTrue(provenance.public_vendor_path(path, 'system'))
        for path in ('/private/secret.service', '/etc/systemd/system/example.service',
                     '/usr/libexec/PRIVATE', '/usr/lib/systemd/user/example.service',
                     '/usr/lib/systemd/system/../PRIVATE', '/usr/lib//systemd/system/example.service',
                     '/usr/lib/systemd/system/./example.service', '/usr/lib/systemd/system/secret.conf',
                     '/usr/lib/systemd/system/a.d/nested/secret.conf', '/usr/lib/systemd/system/a.d/name with spaces.conf'):
            with self.subTest(path=path):
                self.assertFalse(provenance.public_vendor_path(path, 'system'))

    def test_default_observation_does_not_query_rpm(self):
        probe = Mock(side_effect=AssertionError('No implicit RPM probe'))
        result = live.collect(fixture(), 'example', command=lambda argv: response(), origin_probe=probe)
        self.assertNotIn('vendor_origins', result)
        probe.assert_not_called()

    def test_selected_units_share_one_query_without_expanding_relations_or_ownership(self):
        data = fixture(('one.service', 'two.service'))
        probe = Mock(return_value=[PROVIDER])
        def command(argv):
            return response(argv[-1])
        with patch.object(Path, 'read_text', side_effect=AssertionError('No unit contents')):
            result = live.collect(data, 'example', command=command, origins=True, origin_probe=probe)
        self.assertEqual(probe.call_args_list[0].args, (VENDOR,))
        self.assertEqual(probe.call_count, 1)
        self.assertTrue(result['vendor_origins']['complete'])
        for unit in result['units']:
            config = unit['configuration']
            origin = config['dropins'][0]['rpm_origin']
            self.assertEqual(origin['providers'], [PROVIDER])
            self.assertEqual(origin['public_path'], VENDOR)
            self.assertEqual(config['dropins'][0]['status'], 'uninspected')
            self.assertFalse(config['content_verified'])
            self.assertEqual(config['uninspected_categories']['vendor'], 1)
        self.assertEqual(result['selection']['units'], ['service:system:one.service', 'service:system:two.service'])
        self.assertTrue(all(not resource['declarative'] for resource in result['resources']))
        self.assertIn('content not verified', unit_configuration.render(result['units']))

    def test_unknown_or_failing_rpm_keeps_systemd_metadata_and_hides_unconfirmed_paths(self):
        for result in (None, [], ValueError('PRIVATE_DIAGNOSTIC')):
            probe = Mock(side_effect=result) if isinstance(result, Exception) else Mock(return_value=result)
            snapshot = live.collect(fixture(), 'example', command=lambda argv: response(), origins=True, origin_probe=probe)
            self.assertTrue(snapshot['complete'])
            self.assertFalse(snapshot['vendor_origins']['complete'])
            origin = snapshot['units'][0]['configuration']['dropins'][0]['rpm_origin']
            self.assertEqual(origin['status'], 'unconfirmed')
            self.assertNotIn('public_path', origin)
            self.assertNotIn('PRIVATE', json.dumps(snapshot))
            self.assertNotIn(VENDOR, json.dumps(snapshot))

    def test_ambiguous_candidates_remain_ambiguous_without_choosing_a_provider(self):
        candidates = [PROVIDER, dict(package='another', summary='Another package')]
        snapshot = live.collect(fixture(), 'example', command=lambda argv: response(), origins=True,
                                origin_probe=lambda path: candidates)
        origin = snapshot['units'][0]['configuration']['dropins'][0]['rpm_origin']
        self.assertEqual(origin['status'], 'ambiguous')
        self.assertEqual(len(origin['providers']), 2)
        self.assertNotIn('provider', origin)
        self.assertFalse(snapshot['vendor_origins']['complete'])

    def test_only_vendor_paths_are_queried_and_unsupported_vendor_names_stay_private(self):
        probe = Mock(return_value=[PROVIDER])
        fields = response(FragmentPath='/PRIVATE/project.service',
                          DropInPaths='/etc/PRIVATE.conf /run/PRIVATE.conf /usr/lib/PRIVATE.conf')
        snapshot = live.collect(fixture(), 'example', command=lambda argv: fields, origins=True, origin_probe=probe)
        probe.assert_not_called()
        self.assertNotIn('PRIVATE', json.dumps(snapshot))
        self.assertFalse(snapshot['vendor_origins']['complete'])

    def test_partial_masked_and_unavailable_metadata_do_not_prove_vendor_paths_absent(self):
        for text in (response(DropInPaths=None), response(LoadState='masked', FragmentPath='', DropInPaths='')):
            snapshot = live.collect(fixture(), 'example', command=lambda argv: text, origins=True,
                                    origin_probe=lambda path: [PROVIDER])
            self.assertFalse(snapshot['vendor_origins']['complete'])
        snapshot = live.collect(fixture(), 'example', command=lambda argv: '', origins=True,
                                origin_probe=lambda path: [PROVIDER])
        self.assertFalse(snapshot['vendor_origins']['complete'])

    def test_malformed_rpm_metadata_is_not_published_and_lookup_is_cached(self):
        for values in ([dict(PROVIDER, extra='PRIVATE')], [dict(package='bad name', summary='PRIVATE')],
                       [dict(package='systemd', summary='PRIVATE\n')], [PROVIDER, PROVIDER]):
            probe = Mock(return_value=values)
            lookup = provenance.lookup(probe)
            self.assertIsNone(lookup(VENDOR))
            self.assertIsNone(lookup(VENDOR))
            self.assertEqual(probe.call_count, 1)

    def test_cli_origins_require_live_and_check_reports_unconfirmed_associations(self):
        with patch.object(live, 'collect', side_effect=AssertionError('No probe')), \
                self.assertRaisesRegex(ValueError, 'requires --live'):
            ws.main(['inspect', 'routing', '--origins'])
        for known, expected in ((True, 0), (False, 2)):
            snapshot = dict(complete=True, fresh=True, vendor_origins=dict(complete=known))
            with patch.object(live, 'collect', return_value=snapshot) as probe, contextlib.redirect_stdout(io.StringIO()):
                result = ws.main(['inspect', 'routing', '--live', '--origins', '--json', '--check'])
            self.assertEqual(result, expected)
            self.assertTrue(probe.call_args.kwargs['origins'])

    def test_query_budget_and_unavailable_probe_bound_additional_processes(self):
        probe = Mock(return_value=[PROVIDER])
        with patch.object(provenance, 'MAX_QUERIES', 2):
            lookup = provenance.lookup(probe)
            self.assertTrue(lookup('/vendor/one'))
            self.assertTrue(lookup('/vendor/two'))
            self.assertIsNone(lookup('/vendor/three'))
        self.assertEqual(probe.call_count, 2)
        probe = Mock(side_effect=ValueError('PRIVATE unavailable'))
        lookup = provenance.lookup(probe)
        self.assertIsNone(lookup('/vendor/one'))
        self.assertIsNone(lookup('/vendor/two'))
        self.assertEqual(probe.call_count, 1)
