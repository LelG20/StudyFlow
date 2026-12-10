"""The app's clock, in the student's timezone.

Servers such as Vercel run on UTC, three hours behind Nairobi, so asking the
computer for "today" there would be wrong late at night. Everything that needs
the current date or time asks this module instead.
"""

import os
from datetime import datetime
from zoneinfo import ZoneInfo

TIMEZONE = ZoneInfo(os.environ.get("STUDYFLOW_TIMEZONE", "Africa/Nairobi"))


def now():
    """Local date and time, with the timezone dropped so it compares with plain times."""
    return datetime.now(TIMEZONE).replace(tzinfo=None)


def today():
    return now().date()
