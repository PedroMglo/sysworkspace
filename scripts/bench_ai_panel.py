#!/usr/bin/env python3
"""Measure AI metadata work; synthetic by default, --live is read-only host access.

Only aggregate timings/counts are printed. No session identifiers, model names,
conversation text or account metadata are persisted. Compare the same helper
fixtures with --helper before/after; live measurements include workload noise.
"""
import argparse
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import resource
import statistics
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    loader = importlib.machinery.SourceFileLoader('ai_benchmark', str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def rss_kib():
    for line in Path('/proc/self/status').read_text().splitlines():
        if line.startswith('VmRSS:'):
            return int(line.split()[1])
    return None


def measure(fn):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu, start = time.process_time(), time.perf_counter()
    value = fn()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return value, {'wall_ms': round((time.perf_counter() - start) * 1000, 3),
                   'cpu_ms': round((time.process_time() - cpu + after.ru_utime + after.ru_stime
                                    - before.ru_utime - before.ru_stime) * 1000, 3),
                   'rss_kib': rss_kib()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--helper', type=Path, default=ROOT / 'domains/desktop/home/.local/bin/ia-barra')
    parser.add_argument('--samples', type=int, default=5)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.samples <= 20:
        parser.error('--samples must be 1..20')
    mod = load(args.helper)
    report = {'live': args.live, 'samples': args.samples, 'cases': {}}
    with tempfile.TemporaryDirectory(prefix='ai-panel-bench-') as temp:
        # Isolate capabilities cache in both variants: first cold, then warm.
        mod.CACHE = Path(temp) / 'cache'
        if args.live:
            request = mod.ollama_request
            calls = []

            def tracked(endpoint, *a, **kw):
                calls.append(endpoint)
                return request(endpoint, *a, **kw)

            mod.ollama_request = tracked
            samples = []
            for _ in range(args.samples):
                calls.clear()
                data, metrics = measure(mod.inventory)
                samples.append({**metrics, 'sessions': len(data['sessions']), 'models': len(data['models']),
                                'ollama_calls': len(calls), 'show_calls': calls.count('show')})
            report['cases']['inventory'] = samples
        else:
            mod.CODEX_HOME = Path(temp) / 'codex'
            for count in (1000, 5000, 10000):
                samples = []
                for _ in range(args.samples):
                    rows = [mod.session('codex', str(i), parent=str((i - 1) // 3) if i else '',
                                        state='idle' if i < 10 else 'saved') for i in range(count)]
                    _, metrics = measure(lambda: mod.enrich_agents(rows))
                    assert rows[0]['agents_total'] == count
                    assert rows[0]['agents_active'] == 10
                    samples.append(metrics)
                report['cases'][str(count)] = {'measurements': samples,
                                              'median_ms': statistics.median(s['wall_ms'] for s in samples)}
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
