"""Golden Commander ('ผู้ไร้นามสีทอง'): Orchestrates 6 Anonymous Lanes in Relay or Swarm mode."""

from __future__ import annotations

import math
from dataclasses import dataclass

from core.context_memory import ZeroGCContextMemory
from core.wire_protocol import OP_SPATIAL_NODE_SYNC, pack_frame
from .anonymous_lane import INPUT_DIM, AnonymousLane, LaneOutput

NUM_LANES = 6
SWARM_THREAT_THRESHOLD = 0.80
SWARM_CONFIDENCE_FLOOR = 0.20


@dataclass(slots=True)
class CouncilDecision:
    mode: str  # "RELAY_1V1" or "SWARM_ALL_6"
    active_lanes: list[int]
    fused_frame: bytes
    fused_params: tuple[int, int]
    lane_outputs: list[LaneOutput]
    recalled_context: list[str]


class GoldenCommander:
    """The Golden Anonymous ('พี่ใหญ่') commanding 6 specialized pipes."""

    def __init__(self, seed: int = 42) -> None:
        self.lanes = [AnonymousLane(lane_id=i, seed=seed + i * 17) for i in range(NUM_LANES)]
        self.shared_memory = ZeroGCContextMemory(max_slots=256, hot_window=6)

        # Lightweight gating weights: 6 lanes x INPUT_DIM
        self.router_weights: list[list[float]] = [
            [0.1 if i == lane else 0.0 for i in range(INPUT_DIM)]
            for lane in range(NUM_LANES)
        ]

    def route_scores(self, features: list[float]) -> list[float]:
        """Compute softmax routing probabilities across the 6 lanes."""
        logits = [
            sum(w * x for w, x in zip(self.router_weights[lane], features))
            for lane in range(NUM_LANES)
        ]
        m = max(logits)
        exps = [math.exp(v - m) for v in logits]
        total = sum(exps)
        return [e / total for e in exps]

    def update_router(self, features: list[float], winning_lane: int, lr: float = 0.15) -> None:
        """Reinforce router to send similar contexts to the winning specialist."""
        probs = self.route_scores(features)
        for lane in range(NUM_LANES):
            target = 1.0 if lane == winning_lane else 0.0
            grad = target - probs[lane]
            for i in range(INPUT_DIM):
                self.router_weights[lane][i] += lr * grad * features[i]

    def recover_lane(self, lane_id: int, *, trusted_host: bool = True) -> bool:
        """Trusted-host recovery for a Watchdog-locked lane."""
        if not (0 <= lane_id < NUM_LANES):
            return False
        ok = self.lanes[lane_id].gatekeeper.reset_lock(trusted_host)
        if ok:
            self.shared_memory.record(
                "recovery", f"RECOVERED lane={lane_id}", priority=13, pinned=True
            )
        return ok

    def healthy_lane_ids(self) -> list[int]:
        return [lane.lane_id for lane in self.lanes if not lane.gatekeeper.locked]

    def command(
        self,
        features: list[float],
        topic: str,
        timestamp: float,
        *,
        threat_level: float = 0.2,
        frame_time_ms: float = 8.0,
    ) -> CouncilDecision:
        """Decide between 1-on-1 Relay Mode and All-6 Swarm Overdrive (with Fault Tolerance)."""
        recalled = self.shared_memory.recall(topic, top_k=2)
        probs = self.route_scores(features)
        healthy = self.healthy_lane_ids()

        if not healthy:
            # Total lockdown fallback
            halt_frame = pack_frame(OP_SPATIAL_NODE_SYNC, 0, 0)
            return CouncilDecision(
                mode="ALL_LOCKED",
                active_lanes=[],
                fused_frame=halt_frame,
                fused_params=(0, 0),
                lane_outputs=[],
                recalled_context=recalled,
            )

        lead_lane = max(healthy, key=lambda i: probs[i])

        # First, check if threat is already critical -> immediate Swarm of all healthy lanes
        trigger_swarm = threat_level >= SWARM_THREAT_THRESHOLD

        if not trigger_swarm:
            # Relay Mode: wake only the lead healthy specialist; keep others in 1-bit standby
            for i, lane in enumerate(self.lanes):
                if i != lead_lane:
                    lane.sync_compression(standby=True, threat_level=threat_level)

            lead_out = self.lanes[lead_lane].act(
                features, topic, timestamp, threat_level=threat_level, frame_time_ms=frame_time_ms
            )

            # Fallback: if lead lane's confidence is too low or rejected, escalate to Swarm!
            if lead_out.confidence >= SWARM_CONFIDENCE_FLOOR and lead_out.gate_result.accepted:
                f = lead_out.gate_result.frame
                params = (f.param_a, f.param_b) if f else (0, 0)
                self.shared_memory.record(
                    topic, f"RELAY lane={lead_lane} params={params}", priority=9
                )
                return CouncilDecision(
                    mode="RELAY_1V1",
                    active_lanes=[lead_lane],
                    fused_frame=lead_out.raw_frame,
                    fused_params=params,
                    lane_outputs=[lead_out],
                    recalled_context=recalled,
                )

        # Overdrive / Swarm Mode: All healthy Anonymous Lanes strike simultaneously!
        outputs: list[LaneOutput] = []
        weighted_a = 0.0
        weighted_b = 0.0
        weight_sum = 0.0

        for lane_id in healthy:
            lane = self.lanes[lane_id]
            out = lane.act(
                features, topic, timestamp, threat_level=threat_level, frame_time_ms=frame_time_ms
            )
            outputs.append(out)
            if out.gate_result.accepted and out.gate_result.frame is not None:
                w = out.confidence * (0.5 + probs[lane.lane_id])
                weighted_a += out.gate_result.frame.param_a * w
                weighted_b += out.gate_result.frame.param_b * w
                weight_sum += w

        if weight_sum > 0.0:
            fused_a = int(round(weighted_a / weight_sum))
            fused_b = int(round(weighted_b / weight_sum))
        else:
            fused_a, fused_b = 0, 0

        fused_frame = pack_frame(OP_SPATIAL_NODE_SYNC, fused_a, fused_b)
        mode_name = "SWARM_ALL_6" if len(healthy) == NUM_LANES else f"SWARM_SURVIVAL_{len(healthy)}"
        self.shared_memory.record(
            topic,
            f"{mode_name} threat={threat_level:.2f} fused=({fused_a},{fused_b})",
            priority=14,
            pinned=True,
        )
        return CouncilDecision(
            mode=mode_name,
            active_lanes=healthy,
            fused_frame=fused_frame,
            fused_params=(fused_a, fused_b),
            lane_outputs=outputs,
            recalled_context=recalled,
        )
