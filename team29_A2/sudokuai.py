import math
import random

from competitive_sudoku.sudoku import GameState, Move
import competitive_sudoku.sudokuai

POINTS = (0, 1, 3, 7)
PASS = -1


class Geometry:

    def __init__(self, m: int, n: int):
        N = m * n
        self.N = N
        self.units = [[] for _ in range(3 * N)]
        self.cell_units = []
        for i in range(N * N):
            r, c = divmod(i, N)
            ids = (r, N + c, 2 * N + (r // m) * m + c // n)
            self.cell_units.append(ids)
            for u in ids:
                self.units[u].append(i)
        self.unit_mask = [sum(1 << i for i in unit) for unit in self.units]
        self.neigh = []
        for i in range(N * N):
            r, c = divmod(i, N)
            self.neigh.append(sum(
                1 << (a * N + b)
                for a in range(max(0, r - 1), min(N, r + 2))
                for b in range(max(0, c - 1), min(N, c + 2))
                if (a, b) != (r, c)))


class OutOfNodes(Exception):
    pass


def candidate_masks(geo, board, taboo):
    used = [0] * len(geo.units)
    for i, v in enumerate(board):
        if v:
            for u in geo.cell_units[i]:
                used[u] |= 1 << (v - 1)
    full = (1 << geo.N) - 1
    cand = {}
    for i, v in enumerate(board):
        if not v:
            a, b, c = geo.cell_units[i]
            cand[i] = full & ~(used[a] | used[b] | used[c]) & ~taboo.get(i, 0)
    return cand, used


def solve(geo, board, taboo, budget):
    board = list(board)
    nodes = [budget]
    full = (1 << geo.N) - 1

    def dfs():
        nodes[0] -= 1
        if nodes[0] < 0:
            raise OutOfNodes
        cand, used = candidate_masks(geo, board, taboo)
        if not cand:
            return True
        cell, best = None, geo.N + 1
        for i, mask in cand.items():
            k = bin(mask).count("1")
            if k < best:
                cell, best = i, k
                if k <= 1:
                    break
        if best == 0:
            return False
        options = None
        if best > 1:  # look for hidden singles / impossible values
            for u, unit in enumerate(geo.units):
                once = twice = 0
                for i in unit:
                    mask = cand.get(i, 0)
                    twice |= once & mask
                    once |= mask
                if full & ~used[u] & ~once:
                    return False
                single = once & ~twice
                if single:
                    bit = single & -single
                    cell = next(i for i in unit if cand.get(i, 0) & bit)
                    options = [bit.bit_length()]
                    break
        if options is None:
            options = [v + 1 for v in range(geo.N) if cand[cell] >> v & 1]
            random.shuffle(options)
        for v in options:
            board[cell] = v
            if dfs():
                return True
            board[cell] = 0
        return False

    try:
        return board if dfs() else False
    except OutOfNodes:
        return None


class SmallGame:
    def __init__(self, m, n):
        N = self.N = m * n
        self.units = []
        for r in range(N):
            self.units.append([r * N + c for c in range(N)])
        for c in range(N):
            self.units.append([r * N + c for r in range(N)])
        for br in range(0, N, m):
            for bc in range(0, N, n):
                self.units.append([(br + a) * N + bc + b for a in range(m) for b in range(n)])
        self.cell_units = [[u for u, unit in enumerate(self.units) if i in unit] for i in range(N * N)]
        self.peers = [sorted({j for u in self.cell_units[i] for j in self.units[u]} - {i}) for i in range(N * N)]
        self.unit_mask = [sum(1 << i for i in u) for u in self.units]
        self.solutions = []
        grid = [0] * (N * N)
        def fill(i):
            if i == N * N:
                self.solutions.append(tuple(grid))
                return
            for v in range(1, N + 1):
                if all(grid[j] != v for j in self.peers[i]):
                    grid[i] = v
                    fill(i + 1)
                    grid[i] = 0
        fill(0)
        self.with_value = [[0] * (N + 1) for _ in range(N * N)]
        for k, sol in enumerate(self.solutions):
            for i, v in enumerate(sol):
                self.with_value[i][v] |= 1 << k
        self.neigh = [sum(1 << (a * N + b) for a in range(max(0, i // N - 1), min(N, i // N + 2))
                          for b in range(max(0, i % N - 1), min(N, i % N + 2)) if a * N + b != i)
                      for i in range(N * N)]
        self.table = {}
        self.territory = False
        # the symmetries of the 4x4 grid: swap rows/columns within and between bands, transpose
        lines = []
        for bands in ((0, 1), (1, 0)):
            for a in ((0, 1), (1, 0)):
                for b in ((0, 1), (1, 0)):
                    lines.append([2 * bands[0] + k for k in a] + [2 * bands[1] + k for k in b])
        self.perms = []
        for rows in lines:
            for cols in lines:
                p = [rows[i // 4] * 4 + cols[i % 4] for i in range(16)]
                self.perms.append(p)
                self.perms.append([(x % 4) * 4 + x // 4 for x in p])
        # perm[new cell] = old cell; byte tables map an old filled mask to the new one
        self.low, self.high = [], []
        for p in self.perms:
            inv = [0] * 16
            for new, old in enumerate(p):
                inv[old] = new
            self.low.append([sum(1 << inv[i] for i in range(8) if x >> i & 1) for x in range(256)])
            self.high.append([sum(1 << inv[i + 8] for i in range(8) if x >> i & 1) for x in range(256)])
        self.masks = {}

    def canonical(self, filled, S):
        entry = self.masks.get(filled)
        if entry is None:
            a, b = filled & 255, filled >> 8
            images = [lo[a] | hi[b] for lo, hi in zip(self.low, self.high)]
            best = min(images)
            cells = [i for i in range(16) if best >> i & 1]
            entry = self.masks[filled] = (best, [[self.perms[k][i] for i in cells]
                                                 for k, x in enumerate(images) if x == best])
        sol = self.solutions[(S & -S).bit_length() - 1]
        key = None
        for order in entry[1]:
            names, code, top = [0, 0, 0, 0, 0], 0, 0
            for i in order:
                v = sol[i]
                if not names[v]:
                    top += 1
                    names[v] = top
                code = code * 5 + names[v]
            if key is None or code < key:
                key = code
        return entry[0], key

    def expand(self, filled, S, mine):
        N = self.N
        sol = self.solutions[(S & -S).bit_length() - 1]
        used = []
        need = []
        for unit, mask in zip(self.units, self.unit_mask):
            u = 0
            x = filled & mask
            left = N - bin(x).count("1")
            while x:
                b = x & -x
                x ^= b
                u |= 1 << sol[b.bit_length() - 1]
            used.append(u)
            need.append(left)
        moves, wrong = [], []
        x = mine
        while x:
            bit = x & -x
            x ^= bit
            i = bit.bit_length() - 1
            a, b, c = self.cell_units[i]
            taken = used[a] | used[b] | used[c]
            gain = POINTS[(need[a] == 1) + (need[b] == 1) + (need[c] == 1)]
            gives = not gain and (need[a] == 2 or need[b] == 2 or need[c] == 2)
            seen = set()
            for v in range(1, N + 1):
                if not taken >> v & 1:
                    t = S & self.with_value[i][v]
                    if not t:
                        wrong.append((i, v))
                    elif t not in seen:
                        seen.add(t)
                        moves.append((gain, gives, i, v, t))
        moves.sort(key=lambda mv: (-mv[0], mv[1]))
        return moves, wrong

    def search(self, filled, S, mine, other, used, alpha, beta):
        # used = bitmask over (cell * 4 + value - 1) of the rejected moves so far
        """Future score difference for the player to move."""
        free_mine = mine & ~filled
        if not free_mine:
            if not other & ~filled:
                return 0
            return -self.search(filled, S, other, mine, used, -beta, -alpha)
        if not self.territory and bin(filled).count("1") <= 12:
            key = self.canonical(filled, S) + (self.active(filled, S, used),)
        else:
            key = (filled, S, mine, other, used)
        low, high = self.table.get(key, (-99, 99))
        if low >= beta or low == high:
            return low
        if high <= alpha:
            return high
        a0, b0 = max(alpha, low), min(beta, high)
        a, best = a0, -99
        moves, wrong = self.expand(filled, S, free_mine)
        spare = next((bit for bit in (1 << (i * 4 + v - 1) for i, v in wrong) if not used & bit), 0)
        can_pass = bool(spare)
        k = 0
        while k <= len(moves):
            if can_pass and (k == len(moves) or (not moves[k][0] and moves[k][1])):
                val = -self.search(filled, S, other, mine, used | spare, -b0, -a)
                can_pass = False
            elif k < len(moves):
                gain, _, i, v, t = moves[k]
                k += 1
                grown = mine
                if self.territory:
                    grown = mine | self.neigh[i]
                val = gain - self.search(filled | 1 << i, t, other, grown, used, gain - b0, gain - a)
            else:
                break
            if val > best:
                best = val
                if val > a:
                    a = val
                    if a >= b0:
                        break
        if best <= a0:
            self.table[key] = (low, best)
        elif best >= b0:
            self.table[key] = (best, high)
        else:
            self.table[key] = (best, best)
        return best

    def active(self, filled, S, used):
        """Number of rejected moves that would still be playable under the basic rules."""
        sol = self.solutions[(S & -S).bit_length() - 1]
        count = 0
        while used:
            bit = used & -used
            used ^= bit
            i, v = divmod(bit.bit_length() - 1, 4)
            if not filled >> i & 1 and all(not filled >> j & 1 or sol[j] != v + 1 for j in self.peers[i]):
                count += 1
        return count

    def legal_replies(self, filled, S, free):
        """All moves an opponent may try: (gain, cell, value, new S or 0 if rejected)."""
        if not free:
            return []
        moves, wrong = self.expand(filled, S, free)
        replies = [(gain, i, v, t) for gain, _, i, v, t in moves]
        return replies + [(replies_gain(self, filled, i), i, v, 0) for i, v in wrong]

    def best_move(self, filled, S, mine, other, taboo, diff):
        """Return (cell, value). taboo = set of (cell, value) already rejected."""
        moves, wrong = self.expand(filled, S, mine & ~filled)
        wrong = [mv for mv in wrong if mv not in taboo]
        used = sum(1 << (i * 4 + v - 1) for i, v in taboo)
        options = [(gain, i, v, t) for gain, _, i, v, t in moves]
        if wrong:
            i, v = wrong[0]
            options.append((0, i, v, 0))  # deliberately rejected move: a pass

        def value(option, alpha, beta):
            gain, i, v, t = option
            if not t:
                return -self.search(filled, S, other, mine, used | 1 << (i * 4 + v - 1), -beta, -alpha)
            grown = mine | self.neigh[i] if self.territory else mine
            return gain - self.search(filled | 1 << i, t, other, grown, used, gain - beta, gain - alpha)

        for target in (1 - diff, -diff):  # first look for a win, then for a draw
            for option in options:
                if value(option, target - 1, target) >= target:
                    return option[1], option[2]

        # No forced result: maximise the share of natural replies that are mistakes.
        def trap(option):
            gain, i, v, t = option
            f, s = (filled | 1 << i, t) if t else (filled, S)
            u = used if t else used | 1 << (i * 4 + v - 1)
            replies = self.legal_replies(f, s, other & ~f)
            if not replies:
                return (0.0, gain, random.random())
            top = max(r[0] for r in replies)
            natural = [r for r in replies if r[0] == top]
            good = 0
            for gain2, j, w, t2 in natural:
                if t2:
                    after = gain - gain2 + self.search(f | 1 << j, t2, mine, other, u,
                                                       -diff - gain + gain2, -diff - gain + gain2 + 1)
                else:
                    after = gain + self.search(f, s, mine, other, u | 1 << (j * 4 + w - 1),
                                               -diff - gain, -diff - gain + 1)
                good += diff + after > 0
            return (good / len(natural), gain - top, random.random())

        best = max(options, key=trap)
        return best[1], best[2]


def replies_gain(game, filled, cell):
    """Points an opponent believes it gets by filling this cell."""
    done = sum(bin(game.unit_mask[u] & ~filled).count("1") == 1 for u in game.cell_units[cell])
    return POINTS[done]


class State:
    """Occupancy-only game state. reach[p] = cells player p may ever play."""
    __slots__ = ("geo", "filled", "reach", "cnt", "p", "diff", "passes", "classic")

    def clone(self):
        s = State()
        s.geo, s.classic = self.geo, self.classic
        s.filled, s.p, s.diff, s.passes = self.filled, self.p, self.diff, self.passes
        s.reach, s.cnt = self.reach[:], self.cnt[:]
        return s

    def avail(self, p):
        return self.reach[p] & ~self.filled

    def points(self, cell):
        cnt = self.cnt
        a, b, c = self.geo.cell_units[cell]
        return POINTS[(cnt[a] == 1) + (cnt[b] == 1) + (cnt[c] == 1)]

    def is_safe(self, cell):
        """False if filling cell leaves a region the opponent can finish at once."""
        opp = self.avail(1 - self.p)
        for u in self.geo.cell_units[cell]:
            if self.cnt[u] == 2:
                last = self.geo.unit_mask[u] & ~self.filled & ~(1 << cell)
                if last & opp:
                    return False
        return True

    def play(self, cell):
        if cell == PASS:
            self.passes -= 1
        else:
            gain = self.points(cell)
            self.diff += gain if self.p == 0 else -gain
            self.filled |= 1 << cell
            for u in self.geo.cell_units[cell]:
                self.cnt[u] -= 1
            if not self.classic:
                self.reach[self.p] |= self.geo.neigh[cell]
        self.p = 1 - self.p
        if not self.avail(self.p):  # forced skip
            self.p = 1 - self.p

    def over(self):
        return not (self.avail(0) | self.avail(1))

    def moves(self):
        """Candidate moves: scoring and safe ones; if none, everything plus a pass."""
        good, rest = [], []
        x = self.avail(self.p)
        while x:
            bit = x & -x
            x ^= bit
            cell = bit.bit_length() - 1
            (good if self.points(cell) or self.is_safe(cell) else rest).append(cell)
        if good:
            return good
        if self.passes > 0 and rest:
            rest.append(PASS)
        return rest


def playout(s):
    """Semi-greedy random playout (modifies s). Returns final score diff for player 0."""
    cells = [i for i in range(s.geo.N * s.geo.N) if not s.filled >> i & 1]
    units, masks = range(len(s.cnt)), s.geo.unit_mask
    while True:
        avail = s.avail(s.p)
        if not avail:
            s.p = 1 - s.p
            avail = s.avail(s.p)
            if not avail:
                return s.diff
        best, best_pts = None, 0
        for u in units:  # take the biggest immediate score
            if s.cnt[u] == 1:
                last = masks[u] & ~s.filled
                if last & avail:
                    cell = last.bit_length() - 1
                    pts = s.points(cell)
                    if pts > best_pts:
                        best, best_pts = cell, pts
        if best is None:  # otherwise a random move that gives nothing away
            fallback = None
            for _ in range(8):
                cell = cells[int(random.random() * len(cells))]
                if avail >> cell & 1:
                    fallback = cell
                    if s.is_safe(cell):
                        break
            best = fallback if fallback is not None else (avail & -avail).bit_length() - 1
        cells.remove(best)
        s.play(best)


def reward(diff):
    """Mostly win/loss, with a little weight on the margin. Player 0's view."""
    return 0.7 * ((diff > 0) - (diff < 0)) + 0.3 * math.tanh(diff / 7.0)


class Node:
    __slots__ = ("move", "mover", "children", "untried", "visits", "value")

    def __init__(self, move=None, mover=0):
        self.move, self.mover = move, mover
        self.children, self.untried = [], None
        self.visits, self.value = 0, 0.0


def mcts_iteration(root, root_state, c):
    s, node, path = root_state.clone(), root, [root]
    while True:
        if node.untried is None:
            node.untried = [] if s.over() else s.moves()
            random.shuffle(node.untried)
            node.untried.sort(key=lambda mv: s.points(mv) if mv != PASS else 0)
        if node.untried:  # expansion (pop() takes scoring moves first)
            mv = node.untried.pop()
            child = Node(mv, s.p)
            s.play(mv)
            node.children.append(child)
            path.append(child)
            break
        if not node.children:
            break
        log_n = math.log(node.visits)  # selection
        node = max(node.children, key=lambda ch: ch.value / ch.visits
                   + c * math.sqrt(log_n / ch.visits))
        s.play(node.move)
        path.append(node)
    r = reward(playout(s))
    for nd in path:  # backpropagation, from the mover's point of view
        nd.visits += 1
        nd.value += r if nd.mover == 0 else -r


def solve_endgame(state):
    """Exact alpha-beta search. Returns the best move."""
    table = {}

    def search(s, alpha, beta):
        """Future score difference for the player to move."""
        if s.over():
            return 0
        key = (s.filled, s.reach[0], s.reach[1], s.p, s.passes)
        low, high = table.get(key, (-999, 999))
        if low >= beta or low == high:
            return low
        if high <= alpha:
            return high
        alpha0, beta0 = max(alpha, low), min(beta, high)
        a, best = alpha0, -999
        for mv in ordered(s):
            val = child_value(s, mv, a, beta0)
            best = max(best, val)
            a = max(a, val)
            if a >= beta0:
                break
        if best <= alpha0:
            table[key] = (low, best)
        elif best >= beta0:
            table[key] = (best, high)
        else:
            table[key] = (best, best)
        return best

    def child_value(s, mv, alpha, beta):
        t = s.clone()
        t.play(mv)
        gain = (t.diff - s.diff) * (1 if s.p == 0 else -1)
        if t.p == s.p:  # opponent was skipped
            return gain + search(t, alpha - gain, beta - gain)
        return gain - search(t, gain - beta, gain - alpha)

    def ordered(s):
        x, moves = s.avail(s.p), []
        while x:
            bit = x & -x
            x ^= bit
            moves.append(bit.bit_length() - 1)
        moves.sort(key=lambda c: (s.points(c), s.is_safe(c)), reverse=True)
        if s.passes > 0:
            moves.append(PASS)
        return moves

    best_move, best = None, -999
    for mv in ordered(state):
        val = child_value(state, mv, best, 999)
        if val > best:
            best_move, best = mv, val
    return best_move


class SudokuAI(competitive_sudoku.sudokuai.SudokuAI):
    """Solver-backed Monte Carlo Tree Search."""

    max_passes = 1

    def __init__(self, exploration_c: float = 0.7):
        super().__init__()
        self.exploration_c = exploration_c

    def compute_best_move(self, game_state: GameState) -> None:
        b = game_state.board
        geo = Geometry(b.m, b.n)
        N = geo.N
        board = list(b.squares)
        me = game_state.current_player
        classic = game_state.is_classic_game()

        taboo = {}
        for t in game_state.taboo_moves:
            i = t.square[0] * N + t.square[1]
            taboo[i] = taboo.get(i, 0) | 1 << (t.value - 1)

        filled = sum(1 << i for i, v in enumerate(board) if v)
        everywhere = (1 << N * N) - 1
        reach = []
        for player in (me, 3 - me):  # index 0 is always us
            if classic:
                reach.append(everywhere)
                continue
            static = game_state.allowed_squares1 if player == 1 else game_state.allowed_squares2
            occupied = game_state.occupied_squares1 if player == 1 else game_state.occupied_squares2
            mask = 0
            for r, c in (static or []):
                mask |= 1 << (r * N + c)
            for r, c in (occupied or []):
                mask |= geo.neigh[r * N + c]
            reach.append(mask)

        def move(i, value):
            return Move((i // N, i % N), value)

        # 1. Immediately propose something legal (naked singles are surely correct).
        cand, _ = candidate_masks(geo, board, taboo)
        mine = [i for i in cand if cand[i] and reach[0] >> i & 1]
        if not mine:
            return
        first = min(mine, key=lambda i: bin(cand[i]).count("1"))
        self.propose_move(move(first, (cand[first] & -cand[first]).bit_length()))

        # 2. Solve the board (restarts with a growing budget).
        budget, solution = 500, None
        while not solution:
            solution = solve(geo, board, taboo, budget)
            if solution is False:
                return
            budget *= 2

        state = State()
        state.geo, state.classic = geo, classic
        state.filled, state.reach, state.p, state.diff, state.passes = filled, reach, 0, 0, 0
        state.cnt = [sum(1 for i in unit if not board[i]) for unit in geo.units]
        # search on the score difference, including points already scored
        state.diff = game_state.scores[me - 1] - game_state.scores[2 - me]

        heuristic = max(mine, key=lambda i: (state.points(i), state.is_safe(i), random.random()))
        self.propose_move(move(heuristic, solution[heuristic]))

        if (b.m, b.n) == (2, 2):
            # Quick answer first, then replace it with the exact one.
            root = Node()
            for _ in range(300):
                mcts_iteration(root, state, self.exploration_c)
            cell = max(root.children, key=lambda ch: ch.visits).move
            self.propose_move(move(cell, solution[cell]))
            game = SmallGame(2, 2)
            game.territory = not classic
            possible = (1 << len(game.solutions)) - 1
            for i, v in enumerate(board):
                if v:
                    possible &= game.with_value[i][v]
            rejected = {(t.square[0] * N + t.square[1], t.value) for t in game_state.taboo_moves}
            self.propose_move(move(*game.best_move(filled, possible, reach[0], reach[1],
                                                   rejected, state.diff)))
            return

        # 3. Find a "pass": allowed by the basic rules, but proven unsolvable.
        pass_move, tries = None, 0
        for i in random.sample(mine, len(mine)):
            wrong = cand[i] & ~(1 << (solution[i] - 1))
            while wrong and tries < 25 and pass_move is None:
                bit = wrong & -wrong
                wrong ^= bit
                tries += 1
                trial = board[:]
                trial[i] = bit.bit_length()
                if solve(geo, trial, taboo, 150) is False:
                    pass_move = move(i, trial[i])
            if pass_move is not None or tries >= 25:
                break
        state.passes = 0 if pass_move is None else self.max_passes

        def to_move(mv):
            return pass_move if mv == PASS else move(mv, solution[mv])

        # 4. Once it has a sensible answer, small endgames are solved exactly.
        empties = N * N - bin(filled).count("1")
        endgame = empties <= (14 if classic else 11)
        root = Node()
        best, iterations = None, 0
        while True:
            mcts_iteration(root, state, self.exploration_c)
            iterations += 1
            if iterations % 50 == 0:
                child = max(root.children, key=lambda ch: (ch.visits, ch.value))
                if child.move != best:
                    best = child.move
                    self.propose_move(to_move(best))
            if endgame and iterations == 1000:
                self.propose_move(to_move(solve_endgame(state)))
                return
            if iterations >= 200000:
                return