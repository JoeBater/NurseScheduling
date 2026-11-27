import random
from pathlib import Path

import pytest

from instance import parse_instance
from Roster import Roster
from staff_roster import OFF

INSTANCES = sorted((Path(__file__).resolve().parent.parent / 'Instances').glob('*.txt'))
INSTANCE1 = next(p for p in INSTANCES if p.name.lower() == 'instance1.txt')


@pytest.mark.parametrize('path', INSTANCES, ids=lambda p: p.stem)
def test_parse_all_instances(path):
    inst = parse_instance(path)
    shift_ids = {s.id for s in inst.shifts}
    assert inst.horizon > 0 and inst.shifts and inst.staff
    # every reference in the file points at a known shift / staff member / day
    for st in inst.staff:
        assert set(st.max_shifts) <= shift_ids
    for s in inst.shifts:
        assert s.cannot_follow <= shift_ids
    staff_ids = {st.id for st in inst.staff}
    for r in inst.shift_on_requests + inst.shift_off_requests:
        assert r.staff in staff_ids and r.shift in shift_ids and 0 <= r.day < inst.horizon
    # one cover row per (day, shift)
    assert len(inst.cover) == inst.horizon * len(inst.shifts)


def test_instance1_contents():
    inst = parse_instance(INSTANCE1)
    assert inst.horizon == 14
    assert [s.id for s in inst.shifts] == ['D']
    assert inst.shifts[0].length == 480 and inst.shifts[0].cannot_follow == frozenset()
    a = inst.staff[0]
    assert (a.id, a.max_shifts, a.max_total_minutes, a.min_total_minutes) == ('A', {'D': 14}, 4320, 3360)
    assert inst.days_off['A'] == {0}
    assert len(inst.shift_on_requests) == 21 and len(inst.shift_off_requests) == 5
    assert inst.cover[1].requirement == 7


def test_new_roster_is_all_off():
    r = Roster(INSTANCE1)
    assert (r.staff_roster.grid == OFF).all()
    assert all(r.shift_roster.count(d, s) == 0 for d in range(r.n_days) for s in range(r.n_shifts))


def test_assign_keeps_both_rosters_in_sync():
    r = Roster(INSTANCES[-1])
    rng = random.Random(0)
    for _ in range(2000):
        n, d = rng.randrange(r.n_staff), rng.randrange(r.n_days)
        s = rng.choice([OFF, *range(r.n_shifts)])
        r.assign(n, d, s)
        if s != OFF:
            assert n in r.staff_on(d, s)
    assert r.check_consistent()


def test_copy_is_independent():
    r = Roster(INSTANCE1)
    r.assign(0, 3, 0)
    c = r.copy()
    c.unassign(0, 3)
    c.assign(1, 4, 0)
    assert r.shift_of(0, 3) == 0 and r.shift_of(1, 4) == OFF
    assert r.staff_on(4, 0) == set() and c.staff_on(4, 0) == {1}
    assert r.check_consistent() and c.check_consistent()
