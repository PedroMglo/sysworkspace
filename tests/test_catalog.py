"""Catalog queries stay offline, preserve authority and reject stale relations."""
import contextlib
import io
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import workstation as ws
from workstation_core import catalog


class CatalogTests(unittest.TestCase):
    def test_derived_sources_and_ownership(self):
        with patch.object(ws.subprocess, 'run', side_effect=AssertionError('offline')):
            data = catalog.build()
        ids = {r['id'] for r in data['resources']}
        self.assertEqual(len(ids), len(data['resources']))
        result = catalog.inspect(data, 'routing')
        entry = next(r for r in result['resources'] if r['id'] == 'system:/usr/local/sbin/proton-tailscale-routing')
        self.assertEqual(entry['manager'], 'system')
        self.assertEqual(entry['source'], 'domains/networking/files/usr/local/sbin/proton-tailscale-routing')
        self.assertEqual(entry['observed'], 'unknown')
        service = catalog.resolve(data, 'service:system:proton-tailscale-routing.service')
        self.assertEqual(service['domain'], 'networking')
        self.assertTrue(any(r['classification'] == 'OBSERVED' for r in data['resources']))
        self.assertFalse(any(r['id'].startswith('tool:python') for r in data['resources']))

    def test_unknown_members_and_stale_evidence_are_errors(self):
        real = catalog.read
        for mutation, error in [('member', 'Unknown relation'), ('evidence', 'Stale evidence')]:
            def read(root, name):
                value = real(root, name)
                if name == 'catalog':
                    if mutation == 'member':
                        value['components'][0]['resources'].append('system:/missing')
                    else:
                        value['relations'][0]['evidence']['text'] = 'nonexistent reviewed evidence'
                return value
            with patch.object(catalog, 'read', side_effect=read), self.assertRaisesRegex(ValueError, error):
                catalog.build()

    def test_graph_cycles_terminate_and_preserve_types(self):
        data = catalog.build()
        result = catalog.dependencies(data, 'tailscale')
        self.assertLess(len(result['relations']), len(data['relations']))
        self.assertIn('before', {r['relation'] for r in result['relations']})
        self.assertIn('wants', {r['relation'] for r in result['relations']})
        incoming = catalog.dependencies(data, 'protonvpn', reverse=True)
        self.assertIn('component:routing', {r['id'] for r in incoming['resources']})
        self.assertTrue(catalog.mermaid(result).startswith('flowchart LR'))

    def test_dependencies_do_not_adopt_their_resources(self):
        data = catalog.build()
        own = catalog.members(data, 'component:tailscale')
        self.assertIn('package:tailscale', own)
        self.assertNotIn('home:.config/Proton/VPN/settings.json', own)

    def test_observed_services_and_managed_dropins_do_not_declare_enablement(self):
        data = catalog.build()
        result = catalog.inspect(data, 'service:user:dms.service')
        service = result['resource']
        self.assertEqual(service['classification'], 'OBSERVED')
        self.assertFalse(service['declarative'])
        self.assertNotIn('desired', service)
        self.assertIn('home:.config/systemd/user/dms.service.d/10-hyprland.conf',
                      {r['id'] for r in result['resources']})
        self.assertEqual(service['observed'], 'unknown')
        self.assertIn('published_observation', service)

    def test_list_and_inspect_json_are_offline(self):
        for command in (['inspect', 'tailscale', '--json'], ['list', 'packages', '--json'], ['docs', '--json']):
            with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(ws.main(command), 0)
            data = json.loads(output.getvalue())
            self.assertTrue(data)
            run.assert_not_called()
            if command[:2] == ['list', 'packages']:
                self.assertIn('package:tailscale', {r['id'] for r in data['resources']})

    def test_recovery_preview_never_executes(self):
        for command in (['rollback', '--layer', 'system'], ['recover'],
                        ['rollback', '--layer', 'home', '--backup', '/tmp/backup', '--json']):
            with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ws.main(command), 0)
            run.assert_not_called()
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'requires --backup'):
            ws.main(['rollback', '--layer', 'home'])

    def test_recovery_delegates_arguments_to_legacy_manager(self):
        with patch.object(ws.subprocess, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            ws.main(['recover', '--execute'])
        argv = run.call_args.args[0]
        self.assertEqual(argv[1:], [str(ws.ROOT / 'scripts/system.py'), 'recover'])
        self.assertTrue(run.call_args.kwargs['check'])

    def test_management_document_links_resolve(self):
        names = ['README.md', 'docs/INDEX.md', 'docs/GETTING-STARTED.md', 'docs/OPERATIONS.md',
                 'docs/RECOVERY.md', 'docs/COVERAGE.md', 'docs/AUDIT-2026-10-20.md',
                 'docs/TOOLS.md', 'docs/DESKTOP-GUIDE.md', 'docs/adr/0001-domain-management.md']
        paths = [ws.ROOT / name for name in names] + list((ws.ROOT / 'docs/domains').glob('*.md'))
        paths += [ws.ROOT / 'domains/networking/README.md']
        for path in paths:
            for target in re.findall(r'\]\(([^)]+)\)', path.read_text()):
                if '://' in target or target.startswith('#'):
                    continue
                self.assertTrue((path.parent / target.split('#')[0]).exists(), (path, target))
