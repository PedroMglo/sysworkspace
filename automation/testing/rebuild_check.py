"""Run only inside the disposable test container, with a read-only source tree."""
import base64
import contextlib
import io
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
manage = importlib.import_module('manage')
system = importlib.import_module('system')


def system_payloads():
    # Deferred groups cannot share an apply transaction; validate every group.
    return [system.transaction([group], compile_selinux=False) for group in system.MANIFEST['groups']]


def main():
    if os.geteuid() == 0 or ROOT != Path('/workspace') or Path.home() != Path('/tmp/account'):
        raise ValueError('This check requires the non-root disposable container contract')
    home = Path.home()
    release = json.loads((ROOT / 'automation/testing/environment.json').read_text())['fedora_release']
    os_release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
    assert os_release['ID'].strip('"') == 'fedora' and os_release['VERSION_ID'].strip('"') == release
    home.mkdir()
    original = home / '.config/hypr/hyprland.lua'
    original.parent.mkdir(parents=True)
    original.write_text('original test configuration\n')
    with contextlib.redirect_stdout(io.StringIO()):
        backup = manage.apply(home, 'portable')
        assert backup and manage.apply(home, 'portable') is None
    launcher = subprocess.run([str(home / '.local/bin/sysworkspace'), 'paths', '--domain', 'networking', '--json'],
                              capture_output=True, text=True, check=True)
    assert json.loads(launcher.stdout)['repository'] == str(ROOT)
    # All declared privileged payloads can be constructed without compiling or
    # installing SELinux policy, starting services, or touching /etc.
    payloads = system_payloads()
    for payload in payloads:
        for entry in payload['files']:
            assert base64.b64decode(entry['content_b64']) == system.wanted(entry['path'])
    with contextlib.redirect_stdout(io.StringIO()):
        manage.rollback(home, backup)
    assert original.read_text() == 'original test configuration\n'
    assert not (home / '.local/bin/sysworkspace').exists()
    print(json.dumps(dict(schema=1, fedora=release, python=sys.version.split()[0], home_restore=True, idempotent=True, rollback=True,
        arbitrary_checkout=True, global_launcher=True, system_payloads=sum(len(payload['files']) for payload in payloads),
        system_applied=False, boot_or_hardware_validated=False)))


if __name__ == '__main__':
    main()
