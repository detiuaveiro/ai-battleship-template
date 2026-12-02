import asyncio
import json
import random
import socket
import unittest

import websockets
from aigf.interface import GameState
from aigf.main import find_static_file, serve_game_instance, stop_game

from agents.base_agent import BaseBSAgent
from backend.game import AGENT_KEYS, FLEET, GAME_OVER, PLAYING, SIZE, WAITING, BattleshipGame, make_rng, place_fleet


async def seat_two(game: BattleshipGame) -> tuple[int, int]:
    await game.on_player_connect(1)
    await game.on_player_connect(2)
    return 1, 2


class TestPlacement(unittest.TestCase):
    def test_fleet_fits_without_overlap(self) -> None:
        for seed in range(50):
            board, health = place_fleet(make_rng(seed))
            self.assertEqual(health, FLEET)
            for name, length in FLEET.items():
                cells = [(x, y) for y in range(SIZE) for x in range(SIZE) if board[y][x] == name]
                self.assertEqual(len(cells), length)
                xs, ys = {c[0] for c in cells}, {c[1] for c in cells}
                self.assertTrue(len(xs) == 1 or len(ys) == 1, "ship must be a straight line")


class TestRng(unittest.TestCase):
    def test_seed_is_reproducible_and_unseeded_varies(self) -> None:
        self.assertEqual(place_fleet(make_rng(5)), place_fleet(make_rng(5)))
        boards = {json.dumps(place_fleet(make_rng(None))[0]) for _ in range(5)}
        self.assertGreater(len(boards), 1)


class TestViewer(unittest.TestCase):
    def test_viewer_files_are_served(self) -> None:
        game = BattleshipGame(seed=1)
        self.assertIsNotNone(game.static_dirs)
        dirs = game.static_dirs or []
        self.assertIsNotNone(find_static_file("/index.html", dirs))
        self.assertIsNotNone(find_static_file("/aigf/framework.js", dirs))


