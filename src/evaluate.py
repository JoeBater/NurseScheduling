"""Score a Roster against the benchmark's hard and soft constraints.

Definitions follow https://www.schedulingbenchmarks.org/nrp/instances1_24.html:

Hard constraints (a feasible roster violates none of them):
  days_off         no shift on a pre-assigned day off
  max_shifts       at most MaxShifts[s] shifts of each type s
  max_minutes      total minutes worked <= MaxTotalMinutes
  min_minutes      total minutes worked >= MinTotalMinutes
  shift_rotation   a shift may not be followed next day by one in its cannot-follow list
  max_consecutive  at most MaxConsecutiveShifts worked days in a row
  min_consecutive  at least MinConsecutiveShifts worked days in a row
  min_days_off     at least MinConsecutiveDaysOff days off in a row
  max_weekends     at most MaxWeekends weekends worked (a shift on Sat or Sun)

Horizon boundaries: the days before and after the horizon count as days off for
shift rotation and max consecutive shifts, while runs (of shifts or of days off)
touching either end of the horizon are exempt from the minimum-length rules.

Soft constraints, which make up the benchmark's objective (the ``penalty``):
  shift_on_requests   weight, if the requested shift is not worked
  shift_off_requests  weight, if the shift asked off is worked
  cover               (requirement - x) * weight_under, or (x - requirement) * weight_over

Hard violations are counted in units (one shift / day / weekend; for the
minutes limits, one unit = the shortest shift length, rounded up), so a search
can be guided by ``cost = penalty + hard_weight * total hard violations``.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from Roster import Roster
from staff_roster import OFF

HARD_CONSTRAINTS = ('days_off', 'max_shifts', 'max_minutes', 'min_minutes', 'shift_rotation',
                    'max_consecutive', 'min_consecutive', 'min_days_off', 'max_weekends')


@dataclass
class Evaluation:
    hard: dict[str, int]   # constraint -> violation units
    soft: dict[str, int]   # soft constraint -> penalty

    @property
    def feasible(self) -> bool:
        return not any(self.hard.values())

    @property
    def hard_total(self) -> int:
        return sum(self.hard.values())

    @property
    def penalty(self) -> int:
        """The benchmark objective (soft constraints only; meaningful when feasible)."""
        return sum(self.soft.values())

    def cost(self, hard_weight: int = 1000) -> int:
        """Single number to minimise during search."""
        return self.penalty + hard_weight * self.hard_total


class Evaluator:
    """Precomputes the instance data as arrays once, then scores any Roster built from that instance."""

    def __init__(self, roster: Roster):
        inst = roster.instance
        si, ni = roster.shift_index, roster.staff_index
        S, N, D = roster.n_shifts, roster.n_staff, roster.n_days
        self.n_shifts, self.n_staff, self.n_days = S, N, D

        self.shift_length = np.array([s.length for s in inst.shifts], dtype=np.int64)
        self.shortest_shift = int(self.shift_length.min())

        # cannot_follow[a, b]: shift b may not be worked the day after shift a
        self.cannot_follow = np.zeros((S, S), dtype=bool)
        for a, shift in enumerate(inst.shifts):
            for b in shift.cannot_follow:
                self.cannot_follow[a, si[b]] = True

        self.max_shifts = np.zeros((N, S), dtype=np.int64)   # missing from file -> 0 allowed
        for n, st in enumerate(inst.staff):
            for sid, limit in st.max_shifts.items():
                self.max_shifts[n, si[sid]] = limit
        self.max_minutes = np.array([st.max_total_minutes for st in inst.staff])
        self.min_minutes = np.array([st.min_total_minutes for st in inst.staff])
        self.max_consecutive = np.array([st.max_consecutive_shifts for st in inst.staff])
        self.min_consecutive = np.array([st.min_consecutive_shifts for st in inst.staff])
        self.min_days_off = np.array([st.min_consecutive_days_off for st in inst.staff])
        self.max_weekends = np.array([st.max_weekends for st in inst.staff])

        self.days_off = np.zeros((N, D), dtype=bool)
        for sid, days in inst.days_off.items():
            for d in days:
                self.days_off[ni[sid], d] = True

        # weekends: (Sat, Sun) day indexes; day 0 is a Monday
        self.weekends = [(d, d + 1) for d in range(5, D, 7)]

        def requests(reqs):
            return (np.array([ni[r.staff] for r in reqs], dtype=np.int64),
                    np.array([r.day for r in reqs], dtype=np.int64),
                    np.array([si[r.shift] for r in reqs], dtype=np.int64),
                    np.array([r.weight for r in reqs], dtype=np.int64))
        self.on_requests = requests(inst.shift_on_requests)
        self.off_requests = requests(inst.shift_off_requests)

        self.cover_req = np.zeros((D, S), dtype=np.int64)
        self.cover_under = np.zeros((D, S), dtype=np.int64)
        self.cover_over = np.zeros((D, S), dtype=np.int64)
        for c in inst.cover:
            s = si[c.shift]
            self.cover_req[c.day, s] = c.requirement
            self.cover_under[c.day, s] = c.weight_under
            self.cover_over[c.day, s] = c.weight_over

    # --- hard constraints ----------------------------------------------------

    def staff_hard(self, row: np.ndarray, n: int) -> dict[str, int]:
        """Hard-constraint violations for staff member ``n`` with daily shifts ``row``."""
        D = self.n_days
        working = row != OFF
        worked = row[working]
        v = dict.fromkeys(HARD_CONSTRAINTS, 0)

        v['days_off'] = int(np.count_nonzero(working & self.days_off[n]))

        counts = np.bincount(worked, minlength=self.n_shifts)
        v['max_shifts'] = int(np.maximum(counts - self.max_shifts[n], 0).sum())

        minutes = int(self.shift_length[worked].sum())
        if minutes > self.max_minutes[n]:
            v['max_minutes'] = -(-(minutes - int(self.max_minutes[n])) // self.shortest_shift)
        elif minutes < self.min_minutes[n]:
            v['min_minutes'] = -(-(int(self.min_minutes[n]) - minutes) // self.shortest_shift)

        both = working[:-1] & working[1:]
        if both.any():
            d = np.nonzero(both)[0]
            v['shift_rotation'] = int(np.count_nonzero(self.cannot_follow[row[d], row[d + 1]]))

        # runs of working days / days off
        max_c, min_c, min_off = self.max_consecutive[n], self.min_consecutive[n], self.min_days_off[n]
        start = 0
        while start < D:
            end = start
            while end + 1 < D and working[end + 1] == working[start]:
                end += 1
            length = end - start + 1
            interior = start > 0 and end < D - 1
            if working[start]:
                if length > max_c:
                    v['max_consecutive'] += int(length - max_c)
                if interior and length < min_c:
                    v['min_consecutive'] += int(min_c - length)
            elif interior and length < min_off:
                v['min_days_off'] += int(min_off - length)
            start = end + 1

        weekends_worked = sum(1 for sat, sun in self.weekends
                              if working[sat] or (sun < D and working[sun]))
        v['max_weekends'] = max(0, weekends_worked - int(self.max_weekends[n]))
        return v

    def hard(self, roster: Roster) -> dict[str, int]:
        total = dict.fromkeys(HARD_CONSTRAINTS, 0)
        grid = roster.staff_roster.grid
        for n in range(self.n_staff):
            for k, x in self.staff_hard(grid[n], n).items():
                total[k] += x
        return total

    # --- soft constraints ----------------------------------------------------

    def cover_counts(self, roster: Roster) -> np.ndarray:
        """Number of staff on each (day, shift), read from the shift roster."""
        sr = roster.shift_roster
        return np.array([[sr.count(d, s) for s in range(self.n_shifts)] for d in range(self.n_days)],
                        dtype=np.int64)

    def soft(self, roster: Roster) -> dict[str, int]:
        grid = roster.staff_roster.grid
        st, dy, sh, w = self.on_requests
        on = int(w[grid[st, dy] != sh].sum())
        st, dy, sh, w = self.off_requests
        off = int(w[grid[st, dy] == sh].sum())

        x = self.cover_counts(roster)
        under = np.maximum(self.cover_req - x, 0) * self.cover_under
        over = np.maximum(x - self.cover_req, 0) * self.cover_over
        return {'shift_on_requests': on, 'shift_off_requests': off, 'cover': int(under.sum() + over.sum())}

    def evaluate(self, roster: Roster) -> Evaluation:
        return Evaluation(hard=self.hard(roster), soft=self.soft(roster))
