"""Single Anonymous Lane (1 of 6 Pipes) with tiny neural policy & auto compression."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from core.context_memory import ZeroGCContextMemory
from core.gatekeeper import GateResult, LaneGatekeeper
from core.param_compressor import CompressedWeights, compress_weights, decompress_weights
from core.wire_protocol import MAX_PARAM, OP_SPATIAL_NODE_SYNC, pack_frame

INPUT_DIM = 6
HIDDEN_DIM = 8
OUTPUT_DIM = 2  # (param_a_norm, param_b_norm)


@dataclass(slots=True)
class LaneOutput:
    lane_id: int
    mode: str
    confidence: float
    raw_frame: bytes
    gate_result: GateResult
    compression_ratio: float


class AnonymousLane:
    """One anonymous specialist living inside 1 of the 6 HexPipe lanes."""

    def __init__(self, lane_id: int, seed: int) -> None:
        self.lane_id = lane_id
        self.rng = random.Random(seed)
        self.gatekeeper = LaneGatekeeper(lane_id)
        self.memory = ZeroGCContextMemory(max_slots=64, hot_window=4)

        # Tiny MLP: (INPUT_DIM -> HIDDEN_DIM -> OUTPUT_DIM)
        # Flattened into a single weight list for clean 1.58-bit / 1-bit compression
        self.w1_size = INPUT_DIM * HIDDEN_DIM
        self.b1_size = HIDDEN_DIM
        self.w2_size = HIDDEN_DIM * OUTPUT_DIM
        self.b2_size = OUTPUT_DIM
        total = self.w1_size + self.b1_size + self.w2_size + self.b2_size

        self.weights: list[float] = [self.rng.uniform(-0.6, 0.6) for _ in range(total)]
        self.standby = True
        self.compressed: CompressedWeights = compress_weights(self.weights, standby=True)

        # Track emergent specialization automatically during training
        self.win_counts: dict[str, int] = {}

    def sync_compression(self, *, standby: bool, threat_level: float = 0.0) -> None:
        self.standby = standby
        self.compressed = compress_weights(
            self.weights, standby=standby, threat_level=threat_level
        )

    def _unpack_layers(self, flat: list[float]):
        p0 = 0
        p1 = p0 + self.w1_size
        p2 = p1 + self.b1_size
        p3 = p2 + self.w2_size
        return flat[p0:p1], flat[p1:p2], flat[p2:p3], flat[p3:]

    def forward(self, features: list[float], *, use_compressed: bool = True) -> tuple[float, float, float]:
        """Return (out_a in [0,1], out_b in [0,1], confidence in [0,1])."""
        flat = decompress_weights(self.compressed) if use_compressed else self.weights
        w1, b1, w2, b2 = self._unpack_layers(flat)

        hidden = [0.0] * HIDDEN_DIM
        for h in range(HIDDEN_DIM):
            acc = b1[h]
            base = h * INPUT_DIM
            for i in range(INPUT_DIM):
                acc += w1[base + i] * features[i]
            hidden[h] = math.tanh(acc)

        outs = [0.0] * OUTPUT_DIM
        for o in range(OUTPUT_DIM):
            acc = b2[o]
            base = o * HIDDEN_DIM
            for h in range(HIDDEN_DIM):
                acc += w2[base + h] * hidden[h]
            outs[o] = 1.0 / (1.0 + math.exp(-max(-10.0, min(10.0, acc))))

        # Confidence proxy: how decisively hidden activations fire
        energy = sum(abs(v) for v in hidden) / HIDDEN_DIM
        confidence = max(0.05, min(0.99, energy))
        return outs[0], outs[1], confidence

    def act(
        self,
        features: list[float],
        topic: str,
        timestamp: float,
        *,
        threat_level: float = 0.0,
        frame_time_ms: float = 8.0,
    ) -> LaneOutput:
        """Wake lane, infer with compressed weights, and emit a guarded 6-byte frame."""
        self.sync_compression(standby=False, threat_level=threat_level)
        out_a, out_b, conf = self.forward(features, use_compressed=True)

        pa = int(out_a * MAX_PARAM)
        pb = int(out_b * MAX_PARAM)
        raw = pack_frame(OP_SPATIAL_NODE_SYNC, pa, pb)
        gate_res = self.gatekeeper.ingest(
            raw, timestamp, trusted_host=False, frame_time_ms=frame_time_ms
        )

        self.memory.record(topic, f"act=({pa},{pb}) conf={conf:.2f}", priority=10)
        return LaneOutput(
            lane_id=self.lane_id,
            mode=self.compressed.mode,
            confidence=conf,
            raw_frame=raw,
            gate_result=gate_res,
            compression_ratio=self.compressed.compression_ratio,
        )

    def train_step(self, features: list[float], target: tuple[float, float], lr: float) -> float:
        """Backprop one step on float master weights, returning MSE loss."""
        w1, b1, w2, b2 = self._unpack_layers(self.weights)

        hidden = [0.0] * HIDDEN_DIM
        for h in range(HIDDEN_DIM):
            acc = b1[h]
            base = h * INPUT_DIM
            for i in range(INPUT_DIM):
                acc += w1[base + i] * features[i]
            hidden[h] = math.tanh(acc)

        outs = [0.0] * OUTPUT_DIM
        for o in range(OUTPUT_DIM):
            acc = b2[o]
            base = o * HIDDEN_DIM
            for h in range(HIDDEN_DIM):
                acc += w2[base + h] * hidden[h]
            outs[o] = 1.0 / (1.0 + math.exp(-max(-10.0, min(10.0, acc))))

        # Output gradients
        d_out = [0.0] * OUTPUT_DIM
        loss = 0.0
        for o in range(OUTPUT_DIM):
            err = outs[o] - target[o]
            loss += err * err
            d_out[o] = 2.0 * err * outs[o] * (1.0 - outs[o])

        # Hidden gradients
        d_hidden = [0.0] * HIDDEN_DIM
        for h in range(HIDDEN_DIM):
            grad = 0.0
            for o in range(OUTPUT_DIM):
                grad += d_out[o] * w2[o * HIDDEN_DIM + h]
            d_hidden[h] = grad * (1.0 - hidden[h] * hidden[h])

        # Update W2, b2
        p_w2 = self.w1_size + self.b1_size
        p_b2 = p_w2 + self.w2_size
        for o in range(OUTPUT_DIM):
            self.weights[p_b2 + o] -= lr * d_out[o]
            base = o * HIDDEN_DIM
            for h in range(HIDDEN_DIM):
                self.weights[p_w2 + base + h] -= lr * d_out[o] * hidden[h]

        # Update W1, b1
        p_b1 = self.w1_size
        for h in range(HIDDEN_DIM):
            self.weights[p_b1 + h] -= lr * d_hidden[h]
            base = h * INPUT_DIM
            for i in range(INPUT_DIM):
                self.weights[base + i] -= lr * d_hidden[h] * features[i]

        return loss / OUTPUT_DIM

    def dominant_specialty(self) -> str:
        if not self.win_counts:
            return "unassigned"
        return max(self.win_counts.items(), key=lambda kv: kv[1])[0]
