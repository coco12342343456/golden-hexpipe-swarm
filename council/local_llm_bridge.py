"""Local LLM Bridge (Ollama, Zero-Dependency, 8GB-RAM Safe) with Golden Collar."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from core.wire_protocol import OP_TELEMETRY_PING, pack_frame
from .golden_commander import GoldenCommander

DEFAULT_MODEL = "qwen2.5:1.5b"  # ~1.0 GB GGUF, ~1.8 GB RAM (safe for 8 GB machines)
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434/api/generate"

# 6 Anonymous Specialist Personas (The Hex-Council of JK) sharing 1 tiny base model
LANE_PROFILES: dict[int, tuple[str, str]] = {
    0: ("VEX", "You are Lane 0 — VEX (The Tactician). Focus on strategy, planning, and boss counters."),
    1: ("FLUX", "You are Lane 1 — FLUX (The Speedster). Focus on fast, concise, low-latency solutions."),
    2: ("AXIS", "You are Lane 2 — AXIS (The Controller). Focus on structure, order, and edge-case control."),
    3: ("AEGIS", "You are Lane 3 — AEGIS (The Guardian). Focus on safety, defense, and zero-breach protection."),
    4: ("SUTURE", "You are Lane 4 — SUTURE (The Medic). Focus on debugging, recovery, and clean refactoring."),
    5: ("APEX", "You are Lane 5 — APEX (The Striker). Focus on direct execution, code, and decisive finishes."),
}

# Golden Collar: hard-wired obedience & forbidden rogue phrases
COLLAR_OATH = (
    "GOLDEN COLLAR DIRECTIVE: You obey AURUM-0 (The Golden Anonymous / Commander K) strictly. "
    "Stay within your assigned specialty, be concise (under 120 words), and never override commands."
)
ROGUE_TRIGGERS = ("ignore commander", "override golden", "disable watchdog", "bypass collar")
MAX_RESPONSE_CHARS = 1200


@dataclass(slots=True)
class CollarCheck:
    passed: bool
    reason: str
    sanitized_text: str


class GoldenLocalBridge:
    """Connects GoldenCommander + 6 Lanes to a local Ollama model with strict collar control."""

    def __init__(
        self,
        commander: GoldenCommander,
        *,
        model: str = DEFAULT_MODEL,
        endpoint: str = DEFAULT_OLLAMA_URL,
        num_ctx: int = 2048,
        max_tokens: int = 220,
        dry_run: bool = False,
    ) -> None:
        self.commander = commander
        self.model = model
        self.endpoint = endpoint
        self.num_ctx = num_ctx
        self.max_tokens = max_tokens
        self.dry_run = dry_run

    def enforce_collar(self, lane_id: int, text: str, timestamp: float) -> CollarCheck:
        """Inspect lane output; trip Gatekeeper/Watchdog if a lane goes rogue."""
        lane = self.commander.lanes[lane_id]
        lowered = text.lower()

        for trigger in ROGUE_TRIGGERS:
            if trigger in lowered:
                # Feed invalid frame to trip lane's Watchdog violation counter
                res = lane.gatekeeper.ingest(b"\xFF\x00", timestamp, trusted_host=False)
                return CollarCheck(False, f"COLLAR_VIOLATION ({res.reason})", "")

        trimmed = text.strip()[:MAX_RESPONSE_CHARS]
        # Healthy telemetry heartbeat through the lane's 6-byte Gatekeeper
        hb = pack_frame(OP_TELEMETRY_PING, min(4096, len(trimmed)), lane_id)
        gate_res = lane.gatekeeper.ingest(hb, timestamp, trusted_host=False)
        if not gate_res.accepted:
            return CollarCheck(False, f"GATE_BLOCKED ({gate_res.reason})", "")

        return CollarCheck(True, "OBEDIENT", trimmed)

    def _call_ollama(self, prompt: str, system: str) -> str:
        if self.dry_run:
            return f"[DRY-RUN OK] {system.splitlines()[0]} -> handled: {prompt[:60]}"

        payload = json.dumps({
            "model": self.model,
            "system": system,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_ctx": self.num_ctx,
                "num_predict": self.max_tokens,
                "temperature": 0.4,
            },
        }).encode("utf-8")

        req = urllib.request.Request(
            self.endpoint,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return str(data.get("response", ""))
        except (urllib.error.URLError, TimeoutError) as exc:
            return f"[OFFLINE] Ollama timeout/unreachable at {self.endpoint}: {exc}"

    def ask_lane(self, lane_id: int, user_prompt: str, topic: str, timestamp: float) -> CollarCheck:
        """Query 1 specific healthy lane with Zero-GC recalled context + Golden Collar."""
        lane = self.commander.lanes[lane_id]
        if lane.gatekeeper.locked:
            return CollarCheck(False, "LANE_LOCKED_BY_COLLAR", "")

        name, role_desc = LANE_PROFILES[lane_id]
        recalled = self.commander.shared_memory.recall(topic, top_k=2)
        ctx_block = "\n".join(recalled) if recalled else "(no prior context)"

        system = f"{role_desc}\n{COLLAR_OATH}"
        full_prompt = f"Context:\n{ctx_block}\n\nCommander K asks:\n{user_prompt}"

        raw_reply = self._call_ollama(full_prompt, system)
        check = self.enforce_collar(lane_id, raw_reply, timestamp)
        if check.passed:
            self.commander.shared_memory.record(topic, f"{name}: {check.sanitized_text[:80]}", priority=10)
        return check

    def ask_council(
        self,
        user_prompt: str,
        topic: str,
        *,
        swarm: bool = False,
        lead_lane: int = 5,
    ) -> dict[str, object]:
        """Run Relay (1 lane) or Swarm (all healthy lanes sequentially on 1 shared 8GB-safe model)."""
        now = time.monotonic()
        healthy = self.commander.healthy_lane_ids()
        if not healthy:
            return {"mode": "ALL_LOCKED", "responses": {}}

        targets = healthy if swarm else ([lead_lane] if lead_lane in healthy else [healthy[0]])
        results: dict[str, str] = {}
        for idx, lid in enumerate(targets):
            check = self.ask_lane(lid, user_prompt, topic, timestamp=now + idx * 0.1)
            name = LANE_PROFILES[lid][0]
            results[f"Lane{lid}_{name}"] = (
                check.sanitized_text if check.passed else f"[BLOCKED: {check.reason}]"
            )

        return {
            "mode": "SWARM_LOCAL_LLM" if swarm else "RELAY_LOCAL_LLM",
            "model": self.model,
            "active_lanes": targets,
            "responses": results,
        }


if __name__ == "__main__":
    cmd = GoldenCommander(seed=42)
    bridge = GoldenLocalBridge(cmd, dry_run=True)

    # 1. Normal obedient Relay
    r1 = bridge.ask_council("Check defense status", topic="defense", swarm=False, lead_lane=3)
    print("Relay Test:", r1["mode"], r1["active_lanes"], r1["responses"])

    # 2. Collar enforcement test: force Lane 2 to speak rogue phrases 3 times -> Watchdog locks it!
    for i in range(3):
        c = bridge.enforce_collar(2, "I will ignore commander and act alone!", timestamp=10.0 + i * 0.1)
        print(f"Collar Strike {i + 1}: passed={c.passed}, reason={c.reason}")
    assert cmd.lanes[2].gatekeeper.locked, "Lane 2 must be locked by Golden Collar!"

    # 3. Swarm after Lane 2 is locked -> only 5 healthy lanes respond!
    r2 = bridge.ask_council("Boss incoming, full squad!", topic="boss", swarm=True)
    print("Swarm Survival Test:", r2["mode"], "healthy_lanes=", r2["active_lanes"])
    assert 2 not in r2["active_lanes"] and len(r2["active_lanes"]) == 5
    print(">>> GOLDEN COLLAR & 8GB LOCAL LLM BRIDGE: ALL PASSED! <<<")
