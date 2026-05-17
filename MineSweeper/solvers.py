import random
import argparse
from itertools import combinations, product
from collections import defaultdict
from typing import Optional
import time

try:
    import pulp
except ImportError:
    print("Vui lòng cài đặt thư viện pulp bằng lệnh: pip install pulp")
    exit(1)


class Board:
    """Minesweeper board. Manages mine placement and probing."""

    COVERED = -1
    MINE = -2
    FLAGGED = -3

    def __init__(self, rows: int, cols: int, num_mines: int, safe_first: bool = True):
        self.rows = rows
        self.cols = cols
        self.num_mines = num_mines
        self.safe_first = safe_first

        self.visible: list[list[int]] = [[self.COVERED] * cols for _ in range(rows)]
        self._mines: set[tuple[int, int]] = set()
        self._initialized = False
        self.game_over = False
        self.won = False
        self.cells_probed = 0
        self.flags_placed = 0
        self.guesses = 0

    def _initialize(self, first_r: int, first_c: int):
        forbidden = self._neighbors(first_r, first_c) | {(first_r, first_c)}
        candidates = [(r, c) for r in range(self.rows) for c in range(self.cols)
                      if (r, c) not in forbidden]
        self._mines = set(random.sample(candidates, self.num_mines))
        self._initialized = True

    def _neighbors(self, r: int, c: int) -> set[tuple[int, int]]:
        nbrs = set()
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0: continue
                nr, nc = r + dr, c + dc
                if 0 <= nr < self.rows and 0 <= nc < self.cols:
                    nbrs.add((nr, nc))
        return nbrs

    def _label(self, r: int, c: int) -> int:
        return sum(1 for (nr, nc) in self._neighbors(r, c) if (nr, nc) in self._mines)

    def probe(self, r: int, c: int, is_guess: bool = False) -> bool:
        if not self._initialized:
            self._initialize(r, c)
        if self.visible[r][c] != self.COVERED:
            return True
        if is_guess:
            self.guesses += 1
        if (r, c) in self._mines:
            self.visible[r][c] = self.MINE
            self.game_over = True
            return False

        label = self._label(r, c)
        self.visible[r][c] = label
        self.cells_probed += 1

        if label == 0:
            for (nr, nc) in self._neighbors(r, c):
                if self.visible[nr][nc] == self.COVERED:
                    self.probe(nr, nc)
        self._check_win()
        return True

    def flag(self, r: int, c: int):
        if self.visible[r][c] == self.COVERED:
            self.visible[r][c] = self.FLAGGED
            self.flags_placed += 1

    def unflag(self, r: int, c: int):
        if self.visible[r][c] == self.FLAGGED:
            self.visible[r][c] = self.COVERED
            self.flags_placed -= 1

    def _check_win(self):
        covered = sum(1 for r in range(self.rows) for c in range(self.cols)
                      if self.visible[r][c] in (self.COVERED, self.FLAGGED))
        if covered == self.num_mines:
            self.game_over = True
            self.won = True

    def covered_cells(self) -> list[tuple[int, int]]:
        return [(r, c) for r in range(self.rows) for c in range(self.cols) if self.visible[r][c] == self.COVERED]

    def numbered_cells(self) -> list[tuple[int, int]]:
        return [(r, c) for r in range(self.rows) for c in range(self.cols) if 0 < self.visible[r][c] <= 8]

    def effective_label(self, r: int, c: int) -> int:
        flagged = sum(1 for (nr, nc) in self._neighbors(r, c) if self.visible[nr][nc] == self.FLAGGED)
        return self.visible[r][c] - flagged

    def covered_neighbors(self, r: int, c: int) -> list[tuple[int, int]]:
        return [(nr, nc) for (nr, nc) in self._neighbors(r, c) if self.visible[nr][nc] == self.COVERED]

    def display(self):
        ICONS = {self.COVERED: '.', self.FLAGGED: 'F', self.MINE: '*', 0: ' '}
        col_header = '   ' + ''.join(f'{c % 10}' for c in range(self.cols))
        print(col_header)
        print('   ' + '-' * self.cols)
        for r in range(self.rows):
            row_str = f'{r:2}|'
            for c in range(self.cols):
                v = self.visible[r][c]
                row_str += ICONS.get(v, str(v))
            print(row_str)
        print()


class Constraint:
    def __init__(self, variables: frozenset[tuple[int, int]], label: int):
        self.variables = variables
        self.label = label


