"""AI inventory stays local and actions validate fresh identities before mutations."""
from repo_sources import source as repo_source
from contextlib import closing
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
ID = '00000000-0000-4000-8000-000000000001'


def load():
    loader = SourceFileLoader('ai_bar', str(repo_source('.local/bin/ia-barra')))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


class AIBar(unittest.TestCase):
    def setUp(self):
        self.mod = load()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.mod.HOME = Path(temporary.name)
        self.mod.CODEX_HOME = self.mod.HOME / '.codex'
        self.mod.CACHE = self.mod.HOME / '.cache/ia-barra'

    def test_codex_status_distinguishes_working_idle_and_attention(self):
        for flag in ('waitingOnApproval', 'waitingOnUserInput'):
            self.assertEqual(self.mod.codex_state({'type': 'active', 'activeFlags': [flag]}), 'attention')
        self.assertEqual(self.mod.codex_state({'type': 'active'}), 'working')
        self.assertEqual(self.mod.codex_state({'type': 'idle'}), 'idle')
        self.assertEqual(self.mod.codex_state({'type': 'notLoaded'}), 'saved')

    def test_model_capabilities_are_cached_by_digest_but_residency_stays_live(self):
        models = [{'name': 'example:a', 'digest': 'one'}, {'name': 'example:b', 'digest': 'one'}]
        calls = []
        loaded = []

        def request(endpoint, body=None):
            calls.append(endpoint)
            return {'tags': {'models': models}, 'ps': {'models': loaded},
                    'show': {'capabilities': ['completion']}}[endpoint]

        with patch.object(self.mod, 'ollama_request', side_effect=request):
            rows, available = self.mod.ollama_inventory()
            self.assertTrue(available)
            self.assertEqual(calls.count('show'), 1)
            self.assertTrue(all(row['chat'] for row in rows))
            loaded.append({'name': 'example:a', 'digest': 'one', 'size': 1024})
            rows, _ = self.mod.ollama_inventory()
            self.assertTrue(all(row['loaded'] for row in rows))
            self.assertEqual(calls.count('show'), 1)
            self.assertEqual(calls.count('ps'), 2)
            models[0]['digest'] = 'two'
            self.mod.ollama_inventory()
            self.assertEqual(calls.count('show'), 2)
            models.clear()
            self.mod.ollama_inventory()
            self.assertEqual(self.mod.cache_read('model-capabilities'), {})

    def test_capabilities_failure_is_unknown_and_retried_without_poisoning_inventory(self):
        clock = [1000]
        calls = []

        def request(endpoint, body=None):
            calls.append(endpoint)
            if endpoint == 'show':
                if clock[0] < 1030:
                    raise OSError('unavailable')
                return {'capabilities': ['embedding']}
            return {'models': [{'name': 'example', 'digest': 'one'}] if endpoint == 'tags' else []}

        with patch.object(self.mod.time, 'time', side_effect=lambda: clock[0]), \
                patch.object(self.mod, 'ollama_request', side_effect=request):
            rows, available = self.mod.ollama_inventory()
            self.assertTrue(available)
            self.assertFalse(rows[0]['capabilities_known'])
            self.assertFalse(rows[0]['embedding'])
            self.mod.ollama_inventory()
            self.assertEqual(calls.count('show'), 1)
            clock[0] = 1031
            rows, _ = self.mod.ollama_inventory()
            self.assertTrue(rows[0]['capabilities_known'])
            self.assertTrue(rows[0]['embedding'])
            self.assertEqual(calls.count('show'), 2)

    def test_bad_cache_and_cache_write_failure_do_not_hide_available_models(self):
        self.mod.cache_write('model-capabilities', [])
        self.assertEqual(self.mod.cache_read('model-capabilities'), {})
        response = [{'models': [{'name': 'example', 'digest': 'one'}]}, {'models': []}, {'capabilities': ['completion']}]
        with patch.object(self.mod, 'ollama_request', side_effect=response), \
                patch.object(self.mod, 'cache_write', side_effect=OSError('full')):
            rows, available = self.mod.ollama_inventory()
        self.assertTrue(available)
        self.assertTrue(rows[0]['chat'])

    def test_model_usage_distinguishes_unknown_from_zero(self):
        for key in ('disk', 'model_memory', 'model_vram'):
            self.assertEqual(self.mod.local_resources([], True)[key], 0)
            self.assertIsNone(self.mod.local_resources([], False)[key])

    def test_agent_counts_match_reference_for_cycles_orphans_and_nested_history(self):
        rows = [self.mod.session('codex', ident, parent=parent, state=state) for ident, parent, state in
                [('a', 'b', 'idle'), ('b', 'a', 'working'), ('c', 'b', 'saved'),
                 ('d', 'missing', 'idle'), ('e', 'd', 'archived'), ('f', '', 'saved')]]
        expected = {}
        by_id = {r['id']: r for r in rows}
        for row in rows:
            ancestors, current = set(), row
            while current and current['id'] not in ancestors:
                ancestors.add(current['id'])
                current = by_id.get(current['parent'])
            for ancestor in ancestors:
                counts = expected.setdefault(ancestor, [0, 0])
                counts[0] += 1
                counts[1] += row['state'] in self.mod.ACTIVE
        self.mod.enrich_agents(rows)
        for row in rows:
            self.assertEqual([row['agents_total'], row['agents_active']], expected[row['id']])
        first = json.dumps(rows)
        self.mod.enrich_agents(rows)
        self.assertEqual(first, json.dumps(rows))

    def test_codex_history_reads_metadata_without_chat_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with closing(sqlite3.connect(root / 'state_5.sqlite')) as con, con:
                con.execute('CREATE TABLE threads (id TEXT, title TEXT, name TEXT, cwd TEXT, model TEXT, updated_at INTEGER, archived INTEGER)')
                con.execute('INSERT INTO threads VALUES (?, ?, ?, ?, ?, ?, ?)', (ID, 'Example', '', tmp, 'model-x', 2, 0))
            api = Mock()
            api.call.side_effect = [
                {'data': [ID]},
                {'data': [{'id': ID, 'name': 'Example', 'cwd': tmp, 'model': 'model-x', 'updatedAt': 3,
                           'status': {'type': 'active'}, 'preview': 'private conversation',
                           'turns': [{'items': ['private items']}]}]},
            ]
            with patch.object(self.mod, 'CODEX_HOME', root), patch.object(self.mod, 'CodexSocket', return_value=api):
                rows, total, live, note = self.mod.codex_inventory()
            self.assertEqual(total, 1)
            self.assertTrue(live)
            self.assertFalse(note)
            self.assertEqual(rows[0]['state'], 'working')
            self.assertNotIn('private', json.dumps(rows))
            with closing(sqlite3.connect(root / 'state_5.sqlite')) as con, con:
                self.assertEqual(con.execute('SELECT count(*) FROM threads').fetchone()[0], 1)

    def test_codex_unavailable_does_not_invent_idle_or_working_status(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(self.mod, 'CODEX_HOME', Path(tmp)), \
                patch.object(self.mod, 'CodexSocket', side_effect=OSError):
            rows, total, live, note = self.mod.codex_inventory()
        self.assertEqual(rows, [])
        self.assertIsNone(total)
        self.assertFalse(live)
        self.assertTrue(note)

    def test_model_aliases_do_not_inflate_unique_model_count(self):
        rows = [self.mod.session('codex', ID, model='model-x', state='working'),
                self.mod.session('codex', 'other', model='model-x', state='idle')]
        models = [{'name': 'example:a', 'digest': 'same-model', 'loaded': True},
                  {'name': 'example:b', 'digest': 'same-model', 'loaded': False}]
        with patch('shutil.which', return_value='/bin/example'), \
                patch.object(self.mod, 'codex_inventory', return_value=(rows, 1, True, '')), \
                patch.object(self.mod, 'copilot_inventory', return_value=([], 0)), \
                patch.object(self.mod, 'claude_inventory', return_value=([], True)), \
                patch.object(self.mod, 'ollama_inventory', return_value=(models, True)), \
                patch.object(self.mod, 'processes', return_value=[{'provider': 'codex', 'session_id': '', 'pid': 22}]):
            data = self.mod.inventory()
        self.assertEqual(data['summary']['sessions'], 2)
        self.assertEqual(data['summary']['models_in_sessions'], 1)
        self.assertEqual(data['summary']['models'], 1)
        self.assertEqual(data['summary']['loaded'], 1)

    def test_archive_refuses_a_thread_that_became_active(self):
        row = self.mod.session('codex', ID)
        api = Mock()
        api.call.return_value = {'thread': {'status': {'type': 'active'}}}
        with patch.object(self.mod, 'inventory', return_value={'sessions': [row]}), \
                patch.object(self.mod, 'CodexSocket', return_value=api):
            with self.assertRaises(self.mod.PanelError):
                self.mod.act('archive', 'codex', ID)
        self.assertEqual([c.args[0] for c in api.call.call_args_list], ['thread/read'])

    def test_interrupt_requests_only_turn_metadata_then_selected_turn(self):
        row = self.mod.session('codex', ID, state='working')
        api = Mock()
        api.call.side_effect = [{'data': [{'id': 'turn-1', 'status': 'inProgress'}]}, {}]
        with patch.object(self.mod, 'inventory', return_value={'sessions': [row]}), \
                patch.object(self.mod, 'CodexSocket', return_value=api):
            self.assertTrue(self.mod.act('interrupt', 'codex', ID)['ok'])
        self.assertEqual(api.call.call_args_list[0].args[1]['itemsView'], 'notLoaded')
        self.assertEqual(api.call.call_args_list[1].args, ('turn/interrupt', {'threadId': ID, 'turnId': 'turn-1'}))

    def test_finished_turn_is_not_interrupted(self):
        row = self.mod.session('codex', ID, state='working')
        api = Mock()
        api.call.return_value = {'data': [{'id': 'turn-old', 'status': 'completed'}]}
        with patch.object(self.mod, 'inventory', return_value={'sessions': [row]}), \
                patch.object(self.mod, 'CodexSocket', return_value=api):
            with self.assertRaises(self.mod.PanelError):
                self.mod.act('interrupt', 'codex', ID)
        self.assertEqual(api.call.call_count, 1)

    def test_process_id_reuse_never_sends_a_signal(self):
        process = {'provider': 'copilot', 'pid': 123, 'start': 'old'}
        row = self.mod.session('copilot', 'proc:123:old', state='running', process=process)
        with patch.object(self.mod, 'inventory', return_value={'sessions': [row]}), \
                patch.object(self.mod, 'processes', return_value=[{**process, 'start': 'new'}]), \
                patch.object(self.mod.os, 'kill') as kill:
            with self.assertRaises(self.mod.PanelError):
                self.mod.act('interrupt', 'copilot', row['id'])
        kill.assert_not_called()

    def test_missing_session_never_launches_a_terminal(self):
        with patch.object(self.mod, 'inventory', return_value={'sessions': []}), \
                patch.object(self.mod, 'spawn_terminal') as spawn:
            with self.assertRaises(self.mod.PanelError):
                self.mod.act('open', 'codex', ID)
        spawn.assert_not_called()

    def test_bad_session_id_is_not_passed_to_cli(self):
        with patch('shutil.which', return_value='/bin/codex'), patch.object(self.mod.subprocess, 'Popen') as spawn:
            with self.assertRaises(self.mod.PanelError):
                self.mod.spawn_terminal('codex', {'id': '--untrusted', 'cwd': '/tmp'})
        spawn.assert_not_called()

    def test_duplicate_terminal_titles_are_not_guessed(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / 'wezterm'
            directory.mkdir()
            for pid in (10001, 10002):
                (directory / f'gui-sock-{pid}').touch()
            result = Mock(returncode=0, stdout=json.dumps([{'pane_id': 1, 'title': 'Example task'}]))
            with patch.dict(os.environ, {'XDG_RUNTIME_DIR': tmp}), \
                    patch.object(Path, 'exists', return_value=True), \
                    patch.object(self.mod, 'run', return_value=result) as run:
                self.assertFalse(self.mod.focus_session(self.mod.session('codex', ID, 'Example task')))
        self.assertEqual(run.call_count, 2)

    def test_copilot_search_includes_legacy_metadata_without_reading_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / '.copilot').mkdir()
            with closing(sqlite3.connect(home / '.copilot/session-store.db')) as con, con:
                con.execute('CREATE TABLE sessions (id TEXT, summary TEXT, cwd TEXT, updated_at TEXT)')
                con.execute('INSERT INTO sessions VALUES (?, ?, ?, ?)', (ID, 'Old project', tmp, '2026-01-01'))
            legacy_id = '00000000-0000-4000-8000-000000000002'
            directory = home / '.copilot/session-state' / legacy_id
            directory.mkdir(parents=True)
            (directory / 'workspace.yaml').write_text(f'id: {legacy_id}\nname: Older example\ncwd: /tmp/path:other\nupdated_at: 2025-01-01\n')
            with patch.object(self.mod, 'HOME', home):
                rows, total = self.mod.copilot_inventory('old')
                self.assertEqual(len(rows), 2)
                self.assertEqual(total, 2)
                rows, _ = self.mod.copilot_inventory("%' OR 1=1")
                self.assertEqual(rows, [])

    def test_resume_uses_literal_argument_vector(self):
        with tempfile.TemporaryDirectory(prefix='ai bar ') as tmp, \
                patch('shutil.which', return_value='/bin/codex'), \
                patch.object(self.mod.subprocess, 'Popen') as spawn:
            spawn.return_value.wait.return_value = 0
            self.mod.spawn_terminal('codex', {'id': ID, 'cwd': tmp})
        self.assertEqual(spawn.call_args.args[0], ['wezterm', 'start', '--always-new-process', '--cwd', tmp, '--', 'codex', 'resume', ID])
        self.assertNotIn('shell', spawn.call_args.kwargs)

    def test_unload_keeps_model_on_disk_and_requires_current_inventory(self):
        with patch.object(self.mod, 'ollama_inventory', return_value=([{'name': 'example:latest', 'loaded': False}], True)), \
                patch.object(self.mod, 'close_model_conversations', return_value=0), \
                patch.object(self.mod, 'ollama_request', return_value={}) as request:
            self.assertTrue(self.mod.act('unload', 'ollama', 'example:latest')['ok'])
        self.assertEqual(request.call_args.args, ('generate', {'model': 'example:latest', 'stream': False, 'keep_alive': 0}))
        with patch.object(self.mod, 'ollama_inventory', return_value=([], True)), \
                patch.object(self.mod, 'ollama_request') as request:
            with self.assertRaises(self.mod.PanelError):
                self.mod.act('unload', 'ollama', 'example:latest')
        request.assert_not_called()

    def test_failed_gui_start_is_not_reported_as_success(self):
        with patch.object(self.mod.subprocess, 'Popen') as spawn:
            spawn.return_value.wait.return_value = 1
            with self.assertRaises(self.mod.PanelError):
                self.mod.launch_gui(['example', 'literal'])

    def test_embedding_model_uses_embed_and_cannot_start_chat(self):
        row = {'name': 'vector:local', 'loaded': False, 'embedding': True, 'chat': False}
        with patch.object(self.mod, 'ollama_inventory', side_effect=[([row], True), ([{**row, 'loaded': True}], True)]), \
                patch.object(self.mod, 'ollama_request', return_value={}) as request:
            self.assertTrue(self.mod.act('load', 'ollama', row['name'], '30m')['ok'])
        self.assertEqual(request.call_args.args, ('embed', {'model': 'vector:local', 'keep_alive': '30m', 'input': []}))
        with patch.object(self.mod, 'ollama_inventory', return_value=([row], True)), patch.object(self.mod, 'launch_gui') as launch:
            with self.assertRaises(self.mod.PanelError):
                self.mod.act('chat', 'ollama', row['name'])
        launch.assert_not_called()

    def test_load_requires_confirmation_from_running_model_inventory(self):
        row = {'name': 'example:local', 'loaded': False}
        with patch.object(self.mod, 'ollama_inventory', return_value=([row], True)), patch.object(self.mod, 'ollama_request'), \
                patch.object(self.mod.time, 'sleep'):
            with self.assertRaises(self.mod.PanelError):
                self.mod.act('load', 'ollama', row['name'])

    def test_quota_labels_use_reported_durations_and_do_not_infer_recovery(self):
        data = {'ordinaryUsageAllowed': False, 'rateLimitsByLimitId': {'codex': {
            'planType': 'example', 'primary': {'usedPercent': 93, 'windowDurationMins': 15, 'resetsAt': 1},
            'secondary': {'usedPercent': 17, 'windowDurationMins': 10080}}}}
        result = self.mod.quota_windows(data)
        self.assertIn('15 min', result['windows'][0]['label'])
        self.assertIn('7 days', result['windows'][1]['label'])
        self.assertTrue(result['blocked'])
        self.assertTrue(result['available'])
        self.assertNotIn('accountId', result)

    def test_quota_cache_limits_network_calls_and_preserves_stale_values(self):
        previous = {'attempted': 1, 'providers': {'codex': {'available': True, 'windows': [{'used': 80}], 'updated': 1}}}
        self.mod.cache_write('usage', previous)
        with patch.object(self.mod, 'CodexSocket', side_effect=OSError), patch.object(self.mod, 'run', side_effect=OSError):
            value = self.mod.usage()
        self.assertTrue(value['providers']['codex']['stale'])
        self.assertEqual(value['providers']['codex']['windows'], [{'used': 80}])
        with patch.object(self.mod, 'CodexSocket') as api:
            self.assertEqual(self.mod.usage(), value)
        api.assert_not_called()

    def test_copilot_credit_quota_is_not_mislabeled_as_premium_requests(self):
        result = self.mod.copilot_quota({'copilot_plan': 'enterprise', 'quota_reset_date': '2026-11-01', 'quota_snapshots': {
            'premium_interactions': {'token_based_billing': True, 'percent_remaining': 0.5, 'quota_remaining': 5,
                                     'entitlement': 1000, 'overage_permitted': True},
            'chat': {'unlimited': True, 'entitlement': 0, 'percent_remaining': 100}}})
        self.assertEqual(len(result['windows']), 1)
        self.assertEqual(result['windows'][0]['label'], 'AI credits')
        self.assertEqual(result['windows'][0]['used'], 99.5)
        self.assertTrue(result['windows'][0]['additional'])
        self.assertFalse(result['blocked'])

    def test_local_client_attribution_requires_an_ollama_session_or_provider(self):
        models = [{'name': 'local:latest', 'digest': 'same'}, {'name': 'alias:tag', 'digest': 'same'}]
        rows = [self.mod.session('ollama', 'local-client', model='local', state='running'),
                self.mod.session('codex', 'local-agent', model='alias:tag', state='working', model_provider='ollama'),
                self.mod.session('codex', 'cloud-agent', model='local', state='working', model_provider='cloud')]
        self.mod.bind_local_models(models, rows)
        self.assertEqual({c['id'] for c in models[0]['clients']}, {'local-client', 'local-agent'})
        self.assertEqual(models[0]['clients'], models[1]['clients'])

    def test_async_unload_waits_for_residency_to_change(self):
        row = {'name': 'example:local', 'loaded': True, 'embedding': True, 'chat': False}
        with patch.object(self.mod, 'ollama_inventory', side_effect=[([row], True), ([row], True), ([{**row, 'loaded': False}], True)]), \
                patch.object(self.mod, 'close_model_conversations', return_value=0), \
                patch.object(self.mod, 'ollama_request'), patch.object(self.mod.time, 'sleep') as sleep:
            self.assertTrue(self.mod.act('unload', 'ollama', row['name'])['ok'])
        sleep.assert_called_once()

    def conversation_fixture(self):
        sock = self.mod.HOME / 'gui-sock-10'
        sock.touch()
        info = sock.stat()
        pane = {'pid': 10, 'start': 'gui-start', 'pane': 7, 'tty': 99, 'socket': sock,
                'socket_identity': (info.st_dev, info.st_ino), 'env': {'WEZTERM_UNIX_SOCKET': str(sock)}}
        client = {'provider': 'ollama', 'pid': 20, 'start': 'client-start', 'tty': 99,
                  'foreground': True, 'model': 'example:tag'}
        return client, pane

    def test_unload_closes_all_model_alias_conversations_before_releasing_memory(self):
        models = [{'name': 'example:tag', 'digest': 'same', 'loaded': False},
                  {'name': 'example:latest', 'digest': 'same', 'loaded': False},
                  {'name': 'different:tag', 'digest': 'other', 'loaded': False}]
        order = []
        def close(names):
            self.assertEqual(names, {'example:tag', 'example'})
            order.append('closed')
            return 2
        with patch.object(self.mod, 'ollama_inventory', return_value=(models, True)), \
                patch.object(self.mod, 'close_model_conversations', side_effect=close), \
                patch.object(self.mod, 'ollama_request', side_effect=lambda *a, **kw: order.append('unloaded')):
            result = self.mod.act('unload', 'ollama', 'example:tag')
        self.assertEqual(order, ['closed', 'unloaded'])
        self.assertEqual(result['closed_conversations'], 2)

    def test_only_the_associated_pane_closes_in_a_shared_window(self):
        client, pane = self.conversation_fixture()
        other = {**client, 'pid': 21, 'tty': 100, 'model': 'other:tag'}
        with patch.object(self.mod, 'processes', side_effect=[[client, other], [client, other], [other]]), \
                patch.object(self.mod, 'conversation_panes', return_value=[pane, {**pane, 'pane': 8, 'tty': 100}]), \
                patch.object(self.mod, 'descends_from', return_value=True), \
                patch.object(self.mod, 'process_start', return_value='gui-start'), \
                patch.object(self.mod, 'run', return_value=Mock(returncode=0)) as run:
            self.assertEqual(self.mod.close_model_conversations({'example:tag'}), 1)
        run.assert_called_once_with(['wezterm', 'cli', '--no-auto-start', 'kill-pane', '--pane-id', '7'], env=pane['env'])

    def test_matching_tty_alone_does_not_identify_a_local_conversation(self):
        client, pane = self.conversation_fixture()
        with patch.object(self.mod, 'processes', return_value=[client]), \
                patch.object(self.mod, 'conversation_panes', return_value=[pane]), \
                patch.object(self.mod, 'descends_from', return_value=False), patch.object(self.mod, 'run') as run:
            with self.assertRaises(self.mod.PanelError):
                self.mod.close_model_conversations({'example:tag'})
        run.assert_not_called()

    def test_ambiguous_pane_and_background_chat_are_not_closed(self):
        client, pane = self.conversation_fixture()
        for foreground, panes in [(True, [pane, {**pane, 'pid': 11}]), (False, [pane])]:
            with self.subTest(foreground=foreground), \
                    patch.object(self.mod, 'processes', return_value=[{**client, 'foreground': foreground}]), \
                    patch.object(self.mod, 'conversation_panes', return_value=panes), \
                    patch.object(self.mod, 'descends_from', return_value=True), patch.object(self.mod, 'run') as run:
                with self.assertRaises(self.mod.PanelError):
                    self.mod.close_model_conversations({'example:tag'})
            run.assert_not_called()

    def test_reused_client_pid_does_not_close_its_old_terminal(self):
        client, pane = self.conversation_fixture()
        replacement = {**client, 'start': 'new-process', 'model': 'other:tag'}
        with patch.object(self.mod, 'processes', side_effect=[[client], [replacement], [replacement]]), \
                patch.object(self.mod, 'conversation_panes', return_value=[pane]), \
                patch.object(self.mod, 'descends_from', return_value=True), patch.object(self.mod, 'run') as run:
            self.assertEqual(self.mod.close_model_conversations({'example:tag'}), 0)
        run.assert_not_called()

    def test_restarted_gui_and_another_session_sharing_the_tty_are_protected(self):
        client, pane = self.conversation_fixture()
        other = {**client, 'pid': 21, 'provider': 'codex'}
        for fresh, gui_start in [([client], 'new-gui'), ([client, other], 'gui-start')]:
            with self.subTest(gui_start=gui_start), \
                    patch.object(self.mod, 'processes', side_effect=[[client], fresh]), \
                    patch.object(self.mod, 'conversation_panes', return_value=[pane]), \
                    patch.object(self.mod, 'descends_from', return_value=True), \
                    patch.object(self.mod, 'process_start', return_value=gui_start), patch.object(self.mod, 'run') as run:
                with self.assertRaises(self.mod.PanelError):
                    self.mod.close_model_conversations({'example:tag'})
            run.assert_not_called()

    def test_unload_does_not_continue_if_the_chat_terminal_cannot_close(self):
        with patch.object(self.mod, 'ollama_inventory', return_value=([{'name': 'example:tag'}], True)), \
                patch.object(self.mod, 'close_model_conversations', side_effect=self.mod.PanelError('Terminal indisponível.')), \
                patch.object(self.mod, 'ollama_request') as request:
            with self.assertRaises(self.mod.PanelError):
                self.mod.act('unload', 'ollama', 'example:tag')
        request.assert_not_called()

    def test_failed_unload_reports_that_the_conversation_was_already_closed(self):
        with patch.object(self.mod, 'ollama_inventory', return_value=([{'name': 'example:tag'}], True)), \
                patch.object(self.mod, 'close_model_conversations', return_value=1), \
                patch.object(self.mod, 'ollama_request', side_effect=self.mod.PanelError('Falha do motor.')):
            with self.assertRaisesRegex(self.mod.PanelError, 'chat terminal was closed'):
                self.mod.act('unload', 'ollama', 'example:tag')

    def test_process_scan_distinguishes_foreground_and_background_ollama_clients(self):
        proc = self.mod.HOME / 'proc'
        for pid, pgid, foreground in [(10, 10, 10), (20, 20, 99)]:
            path = proc / str(pid)
            path.mkdir(parents=True)
            (path / 'cmdline').write_bytes(b'ollama\0run\0example:tag\0')
            fields = ['S', '1', str(pgid), '1', '123', str(foreground)] + ['0'] * 13 + ['100']
            (path / 'stat').write_text(f'{pid} (ollama) ' + ' '.join(fields))
            (path / 'cwd').symlink_to(self.mod.HOME)
        rows = self.mod.processes(proc)
        self.assertEqual({p['pid']: p['foreground'] for p in rows}, {10: True, 20: False})

    def test_codex_history_is_not_capped_and_keeps_archived_sessions(self):
        self.mod.CODEX_HOME.mkdir()
        with closing(sqlite3.connect(self.mod.CODEX_HOME / 'state_5.sqlite')) as con, con:
            con.execute('CREATE TABLE threads (id TEXT, title TEXT, name TEXT, cwd TEXT, model TEXT, updated_at INTEGER, archived INTEGER)')
            con.executemany('INSERT INTO threads VALUES (?, ?, ?, ?, ?, ?, ?)',
                            [(str(i), 'Old '+str(i), '', '/tmp', 'example', i, int(i % 2 == 0)) for i in range(250)])
        with patch.object(self.mod, 'CodexSocket', side_effect=OSError):
            rows, total, _, _ = self.mod.codex_inventory()
        self.assertEqual(len(rows), 250)
        self.assertEqual(total, 250)
        self.assertEqual(sum(row['archived'] for row in rows), 125)

    def test_nested_agent_count_deduplicates_and_handles_cycles(self):
        self.mod.CODEX_HOME.mkdir()
        with closing(sqlite3.connect(self.mod.CODEX_HOME / 'state_5.sqlite')) as con, con:
            con.execute('CREATE TABLE thread_spawn_edges (parent_thread_id TEXT, child_thread_id TEXT)')
            con.executemany('INSERT INTO thread_spawn_edges VALUES (?, ?)', [('root', 'child'), ('child', 'nested'), ('root', 'child')])
            con.execute('CREATE TABLE threads (id TEXT, tokens_used INTEGER)')
            con.execute("INSERT INTO threads VALUES ('root', 1234)")
        rows = [self.mod.session('codex', ident, state=state) for ident, state in [('root', 'working'), ('child', 'idle'), ('nested', 'saved')]]
        self.mod.enrich_agents(rows)
        self.assertEqual(rows[0]['agents_active'], 2)
        self.assertEqual(rows[0]['agents_total'], 3)
        self.assertEqual(rows[0]['tokens'], 1234)
        self.assertEqual(rows[1]['parent'], 'root')

    def test_claude_saved_transcripts_are_detected_without_opening_them(self):
        project = self.mod.HOME / '.claude/projects/example'
        project.mkdir(parents=True)
        transcript = project / (ID + '.jsonl')
        transcript.write_text('NOT JSON: private conversation that must never be parsed')
        rows, live = self.mod.claude_inventory(False)
        self.assertFalse(live)
        self.assertEqual(rows[0]['id'], ID)
        self.assertNotIn('private conversation', json.dumps(rows))

    def test_claude_statusline_writes_only_allowlisted_metadata(self):
        data = {'session_id': ID, 'model': {'id': 'example', 'display_name': 'Example'},
                'workspace': {'current_dir': '/tmp'}, 'rate_limits': {'five_hour': {'used_percentage': 75, 'resets_at': 123}},
                'context_window': {'used_percentage': 20, 'total_input_tokens': 40}, 'cost': {'total_cost_usd': .2},
                'private': 'never store this', 'transcript_path': '/private/chat'}
        self.assertIn('75%', self.mod.claude_status(data))
        saved = self.mod.cache_read('claude-' + ID)
        self.assertEqual(saved['context_percent'], 20)
        self.assertNotIn('never store', json.dumps(saved))
        self.assertNotIn('/private/chat', json.dumps(saved))
        self.assertEqual((self.mod.CACHE / ('claude-' + ID + '.json')).stat().st_mode & 0o777, 0o600)

    def test_settings_filters_private_fields_and_finds_project_config(self):
        self.mod.CODEX_HOME.mkdir()
        (self.mod.CODEX_HOME / 'config.toml').write_text('model = "example"\nmodel_reasoning_effort = "high"\nsecret = "private value"\n')
        preferences = self.mod.provider_preferences('codex')
        self.assertNotIn('private value', json.dumps(preferences))
        project = self.mod.HOME / 'project'
        (project / '.git').mkdir(parents=True)
        (project / '.codex').mkdir()
        config = project / '.codex/config.toml'
        config.write_text('model = "project"\n')
        (project / 'nested').mkdir()
        self.assertEqual(self.mod.config_path('codex', {'cwd': str(project / 'nested')}), config)

    @unittest.skipUnless(shutil.which('node'), 'Node is required to exercise the QML JavaScript tree')
    def test_session_tree_keeps_all_history_and_ancestors_when_filtering(self):
        qml = (repo_source('.config/dms/plugins/IAStatus/IAStatusWidget.qml')).read_text()
        function = qml.split('    function buildTree(', 1)[1].split('\n    function providerName', 1)[0]
        function = 'function buildTree(' + function
        script = function + '''
const sessions = Array.from({length: 200}, (_, i) => ({id: String(i), provider: 'codex', name: 'Old '+i, state: 'saved', parent: ''}));
sessions.push({id: 'child', provider:'codex', name: 'needle', state:'archived', parent:'150'});
const providers = [{id:'codex', name:'Codex'}];
const all = buildTree(sessions, providers, 0, '', {}, {});
const search = buildTree(sessions, providers, 3, 'needle', {}, {});
const folded = buildTree(sessions, providers, 0, '', {codex:false}, {});
const foldedSearch = buildTree(sessions, providers, 3, 'needle', {codex:false}, {});
const cycle = buildTree([{id:'a',provider:'codex',parent:'b',state:'idle'}, {id:'b',provider:'codex',parent:'a',state:'idle'}],providers,0,'',{}, {'codex:a':true,'codex:b':true});
console.log(JSON.stringify({count:all.length, search:search.filter(x=>x.row).map(x=>x.row.id), folded:folded.length, cycle:cycle.length, foldedSearch:foldedSearch.filter(x=>x.row).map(x=>x.row.id)}));
'''
        # This fixture tests QML interactions, independently of the live CLI's
        # deadline for querying local services. Allow for Node startup on CI.
        result = subprocess.run(['node', '-e', script], capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        value = json.loads(result.stdout)
        self.assertEqual(value, {'count': 201, 'search': ['150', 'child'], 'folded': 1, 'cycle': 3, 'foldedSearch': ['150', 'child']})

    def test_other_provider_cannot_control_ollama_service(self):
        with patch.object(self.mod, 'run') as run:
            with self.assertRaises(self.mod.PanelError):
                self.mod.act('service-stop', 'codex', '')
        run.assert_not_called()

    @unittest.skipUnless(shutil.which('node'), 'Node is required for QML interaction logic')
    def test_panel_back_navigation_and_feedback_preserve_pending_work(self):
        qml = (ROOT / 'domains/desktop/home/.config/dms/plugins/IAStatus/IAStatusWidget.qml').read_text()
        functions = qml.split('    function selectView(', 1)[1].split('    // Keep ancestors', 1)[0]
        script = 'function selectView(' + functions + '''
const assert = require('node:assert/strict');
let detail = {kind:'model'}, confirmation = {action:'unload'}, tab = 0, query = 'needle';
let message = 'Loaded', failed = false, operation = {running:false}, closed = 0, focused = 0;
let panelItem = {forceActiveFocus: () => focused++};
function closePopout() { closed++; }
dismissStep(); assert.equal(confirmation, null); assert.equal(detail.kind, 'model');
dismissStep(); assert.equal(detail, null); assert.equal(query, 'needle');
dismissStep(); assert.equal(query, ''); assert.equal(closed, 0);
dismissStep(); assert.equal(closed, 1); assert.equal(focused, 3);
selectView(2); assert.equal(tab, 2); assert.equal(message, '');
operation.running = true; message = 'Loading'; selectView(1); assert.equal(message, 'Loading');
operation.running = false; failed = true; message = 'Failed'; selectView(0); assert.equal(message, 'Failed');
const empty = panelHeight(2, null, [], 0, 160, 900);
const full = panelHeight(2, null, [], 12, 160, 900);
assert.ok(empty >= 340 && empty < full); assert.equal(full, 650);
assert.ok(panelHeight(2, null, [], 12, 160, 720) <= 570);
assert.equal(panelHeight(1, null, [], 0, 160, 900), 650);
'''
        result = self.mod.run(['node', '-e', script])
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which('qs'), 'native Qt probe is optional in CI')
    def test_success_feedback_expires_but_errors_and_running_actions_remain(self):
        qml = (ROOT / 'domains/desktop/home/.config/dms/plugins/IAStatus/IAStatusWidget.qml').read_text()
        timer = next(line.strip() for line in qml.splitlines() if 'interval: 8000;' in line)
        # Exercise the actual QML timer with a shorter interval in an isolated engine.
        template = '''import QtQuick
import Quickshell
ShellRoot {
    id: root
    property bool panelOpen: true
    property bool failed: true
    property string message: "error"
    property int phase: 0
    property var result: ({})
    QtObject { id: operation; property bool running: false }
    FEEDBACK_TIMER
    Timer {
        interval: 100; running: true; repeat: true
        onTriggered: {
            if (root.phase === 0) {
                root.result.errorPreserved = root.message === "error";
                operation.running = true; root.failed = false; root.message = "loading";
            } else if (root.phase === 1) {
                root.result.loadingPreserved = root.message === "loading";
                operation.running = false; root.message = "success";
            } else {
                root.result.successExpired = root.message === "";
                console.warn("FEEDBACK_RESULT", JSON.stringify(root.result));
                Qt.quit();
            }
            root.phase++;
        }
    }
}
'''
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'shell.qml'
            path.write_text(template.replace('FEEDBACK_TIMER', timer.replace('8000', '30')))
            result = subprocess.run(['qs', '--no-color', '-p', str(path)], check=True,
                                    env=dict(os.environ, QT_QPA_PLATFORM='offscreen'),
                                    capture_output=True, text=True, timeout=10)
            match = re.search(r'FEEDBACK_RESULT (\{[^\n]+\})', result.stdout + result.stderr)
            self.assertIsNotNone(match)
            self.assertEqual(json.loads(match[1]), {'errorPreserved': True,
                                                   'loadingPreserved': True,
                                                   'successExpired': True})

    def test_websocket_frame_masking_fragmentation_and_ping(self):
        api = self.mod.CodexSocket.__new__(self.mod.CodexSocket)
        api.sock = Mock()
        api.buffer = b'\x89\x01x\x01\x05{"ok"\x80\x06:true}'
        self.assertEqual(api.receive(), {'ok': True})
        pong = api.sock.sendall.call_args.args[0]
        self.assertEqual(pong[0], 0x8a)
        self.assertTrue(pong[1] & 128)
        mask = pong[2:6]
        self.assertEqual(bytes(b ^ mask[i % 4] for i, b in enumerate(pong[6:])), b'x')

    def test_websocket_oversized_frame_is_rejected_before_payload_read(self):
        api = self.mod.CodexSocket.__new__(self.mod.CodexSocket)
        api.sock = Mock()
        api.buffer = b'\x81\x7f' + struct.pack('>Q', self.mod.MAX_MESSAGE + 1)
        with self.assertRaises(self.mod.PanelError):
            api.receive()
        api.sock.recv.assert_not_called()

    def test_websocket_owner_socket_alias_and_case_sensitive_handshake(self):
        received = []
        incoming = bytearray()
        owner = struct.pack('3i', 123, os.getuid(), os.getgid())
        fake = Mock()
        fake.getsockopt.return_value = owner

        def send(payload):
            if payload.startswith(b'GET '):
                key = next(line.split(b':', 1)[1].strip() for line in payload.split(b'\r\n')
                           if line.startswith(b'Sec-WebSocket-Key:'))
                accept = base64.b64encode(hashlib.sha1(key + b'258EAFA5-E914-47DA-95CA-C5AB0DC85B11', usedforsecurity=False).digest())
                incoming.extend(b'HTTP/1.1 101 Switching Protocols\r\nSec-WebSocket-Accept: ' + accept + b'\r\n\r\n')
                return
            self.assertTrue(payload[1] & 128)
            length, offset = payload[1] & 127, 2
            if length == 126:
                length, offset = struct.unpack('>H', payload[2:4])[0], 4
            mask = payload[offset:offset+4]
            message = json.loads(bytes(b ^ mask[i % 4] for i, b in enumerate(payload[offset+4:offset+4+length])))
            received.append(message['method'])
            if 'id' in message:
                answer = json.dumps({'id': message['id'], 'result': {}}).encode()
                incoming.extend(bytes([129, len(answer)]) + answer)

        def recv(length):
            answer = bytes(incoming[:length])
            del incoming[:length]
            return answer

        fake.sendall.side_effect = send
        fake.recv.side_effect = recv
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'backend.sock'
            path.touch()
            alias = Path(tmp) / 'control.sock'
            alias.symlink_to(path)
            with patch.object(self.mod.stat, 'S_ISSOCK', return_value=True), \
                    patch.object(self.mod.socket, 'socket', return_value=fake):
                with closing(self.mod.CodexSocket(alias)):
                    pass
            fake.connect.assert_called_once_with(str(path))
        self.assertEqual(received, ['initialize', 'initialized'])
        fake.close.assert_called_once()


    def test_focus_never_starts_a_resume_when_the_terminal_is_not_unique(self):
        row = self.mod.session('codex', ID, 'Example task', '/tmp')
        with patch.object(self.mod, 'inventory', return_value={'sessions': [row]}), \
                patch.object(self.mod, 'focus_session', return_value=False), \
                patch.object(self.mod, 'spawn_terminal') as spawn:
            with self.assertRaises(self.mod.PanelError):
                self.mod.act('focus', 'codex', ID)
        spawn.assert_not_called()


    def test_multiple_windows_of_one_terminal_process_require_an_exact_title(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / 'wezterm'
            directory.mkdir()
            pid = os.getpid()
            (directory / f'gui-sock-{pid}').touch()
            panes = [{'pane_id': 7, 'title': 'Target session | user'}]
            windows = [{'pid': pid, 'title': 'Unrelated session | user', 'address': '0x11'},
                       {'pid': pid, 'title': 'Target session | user', 'address': '0x22'}]

            def result(args, **kwargs):
                data = windows if args[:3] == ['hyprctl', '-j', 'clients'] else panes
                return Mock(returncode=0, stdout=json.dumps(data))

            with patch.dict(os.environ, {'XDG_RUNTIME_DIR': tmp}), patch.object(self.mod, 'run', side_effect=result) as run:
                self.assertTrue(self.mod.focus_session(self.mod.session('codex', ID, 'Target session')))
                focus = [c.args[0] for c in run.call_args_list if c.args[0][:2] == ['hyprctl', 'eval']]
                self.assertIn('address:0x22', focus[-1][-1])
                windows[0]['title'] = windows[1]['title']
                run.reset_mock()
                self.assertFalse(self.mod.focus_session(self.mod.session('codex', ID, 'Target session')))
                self.assertFalse(any(c.args[0][:2] == ['hyprctl', 'eval'] for c in run.call_args_list))


    def test_copilot_extension_host_keeps_native_permissions_and_exact_resume(self):
        with tempfile.TemporaryDirectory() as tmp, patch('shutil.which', return_value='/bin/copilot'), \
                patch.object(self.mod, 'launch_gui') as spawn:
            self.mod.spawn_terminal('copilot', {'id': ID, 'cwd': tmp})
        argv = spawn.call_args.args[0]
        self.assertEqual(argv[argv.index('--') + 1:], ['copilot', '--experimental', '--resume', ID])
        self.assertFalse(any('allow' in arg or 'autopilot' in arg or 'permission' in arg for arg in argv))
        self.assertNotIn('shell', spawn.call_args.kwargs)



if __name__ == '__main__':
    unittest.main()
