"""Entry point of the Battleship server: `python -m backend.server`.

Serves the viewer (`frontend/`) at `http://localhost:8765/` and the agent
WebSocket at `ws://localhost:8765/ws`. Run it from the repository root.
"""

import argparse

from aigf.main import run_app

from backend.game import BattleshipGame


def main() -> None:
    """Parses the command line and runs the server until interrupted."""
    parser = argparse.ArgumentParser(description="Battleship server (AI Game Framework).")
    parser.add_argument("--host", default="0.0.0.0", help="address to bind (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8765, help="port to listen on (default: 8765)")
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="seed of the fleet placement (NumPy, reproducible); default: system random",
    )
    args = parser.parse_args()
    run_app(BattleshipGame(seed=args.seed), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
