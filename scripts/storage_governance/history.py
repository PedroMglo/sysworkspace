"""Bounded private SQLite history; growth and write activity remain separate."""
import os
import sqlite3
import stat
import time

from .common import plain_path, private_directory, write_json


def alerts(report, spec):
    result = []
    if report['internal']['free_bytes'] < spec['internal_free_warning_gib'] * 1024**3:
        result.append({'id': 'internal-free', 'severity': 'warning', 'reason': 'internal free space below soft limit'})
    for row in report['resources']:
        if row.get('accounted_bytes', 0) is not None and row.get('accounted_bytes', 0) > row['soft_gib'] * 1024**3:
            result.append({'id': row['id'], 'severity': 'review',
                           'reason': 'referenced allocation exceeds soft limit; physical recovery unknown'})
    for row in report['critical_paths']:
        if row['external_dependency']:
            result.append({'id': row['path'], 'severity': 'critical', 'reason': 'critical path depends on non-internal filesystem'})
    for scope in report['services'].values():
        if not scope['ok']:
            result.append({'id': 'service-discovery', 'severity': 'unknown', 'reason': 'service discovery unavailable'})
        for unit in scope.get('units', []):
            if unit.get('ActiveState') == 'failed':
                result.append({'id': unit['scope'] + ':' + unit['Id'], 'severity': 'warning',
                               'reason': 'service failed; no automatic stop, deletion or restart'})
    for name, producer in report.get('producers', {}).items():
        if not producer['ok']:
            result.append({'id': 'producer:' + name, 'severity': 'unknown', 'reason': 'producer metadata unavailable'})
        elif name in ('pdkp', 'postgres-ops'):
            age = producer.get('age_hours')
            if producer.get('status') in ('STALE', 'MISSING', 'FAILED', 'RECOVERY_REQUIRED') or (age is not None and age > 30):
                result.append({'id': 'backup:' + name, 'severity': 'warning',
                               'reason': 'backup missing, stale or failed; timer state is not backup proof'})
            if name == 'postgres-ops' and producer.get('independent_copy') != 'VERIFIED':
                result.append({'id': 'backup-copy:' + name, 'severity': 'warning',
                               'reason': 'native producer has no matching verified independent copy'})
    for row in report.get('storage_health', []):
        if row.get('errors_detected'):
            result.append({'id': 'filesystem:' + row['uuid'], 'severity': 'critical',
                           'reason': 'kernel filesystem error counters are nonzero; inspect device health'})
    return result


def save(state, report, spec):
    state = private_directory(state)
    db = plain_path(state / 'history.sqlite3')
    fd = os.open(db, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_nlink != 1 or info.st_mode & 0o077):
            raise ValueError('unsafe SQLite history file')
    finally:
        os.close(fd)
    connection = sqlite3.connect(db)
    try:
        connection.execute('PRAGMA journal_mode=DELETE')
        connection.execute('PRAGMA max_page_count=8192')
        connection.execute('CREATE TABLE IF NOT EXISTS samples (id INTEGER PRIMARY KEY, ts REAL, boot TEXT, free_bytes INTEGER, report_seconds REAL)')
        connection.execute('CREATE TABLE IF NOT EXISTS resources (sample INTEGER, resource TEXT, accounted_bytes INTEGER, PRIMARY KEY(sample, resource))')
        connection.execute('CREATE TABLE IF NOT EXISTS io (sample INTEGER, pid INTEGER, start_ticks INTEGER, write_bytes INTEGER, wchar INTEGER)')
        prior = dict(connection.execute('SELECT resource, accounted_bytes FROM resources WHERE sample=(SELECT max(sample) FROM resources)'))
        cursor = connection.execute('INSERT INTO samples(ts,boot,free_bytes,report_seconds) VALUES(?,?,?,?)',
                                    (report['timestamp'], report['boot_id'], report['internal']['free_bytes'], report['elapsed_seconds']))
        sample = cursor.lastrowid
        report['growth'] = []
        for row in report['resources']:
            size = row.get('accounted_bytes')
            if size is not None:
                connection.execute('INSERT INTO resources VALUES(?,?,?)', (sample, row['id'], size))
                report['growth'].append({'resource': row['id'], 'accounted_net_bytes': size - prior[row['id']] if row['id'] in prior else None,
                                         'metric': 'du-referenced-not-physical', 'overlapping_totals': True})
        for row in report['io_activity']:
            connection.execute('INSERT INTO io VALUES(?,?,?,?,?)', (sample, row['pid'], row['start_ticks'], row['write_bytes'], row['wchar']))
        connection.execute('DELETE FROM samples WHERE ts < ? OR id NOT IN (SELECT id FROM samples ORDER BY id DESC LIMIT ?)',
                           (time.time() - spec['history_days'] * 86400, spec['history_samples']))
        for table in ('resources', 'io'):
            connection.execute(f'DELETE FROM {table} WHERE sample NOT IN (SELECT id FROM samples)')
        connection.commit()
        # Freed pages are reused. The database is capped at 32 MiB by SQLite;
        # no periodic VACUUM amplification or unbounded WAL.
    finally:
        connection.close()
    report['alerts'] = alerts(report, spec)
    write_json(state / 'latest.json', report)
    if report.get('measurement') == 'du-allocated-referenced-not-physical':
        write_json(state / 'latest-measurement.json', report)
    return report