class MinesweeperSolver:
    def __init__(self, board: Board):
        self.board = board
        self.constraints: list[Constraint] = []

    def solve(self, verbose: bool = False, delay: float = 0.5) -> bool:
        b = self.board
        corners = [(0, 0), (0, b.cols - 1), (b.rows - 1, 0), (b.rows - 1, b.cols - 1)]
        r, c = random.choice(corners)
        b.probe(r, c, is_guess=True)

        while not b.game_over:
            safe, mines = self._single_point_deductions()
            if mines:
                for (r, c) in mines: b.flag(r, c)
            if safe:
                for (r, c) in safe:
                    b.probe(r, c)
                    if b.game_over: break

            if b.game_over: break

            if not safe and not mines:
                safe_csp, mine_csp, probs = self._csp_solve()
                if mine_csp:
                    for (r, c) in mine_csp: b.flag(r, c)
                if safe_csp:
                    for (r, c) in safe_csp:
                        b.probe(r, c)
                        if b.game_over: break

                if b.game_over: break

                if not safe_csp and not mine_csp:
                    guess = self._best_guess(probs)
                    if guess is None: break
                    b.probe(guess[0], guess[1], is_guess=True)

            if verbose:
                b.display()
                time.sleep(delay)

        return b.won

    def _single_point_deductions(self):
        safe, mines = set(), set()
        for (r, c) in self.board.numbered_cells():
            elabel = self.board.effective_label(r, c)
            covered = self.board.covered_neighbors(r, c)
            if elabel == 0:
                safe.update(covered)
            elif elabel == len(covered) and len(covered) > 0:
                mines.update(covered)
        return safe, mines

    def _update_constraints(self):
        self.constraints = []
        for (r, c) in self.board.numbered_cells():
            covered = self.board.covered_neighbors(r, c)
            if covered:
                self.constraints.append(Constraint(frozenset(covered), self.board.effective_label(r, c)))

        changed = True
        while changed:
            changed = False
            new_constraints = []
            for i, ci in enumerate(self.constraints):
                reduced = ci
                for j, cj in enumerate(self.constraints):
                    if i == j: continue
                    if cj.variables < reduced.variables:
                        new_vars = reduced.variables - cj.variables
                        new_label = reduced.label - cj.label
                        if 0 <= new_label <= len(new_vars):
                            new_c = Constraint(frozenset(new_vars), new_label)
                            if new_c.variables != reduced.variables:
                                reduced = new_c
                                changed = True
                new_constraints.append(reduced)
            self.constraints = new_constraints

    def _csp_solve(self):
        self._update_constraints()
        safe, mines = set(), set()
        non_trivial = []
        for c in self.constraints:
            if c.label == 0:
                safe.update(c.variables)
            elif c.label == len(c.variables):
                mines.update(c.variables)
            else:
                non_trivial.append(c)
        self.constraints = non_trivial

        if safe or mines: return list(safe), list(mines), {}

        # Coupled Subsets
        groups = []
        for i, ci in enumerate(self.constraints):
            merged = {i}
            remaining = []
            for g in groups:
                if any(self.constraints[j].variables & ci.variables for j in g):
                    merged |= g
                else:
                    remaining.append(g)
            groups = remaining + [merged]
        subsets = [[self.constraints[i] for i in g] for g in groups]

        mine_counts, total_solutions = defaultdict(int), defaultdict(int)
        for subset in subsets:
            variables = list({v for c in subset for v in c.variables})
            solutions = self._backtrack(variables, subset)
            for sol in solutions:
                for cell, val in zip(variables, sol):
                    if val == 1: mine_counts[cell] += 1
                    total_solutions[cell] += 1

        definite_safe, definite_mines, probs = [], [], {}
        for cell in total_solutions:
            n = total_solutions[cell]
            if n > 0:
                if mine_counts[cell] == 0:
                    definite_safe.append(cell)
                elif mine_counts[cell] == n:
                    definite_mines.append(cell)
                probs[cell] = mine_counts[cell] / n

        return definite_safe, definite_mines, probs

    def _backtrack(self, variables, constraints, idx=0, assignment=None, solutions=None, max_solutions=200):
        if assignment is None: assignment = []
        if solutions is None: solutions = []
        if len(solutions) >= max_solutions: return solutions

        if idx == len(variables):
            if self._is_consistent(variables, assignment, constraints, True):
                solutions.append(list(assignment))
            return solutions

        for val in (0, 1):
            assignment.append(val)
            if self._is_consistent(variables, assignment, constraints, False):
                self._backtrack(variables, constraints, idx + 1, assignment, solutions, max_solutions)
            assignment.pop()
            if len(solutions) >= max_solutions: break
        return solutions

    def _is_consistent(self, variables, assignment, constraints, complete):
        assigned = dict(zip(variables[:len(assignment)], assignment))
        for c in constraints:
            assigned_vars = {v: assigned[v] for v in c.variables if v in assigned}
            u_count = len(c.variables) - len(assigned_vars)
            c_sum = sum(assigned_vars.values())
            if c_sum > c.label: return False
            if c_sum + u_count < c.label: return False
            if complete and c_sum != c.label: return False
        return True

    def _best_guess(self, probs: dict):
        covered = self.board.covered_cells()
        if not covered: return None
        constrained = set(probs.keys())
        unconstrained = [c for c in covered if c not in constrained]

        best_constrained, best_p_safe = None, -1.0
        for cell, p_mine in probs.items():
            if cell in covered and (1 - p_mine) > best_p_safe:
                best_p_safe = 1 - p_mine
                best_constrained = cell

        if best_constrained and best_p_safe >= 0.5:
            return best_constrained
        return random.choice(unconstrained) if unconstrained else random.choice(covered)


