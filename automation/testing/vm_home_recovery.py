"""Guest-only HOME recovery across two forced power cuts, with synthetic files."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vm_guest as guest

HOME = Path('/home/fedora/sysworkspace-test/home-recovery')
A, B, C = '.config/fixture/a', '.config/fixture/b', '.config/fixture/c'
ORIGINAL = b'Original isolated HOME configuration\n'


def manager():
    sys.path.insert(0, str(guest.ROOT / 'scripts'))
    import manage
    manage.ROOT = guest.ROOT / 'local/home-recovery-source'
    manage.MANIFEST = manage.ROOT / 'manifests/files.json'
    return manage


def save(api, data):
    api.atomic_file(guest.STATE, json.dumps(data).encode(), 0o600)


def check(run_id, phase):
    guest.guard(run_id)
    if phase in ('reboot', 'poweroff'):
        guest.execute(['sudo', '-n', 'systemctl', phase, '--no-block'])
        return dict(phase=phase, requested=True)
    api = manager()
    if phase == 'crash-apply':
        original = api.atomic_file
        def publish(path, *args, **kwargs):
            original(path, *args, **kwargs)
            if path == HOME / A:
                print(json.dumps(dict(published_before_crash=1, pending_before_crash=2)), flush=True)
                os._exit(99)  # durable publication, before the done checkpoint
        api.atomic_file = publish
        api.apply(HOME, 'portable')
        raise ValueError('Controlled publication interruption did not occur')
    if phase == 'crash-rollback':
        data = json.loads(guest.STATE.read_text())
        original = api.restore_one
        def restore(*args):
            original(*args)
            assert args[2]['target'] == C
            print(json.dumps(dict(restored_before_crash=1)), flush=True)
            os._exit(99)  # unlink durable, before the restored checkpoint
        api.restore_one = restore
        api.rollback(HOME, Path(data['second_backup']))
        raise ValueError('Controlled restore interruption did not occur')
    if phase == 'apply':
        if guest.STATE.exists() or HOME.exists() or api.ROOT.exists():
            raise ValueError('A fresh HOME recovery overlay is required')
        source = api.ROOT / 'domains/test/files'
        source.mkdir(parents=True)
        files = []
        for target, content in ((A, b'desired-a'), (B, b'desired-b')):
            path = source / Path(target).name
            path.write_bytes(content)
            files.append(dict(target=target, source=str(path.relative_to(api.ROOT)), mode='0o644'))
        api.MANIFEST.parent.mkdir()
        api.MANIFEST.write_text(json.dumps(dict(files=files, symlinks=[dict(target=C, link='/unmounted-private-fixture')])))
        (HOME / A).parent.mkdir(parents=True)
        api.atomic_file(HOME / A, ORIGINAL, 0o600)
        # Settle only the baseline (image/source/SSH/fixture). No global sync is
        # issued after either interrupted transaction before the forced cut.
        guest.execute(['sync'])
        # The real manager prints its plan before the final crash marker.
        crashed = json.loads(guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'crash-apply'], expected=99).splitlines()[-1])
        assert crashed == dict(published_before_crash=1, pending_before_crash=2)
        # Independent actor creates a still-pending target with IDENTICAL desired bytes.
        api.atomic_file(HOME / B, b'desired-b', 0o644)
        assert not os.path.lexists(HOME / C)
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                api.apply(HOME, 'portable')
            except ValueError as error:
                assert 'Unfinished HOME' in str(error)
            else:
                raise ValueError('Unfinished HOME operation did not block new apply')
        save(api, dict(run_id=run_id, scenario='home-recovery', phase='apply-interrupted', boot=guest.boot_id()))
        return dict(phase=phase, publication_interrupted_before_done=True,
                    filesystem_type=guest.execute(['stat', '-f', '-c', '%T', str(HOME)]).strip(),
                    identical_independent_pending_file_created=True, new_apply_blocked=True,
                    awaiting_forced_guest_power_cut=True)
    data = json.loads(guest.STATE.read_text())
    assert data['run_id'] == run_id and data['scenario'] == 'home-recovery' and data['boot'] != guest.boot_id()
    central = [str(guest.ROOT / 'sysworkspace'), 'recover', '--layer', 'home', '--target-home', str(HOME), '--execute']
    if phase == 'rollback':
        assert data['phase'] == 'apply-interrupted'
        assert (HOME / A).read_bytes() == b'desired-a' and (HOME / B).read_bytes() == b'desired-b'
        guest.execute(central)
        assert (HOME / A).read_bytes() == ORIGINAL and (HOME / A).stat().st_mode & 0o777 == 0o600
        assert (HOME / B).read_bytes() == b'desired-b' and not os.path.lexists(HOME / C)
        with contextlib.redirect_stdout(io.StringIO()):
            backup = api.apply(HOME, 'portable')
            assert api.apply(HOME, 'portable') is None
        assert backup and {row['target'] for row in api.home_transactions.load(HOME, backup)['records']} == {A, C}
        data.update(second_backup=str(backup), boot=guest.boot_id(), phase='before-rollback-crash')
        save(api, data)
        crashed = json.loads(guest.execute([sys.executable, '-I', str(Path(__file__)), run_id, 'crash-rollback'], expected=99).splitlines()[-1])
        assert crashed == dict(restored_before_crash=1)
        assert not os.path.lexists(HOME / C) and (HOME / A).read_bytes() == b'desired-a'
        data['phase'] = 'rollback-interrupted'
        save(api, data)
        return dict(phase=phase, recovery_after_first_power_cut=True,
                    original_mode_restored=True, identical_pending_external_file_preserved=True,
                    idempotent_after_recovery=True, rollback_interrupted_before_restored_checkpoint=True,
                    awaiting_forced_guest_power_cut=True)
    assert phase == 'verify' and data['phase'] == 'rollback-interrupted'
    journal = api.home_transactions.load(HOME, Path(data['second_backup']))
    interrupted = next(row for row in journal['records'] if row['target'] == C)
    assert interrupted['phase'] == 'restoring' and 'restore_source' in interrupted
    # The unlink completed before the power cut. A later actor now creates an
    # identical symlink; its target is opaque and is never opened or followed.
    replacement, preserved = HOME / C, HOME / '.config/fixture/independent-after-rollback'
    replacement.symlink_to(interrupted['after']['link'])
    api.home_metadata.install(replacement, interrupted['metadata']['after'])
    assert api.state(replacement) == interrupted['after']
    assert api.home_metadata.at(replacement, interrupted, 'after')
    assert api.home_transactions.identity(replacement) != interrupted['restore_source']
    for force in (False, True):
        for dry_run in (True, False):
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    api.recover(HOME, force=force, dry_run=dry_run)
                except ValueError as error:
                    assert 'Unconfirmed HOME restore identity' in str(error)
                else:
                    raise ValueError('Independent identical restore replacement was adopted')
        assert os.readlink(replacement) == interrupted['after']['link']
        assert (HOME / A).read_bytes() == b'desired-a'
    guest.execute(central, expected=1)
    # Explicit manual resolution in this fixture: preserve the new inode aside,
    # then recover the remaining transaction. Do not rewrite the journal.
    replacement.rename(preserved)
    api.home_transactions.sync_directory(preserved.parent)
    guest.execute(central)
    assert (HOME / A).read_bytes() == ORIGINAL and not os.path.lexists(HOME / C)
    assert (HOME / B).read_bytes() == b'desired-b'
    assert os.readlink(preserved) == interrupted['after']['link']
    assert not any(row['incomplete'] for row in api.history(HOME))
    # A legacy prepared journal has no progress proof; empty explicit review owns nothing.
    backup = api.home_transactions.location(HOME, 'backups') / 'repo-legacy-review'
    backup.mkdir(mode=0o700)
    legacy = dict(home=str(HOME), profile='portable', status='prepared', records=[
        dict(target=B, before=dict(type='absent'), after=api.state(HOME / B))])
    api.atomic_file(backup / 'transaction.json', json.dumps(legacy).encode(), 0o600)
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            api.recover(HOME, backup, force=True)
        except ValueError as error:
            assert 'no write evidence' in str(error)
        else:
            raise ValueError('Legacy unknown ownership was inferred without review')
        api.recover(HOME, backup, legacy_owned=[])
        assert api.recover(HOME) is None
    assert (HOME / B).read_bytes() == b'desired-b'
    assert json.loads((backup / 'legacy-transaction.json').read_text()) == legacy
    return dict(phase=phase, recovery_after_second_power_cut=True, completed_restore_resumed=True,
                original_mode_restored=(HOME / A).stat().st_mode & 0o777 == 0o600,
                independent_file_preserved=True, legacy_unknown_ownership_not_guessed=True,
                identical_replacement_after_rollback_cut_preserved=True,
                unconfirmed_restore_blocked_even_with_force=True,
                unconfirmed_restore_dry_run_blocked=True,
                manual_preservation_without_journal_edit=True,
                explicit_empty_legacy_review_preserved_data=True, recover_idempotent=True,
                host_configuration_changed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_id')
    parser.add_argument('phase', choices=('apply', 'rollback', 'verify', 'reboot', 'poweroff', 'crash-apply', 'crash-rollback'))
    args = parser.parse_args()
    print(json.dumps(check(args.run_id, args.phase)))


if __name__ == '__main__':
    main()
