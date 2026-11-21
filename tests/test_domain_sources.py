"""Physical source migration cannot change the deployment contract."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import system
from workstation_core.sources import system_source


class DomainSourcesTests(unittest.TestCase):
    def test_network_payload_matches_pre_migration_contract(self):
        old = json.loads((Path(__file__).parent / 'fixtures/network-before-migration.json').read_text())
        reviewed = json.loads((Path(__file__).parent / 'fixtures/reviewed-system-source-changes.json').read_text())['changes']
        self.assertEqual(old['group'], system.MANIFEST['groups']['network'])
        tx = system.transaction(['network'], compile_selinux=False)
        self.assertEqual(len(tx['files']), len(old['files']))
        for record in old['files']:
            entry = next(e for e in system.MANIFEST['files'] if e['path'] == record['path'])
            # ADR 0022 moves the shared DNF policy, preserving this legacy
            # group's exact payload, mode, target and recovery contract.
            domain = 'packages' if entry['path'] == '/etc/dnf/repos.override.d/99-config_manager.repo' else 'networking'
            self.assertEqual(entry['source'], 'domains/' + domain + '/files' + entry['path'])
            self.assertEqual(entry['domain'], domain)
            self.assertEqual({k: v for k, v in entry.items() if k not in ('source', 'domain')},
                             {k: v for k, v in record.items() if k != 'sha256'})
            sha = hashlib.sha256(system.repo_file(entry['path']).read_bytes()).hexdigest()
            change = reviewed.get(entry['path'])
            if change:
                self.assertTrue(change['reason'])
                self.assertEqual(sha, change['after_sha256'])
                self.assertEqual(record['sha256'], change['before_sha256'])
            else:
                self.assertEqual(sha, record['sha256'])
            deployed = next(f for f in tx['files'] if f['path'] == entry['path'])
            self.assertEqual(base64.b64decode(deployed['content_b64']), system.wanted(entry['path']))
            self.assertNotIn('source', deployed)

    def test_legacy_source_and_domain_source_are_supported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            legacy = root / 'system/root/etc/test.conf'
            legacy.parent.mkdir(parents=True)
            legacy.write_text('old')
            source = root / 'domains/example/file'
            source.parent.mkdir(parents=True)
            source.write_text('new')
            self.assertEqual(system_source(root, {'path': '/etc/test.conf'}), legacy)
            self.assertEqual(system_source(root, {'path': '/etc/test.conf', 'source': 'domains/example/file'}), source)
            for value in ('../outside', '/etc/passwd'):
                with self.assertRaises(ValueError):
                    system_source(root, {'path': '/etc/test.conf', 'source': value})
            (root / 'alias').symlink_to(source.parent, target_is_directory=True)
            with self.assertRaises(ValueError):
                system_source(root, {'path': '/etc/test.conf', 'source': 'alias/file'})
            (root / 'file-link').symlink_to(source)
            with self.assertRaises(ValueError):
                system_source(root, {'path': '/etc/test.conf', 'source': 'file-link'})

    def test_capture_updates_only_mapped_source_in_temporary_repository(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'domains/networking/test'
            source.parent.mkdir(parents=True)
            source.write_bytes(b'old')
            entry = dict(path='/etc/test.conf', source='domains/networking/test', group='network')
            with patch.object(system, 'ROOT', root), patch.object(system, 'MANIFEST', {'files': [entry], 'groups': {'network': {}}}), \
                    patch.object(system, 'diff', return_value=[('UPDATE', entry, b'new')]):
                system.capture(['network'], True)
            self.assertEqual(source.read_bytes(), b'new')
            self.assertFalse((root / 'system/root/etc/test.conf').exists())
