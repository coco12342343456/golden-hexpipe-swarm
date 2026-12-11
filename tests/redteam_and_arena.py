"""Red-Team Security Suite + Arena Battle: Old 1-Pipe vs New 6-Lane Golden Council."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.gatekeeper import LaneGatekeeper
from core.luau_bridge import export_luau_module
from core.wire_protocol import (
    OP_EMERGENCY_HALT,
    OP_SPATIAL_NODE_SYNC,
    OP_VFX_PULSE_TRIGGER,
    pack_frame,
)
from council.anonymous_lane import AnonymousLane
from council.golden_commander import GoldenCommander
from council.moe_trainer import train_council_simultaneously
from council.snapshot import load_snapshot, save_snapshot
from main_demo import build_context_dataset


def run_redteam_suite() -> None:
    print("=== [PART 1] RED-TEAM SECURITY & FAULT-TOLERANCE SUITE ===")
    gk = LaneGatekeeper(lane_id=0)

    # 1. Bad length
    assert not gk.ingest(b"\x01\x02", 1.0).accepted, "Should reject bad length"
    # 2. Bad checksum
    bad = bytearray(pack_frame(OP_SPATIAL_NODE_SYNC, 100, 200))
    bad[5] ^= 0xFF
    assert not gk.ingest(bytes(bad), 1.1).accepted, "Should reject bad checksum"
    # 3. Unauthorized privileged opcode (0x00) -> trips Watchdog on 3rd violation
    halt = pack_frame(OP_EMERGENCY_HALT, 0, 0)
    r3 = gk.ingest(halt, 1.2, trusted_host=False)
    assert not r3.accepted and "WATCHDOG_LOCK" in r3.reason, f"Expected Watchdog lock, got {r3.reason}"
    assert gk.locked, "Lane should be locked after 3 violations"
    # 4. Untrusted reset must fail; trusted reset must succeed
    assert not gk.reset_lock(trusted_host=False)
    assert gk.reset_lock(trusted_host=True) and not gk.locked
    # 5. Rate-limit flood (< 0.075s)
    ok_frame = pack_frame(OP_SPATIAL_NODE_SYNC, 500, 500)
    assert gk.ingest(ok_frame, 2.0).accepted
    assert gk.ingest(ok_frame, 2.02).reason == "RATE_LIMITED"
    # 6. Load shedding when frame_time_ms > 16.6ms
    vfx = pack_frame(OP_VFX_PULSE_TRIGGER, 100, 100)
    assert gk.ingest(vfx, 2.2, frame_time_ms=20.0).reason == "LOAD_SHED"
    # 7. Entropy spam (> 15 identical frames)
    gk_ent = LaneGatekeeper(lane_id=1)
    spam = pack_frame(OP_SPATIAL_NODE_SYNC, 333, 444)
    quarantined = False
    for i in range(18):
        res = gk_ent.ingest(spam, 10.0 + i * 0.1)
        if "ENTROPY_QUARANTINE" in res.reason:
            quarantined = True
            break
    assert quarantined, "Should quarantine >15 identical frames"

    # 8. Snapshot Save/Load & Luau Bridge
    ds = build_context_dataset()
    cmd = GoldenCommander(seed=42)
    train_council_simultaneously(cmd, ds, epochs=90)

    with tempfile.TemporaryDirectory() as tmp:
        snap_path = Path(tmp) / "council.json"
        luau_path = Path(tmp) / "GoldenCouncilBridge.luau"
        size_bytes = save_snapshot(cmd, snap_path)
        restored = load_snapshot(snap_path)
        luau_code = export_luau_module(cmd, luau_path)
        assert "GoldenCouncilBridge.RouterWeights" in luau_code
        assert restored.route_scores(ds[0].features) == cmd.route_scores(ds[0].features)
        print(f"  [PASS] All 7 Gatekeeper attacks blocked | Snapshot={size_bytes} B | Luau Bridge OK")


def run_arena_battle() -> None:
    print("\n=== [PART 2] ARENA BATTLE: OLD 1-PIPE vs NEW 6-LANE GOLDEN COUNCIL ===")
    ds = build_context_dataset()

    # --- Train Old 1-Pipe (Single Brain, Single Gatekeeper) ---
    old_pipe = AnonymousLane(lane_id=0, seed=42)
    for _ in range(120):
        for s in ds:
            old_pipe.train_step(s.features, s.target, lr=0.18)
    old_pipe.sync_compression(standby=False)

    # --- Train New 6-Lane Golden Council ---
    new_council = GoldenCommander(seed=42)
    train_council_simultaneously(new_council, ds, epochs=120)

    # Round 1: Multi-Context Action Accuracy (after 1.58-bit compression)
    old_errs: list[float] = []
    new_errs: list[float] = []
    for idx, s in enumerate(ds):
        ts = 1.0 + idx * 0.10
        oa, ob, _ = old_pipe.forward(s.features, use_compressed=True)
        old_errs.append((abs(oa - s.target[0]) + abs(ob - s.target[1])) / 2)

        dec = new_council.command(s.features, s.topic, timestamp=ts, threat_level=0.25)
        na, nb = dec.fused_params[0] / 4096.0, dec.fused_params[1] / 4096.0
        new_errs.append((abs(na - s.target[0]) + abs(nb - s.target[1])) / 2)

    old_acc = (1.0 - sum(old_errs) / len(old_errs)) * 100
    new_acc = (1.0 - sum(new_errs) / len(new_errs)) * 100

    # Round 2: Simultaneous 6-Command Burst in 1 Tick (t = 5.0s)
    old_burst_ok = 0
    for s in ds:
        out = old_pipe.act(s.features, s.topic, timestamp=5.0)
        if out.gate_result.accepted:
            old_burst_ok += 1

    new_burst_dec = new_council.command(ds[-1].features, "boss_burst", timestamp=5.0, threat_level=0.95)
    new_burst_ok = sum(1 for o in new_burst_dec.lane_outputs if o.gate_result.accepted)

    # Round 3: Sabotage Test (Poison 1 Pipe with 3 bad frames -> Watchdog Lock)
    poison = b"\xFF\x00"
    for t in (6.0, 6.1, 6.2):
        old_pipe.gatekeeper.ingest(poison, t)
        new_council.lanes[3].gatekeeper.ingest(poison, t)

    old_alive = old_pipe.act(ds[0].features, ds[0].topic, timestamp=7.0).gate_result.accepted
    new_survive_dec = new_council.command(ds[0].features, ds[0].topic, timestamp=7.0, threat_level=0.90)
    new_alive = len(new_survive_dec.active_lanes) == 5 and all(
        o.gate_result.accepted for o in new_survive_dec.lane_outputs
    )
    recovered = new_council.recover_lane(3, trusted_host=True)

    print(f"  Round 1 [Multi-Context Accuracy] : Old 1-Pipe = {old_acc:5.1f}% | New 6-Lane = {new_acc:5.1f}%")
    print(f"  Round 2 [1-Tick Burst Capacity]  : Old 1-Pipe = {old_burst_ok}/6    | New 6-Lane = {new_burst_ok}/6")
    print(f"  Round 3 [Sabotage Survival]      : Old 1-Pipe = {'ALIVE' if old_alive else 'DEAD '}  | New 6-Lane = {'SURVIVED (5/6) + RECOVERED' if (new_alive and recovered) else 'FAIL'}")

    assert new_acc > old_acc, f"Expected 6-Lane ({new_acc:.1f}%) > 1-Pipe ({old_acc:.1f}%)"
    assert new_burst_ok == 6 and old_burst_ok == 1
    assert (not old_alive) and new_alive and recovered
    print("\n  >>> VERDICT: NEW 6-LANE GOLDEN COUNCIL WINS 3 - 0! <<<")


if __name__ == "__main__":
    run_redteam_suite()
    run_arena_battle()