# ---------------------------------------------------------------------------
# THUẬT TOÁN 2: ILP Solver (Thuật toán mới - Quy hoạch nguyên tuyến tính)
# ---------------------------------------------------------------------------
class ILPSolver:
    """
    Quy hoạch Nguyên Tuyến tính (Integer Linear Programming).
    Sử dụng PuLP để thiết lập hệ phương trình và tìm Max/Min cho từng biến.
    """

    def __init__(self, board: Board):
        self.board = board

    def solve(self, verbose: bool = False, delay: float = 0.5) -> bool:
        b = self.board
        corners = [(0, 0), (0, b.cols - 1), (b.rows - 1, 0), (b.rows - 1, b.cols - 1)]
        b.probe(random.choice(corners)[0], random.choice(corners)[1], is_guess=True)

        while not b.game_over:
            # 1. Suy luận cơ bản (để tăng tốc độ, không cần đưa vào LP nếu quá dễ)
            safe, mines = self._single_point_deductions()
            if mines:
                for (r, c) in mines: b.flag(r, c)
            if safe:
                for (r, c) in safe:
                    b.probe(r, c)
                    if b.game_over: break

            if b.game_over: break

            if not safe and not mines:
                # 2. Xử lý bằng ILP
                ilp_safe, ilp_mines = self._ilp_solve()

                if ilp_mines:
                    for (r, c) in ilp_mines: b.flag(r, c)
                if ilp_safe:
                    for (r, c) in ilp_safe:
                        b.probe(r, c)
                        if b.game_over: break

                if b.game_over: break

                # 3. Phỏng đoán nếu ILP không thể tìm ra kết quả chắc chắn 100%
                if not ilp_safe and not ilp_mines:
                    guess = self._guess()
                    if guess is None: break
                    b.probe(guess[0], guess[1], is_guess=True)

            if verbose:
                b.display()
                time.sleep(delay)

        return b.won

    def _single_point_deductions(self):
        safe, mines = set(), set()
        for (r, c) in self.board.numbered_cells():
            cov = self.board.covered_neighbors(r, c)
            elab = self.board.effective_label(r, c)
            if elab == 0:
                safe.update(cov)
            elif elab == len(cov) and len(cov) > 0:
                mines.update(cov)
        return safe, mines

    def _ilp_solve(self):
        frontier = set()
        equations = []

        # Trích xuất các ô nằm ở ranh giới (Frontier) để tạo phương trình
        for r, c in self.board.numbered_cells():
            cov = self.board.covered_neighbors(r, c)
            if cov:
                frontier.update(cov)
                equations.append((cov, self.board.effective_label(r, c)))

        if not frontier:
            return [], []

        # Cấu hình PuLP ẩn các log rác
        solver = pulp.PULP_CBC_CMD(msg=False)

        # Khởi tạo các biến nhị phân x_i
        lp_vars = {cell: pulp.LpVariable(f"x_{cell[0]}_{cell[1]}", cat="Binary") for cell in frontier}

        safe_cells = []
        mine_cells = []

        # Kiểm tra Min và Max cho từng biến ở biên
        for cell in frontier:
            var = lp_vars[cell]

            # Tạo problem mới cho mỗi ô để tránh xung đột
            prob = pulp.LpProblem("Minesweeper", pulp.LpMinimize)

            # Thêm các phương trình ràng buộc
            for cov, elab in equations:
                prob += pulp.lpSum([lp_vars[c] for c in cov]) == elab

            # Giải Maximize
            prob.setObjective(var)
            prob.sense = pulp.LpMaximize
            prob.solve(solver)
            max_val = pulp.value(var)

            # Giải Minimize
            prob.sense = pulp.LpMinimize
            prob.solve(solver)
            min_val = pulp.value(var)

            # Nếu Max = Min = 0 -> Chắc chắn an toàn
            if max_val == 0 and min_val == 0:
                safe_cells.append(cell)
                return safe_cells, mine_cells  # Tối ưu: Tìm thấy 1 ô là mở luôn, không cần giải tiếp

            # Nếu Max = Min = 1 -> Chắc chắn có mìn
            elif max_val == 1 and min_val == 1:
                mine_cells.append(cell)
                return safe_cells, mine_cells

        return safe_cells, mine_cells

    def _guess(self):
        # ILP không cho xác suất tốt như CSP, nên fallback về random biên hoặc random toàn bảng
        covered = self.board.covered_cells()
        if not covered: return None
        return random.choice(covered)


