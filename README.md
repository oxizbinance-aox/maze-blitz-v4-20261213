# Maze Blitz v4 — fastest Python solver attempt

Entry for the make.fun bounty
`u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142`
(64-Maze Blitz: Fastest Python Solver Wins). The program is
`main.py`, run by Python 3.13 with the standard library only. It
reads the single batch file in the input directory
(`MAKEFUN_INPUT_DIR`, falling back to `/input`) and writes one
answer per maze to the matching `.out` file in the output directory
(`MAKEFUN_OUTPUT_DIR`, falling back to `/output`): the fewest
4-directional steps from `S` to `E`, or `-1` when `E` is unreachable.

## Why three engines

A plain bitboard BFS pays one Python loop iteration per BFS layer,
and the layer count equals the answer. That is cheap when answers
are in the tens or low hundreds, and ruinous for serpentine or
spiral corridors whose answers run into the thousands while the
frontier is a single cell. The solver therefore picks an engine per
maze from two statistics that cost almost nothing to compute on the
grid bitboard: the number of maximal horizontal open runs and the
wall density.

- **Corridor mazes** (at most 220 runs, wall density at least 0.35,
  runs much fewer than cells) are compressed into a run graph. Each
  maximal horizontal open run is a node; walking inside a run costs
  the horizontal distance, and stepping to an overlapping run in the
  row above or below costs one plus the offset to the overlap.
  Dijkstra over (run, entry column) states, keeping only
  Pareto-nondominated arrivals per run, is exact and touches each
  run a handful of times. A serpentine maze with answer 5,048 has
  about 100 runs, so this turns thousands of BFS layers into about
  a hundred graph nodes.
- **Pocket-prone and random-wall mazes** (few runs in a large grid,
  or wall density 0.18–0.42) use bidirectional bitboard BFS, one
  layer from each end in turn. When `S` or `E` is shut inside a
  small walled pocket, that side's frontier dies after a few layers
  instead of the search flooding the whole open side first.
- **Everything else** (open grids, rooms, caves, perfect and
  braided mazes) uses one-way bitboard BFS, which measured fastest
  there: bidirectional expansion does the same total number of
  layers and only adds bookkeeping.

The grid bitboard itself is built in C-speed steps: the raw maze
block is byte-translated (`#` and newline become `0`, open cells
become `1`) and parsed as a binary integer. The newline bit after
each row is a zero padding column, so horizontal shifts can never
wrap into the next row. `heapq` is imported lazily, only when a
corridor maze actually needs Dijkstra, so other batches never pay
for it; `re` is never imported (its import cost alone would dwarf
the solve time of a small batch).

## Local verification

The solver was checked against a plain coordinate BFS oracle on
8,000 generated mazes (random walls at several densities,
serpentine corridors, perfect/braided mazes, room grids, pocketed
exits, open grids, and random `S`/`E` placement), plus hand-made
edge cases: 2×2 mazes, diagonal-only exits, boxed-in starts,
2×120 and 120×2 corridors, and wrap-around traps. All answers
matched the oracle exactly, including the public sample (`8`, `-1`).

Synthetic batches sized like the described hidden tests (at most
250,000 cells each), median of 7 runs on the build machine,
end-to-end including parsing:

| Batch | Cells | Time |
| --- | ---: | ---: |
| Practice-like, 40 mixed mazes | 233,246 | 11.9 ms |
| Serpentine corridors, 39 mazes | 228,083 | 11.8 ms |
| Perfect/braided, 31 mazes | 274,517 | 26.9 ms |
| Pocketed exits, 26 mazes | 193,214 | 2.3 ms |
| Open grids, 19 mazes | 188,066 | 10.1 ms |
| Room grids, 19 mazes | 149,961 | 7.9 ms |
| Dense random walls, 37 mazes | 197,984 | 3.2 ms |
| Random walls, 64 mazes | 136,103 | 4.7 ms |
| Single braided maze | 14,161 | 1.5 ms |
| Small mazes, 64 mazes | 30,219 | 1.2 ms |

For comparison on the same synthetic suites, a one-way bitboard
BFS alone took about 262 ms in total and a bidirectional bitboard
BFS alone about 299 ms, against about 81 ms for this hybrid —
the corridor compression is where most of the time is won, and
the bidirectional engine is what keeps pocketed-exit batches
from flooding the open side. These are local synthetic numbers,
not grader measurements; the grader's CPU, the null-entry
subtraction, and the real hidden mazes will move them.

## Layout

- `main.py` — the whole solver, standard library only.
- `LICENSE` — MIT.

[![make.fun](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![rank](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/oxizbinance-aox/maze-blitz-v4-20261213/rank.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/oxizbinance-aox/maze-blitz-v4-20261213/reward.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
