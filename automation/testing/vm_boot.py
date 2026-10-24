"""One synthetic kernel argument; native grubby runs exclusively in the test guest."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest
import vm_common as vm

GRUBBY = '/usr/sbin/grubby'
BLS = Path('/boot/loader/entries')
BACKUP = Path('/var/lib/sysworkspace-rebuild/boot-fixture')
INPUTS = ('/etc/kernel/cmdline', '/usr/lib/kernel/cmdline', '/etc/default/grub', '/boot/grub2/grub.cfg')
KEY, FOREIGN = 'sysworkspace.test', 'sysworkspace.foreign'


def kernel_path(value):
    """Normalize bounded grubby prefixes; never rewrite a BLS path or follow links."""
    if not re.fullmatch(r'/(?:boot/){0,2}vmlinuz-[A-Za-z0-9_+.-]+', value):
        raise ValueError('Unsupported native kernel display path')
    return '/boot/' + Path(value).name


def command(index, run_id, *, remove=False, foreign=False):
    if (type(index) is not int or not 0 <= index < 128 or not re.fullmatch('[a-f0-9]{32}', run_id)):
        raise ValueError('Only one bounded guest entry index and test identity are supported')
    key = FOREIGN if foreign else KEY
    argument = key if remove else key + '=' + run_id
    return [GRUBBY, '--update-kernel=' + str(index), ('--remove-args=' if remove else '--args=') + argument,
            '--no-etc-grub-update']


def identity(text):
    result = {}
    for line in text.splitlines():
        name, separator, value = line.partition('=')
        if separator and name in ('kernel', 'id', 'index'):
            values = shlex.split(value)
            if name in result or len(values) != 1:
                raise ValueError('Ambiguous default boot entry')
            result[name] = values[0]
    if (set(result) != {'kernel', 'id', 'index'}
            or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.+-]{0,255}', result['id'])
            or not re.fullmatch('[0-9]{1,3}', result['index'])):
        raise ValueError('A single bounded Type 1 entry is required')
    result['display_location'] = ('duplicated-boot-prefix' if result['kernel'].startswith('/boot/boot/')
                                  else 'boot-relative' if result['kernel'].startswith('/vmlinuz-')
                                  else 'filesystem-absolute')
    result['kernel'] = kernel_path(result['kernel'])
    result['index'] = int(result['index'])
    command(result['index'], '0' * 32)
    return result


def options(text):
    lines = [line for line in text.splitlines() if re.match(r'^options\s', line)]
    if len(lines) != 1 or '$' in lines[0] or '`' in lines[0]:
        raise ValueError('Only one literal BLS options line is supported by this fixture')
    return shlex.split(lines[0].split(None, 1)[1])


def footprint(text):
    return '\n'.join(line for line in text.splitlines() if not re.match(r'^options\s', line))


def snapshot(path, boot):
    try:
        text = boot.read(path)
        info = path.lstat()
        if info.st_uid != 0 or info.st_gid != 0 or info.st_mode & 0o022:
            raise ValueError('Guest boot inputs must be root owned and not writable by others')
        return dict(sha256=hashlib.sha256(text.encode()).hexdigest(), mode=stat.S_IMODE(info.st_mode), text=text)
    except FileNotFoundError:
        return None


def entries(boot):
    paths = sorted(BLS.iterdir())
    if not paths or len(paths) > boot.MAX_ENTRIES:
        raise ValueError('A bounded BLS directory is required')
    return {p.name: snapshot(p, boot) for p in paths if p.suffix == '.conf'}


def current(state, boot, expected):
    selected = identity(guest.execute([GRUBBY, '--info=DEFAULT']))
    assert selected['kernel'] == state['kernel'] and selected['id'] + '.conf' == state['entry']
    assert selected['index'] == state['index']
    observed = entries(boot)
    assert set(observed) == set(state['entries'])
    for name, original in state['entries'].items():
        if name != state['entry']:
            assert observed[name] == original, 'Other BLS entries must remain unchanged'
        else:
            value = observed[name]
            assert value['mode'] == original['mode']
            assert footprint(value['text']) == footprint(original['text'])
            assert options(value['text']) == expected
    assert {p: snapshot(Path(p), boot) for p in INPUTS} == state['inputs']


def runtime_marker(run_id, present):
    tokens = Path('/proc/cmdline').read_text().split()
    assert tokens.count(KEY + '=' + run_id) == (1 if present else 0)


def save(state):
    guest.save(state)
    guest.execute(['sync', '-f', str(guest.STATE)])


def check(run_id, phase):
    guest.guard(run_id, root_phase=phase.endswith('-root'))
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    if phase in ('apply', 'rollback', 'recover', 'verify'):
        return json.loads(guest.execute(['sudo', '-n', sys.executable, '-I', str(Path(__file__)), run_id, phase + '-root']))
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    from workstation_core import boot_policy as boot
    assert guest.execute(['getenforce']).strip() == 'Enforcing'
    marker, foreign = KEY + '=' + run_id, FOREIGN + '=' + run_id
    if phase == 'apply-root':
        if guest.STATE.exists() or BACKUP.exists():
            raise ValueError('A fresh boot-arguments overlay is required')
        if '--no-etc-grub-update' not in guest.execute([GRUBBY, '--help']):
            raise ValueError('Expected native grubby option is unavailable')
        item = identity(guest.execute([GRUBBY, '--info=DEFAULT']))
        assert item['kernel'] == '/boot/vmlinuz-' + platform.release()
        assert stat.S_ISREG(Path(item['kernel']).lstat().st_mode)
        original = entries(boot)
        name = item['id'] + '.conf'
        assert name in original and original[name]
        args = options(original[name]['text'])
        assert not any(t.startswith('sysworkspace.') for t in args)
        runtime_marker(run_id, False)
        # Multiple entries for the same image would broaden grubby's path selector.
        image = Path(item['kernel']).name
        assert sum(any(re.fullmatch(r'linux\s+(?:/boot)?/' + re.escape(image), line)
                       for line in value['text'].splitlines()) for value in original.values()) == 1
        state = dict(run_id=run_id, scenario='boot-arguments', phase='prepared', boot=guest.boot_id(),
            kernel=item['kernel'], index=item['index'], entry=name, entries=original, args=args,
            inputs={p: snapshot(Path(p), boot) for p in INPUTS},
            selected_runtime=boot.collect()['sources']['runtime']['data']['selected_arguments'])
        BACKUP.mkdir(mode=0o700)
        for entry, value in original.items():
            vm.write_private(BACKUP / entry, value['text'])
        save(state)  # Private checkpoint/preimages before the native write.
        guest.execute(command(state['index'], run_id))
        current(state, boot, args + [marker])
        guest.execute(command(state['index'], run_id))
        current(state, boot, args + [marker])
        runtime_marker(run_id, False)  # A persistent change is not the running command line.
        state.update(phase='applied')
        save(state)
        return dict(phase='apply', single_default_entry=True, private_preimages=True,
            native_grubby=True, synthetic_argument_only=True, idempotent=True,
            other_entries_and_inputs_preserved=True, runtime_unchanged_before_reboot=True,
            kernel=platform.release(), grubby_display_location=item['display_location'],
            selinux='Enforcing', efi_present=Path('/sys/firmware/efi').exists())
    state = json.loads(guest.STATE.read_text())
    assert state['run_id'] == run_id and state['scenario'] == 'boot-arguments'
    command(state['index'], run_id)
    args = state['args']
    if phase == 'interrupt-root':
        assert state['phase'] == 'prepared-interruption'
        guest.execute(command(state['index'], run_id))
        current(state, boot, args + [marker])
        print(json.dumps(dict(native_write_completed=True, commit_checkpoint_not_written=True)), flush=True)
        os._exit(99)
    assert state['boot'] != guest.boot_id()
    if phase == 'rollback-root':
        assert state['phase'] == 'applied'
        runtime_marker(run_id, True)
        current(state, boot, args + [marker])
        guest.execute(command(state['index'], run_id, foreign=True))
        current(state, boot, args + [marker, foreign])
        guest.execute(command(state['index'], run_id, remove=True))
        current(state, boot, args + [foreign])
        guest.execute(command(state['index'], run_id, remove=True, foreign=True))
        current(state, boot, args)
        runtime_marker(run_id, True)
        state.update(phase='prepared-interruption', boot=guest.boot_id())
        save(state)
        result = json.loads(guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'interrupt-root'], expected=99))
        assert result == dict(native_write_completed=True, commit_checkpoint_not_written=True)
        assert json.loads(guest.STATE.read_text())['phase'] == 'prepared-interruption'
        return dict(phase='rollback', marker_consumed_after_reboot=True,
            native_removal_preserved_foreign_argument=True, baseline_arguments_restored=True,
            runtime_not_rewritten_by_rollback=True, native_write_interrupted_before_commit_checkpoint=True)
    if phase == 'recover-root':
        assert state['phase'] == 'prepared-interruption'
        runtime_marker(run_id, True)
        current(state, boot, args + [marker])
        guest.execute(command(state['index'], run_id, remove=True))
        current(state, boot, args)
        guest.execute(command(state['index'], run_id, remove=True))
        current(state, boot, args)
        runtime_marker(run_id, True)
        state.update(phase='recovered', boot=guest.boot_id())
        save(state)
        return dict(phase='recover', pending_argument_consumed_by_boot=True,
            native_recovery_after_interruption=True, recovery_idempotent=True,
            other_entries_and_inputs_preserved=True, runtime_awaiting_final_reboot=True)
    assert phase == 'verify-root' and state['phase'] == 'recovered'
    runtime_marker(run_id, False)
    current(state, boot, args)
    runtime = boot.collect()['sources']['runtime']['data']['selected_arguments']
    assert runtime == state['selected_runtime']
    assert KEY not in runtime and FOREIGN not in runtime
    return dict(phase='verify', recovered_arguments_consumed_after_reboot=True,
        runtime_marker_absent=True, selected_security_runtime_unchanged=True,
        default_kernel_unchanged=True, other_entries_and_inputs_preserved=True,
        private_backup_retained_in_guest=True, host_boot_configuration_changed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'recover', 'verify', 'reboot', 'poweroff',
        'apply-root', 'rollback-root', 'recover-root', 'verify-root', 'interrupt-root'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
