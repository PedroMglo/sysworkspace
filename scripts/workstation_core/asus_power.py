"""Read the PX13's effective power policy and a bounded session snapshot."""
import json
import os
from pathlib import Path
import subprocess
import time


PRODUCT = 'ProArt PX13 HN7306WV_HN7306WV'
DMS_KEYS = {'acProfileName': str, 'batteryProfileName': str,
            'batteryAutoPowerSaver': bool, 'batteryLowThreshold': int}
ASUS_PROPERTIES = {'PlatformProfileOnBattery': 'u', 'ChangePlatformProfileOnBattery': 'b',
                   'PlatformProfileOnAc': 'u', 'ChangePlatformProfileOnAc': 'b'}
PPD = 'org.freedesktop.UPower.PowerProfiles'
SESSION_ENERGY = {'equilibrado': 'balanced', 'apresentacao': 'balanced',
                  'autonomia': 'power-saver', 'desempenho': 'performance'}


def command(argv):
    try:
        result = subprocess.run(argv, text=True, capture_output=True, timeout=3,
                                stdin=subprocess.DEVNULL, check=True)
        return result.stdout
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return ''


def properties(service, path, interface, fields, run):
    output = run(['/usr/bin/busctl', '--system', '--auto-start=no',
                  '--allow-interactive-authorization=no', '--json=short', 'get-property',
                  service, path, interface, *fields])
    try:
        records = [json.loads(line) for line in output.splitlines()]
        if len(records) != len(fields):
            return {}
        result = {}
        for (name, signature), rec in zip(fields.items(), records):
            if isinstance(rec, dict) and rec.get('type') == signature:
                value = rec.get('data')
                if type(value) is {'u': int, 'b': bool, 's': str}[signature]:
                    result[name] = value
        return result
    except (TypeError, ValueError):
        return {}


def read(path):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return None


def number(path):
    value = read(path)
    return int(value) if value and value.isascii() and value.isdecimal() else None


def dms_value(value, key):
    if type(value) is not DMS_KEYS[key]:
        return None
    if key.endswith('ProfileName') and value not in ('', 'power-saver', 'balanced', 'performance'):
        return None
    if key == 'batteryLowThreshold' and not 0 <= value <= 100:
        return None
    return value


