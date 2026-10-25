"""Source byte reviews preserve historical contracts and concurrent proposals."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import manage
from workstation_core.experience import source_reviews, versioning
import test_experience_operations as fixtures
from test_experience import git, synthetic_repository


class SourceReviewTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        fixture = self.fixture
        contract = {k: v for k, v in fixture.entry.items() if k not in ('source', 'profiles', 'domain')}
        self.before_hash = hashlib.sha256(fixture.source.read_bytes()).hexdigest()
        self.proof = fixture.root / source_reviews.POLICY
        self.proof.parent.mkdir(parents=True)
        self.data = dict(schema=1, changes={fixture.target_name: dict(before=contract, after=contract,
                         before_sha256='a' * 64, after_sha256=self.before_hash, reason='Previous reviewed change')}, additions={})
        self.proof.write_text(json.dumps(self.data, indent=2) + '\n')
        self.revision = synthetic_repository(fixture.root, [fixture.source_name, 'manifests/files.json', source_reviews.POLICY])
        fixture.source.write_text('{"theme": "reviewed"}\n')

    def prepare(self):
        return versioning.prepare(self.fixture.service, self.fixture.identifier, self.fixture.operations.scanner)

    def test_proposal_and_explicit_preparation_keep_before_contract_and_unrelated_index(self):
        fixture = self.fixture
        git(fixture.root, 'add', '--', 'tracked')
        index = (fixture.root / '.git/index').read_bytes()
        plan = self.prepare()
        self.assertEqual(plan['metadata']['status'], 'pending')
        self.assertEqual(plan['paths'], [fixture.source_name, source_reviews.POLICY])
        self.assertEqual(json.loads(self.proof.read_text()), self.data)
        versioning.prepare_metadata(fixture.service, fixture.identifier, plan['token'], fixture.operations.scanner)
        updated = json.loads(self.proof.read_text())['changes'][fixture.target_name]
        previous = self.data['changes'][fixture.target_name]
        self.assertEqual(updated['before'], previous['before'])
        self.assertEqual(updated['before_sha256'], previous['before_sha256'])
        self.assertEqual(updated['after'], previous['after'])
        self.assertEqual(updated['after_sha256'], hashlib.sha256(fixture.source.read_bytes()).hexdigest())
        self.assertEqual((fixture.root / '.git/index').read_bytes(), index)
        self.assertEqual(self.prepare()['metadata']['status'], 'prepared')

    def test_concurrent_metadata_proposal_is_visible_and_never_overwritten(self):
        plan = self.prepare()
        self.proof.write_text(self.proof.read_text() + ' ')
        expected = self.proof.read_bytes()
        updated = self.prepare()
        self.assertFalse(updated['metadata']['supported'])
        self.assertEqual(updated['metadata']['status'], 'manual-review')
        with self.assertRaises(ValueError):
            versioning.prepare_metadata(self.fixture.service, self.fixture.identifier, plan['token'], self.fixture.operations.scanner)
        self.assertEqual(self.proof.read_bytes(), expected)

    def test_edit_during_metadata_publication_is_preserved(self):
        plan = self.prepare()
        original = manage.atomic_file
        def race(path, *args, **kwargs):
            if path == self.proof:
                self.proof.write_text(self.proof.read_text() + ' ')
            return original(path, *args, **kwargs)
        with patch.object(manage, 'atomic_file', side_effect=race), self.assertRaisesRegex(ValueError, 'concorrente'):
            versioning.prepare_metadata(self.fixture.service, self.fixture.identifier, plan['token'], self.fixture.operations.scanner)
        self.assertTrue(self.proof.read_text().endswith(' '))
        self.assertEqual(json.loads(self.proof.read_text()), self.data)

    def test_default_and_portable_sources_have_independent_after_hashes(self):
        fixture = self.fixture
        original = fixture.source.read_text()
        portable_name = 'domains/desktop/profiles/portable/home/preferences.json'
        portable = fixture.root / portable_name
        portable.parent.mkdir(parents=True)
        portable.write_text('{"theme": "portable"}\n')
        manifest = json.loads((fixture.root / 'manifests/files.json').read_text())
        manifest['files'][0]['profiles'] = dict(portable=portable_name)
        (fixture.root / 'manifests/files.json').write_text(json.dumps(manifest))
        fixture.entry.update(profiles=dict(portable=portable_name))
        self.data['changes'][fixture.target_name]['after_sha256'] = hashlib.sha256(original.encode()).hexdigest()
        portable_hash = hashlib.sha256(portable.read_bytes()).hexdigest()
        self.data['changes'][fixture.target_name]['profiles'] = dict(portable=dict(before_sha256='b' * 64, after_sha256=portable_hash))
        self.proof.write_text(json.dumps(self.data, indent=2) + '\n')
        synthetic_repository(fixture.root, [fixture.source_name, portable_name, 'manifests/files.json', source_reviews.POLICY])
        portable.write_text('{"theme": "portable reviewed"}\n')
        from workstation_core.experience.model import Context
        from workstation_core.experience.read_service import ReadService
        service = ReadService(Context(fixture.root, fixture.home, 'portable'), factory=lambda root: fixture.data)
        plan = versioning.prepare(service, fixture.identifier, fixture.operations.scanner)
        versioning.prepare_metadata(service, fixture.identifier, plan['token'], fixture.operations.scanner)
        updated = json.loads(self.proof.read_text())['changes'][fixture.target_name]
        self.assertEqual(updated['after_sha256'], hashlib.sha256(original.encode()).hexdigest())
        self.assertEqual(updated['profiles']['portable']['before_sha256'], 'b' * 64)
        self.assertEqual(updated['profiles']['portable']['after_sha256'], hashlib.sha256(portable.read_bytes()).hexdigest())
