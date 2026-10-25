"""Editor selection is an argv preview and never a shell or native-target writer."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core.experience.editing import editor_request, execute_editor
import test_experience_operations as fixtures


class EditingExperienceTests(unittest.TestCase):
    def setUp(self):
        fixture = fixtures.HomeExperienceTests('test_apply_checkout_is_explicitly_a_proposal_and_requires_fresh_state')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture

    def test_preview_selects_authoritative_source_without_running_shell_or_editor(self):
        with patch.dict(os.environ, {'VISUAL': 'example-editor --wait'}), \
                patch('shutil.which', return_value='/usr/bin/example-editor'), \
                patch('subprocess.run', side_effect=AssertionError('Preview ran program')):
            self.fixture.service.initialize = lambda: None
            self.fixture.service.resources = {r['id']: r for r in self.fixture.data['resources']}
            result = editor_request(self.fixture.service, self.fixture.identifier)
        self.assertEqual(result['argv'], ['/usr/bin/example-editor', '--wait', str(self.fixture.source)])
        self.assertNotEqual(result['source'], str(self.fixture.target))
        self.assertFalse(result['execute'])
        self.assertFalse(result['evaluated'])

    def test_shell_punctuation_is_not_interpreted_and_noninteractive_execution_refused(self):
        with patch.dict(os.environ, {'VISUAL': 'editor; unwanted-action'}), patch('shutil.which', return_value=None):
            with self.assertRaisesRegex(ValueError, 'indisponível'):
                editor_request(self.fixture.service, self.fixture.identifier)
        with patch('sys.stdin.isatty', return_value=False), patch('subprocess.run') as run:
            with self.assertRaisesRegex(ValueError, 'TTY'):
                execute_editor(self.fixture.service, self.fixture.identifier)
            run.assert_not_called()
