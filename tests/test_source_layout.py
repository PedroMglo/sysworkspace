"""The repository layout must not change supported installation payloads or paths."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
import system
from workstation_core.sources import home_source, home_sources


class SourceLayoutTests(unittest.TestCase):
    def test_migrated_home_payloads_and_profiles_preserve_the_reviewed_contract(self):
        root = manage.ROOT
        before = json.loads((root / 'tests/fixtures/source-layout-before.json').read_text())
        reconciliation = json.loads((root / 'tests/fixtures/source-reconciliation.json').read_text())
        manifest = json.loads(manage.MANIFEST.read_text())
        for profile in ('original', 'portable'):
            rows = []
            for entry in manifest['files']:
                source = home_source(root, entry, profile)
                self.assertTrue(str(source.relative_to(root)).startswith('domains/'))
                if entry['target'] in before.get('subsequent_additions', []) + reconciliation['additions']:
                    continue
                contract = {k: v for k, v in entry.items() if k not in ('source', 'domain', 'profiles')}
                sha = hashlib.sha256(source.read_bytes()).hexdigest()
                reviewed = reconciliation['changes'].get(entry['target'])
                if reviewed:
                    self.assertEqual(contract, reviewed['after'])
                    self.assertEqual(sha, reviewed['after_sha256'])
                    contract, sha = reviewed['before'], reviewed['before_sha256']
                if entry['target'] in before['intentional_content_changes']:
                    sha = 'explicit-functional-change'
                rows.append({**contract, 'sha256': sha})
            self.assertEqual(hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(), before[profile])
        links = [{k: v for k, v in e.items() if k != 'domain'} for e in manifest['symlinks']]
        self.assertEqual(hashlib.sha256(json.dumps(links, sort_keys=True).encode()).hexdigest(), before['links'])
        for record in before['system_contract']:
            entry = next(e for e in system.MANIFEST['files'] if e['path'] == record['path'])
            self.assertEqual({k: v for k, v in entry.items() if k not in ('source', 'domain')},
                             {k: v for k, v in record.items() if k != 'sha256'})
            self.assertEqual(hashlib.sha256(system.repo_file(entry['path']).read_bytes()).hexdigest(), record['sha256'])

    def test_reviewed_additions_preserve_their_source_contract_without_git_history(self):
        proof = json.loads((manage.ROOT / 'tests/fixtures/source-reconciliation.json').read_text())
        entries = {e['target']: e for e in json.loads(manage.MANIFEST.read_text())['files']}
        for target, record in proof['added_contracts'].items():
            entry = entries[target]
            self.assertEqual({k: v for k, v in entry.items() if k not in ('source', 'domain', 'profiles')}, record['entry'])
            self.assertEqual(hashlib.sha256(home_source(manage.ROOT, entry).read_bytes()).hexdigest(), record['sha256'])
        for target, record in proof['system_additions'].items():
            entry = next(e for e in system.MANIFEST['files'] if e['path'] == target)
            self.assertEqual({k: v for k, v in entry.items() if k not in ('source', 'domain')}, record['entry'])
            self.assertEqual(hashlib.sha256(system.repo_file(target).read_bytes()).hexdigest(), record['sha256'])

    def test_checkout_location_is_independent_of_deployment_and_rollback(self):
        with tempfile.TemporaryDirectory() as temp:
            root, home = Path(temp) / 'arbitrary-checkout', Path(temp) / 'account'
            manifest = json.loads(manage.MANIFEST.read_text())
            (root / 'manifests').mkdir(parents=True)
            (root / 'manifests/files.json').write_text(json.dumps(manifest))
            sources = {e['source'] for e in manifest['files']}
            sources.update(p for e in manifest['files'] for p in e.get('profiles', {}).values())
            for relative in sources:
                destination = root / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(manage.ROOT / relative, destination)
            with patch.object(manage, 'ROOT', root), patch.object(manage, 'MANIFEST', root / 'manifests/files.json'), contextlib.redirect_stdout(io.StringIO()):
                backup = manage.apply(home, 'portable')
                self.assertIsNone(manage.apply(home, 'portable'))
                self.assertTrue((home / '.config/hypr/conf/ecras.lua').is_file())
                manage.rollback(home, backup)
                self.assertFalse((home / '.config/hypr/conf/ecras.lua').exists())

    def test_source_maps_do_not_need_a_shadow_home_directory(self):
        paths = home_sources(manage.ROOT)
        self.assertTrue(paths)
        self.assertTrue(all('domains' in path.relative_to(manage.ROOT).parts for path in paths.values()))
        self.assertNotEqual(paths['.local/bin/rede'].parents[2], paths['.local/bin/ficheiros'].parents[2])

    def test_only_legacy_manifests_discover_legacy_profile_overrides(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, text in [('domains/desktop/home/setting', 'authoritative'),
                               ('home/setting', 'legacy'), ('profiles/portable/home/setting', 'old override')]:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            entry = {'source': 'domains/desktop/home/setting', 'target': 'setting'}
            self.assertEqual(home_source(root, entry, 'portable').read_text(), 'authoritative')
            self.assertEqual(home_source(root, dict(entry, source='home/setting'), 'portable').read_text(), 'old override')
