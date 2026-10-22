"""SELinux/ACL/xattr recovery, including two hard cuts; disposable guest only."""
import argparse
import base64
import contextlib
import io
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest

A = '.local/bin/sysworkspace-metadata-a'
B = '.local/bin/sysworkspace-metadata-b'
LINK = '.local/bin/sysworkspace-metadata-link'
ORIGINAL = b'original metadata fixture\n'
DESIRED = b'#!/bin/sh\nprintf sysworkspace-metadata-fixture\n'
ATTRIBUTE = 'user.sysworkspace-note'
ACL = 'system.posix_acl_access'
ACL_BEFORE = 'AgAAAAEABgD/////AgAEAP7/AAAEAAAA/////xAABAD/////IAAAAP////8='
ACL_MASKED = 'AgAAAAEABgD/////AgAEAP7/AAAEAAAA/////xAAAAD/////IAAAAP////8='


def manager():
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import manage
    manage.ROOT = guest.ROOT / 'local/home-metadata-source'
    manage.MANIFEST = manage.ROOT / 'manifests/files.json'
    return manage


def save(api, value):
    api.atomic_file(guest.STATE, json.dumps(value).encode(), 0o600)


def check(run_id, phase):
    guest.guard(run_id)
    if phase in ('poweroff', 'reboot'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    api = manager()
    home = Path.home()
    a, b, link = (home / name for name in (A, B, LINK))
    metadata = api.home_metadata
    if phase == 'crash-apply':
        original = api.atomic_file
        def publish(path, *args, **kwargs):
            original(path, *args, **kwargs)
            if path == a:
                print(json.dumps(dict(publication_before_done=True)), flush=True)
                os._exit(99)
        api.atomic_file = publish
        api.apply(home, 'portable')
        raise ValueError('Metadata apply interruption did not occur')
    if phase == 'crash-rollback':
        state = json.loads(guest.STATE.read_text())
        original = api.restore_one
        def restore(*args):
            original(*args)
            assert args[2]['target'] == LINK
            print(json.dumps(dict(link_restore_before_checkpoint=True)), flush=True)
            os._exit(99)
        api.restore_one = restore
        api.rollback(home, Path(state['second_backup']))
        raise ValueError('Metadata rollback interruption did not occur')
    if phase == 'apply':
        if guest.STATE.exists() or api.ROOT.exists() or any(os.path.lexists(p) for p in (a, b, link)):
            raise ValueError('A fresh metadata guest is required')
        assert guest.execute(['getenforce']).strip() == 'Enforcing'
        binding = guest.execute(['rpm', '-q', '--qf', '%{VERSION}-%{RELEASE}', 'python3-libselinux']).strip()
        source = api.ROOT / 'domains/test/files'
        source.mkdir(parents=True)
        files = []
        for target, mode in ((A, '0o600'), (B, '0o755')):
            path = source / Path(target).name
            path.write_bytes(DESIRED)
            files.append(dict(target=target, source=str(path.relative_to(api.ROOT)), mode=mode))
        api.MANIFEST.parent.mkdir()
        api.MANIFEST.write_text(json.dumps(dict(files=files,
            symlinks=[dict(target=LINK, link='/sysworkspace-nonexistent-new-private-target')])))
        api.atomic_file(a, ORIGINAL, 0o600)
        os.setxattr(a, ATTRIBUTE, b'original private fixture attribute')
        os.setxattr(a, ACL, base64.b64decode(ACL_BEFORE))
        link.symlink_to('/sysworkspace-nonexistent-old-private-target')
        guest.execute(['sudo', '-n', 'chcon', '-t', 'user_home_t', str(a)])
        guest.execute(['sudo', '-n', 'chcon', '-h', '-t', 'user_home_t', str(link)])
        before_a, before_link = metadata.snapshot(a), metadata.snapshot(link)
        assert before_a['xattrs'][metadata.SELINUX] != metadata.default_context(a, 'file')
        with contextlib.redirect_stdout(io.StringIO()):
            backup = api.apply(home, 'portable')
            assert api.apply(home, 'portable') is None
        assert api.home_transactions.load(home, backup)['schema'] == 3
        assert metadata.snapshot(a)['xattrs'][metadata.SELINUX] == before_a['xattrs'][metadata.SELINUX]
        assert base64.b64encode(os.getxattr(a, ACL)).decode() == ACL_MASKED
        assert metadata.snapshot(link) == before_link
        guest.execute(['matchpathcon', '-V', str(b)])
        assert guest.execute([str(b)]) == 'sysworkspace-metadata-fixture'
        # Metadata-only edits must conflict before ANY target is restored.
        guest.execute(['sudo', '-n', 'chcon', '-t', 'gconf_home_t', str(a)])
        os.setxattr(a, ATTRIBUTE, b'independent later fixture metadata')
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                api.rollback(home, backup)
            except ValueError as error:
                assert 'Changed after installation' in str(error)
            else:
                raise ValueError('SELinux-only edit was not protected')
            assert b.exists() and os.readlink(link).endswith('new-private-target')
            api.rollback(home, backup, force=True)  # reviewed fixture only
        assert a.read_bytes() == ORIGINAL and metadata.snapshot(a) == before_a
        assert metadata.snapshot(link) == before_link and not b.exists()
        assert a.stat().st_mode & 0o777 == 0o640
        guest.execute(['sync'])  # baseline only; no global sync after interruptions
        crashed = json.loads(guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'crash-apply'], expected=99).splitlines()[-1])
        assert crashed['publication_before_done']
        # Independent pending file deliberately has identical desired bytes/mode.
        api.atomic_file(b, DESIRED, 0o755)
        os.setxattr(b, ATTRIBUTE, b'independent pending inode metadata')
        with b.open('rb') as stream:
            os.fsync(stream.fileno())
        save(api, dict(run_id=run_id, scenario='home-metadata', phase='apply-interrupted', boot=guest.boot_id(),
                       before_a=before_a, before_link=before_link, independent_b=metadata.snapshot(b)))
        return dict(phase=phase, enforcing=True, libselinux_version=binding,
                    default_new_executable_label_verified=True, reviewed_fixture_executable_ran=True,
                    custom_file_and_link_contexts_preserved=True, original_acl_restored=True,
                    metadata_only_conflict_protected=True, rollback_restored_exact_metadata=True,
                    awaiting_forced_guest_power_cut=True)
    state = json.loads(guest.STATE.read_text())
    assert state['run_id'] == run_id and state['scenario'] == 'home-metadata' and state['boot'] != guest.boot_id()
    central = [str(guest.ROOT / 'sysworkspace'), 'recover', '--layer', 'home', '--execute']
    if phase == 'rollback':
        assert state['phase'] == 'apply-interrupted'
        guest.execute(central)
        assert a.read_bytes() == ORIGINAL and metadata.snapshot(a) == state['before_a']
        assert metadata.snapshot(link) == state['before_link']
        assert b.read_bytes() == DESIRED and metadata.snapshot(b) == state['independent_b']
        with contextlib.redirect_stdout(io.StringIO()):
            backup = api.apply(home, 'portable')
            assert api.apply(home, 'portable') is None
        state.update(second_backup=str(backup), phase='before-rollback-interruption', boot=guest.boot_id())
        save(api, state)
        crashed = json.loads(guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'crash-rollback'], expected=99).splitlines()[-1])
        assert crashed['link_restore_before_checkpoint'] and metadata.snapshot(link) == state['before_link']
        state['phase'] = 'rollback-interrupted'
        save(api, state)
        return dict(phase=phase, file_metadata_recovered_after_power_cut=True,
                    independent_pending_file_and_attributes_preserved=True,
                    link_metadata_restore_interrupted_before_checkpoint=True,
                    awaiting_forced_guest_power_cut=True)
    assert phase == 'verify' and state['phase'] == 'rollback-interrupted'
    guest.execute(central)
    assert a.read_bytes() == ORIGINAL and a.stat().st_mode & 0o777 == 0o640
    assert metadata.snapshot(a) == state['before_a']
    assert os.readlink(link) == '/sysworkspace-nonexistent-old-private-target'
    assert metadata.snapshot(link) == state['before_link']
    assert b.read_bytes() == DESIRED and metadata.snapshot(b) == state['independent_b']
    assert not any(row['incomplete'] for row in api.history(home))
    with contextlib.redirect_stdout(io.StringIO()):
        assert api.recover(home) is None
    return dict(phase=phase, complete_metadata_recovery_after_second_power_cut=True,
                custom_selinux_acl_user_xattrs_and_owner_restored=True,
                link_context_and_opaque_target_restored=True,
                independent_pending_metadata_preserved=True, recovery_idempotent=True,
                workstation_configuration_changed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'verify', 'crash-apply', 'crash-rollback', 'reboot', 'poweroff'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
