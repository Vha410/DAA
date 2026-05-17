# solvers.py — Nonogram puzzle logic, all three solvers, and benchmark CLI
#
# Web usage : from solvers import solve_heuristic, generate_puzzle, get_hint
# Terminal  : python solvers.py

import random
import sys
import time

sys.setrecursionlimit(200000)

# ────────────────────────────────────────────────────────────────────────────
# SHARED VALIDATION HELPERS
# ────────────────────────────────────────────────────────────────────────────

def line_complete_valid(line, clue):
    """Return True when a fully-filled line exactly matches the clue."""
    if clue == [0]:
        return all(v == 0 for v in line)
    runs, cnt = [], 0
    for v in line:
        if v == 1:
            cnt += 1
        else:
            if cnt > 0:
                runs.append(cnt)
            cnt = 0
    if cnt > 0:
        runs.append(cnt)
    return runs == clue


def line_partial_feasible(line_prefix, clue):
    """
    Return True when the filled prefix of a row/column is still
    consistent with the clue (no contradiction found yet).
    Used by both the branch-and-bound and heuristic solvers.
    """
    if clue == [0]:
        return all(v == 0 for v in line_prefix)

    runs, current_run = [], 0
    for v in line_prefix:
        if v == 1:
            current_run += 1
        else:
            if current_run > 0:
                runs.append(current_run)
                current_run = 0

    for i, r in enumerate(runs):
        if i >= len(clue):
            return False
        if r != clue[i]:
            return False

    if current_run > 0:
        if len(runs) >= len(clue):
            return False
        if current_run > clue[len(runs)]:
            return False

    return True


# ────────────────────────────────────────────────────────────────────────────
# ALGORITHM T1 — PURE BACKTRACKING
# ────────────────────────────────────────────────────────────────────────────

def solve_backtrack(n, rc, cc):
    """
    T1 · Pure backtracking: try every cell value 0/1 left-to-right,
    top-to-bottom.  Validate a row only when its last cell is placed,
    validate a column only when its last cell is placed.
    No pruning — purely exhaustive search.
    """
    grid = [[-1] * n for _ in range(n)]

    def bt(r, c):
        if r == n:
            return True
        nr, nc = (r, c + 1) if c + 1 < n else (r + 1, 0)
        for v in [0, 1]:
            grid[r][c] = v
            row_ok = True if c < n - 1 else line_complete_valid(grid[r], rc[r])
            col_ok = True if r < n - 1 else line_complete_valid(
                [grid[i][c] for i in range(n)], cc[c]
            )
            if row_ok and col_ok and bt(nr, nc):
                return True
        grid[r][c] = -1
        return False

    return grid if bt(0, 0) else None


# ────────────────────────────────────────────────────────────────────────────
# ALGORITHM T2 — BRANCH AND BOUND
# ────────────────────────────────────────────────────────────────────────────

def solve_branch_bound(n, rc, cc):
    """
    T2 · Branch and bound: same left-to-right, top-to-bottom traversal as T1
    but with early feasibility checks after every cell placement.
    - After placing (r, c), verify the partial row prefix grid[r][:c+1].
    - After placing (r, c), verify the partial column prefix up to row r.
    - When a row is complete (c == n-1) verify it fully.
    - When a column is complete (r == n-1) verify it fully.
    Infeasible branches are cut immediately → much faster than T1.
    """
    grid = [[-1] * n for _ in range(n)]

    def bt(r, c):
        if r == n:
            return True
        nr, nc = (r, c + 1) if c + 1 < n else (r + 1, 0)
        for v in [1, 0]:
            grid[r][c] = v

            # Partial feasibility checks (prune early)
            if not line_partial_feasible(grid[r][: c + 1], rc[r]):
                continue
            if not line_partial_feasible(
                [grid[i][c] for i in range(r + 1)], cc[c]
            ):
                continue

            # Full row check when row is complete
            if c == n - 1 and not line_complete_valid(grid[r], rc[r]):
                continue

            # Full column check when column is complete
            if r == n - 1 and not line_complete_valid(
                [grid[i][c] for i in range(n)], cc[c]
            ):
                continue

            if bt(nr, nc):
                return True

        grid[r][c] = -1
        return False

    return grid if bt(0, 0) else None


# ────────────────────────────────────────────────────────────────────────────
# DP LINE HELPER  (used by T3 heuristic)
# ────────────────────────────────────────────────────────────────────────────

