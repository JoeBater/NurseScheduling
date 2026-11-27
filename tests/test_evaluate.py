from pathlib import Path

import numpy as np
import pytest

from evaluate import Evaluator
from Roster import Roster
from staff_roster import OFF

INSTANCES = Path(__file__).resolve().parent.parent / 'Instances'

# instance 1: one shift 'D' (480 mins), 8 staff, 14 days. Every staff member has
# MaxShifts D=14, minutes 3360..4320 (7..9 shifts), consecutive shifts 2..5,
# min 2 days off in a row, max 1 weekend. Staff A (index 0) has day 0 off.


@pytest.fixture
def r1():
    return Roster(INSTANCES / 'instance1.txt')


@pytest.fixture
def ev1(r1):
    return Evaluator(r1)


def work(roster, staff, days, shift=0):
    for d in days:
        roster.assign(staff, d, shift)


def staff_hard(ev, roster, n):
    return {k: v for k, v in ev.staff_hard(roster.staff_roster.grid[n], n).items() if v}


def test_empty_roster(r1, ev1):
    e = ev1.evaluate(r1)
    # everyone is 3360 mins (7 shifts) short
    assert e.hard['min_minutes'] == 8 * 7 and e.hard_total == 8 * 7
    assert not e.feasible
    inst = r1.instance
    assert e.soft == {
        'shift_on_requests': sum(r.weight for r in inst.shift_on_requests),
        'shift_off_requests': 0,
        'cover': sum(c.requirement * c.weight_under for c in inst.cover),
    }


def test_feasible_staff_row(r1, ev1):
    # B: Mon-Thu, Sat-Sun off, then Mon-Fri wk2 -> 4 + 5 = 9 shifts (4320 mins), one weekend? none
    work(r1, 1, [0, 1, 2, 3, 7, 8, 9, 10, 11])
    assert staff_hard(ev1, r1, 1) == {}


def test_run_and_minute_violations(r1, ev1):
    # C (day 8 off) works 6 in a row (too many), then a single shift (too few),
    # with a single day off between
    work(r1, 2, [0, 1, 2, 3, 4, 5, 7])
    assert staff_hard(ev1, r1, 2) == {'max_consecutive': 1, 'min_consecutive': 1, 'min_days_off': 1}

    # minutes: two legal 5-runs = 10 shifts = 4800 > 4320 -> 480 over -> 1 unit, nothing else
    for d in range(14):
        r1.unassign(2, d)
    work(r1, 2, [0, 1, 2, 3, 4, 9, 10, 11, 12, 13])
    assert staff_hard(ev1, r1, 2) == {'max_minutes': 1}


def test_boundary_runs_exempt_from_minimums(r1, ev1):
    # single shift on day 0 and on day 13: runs touch the horizon edges -> no min_consecutive
    # the off run between them (days 1-12) is long enough
    work(r1, 1, [0, 13])
    h = staff_hard(ev1, r1, 1)
    assert 'min_consecutive' not in h and 'min_days_off' not in h

    # single day off at the start (day 0) is also exempt
    for d in range(14):
        r1.unassign(1, d)
    work(r1, 1, [1, 2, 3, 4, 5])
    assert 'min_days_off' not in staff_hard(ev1, r1, 1)


def test_weekends_counted_once_per_weekend(r1, ev1):
    work(r1, 1, [5, 6])              # Sat + Sun of week 1 -> 1 weekend, OK
    assert 'max_weekends' not in staff_hard(ev1, r1, 1)
    work(r1, 1, [12])                # Sat of week 2 -> 2 weekends, max 1
    assert staff_hard(ev1, r1, 1)['max_weekends'] == 1


def test_days_off(r1, ev1):
    r1.assign(0, 0, 0)               # A has day 0 off
    assert staff_hard(ev1, r1, 0)['days_off'] == 1


def test_shift_rotation():
    r = Roster(INSTANCES / 'instance13.txt')
    ev = Evaluator(r)
    a5, a1, d1 = r.shift_index['a5'], r.shift_index['a1'], r.shift_index['d1']
    r.assign(0, 3, a5)
    r.assign(0, 4, a1)               # a1 cannot follow a5
    assert ev.staff_hard(r.staff_roster.grid[0], 0)['shift_rotation'] == 1
    r.assign(0, 4, OFF)
    r.assign(0, 5, a1)               # a day off in between is fine
    r.assign(0, 8, d1)
    r.assign(0, 9, d1)               # d1 -> d1 is allowed
    assert ev.staff_hard(r.staff_roster.grid[0], 0)['shift_rotation'] == 0
    r.assign(0, 10, a1)              # but a1 cannot follow d1
    assert ev.staff_hard(r.staff_roster.grid[0], 0)['shift_rotation'] == 1


def test_requests_and_cover(r1, ev1):
    inst = r1.instance
    base = ev1.soft(r1)
    on = inst.shift_on_requests[0]       # A, day 2, D, weight 2
    r1.assign(r1.staff_index[on.staff], on.day, r1.shift_index[on.shift])
    s = ev1.soft(r1)
    assert base['shift_on_requests'] - s['shift_on_requests'] == on.weight
    assert base['cover'] - s['cover'] == 100      # one fewer under-covered on day 2

    off = inst.shift_off_requests[2]     # F, day 8, D, weight 3
    r1.assign(r1.staff_index[off.staff], off.day, r1.shift_index[off.shift])
    assert ev1.soft(r1)['shift_off_requests'] == off.weight

    # overcover: put all 8 staff on day 10 (requirement 2, weight over 1)
    for n in range(8):
        r1.assign(n, 10, 0)
    assert ev1.cover_counts(r1)[10, 0] == 8


def test_matches_brute_force_on_random_rosters():
    """Cross-check vectorised scoring against a direct per-cell recomputation."""
    r = Roster(INSTANCES / 'instance13.txt')
    ev = Evaluator(r)
    rng = np.random.default_rng(1)
    for n in range(r.n_staff):
        for d in range(r.n_days):
            r.assign(n, d, int(rng.integers(-1, r.n_shifts)))
    grid = r.staff_roster.grid
    inst = r.instance
    on = sum(q.weight for q in inst.shift_on_requests
             if grid[r.staff_index[q.staff], q.day] != r.shift_index[q.shift])
    off = sum(q.weight for q in inst.shift_off_requests
              if grid[r.staff_index[q.staff], q.day] == r.shift_index[q.shift])
    cover = 0
    for c in inst.cover:
        x = int(np.count_nonzero(grid[:, c.day] == r.shift_index[c.shift]))
        cover += max(0, c.requirement - x) * c.weight_under + max(0, x - c.requirement) * c.weight_over
    assert ev.soft(r) == {'shift_on_requests': on, 'shift_off_requests': off, 'cover': cover}
