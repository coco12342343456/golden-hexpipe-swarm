"""Simultaneous MoE + Competitive Specialization Trainer for the Golden Council."""

from __future__ import annotations

import random
from dataclasses import dataclass

from .golden_commander import NUM_LANES, GoldenCommander


@dataclass(frozen=True, slots=True)
class TrainingSample:
    topic: str
    features: list[float]
    target: tuple[float, float]


def train_council_simultaneously(
    commander: GoldenCommander,
    samples: list[TrainingSample],
    *,
    epochs: int = 80,
    lr_winner: float = 0.22,
    lr_support: float = 0.03,
    seed: int = 7,
) -> dict[int, str]:
    """Train all 6 lanes + Golden Commander simultaneously.

    Each sample is evaluated by all 6 lanes; the best-performing lane (with load
    balancing so no single lane monopolizes all contexts) wins the main gradient
    update and reinforces the Golden Commander's router.
    """
    rng = random.Random(seed)
    usage_counts = [0] * NUM_LANES

    for _epoch in range(epochs):
        order = list(samples)
        rng.shuffle(order)

        for sample in order:
            # Evaluate all 6 lanes simultaneously on this context
            losses: list[float] = []
            for lane in commander.lanes:
                pa, pb, _ = lane.forward(sample.features, use_compressed=False)
                mse = 0.5 * ((pa - sample.target[0]) ** 2 + (pb - sample.target[1]) ** 2)
                losses.append(mse)

            # Competitive winner with gentle load-balancing penalty
            avg_usage = sum(usage_counts) / NUM_LANES
            scores = [
                losses[i] + 0.015 * max(0.0, usage_counts[i] - avg_usage)
                for i in range(NUM_LANES)
            ]
            winner = min(range(NUM_LANES), key=lambda i: scores[i])
            usage_counts[winner] += 1

            # Winner gets strong specialization update; others get tiny cooperative update
            for i, lane in enumerate(commander.lanes):
                lr = lr_winner if i == winner else lr_support
                lane.train_step(sample.features, sample.target, lr=lr)

            lane_win = commander.lanes[winner]
            lane_win.win_counts[sample.topic] = lane_win.win_counts.get(sample.topic, 0) + 1
            commander.update_router(sample.features, winner, lr=0.12)

    # Compress all lanes into standby 1-bit after training
    for lane in commander.lanes:
        lane.sync_compression(standby=True)

    return {lane.lane_id: lane.dominant_specialty() for lane in commander.lanes}
