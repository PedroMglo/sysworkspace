"""Contract calibration cannot waive recovery, absolute budgets or equal-contract regressions."""
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import bench_restore as bench
import manage


def metric(seconds=1, contract=bench.RESTORE_CONTRACT, rss=30):
    return dict(available=True, contract=contract, seconds=seconds, rss_mib=rss)


class BenchmarkContractTests(unittest.TestCase):
    def journal(self):
        row = dict(phase='restored', restore_source={'inode': 10, 'filesystem': 20},
                   metadata={'before': None, 'after': {'uid': 1, 'gid': 1, 'xattrs': {}},
                             'policy': {'basis': 'creation-context-only', 'context': None}},
                   metadata_sha256='a' * 64)
        return dict(schema=3, status='rolled-back', records=[row, copy.deepcopy(row)])

    def test_actual_manager_fixture_observes_contract_after_idempotence_and_rollback(self):
        # A small real transaction, not the full workstation payload or the real HOME.
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            (repo / 'manifests').mkdir()
            source = repo / 'domains/test/files'
            source.mkdir(parents=True)
            (source / 'a').write_text('desired configuration\n')
            manifest = repo / 'manifests/files.json'
            manifest.write_text(json.dumps(dict(files=[dict(target='.config/hypr/hyprland.lua',
                source='domains/test/files/a', mode='0o644', capture=True)], symlinks=[])))
            with patch.object(manage, 'ROOT', repo), patch.object(manage, 'MANIFEST', manifest):
                result = bench.child(repo, 'restore')
        self.assertEqual(result['contract'], bench.RESTORE_CONTRACT)
        self.assertGreater(result['seconds'], 0)

    def test_known_formats_remain_distinct(self):
        data = self.journal()
        self.assertEqual(bench.restore_contract(data), bench.RESTORE_CONTRACT)
        for row in data['records']:
            row.pop('restore_source')
        self.assertEqual(bench.restore_contract(data), 'home-schema3-metadata')
        data.update(schema=2, records=[{'phase': 'restored'}])
        self.assertEqual(bench.restore_contract(data), 'home-schema2')
        data.update(schema=1, records=[{}])
        self.assertEqual(bench.restore_contract(data), 'home-legacy')
        data.pop('schema')
        self.assertEqual(bench.restore_contract(data), 'home-legacy')

    def test_unknown_incomplete_mixed_and_malformed_contracts_fail(self):
        mutations = [lambda d: d.update(schema=4), lambda d: d.update(schema=True),
            lambda d: d.update(records=[]), lambda d: d.update(status='applied'),
            lambda d: d['records'][0].update(phase='restoring'),
            lambda d: d['records'][0].pop('restore_source'),
            lambda d: d['records'][0].pop('metadata'),
            lambda d: d['records'][0].update(metadata_sha256='missing'),
            lambda d: d['records'][0].update(restore_source={'inode': True, 'filesystem': 20}),
            lambda d: d['records'][0].update(restore_source={'inode': 1, 'filesystem': -1}),
            lambda d: d.update(schema=2), lambda d: d.update(schema=1)]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                data = self.journal()
                mutate(data)
                with self.assertRaises(ValueError):
                    bench.restore_contract(data)

    def test_explicit_absence_is_a_valid_observed_identity(self):
        data = self.journal()
        data['records'][0]['restore_source'] = None
        self.assertEqual(bench.restore_contract(data), bench.RESTORE_CONTRACT)

    def test_legacy_comparison_requires_explicit_matching_reference(self):
        head, old = metric(), metric(.12, 'home-legacy')
        for alternative in (None, {'available': False}, metric(contract='home-schema3-metadata')):
            with self.subTest(alternative=alternative):
                failures, comparison = bench.assess('restore', head, old, alternative)
                self.assertTrue(failures)
                self.assertNotIn('gating_reference', comparison)
        failures, comparison = bench.assess('restore', head, old, metric())
        self.assertEqual(failures, [])
        self.assertEqual(comparison['gating_reference'], 'contract_baseline')
        self.assertGreater(comparison['primary_ratio'], 8)
        self.assertEqual(comparison['gating_ratio'], 1)

    def test_fallback_cannot_override_same_contract_regression(self):
        failures, comparison = bench.assess('restore', metric(2.01), metric(1), metric(4))
        self.assertTrue(failures)
        self.assertEqual(comparison['gating_reference'], 'baseline')
        self.assertEqual(comparison['threshold_seconds'], 2)

    def test_absolute_limits_survive_contract_calibration(self):
        for head in (metric(5.01), metric(rss=128.01)):
            with self.subTest(head=head):
                failures, _ = bench.assess('restore', head, metric(.12, 'home-legacy'), metric(4))
                self.assertTrue(any('absolute' in failure for failure in failures))

    def test_head_cannot_drop_contract_even_without_a_comparison(self):
        for contract in (*bench.LEGACY_CONTRACTS, 'unknown'):
            with self.subTest(contract=contract):
                failures, _ = bench.assess('restore', metric(.01, contract))
                self.assertTrue(any('lost' in failure for failure in failures))

    def test_unknown_transition_and_missing_restore_baseline_fail(self):
        for old in (metric(contract='unknown'), {'available': False}):
            with self.subTest(old=old):
                failures, _ = bench.assess('restore', metric(), old, metric())
                self.assertTrue(failures)

    def test_two_times_and_100ms_are_both_required_with_strict_boundaries(self):
        for old, head, fails in ((1, 2, False), (1, 2.001, True),
                                (.05, .14, False), (.05, .151, True)):
            with self.subTest(old=old, head=head):
                failures, _ = bench.assess('restore', metric(head), metric(old))
                self.assertEqual(bool(failures), fails)

    def test_diff_uses_primary_and_never_restore_calibration(self):
        failures, comparison = bench.assess('diff', metric(.25, bench.DIFF_CONTRACT),
            metric(.1, bench.DIFF_CONTRACT), metric(1))
        self.assertTrue(failures)
        self.assertEqual(comparison['gating_reference'], 'baseline')
        failures, comparison = bench.assess('diff', metric(.01, bench.DIFF_CONTRACT), {'available': False})
        self.assertEqual(failures, [])
        self.assertIn('unavailable', comparison['reason'])

    def test_unavailable_head_never_passes(self):
        failures, _ = bench.assess('restore', {'available': False})
        self.assertTrue(failures)

    def measured(self, values):
        results = [subprocess.CompletedProcess([], 0, json.dumps(v), '') for v in values]
        with patch.object(bench.subprocess, 'run', side_effect=results):
            return bench.measure(Path('/synthetic-public-repo'), 'restore', len(values))

    def test_measure_median_and_peak_memory(self):
        result = self.measured([metric(3, rss=20), metric(1, rss=35), metric(2, rss=30)])
        self.assertEqual((result['seconds'], result['rss_mib'], result['samples']), (2, 35, 3))

    def test_nonfinite_invalid_or_inconsistent_samples_fail(self):
        samples = [[metric(float('nan'))], [metric(float('inf'))], [metric(-1)],
            [metric(0)], [metric(True)], [metric(rss=-1)], [metric(rss=float('nan'))],
            [metric(), metric(contract='home-legacy')], [metric(), {'available': False}],
            [{'available': 1}], [dict(available=True, seconds=1, rss_mib=20)]]
        for values in samples:
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.measured(values)

    def test_mutable_short_and_partial_shas_fail_before_measurement(self):
        for flag in ('--baseline-ref', '--contract-baseline-ref'):
            for ref in ('main', 'HEAD', '232a9e7', 'a' * 41):
                with self.subTest(flag=flag, ref=ref), patch('sys.stderr', io.StringIO()), \
                        patch.object(bench, 'measure') as measure, self.assertRaises(SystemExit) as error:
                    bench.main([flag, ref])
                self.assertEqual(error.exception.code, 2)
                measure.assert_not_called()

    def test_contract_reference_requires_primary(self):
        with patch('sys.stderr', io.StringIO()), self.assertRaises(SystemExit) as error:
            bench.main(['--contract-baseline-ref', 'a' * 40])
        self.assertEqual(error.exception.code, 2)

    def test_full_sha_of_tree_or_blob_cannot_be_a_commit_reference(self):
        for kind in ('tree', 'blob', 'tag'):
            with self.subTest(kind=kind), patch.object(bench.subprocess, 'run',
                    return_value=subprocess.CompletedProcess([], 0, kind + '\n', '')) as run:
                with self.assertRaisesRegex(ValueError, 'Git commit'):
                    bench.export_baseline('a' * 40, Path('/unused-fixture'))
                self.assertEqual(run.call_count, 1)

    def test_main_uses_explicit_reference_and_preserves_legacy_metrics(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'report.json'
            values = [metric(1.2), metric(.12, 'home-legacy'), metric(1.1),
                      metric(.02, bench.DIFF_CONTRACT), metric(.02, bench.DIFF_CONTRACT)]
            with patch.object(bench, 'export_baseline') as export, \
                    patch.object(bench, 'measure', side_effect=values), patch('sys.stdout', io.StringIO()):
                status = bench.main(['--baseline-ref', 'a' * 40, '--contract-baseline-ref', 'b' * 40,
                                     '--output', str(output)])
            report = json.loads(output.read_text())
        self.assertEqual(status, 0)
        self.assertEqual(report['schema'], 2)
        self.assertEqual(report['baseline']['restore']['seconds'], .12)
        self.assertEqual(report['comparisons']['restore']['primary_ratio'], 10)
        self.assertEqual([call.args[0] for call in export.call_args_list], ['a' * 40, 'b' * 40])

    def test_main_does_not_even_export_fallback_for_same_contract(self):
        values = [metric(2.1), metric(1), metric(.02, bench.DIFF_CONTRACT), metric(.02, bench.DIFF_CONTRACT)]
        with patch.object(bench, 'export_baseline') as export, \
                patch.object(bench, 'measure', side_effect=values), \
                patch('sys.stdout', io.StringIO()), patch('sys.stderr', io.StringIO()):
            status = bench.main(['--baseline-ref', 'a' * 40, '--contract-baseline-ref', 'b' * 40])
        self.assertEqual(status, 1)
        self.assertEqual(export.call_count, 1)


if __name__ == '__main__':
    unittest.main()
