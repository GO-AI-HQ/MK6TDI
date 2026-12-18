"""Calendar dates for this owner's US Eastern workspace."""
from datetime import datetime
from zoneinfo import ZoneInfo


def local_date():
    return datetime.now(ZoneInfo("America/New_York")).date()
