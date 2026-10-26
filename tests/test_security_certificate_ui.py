"""Public certificate selection in the existing TUI, without a service handshake."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from workstation_core import catalog
from workstation_core.experience.model import Context
from workstation_core.experience.read_service import ReadService
from workstation_core.security_center.audit import Reader
from workstation_core.security_center.certificates import inspect
from workstation_core.security_center.metadata_operations import MetadataOperations
from workstation_core.security_center.registry import Registry

try:
    import textual  # noqa: F401
except ImportError:
    textual = None

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(textual is None, 'Requires existing optional locked Textual environment')
class PublicCertificateInteractionTests(unittest.IsolatedAsyncioTestCase):
    async def test_select_candidate_inspect_compare_and_navigate_without_opening_private_material(self):
        from textual.widgets import OptionList, Select, Static
        from workstation_core.experience.security_service_screens import SecurityServiceDetail, SecurityServicesScreen
        from workstation_core.experience.tui import WorkspaceApp
        from test_security_metadata_operations import identity
        with tempfile.TemporaryDirectory(prefix='certificate-ui-fixture-') as temporary:
            home = Path(temporary)
            path = home / 'fixture.cert'
            subprocess.run(['/usr/bin/openssl', 'req', '-x509', '-newkey', 'ed25519', '-noenc', '-days', '2',
                '-subj', '/CN=synthetic.example', '-keyout', str(home / 'synthetic.key'), '-out', str(path)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env={'PATH': '/usr/bin:/bin', 'OPENSSL_CONF': '/dev/null'}, check=True, timeout=10, umask=0o077)
            pem = path.read_bytes()
            path.write_bytes(pem + b'\n-----BEGIN ' + b'PRIVATE KEY-----\nPRIVATE-SENTINEL\n')
            before = path.read_bytes()
            observed = inspect(path, Reader())
            self.assertEqual(observed['status'], 'confirmed')
            registry = Registry(home / 'registry')
            operations = MetadataOperations(registry, scanner=lambda *v: None)
            row = identity(id='fixture-cert', type='tls', fingerprint=observed['data']['sha256_fingerprint'])
            plan = operations.prepare(dict(action='identity', metadata=row), None)
            operations.execute(plan, True)
            service = dict(unit='fixture.service', scope='system', source='domains/services/fixture.service',
                target='/etc/systemd/system/fixture.service', runtime_status='confirmed',
                runtime={'LoadState': 'loaded', 'ActiveState': 'inactive'}, credential_directive_presence={}, declared_relations={})
            report = {'sections': {'machine-credentials': {'data': {'services': [service],
                'certificate_candidates': {'candidates': [{'path': str(path)}]}}}}}
            app = WorkspaceApp(ReadService(Context(ROOT, home), factory=lambda root: catalog.build(ROOT)))
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.pause()
                screen = SecurityServicesScreen(report, registry=registry)
                await app.push_screen(screen)
                for _ in range(120):
                    if screen.records:
                        break
                    await pilot.pause(.02)
                self.assertTrue(screen.records)
                self.assertIn('Nenhum certificado', str(screen.query_one('#certificate-result', Static).content))
                screen.query_one('#certificate-candidate', Select).value = str(path)
                screen.query_one('#certificate-identity', Select).value = 'fixture-cert'
                screen.query_one('#certificate-read').focus()
                await pilot.press('enter')
                for _ in range(120):
                    if 'Fingerprint coincide' in str(screen.query_one('#certificate-result', Static).content):
                        break
                    await pilot.pause(.02)
                text = str(screen.query_one('#certificate-result', Static).content)
                self.assertIn('Fingerprint coincide: sim', text)
                self.assertNotIn('PRIVATE-SENTINEL', text)
                self.assertIn('confiança', text.lower())
                self.assertLess(screen.query_one('#back').region.bottom, 25)
                options = screen.query_one('#credential-services', OptionList)
                options.highlighted = 0
                options.focus()
                await pilot.press('enter')
                self.assertIsInstance(app.screen, SecurityServiceDetail)
                await pilot.press('escape')
                self.assertIs(app.screen, screen)
                screen.query_one('#certificate-guide').focus()
                await pilot.press('enter', 'escape', 'escape')
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(registry.read()['revision'], 1)
