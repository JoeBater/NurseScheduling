"""Parser for the Shift Scheduling Benchmark instance files.

Format: http://www.schedulingbenchmarks.org/nrp/data/

An instance file is a sequence of ``SECTION_*`` blocks separated by blank
lines. Lines starting with ``#`` are comments. All instances start on a Monday.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Shift:
    id: str
    length: int                       # minutes
    cannot_follow: frozenset[str]     # shift IDs that may not be worked the day after this one


@dataclass(frozen=True)
class Staff:
    id: str
    max_shifts: dict[str, int]        # shift ID -> max number of that shift over the horizon
    max_total_minutes: int
    min_total_minutes: int
    max_consecutive_shifts: int
    min_consecutive_shifts: int
    min_consecutive_days_off: int
    max_weekends: int


@dataclass(frozen=True)
class Request:
    staff: str
    day: int
    shift: str
    weight: int


@dataclass(frozen=True)
class Cover:
    day: int
    shift: str
    requirement: int
    weight_under: int
    weight_over: int


@dataclass
class Instance:
    horizon: int
    shifts: list[Shift]
    staff: list[Staff]
    days_off: dict[str, set[int]]                     # staff ID -> days they must not work
    shift_on_requests: list[Request] = field(default_factory=list)
    shift_off_requests: list[Request] = field(default_factory=list)
    cover: list[Cover] = field(default_factory=list)


def _read_sections(path: Path) -> dict[str, list[list[str]]]:
    """Split the file into {section name: rows}, each row a list of comma-separated fields."""
    sections: dict[str, list[list[str]]] = {}
    current: list[list[str]] | None = None
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('SECTION_'):
            current = sections.setdefault(line, [])
        elif current is not None:
            current.append([f.strip() for f in line.split(',')])
    return sections


def parse_instance(path: str | Path) -> Instance:
    path = Path(path)
    s = _read_sections(path)

    horizon = int(s['SECTION_HORIZON'][0][0])

    shifts = [
        Shift(id=row[0], length=int(row[1]),
              cannot_follow=frozenset(x for x in row[2].split('|') if x) if len(row) > 2 else frozenset())
        for row in s['SECTION_SHIFTS']
    ]

    staff = []
    for row in s['SECTION_STAFF']:
        max_shifts = {}
        for item in row[1].split('|'):
            if item:
                shift_id, limit = item.split('=')
                max_shifts[shift_id] = int(limit)
        staff.append(Staff(
            id=row[0],
            max_shifts=max_shifts,
            max_total_minutes=int(row[2]),
            min_total_minutes=int(row[3]),
            max_consecutive_shifts=int(row[4]),
            min_consecutive_shifts=int(row[5]),
            min_consecutive_days_off=int(row[6]),
            max_weekends=int(row[7]),
        ))

    days_off = {st.id: set() for st in staff}
    for row in s.get('SECTION_DAYS_OFF', []):
        days_off[row[0]].update(int(d) for d in row[1:] if d)

    def requests(name: str) -> list[Request]:
        return [Request(staff=r[0], day=int(r[1]), shift=r[2], weight=int(r[3]))
                for r in s.get(name, [])]

    cover = [Cover(day=int(r[0]), shift=r[1], requirement=int(r[2]),
                   weight_under=int(r[3]), weight_over=int(r[4]))
             for r in s.get('SECTION_COVER', [])]

    return Instance(
        horizon=horizon,
        shifts=shifts,
        staff=staff,
        days_off=days_off,
        shift_on_requests=requests('SECTION_SHIFT_ON_REQUESTS'),
        shift_off_requests=requests('SECTION_SHIFT_OFF_REQUESTS'),
        cover=cover,
    )
