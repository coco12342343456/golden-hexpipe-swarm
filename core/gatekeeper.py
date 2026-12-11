"""Per-lane 3-Layer Gatekeeper, Watchdog, and 3 Sentinels."""

from __future__ import annotations

from dataclasses import dataclass
from .wire_protocol import (
    FRAME_SIZE,
    OP_EMERGENCY_HALT,
    OP_PROCEDURAL_AUDIO,
    OP_VFX_PULSE_TRIGGER,
    OP_WATCHDOG_LOCK,
    PRIVILEGED_OPCODES,
    WHITELIST_OPCODES,
    HexFrame,
    clamp_param,
    unpack_frame,
)

MIN_INTERVAL_SEC = 0.075
MAX_DELTA = 512
MAX_REPEAT_FRAMES = 15
FRAME_BUDGET_MS = 16.6
WATCHDOG_TRIP_LIMIT = 3


@dataclass(slots=True)
class GateResult:
    accepted: bool
    reason: str
    frame: HexFrame | None = None


class LaneGatekeeper:
    """Independent 3-layer gatekeeper dedicated to one pipe/lane."""

    def __init__(self, lane_id: int) -> None:
        self.lane_id = lane_id
        self.locked = False
        self.violations = 0
        self.last_ts = -1.0
        self.last_param_a = 0
        self.last_param_b = 0
        self.last_raw: bytes | None = None
        self.repeat_count = 0

    def reset_lock(self, trusted_host: bool) -> bool:
        if not trusted_host:
            return False
        self.locked = False
        self.violations = 0
        return True

    def _record_violation(self, reason: str) -> GateResult:
        self.violations += 1
        if self.violations >= WATCHDOG_TRIP_LIMIT:
            self.locked = True
            return GateResult(False, f"WATCHDOG_LOCK: {reason}")
        return GateResult(False, reason)

    def ingest(
        self,
        raw: bytes,
        timestamp: float,
        *,
        trusted_host: bool = False,
        frame_time_ms: float = 8.0,
    ) -> GateResult:
        # Layer 1: Frame & Rate Gate
        if len(raw) != FRAME_SIZE:
            return self._record_violation("BAD_LENGTH")
        if timestamp < 0.0:
            return self._record_violation("NEGATIVE_TS")
        if self.last_ts >= 0.0:
            if timestamp < self.last_ts:
                return self._record_violation("NON_MONOTONIC_TS")
            if (timestamp - self.last_ts) < MIN_INTERVAL_SEC:
                return GateResult(False, "RATE_LIMITED")

        # Layer 2: Whitelist, Privilege & XOR Guard
        try:
            frame = unpack_frame(raw)
        except ValueError:
            return self._record_violation("BAD_CHECKSUM")

        if frame.opcode not in WHITELIST_OPCODES:
            return self._record_violation("OPCODE_DENIED")
        if frame.opcode in PRIVILEGED_OPCODES and not trusted_host:
            return self._record_violation("PRIVILEGE_DENIED")

        # Layer 3: Deterministic Kill-Switch
        if frame.opcode in (OP_EMERGENCY_HALT, OP_WATCHDOG_LOCK):
            self.locked = True
            self.last_param_a = 0
            self.last_param_b = 0
            self.last_ts = timestamp
            return GateResult(True, "HALT_LOCKED", frame)

        if self.locked:
            return GateResult(False, "LANE_LOCKED")

        # Sentinel 1: Pattern Entropy Guard
        if raw == self.last_raw:
            self.repeat_count += 1
            if self.repeat_count > MAX_REPEAT_FRAMES:
                return self._record_violation("ENTROPY_QUARANTINE")
        else:
            self.last_raw = raw
            self.repeat_count = 1

        # Sentinel 2: Core State Load Shedding
        if frame_time_ms > FRAME_BUDGET_MS and frame.opcode in (
            OP_VFX_PULSE_TRIGGER,
            OP_PROCEDURAL_AUDIO,
        ):
            return GateResult(False, "LOAD_SHED")

        # Sentinel 3: Delta-Velocity Slew Clamp
        pa = clamp_param(frame.param_a)
        pb = clamp_param(frame.param_b)
        if self.last_ts >= 0.0:
            pa = max(self.last_param_a - MAX_DELTA, min(self.last_param_a + MAX_DELTA, pa))
            pb = max(self.last_param_b - MAX_DELTA, min(self.last_param_b + MAX_DELTA, pb))

        self.last_param_a = pa
        self.last_param_b = pb
        self.last_ts = timestamp
        self.violations = 0

        clamped = HexFrame(frame.opcode, pa, pb, frame.checksum)
        return GateResult(True, "OK", clamped)
