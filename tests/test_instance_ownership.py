"""Selected template observations keep dates, ambiguity and deployment separate."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, ownership, ownership_observations as observations
from workstation_core import queries

UNIT = 'manager@demo.service'
TEMPLATE = '/usr/lib/systemd/user/manager@.service'
PROVIDER = dict(package='example-provider', summary='Example session manager')


def info(**changes):
    value = dict(Id=UNIT, LoadState='loaded', FragmentPath=TEMPLATE, Transient='no', NeedDaemonReload='no',
                 SourcePath='/PRIVATE/source', Documentation='https://PRIVATE/parameters')
    value.update(changes)
    return {UNIT: value}


def row(ambiguous=False, date='2026-10-24T12:00:00+00:00'):
    value = dict(unit=UNIT, scope='user', provider_evidence=observations.INSTANCE_METHOD,
                 loaded_template=dict(path=TEMPLATE, captured_at=date))
    if ambiguous:
        value['providers'] = [PROVIDER.copy(), dict(package='other-provider', summary='Other')]
    else:
        value.update(PROVIDER)
    return value


def snapshot():
    return dict(schema=1, captured_at='2026-10-20T12:00:00+00:00', note=observations.NOTE,
                scopes={'user': dict(units_available=True, unit_paths_available=True, listed=1, metadata_observed=1)},
                units=[dict(unit='other.service', scope='user', package='other', summary='Other')])


class InstanceOwnershipTests(unittest.TestCase):
    def test_probe_reuses_only_two_metadata_reads_and_one_exact_rpm_query_without_bodies(self):
        with patch.object(ownership, 'unit_metadata', return_value=info()) as metadata, \
                patch.object(ownership, 'rpm_candidates', return_value=[PROVIDER]) as rpm, \
                patch.object(ownership, 'origin_file', side_effect=AssertionError('No fallback search')), \
                patch.object(Path, 'read_bytes', side_effect=AssertionError('No unit bodies')):
            value = ownership.review_instance('user', UNIT)
        self.assertEqual(metadata.call_count, 2)
        metadata.assert_called_with('user', [UNIT], include_load_state=True)
        rpm.assert_called_once_with(TEMPLATE)
        self.assertEqual(value['package'], PROVIDER['package'])
        self.assertEqual(value['loaded_template']['path'], TEMPLATE)
        self.assertNotIn('PRIVATE', json.dumps(value))

    def test_nonloaded_transient_local_alias_or_stale_unit_never_reaches_rpm(self):
        for change in (dict(LoadState='not-found'), dict(LoadState='masked'), dict(Transient='yes'),
                       dict(Id='other@demo.service'), dict(NeedDaemonReload='yes'),
                       dict(FragmentPath='/etc/systemd/user/manager@.service'), dict(FragmentPath='/PRIVATE/unit')):
            with self.subTest(change=change), patch.object(ownership, 'unit_metadata', return_value=info(**change)), \
                    patch.object(ownership, 'rpm_candidates') as rpm, self.assertRaises(ValueError):
                ownership.review_instance('user', UNIT)
            rpm.assert_not_called()
        with patch.object(ownership, 'unit_metadata', return_value={}), self.assertRaises(ValueError):
            ownership.review_instance('user', UNIT)

    def test_change_after_rpm_and_absent_association_fail_without_an_origin_fallback(self):
        with patch.object(ownership, 'unit_metadata', side_effect=[info(), info(NeedDaemonReload='yes')]), \
                patch.object(ownership, 'rpm_candidates', return_value=[PROVIDER]), self.assertRaises(ValueError):
            ownership.review_instance('user', UNIT)
        with patch.object(ownership, 'unit_metadata', return_value=info()), \
                patch.object(ownership, 'rpm_candidates', return_value=None), self.assertRaises(ValueError):
            ownership.review_instance('user', UNIT)
        for name in ('manager@.service', 'manager.service', 'manager@demo.socket', '../PRIVATE@demo.service'):
            with self.subTest(name=name), patch.object(ownership, 'unit_metadata') as metadata, self.assertRaises(ValueError):
                ownership.review_instance('user', name)
            metadata.assert_not_called()

    def test_selected_merge_keeps_enumeration_other_rows_dates_and_original_object(self):
        baseline = snapshot()
        before = copy.deepcopy(baseline)
        value = observations.with_instance_review(baseline, row())
        self.assertEqual(baseline, before)
        self.assertEqual(value['captured_at'], before['captured_at'])
        self.assertEqual(value['scopes'], before['scopes'])
        self.assertEqual(value['units'][:-1], before['units'])
        self.assertEqual(value['units'][-1], row())
        self.assertNotIn('ambiguous_units', value)
        self.assertEqual(observations.validate(value), value)

    def test_selected_ambiguity_replaces_only_that_identity_and_old_capture_cannot_replace_newer(self):
        unique = observations.with_instance_review(snapshot(), row())
        ambiguous = observations.with_instance_review(unique, row(True, '2026-10-25T12:00:00+00:00'))
        self.assertEqual(ambiguous['units'], snapshot()['units'])
        self.assertEqual(ambiguous['ambiguous_units'], [row(True, '2026-10-25T12:00:00+00:00')])
        with self.assertRaisesRegex(ValueError, 'older'):
            observations.with_instance_review(ambiguous, row())
        restored = observations.with_instance_review(ambiguous, row(date='2026-10-26T12:00:00+00:00'))
        self.assertEqual(restored['ambiguous_units'], [])
        self.assertEqual(len(restored['units']), 2)

    def test_probe_preserves_ambiguous_providers_and_projection_does_not_choose_an_owner(self):
        providers = row(True)['providers']
        with patch.object(ownership, 'unit_metadata', return_value=info()), \
                patch.object(ownership, 'rpm_candidates', return_value=providers):
            value = ownership.review_instance('user', UNIT)
        self.assertEqual(value['providers'], providers)
        self.assertNotIn('package', value)
        baseline = observations.with_instance_review(snapshot(), value)
        with patch.object(observations, 'load', return_value=baseline):
            item = catalog.resolve(catalog.build(), 'service:user:' + UNIT)
        self.assertNotIn('origin_owner', item)
        self.assertEqual(item['origin_candidates'], providers)
        self.assertEqual(item['responsibilities']['installation_origin']['status'], 'published-rpm-ambiguous')

    def test_fresh_enumeration_preserves_unlisted_selections_with_original_dates(self):
        previous = observations.with_instance_review(snapshot(), row())
        fresh = snapshot()
        fresh['captured_at'] = '2026-10-26T12:00:00+00:00'
        before = copy.deepcopy(fresh)
        result = observations.with_capture(previous, fresh)
        self.assertEqual(fresh, before)
        self.assertEqual(result['captured_at'], fresh['captured_at'])
        self.assertEqual(result['scopes'], fresh['scopes'])
        self.assertEqual(result['units'][-1], row())
        self.assertEqual(observations.with_capture(None, fresh), fresh)

    def test_schema_rejects_unbound_paths_dates_private_fields_and_wrong_methods(self):
        for mutation in (lambda r: r['loaded_template'].update(path='/PRIVATE/template'),
                         lambda r: r['loaded_template'].update(path='/usr/lib/systemd/user/other@.service'),
                         lambda r: r['loaded_template'].update(captured_at='2026-10-24'),
                         lambda r: r['loaded_template'].update(captured_at='PRIVATE'),
                         lambda r: r['loaded_template'].update(environment='PRIVATE'),
                         lambda r: r.update(provider_evidence='rpm-fragment'),
                         lambda r: r.pop('loaded_template')):
            value = row()
            mutation(value)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError) as error:
                observations.checked_row(value)
            self.assertNotIn('PRIVATE', str(error.exception))
        ordinary = snapshot()['units'][0]
        with self.assertRaises(ValueError):
            observations.with_instance_review(snapshot(), ordinary)

    def test_projection_uses_each_capture_date_without_claiming_deployment_or_activation(self):
        value = observations.with_instance_review(snapshot(), row())
        with patch.object(observations, 'load', return_value=value), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            data = catalog.build()
        item = catalog.resolve(data, 'service:user:' + UNIT)
        edge, = [e for e in data['relations'] if e['source'] == item['id']]
        self.assertEqual(edge['captured_at'], row()['loaded_template']['captured_at'])
        self.assertEqual(edge['method'], observations.INSTANCE_METHOD)
        self.assertFalse(edge['effective'])
        old = next(e for e in data['relations'] if e['source'] == 'service:user:other.service')
        self.assertEqual(old['captured_at'], snapshot()['captured_at'])
        self.assertEqual(item['origin_owner'], PROVIDER['package'])
        self.assertFalse(item['declarative'])
        self.assertNotIn('desired', item)
        self.assertEqual(item['responsibilities']['activation']['declared'], [])
        self.assertFalse(item['responsibilities']['declaration_review']['complete_in_scope'])

    def test_cli_selected_publication_is_explicit_and_does_not_enumerate_other_units(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / observations.RELATIVE
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps(snapshot()))
            for write in (False, True):
                args = ['owners', '--instance', UNIT, '--scope', 'user', '--json'] + (['--write'] if write else [])
                output = io.StringIO()
                with patch.object(ws, 'ROOT', root), patch.object(ownership, 'review_instance', return_value=row()), \
                        patch.object(ownership, 'collect', side_effect=AssertionError('No broad scan')), \
                        contextlib.redirect_stdout(output):
                    self.assertEqual(ws.main(args), 0)
                self.assertEqual(json.loads(output.getvalue())['published'], write)
                expected = observations.with_instance_review(snapshot(), row()) if write else snapshot()
                self.assertEqual(json.loads(target.read_text()), expected)
            before = target.read_bytes()
            with patch.object(ws, 'ROOT', root), patch.object(ownership, 'review_instance', side_effect=ValueError('Unavailable')), \
                    self.assertRaises(ValueError):
                ws.main(['owners', '--instance', UNIT, '--write'])
            self.assertEqual(target.read_bytes(), before)

    def test_uwsm_component_keeps_declared_inputs_queryable_without_observations_or_native_selection(self):
        with patch.object(observations, 'load', return_value=None), \
                patch.object(ws.subprocess, 'run', side_effect=AssertionError('Offline only')):
            data = catalog.build()
            selection = queries.home_plan_selection(ws.ROOT, 'uwsm-session')
            legacy = queries.home_plan_selection(ws.ROOT, 'uwsm')
        component = catalog.resolve(data, 'uwsm-session')
        self.assertEqual(component['id'], 'component:uwsm-session')
        self.assertEqual(legacy['home_targets'], ['.config/uwsm/env-hyprland'])
        self.assertFalse(component['declarative'])
        self.assertEqual(set(selection['home_targets']), {
            '.config/uwsm/env-hyprland', '.local/bin/hypr-plugins-build',
            '.config/systemd/user/wayland-wm@hyprland.desktop.service.d/20-hypr-plugins.conf'})
        item = catalog.resolve(data, 'service:user:wayland-wm@hyprland.desktop.service')
        self.assertNotIn('origin_owner', item)
        self.assertEqual(item['responsibilities']['activation']['declared'], [])
        self.assertFalse(item['responsibilities']['declaration_review']['complete_in_scope'])
        self.assertEqual(catalog.members(data, item['id']), {
            item['id'], 'home:.config/systemd/user/wayland-wm@hyprland.desktop.service.d/20-hypr-plugins.conf'})


if __name__ == '__main__':
    unittest.main()
