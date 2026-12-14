from datetime import datetime, timezone
from typing import Optional


def utc_now() -> datetime:
    """Vrací aktuální UTC čas jako naive datetime pro jednotnou kompatibilitu s PostgreSQL i SQLite."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def normalize_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Převede případný timezone-aware datetime na naive UTC."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def intervals_overlap(
    a_start: datetime,
    a_end: datetime,
    b_start: datetime,
    b_end: datetime,
) -> bool:
    """Kontroluje překryv polouzavřených intervalů [a_start, a_end) a [b_start, b_end)."""
    s1 = normalize_utc(a_start)
    e1 = normalize_utc(a_end)
    s2 = normalize_utc(b_start)
    e2 = normalize_utc(b_end)
    assert s1 is not None and e1 is not None and s2 is not None and e2 is not None
    return s1 < e2 and s2 < e1
