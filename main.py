"""64-Maze Blitz solver: exact shortest path per maze, built for CPU time.

Three engines, chosen per maze from two cheap bitboard statistics
(horizontal run count and wall density):

* Corridor mazes (few horizontal runs, many walls: serpentine and
  spiral corridors) are compressed into a graph whose nodes are the
  maximal horizontal open runs of each row.  Moving inside a run costs
  the horizontal distance, moving to an overlapping run in the row
  above or below costs one step plus the horizontal offset to the
  overlap.  Dijkstra over (run, entry column) states with a Pareto
  frontier per run gives the exact answer while touching each run a
  handful of times instead of every corridor cell layer by layer.
* Mazes where one end may be shut in a pocket, and random-wall mazes
  near the percolation point, use a bidirectional bitboard BFS that
  expands one layer from each end in turn, so a small enclosed
  component is exhausted quickly instead of flooding the open side.
* Everything else uses a one-way bitboard BFS: the whole grid is one
  Python integer (one bit per cell, the newline after each row is a
  zero padding bit that stops horizontal wrap), and one BFS layer is
  four shifts, three ORs and one AND on that integer.

The grid integer is built without a Python loop over cells: the raw
block is translated byte-wise ('#' and newline become '0', every open
cell becomes '1') and parsed as a binary number, so the first cell of
the block is the most significant bit.
"""

import os

# Byte translation table: wall and newline -> '0', anything else -> '1'.
_TO_BITS = bytes(48 if byte in (35, 10) else 49 for byte in range(256))

# heapq is imported lazily, only when a corridor maze needs Dijkstra,
# so batches without one never pay its import cost.
_HEAP = None


def _solve_runs(rows, cols, block):
    """Exact shortest path via the horizontal-run graph (Dijkstra)."""
    global _HEAP
    if _HEAP is None:
        from heapq import heappush, heappop

        _HEAP = (heappush, heappop)
    heappush, heappop = _HEAP

    width = cols + 1  # row stride in the raw block, newline included
    start_row, start_col = divmod(block.find(83), width)  # 'S'
    goal_row, goal_col = divmod(block.find(69), width)  # 'E'

    # Maximal horizontal open runs, grouped by row.  Splitting a row on
    # '#' yields its runs (and empty pieces where walls sit) in C.
    runs = []  # (left, right) inclusive column span per run
    row_span = []  # (first run index, one past last) per row
    start_run = goal_run = -1
    for row, row_bytes in enumerate(block.split(b"\n")):
        if row >= rows:
            break
        first = len(runs)
        col = 0
        for piece in row_bytes.split(b"#"):
            length = len(piece)
            if length:
                right = col + length - 1
                if row == start_row and col <= start_col <= right:
                    start_run = len(runs)
                if row == goal_row and col <= goal_col <= right:
                    goal_run = len(runs)
                runs.append((col, right))
            col += length + 1
        row_span.append((first, len(runs)))

    if start_run == goal_run:
        # Same run: walking straight along it is a Manhattan lower
        # bound for any path, so it is optimal.
        return abs(start_col - goal_col)

    # Adjacency between runs of neighbouring rows whose column spans
    # overlap; the overlap interval is where a vertical step can land.
    count = len(runs)
    neighbours = [[] for _ in range(count)]
    for row in range(rows - 1):
        i, i_end = row_span[row]
        j, j_end = row_span[row + 1]
        while i < i_end and j < j_end:
            left1, right1 = runs[i]
            left2, right2 = runs[j]
            lo = left1 if left1 > left2 else left2
            hi = right1 if right1 < right2 else right2
            if lo <= hi:
                neighbours[i].append((j, lo, hi))
                neighbours[j].append((i, lo, hi))
            if right1 < right2:
                i += 1
            elif right2 < right1:
                j += 1
            else:
                i += 1
                j += 1

    # Dijkstra over (distance, run, entry column).  A run may be worth
    # entering at several columns: an arrival is kept only when no
    # earlier arrival reaches its column at least as cheaply by
    # walking inside the run (Pareto frontier in `seen`).
    seen = [[] for _ in range(count)]
    queue = [(0, start_run, start_col)]
    while queue:
        dist, run, col = heappop(queue)
        if run == count:  # sentinel: the goal cell itself
            return dist
        dominated = False
        for seen_col, seen_dist in seen[run]:
            if seen_dist + abs(col - seen_col) <= dist:
                dominated = True
                break
        if dominated:
            continue
        seen[run].append((col, dist))
        if run == goal_run:
            heappush(queue, (dist + abs(col - goal_col), count, goal_col))
            continue
        for nxt, lo, hi in neighbours[run]:
            if col < lo:
                heappush(queue, (dist + lo - col + 1, nxt, lo))
            elif col > hi:
                heappush(queue, (dist + col - hi + 1, nxt, hi))
            else:
                heappush(queue, (dist + 1, nxt, col))
    return -1


