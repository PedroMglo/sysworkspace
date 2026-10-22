"""A shared RPM association is a dated file observation, never a sole installer."""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog, coverage, ownership, ownership_observations as observations


DIGEST = hashlib.sha256(b'public vendor bytes').hexdigest()
UNIT = 'shared-example.service'
PATH = '/usr/lib/systemd/system/' + UNIT
PROVIDERS = [dict(package='alpha', summary='Alpha'), dict(package='beta', summary='Beta')]


def review():
    return dict(unit=UNIT, scope='system', providers=copy.deepcopy(PROVIDERS), provider_evidence='rpm-fragment',
        shared_fragment=dict(method=observations.SHARED_METHOD, captured_at='2026-10-22T12:00:00+00:00',
            path=PATH, sha256=DIGEST, instances=[dict(package=p['package'], evr='1.0-1.fc44', arch='x86_64',
                sha256=DIGEST, file_flags=0) for p in PROVIDERS]))


def snapshot():
    row = review()
    row.pop('shared_fragment')
    return dict(schema=1, captured_at='2026-10-20T12:00:00+00:00', note=observations.NOTE,
                scopes={}, units=[], ambiguous_units=[row])


def rpm_output():
    return ''.join('P\t' + p['package'] + '\t1.0-1.fc44\tx86_64\t8\nF\t' + PATH + '\t' + DIGEST + '\t0\n'
                   for p in PROVIDERS)