def dp_line_helper(clue, n, fixed):
    """
    Enumerate all valid placements of the clue blocks in a line of length n,
    respecting already-fixed cells (fixed[i] ∈ {-1, 0, 1}).
    Return a list of forced values (0/1) or -1 where still ambiguous.
    Return None when no valid placement exists (contradiction).
    """
    if clue == [0]:
        return [0] * n if all(v != 1 for v in fixed) else None

    placements = []

    def place(bi, pos, cur):
        if bi == len(clue):
            tail = [0] * (n - len(cur))
            full = cur + tail
            if all(fixed[i] == -1 or fixed[i] == full[i] for i in range(len(cur), n)):
                placements.append(full)
            return
        min_rem = sum(clue[bi:]) + len(clue) - bi - 1
        for start in range(pos, n - min_rem + 1):
            if any(fixed[i] == 1 for i in range(pos, start)):
                break
            if any(fixed[start + i] == 0 for i in range(clue[bi])):
                continue
            nxt = start + clue[bi]
            if nxt < n and fixed[nxt] == 1:
                continue
            seg = (
                [0] * (start - len(cur))
                + [1] * clue[bi]
                + ([0] if nxt < n else [])
            )
            place(bi + 1, nxt + 1, cur + seg)

    place(0, 0, [])
    if not placements:
        return None

    res = [-1] * n
    for i in range(n):
        vals = {p[i] for p in placements}
        if len(vals) == 1:
            res[i] = vals.pop()
    return res


# ────────────────────────────────────────────────────────────────────────────
# ALGORITHM T3 — HEURISTIC  (constraint propagation + MRV backtracking)
# ────────────────────────────────────────────────────────────────────────────

def solve_heuristic(n, rc, cc):
    """
    T3 · Heuristic solver (strongest):
      1. Iterative constraint propagation — derive forced cells via DP overlap.
      2. MRV cell selection — pick the cell with fewest legal values next.
      3. Backtracking with immediate propagation after each guess.
    """
    grid = [[-1] * n for _ in range(n)]

    def propagate(g):
        changed = True
        while changed:
            changed = False
            for r in range(n):
                res = dp_line_helper(rc[r], n, g[r])
                if res is None:
                    return False
                for c in range(n):
                    if g[r][c] == -1 and res[c] != -1:
                        g[r][c] = res[c]
                        changed = True
            for c in range(n):
                col = [g[r][c] for r in range(n)]
                res = dp_line_helper(cc[c], n, col)
                if res is None:
                    return False
                for r in range(n):
                    if g[r][c] == -1 and res[r] != -1:
                        g[r][c] = res[r]
                        changed = True
        return True

    def get_mrv_cell():
        best_cell, min_options = None, 3
        for r in range(n):
            for c in range(n):
                if grid[r][c] != -1:
                    continue
                opts = 0
                for v in [0, 1]:
                    grid[r][c] = v
                    if line_partial_feasible(grid[r][: c + 1], rc[r]) and \
                       line_partial_feasible([grid[i][c] for i in range(r + 1)], cc[c]):
                        opts += 1
                grid[r][c] = -1
                if opts < min_options:
                    min_options, best_cell = opts, (r, c)
                    if min_options == 1:
                        return best_cell
        return best_cell

    def bt():
        backup = [row[:] for row in grid]
        if not propagate(grid):
            for i in range(n):
                grid[i] = backup[i]
            return False
        cell = get_mrv_cell()
        if cell is None:
            return True
        r, c = cell
        for v in [1, 0]:
            grid[r][c] = v
            if bt():
                return True
            for i in range(n):
                grid[i] = backup[i]
            grid[r][c] = -1
        return False

    return grid if bt() else None


# ────────────────────────────────────────────────────────────────────────────
# PUZZLE GENERATION
# ────────────────────────────────────────────────────────────────────────────

def generate_puzzle(size):
    """
    Generate a random n×n Nonogram puzzle.
    Returns {'rc': row_clues, 'cc': col_clues, 'solution': grid}.
    """
    sol = [
        [1 if random.random() > 0.45 else 0 for _ in range(size)]
        for _ in range(size)
    ]

    def make_clues(lines):
        result = []
        for line in lines:
            runs, cnt = [], 0
            for v in line:
                if v == 1:
                    cnt += 1
                else:
                    if cnt > 0:
                        runs.append(cnt)
                    cnt = 0
            if cnt > 0:
                runs.append(cnt)
            result.append(runs if runs else [0])
        return result

    rc = make_clues(sol)
    cc = make_clues([[sol[r][c] for r in range(size)] for c in range(size)])
    return {"rc": rc, "cc": cc, "solution": sol}


# ────────────────────────────────────────────────────────────────────────────
# HINT HELPER  (used by the web API)
# ────────────────────────────────────────────────────────────────────────────

def get_hint(size, rc, cc, current):
    """
    Solve the puzzle with T3 and return the coordinates + value of the
    first empty cell (-1) that differs from the solution.
    Returns None when every cell is already filled.
    """
    solution = solve_heuristic(size, rc, cc)
    if not solution:
        return None
    for r in range(size):
        for c in range(size):
            if current[r][c] == -1:
                return {"r": r, "c": c, "v": solution[r][c]}
    return None


