"""RPM observation migration, ambiguity and publication have explicit boundaries."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import catalog, coverage, ownership_observations as observations


def snapshot(ambiguous=False):
    value = dict(schema=1, captured_at='2026-10-20T16:00:00+00:00', note=observations.NOTE,
                 scopes={}, units=[dict(unit='single.service', scope='user', package='single', summary='Single')])
    if ambiguous:
        value['ambiguous_units'] = [dict(unit='ambiguous-rpm-test.service', scope='system',
            providers=[dict(package='not-installed-candidate', summary='Other association'),
                       dict(package='tailscale', summary='Network configuration')],
            provider_evidence='rpm-fragment')]
    return value


class OwnershipObservationTests(unittest.TestCase):
    def test_legacy_schema_one_and_current_repository_remain_valid_without_rewriting(self):
        previous = snapshot()
        self.assertEqual(observations.validate(previous), previous)
        with patch('subprocess.run', side_effect=AssertionError('Offline')):
            published = observations.load(catalog.ROOT)
        self.assertEqual(published, json.loads((catalog.ROOT / observations.RELATIVE).read_text()))
        extended = snapshot(ambiguous=True)
        self.assertEqual(observations.validate(extended), extended)
        self.assertEqual(extended['units'], previous['units'])

    def test_unsupported_private_fields_are_rejected_at_every_level(self):
        for location in ('top', 'unique', 'ambiguous', 'provider', 'scopes'):
            value = snapshot(ambiguous=True)
            target = (value if location == 'top' else value['units'][0] if location == 'unique' else
                      value['ambiguous_units'][0] if location == 'ambiguous' else
                      value['ambiguous_units'][0]['providers'][0] if location == 'provider' else value['scopes'])
            target['PRIVATE'] = '/private/path'
            with self.subTest(location=location), self.assertRaises(ValueError):
                observations.validate(value)

    def test_duplicate_and_conflicting_unit_or_provider_identities_are_rejected(self):
        for kind in ('unique', 'ambiguous', 'overlap', 'provider', 'same-package-different-summary'):
            value = snapshot(ambiguous=True)
            if kind == 'unique':
                value['units'].append(copy.deepcopy(value['units'][0]))
            elif kind == 'ambiguous':
                value['ambiguous_units'].append(copy.deepcopy(value['ambiguous_units'][0]))
            elif kind == 'overlap':
                value['ambiguous_units'][0].update(unit='single.service', scope='user')
            else:
                providers = value['ambiguous_units'][0]['providers']
                providers[1] = copy.deepcopy(providers[0])
                if kind == 'same-package-different-summary':
                    providers[1]['summary'] = 'Different summary'
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                observations.validate(value)

    def test_metadata_identity_dates_types_and_limits_are_closed(self):
        mutations = [lambda v: v.update(schema=True), lambda v: v.update(captured_at='2026-10-20'),
                     lambda v: v['units'][0].update(unit='../private.service'),
                     lambda v: v['units'][0].update(scope='project'),
                     lambda v: v['units'][0].update(package='bad/package'),
                     lambda v: v['units'][0].update(summary='Private\nfield'),
                     lambda v: v['units'][0].update(summary='x' * 501),
                     lambda v: v['units'][0].update(provider_evidence='assumed'),
                     lambda v: v['ambiguous_units'][0].update(providers=[]),
                     lambda v: v['ambiguous_units'][0].update(providers=[dict(package='one', summary='One')]),
                     lambda v: v['ambiguous_units'][0]['providers'].reverse(),
                     lambda v: v.update(units=None),
                     lambda v: v.update(units=v['units'] * (observations.MAX_UNITS + 1)),
                     lambda v: v['ambiguous_units'][0].update(providers=[dict(package=f'p{i:02}', summary='P') for i in range(17)]),
                     lambda v: v['scopes'].update(system=dict(units_available=True, unit_paths_available=True,
                                                             listed=0, metadata_observed=0))]
        for index, mutate in enumerate(mutations):
            value = snapshot(ambiguous=True)
            mutate(value)
            with self.subTest(index=index), self.assertRaises(ValueError):
                observations.validate(value)

    def test_loader_rejects_links_parents_nonregular_and_oversized_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / observations.RELATIVE
            path.parent.mkdir(parents=True)
            self.assertIsNone(observations.load(root))
            target = root / 'external.json'
            target.write_text(json.dumps(snapshot()))
            path.symlink_to(target)
            with self.assertRaises(ValueError):
                observations.load(root)
            path.unlink()
            os.mkfifo(path)
            with self.assertRaises(ValueError):
                observations.load(root)
            path.unlink()
            path.write_bytes(b'x' * (observations.MAX_BYTES + 1))
            with self.assertRaisesRegex(ValueError, 'size limit'):
                observations.load(root)
            path.unlink()
            path.parent.rmdir()
            path.parent.symlink_to(root, target_is_directory=True)
            with patch.object(observations.os, 'open', side_effect=AssertionError('No external open')), self.assertRaises(ValueError):
                observations.load(root)

    def test_loader_rejects_invalid_json_without_echoing_payload(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / observations.RELATIVE
            path.parent.mkdir(parents=True)
            for data in (b'PRIVATE', b'\xffPRIVATE'):
                path.write_bytes(data)
                with self.assertRaises(ValueError) as raised:
                    observations.load(root)
                self.assertNotIn('PRIVATE', str(raised.exception))
            value = snapshot()
            value['captured_at'] = 'PRIVATE_DATE'
            path.write_text(json.dumps(value))
            with self.assertRaises(ValueError) as raised:
                observations.load(root)
            self.assertNotIn('PRIVATE', str(raised.exception))

    def test_candidate_already_in_package_observations_keeps_its_disposition_and_review(self):
        value = snapshot(ambiguous=True)
        value['ambiguous_units'][0]['providers'][0] = dict(package='dbeaver-ce', summary='RPM path association')
        real = catalog.read

        def without_explicit_review(root, name):
            data = real(root, name)
            if name == 'capture-policy':
                data = copy.deepcopy(data)
                for policy in data['packages']:
                    if policy['kind'] == 'manual-source':
                        policy.pop('responsibility_review', None)
            return data

        with patch.object(observations, 'load', return_value=value), \
                patch.object(catalog, 'read', side_effect=without_explicit_review):
            data = catalog.build()
            report = coverage.report(catalog.ROOT)
        item = catalog.resolve(data, 'observed-package:dbeaver-ce')
        self.assertEqual(item['manager'], 'none')
        self.assertEqual(item['classification'], 'MANUAL')
        self.assertEqual(item['observation']['kind'], 'manual-source')
        self.assertTrue(any(r['resource'] == item['id'] for r in report['review_resources']))

    def test_ambiguous_projection_preserves_declared_domain_and_ownership_and_pending_review(self):
        value = snapshot(ambiguous=True)
        with patch.object(observations, 'load', return_value=value), \
                patch('subprocess.run', side_effect=AssertionError('Offline')):
            data = catalog.build()
            report = coverage.report(catalog.ROOT)
        item = catalog.resolve(data, 'service:system:ambiguous-rpm-test.service')
        self.assertEqual(item['domain'], 'services')
        self.assertEqual(item['manager'], 'none')
        self.assertEqual(item['classification'], 'OBSERVED')
        self.assertFalse(item['declarative'])
        self.assertNotIn('origin_owner', item)
        self.assertNotIn('desired', item)
        origin = item['responsibilities']['installation_origin']
        self.assertIsNone(origin['provider'])
        self.assertEqual(origin['status'], 'published-rpm-ambiguous')
        self.assertEqual(origin['candidates'], value['ambiguous_units'][0]['providers'])
        edges = [e for e in data['relations'] if e['source'] == item['id']]
        self.assertEqual({e['relation'] for e in edges}, {'rpm-path-associated-with'})
        self.assertTrue(all(e['attribution'] == 'ambiguous' and e['effective'] is False for e in edges))
        self.assertEqual(catalog.members(data, item['id']), {item['id']})
        package = catalog.resolve(data, 'observed-package:not-installed-candidate')
        self.assertFalse(package['declarative'])
        self.assertNotIn('desired', package)
        declared = catalog.resolve(data, 'package:tailscale')
        self.assertEqual(declared['manager'], 'packages')
        self.assertEqual(declared['domain'], 'networking')
        self.assertEqual(report['service_responsibilities']['rpm_origin_ambiguous'], 1)
        self.assertEqual(report['pending']['ambiguous_rpm_origins'], 1)
        review = next(r for r in report['review_resources'] if r['resource'] == item['id'])
        self.assertEqual(review['origin_candidates'], origin['candidates'])
        self.assertFalse(report['complete'])