def snapshot(repo, sysfs, state, run=command):
    """The optional injected roots/reader support testing without a desktop or hardware."""
    model = read(sysfs / 'class/dmi/id/product_name')
    if model != PRODUCT:
        return {'status': 'not-applicable' if model else 'unknown', 'applicable': False if model else None}

    asus = properties('xyz.ljones.Asusd', '/xyz/ljones', 'xyz.ljones.Platform', ASUS_PROPERTIES, run)
    ppd = properties(PPD, '/org/freedesktop/UPower/PowerProfiles', PPD, {'ActiveProfile': 's'}, run)
    reference = read(repo / 'domains/desktop/home/.config/dms/settings.json')
    try:
        settings = json.loads(reference or '{}')
    except ValueError:
        settings = {}
    # Balanced is enum 0 in asusd 6.5 on this SKU. The AC choice belongs to the owner.
    policy = {'PlatformProfileOnBattery': (0, asus.get('PlatformProfileOnBattery')),
              'ChangePlatformProfileOnBattery': (True, asus.get('ChangePlatformProfileOnBattery'))}
    for key in DMS_KEYS:
        target = settings.get(key) if isinstance(settings, dict) else None
        try:
            value = json.loads(run(['/usr/bin/dms', 'ipc', 'call', 'settings', 'get', key]))
        except ValueError:
            value = None
        policy[key] = (dms_value(target, key), dms_value(value, key))

    checks = {}
    for key, (expected, actual) in policy.items():
        status = 'unknown' if None in (actual, expected) else 'ok' if actual == expected else 'drift'
        checks[key] = {'expected': expected, 'actual': actual, 'status': status}
    statuses = {c['status'] for c in checks.values()}
    status = 'drift' if 'drift' in statuses else 'unknown' if 'unknown' in statuses else 'ok'

    supply = sysfs / 'class/power_supply'
    ac = number(supply / 'AC0/online')
    level = number(supply / 'BAT0/capacity')
    battery = read(supply / 'BAT0/status')
    threshold = checks['batteryLowThreshold']['actual']
    auto_saver = checks['batteryAutoPowerSaver']['actual']
    saver_condition = None
    if ac in (0, 1) and battery and level is not None and threshold is not None and auto_saver is not None:
        saver_condition = ac == 0 and battery == 'Discharging' and auto_saver and level <= threshold

    choice = None
    for line in (read(state / 'hypr/perfil') or '').splitlines():
        key, _, name = line.partition('\t')
        if key == 'perfil' and name in SESSION_ENERGY:
            choice = name
    cpu = sysfs / 'devices/system/cpu/cpufreq'
    groups = {}
    for path in sorted(cpu.glob('policy[0-9]*'), key=lambda p: p.name):
        suffix = path.name.removeprefix('policy')
        if not suffix.isdecimal():
            continue
        sample = tuple(number(path / key) for key in ('boost', 'cpuinfo_max_freq', 'scaling_max_freq'))
        groups.setdefault(sample, []).append(int(suffix))
    cpufreq = []
    for (boost, hardware, effective), ids in groups.items():
        historical_cap = None
        if boost in (0, 1) and hardware is not None and effective is not None:
            historical_cap = boost == 1 and effective == 2_000_000 and hardware > effective
        cpufreq.append(dict(policies=sorted(ids), boost=boost, cpuinfo_max_khz=hardware,
                            scaling_max_khz=effective, historical_2ghz_signature=historical_cap))
    active = ppd.get('ActiveProfile')
    matches_choice = active == SESSION_ENERGY[choice] if choice and active in SESSION_ENERGY.values() else None
    runtime = dict(monotonic_s=round(time.monotonic(), 3), ac_online=ac,
                   battery_percent=level, battery_status=battery, automatic_saver_condition=saver_condition,
                   asus_ac_profile=asus.get('PlatformProfileOnAc'), asus_auto_ac=asus.get('ChangePlatformProfileOnAc'),
                   ppd=active, session_profile=choice, session_matches_ppd=matches_choice,
                   platform=read(sysfs / 'firmware/acpi/platform_profile'), cpufreq=cpufreq)
    return {'applicable': True, 'status': status, 'policy': checks, 'runtime': runtime}


def handle(args, repo):
    state = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state')
    data = snapshot(repo, Path('/sys'), state)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print('Política de energia do PX13:', data['status'])
        for name, check in data.get('policy', {}).items():
            print(f"  {name}: {json.dumps(check['actual'])} (esperado {json.dumps(check['expected'])}, {check['status']})")
        if data.get('applicable'):
            cur = data['runtime']
            print(f"  ASUS em AC: perfil {cur['asus_ac_profile']} (1 = Performance), automático {cur['asus_auto_ac']}")
            print(f"  AC online: {cur['ac_online']}, bateria: {cur['battery_percent']}% ({cur['battery_status']})")
            print(f"  Condição de poupança DMS: {cur['automatic_saver_condition']}")
            print(f"  PPD: {cur['ppd']}, sessão: {cur['session_profile']}, plataforma: {cur['platform']}")
            print(f"  Perfil da sessão corresponde ao PPD: {cur['session_matches_ppd']}")
            for group in cur['cpufreq']:
                print(f"  {len(group['policies'])} políticas: boost {group['boost']}, máximo CPUInfo "
                      f"{group['cpuinfo_max_khz']} kHz, máximo da política {group['scaling_max_khz']} kHz, "
                      f"assinatura histórica de 2 GHz: {group['historical_2ghz_signature']}")
    return {'ok': 0, 'not-applicable': 0, 'drift': 1, 'unknown': 2}[data['status']]
