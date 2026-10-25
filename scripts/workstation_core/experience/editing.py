"""Open one authoritative source with a normal editor; never edit native targets."""
import os
import shlex
import shutil
import subprocess
import sys

from ..sources import home_source
from .operations import HomeOperations


def editor_request(service, identifier):
    item = HomeOperations(service).resource(identifier, fresh=True)
    path = home_source(service.context.root, item['desired'], service.context.profile)
    command = shlex.split(os.environ.get('VISUAL') or os.environ.get('EDITOR') or 'vi')
    if not command or any('\0' in arg or '\n' in arg or '\r' in arg for arg in command):
        raise ValueError('Configurar VISUAL/EDITOR com um executável e argumentos, sem shell')
    executable = shutil.which(command[0])
    if executable is None:
        raise ValueError('Editor indisponível; configurar VISUAL/EDITOR')
    return dict(schema=1, operation='open-editor', resource=identifier, source=str(path),
                argv=[executable, *command[1:], str(path)], execute=False, evaluated=False,
                scope='Abre só a fonte do checkout. Não valida/aplica/versiona; rever um plano depois de editar.')


def execute_editor(service, identifier):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError('O editor interativo exige TTY; a consulta sem --execute mostra a fonte exata')
    request = editor_request(service, identifier)
    try:
        result = subprocess.run(request['argv'], check=False)
    finally:
        service.invalidate()
    return dict(request, execute=True, returncode=result.returncode,
                status='source-review-required' if result.returncode == 0 else 'editor-failed-review-source')
