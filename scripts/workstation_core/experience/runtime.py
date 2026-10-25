"""Optional, checkout-bound terminal dependency; core commands stay stdlib-only."""
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path
import re
import subprocess
import sys

from ..paths import safe_path


def require_normal_user():
    if os.geteuid() == 0:
        raise ValueError('A interface e o seu setup devem correr como utilizador normal, sem sudo. '
                         'Os gestores pedem autorização nativa apenas na operação privilegiada selecionada.')


def required_version(root):
    matches = re.findall(r'^textual==([^\s\\]+)', (root / 'requirements/ui.txt').read_text(), re.M)
    if len(matches) != 1:
        raise ValueError('Lock da interface inválido; requirements/ui.txt exige uma versão Textual exata')
    return matches[0]


def dependency_mismatches(root):
    pins = re.findall(r'^([A-Za-z0-9_.-]+)==([^\s\\]+)', (root / 'requirements/ui.txt').read_text(), re.M)
    if not pins or len({name for name, _ in pins}) != len(pins):
        raise ValueError('Lock opcional da interface sem versões exatas únicas')
    mismatches = []
    for name, expected in pins:
        try:
            actual = version(name)
        except PackageNotFoundError:
            actual = None
        if actual != expected:
            mismatches.append(name)
    return mismatches


def environment(root):
    folder = safe_path(root, '.venv/ui')
    if folder.is_symlink() or (folder / 'bin').is_symlink():
        raise ValueError('O ambiente UI não pode redirecionar para outro diretório')
    return folder


def setup(root):
    """Explicit project-only install. Opening, help and search never install anything."""
    require_normal_user()
    folder = environment(root)
    interpreter = folder / 'bin/python'
    if not interpreter.exists():
        subprocess.run([sys.executable, '-I', '-m', 'venv', str(folder)], check=True)
    subprocess.run([str(interpreter), '-I', '-m', 'pip', '--isolated', 'install', '--require-hashes',
                    '--only-binary=:all:', '--no-cache-dir', '--disable-pip-version-check',
                    '--index-url', 'https://pypi.org/simple', '-r', str(root / 'requirements/ui.txt')], check=True)
    subprocess.run([str(interpreter), '-I', '-m', 'pip', '--isolated', 'check'], check=True)
    security = safe_path(root, '.venv/security')
    if security.is_symlink() or (security / 'bin').is_symlink():
        raise ValueError('O ambiente dos controlos não pode redirecionar para outro diretório')
    security_python = security / 'bin/python'
    if not security_python.is_file():
        subprocess.run([sys.executable, '-I', '-m', 'venv', str(security)], check=True)
    subprocess.run([str(security_python), '-I', '-m', 'pip', '--isolated', 'install', '--require-hashes',
                    '--only-binary=:all:', '--no-cache-dir', '--disable-pip-version-check',
                    '--index-url', 'https://pypi.org/simple', '-r', str(root / 'requirements/security.txt')], check=True)
    subprocess.run([str(security_python), '-I', '-m', 'pip', '--isolated', 'check'], check=True)
    cache = safe_path(root, '.cache/security-bin')
    if cache.is_symlink():
        raise ValueError('O cache dos scanners não pode redirecionar para outro diretório')
    subprocess.run([sys.executable, '-I', str(root / 'scripts/security_setup.py')], check=True)
    print('Interface e scanners verificados apenas neste checkout. Abrir: sysworkspace ui')
    return 0


def launch(context, no_color=False):
    require_normal_user()
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print('A interface exige um terminal interativo. Usar summary, search ou component; aceitam --json.',
              file=sys.stderr)
        return 2
    folder = environment(context.root)
    if Path(sys.prefix).absolute() != folder:
        interpreter = folder / 'bin/python'
        if not interpreter.is_file():
            print('Falta a dependência opcional da interface neste checkout.\n'
                  'Instalar no ambiente do projeto: sysworkspace ui --setup\n'
                  'As consultas e a recuperação pela CLI continuam disponíveis.', file=sys.stderr)
            return 2
        args = [str(interpreter), '-I', str(context.root / 'sysworkspace'), 'ui',
                '--target-home', str(context.home), '--profile', context.profile]
        if no_color:
            args.append('--no-color')
        # No shell, no registry mutation and no fallback to another checkout.
        os.execv(str(interpreter), args)
    required_version(context.root)
    if dependency_mismatches(context.root):
        print('A dependência opcional não corresponde ao lock deste checkout.\n'
              'Reparar: sysworkspace ui --setup', file=sys.stderr)
        return 2
    from .read_service import ReadService
    from .tui import WorkspaceApp
    if no_color or 'NO_COLOR' in os.environ:
        os.environ['NO_COLOR'] = '1'
    app = WorkspaceApp(ReadService(context))
    app.run()
    return 0