class TestRules(unittest.IsolatedAsyncioTestCase):
    async def test_round_starts_with_two_agents(self) -> None:
        game = BattleshipGame(seed=1)
        await game.on_player_connect(1)
        self.assertEqual(game.phase, WAITING)
        await game.on_player_connect(2)
        self.assertEqual((game.phase, game.state, game.turn), (PLAYING, GameState.RUNNING, 1))

    async def test_agent_state_hides_the_opponent(self) -> None:
        game = BattleshipGame(seed=1)
        await seat_two(game)
        view = game.get_agent_state(1)
        self.assertNotIn("players", view)
        self.assertEqual(view["my_ships"], game.sides[1].ships)
        self.assertNotIn(json.dumps(game.sides[2].ships), json.dumps(view))
        self.assertEqual(len(view["valid_actions"]), SIZE * SIZE)
        self.assertEqual(game.get_agent_state(2)["valid_actions"], [])

    async def test_agent_views_use_only_allowed_keys_to_the_end(self) -> None:
        game = BattleshipGame(seed=1)
        await seat_two(game)
        enemy = game.sides[2].ships
        cells = [[x, y] for y in range(SIZE) for x in range(SIZE) if enemy[y][x] != 0]
        for x, y in cells:
            await game.process_action(1, {"action": "fire", "x": x, "y": y})
        self.assertEqual(game.phase, GAME_OVER)
        for pid in (1, 2):
            view = game.get_agent_state(pid)
            self.assertLessEqual(set(view), AGENT_KEYS)
            other = game.sides[3 - pid].ships
            self.assertNotIn(json.dumps(other), json.dumps(view))

    async def test_miss_passes_the_turn_hit_keeps_it(self) -> None:
        game = BattleshipGame(seed=1)
        await seat_two(game)
        enemy = game.sides[2].ships
        hit = next([x, y] for y in range(SIZE) for x in range(SIZE) if enemy[y][x] != 0)
        miss = next([x, y] for y in range(SIZE) for x in range(SIZE) if enemy[y][x] == 0)
        await game.process_action(1, {"action": "fire", "x": hit[0], "y": hit[1]})
        self.assertEqual(game.turn, 1)
        await game.process_action(1, {"action": "fire", "x": miss[0], "y": miss[1]})
        self.assertEqual(game.turn, 2)

    async def test_invalid_shot_costs_the_turn(self) -> None:
        for bad in ({"x": 10, "y": 0}, {"x": "1", "y": 0}, {"x": True, "y": 0}, {"x": 0}):
            game = BattleshipGame(seed=1)
            await seat_two(game)
            await game.process_action(1, {"action": "fire", **bad})
            self.assertEqual(game.turn, 2, bad)
            self.assertEqual(game.sides[1].last_result["result"], "invalid")  # type: ignore[index]

    async def test_repeated_shot_is_invalid(self) -> None:
        game = BattleshipGame(seed=1)
        await seat_two(game)
        enemy = game.sides[2].ships
        hit = next([x, y] for y in range(SIZE) for x in range(SIZE) if enemy[y][x] != 0)
        await game.process_action(1, {"action": "fire", "x": hit[0], "y": hit[1]})
        await game.process_action(1, {"action": "fire", "x": hit[0], "y": hit[1]})
        self.assertEqual(game.turn, 2)

    async def test_out_of_turn_and_paused_actions_are_ignored(self) -> None:
        game = BattleshipGame(seed=1)
        await seat_two(game)
        version = game.version
        await game.process_action(2, {"action": "fire", "x": 0, "y": 0})
        await game.on_stop_sim()
        await game.process_action(1, {"action": "fire", "x": 0, "y": 0})
        self.assertEqual(game.moves, 0)
        self.assertFalse(game.get_agent_state(1)["your_turn"])
        await game.on_start_sim()
        self.assertTrue(game.get_agent_state(1)["your_turn"])
        self.assertGreater(game.version, version)

    async def test_win_and_next_round_alternates_first_player(self) -> None:
        game = BattleshipGame(seed=1)
        await seat_two(game)
        enemy = game.sides[2].ships
        for y in range(SIZE):
            for x in range(SIZE):
                if enemy[y][x] != 0:
                    await game.process_action(1, {"action": "fire", "x": x, "y": y})
        self.assertEqual((game.phase, game.winner, game.sides[1].score), (GAME_OVER, 1, 1))
        self.assertEqual(game.state, GameState.LOBBY)
        await game.on_reset_sim()
        self.assertEqual((game.phase, game.round, game.turn, game.sides[1].score), (PLAYING, 2, 2, 1))

    async def test_disconnect_waits_and_queue_is_promoted(self) -> None:
        game = BattleshipGame(seed=1)
        await seat_two(game)
        await game.on_player_connect(3)
        self.assertFalse(game.get_agent_state(3)["seated"])
        await game.on_player_disconnect(1)
        self.assertEqual((game.phase, set(game.sides)), (PLAYING, {2, 3}))
        await game.on_player_disconnect(2)
        self.assertEqual(game.phase, WAITING)

    async def test_identity_is_sanitised(self) -> None:
        game = BattleshipGame(seed=1)
        await seat_two(game)
        await game.on_handshake(1, {"name": "A" * 100 + "\n", "authors": ["12345 - Ana", 7, None]})
        player = game.get_state()["players"][0]
        self.assertEqual(len(player["name"]), 40)
        self.assertEqual(player["authors"], ["12345 - Ana", "7", ""])


class FastAgent(BaseBSAgent):
    NAME = "Fast"

    async def deliberate(self, my_ships, my_shots, valid_actions):
        return random.choice(valid_actions)


class TestEndToEnd(unittest.IsolatedAsyncioTestCase):
    async def test_two_agents_play_a_full_round(self) -> None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        game = BattleshipGame(seed=3)
        server = asyncio.create_task(serve_game_instance(game, "127.0.0.1", port))
        await asyncio.sleep(0.3)
        uri = f"ws://127.0.0.1:{port}/ws"
        agents = [asyncio.create_task(FastAgent(uri).run()) for _ in range(2)]
        try:
            for _ in range(100):
                await asyncio.sleep(0.1)
                if game.phase == GAME_OVER:
                    break
            self.assertEqual(game.phase, GAME_OVER)
            self.assertEqual(sum(s.score for s in game.sides.values()), 1)
            async with websockets.connect(uri) as viewer:
                await viewer.send(json.dumps({"client": "frontend"}))
                state = json.loads(await viewer.recv())
                self.assertEqual(state["phase"], GAME_OVER)
        finally:
            for task in agents:
                task.cancel()
            await stop_game()
            await server
