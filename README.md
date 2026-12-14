# Competitive Sudoku - Team 29

## Overview
`team29_A2` is a Monte Carlo Tree Search (MCTS) agent developed on the `feature/mcts` branch for the Competitive Sudoku environment (`competitive_sudoku`). It combines UCT-guided tree search, rollout simulations, and exact endgame solving when few empty cells remain on the board.

## Agent Architecture (`team29_A2/sudokuai.py`)
- **MCTS Tree Search:** Iteratively selects, expands, simulates, and backpropagates game states within the allotted per-move time budget.
- **Rollout Policy & Evaluation:** Evaluates terminal and simulated board states using score-differential heuristics and handles pass moves cleanly when no legal placements remain.
- **Exact Endgame Solver:** Automatically switches to exact endgame solving once the remaining empty cells fall below a small threshold (`<= 14` on classic boards, `<= 11` otherwise), ensuring optimal play in late-game positions.

## Running Matches
Use `simulate_game.py` from the repository root to test `team29_A2` against baseline and prior agents:

```bash
# 2x2 boards (0.5s per move)
python simulate_game.py --first team29_A2 --second greedy_player --board boards/empty-2x2.txt --time 0.5 --quiet
python simulate_game.py --first greedy_player --second team29_A2 --board boards/empty-2x2.txt --time 0.5 --quiet
python simulate_game.py --first team29_A2 --second team29_A1 --board boards/empty-2x2.txt --time 0.5 --quiet
python simulate_game.py --first team29_A1 --second team29_A2 --board boards/empty-2x2.txt --time 0.5 --quiet

# Pre-filled 2x2 board
python simulate_game.py --first team29_A2 --second greedy_player --board boards/board-2x2.txt --time 0.5 --quiet
python simulate_game.py --first greedy_player --second team29_A2 --board boards/board-2x2.txt --time 0.5 --quiet
python simulate_game.py --first team29_A2 --second team29_A1 --board boards/board-2x2.txt --time 0.5 --quiet
python simulate_game.py --first team29_A1 --second team29_A2 --board boards/board-2x2.txt --time 0.5 --quiet

# 3x3 boards (1.0s per move)
python simulate_game.py --first team29_A2 --second greedy_player --board boards/empty-3x3.txt --time 1.0 --quiet
python simulate_game.py --first greedy_player --second team29_A2 --board boards/empty-3x3.txt --time 1.0 --quiet
python simulate_game.py --first team29_A2 --second team29_A1 --board boards/empty-3x3.txt --time 1.0 --quiet
python simulate_game.py --first team29_A1 --second team29_A2 --board boards/empty-3x3.txt --time 1.0 --quiet
```

## Evaluation Results
Out of all 12 test commands listed above, **11 passed** (won by `team29_A2`) and **1 did not**:

- **Passed (11/12):** Every matchup on `boards/empty-2x2.txt` (0.5s), `boards/empty-3x3.txt` (1.0s), and `boards/board-2x2.txt` (0.5s) against `greedy_player` and `team29_A1` - both as Player 1 and Player 2 - except when playing second against `team29_A1` on `boards/board-2x2.txt`.
- **Did not pass (1/12):**
  ```bash
  python simulate_game.py --first team29_A1 --second team29_A2 --board boards/board-2x2.txt --time 0.5 --quiet
  ```
- **Why:** `boards/board-2x2.txt` starts partially filled with only 7 empty squares remaining. Because 7 is an odd number of turns, Player 1 (`team29_A1`) gets 4 moves while Player 2 (`team29_A2`) only gets 3 moves, giving Player 1 a decisive first-move initiative advantage that cannot be overcome even with optimal endgame solving (`13 - 7` for `team29_A1`).
