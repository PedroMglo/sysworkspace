"""Exercise the unlock-only browser protocol against a local fake peer."""
import base64
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class KeepassBarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The workstation supplies PyNaCl; generic restoration CI need not install it.
        try:
            from nacl.public import PrivateKey
        except ImportError:
            raise unittest.SkipTest('PyNaCl is a workstation runtime dependency') from None
        loader = SourceFileLoader('keepass_bar', str(ROOT / 'home/.local/bin/keepassxc-barra'))
        cls.mod = module_from_spec(spec_from_loader(loader.name, loader))
        loader.exec_module(cls.mod)
        cls.private_key = PrivateKey

    def peer(self, locked=False, corrupt_nonce=False):
        mod = self.mod
        server_key = self.private_key.generate()
        calls = []

        def exchange(client, request):
            calls.append(request)
            if request['action'] == 'change-public-keys':
                return {'publicKey': mod.b64(bytes(server_key.public_key))}
            box = mod.Box(server_key, mod.PublicKey(base64.b64decode(calls[0]['publicKey'])))
            nonce = base64.b64decode(request['nonce'])
            payload = json.loads(box.decrypt(base64.b64decode(request['message']), nonce))
            self.assertEqual(payload, {'action': 'get-databasehash'})
            if locked:
                return {'errorCode': '1'}
            reply_nonce = ((int.from_bytes(nonce, 'little') + (2 if corrupt_nonce else 1)) % (1 << 192)).to_bytes(24, 'little')
            response = json.dumps({'success': 'true', 'hash': 'discard-this-test-hash'}).encode()
            return {'nonce': mod.b64(reply_nonce), 'message': mod.b64(box.encrypt(response, reply_nonce).ciphertext)}
        return calls, exchange

    def query(self, exchange, unlock=False):
        with patch.object(Path, 'exists', return_value=True), \
                patch.object(self.mod.socket, 'socket'), patch.object(self.mod, 'exchange', side_effect=exchange):
            return self.mod.query(unlock)

    def test_status_never_triggers_unlock_and_does_not_return_hash(self):
        calls, exchange = self.peer()
        result = self.query(exchange)
        self.assertEqual(result, {'available': True, 'locked': False, 'requested': False})
        self.assertEqual(calls[1]['triggerUnlock'], 'false')

    def test_explicit_unlock_only_requests_native_prompt(self):
        calls, exchange = self.peer(locked=True)
        self.assertEqual(self.query(exchange, True), {'available': True, 'locked': True, 'requested': True})
        self.assertEqual(calls[1]['triggerUnlock'], 'true')
        self.assertEqual([c['action'] for c in calls], ['change-public-keys', 'get-databasehash'])

    def test_reply_nonce_is_verified(self):
        _, exchange = self.peer(corrupt_nonce=True)
        with self.assertRaises(ValueError):
            self.query(exchange)

    def test_unavailable_does_not_launch_app(self):
        with patch.object(Path, 'exists', return_value=False), patch.object(self.mod.socket, 'socket') as socket:
            self.assertFalse(self.mod.query()['available'])
            socket.assert_not_called()


if __name__ == '__main__':
    unittest.main()
