import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from dotenv import dotenv_values

from windows import launcher


class WindowsTests(unittest.IsolatedAsyncioTestCase):
    def test_modes_independent_tokens_and_no_overwrite(self):
        tokens = []
        for paid in (True, False):
            with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as tmp:
                root = Path(tmp) / 'اسم فيه مسافات'
                root.mkdir()
                env = root / '.env'
                with patch.multiple(launcher, ROOT=root, ENV=env):
                    launcher.configure(paid)
                    values = dotenv_values(env)
                    tokens.append(values['GFLOW_DAEMON_TOKEN'])
                    self.assertEqual(len(tokens[-1]), 96)
                    self.assertEqual(values['GFLOW_MCP_NO_SPEND'], str(int(not paid)))
                    self.assertEqual(values['RAIDANFLOW_HOST'], '127.0.0.1')
                    self.assertEqual(values['GFLOW_CLI_HOME'], (root / 'data').as_posix())
                    policy = root / 'config/generation-policy.json'
                    self.assertEqual(policy.exists(), paid)
                    if paid:
                        self.assertTrue(json.loads(policy.read_text())['owner_approved'])
                    with self.assertRaises(RuntimeError):
                        launcher.configure(not paid)
                    self.assertEqual(values, dotenv_values(env))
        self.assertNotEqual(*tokens)

    async def test_only_local_tunnel_host_is_normalized(self):
        app = AsyncMock()
        gateway = launcher.local_gateway(app, 'gflow.example.com')
        for address, host, expected in [
            ('127.0.0.1', b'gflow.example.com:18763', b'127.0.0.1:18763'),
            ('127.0.0.1', b'other.example.com', b'other.example.com'),
            ('192.0.2.5', b'gflow.example.com', b'gflow.example.com'),
        ]:
            await gateway(dict(type='http',client=(address, 1234),headers=[(b'host',host)]),None,None)
            self.assertEqual(app.await_args.args[0]['headers'], [(b'host',expected)])

    def test_prerequisites_fail_before_creating_files(self):
        with patch.object(launcher, 'prerequisites', side_effect=RuntimeError), \
                patch.object(launcher, 'configure') as configure, patch.object(launcher.os, 'chdir'):
            with self.assertRaises(RuntimeError):
                launcher.main(['install','1'])
            configure.assert_not_called()
