"""Communication layer shared by every Battleship agent.

Students subclass `BaseBSAgent` and implement `deliberate`. The base class
connects to the server, introduces the agent (name and authors), keeps track
of the rounds and sends exactly one shot per turn.
"""

import argparse
import asyncio
import json
import logging
from typing import Any, ClassVar

import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s - AGENT - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

Coordinate = list[int] | tuple[int, int]


class BaseBSAgent:
    """Abstract Battleship agent.

    Subclasses MUST implement `deliberate`; they SHOULD set `NAME` and
    `AUTHORS`, which the viewer shows next to the agent's board.

    Attributes:
        player_id: Id assigned by the server (set after the handshake).
        board_size: Side of the (square) board.
        round: Number of the current round (`0` before the first one).
        enemy_fleet: Ships of the opponent that are still afloat (name -> length).
        last_result: Outcome of your previous shot: a dict with `x`, `y` and
            `result` (`"hit"`, `"miss"`, `"sunk"` or `"invalid"`), or `None`.
    """

    NAME: ClassVar[str] = "Unnamed agent"
    AUTHORS: ClassVar[list[str]] = []

    def __init__(self, server_uri: str = "ws://localhost:8765/ws") -> None:
        """Creates the agent.

        Args:
            server_uri: WebSocket URI of the Battleship server.
        """
        self.server_uri = server_uri
        self.player_id: int | None = None
        self.board_size = 10
        self.round = 0
        self.enemy_fleet: dict[str, int] = {}
        self.last_result: dict[str, Any] | None = None
        self._last_version = -1

    async def run(self) -> None:
        """Connects to the server and plays until the connection closes."""
        try:
            async with websockets.connect(self.server_uri) as websocket:
                hello = {"client": "agent", "name": self.NAME, "authors": self.AUTHORS}
                await websocket.send(json.dumps(hello))
                async for message in websocket:
                    data = json.loads(message)
                    if data.get("type") == "setup":
                        self.player_id = data.get("player_id")
                        self.board_size = data.get("size", self.board_size)
                        logger.info("Connected as player %s.", self.player_id)
                    elif data.get("type") == "update":
                        shot = await self._on_update(data)
                        if shot is not None:
                            await websocket.send(json.dumps({"action": "fire", "x": shot[0], "y": shot[1]}))
        except (OSError, websockets.ConnectionClosed) as error:
            logger.error("Connection lost: %s", error)

    async def _on_update(self, data: dict[str, Any]) -> Coordinate | None:
        """Handles one state update; returns the shot to fire, if any."""
        if not data.get("seated", False):
            return None
        if data["round"] != self.round:
            self.round = data["round"]
            self._last_version = -1
            logger.info("Round %d starts.", self.round)
            self.on_round_start()
        self.enemy_fleet = data["enemy_fleet"]
        self.last_result = data["last_result"]
        if data["game_over"]:
            if self._last_version != data["version"]:
                self._last_version = data["version"]
                won = data["winner"] == self.player_id
                logger.info("Round %d over: %s.", self.round, "won" if won else "lost")
                self.on_round_end(won)
            return None
        # The server repeats the same state on every broadcast: act once per version.
        if not data["your_turn"] or data["version"] == self._last_version:
            return None
        self._last_version = data["version"]
        shot = await self.deliberate(data["my_ships"], data["my_shots"], data["valid_actions"])
        if shot is None:
            logger.warning("deliberate() returned None: no shot fired.")
        return shot

    def on_round_start(self) -> None:
        """Called when a new round starts. Override to reset your per-round memory."""

    def on_round_end(self, won: bool) -> None:
        """Called once when a round ends.

        Args:
            won: `True` if this agent won the round.
        """

    async def deliberate(
        self,
        my_ships: list[list[int | str]],
        my_shots: list[list[int]],
        valid_actions: list[list[int]],
    ) -> Coordinate | None:
        r"""Chooses the next target. MUST be implemented by subclasses.

        A hit grants an extra turn, so this method may be called several times
        in a row. A shot outside `valid_actions` is *invalid* and ends your turn.

        Args:
            my_ships: Your own board, $M_{ships} \in \{0, \text{'Carrier'}, \dots\}^{10 \times 10}$
                (ship name, or 0 for water). Indexed `my_ships[y][x]`.
            my_shots: Your shot history, $M_{shots} \in \{0, 1, 2\}^{10 \times 10}$
                (0 = unknown, 1 = miss, 2 = hit). Indexed `my_shots[y][x]`.
            valid_actions: Coordinates you have not fired at yet,
                $A = \{(x, y) \mid M_{shots}[y][x] = 0\}$.

        Returns:
            The target `[x, y]` (`x` is the column, `y` the row).
        """
        raise NotImplementedError("Subclasses must implement deliberate()")

    @classmethod
    def main(cls) -> None:
        """Command-line entry point: `python agents/my_agent.py [--uri URI]`."""
        parser = argparse.ArgumentParser(description=f"{cls.NAME} (Battleship agent).")
        parser.add_argument("--uri", default="ws://localhost:8765/ws", help="server WebSocket URI")
        args = parser.parse_args()
        try:
            asyncio.run(cls(args.uri).run())
        except KeyboardInterrupt:
            logger.info("Agent stopped.")
