"""Battleship rules, built on the AI Game Framework (`aigf`).

`BattleshipGame` is a turn-based (discrete) game for exactly two agents.
The framework supplies the WebSocket server, the viewer hosting and the
player ids; this module only holds the rules and the two views of the state:

* `BattleshipGame.get_state`: full state for the viewer (both fleets visible).
* `BattleshipGame.get_agent_state`: partial state for one agent (opponent
  fleet hidden). Agents must never receive the viewer state.

Coordinates are `[x, y]` with `x` the column and `y` the row, both in `0..9`.
"""

import logging
import random
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from aigf.interface import GameInterface, GameState

logger = logging.getLogger(__name__)

SIZE = 10
FLEET: dict[str, int] = {
    "Carrier": 5,
    "Battleship": 4,
    "Cruiser": 3,
    "Submarine": 3,
    "Destroyer": 2,
}

WATER = 0
UNKNOWN = 0
MISS = 1
HIT = 2

WAITING = "WAITING"
PLAYING = "PLAYING"
GAME_OVER = "GAME_OVER"

Ships = list[list[int | str]]
Shots = list[list[int]]


def empty_ships() -> Ships:
    """Returns a board without ships."""
    return [[WATER] * SIZE for _ in range(SIZE)]


def empty_shots() -> Shots:
    """Returns a shot history without shots."""
    return [[UNKNOWN] * SIZE for _ in range(SIZE)]


Rng = np.random.Generator | random.SystemRandom


def make_rng(seed: int | None) -> Rng:
    """Returns the source of randomness of the fleet placement.

    Args:
        seed: With a seed, a reproducible NumPy generator; without one, the operating system's random source.
    """
    return np.random.default_rng(seed) if seed is not None else random.SystemRandom()


def _random_index(rng: Rng, n: int) -> int:
    """Returns a uniform integer in `[0, n)` from either kind of generator."""
    return int(rng.integers(n)) if isinstance(rng, np.random.Generator) else rng.randrange(n)


def place_fleet(rng: Rng) -> tuple[Ships, dict[str, int]]:
    """Places the whole fleet at random without overlaps.

    Args:
        rng: Source of randomness, see `make_rng`.

    Returns:
        The board (ship name or `0` per cell) and the health of each ship.
    """
    board = empty_ships()
    for name, length in FLEET.items():
        options: list[list[tuple[int, int]]] = []
        for y in range(SIZE):
            for x in range(SIZE):
                for dx, dy in ((1, 0), (0, 1)):
                    cells = [(x + i * dx, y + i * dy) for i in range(length)]
                    if all(cx < SIZE and cy < SIZE and board[cy][cx] == WATER for cx, cy in cells):
                        options.append(cells)
        for cx, cy in options[_random_index(rng, len(options))]:
            board[cy][cx] = name
    return board, dict(FLEET)


# Keys an agent may receive; the opponent's `ships` are deliberately absent.
AGENT_KEYS = frozenset(
    {
        "round",
        "version",
        "game_over",
        "seated",
        "your_turn",
        "winner",
        "moves",
        "my_ships",
        "my_shots",
        "valid_actions",
        "enemy_fleet",
        "last_result",
    }
)


@dataclass
class Side:
    """One seat of the match: a fleet, the shots it fired and its score."""

    player_id: int
    ships: Ships = field(default_factory=empty_ships)
    shots: Shots = field(default_factory=empty_shots)
    health: dict[str, int] = field(default_factory=lambda: {})
    score: int = 0
    last_result: dict[str, Any] | None = None

    def afloat(self) -> dict[str, int]:
        """Returns the length of every ship that is not sunk yet."""
        return {name: FLEET[name] for name, hp in self.health.items() if hp > 0}


def _clean_text(value: Any, default: str, limit: int = 40) -> str:
    """Returns `value` as a short single-line string, or `default`."""
    text = " ".join(str(value).split())[:limit] if isinstance(value, (str, int)) else ""
    return text or default


