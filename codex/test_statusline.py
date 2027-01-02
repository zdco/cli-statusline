import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from threading import Event
import unittest
from unittest.mock import patch
from datetime import datetime, timezone

SCRIPT = Path(__file__).with_name('statusline.py')
spec = importlib.util.spec_from_file_location('statusline', SCRIPT)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def plain(node):
    if isinstance(node, str):
        return node
    return ''.join(plain(c) for c in node.get('children', []) if c is not None)


class StatuslineTests(unittest.TestCase):
    def test_full_snapshot(self):
        state = {'thread': {'model': {'display_name': 'GPT', 'reasoning_level': 'high'},
                 'workspace': {'cwd': '/project'}, 'usage': {
                     'context': {'used_tokens': 84000, 'context_window_size': 1000000,
                                 'used_percentage': 8},
                     'total': {'total_input_tokens': 88000, 'output_tokens': 61000}}}}
        with patch.object(s, 'git_branch', return_value='main'), patch.object(s, 'session_clock', return_value='19m'):
            tree = s.render(state)
        self.assertEqual(plain(tree), 'GPT (high) | /project (main) | [█░░░░░░░░░░░░░░░] 84k/1.0M (8%) | 19m | Total: 149k Out: 61k')
        self.assertEqual(tree['children'][0]['props']['color'], s.CYAN)
        self.assertEqual(tree['children'][4]['props']['weight'], 'bold')
        self.assertLess(len(json.dumps(tree).encode()), 65536)

    def test_missing_data(self):
        self.assertEqual(plain(s.render({})), 'Codex')
        self.assertEqual(plain(s.render({'thread': {'usage': {'context': {'context_window_size': 1000}}}})), 'Codex')
        self.assertEqual(s.context_bar({'used_percentage': 5}), '[█░░░░░░░░░░░░░░░] 5%')
        self.assertEqual(s.context_bar({'used_tokens': 100, 'context_window_size': 1000}), '[██░░░░░░░░░░░░░░] 100/1.0k (10%)')
        self.assertIn('(100%)', s.context_bar({'used_tokens': 2000, 'context_window_size': 1000}))

    def test_git_branch_and_no_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(s.git_branch(tmp), '')
            s._BRANCH_CACHE[tmp][2].result(timeout=5)
            self.assertEqual(s.git_branch(tmp), '')
            s._BRANCH_CACHE.pop(tmp)
            subprocess.run(['git', 'init', '-q', '-b', 'demo', tmp], check=True)
            subprocess.run(['git', '-C', tmp, '-c', 'user.name=Test', '-c', 'user.email=test@example.com', 'commit', '--allow-empty', '-qm', 'initial'], check=True)
            self.assertEqual(s.git_branch(tmp), '')
            s._BRANCH_CACHE[tmp][2].result(timeout=5)
            self.assertEqual(s.git_branch(tmp), 'demo')

    def test_slow_git_does_not_block_or_duplicate_refresh(self):
        started, release = Event(), Event()

        def slow_git(*args, **kwargs):
            started.set()
            if not release.wait(5):
                raise AssertionError('render waited for Git')
            return subprocess.CompletedProcess(args, 0, stdout='new\n')

        cwd = '/slow'
        state = {'thread': {'workspace': {'cwd': cwd}}}
        with patch.dict(s._BRANCH_CACHE, {cwd: (-10, 'old', None)}), \
                patch.object(subprocess, 'run', side_effect=slow_git) as run:
            try:
                self.assertEqual(plain(s.render(state)), 'Codex | /slow (old)')
                self.assertTrue(started.wait(2))
                pending = s._BRANCH_CACHE[cwd][2]
                self.assertEqual(plain(s.render(state)), 'Codex | /slow (old)')
                self.assertIs(s._BRANCH_CACHE[cwd][2], pending)
            finally:
                release.set()
            pending.result(timeout=2)
            self.assertEqual(s.git_branch(cwd), 'new')
            self.assertEqual(s.git_branch(cwd), 'new')
            run.assert_called_once()

    def test_git_timeout_preserves_cached_branch(self):
        cwd = '/timeout'
        with patch.dict(s._BRANCH_CACHE, {cwd: (-10, 'main', None)}), \
                patch.object(subprocess, 'run', side_effect=subprocess.TimeoutExpired('git', 2)):
            self.assertEqual(s.git_branch(cwd), 'main')
            s._BRANCH_CACHE[cwd][2].result(timeout=2)
            self.assertEqual(s.git_branch(cwd), 'main')
            self.assertIsNone(s._BRANCH_CACHE[cwd][2])

    def test_duration_is_per_thread(self):
        a = '00000000-0000-0000-0000-000000000001'
        b = '00000000-0000-0000-0000-000000000002'
        s._START_CACHE.clear()
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'CODEX_HOME': tmp}):
            folder = Path(tmp) / 'sessions/2026/12/31'
            folder.mkdir(parents=True)
            stamp = datetime.fromtimestamp(time.time()-3901, timezone.utc).isoformat()
            (folder / f'rollout-{a}.jsonl').write_text(json.dumps({'timestamp': stamp, 'payload': {'id': a, 'timestamp': stamp}})+'\n')
            self.assertEqual(s.session_clock(a), '1hr 5m')
            self.assertEqual(s.session_clock(b), '')
            self.assertEqual(s.session_clock('../invalid'), '')

    def test_protocol(self):
        requests = [
            {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {}},
            {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'resources/read', 'params': {'uri': s.URI, '_meta': {'com.openai/codex-statusline-state': {'thread': {'model': {'display_name': 'Thread B'}}}}}},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'resources/read', 'params': {'uri': 'wrong'}},
        ]
        p = subprocess.run([sys.executable, str(SCRIPT)], input='\n'.join(map(json.dumps, requests))+'\n{bad json\n', text=True, capture_output=True, check=True)
        replies = list(map(json.loads, p.stdout.splitlines()))
        self.assertEqual(len(replies), 5)
        self.assertEqual(replies[1]['result']['tools'][0]['_meta']['openai/ui']['entrypoints'][0]['resourceUri'], s.URI)
        self.assertEqual(plain(json.loads(replies[2]['result']['contents'][0]['text'])), 'Thread B')
        self.assertEqual(replies[3]['error']['code'], -32602)
        self.assertEqual(replies[4]['error']['code'], -32700)
        self.assertEqual(p.stderr, '')


if __name__ == '__main__':
    unittest.main()
