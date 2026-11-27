"""Shift-major view of a roster: for each day and shift, the staff assigned to it."""
from __future__ import annotations


class WardRoster:
    """``slots[day][shift]`` is the set of staff indices working that shift on that day.

    Mirrors a ``StaffRoster`` so cover (and later, conflicting assignments) can
    be checked per shift without scanning every staff member. Days off are not
    stored here: a staff member with no entry on a day is off.
    """

    def __init__(self, n_days: int, n_shifts: int):
        self.n_days = n_days
        self.n_shifts = n_shifts
        self.slots: list[list[set[int]]] = [[set() for _ in range(n_shifts)] for _ in range(n_days)]

    def staff_on(self, day: int, shift: int) -> set[int]:
        return self.slots[day][shift]

    def count(self, day: int, shift: int) -> int:
        return len(self.slots[day][shift])

    def add(self, day: int, shift: int, staff: int) -> None:
        self.slots[day][shift].add(staff)

    def remove(self, day: int, shift: int, staff: int) -> None:
        self.slots[day][shift].discard(staff)

    def copy(self) -> WardRoster:
        other = WardRoster.__new__(WardRoster)
        other.n_days, other.n_shifts = self.n_days, self.n_shifts
        other.slots = [[set(s) for s in day] for day in self.slots]
        return other

    def __str__(self) -> str:
        return str(self.slots)