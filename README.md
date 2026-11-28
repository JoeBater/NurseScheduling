# Nurse Scheduling: a matheuristic study

This project is the start of a study into **matheuristics** for the Nurse
Rostering Problem: combining **Large Neighbourhood Search (LNS)** with a
**complete solver** (an exact MIP solver, Gurobi).

The idea is to let each method do what it is good at:

- **LNS** moves quickly around the space of rosters: it repeatedly *destroys*
  part of the current roster (e.g. some staff, some days, or a block of
  shifts) and *rebuilds* it.
- **The complete solver** handles the rebuild. With most of the roster fixed,
  the remaining subproblem is small enough to solve to optimality, or close to
  it, quickly.

The questions the study sets out to answer include which neighbourhoods work
best, how large they should be, and how the hybrid compares with LNS or the
solver used alone.

## Status

Early stages. So far:

- `src/instance.py`: parser for the benchmark instance files
- `src/Roster.py`, `src/staff_roster.py`, `src/ward_roster.py`: a roster held
  in two synchronised views (staff × day and day × shift)
- `src/evaluate.py`: scoring of a roster against the hard and soft constraints
- `tests/`: pytest tests for the above

Still to come: the LNS framework, the solver-based repair step, and the
experiments.

## Benchmarks

The instances in `Instances/` are the Nurse Rostering benchmark instances
(1–24) from:

https://www.schedulingbenchmarks.org/nrp/

## Setup

```
python init_project.py
```

This creates a virtual environment in `.venv`, compiles `requirements.in` into
`requirements.txt` and installs the dependencies. Gurobi needs a licence (free academic licences are
available). Run the tests with `pytest`.