def _solve_bitboard(rows, cols, block, open_bits, bidirectional):
    """Bitboard BFS; optionally one layer from each end in turn."""
    width = cols + 1
    total = rows * width
    front_a = 1 << (total - 1 - block.find(83))
    front_b = 1 << (total - 1 - block.find(69))
    target = front_b

    if not bidirectional:
        unvisited = open_bits ^ front_a
        front = front_a
        dist = 0
        while front:
            dist += 1
            front = (
                (front << 1) | (front >> 1) | (front << width) | (front >> width)
            ) & unvisited
            if front & target:
                return dist
            unvisited ^= front
        return -1

    visited_a = front_a
    visited_b = front_b
    unvisited = open_bits ^ front_a ^ front_b
    dist_a = dist_b = 0
    while front_a and front_b:
        cand = (front_a << 1) | (front_a >> 1) | (front_a << width) | (front_a >> width)
        dist_a += 1
        if cand & visited_b:
            return dist_a + dist_b
        front_a = cand & unvisited
        unvisited ^= front_a
        visited_a |= front_a
        if not front_a:
            break
        cand = (front_b << 1) | (front_b >> 1) | (front_b << width) | (front_b >> width)
        dist_b += 1
        if cand & visited_a:
            return dist_a + dist_b
        front_b = cand & unvisited
        unvisited ^= front_b
        visited_b |= front_b
    return -1


def solve_maze(rows, cols, block):
    """Pick an engine from run count and wall density, then solve."""
    open_bits = int(block.translate(_TO_BITS), 2)
    cells = rows * cols
    open_cells = open_bits.bit_count()
    if open_cells == cells:
        # No walls at all: the Manhattan distance is attainable.
        width = cols + 1
        start_row, start_col = divmod(block.find(83), width)
        goal_row, goal_col = divmod(block.find(69), width)
        return abs(start_row - goal_row) + abs(start_col - goal_col)
    # A run starts at an open cell whose left neighbour is not open;
    # in bit order the left neighbour is the next higher bit.
    run_count = (open_bits & ~(open_bits >> 1)).bit_count()
    # Wall density comparisons in integers: density >= 0.35 means
    # open_cells <= 0.65 * cells, and so on.
    open_pct = open_cells * 100

    if run_count <= 220 and open_pct <= 65 * cells and run_count * 20 < cells:
        # Long corridors: the run graph has few nodes and the BFS
        # layer count (the answer) would be in the thousands.
        return _solve_runs(rows, cols, block)
    if run_count <= 220 and cells >= 4000:
        # Structured open maze: one end may be pocketed, so search
        # from both ends and let the small side die first.
        bidirectional = True
    elif 58 * cells <= open_pct <= 82 * cells:
        # Random walls (wall density 0.18..0.42): bidirectional wins
        # when a side is enclosed or the frontier collapses, and
        # ties otherwise.
        bidirectional = True
    else:
        bidirectional = False
    return _solve_bitboard(rows, cols, block, open_bits, bidirectional)


def solve_batch(data):
    """Solve one input file's bytes, return the output file's bytes."""
    pos = data.find(b"\n") + 1
    total = int(data[: pos - 1])
    answers = []
    for _ in range(total):
        end = data.find(b"\n", pos)
        rows_b, cols_b = data[pos:end].split()
        rows, cols = int(rows_b), int(cols_b)
        pos = end + 1
        size = rows * (cols + 1)
        answers.append(str(solve_maze(rows, cols, data[pos : pos + size])))
        pos += size
    return ("\n".join(answers) + "\n").encode()


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(input_dir)[0]
    with open(os.path.join(input_dir, name), "rb") as handle:
        data = handle.read()
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    with open(os.path.join(output_dir, out_name), "wb") as handle:
        handle.write(solve_batch(data))


if __name__ == "__main__":
    main()
