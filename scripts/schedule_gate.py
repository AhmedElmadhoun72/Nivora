"""Gate five-minute cron ticks onto a 65-minute cadence in UTC."""
import os
import time
from pathlib import Path

ANCHOR_PATH = Path(__file__).resolve().parent.parent / 'schedule_anchor.txt'


def is_due(now_minute: int, anchor_minute: int) -> bool:
    # A tick can start up to four minutes late. GitHub may delay longer or skip.
    elapsed = now_minute - anchor_minute
    return anchor_minute > 0 and elapsed >= 65 and elapsed % 65 < 5


def main():
    manual = os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch'
    try:
        anchor = int(ANCHOR_PATH.read_text().strip())
    except (OSError, ValueError):
        anchor = 0
    due = manual or is_due(int(time.time() // 60), anchor)
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        output.write('send=' + str(due).lower() + '\n')
    print('Delivery run' if due else 'Not a 65-minute delivery slot')


if __name__ == '__main__':
    main()
