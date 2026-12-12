"""Reserve a delivery using public, non-secret GitHub Actions cache metadata.

The timestamp is reserved before sending to reduce duplicate deliveries if a job
crashes. A missed delivery is preferable to sending the same advert twice.
"""
import json
import os
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode

PREFIX = 'sendauto-delivery-v1-'
ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / 'initial_last_delivery.txt'
PLACEHOLDER = ROOT / '.runtime' / 'reservation.txt'
INTERVAL = 1800
KEY_PATTERN = re.compile(r'^sendauto-delivery-v1-(\d+)-(\d+)-(\d+)$')


def get_caches(repo, ref, key=PREFIX):
    query = urlencode({'ref': ref, 'key': key, 'sort': 'created_at', 'direction': 'desc', 'per_page': 100})
    result = subprocess.run(['gh', 'api', f'repos/{repo}/actions/caches?{query}'], text=True, capture_output=True, timeout=30)
    if result.returncode:
        raise RuntimeError('Could not check delivery reservations; no message was sent.')
    try:
        data = json.loads(result.stdout)
        return data['actions_caches']
    except (KeyError, ValueError, TypeError) as exc:
        raise RuntimeError('Could not read delivery reservations; no message was sent.') from exc


def latest_timestamp(caches, baseline):
    timestamps = [baseline]
    for entry in caches:
        match = KEY_PATTERN.fullmatch(entry.get('key', ''))
        if match:
            timestamps.append(int(match.group(1)))
    return max(timestamps)


def is_due(now, last, manual=False):
    return manual or now - last >= INTERVAL


def verify_reservation(repo, ref, key):
    return any(entry.get('key') == key and entry.get('ref') == ref for entry in get_caches(repo, ref, key))


def main():
    repo = os.environ['GITHUB_REPOSITORY']
    ref = os.environ['GITHUB_REF']
    try:
        baseline = int(BASELINE.read_text().strip())
        now = int(time.time())
        caches = get_caches(repo, ref)
        last = latest_timestamp(caches, baseline)
        manual = os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
        dry_run = os.environ.get('DELIVERY_MODE') == 'diagnose'
        due = is_due(now, last, manual=manual and not dry_run)
        if dry_run:
            print(f'Diagnostic only. Next eligible in {max(0, last + INTERVAL - now)} seconds.')
            due = False
        prefix = 'sendauto-probe-v1-' if dry_run else PREFIX
        key = f"{prefix}{now}-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
        if due or dry_run:
            PLACEHOLDER.parent.mkdir(parents=True, exist_ok=True)
            PLACEHOLDER.write_text('No secrets; delivery reservation.\n')
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write(f'send={str(due).lower()}\nprobe={str(dry_run).lower()}\ncache_key={key}\n')
        print('Delivery reserved' if due else 'Not yet time for delivery')
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f'Could not safely schedule delivery: {type(exc).__name__}. No message was sent.')
        raise SystemExit(1)


if __name__ == '__main__':
    main()
