"""Fail closed if the Actions cache did not persist a reservation."""
import os
from schedule_guard import verify_reservation

try:
    if not verify_reservation(os.environ['GITHUB_REPOSITORY'], os.environ['GITHUB_REF'], os.environ['RESERVATION_KEY']):
        raise RuntimeError('Reservation not found')
except Exception:
    print('Could not verify the delivery reservation. No message was sent.')
    raise SystemExit(1)
print('::notice title=Scheduler diagnostic::RESERVATION_VERIFIED')
