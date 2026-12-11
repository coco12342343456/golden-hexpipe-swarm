"""Interactive CLI for Commander K ('ผู้ไร้นามสีทอง + 6 ท่อ Local AI')."""

from __future__ import annotations

import argparse
import sys

from council.golden_commander import GoldenCommander
from council.local_llm_bridge import DEFAULT_MODEL, LANE_PROFILES, GoldenLocalBridge


def pick_lane_by_keywords(prompt: str) -> int:
    """Fast local keyword router for text prompts (zero extra RAM)."""
    p = prompt.lower()
    if any(k in p for k in ("bug", "fix", "error", "debug", "แก้", "บัค")):
        return 4  # Medic
    if any(k in p for k in ("safe", "guard", "security", "protect", "ป้องกัน", "ปลอดภัย")):
        return 3  # Guardian
    if any(k in p for k in ("plan", "strategy", "boss", "แผน", "กลยุทธ์")):
        return 0  # Tactician
    if any(k in p for k in ("fast", "quick", "speed", "เร็ว", "ด่วน")):
        return 1  # Speedster
    if any(k in p for k in ("rule", "control", "order", "คุม", "กฎ")):
        return 2  # Controller
    return 5  # Striker (default action/code)


def print_status(cmd: GoldenCommander) -> None:
    print("=== Golden Council Status ===")
    for lane in cmd.lanes:
        name = LANE_PROFILES[lane.lane_id][0]
        state = "LOCKED (Collar)" if lane.gatekeeper.locked else "HEALTHY"
        print(f"  Lane {lane.lane_id} [{name:<10}] : {state}")


def run_once(bridge: GoldenLocalBridge, prompt: str, *, swarm: bool) -> None:
    lead = pick_lane_by_keywords(prompt)
    res = bridge.ask_council(prompt, topic="cli", swarm=swarm, lead_lane=lead)
    print(f"[{res['mode']} | model={res['model']} | lanes={res['active_lanes']}]")
    for k, v in res["responses"].items():
        print(f"  [{k}] {v}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Golden Commander CLI (8GB-RAM Local AI)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Local Ollama model name")
    parser.add_argument("--once", default=None, help="Run a single prompt and exit")
    parser.add_argument("--swarm", action="store_true", help="Use All-6 Swarm mode with --once")
    args = parser.parse_args()

    cmd = GoldenCommander(seed=42)
    bridge = GoldenLocalBridge(cmd, model=args.model, max_tokens=120, dry_run=False)

    if args.once:
        run_once(bridge, args.once, swarm=args.swarm)
        return

    print("==============================================")
    print(f" Golden Commander CLI | Model: {args.model}")
    print(" Commands: /swarm <msg>, /status, /recover <id>, /quit")
    print("==============================================")

    while True:
        try:
            line = input("\nCommander K > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nStanding down.")
            break
        if not line:
            continue
        if line in ("/quit", "/exit"):
            print("Standing down.")
            break
        if line == "/status":
            print_status(cmd)
            continue
        if line.startswith("/recover "):
            try:
                lid = int(line.split()[1])
                ok = cmd.recover_lane(lid, trusted_host=True)
                print(f"Recover Lane {lid}: {'OK' if ok else 'FAILED'}")
            except (ValueError, IndexError):
                print("Usage: /recover <0-5>")
            continue
        if line.startswith("/swarm "):
            run_once(bridge, line[7:].strip(), swarm=True)
            continue

        run_once(bridge, line, swarm=False)


if __name__ == "__main__":
    main()
