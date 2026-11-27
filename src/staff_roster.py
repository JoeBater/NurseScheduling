"""Staff-major view of a roster: for each staff member and day, the shift worked (or off)."""
from __future__ import annotations

import numpy as np

OFF = -1  # shift index used for a day off


class StaffRoster:
    """``grid[staff, day]`` holds a shift index, or ``OFF``.

    This is the main working representation. Shifts and staff are referred to
    by their index in the instance's ``shifts`` / ``staff`` lists.
    """

    def __init__(self, n_staff: int, n_days: int):
        self.n_staff = n_staff
        self.n_days = n_days
        self.grid = np.full((n_staff, n_days), OFF, dtype=np.int16)

    def get(self, staff: int, day: int) -> int:
        return int(self.grid[staff, day])

    def set(self, staff: int, day: int, shift: int) -> None:
        self.grid[staff, day] = shift

    def staff_row(self, staff: int) -> np.ndarray:
        """The shift index for each day of the horizon for one staff member (a view, not a copy)."""
        return self.grid[staff]

    def copy(self) -> StaffRoster:
        other = StaffRoster.__new__(StaffRoster)
        other.n_staff, other.n_days = self.n_staff, self.n_days
        other.grid = self.grid.copy()
        return other

    def __str__(self) -> str:
        return str(self.grid)