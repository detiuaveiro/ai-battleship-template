"""Human agent: reads the target coordinate from the terminal."""

import asyncio

from agents.base_agent import BaseBSAgent, Coordinate


class ManualBSAgent(BaseBSAgent):
    """Lets a person play by typing `x,y` in the terminal."""

    NAME = "Human"
    AUTHORS = ["Terminal player"]

    async def deliberate(
        self,
        my_ships: list[list[int | str]],
        my_shots: list[list[int]],
        valid_actions: list[list[int]],
    ) -> Coordinate | None:
        """Prompts for a coordinate until a valid one is typed.

        Args:
            my_ships: Your own board.
            my_shots: Your shot history.
            valid_actions: Coordinates `[x, y]` that have not been targeted yet.

        Returns:
            The coordinate `[x, y]` entered by the user.
        """
        if self.last_result:
            print(f"Last shot: {self.last_result}")
        print(f"Enemy ships afloat: {', '.join(self.enemy_fleet) or '-'}")
        print(f"\n--- YOUR TURN (player {self.player_id}) ---")
        while True:
            # input() blocks: run it in a thread so the WebSocket keeps answering pings.
            text = await asyncio.to_thread(input, "Target 'x,y' (0-9, e.g. 3,4): ")
            try:
                x, y = (int(part) for part in text.split(","))
            except ValueError:
                print("Use the format x,y with two numbers.")
                continue
            if [x, y] in valid_actions:
                return [x, y]
            print("Out of bounds or already fired upon. Try again.")


if __name__ == "__main__":
    ManualBSAgent.main()