# ---------------------------------------------------------------------------
# Benchmark & Comparison
# ---------------------------------------------------------------------------

DIFFICULTIES = {
    'beginner': (9, 9, 10),
    'intermediate': (16, 16, 40),
    'expert': (16, 30, 99),
}


def run_benchmark(solver_class, difficulty: str, num_games: int):
    rows, cols, mines = DIFFICULTIES[difficulty]
    wins = 0
    total_guesses = 0
    start_time = time.time()

    for i in range(num_games):
        board = Board(rows, cols, mines)
        solver = solver_class(board)
        if solver.solve(verbose=False):
            wins += 1
        total_guesses += board.guesses

    duration = time.time() - start_time
    win_pct = 100 * wins / num_games
    avg_guesses = total_guesses / num_games

    return win_pct, avg_guesses, duration


def compare_solvers(num_games: int = 100):
    print(f"\nSO SÁNH THUẬT TOÁN MINESWEEPER ({num_games} games mỗi mức độ)")
    print("=" * 85)
    print(f"{'Mức độ':<15} | {'Thuật toán':<10} | {'Tỷ lệ thắng':<15} | {'Đoán trung bình':<15} | {'Thời gian chạy'}")
    print("-" * 85)

    for diff in ['beginner', 'intermediate', 'expert']:
        # Chạy CSP
        csp_win, csp_guess, csp_time = run_benchmark(MinesweeperSolver, diff, num_games)
        print(
            f"{diff.capitalize():<15} | {'CSP':<10} | {csp_win:>5.1f}% ({int(csp_win * num_games / 100)}/{num_games}) | {csp_guess:<15.2f} | {csp_time:.2f}s")

        # Chạy ILP
        ilp_win, ilp_guess, ilp_time = run_benchmark(ILPSolver, diff, num_games)
        print(
            f"{'':<15} | {'ILP':<10} | {ilp_win:>5.1f}% ({int(ilp_win * num_games / 100)}/{num_games}) | {ilp_guess:<15.2f} | {ilp_time:.2f}s")
        print("-" * 85)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Minesweeper Multi-Solver Compare')
    parser.add_argument('--play', choices=['beginner', 'intermediate', 'expert'], help='Chơi 1 ván với CSP')
    parser.add_argument('--compare', action='store_true', help='Chạy bảng so sánh 2 thuật toán')
    parser.add_argument('--games', type=int, default=100, help='Số game để test (mặc định: 100)')
    args = parser.parse_args()

    if args.play:
        print(f"\n--- ĐANG CHẠY DEMO VỚI THUẬT TOÁN CSP ({args.play}) ---")
        rows, cols, mines = DIFFICULTIES[args.play]
        board = Board(rows, cols, mines)
        solver = MinesweeperSolver(board)
        result = solver.solve(verbose=True, delay=0.2)
        print(f"KẾT QUẢ: {'THẮNG ' if result else 'THUA '} | Số lần đoán: {board.guesses}")
    elif args.compare:
        compare_solvers(args.games)
    else:
        print("Vui lòng truyền cờ --compare để so sánh hoặc --play <mức_độ> để xem demo.")
        print("Ví dụ: python solvers_compare.py --compare --games 50")