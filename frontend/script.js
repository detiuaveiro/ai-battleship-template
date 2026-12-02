// Battleship viewer. The state comes from BattleshipGame.get_state() (backend/game.py).
import { GameClient } from "/aigf/framework.js";

const COLORS = { 1: "#BF616A", 2: "#EBCB8B" };
const CELL = 40;
const MARGIN = 20;

/** Sets the text of an element (never innerHTML: names come from the agents). */
function setText(id, text) {
  document.getElementById(id).textContent = text;
}

class App {
  constructor() {
    this.size = 10;
    this.state = null;
    this.gameState = "LOBBY";
    this.ctx = [1, 2].map((n) => document.getElementById(`p${n}-canvas`).getContext("2d"));

    this.client = new GameClient(Number(window.location.port) || undefined);
    this.client.onUpdate((data) => this.handleUpdate(data));

    const send = (command) => () => this.client.sendCommand(command);
    document.getElementById("btn-start").onclick = send("start_sim");
    document.getElementById("btn-pause").onclick = send("stop_sim");
    document.getElementById("btn-reset").onclick = send("reset_sim");
  }

  handleUpdate(data) {
    this.state = data;
    this.gameState = data._framework ? data._framework.state : "LOBBY";
    const badge = document.getElementById("status");
    badge.textContent = this.gameState;
    badge.className = "badge " + (this.gameState === "RUNNING" ? "badge-running" : "badge-lobby");
    this.size = data.size;
    [0, 1].forEach((i) => this.renderPlayer(i, data.players[i]));
    this.renderStatus(data);
    this.draw();
  }

  renderPlayer(i, player) {
    const n = i + 1;
    setText(`p${n}-name`, player ? player.name : `Player ${n}: waiting...`);
    setText(`p${n}-authors`, player ? player.authors.join(", ") : "");
    setText(`p${n}-score`, player ? player.score : 0);
    setText(`p${n}-fleet`, player ? "Afloat: " + (Object.keys(player.afloat).join(", ") || "none") : "");
  }

  renderStatus(data) {
    const el = document.getElementById("turn-indicator");
    const names = Object.fromEntries(data.players.map((p, i) => [p.id, { name: p.name, n: i + 1 }]));
    const paused = data.phase === "PLAYING" && this.gameState !== "RUNNING";
    let text = "Waiting for agents...";
    let color = "#D8DEE9";
    if (data.phase === "GAME_OVER") {
      const w = names[data.winner];
      text = `${w.name} wins round ${data.round}!`;
      color = COLORS[w.n];
    } else if (paused) {
      text = "Paused";
    } else if (data.phase === "PLAYING") {
      const t = names[data.turn];
      text = `Turn: ${t.name}`;
      color = COLORS[t.n];
    }
    el.textContent = text;
    el.style.color = color;
    const queue = data.waiting ? ` | ${data.waiting} agent(s) in the queue` : "";
    setText("round-info", data.round ? `Round ${data.round} | shots: ${data.moves}${queue}` : queue.slice(3));
  }

  draw() {
    const players = this.state ? this.state.players : [];
    [0, 1].forEach((i) => {
      const p = players[i];
      this.drawBoard(this.ctx[i], p ? p.ships : null, p ? p.incoming : null);
    });
  }

  drawBoard(ctx, ships, incoming) {
    const full = MARGIN + this.size * CELL;
    ctx.clearRect(0, 0, full, full);
    ctx.fillStyle = "#D8DEE9";
    ctx.font = "12px monospace";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (let i = 0; i < this.size; i++) {
      ctx.fillText(i, MARGIN + i * CELL + CELL / 2, MARGIN / 2); // x (column)
      ctx.fillText(i, MARGIN / 2, MARGIN + i * CELL + CELL / 2); // y (row)
    }
    for (let y = 0; y < this.size; y++) {
      for (let x = 0; x < this.size; x++) {
        const cx = MARGIN + x * CELL;
        const cy = MARGIN + y * CELL;
        ctx.fillStyle = "#5E81AC";
        ctx.fillRect(cx, cy, CELL, CELL);
        ctx.strokeStyle = "#81A1C1";
        ctx.strokeRect(cx, cy, CELL, CELL);
        if (ships && ships[y][x] !== 0) {
          ctx.fillStyle = "#4C566A";
          ctx.fillRect(cx + 4, cy + 4, CELL - 8, CELL - 8);
        }
        if (incoming && incoming[y][x] !== 0) {
          ctx.beginPath();
          ctx.arc(cx + CELL / 2, cy + CELL / 2, CELL / 3, 0, Math.PI * 2);
          ctx.fillStyle = incoming[y][x] === 2 ? "#BF616A" : "#ECEFF4";
          ctx.fill();
          ctx.strokeStyle = "rgba(0,0,0,0.5)";
          ctx.lineWidth = 2;
          ctx.stroke();
          ctx.lineWidth = 1;
        }
      }
    }
  }
}

new App();
