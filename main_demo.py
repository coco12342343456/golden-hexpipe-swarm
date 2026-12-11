"""End-to-end demo: Simultaneous Training -> Relay Mode (1v1) -> Overdrive Swarm (All 6)."""

from __future__ import annotations

from council.golden_commander import GoldenCommander
from council.moe_trainer import TrainingSample, train_council_simultaneously


def build_context_dataset() -> list[TrainingSample]:
    """6 distinct combat/operational contexts; lanes self-specialize without manual labels."""
    return [
        TrainingSample("shield_guard",   [1.0, 0.0, 0.0, 0.0, 0.0, 0.0], (0.15, 0.90)),
        TrainingSample("rapid_strike",   [0.0, 1.0, 0.0, 0.0, 0.0, 0.0], (0.95, 0.20)),
        TrainingSample("evasion_dash",   [0.0, 0.0, 1.0, 0.0, 0.0, 0.0], (0.80, 0.85)),
        TrainingSample("crowd_control",  [0.0, 0.0, 0.0, 1.0, 0.0, 0.0], (0.50, 0.75)),
        TrainingSample("heal_support",   [0.0, 0.0, 0.0, 0.0, 1.0, 0.0], (0.25, 0.45)),
        TrainingSample("boss_counter",   [0.0, 0.0, 0.0, 0.0, 0.0, 1.0], (0.90, 0.95)),
    ]


def main() -> None:
    commander = GoldenCommander(seed=42)
    samples = build_context_dataset()

    print("=== 1. Simultaneous MoE Training (6 Lanes + Golden Commander) ===")
    specialties = train_council_simultaneously(commander, samples, epochs=90)
    for lane_id, spec in specialties.items():
        lane = commander.lanes[lane_id]
        print(
            f"  Lane {lane_id} -> emerged specialty: {spec:<15} "
            f"| standby={lane.compressed.mode} ({lane.compressed.compression_ratio:.1f}x)"
        )

    print("\n=== 2. Relay Mode (1-on-1 Tag-Team, Normal Threat) ===")
    ts = 1.0
    for sample in samples[:3]:
        decision = commander.command(
            sample.features, sample.topic, timestamp=ts, threat_level=0.30
        )
        lead = decision.lane_outputs[0]
        print(
            f"  [{sample.topic:<14}] mode={decision.mode:<11} "
            f"active={decision.active_lanes} "
            f"params={decision.fused_params} "
            f"conf={lead.confidence:.2f} "
            f"wire={decision.fused_frame.hex()}"
        )
        ts += 0.10  # Respects 0.075s per-lane rate gate

    print("\n=== 3. Overdrive Swarm Mode (Boss Crisis: All 6 Lanes Strike Together) ===")
    boss_sample = samples[-1]
    decision = commander.command(
        boss_sample.features, boss_sample.topic, timestamp=ts, threat_level=0.92
    )
    print(
        f"  [{boss_sample.topic:<14}] mode={decision.mode:<11} "
        f"active={decision.active_lanes} "
        f"fused_params={decision.fused_params} "
        f"wire={decision.fused_frame.hex()}"
    )
    for out in decision.lane_outputs:
        print(
            f"    -> Lane {out.lane_id}: {out.gate_result.reason:<4} "
            f"mode={out.mode:<13} conf={out.confidence:.2f} "
            f"frame={out.raw_frame.hex()}"
        )


if __name__ == "__main__":
    main()
