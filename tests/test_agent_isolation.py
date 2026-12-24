import os
from pathlib import Path
import stat
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import check_agent_isolation as isolation


class AgentIsolationTests(unittest.TestCase):
    def test_isolated_preflight_does_not_read_or_connect(self):
        def permission(path, mode, **kwargs):
            self.assertTrue(kwargs['effective_ids'])
            self.assertIn(mode, (os.W_OK, os.R_OK))
            return False
        with patch.object(isolation.os, 'geteuid', return_value=2000), \
                patch.object(isolation.os, 'getegid', return_value=2000), \
                patch.object(isolation.os, 'getgroups', return_value=[]), \
                patch.object(isolation.grp, 'getgrnam', side_effect=KeyError), \
                patch.object(isolation.os, 'stat', return_value=SimpleNamespace(st_mode=stat.S_IFSOCK)), \
                patch.object(isolation.os, 'access', side_effect=permission):
            result = isolation.check('/fixture/canary')
        self.assertEqual(result['preflight'], 'pass')
        self.assertTrue(result['limitations'])

    def test_root_group_writable_socket_and_readable_canary_fail(self):
        with patch.object(isolation.os, 'geteuid', return_value=0), \
                patch.object(isolation.os, 'getegid', return_value=0), \
                patch.object(isolation.os, 'getgroups', return_value=[42]), \
                patch.object(isolation.grp, 'getgrnam', return_value=SimpleNamespace(gr_gid=42)), \
                patch.object(isolation.os, 'stat', return_value=SimpleNamespace(st_mode=stat.S_IFSOCK)), \
                patch.object(isolation.os, 'access', return_value=True):
            result = isolation.check('/fixture/canary')
        self.assertEqual(result['preflight'], 'fail')
        self.assertTrue(result['operator_canary_readable'])
        self.assertIn('docker', result['administrative_groups'])

    def test_unverified_socket_fails(self):
        with patch.object(isolation.os, 'geteuid', return_value=2000), \
                patch.object(isolation.os, 'getegid', return_value=2000), \
                patch.object(isolation.os, 'getgroups', return_value=[]), \
                patch.object(isolation.grp, 'getgrnam', side_effect=KeyError), \
                patch.object(isolation.os, 'stat', side_effect=PermissionError), \
                patch.object(isolation.os, 'access', return_value=False):
            self.assertEqual(isolation.check('/fixture/canary')['preflight'], 'fail')
