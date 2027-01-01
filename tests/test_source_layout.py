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
    def test_opt_in_selection_is_reviewed(self):
        # opt_in decides when a target is created, not its content; review membership here.
        entries = json.loads(manage.MANIFEST.read_text())['files']
        selected = {e['target']: e['opt_in'] for e in entries if 'opt_in' in e}
        self.assertEqual(selected, dict.fromkeys([
            '.config/hypr/conf/coucou-voice.lua', '.config/coucou/settings.json',
            '.local/share/applications/fr.louisraille.coucou.desktop', '.local/share/coucou/Flow/prefs.json',
            '.config/autostart/Coucou.desktop', '.local/bin/coucou-spotify-background',
            '.local/libexec/coucou-dms-environment', '.local/bin/coucou'], 'coucou'))

    def reviewed_content_sha(self, root, target, sha, profile='original'):
        changes = json.loads((root / 'tests/fixtures/reviewed-home-content-changes.json').read_text())
        self.assertEqual(changes['schema'], 1)
        reviewed = changes['changes'].get(target)
        if reviewed:
            if 'profiles' in reviewed:
                reviewed = reviewed['profiles'].get(profile)
                if reviewed is None:
                    return sha
            self.assertTrue(reviewed['reason'])
            self.assertEqual(sha, reviewed['after_sha256'])
            return reviewed['before_sha256']
        return sha

    def test_migrated_home_payloads_and_profiles_preserve_the_reviewed_contract(self):
        root = manage.ROOT
        before = json.loads((root / 'tests/fixtures/source-layout-before.json').read_text())
        reconciliation = json.loads((root / 'tests/fixtures/source-reconciliation.json').read_text())
        functional = json.loads((root / 'tests/fixtures/reviewed-system-source-changes.json').read_text())
        policies = json.loads((root / 'tests/fixtures/reviewed-home-policy-changes.json').read_text())
        migrations = json.loads((root / 'tests/fixtures/reviewed-home-target-migrations.json').read_text())
        migrated = {record['after']['target']: record for record in migrations['changes'].values()}
        self.assertEqual(migrations['schema'], 1)
        self.assertEqual(len(migrated), len(migrations['changes']))
        self.assertEqual(functional['schema'], 1)
        self.assertEqual(policies['schema'], 1)
        manifest = json.loads(manage.MANIFEST.read_text())
        for profile in ('original', 'portable'):
            rows = []
            for entry in manifest['files']:
                source = home_source(root, entry, profile)
                self.assertTrue(str(source.relative_to(root)).startswith('domains/'))
                contract = {k: v for k, v in entry.items() if k not in ('source', 'domain', 'profiles', 'opt_in')}
                sha = hashlib.sha256(source.read_bytes()).hexdigest()
                sha = self.reviewed_content_sha(root, entry['target'], sha, profile)
                migration = migrated.get(entry['target'])
                if migration:
                    self.assertTrue(migrations['reason'])
                    self.assertEqual(entry['source'], migration['source_after'])
                    self.assertEqual(contract, migration['after'])
                    self.assertEqual(sha, migration['after_sha256'])
                    self.assertFalse((root / migration['source_before']).exists())
                    contract, sha = migration['before'], migration['before_sha256']
                historical_target = contract['target']
                addition = policies.get('additions', {}).get(historical_target)
                if addition:
                    self.assertTrue(addition['reason'])
                    self.assertEqual(contract, addition['entry'])
                    self.assertEqual(sha, addition['sha256'])
                    continue
                if historical_target in before.get('subsequent_additions', []) + reconciliation['additions']:
                    continue
                reviewed_policy = policies['changes'].get(historical_target)
                if reviewed_policy:
                    self.assertTrue(reviewed_policy['reason'])
                    self.assertEqual(contract, reviewed_policy['after'])
                    payload = reviewed_policy.get('profiles', {}).get(profile, reviewed_policy)
                    self.assertEqual(sha, payload['after_sha256'])
                    if reviewed_policy.get('source_after'):
                        self.assertEqual(entry['profiles'][profile] if profile in entry.get('profiles', {}) else entry['source'],
                                         payload.get('source_after', reviewed_policy['source_after']))
                        self.assertFalse((root / payload.get('source_before', reviewed_policy['source_before'])).exists())
                    contract, sha = reviewed_policy['before'], payload['before_sha256']
                reviewed = reconciliation['changes'].get(historical_target)
                if reviewed:
                    self.assertEqual(contract, reviewed['after'])
                    self.assertEqual(sha, reviewed['after_sha256'])
                    contract, sha = reviewed['before'], reviewed['before_sha256']
                if historical_target in before['intentional_content_changes']:
                    sha = 'explicit-functional-change'
                rows.append({**contract, 'sha256': sha})
            for target, record in policies.get('retired', {}).items():
                self.assertNotIn(target, {e['target'] for e in manifest['files'] + manifest['symlinks']})
                self.assertTrue(record['reason'])
                if record['kind'] == 'files':
                    self.assertFalse((root / record['source_before']).exists())
                    previous = next(i for i, row in enumerate(rows) if row['target'] == record['after_target'])
                    rows.insert(previous + 1, dict(record['before'], sha256=record['before_sha256']))
            self.assertEqual(hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(), before[profile])
        links = [{k: v for k, v in e.items() if k != 'domain'} for e in manifest['symlinks']]
        for record in policies.get('retired', {}).values():
            if record['kind'] == 'symlinks':
                previous = next(i for i, row in enumerate(links) if row['target'] == record['after_target'])
                links.insert(previous + 1, record['before'])
        self.assertEqual(hashlib.sha256(json.dumps(links, sort_keys=True).encode()).hexdigest(), before['links'])
        for record in before['system_contract']:
            entry = next(e for e in system.MANIFEST['files'] if e['path'] == record['path'])
            reviewed = functional['changes'].get(entry['path'])
            self.assertEqual({k: v for k, v in entry.items() if k not in ('source', 'domain')},
                             reviewed['after'] if reviewed and 'after' in reviewed else
                             {k: v for k, v in record.items() if k != 'sha256'})
            sha = hashlib.sha256(system.repo_file(entry['path']).read_bytes()).hexdigest()
            if reviewed:
                self.assertTrue(reviewed['reason'])
                self.assertEqual(sha, reviewed['after_sha256'])
                self.assertEqual(record['sha256'], reviewed['before_sha256'])
            else:
                self.assertEqual(sha, record['sha256'])

    def test_reviewed_additions_preserve_their_source_contract_without_git_history(self):
        proof = json.loads((manage.ROOT / 'tests/fixtures/source-reconciliation.json').read_text())
        entries = {e['target']: e for e in json.loads(manage.MANIFEST.read_text())['files']}
        additions = json.loads((manage.ROOT / 'tests/fixtures/reviewed-home-policy-changes.json').read_text())
        migrations = json.loads((manage.ROOT / 'tests/fixtures/reviewed-home-target-migrations.json').read_text())['changes']
        def historical(target):
            migration = migrations.get(target)
            entry = entries[migration['after']['target'] if migration else target]
            contract = {k: v for k, v in entry.items() if k not in ('source', 'domain', 'profiles', 'opt_in')}
            sha = hashlib.sha256(home_source(manage.ROOT, entry).read_bytes()).hexdigest()
            sha = self.reviewed_content_sha(manage.ROOT, target, sha)
            if migration:
                self.assertEqual(contract, migration['after'])
                self.assertEqual(sha, migration['after_sha256'])
                contract, sha = migration['before'], migration['before_sha256']
            return contract, sha
        for target, record in additions.get('additions', {}).items():
            contract, sha = historical(target)
            self.assertEqual(contract, record['entry'])
            self.assertEqual(sha, record['sha256'])
        retired = additions.get('retired_additions', {})
        self.assertTrue(set(retired) <= set(proof['added_contracts']))
        for target, record in retired.items():
            previous = proof['added_contracts'][target]
            reviewed = additions['changes'].get(target)
            self.assertNotIn(target, entries)
            self.assertTrue(record['reason'])
            self.assertFalse((manage.ROOT / record['source_before']).exists())
            self.assertEqual(record['entry'], reviewed['after'] if reviewed else previous['entry'])
            self.assertEqual(record['sha256'], reviewed['after_sha256'] if reviewed else previous['sha256'])
        for target, record in proof['added_contracts'].items():
            if target in retired:
                continue
            contract, sha = historical(target)
            reviewed = additions['changes'].get(target)
            if reviewed:
                self.assertTrue(reviewed['reason'])
                self.assertEqual(contract, reviewed['after'])
                self.assertEqual(sha, reviewed['after_sha256'])
                contract, sha = reviewed['before'], reviewed['before_sha256']
            self.assertEqual(contract, record['entry'])
            self.assertEqual(sha, record['sha256'])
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

    def test_fedora_home_plan_excludes_postgresql_units(self):
        manifest = json.loads(manage.MANIFEST.read_text())
        self.assertFalse(any(Path(entry['target']).name.startswith('postgres-ops-')
                             for entry in manifest['files'] + manifest['symlinks']))
        units = manage.ROOT / 'domains/services/home/.config/systemd/user'
        self.assertEqual(list(units.glob('postgres-ops-*')), [])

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
