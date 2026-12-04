import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import capture_inventory as coverage_module
import tooling


class ToolingTests(unittest.TestCase):
    def data(self):
        return {'vscode_extensions': [{'id': 'publisher.extension', 'version': '1.2.3'}],
                'uv_tools': [{'name': 'ruff', 'version': '1.0.0', 'registry': 'pypi'},
                             {'name': 'private', 'version': '1.0.0', 'registry': 'manual'}],
                'npm_packages': [{'name': '@scope/tool', 'version': '1.0.0'}]}

    def test_locked_plan_keeps_sources_separate_and_skips_unknown_provenance(self):
        commands = tooling.plan(self.data(), ['vscode', 'uv', 'npm'], locked=True)
        self.assertEqual(commands, [['code', '--install-extension', 'publisher.extension@1.2.3'],
            ['uv', 'tool', 'install', 'ruff==1.0.0'], ['npm', 'install', '--global', '@scope/tool@1.0.0']])

    def test_pinned_tool_python_is_installed_once_before_the_tools(self):
        data = self.data()
        data['uv_tools'] += [{'name': 'fabric', 'version': '1.0.0', 'registry': 'pypi', 'python': '3.13'},
                             {'name': 'other', 'version': '1.0.0', 'registry': 'pypi', 'python': '3.13'}]
        commands = tooling.plan(data, ['uv'])
        self.assertEqual(commands[0], ['uv', 'python', 'install', '3.13'])
        self.assertEqual(sum(c[:2] == ['uv', 'python'] for c in commands), 1)
        self.assertIn(['uv', 'tool', 'install', '--python', '3.13', 'fabric'], commands)

    def test_manifest_cannot_turn_package_ids_into_options_or_urls(self):
        data = self.data()
        data['uv_tools'][0]['name'] = '--python=/tmp/untrusted'
        with self.assertRaises(ValueError):
            tooling.plan(data, ['uv'])
        data = self.data()
        data['npm_packages'][0]['name'] = 'https://untrusted.example/tool.tgz'
        with self.assertRaises(ValueError):
            tooling.plan(data, ['npm'])

    def test_apply_requires_kind_and_executes_nothing_without_it(self):
        with patch.object(tooling, 'MANIFEST') as manifest, patch.object(tooling.subprocess, 'run') as run:
            manifest.read_text.return_value = json.dumps(self.data())
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                tooling.main(['apply'])
            run.assert_not_called()

    def test_capture_filters_account_and_location_fields_from_extensions(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            file = home / '.vscode/extensions/extensions.json'
            file.parent.mkdir(parents=True)
            file.write_text(json.dumps([{'identifier': {'id': 'publisher.extension', 'uuid': 'private-id'},
                'version': '1.2.3', 'location': '/private/location', 'metadata': {'account': 'private'}}]))
            with patch.object(tooling.subprocess, 'run', side_effect=FileNotFoundError), patch.object(tooling, 'distributions', return_value=[]):
                captured = tooling.capture(home)
            self.assertEqual(captured['vscode_extensions'], [{'id': 'publisher.extension', 'version': '1.2.3'}])
            self.assertNotIn('private', json.dumps(captured))

    def test_unknown_inventory_is_not_silently_adopted(self):
        result = coverage_module.classify_package('unknown-tool', {}, [])
        self.assertEqual(result['kind'], 'review')


if __name__ == '__main__':
    unittest.main()