class SharedRPMTests(unittest.TestCase):
    def test_selected_publication_keeps_older_baseline_other_rows_and_original_object(self):
        baseline = snapshot()
        baseline['units'].append(dict(unit='other.service', scope='user', package='other', summary='Other'))
        original = copy.deepcopy(baseline)
        updated = observations.with_shared_review(baseline, review())
        self.assertEqual(baseline, original)
        self.assertEqual(updated['captured_at'], original['captured_at'])
        self.assertEqual(updated['units'], original['units'])
        self.assertEqual(updated['ambiguous_units'][0]['shared_fragment'], review()['shared_fragment'])
        old = copy.deepcopy(updated)
        old['ambiguous_units'][0].pop('shared_fragment')
        self.assertEqual(old, original)
        self.assertEqual(observations.validate(updated), updated)

    def test_missing_changed_candidates_and_origin_only_fallback_cannot_receive_a_review(self):
        for change in ('missing', 'candidate', 'method'):
            baseline = snapshot()
            if change == 'missing':
                baseline['ambiguous_units'] = []
            elif change == 'candidate':
                baseline['ambiguous_units'][0]['providers'][1]['summary'] = 'Different'
            else:
                baseline['ambiguous_units'][0]['provider_evidence'] = 'rpm-load-path-candidate; not effective configuration'
            original = copy.deepcopy(baseline)
            with self.assertRaises(ValueError):
                observations.with_shared_review(baseline, review())
            self.assertEqual(baseline, original)

    def test_evidence_schema_rejects_private_fields_wrong_path_partial_or_nonmatching_proofs(self):
        mutations = [lambda r: r['shared_fragment'].update(token='PRIVATE_SENTINEL'),
            lambda r: r['shared_fragment'].update(path='/private/PRIVATE_SENTINEL'),
            lambda r: r['shared_fragment'].update(captured_at='2026-10-22'),
            lambda r: r['shared_fragment'].update(instances=[]),
            lambda r: r['shared_fragment']['instances'][0].update(sha256='0' * 64),
            lambda r: r['shared_fragment']['instances'][0].update(file_flags=64),
            lambda r: r['shared_fragment']['instances'][0].update(file_flags=False),
            lambda r: r['shared_fragment']['instances'][0].update(evr='https://PRIVATE_SENTINEL'),
            lambda r: r['shared_fragment']['instances'].reverse(),
            lambda r: r['shared_fragment']['instances'][0].update(package='beta'),
            lambda r: r.update(provider_evidence='rpm-load-path-candidate; not effective configuration')]
        for change in mutations:
            row = review()
            change(row)
            with self.assertRaises(ValueError) as error:
                observations.checked_row(row, ambiguous=True)
            self.assertNotIn('PRIVATE', str(error.exception))

    def test_projection_has_both_owners_without_desired_enablement_or_a_fabricated_unique_installer(self):
        before = snapshot()
        after = observations.with_shared_review(before, review())
        with patch.object(observations, 'load', return_value=before):
            initial = coverage.report(ws.ROOT)
        with patch.object(observations, 'load', return_value=after), patch('subprocess.run', side_effect=AssertionError('Offline')):
            data = catalog.build()
            report = coverage.report(ws.ROOT)
        item = catalog.resolve(data, 'service:system:' + UNIT)
        self.assertEqual(item['origin_owners'], ['alpha', 'beta'])
        self.assertNotIn('origin_owner', item)
        self.assertNotIn('desired', item)
        self.assertFalse(item['declarative'])
        origin = item['responsibilities']['installation_origin']
        self.assertEqual(origin['status'], 'published-rpm-shared-fragment')
        self.assertIsNone(origin['provider'])
        self.assertEqual(origin['historical_installer'], 'unverified')
        self.assertEqual(origin['effective_configuration'], 'unverified')
        self.assertEqual(report['pending']['ambiguous_rpm_origins'], initial['pending']['ambiguous_rpm_origins'] - 1)
        self.assertEqual(report['pending']['owner_review'], initial['pending']['owner_review'] - 1)
        self.assertEqual(report['service_responsibilities']['rpm_origin_shared'], 1)
        edges = [r for r in data['relations'] if r['source'] == item['id']]
        self.assertEqual({r['attribution'] for r in edges}, {'shared-fragment'})
        self.assertTrue(all(r['effective'] is False for r in edges))
        self.assertEqual(catalog.members(data, item['id']), {item['id']})

    def test_query_parser_exports_only_the_requested_path_and_refuses_unsupported_digests_flags(self):
        rows = ownership.shared_instances(rpm_output(), PATH)
        self.assertEqual(rows, review()['shared_fragment']['instances'])
        other = rpm_output().replace('F\t' + PATH, 'F\t/private/PRIVATE_SENTINEL')
        self.assertEqual(ownership.shared_instances(other, PATH), [])
        for text in (rpm_output().replace('\t8\n', '\t1\n'), rpm_output().replace('\t0\n', '\t64\n'),
                     'PRIVATE_SENTINEL', 'x' * (2 * 1024 * 1024 + 1)):
            with self.assertRaises(ValueError) as error:
                ownership.shared_instances(text, PATH)
            self.assertNotIn('PRIVATE', str(error.exception))

    def test_hashing_refuses_redirects_fifo_oversize_and_preserves_private_content(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            private = root / 'private'
            private.write_bytes(b'PRIVATE_SENTINEL')
            private.chmod(0o600)
            self.assertEqual(ownership.fragment_digest(private, os.getuid()), hashlib.sha256(b'PRIVATE_SENTINEL').hexdigest())
            link = root / 'link'
            link.symlink_to(private)
            fifo = root / 'fifo'
            os.mkfifo(fifo)
            large = root / 'large'
            large.write_bytes(b'x' * 65537)
            for path in (link, fifo, large):
                with patch.object(ownership.os, 'open', side_effect=AssertionError('No selected file open')), self.assertRaises(ValueError):
                    ownership.fragment_digest(path, os.getuid())
            self.assertEqual(private.read_bytes(), b'PRIVATE_SENTINEL')

    def test_hashing_rejects_an_edit_during_the_read(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'file'
            path.write_bytes(b'before')
            path.chmod(0o600)
            fstat = os.fstat
            calls = 0
            def changed(fd):
                nonlocal calls
                calls += 1
                if calls == 2:
                    path.write_bytes(b'after with changed size')
                return fstat(fd)
            with patch.object(ownership.os, 'fstat', side_effect=changed), self.assertRaises(ValueError):
                ownership.fragment_digest(path, os.getuid())

    def test_explicit_review_uses_fixed_public_vendor_path_rpm_query_only_and_matching_hashes(self):
        info = {UNIT: dict(LoadState='loaded', FragmentPath=PATH)}
        process = SimpleNamespace(returncode=0, stdout=rpm_output())
        with patch.object(ownership, 'unit_metadata', return_value=info) as metadata, \
                patch.object(ownership, 'rpm_candidates', return_value=copy.deepcopy(PROVIDERS)), \
                patch.object(ownership, 'execute', return_value=process) as execute, \
                patch.object(ownership, 'fragment_digest', return_value=DIGEST) as digest:
            row = ownership.review_shared('system', UNIT)
        self.assertEqual(row['shared_fragment']['instances'], review()['shared_fragment']['instances'])
        metadata.assert_called_once_with('system', [UNIT], include_load_state=True)
        digest.assert_called_once_with(PATH)
        args = execute.call_args.args[0]
        self.assertEqual(args[:len(ownership.RPM_OPTIONS) + 1], ['/usr/bin/rpm', *ownership.RPM_OPTIONS])
        self.assertIn('-qf', args)
        self.assertEqual(args[-2:], ['--', PATH])
        self.assertNotIn('--verify', args)
        self.assertNotIn('--scripts', args)

    def test_hashing_rejects_replacement_with_identical_bytes_while_old_inode_is_open(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'file'
            path.write_bytes(b'same bytes')
            path.chmod(0o600)
            replacement = path.with_suffix('.new')
            replacement.write_bytes(path.read_bytes())
            replacement.chmod(0o600)
            fstat = os.fstat
            calls = 0
            def replaced(fd):
                nonlocal calls
                calls += 1
                if calls == 2:
                    replacement.replace(path)
                return fstat(fd)
            with patch.object(ownership.os, 'fstat', side_effect=replaced), self.assertRaises(ValueError):
                ownership.fragment_digest(path, os.getuid())

    def test_invalid_or_nonvendor_selection_is_refused_before_hash_or_rpm(self):
        with patch.object(ownership, 'execute') as run:
            for scope, unit in (('project', UNIT), ('system', '../private.service')):
                with self.assertRaises(ValueError):
                    ownership.review_shared(scope, unit)
            run.assert_not_called()
        for fields in ({}, dict(LoadState='loaded', FragmentPath='/etc/systemd/system/' + UNIT),
                       dict(LoadState='not-found', FragmentPath=PATH)):
            with patch.object(ownership, 'unit_metadata', return_value={UNIT: fields}), \
                    patch.object(ownership, 'rpm_candidates') as candidates, self.assertRaises(ValueError):
                ownership.review_shared('system', UNIT)
            candidates.assert_not_called()
        output = SimpleNamespace(returncode=0,
            stdout='Id=' + UNIT + '\nNames=' + UNIT + '\nLoadState=loaded\nEnvironment=PRIVATE_SENTINEL\n')
        for selected in (False, True):
            with patch.object(ownership, 'execute', return_value=output) as run:
                result = ownership.unit_metadata('system', [UNIT], include_load_state=selected)
            self.assertEqual('LoadState' in result[UNIT], selected)
            self.assertNotIn('PRIVATE', json.dumps(result))
            self.assertNotIn('Environment', ' '.join(run.call_args.args[0]))

    def test_cli_publication_is_selected_and_preview_never_writes_the_baseline(self):
        for write in (False, True):
            with tempfile.TemporaryDirectory() as temporary:
                output = Path(temporary) / 'report.json'
                args = ['owners', '--verify-shared', UNIT, '--json', '--output', str(output)] + (['--write'] if write else [])
                original_write = ws.write_json
                with patch.object(ownership, 'review_shared', return_value=review()), \
                        patch.object(observations, 'load', return_value=snapshot()), \
                        patch.object(ws, 'write_json', wraps=ws.write_json) as save, \
                        contextlib.redirect_stdout(io.StringIO()) as out:
                    if write:
                        # Keep the repository baseline immutable in this test.
                        def selected(path, value):
                            if path == output:
                                return original_write(path, value)
                        save.side_effect = selected
                    self.assertEqual(ws.main(args), 0)
                data = json.loads(out.getvalue())
                self.assertEqual(data['published'], write)
                self.assertEqual(output.stat().st_mode & 0o777, 0o600)
                self.assertEqual(save.call_count, 2 if write else 1)
                if write:
                    self.assertEqual(save.call_args.args[0], ws.ROOT / observations.RELATIVE)
                    self.assertEqual(save.call_args.args[1], observations.with_shared_review(snapshot(), review()))

    def test_failed_selected_publication_or_wrong_scope_never_writes_outputs_or_baseline(self):
        for baseline in (None, dict(snapshot(), ambiguous_units=[])):
            with patch.object(ownership, 'review_shared', return_value=review()), \
                    patch.object(observations, 'load', return_value=baseline), \
                    patch.object(ws, 'write_json') as save, self.assertRaises(ValueError):
                ws.main(['owners', '--verify-shared', UNIT, '--write', '--json'])
            save.assert_not_called()
        with patch.object(ownership, 'collect') as collect, self.assertRaises(ValueError):
            ws.main(['owners', '--scope', 'user', '--json'])
        collect.assert_not_called()


if __name__ == '__main__':
    unittest.main()
