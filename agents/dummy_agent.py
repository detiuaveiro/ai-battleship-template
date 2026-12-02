"""Baseline agent: fires at a random cell it has not tried yet."""

import asyncio
import random

from agents.base_agent import BaseBSAgent, Coordinate


class DummyBSAgent(BaseBSAgent):
    """Selects every target uniformly at random. Your agent must beat it."""

    NAME = "Dummy"
    AUTHORS = ["SI2 teaching staff"]

    async def deliberate(
        self,
        my_ships: list[list[int | str]],
        my_shots: list[list[int]],
        valid_actions: list[list[int]],
    ) -> Coordinate | None:
        r"""Picks $(x, y) \sim \mathcal{U}(A)$, where $A$ is the set of valid actions.

        Args:
            my_ships: Your own board.
            my_shots: Your shot history.
            valid_actions: Coordinates `[x, y]` that have not been targeted yet.

        Returns:
            A random `[x, y]` coordinate.
        """
        await asyncio.sleep(0.1)  # slow enough for humans to follow the game in the viewer
        return random.choice(valid_actions)


if __name__ == "__main__":
    DummyBSAgent.main()
