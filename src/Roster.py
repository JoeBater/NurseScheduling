"""A roster held in two synchronised representations.

* ``staff_roster`` (StaffRoster): for each staff member and day, the shift they
  work, or OFF. This is the main working representation.
* ``shift_roster`` (WardRoster): for each day and shift, the set of staff
  assigned to it. Used to speed up evaluation (e.g. cover) and, later, to
  prune conflicting assignments.

All changes go through ``assign`` / ``unassign`` so the two never drift apart.
"""
from __future__ import annotations

from pathlib import Path

from instance import Instance, parse_instance
from staff_roster import OFF, StaffRoster
from ward_roster import WardRoster


class Roster:
    def __init__(self, path: str | Path):
        self.instance: Instance = parse_instance(path)
        self.n_days = self.instance.horizon
        self.n_staff = len(self.instance.staff)
        self.n_shifts = len(self.instance.shifts)

        # ID <-> index lookups; the rosters themselves store indices
        self.shift_ids = [s.id for s in self.instance.shifts]
        self.staff_ids = [s.id for s in self.instance.staff]
        self.shift_index = {sid: i for i, sid in enumerate(self.shift_ids)}
        self.staff_index = {sid: i for i, sid in enumerate(self.staff_ids)}

        # both rosters start empty: everyone off every day
        self.staff_roster = StaffRoster(self.n_staff, self.n_days)
        self.shift_roster = WardRoster(self.n_days, self.n_shifts)

    # --- changing the roster -------------------------------------------------

    def assign(self, staff: int, day: int, shift: int) -> None:
        """Put ``staff`` on ``shift`` on ``day`` (pass OFF to give them the day off)."""
        current = self.staff_roster.get(staff, day)
        if current == shift:
            return
        if current != OFF:
            self.shift_roster.remove(day, current, staff)
        if shift != OFF:
            self.shift_roster.add(day, shift, staff)
        self.staff_roster.set(staff, day, shift)

    def unassign(self, staff: int, day: int) -> None:
        self.assign(staff, day, OFF)

    # --- reading the roster --------------------------------------------------

    def shift_of(self, staff: int, day: int) -> int:
        return self.staff_roster.get(staff, day)

    def staff_on(self, day: int, shift: int) -> set[int]:
        return self.shift_roster.staff_on(day, shift)

    def copy(self) -> Roster:
        """Copy the assignments; the parsed instance and lookups are shared, not copied."""
        other = Roster.__new__(Roster)
        other.__dict__.update(self.__dict__)
        other.staff_roster = self.staff_roster.copy()
        other.shift_roster = self.shift_roster.copy()
        return other

    def check_consistent(self) -> bool:
        """True if the two representations describe the same assignments (for testing/debugging)."""
        for day in range(self.n_days):
            for shift in range(self.n_shifts):
                expected = {n for n in range(self.n_staff) if self.staff_roster.get(n, day) == shift}
                if self.shift_roster.staff_on(day, shift) != expected:
                    return False
        return True

    def __str__(self) -> str:
        width = max(len(s) for s in self.shift_ids + ['-'])
        name_w = max(len(s) for s in self.staff_ids)
        lines = []
        for n, sid in enumerate(self.staff_ids):
            cells = (self.shift_ids[s] if s != OFF else '-' for s in self.staff_roster.staff_row(n))
            lines.append(f"{sid:<{name_w}} " + ' '.join(f"{c:>{width}}" for c in cells))
        return '\n'.join(lines)