class BattleshipGame(GameInterface):
    """Two-agent Battleship match with alternating first player.

    The first two connected agents take a seat; any further agent waits and
    inherits a seat when a seated agent leaves. A round starts as soon as both
    seats are taken. A hit grants an extra turn; a miss or an invalid shot ends
    the turn. When a round ends, press *Reset* in the viewer to play the next
    one (scores are kept).

    `version` grows on every change that an agent may need to react to, so an
    agent can tell a new situation from a repeated broadcast of the same one.
    """

    def __init__(self, seed: int | None = None) -> None:
        """Creates the match.

        Args:
            seed: Seed of the fleet placement (NumPy); `None` uses the system random source.
        """
        super().__init__(is_real_time=False, static_dirs=["frontend"])
        self.rng = make_rng(seed)
        self.sides: dict[int, Side] = {}
        self.identities: dict[int, dict[str, Any]] = {}
        self.connected: list[int] = []
        self.phase = WAITING
        self.round = 0
        self.moves = 0
        self.version = 0
        self.turn: int | None = None
        self.winner: int | None = None

    # --- Lifecycle -------------------------------------------------------

    async def on_player_connect(self, player_id: int) -> None:
        """Queues the agent and seats it if a seat is free."""
        self.connected.append(player_id)
        self._sync_seats()

    async def on_player_disconnect(self, player_id: int) -> None:
        """Frees the agent's seat; the match waits for a replacement."""
        self.connected.remove(player_id)
        self.identities.pop(player_id, None)
        self._sync_seats()

    async def on_handshake(self, player_id: int, data: dict[str, Any]) -> None:
        """Stores the agent identity (`name`, `authors`) shown in the viewer."""
        raw: Any = data.get("authors")
        authors: list[Any] = list(raw[:4]) if isinstance(raw, list) else []  # pyright: ignore[reportUnknownArgumentType]
        self.identities[player_id] = {
            "name": _clean_text(data.get("name"), f"Agent {player_id}"),
            "authors": [_clean_text(a, "") for a in authors],
        }
        self.version += 1

    async def on_start_sim(self) -> None:
        """Resumes a paused round, or starts the next one after a game over."""
        if self.phase == GAME_OVER:
            self._start_round()
        elif self.phase == PLAYING:
            self.state = GameState.RUNNING
        self.version += 1

    async def on_stop_sim(self) -> None:
        """Pauses the round: agent shots are ignored until it is resumed."""
        self.state = GameState.LOBBY
        self.version += 1

    async def on_reset_sim(self) -> None:
        """Starts a new round (scores are kept)."""
        self._start_round()

    def _sync_seats(self) -> None:
        """Gives the first two connected agents a seat and starts the match when full."""
        seated = self.connected[:2]
        changed = set(seated) != set(self.sides)
        self.sides = {pid: self.sides.get(pid) or Side(pid) for pid in seated}
        if changed:
            self._start_round()

    def _start_round(self) -> None:
        """Resets the boards; the first player alternates every round."""
        self.version += 1
        self.winner = None
        self.moves = 0
        self.turn = None
        if len(self.sides) < 2:
            self.phase, self.state = WAITING, GameState.LOBBY
            return
        self.round += 1
        for side in self.sides.values():
            side.ships, side.health = place_fleet(self.rng)
            side.shots = empty_shots()
            side.last_result = None
        ids = list(self.sides)
        self.turn = ids[(self.round - 1) % 2]
        self.phase, self.state = PLAYING, GameState.RUNNING
        logger.info("Round %d: player %d starts.", self.round, self.turn)

    # --- Rules -----------------------------------------------------------

    async def process_action(self, player_id: int, action: dict[str, Any]) -> None:
        """Handles `{"action": "fire", "x": int, "y": int}` from the player on turn."""
        if self.phase != PLAYING or self.state != GameState.RUNNING or player_id != self.turn:
            return
        if action.get("action") != "fire":
            return
        me = self.sides[player_id]
        enemy = next(s for pid, s in self.sides.items() if pid != player_id)
        result = self._fire(me, enemy, action.get("x"), action.get("y"))
        me.last_result = result
        self.version += 1
        if result["result"] in ("invalid", "miss"):
            self.turn = enemy.player_id
        elif not enemy.afloat():
            me.score += 1
            self.winner, self.turn = player_id, None
            self.phase, self.state = GAME_OVER, GameState.LOBBY
            logger.info("Round %d won by player %d.", self.round, player_id)

    def _fire(self, me: Side, enemy: Side, x: Any, y: Any) -> dict[str, Any]:
        """Resolves one shot and records it in `me.shots`.

        Returns:
            `{"x", "y", "result"}` with result `invalid`, `miss`, `hit` or
            `sunk` (plus `ship` when sunk). An invalid shot costs the turn.
        """
        valid = all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v < SIZE for v in (x, y))
        if not valid or me.shots[int(y)][int(x)] != UNKNOWN:
            return {"x": x, "y": y, "result": "invalid"}
        col, row = int(x), int(y)
        self.moves += 1
        ship = enemy.ships[row][col]
        if not isinstance(ship, str):
            me.shots[row][col] = MISS
            return {"x": col, "y": row, "result": "miss"}
        me.shots[row][col] = HIT
        enemy.health[ship] -= 1
        if enemy.health[ship] == 0:
            return {"x": col, "y": row, "result": "sunk", "ship": ship}
        return {"x": col, "y": row, "result": "hit"}

    async def tick(self, dt: float) -> None:
        """Unused: the game is turn-based and has no real-time loop."""

    # --- Views -----------------------------------------------------------

    def get_setup_payload(self) -> dict[str, Any]:
        """Static facts sent once to every agent after the handshake."""
        return {"size": SIZE, "fleet": FLEET}

    def get_state(self) -> dict[str, Any]:
        """Full state for the viewer: both fleets are visible."""
        sides = list(self.sides.values())
        players: list[dict[str, Any]] = []
        for i, side in enumerate(sides):
            enemy = sides[1 - i] if len(sides) == 2 else None
            identity = self.identities.get(side.player_id, {})
            players.append(
                {
                    "id": side.player_id,
                    "name": identity.get("name", f"Agent {side.player_id}"),
                    "authors": identity.get("authors", []),
                    "score": side.score,
                    "ships": side.ships,
                    "incoming": enemy.shots if enemy else empty_shots(),
                    "afloat": side.afloat(),
                }
            )
        return {
            "size": SIZE,
            "phase": self.phase,
            "round": self.round,
            "moves": self.moves,
            "turn": self.turn,
            "winner": self.winner,
            "waiting": max(0, len(self.connected) - 2),
            "players": players,
        }

    def agent_mask(self, player_id: int) -> set[str] | None:
        """Allow-list of the keys an agent may see; anything else is dropped."""
        return set(AGENT_KEYS)

    def get_agent_state(self, player_id: int) -> dict[str, Any]:
        """Partial state for one agent: own fleet and own shots only.

        The result passes through `agent_mask`, so a field added later cannot
        leak the opponent's board unless it is listed in `AGENT_KEYS`.
        """
        view = self._agent_view(player_id)
        return {k: v for k, v in view.items() if k in AGENT_KEYS}

    def _agent_view(self, player_id: int) -> dict[str, Any]:
        """Builds the unfiltered agent view."""
        base = {"round": self.round, "version": self.version, "game_over": self.phase == GAME_OVER}
        me = self.sides.get(player_id)
        if me is None:
            return {**base, "seated": False}
        enemy = next((s for pid, s in self.sides.items() if pid != player_id), None)
        your_turn = self.phase == PLAYING and self.state == GameState.RUNNING and self.turn == player_id
        return {
            **base,
            "seated": True,
            "your_turn": your_turn,
            "winner": self.winner,
            "moves": self.moves,
            "my_ships": me.ships,
            "my_shots": me.shots,
            "valid_actions": self._valid_actions(me) if your_turn else [],
            "enemy_fleet": enemy.afloat() if enemy else {},
            "last_result": me.last_result,
        }

    @staticmethod
    def _valid_actions(side: Side) -> list[list[int]]:
        """Returns every `[x, y]` that `side` has not fired at yet."""
        return [[x, y] for y in range(SIZE) for x in range(SIZE) if side.shots[y][x] == UNKNOWN]
