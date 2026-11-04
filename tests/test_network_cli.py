"""Network command safety and privacy; no host changes or external traffic."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import network


class NetworkTests(unittest.TestCase):
    def args(self, *argv):
        p = argparse.ArgumentParser()
        network.add_parser(p.add_subparsers(dest='command'))
        return p.parse_args(['network', *argv])

    def test_benchmark_default_never_starts_collectors(self):
        with patch.object(network, 'benchmark') as call, patch('builtins.print'):
            network.handle(self.args('benchmark'), Path('/repo'))
        call.assert_not_called()

    def test_refuses_non_vpn_route(self):
        with patch.object(network, 'status', return_value={'routes': {'probes': [
                {'probe': 'v4', 'available': True, 'data': {'device': 'eth0'}}]}}), \
                patch.object(network, 'run') as run:
            with self.assertRaises(ValueError):
                network.benchmark(Path('/repo'))
        run.assert_not_called()

    def test_speedtest_allowlist_and_units(self):
        raw = {'interface': {'externalIp': 'secret'}, 'result': {'url': 'secret'},
               'server': {'id': 123, 'ip': 'secret', 'host': 'secret'},
               'download': {'bandwidth': 125000000, 'latency': {'iqm': 12}}}
        result = network.speed_summary(raw)
        self.assertNotIn('secret', json.dumps(result))
        self.assertEqual(result['download']['Mbps'], 1000)
        self.assertEqual(result['download']['latency']['iqm'], 12)

    def test_unknown_ping_is_not_zero_loss(self):
        result = network.ping_summary({'available': False, 'text': ''})
        self.assertIsNone(result['loss_percent'])
        self.assertIsNone(result['rtt_ms'])

    def test_private_snapshot_no_clobber_or_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'report.json'
            network.save(p, {'schema': 1})
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                network.save(p, {})
            link = Path(tmp) / 'link'
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                network.save(link, {})

    def test_no_execute_for_optimize(self):
        with self.assertRaises(ValueError):
            network.handle(self.args('optimize', '--execute'), Path('/repo'))

    def test_drift_delegates_existing_manager(self):
        resources = [{'id': 'component:routing', 'kind': 'component', 'domain': 'networking'}]
        report = {'summary': dict(ok=1, drift=0, unknown=1, excluded=0)}
        with patch('workstation_core.catalog.build', return_value={'resources': resources}), \
                patch('workstation_core.drift.collect', return_value=report) as call, \
                patch('builtins.print'):
            rc = network.handle(self.args('validate', '--json'), Path('/repo'))
        self.assertEqual(rc, 2)
        self.assertEqual(call.call_args.kwargs['component'], 'component:routing')
        self.assertEqual(call.call_args.kwargs['system_groups'], ['network'])

    def test_comparison_flags_regression(self):
        from copy import deepcopy
        a = {'speedtest': network.speed_summary({'server': {'id': 1},
             'download': {'bandwidth': 100000000, 'latency': {'iqm': 10}}})}
        b = deepcopy(a)
        b['speedtest']['download']['Mbps'] = 200
        b['speedtest']['download']['latency']['iqm'] = 40
        self.assertEqual(len(network.compare(a, b)['alerts']), 2)

    def test_existing_output_prevents_expensive_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'exists'
            p.touch()
            with patch.object(network, 'benchmark') as call:
                with self.assertRaises(ValueError):
                    network.handle(self.args('benchmark', '--execute', '--output', str(p)), Path('/repo'))
            call.assert_not_called()

    def test_failed_firewall_source_is_unavailable(self):
        import datetime as dt
        value = dict(timestamp=dt.datetime.now(dt.timezone.utc).isoformat(),
                     sources={k: {'rc': 0} for k in
                              ('nft.txt', 'nft-tables.txt', 'wg.txt', 'ss.txt', 'firewalld.txt')})
        value['sources']['nft.txt']['rc'] = 1
        with patch.object(Path, 'read_text', return_value=json.dumps(value)):
            self.assertFalse(network.firewall()['available'])

    def test_passive_status_does_not_query_inactive_resolver(self):
        with patch.object(network, 'run', return_value={'available': False, 'rc': 3, 'text': 'inactive'}), \
                patch.object(network, 'interfaces', return_value=[]), \
                patch.object(network.network_checks, 'route_decisions', return_value={}), \
                patch.object(network.network_checks, 'rede') as rede:
            data = network.status(Path('/repo'))
        rede.assert_not_called()
        self.assertIsNone(data['dns'])
