"""Student agent template: copy this file, fill in your identification and strategy.

Run it (server already running) with `python -m agents.student_agent`.
Document your idea in the "Student Agents" section of the README.
"""

import random

from agents.base_agent import BaseBSAgent, Coordinate


class StudentBSAgent(BaseBSAgent):
    """TODO: describe your strategy in one sentence."""

    # --- Identification (shown in the viewer) -------------------------------
    NAME = "TODO agent name"
    AUTHORS = ["TODO nmec - Full Name"]

    def on_round_start(self) -> None:
        """Reset everything you remember about the previous round."""

    def on_round_end(self, won: bool) -> None:
        """Optional: learn from the finished round."""

    async def deliberate(
        self,
        my_ships: list[list[int | str]],
        my_shots: list[list[int]],
        valid_actions: list[list[int]],
    ) -> Coordinate | None:
        """Chooses the next target.

        Useful extras: `self.enemy_fleet` (ships still afloat, name -> length)
        and `self.last_result` (outcome of your previous shot).

        Args:
            my_ships: Your own board, `my_ships[y][x]` (ship name or 0).
            my_shots: Your shot history, `my_shots[y][x]` (0 unknown, 1 miss, 2 hit).
            valid_actions: Coordinates `[x, y]` that have not been targeted yet.

        Returns:
            The target `[x, y]`.
        """
        # TODO: replace the random baseline with your strategy.
        return random.choice(valid_actions)


if __name__ == "__main__":
    StudentBSAgent.main()
