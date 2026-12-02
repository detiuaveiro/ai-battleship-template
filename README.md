# <img src="frontend/favicon.svg" alt="logo" width="128" height="128" align="middle"> SI2 - Battleship

SI2 - Battleship is a simulation platform for developing and testing autonomous agents in the classic game of Battleship. It is built on the [AI Game Framework](https://github.com/mariolpantunes/aigf) (`aigf`): a single Python process serves the game rules, the agent WebSocket and a real-time web viewer, so no Docker is needed.

The objective is to sink all of the opponent's ships before they sink yours. Each player controls a 10x10 grid where the fleet is hidden from the opponent. Players take turns firing at coordinates and receive immediate feedback (hit, miss or sunk); a hit grants an extra turn.

## Game Rules

* **Grid Size**: 10x10. Coordinates are `[x, y]`: `x` is the column and `y` the row, both in `0..9`.
* **Fleet**: Carrier (5), Battleship (4), Cruiser (3), Submarine (3) and Destroyer (2), placed at random by the server.
* **Turns**: Players alternate turns. A hit (or a sunk ship) grants an extra turn; a miss ends the turn. The first player alternates every round.
* **Invalid shots**: A shot outside the grid, repeated, or malformed is *invalid* and costs the turn.
* **Victory**: The round ends when one player has all ship segments destroyed. Scores are kept across rounds; press **Next round** in the viewer to continue.
* **Seats**: The first two agents that connect play; further agents wait in a queue and take a seat when a player leaves.

### Game State and Actions
Agents only see their own side of the game. On each update the base class calls `deliberate` with:
* **`my_ships`**: 10x10 matrix with your own board; each cell is the ship name (e.g. `"Carrier"`) or `0` for water. Index it as `my_ships[y][x]`.
* **`my_shots`**: 10x10 matrix with your shot history (0 = unknown, 1 = miss, 2 = hit). Index it as `my_shots[y][x]`.
* **`valid_actions`**: list of `[x, y]` coordinates not yet targeted.

The agent object also exposes `self.enemy_fleet` (opponent ships still afloat, name to length), `self.last_result` (outcome of your last shot: `hit`, `miss`, `sunk` or `invalid`), `self.round` and `self.player_id`.

The opponent's board is never sent to an agent: the server filters the agent view through an allow-list (`AGENT_KEYS` in `backend/game.py`), and only the viewer receives both fleets.

**Possible action**: `fire(x, y)`, which is the `[x, y]` returned by `deliberate`.

## Setup

Python >= 3.10 is required. Create a virtual environment and install the project:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -e .
```

1. **Start the server** (from the repository root):
   ```bash
   python -m backend.server            # --seed 42: reproducible boards (NumPy); default: system random
   ```
   * Viewer: `http://localhost:8765/`
   * Agents connect to `ws://localhost:8765/ws`
2. **Start two agents** (one terminal each) and watch the match in the viewer:
   ```bash
   python -m agents.dummy_agent
   python -m agents.student_agent      # your agent
   ```
   Use `python -m agents.manual_agent` to play by hand. Every agent accepts `--uri ws://HOST:8765/ws`.

Run the tests and checks with:
```bash
python -m unittest discover -s tests -t .
ruff check . && pyright
```

## Project Structure

* `backend/`: the game server.
    * `game.py`: `BattleshipGame`, the rules, plus the viewer state and the per-agent (partial) state.
    * `server.py`: entry point (`python -m backend.server`).
* `frontend/`: the viewer (HTML, CSS, JS) served by the framework at `/`.
* `agents/`: the Battleship agents:
    * `base_agent.py`: the base class with the communication layer (do not edit it).
    * `dummy_agent.py`: baseline that fires at random cells.
    * `manual_agent.py`: lets you play from the terminal.
    * `student_agent.py`: **template to copy and fill in**.
* `tests/`: unit and end-to-end tests of the game.
* `pyproject.toml`: dependencies and tool configuration.

## Development

Create a class that inherits from `BaseBSAgent`, set `NAME` and `AUTHORS` (shown in the viewer) and implement `deliberate`. For the API reference see the [documentation](https://detiuaveiro.github.io/ai-battleship-template/).

```python
from agents.base_agent import BaseBSAgent


class MyNewAgent(BaseBSAgent):
    NAME = "My agent"
    AUTHORS = ["12345 - Ana Silva"]

    async def deliberate(self, my_ships, my_shots, valid_actions):
        # Implement your strategy here
        # Return a coordinate [x, y] from valid_actions
        return valid_actions[0]


if __name__ == "__main__":
    MyNewAgent.main()
```

Override `on_round_start()` to reset what your agent remembers and `on_round_end(won)` to learn from the round.

## Student Agents

Each group fills in this section and its `agents/student_agent.py` (or a renamed copy).

### Identification

| Field | Value |
| --- | --- |
| Group | _e.g. G07_ |
| Agent name | _same as `NAME` in the code_ |
| Agent file | _e.g. `agents/g07_agent.py`_ |

| Student number | Name | E-mail |
| --- | --- | --- |
| _TODO_ | _TODO_ | _TODO_ |
| _TODO_ | _TODO_ | _TODO_ |

### Agent idea

* **Strategy (2-3 sentences)**: _what does the agent do and why should it beat random fire?_
* **Search phase**: _how are the next targets chosen while no ship is known?_
* **Target phase**: _what happens after a hit, and after a ship is sunk?_
* **Information used**: _`my_shots`, `valid_actions`, `enemy_fleet`, `last_result`, ... and how_
* **Memory between rounds**: _what is reset in `on_round_start`, what is kept?_

### Results

| Opponent | Rounds | Wins | Avg. shots to win |
| --- | --- | --- | --- |
| Dummy | _TODO_ | _TODO_ | _TODO_ |

### Limitations and ideas for improvement

_TODO_

## Authors

* **Mário Antunes** - [mariolpantunes](https://github.com/mariolpantunes)

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
