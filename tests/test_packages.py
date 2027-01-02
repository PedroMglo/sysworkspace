"""Testes do scripts/packages.py: grupos, plano DNF, comandos declarados, compat e Flatpak."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))


def load():
    loader = SourceFileLoader("packages", str(ROOT / "scripts/packages.py"))
    module = module_from_spec(spec_from_loader("packages", loader))
    loader.exec_module(module)
    return module


class Args:
    def __init__(self, grupo=(), todos=False, locked=False):
        self.grupo, self.todos, self.locked = list(grupo), todos, locked


class PackagesTests(unittest.TestCase):
    def setUp(self):
        self.mod = load()
        self.m = self.mod.load()

    def dnf(self, groups, locked=False):
        commands, fetches = self.mod.plan(self.m, groups, locked)
        return commands[-1], [c[-1] for c in commands if c[1] == "install"], fetches

    # ── manifesto ──

    def test_manifest_is_consistent(self):
        from workstation_core import repository_sources
        component_repositories = repository_sources.declarations(ROOT, self.m)
        g = self.m["grupos"]
        self.assertTrue(g["desktop-base"]["omissao"])
        self.assertEqual([k for k, v in g.items() if v.get("omissao")], ["desktop-base", "gestao"])
        seen = {}
        for name, group in g.items():
            for pkg in group["pacotes"]:
                self.assertNotIn(pkg, seen, f"{pkg} em {seen.get(pkg)} e {name}")
                seen[pkg] = name
            for repo in group.get("repos", []):
                source = (component_repositories[repo]['source'] if repo in component_repositories
                          else ROOT / "domains/packages/optional-repos" / repo)
                self.assertTrue(source.is_file(), repo)
        for e in self.m["installed"]:
            self.assertEqual(seen.get(e["name"]), e["group"], e["name"])
        for cmd, pkg in self.m["comandos"].items():
            self.assertTrue(pkg in seen or pkg in self.m["sistema"], f"{cmd} → {pkg} não declarado")

    def test_every_launcher_and_shortcut_command_is_declared(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = self.mod.cmd_verificar(self.m, sistema=False)
        self.assertEqual(rc, 0, out.getvalue())
        text = out.getvalue()
        self.assertRegex(text, r"btop +btop \(desktop-base\) +wezterm/launch_menu")
        self.assertRegex(text, r"vainfo +libva-utils \(desktop-base\) +\.local/bin/screenrec")
        # The application owns its generated ExecStart/unit; the command provider remains explicit.
        self.assertEqual(self.m['comandos']['openlogi-agent'], 'openlogi')
        self.assertRegex(text, r"screenrec +script do repositório")

    def test_doctor_lists_every_repo_launcher_and_wrapper(self):
        dd = self.mod.load_doctor()
        self.assertEqual(set(dd.LAUNCHERS), {Path(p).name for p in self.mod.home_sources(ROOT, '.local/share/applications/')})
        bins = {Path(p).name for p in self.mod.home_sources(ROOT, '.local/bin/')}
        self.assertLessEqual(set(dd.WRAPPERS), bins)

    def test_classify_problems(self):
        scripts = {"rede"}
        c = self.mod.classify
        self.assertIsNone(c("%h/.local/bin/rede", self.m, scripts)[3])
        self.assertIn("não instala", c("@HOME@/.local/bin/outro", self.m, scripts)[3])
        self.assertIn("sem pacote", c("programa-novo", self.m, scripts)[3])
        m = json.loads(json.dumps(self.m))
        m["comandos"]["x"] = "pacote-solto"
        self.assertIn("nenhum grupo", c("/usr/bin/x", m, scripts)[3])
        self.assertEqual(c("/usr/bin/quickshell", self.m, scripts)[1:3], ("quickshell", "desktop-base"))
        self.assertEqual(c("journalctl", self.m, scripts)[2], "sistema")

    def test_project_interpreter_is_an_exact_external_reference_not_a_global_package(self):
        command = '%h/_projects/example-project/.venv/bin/python'
        manifest = json.loads(json.dumps(self.m))
        manifest['external_commands'][command] = {'owner': 'project:example-project', 'purpose': 'Fixture project interpreter', 'documentation': 'docs/ARCHITECTURE.md'}
        self.assertEqual(self.mod.classify(command, manifest, set()),
                         ('externo', None, 'project:example-project', None))
        self.assertIsNotNone(self.mod.classify('%h/_projects/other/.venv/bin/python', manifest, set())[3])
        invalid = json.loads(json.dumps(manifest))
        invalid['external_commands'][command] = {'owner': 'unknown'}
        self.assertIn('incompleta', self.mod.classify(command, invalid, set())[3])
        with patch.object(self.mod, 'commands_used', return_value={command: {'synthetic.service'}}), \
                patch.object(self.mod, 'rpm_owner', side_effect=AssertionError('must not inspect project')), \
                patch.object(self.mod.shutil, 'which', side_effect=AssertionError('must not resolve project')), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.mod.cmd_verificar(manifest, sistema=True), 0)
        self.assertIn('não instalado/verificado aqui', output.getvalue())

    def test_external_command_does_not_hide_another_interpreter_with_the_same_name(self):
        known = '%h/_projects/example-project/.venv/bin/python'
        unknown = '%h/_projects/other/.venv/bin/python'
        manifest = json.loads(json.dumps(self.m))
        manifest['external_commands'][known] = {'owner': 'project:example-project', 'purpose': 'Fixture project interpreter', 'documentation': 'docs/ARCHITECTURE.md'}
        with patch.object(self.mod, 'commands_used', return_value={known: {'known'}, unknown: {'unknown'}}), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.mod.cmd_verificar(manifest, sistema=False), 1)
        self.assertIn(unknown + ': script que o repositório não instala', output.getvalue())

    def test_rpm_name(self):
        self.assertEqual(self.mod.rpm_name("vendor/rpms/wf-recorder-0.6.0-2.fc44.x86_64.rpm"), "wf-recorder")
        self.assertEqual(self.mod.rpm_name("openlogi-v0.8.3-linux-amd64.rpm"), "openlogi")
        self.assertEqual(self.mod.rpm_name("x264-libs-0.164-1.fc44.x86_64.rpm"), "x264-libs")

    # ── plano ──

    def test_select_groups(self):
        s = self.mod.select
        self.assertEqual(s(self.m, [], False), ["desktop-base", "gestao"])
        self.assertEqual(s(self.m, ["dev", "rede"], False), ["desktop-base", "rede", "dev", "gestao"])
        self.assertEqual(s(self.m, [], True), [g for g, v in self.m["grupos"].items() if not v.get("manual")])
        self.assertNotIn("hardware-nvidia", s(self.m, [], True))
        self.assertIn("hardware-nvidia", s(self.m, ["hardware-nvidia"], False))
        with self.assertRaises(SystemExit):
            s(self.m, ["grupo-inexistente"], False)

    def test_exact_selection_does_not_add_default_packages_or_other_assets(self):
        commands, fetches = self.mod.plan(self.m, [], False, selected=['btop'])
        self.assertEqual(commands[-1], ['sudo', 'dnf', 'install', '--exclude=coucou', 'btop'])
        self.assertEqual(fetches, [])
        self.assertNotIn('hyprland', commands[-1])
        # No repository/key preparation is hidden behind the exact selection.
        # This remains an argv preview, not an evaluated dependency solve.
        self.assertEqual(len(commands), 1)

    def test_explicit_version_intent_overrides_observed_locked_snapshot(self):
        self.m['requirements'] = {'btop': dict(version_policy='exact', evra='0:9.1-2.fc44.x86_64', purpose='Reviewed purpose')}
        commands, _ = self.mod.plan(self.m, [], True, selected=['btop'])
        self.assertIn('btop-0:9.1-2.fc44.x86_64', commands[-1])
        self.m['requirements']['btop']['evra'] = '--bad'
        with self.assertRaises(ValueError):
            self.mod.plan(self.m, [], False, selected=['btop'])

    def test_exact_cli_rejects_group_amplification_before_plan_or_apply(self):
        with patch.object(self.mod, 'plan', side_effect=AssertionError('Expanded selection')):
            with self.assertRaisesRegex(ValueError, 'ampliar'):
                self.mod.main(['plan', '--package', 'btop', '--grupo', 'dev'])

    def test_base_plan_has_no_optional_repos_or_packages(self):
        dnf, repos, fetches = self.dnf(["desktop-base"])
        self.assertFalse([r for r in repos if "optional" in r or r.endswith(("protonvpn-stable.repo", "vscode.repo"))])
        for pkg in ("hyprland", "libva-utils", "mesa-va-drivers-freeworld", "btop"):
            self.assertIn(pkg, dnf)
        for pkg in ("proton-vpn-gtk-app", "code", "brave-browser", "solaar"):
            self.assertNotIn(pkg, dnf)
        self.assertFalse([a for a in dnf if a.startswith("--setopt")])
        self.assertTrue(any(a.endswith("wf-recorder-0.6.0-2.fc44.x86_64.rpm") for a in dnf))
        self.assertEqual(fetches, [])

    def test_optional_groups_bring_repos_options_and_assets(self):
        dnf, repos, _ = self.dnf(["desktop-base", "rede"])
        self.assertIn("/etc/yum.repos.d/protonvpn-stable.repo", repos)
        self.assertIn("--setopt=terra.excludepkgs=proton-vpn-*,python3-proton-*", dnf)
        self.assertNotIn("/etc/yum.repos.d/vscode.repo", repos)
        dnf, _, fetches = self.dnf(["desktop-base", "perifericos"])
        self.assertNotIn("openlogi", dnf)  # vem do RPM oficial verificado
        self.assertTrue(dnf[-1].endswith("openlogi-v0.8.3-linux-amd64.rpm"))
        self.assertEqual(len(fetches), 1)

    def test_locked_uses_captured_versions(self):
        dnf, _, _ = self.dnf(["desktop-base"], locked=True)
        evra = {e["name"]: e["evra"] for e in self.m["installed"]}
        self.assertIn("hyprland-" + evra["hyprland"], dnf)

    def test_manual_package_cannot_be_replaced_by_upstream_asset_or_dnf(self):
        base, _, _ = self.dnf(['desktop-base'])
        self.assertIn('--exclude=coucou', base)
        assets = [{'path': 'coucou-0.5.0-1.x86_64.rpm', 'kind': 'remote-rpm',
                   'group': 'apps-extra', 'sha256': '0' * 64}]
        for locked in (False, True):
            with patch.object(self.mod.json, 'loads', return_value=assets):
                dnf, _, fetches = self.dnf(['apps-extra'], locked=locked)
            self.assertIn('--exclude=coucou', dnf)
            self.assertFalse(any(s.startswith('coucou') or s.endswith('.rpm') for s in dnf))
            self.assertEqual(fetches, [])

    def test_manual_prerequisite_fails_before_any_install_or_download(self):
        versions = {e['name']: e['evra'] for e in self.m['installed']}
        for have, locked in [({}, True), ({'coucou': '0:0.5.0-1.x86_64'}, True)]:
            with self.subTest(have=have, locked=locked), \
                    patch.object(self.mod.platform, 'freedesktop_os_release', return_value={'ID': 'fedora', 'VERSION_ID': str(self.m['fedora'])}), \
                    patch.object(self.mod.platform, 'machine', return_value=self.m['architecture']), \
                    patch.object(self.mod, 'installed_versions', return_value=have), \
                    patch.object(self.mod, 'fetch') as fetch, \
                    patch.object(self.mod.subprocess, 'run') as run, \
                    contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(SystemExit, 'MANUAL coucou'):
                    self.mod.cmd_plan(self.m, Args(grupo=['apps-extra'], locked=locked), apply=True)
                fetch.assert_not_called()
                run.assert_not_called()
        self.assertIn('coucou', versions)

    def test_missing_manual_package_does_not_block_a_clean_unlocked_reinstall(self):
        output = io.StringIO()
        with patch.object(self.mod.platform, 'freedesktop_os_release', return_value={'ID': 'fedora', 'VERSION_ID': str(self.m['fedora'])}), \
                patch.object(self.mod.platform, 'machine', return_value=self.m['architecture']), \
                patch.object(self.mod, 'installed_versions', return_value={}), \
                patch.object(self.mod, 'fetch'), \
                patch.object(self.mod.repository_bootstrap, 'apply'), \
                patch.object(self.mod.subprocess, 'run') as run, \
                contextlib.redirect_stdout(output):
            self.mod.cmd_plan(self.m, Args(grupo=['apps-extra'], locked=False), apply=True)
        self.assertIn('MANUAL coucou: pendente', output.getvalue())
        dnf = [call.args[0] for call in run.call_args_list if 'dnf' in call.args[0] and 'install' in call.args[0]]
        self.assertTrue(dnf)
        self.assertTrue(all('--exclude=coucou' in argv and 'coucou' not in argv for argv in dnf))

    def test_satisfied_manual_prerequisite_is_preserved_in_locked_apply(self):
        have = {e['name']: e['evra'] for e in self.m['installed']}
        with patch.object(self.mod.platform, 'freedesktop_os_release', return_value={'ID': 'fedora', 'VERSION_ID': str(self.m['fedora'])}), \
                patch.object(self.mod.platform, 'machine', return_value=self.m['architecture']), \
                patch.object(self.mod, 'installed_versions', return_value=have), \
                patch.object(self.mod, 'fetch') as fetch, \
                patch.object(self.mod.subprocess, 'run') as run, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.cmd_plan(self.m, Args(grupo=['apps-extra'], locked=True), apply=True), 0)
        fetch.assert_not_called()
        dnf = run.call_args.args[0]
        self.assertIn('--exclude=coucou', dnf)
        self.assertFalse(any(s.startswith('coucou') for s in dnf))

    def test_manual_ownership_rejects_unknown_or_duplicated_packages(self):
        for names in (['unknown'], ['coucou', 'coucou'], 'coucou', [None]):
            with self.subTest(names=names), self.assertRaises(ValueError):
                self.mod.manual_packages({**self.m, 'manual_packages': names}, ['apps-extra'])

    def test_plan_rejects_symlinked_repository_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            directories = {key: root / 'domains/packages' / value for key, value in
                [('repositories', 'repos'), ('optional_repositories', 'optional-repos'), ('keys', 'keys')]}
            for path in directories.values():
                path.mkdir(parents=True)
            private = root / 'private'
            private.write_text('not a source')
            (directories['repositories'] / 'example.repo').symlink_to(private)
            (root / 'manifests').mkdir()
            (root / 'manifests/assets.json').write_text('[]')
            manifest = {'grupos': {'base': {'pacotes': []}}, 'installed': []}
            with patch.object(self.mod, 'ROOT', root), patch.object(self.mod, 'package_directories', return_value=directories):
                with self.assertRaisesRegex(ValueError, 'regular file'):
                    self.mod.plan(manifest, ['base'], False)

    def test_remote_assets_reject_unsafe_urls_before_fetch(self):
        with tempfile.TemporaryDirectory() as temp:
            for url in ['file:///etc/passwd', 'http://github.com/x', 'https://example.org/x',
                        'https://user:password@github.com/x', 'https://github.com/x/not-a-release']:
                with self.subTest(url=url), patch.object(self.mod.urllib.request, 'urlretrieve') as download:
                    with self.assertRaises(ValueError):
                        self.mod.fetch({'upstream': url, 'sha256': '0' * 64}, Path(temp) / 'asset.rpm')
                    download.assert_not_called()

    def test_plan_rejects_asset_path_traversal(self):
        original = self.mod.json.loads
        assets = [{'path': '../outside.rpm', 'kind': 'remote-rpm', 'group': 'perifericos',
                   'sha256': '0' * 64}]
        def manifest(text):
            return assets if 'wf-recorder' in text else original(text)
        with patch.object(self.mod.json, 'loads', side_effect=manifest):
            with self.assertRaises(ValueError):
                self.mod.plan(self.m, ['desktop-base', 'perifericos'], False)

    def test_legacy_optional_flag_means_all_groups(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.mod.main(["--optional"]), 0)
        self.assertIn("# grupos: " + ", ".join(g for g, v in self.m["grupos"].items() if not v.get("manual")), out.getvalue())
        self.assertIn("vscode.repo", out.getvalue())

    # ── compat ──

    def test_compat_rows_show_stack_and_changes_only(self):
        m = json.loads(json.dumps(self.m))
        now = {e["name"]: e["evra"] for e in m["installed"]}
        now["hyprland"] = "0:0.57.0-1.fc44.x86_64"
        now["jq"] = "0:9-1.x86_64"
        del now["tailscale"]
        with patch.object(self.mod, "installed_versions", lambda names: {n: now[n] for n in names if n in now}):
            rows = {r[0]: r for r in self.mod.compat_rows(m)}
        self.assertEqual(rows["hyprland"][4], "mudou")
        self.assertEqual(next(iter(rows)), "hyprland")
        self.assertEqual(rows["jq"][4], "mudou")
        self.assertEqual(rows["tailscale"][4], "em falta")
        self.assertEqual(rows["dms"][4], "=")
        self.assertNotIn("zsh", rows)

    def test_compat_refuses_unavailable_desktop_and_empty_checks(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(self.mod.Path, 'home', return_value=Path(tmp)), \
             patch.dict(self.mod.os.environ, {'HYPRLAND_INSTANCE_SIGNATURE': ''}), \
             patch.object(self.mod, 'installed_versions', return_value={}):
            checks = self.mod.session_checks()
            self.assertTrue(checks)
            self.assertTrue(all(not row[1] for row in checks))
        with patch.object(self.mod, 'compat_rows', return_value=[]), \
             patch.object(self.mod, 'session_checks', return_value=[]), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.mod.cmd_compat(self.m, False), 1)
            self.assertNotIn('Tudo OK', out.getvalue())

    def test_compat_refuses_missing_previous_rpm_even_if_session_checks_pass(self):
        with patch.object(self.mod, 'compat_rows', return_value=[('hyprland', 'desktop-base', '1', '—', 'em falta')]), \
             patch.object(self.mod, 'session_checks', return_value=[('desktop', True, 'ok')]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.cmd_compat(self.m, False), 1)

    # ── flatpak ──

    def test_flatpak_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "flatpak.json"
            with patch.object(self.mod, "FLATPAK", f), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(self.mod.flatpak_plan(), [])
                self.assertIn("opt-in", out.getvalue())
                f.write_text(json.dumps({"remotes": [
                    {"nome": "flathub", "url": "https://dl.flathub.org/repo/", "instalacao": "system"},
                    {"nome": "outro", "url": "https://exemplo/repo", "instalacao": "user"}],
                    "apps": [{"id": "org.videolan.VLC", "remote": "flathub", "branch": "stable", "instalacao": "system"},
                             {"id": "a.B", "remote": "flathub", "branch": "beta", "instalacao": "user"}]}))
                cmds = self.mod.flatpak_plan()
            self.assertIn("adicionar à mão", out.getvalue())
        self.assertEqual(cmds[0][-1], "https://dl.flathub.org/repo/flathub.flatpakrepo")
        self.assertEqual(cmds[1:], [
            ["flatpak", "install", "--system", "--noninteractive", "flathub", "org.videolan.VLC"],
            ["flatpak", "install", "--user", "--noninteractive", "flathub", "a.B//beta"]])


if __name__ == "__main__":
    unittest.main()