# ────────────────────────────────────────────────────────────────────────────
# BENCHMARK  (terminal only)
# ────────────────────────────────────────────────────────────────────────────

# Sizes to test and per-size timeout in seconds
BENCHMARK_SIZES   = [5, 6, 7]
TIMEOUT_SECONDS   = 30          # skip an algorithm if it exceeds this
REPEATS_PER_SIZE  = 3           # T1 (pure backtrack) is exponential; keep sizes small           # average over N random puzzles per size


def _run_timed(solver_fn, n, rc, cc, timeout):
    """Run solver_fn and return (elapsed_ms, solved_ok).  None if timeout."""
    start = time.perf_counter()
    result = solver_fn(n, rc, cc)
    elapsed = (time.perf_counter() - start) * 1000
    if elapsed / 1000 > timeout:
        return None, False
    return elapsed, result is not None


def _bar(ms, max_ms, width=30):
    """Simple ASCII bar proportional to ms / max_ms."""
    if max_ms == 0:
        return "·" * width
    filled = int(min(ms / max_ms, 1.0) * width)
    return "█" * filled + "░" * (width - filled)


def run_benchmark():
    algos = [
        ("T1  Backtracking    ", solve_backtrack),
        ("T2  Branch & Bound  ", solve_branch_bound),
        ("T3  Heuristic (MRV) ", solve_heuristic),
    ]

    COL = 22          # label column width
    W   = 34          # bar width

    sep  = "─" * (COL + W + 28)
    sep2 = "═" * (COL + W + 28)

    print()
    print("╔" + "═" * (len(sep) - 0) + "╗")
    print("║{:^{w}}║".format("NONOGRAM ALGORITHM BENCHMARK", w=len(sep)))
    print("╚" + "═" * (len(sep) - 0) + "╝")
    print(f"  Sizes: {BENCHMARK_SIZES}   |   Repeats per size: {REPEATS_PER_SIZE}"
          f"   |   Timeout: {TIMEOUT_SECONDS}s")
    print()

    # Collect all results first so we can compute max per row
    # results[size][algo_idx] = list of ms values (or None for timeout/skip)
    all_results = {}

    for size in BENCHMARK_SIZES:
        all_results[size] = {i: [] for i in range(len(algos))}
        skipped = set()           # algorithms that timed out for this size

        for rep in range(REPEATS_PER_SIZE):
            puzzle = generate_puzzle(size)
            rc, cc = puzzle["rc"], puzzle["cc"]

            for idx, (label, fn) in enumerate(algos):
                if idx in skipped:
                    all_results[size][idx].append(None)
                    continue
                ms, ok = _run_timed(fn, size, rc, cc, TIMEOUT_SECONDS)
                if ms is None or ms / 1000 > TIMEOUT_SECONDS:
                    skipped.add(idx)
                    all_results[size][idx].append(None)
                else:
                    all_results[size][idx].append(ms)

    # ── Print table ──────────────────────────────────────────────────────────
    for size in BENCHMARK_SIZES:
        print(sep2)
        print(f"  Grid size : {size} × {size}")
        print(sep)
        print(f"  {'Algorithm':<{COL}}  {'Time (avg ms)':>13}  {'Bar (relative)':>{W}}")
        print(sep)

        # Compute averages
        avgs = []
        for idx in range(len(algos)):
            vals = [v for v in all_results[size][idx] if v is not None]
            avgs.append(sum(vals) / len(vals) if vals else None)

        valid_avgs = [v for v in avgs if v is not None]
        max_avg    = max(valid_avgs) if valid_avgs else 1.0

        for idx, (label, _) in enumerate(algos):
            avg = avgs[idx]
            if avg is None:
                bar_str  = "·" * W
                time_str = "TIMEOUT / SKIP"
                print(f"  {label:<{COL}}  {time_str:>13}  {bar_str}")
            else:
                bar_str  = _bar(avg, max_avg, W)
                time_str = f"{avg:>10.2f} ms"
                print(f"  {label:<{COL}}  {time_str}  {bar_str}")

        print(sep)

        # Winner line
        ranked = [(avgs[i], i) for i in range(len(algos)) if avgs[i] is not None]
        if ranked:
            ranked.sort()
            best_ms, best_idx = ranked[0]
            worst_ms = ranked[-1][0]
            speedup  = worst_ms / best_ms if best_ms > 0 else float("inf")
            winner   = algos[best_idx][0].strip()
            print(f"  ✓ Fastest: {winner}   |   Speedup vs slowest: {speedup:.1f}×")
        print()

    print(sep2)
    print("  BENCHMARK COMPLETE")
    print(sep2)
    print()


# ────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    run_benchmark()