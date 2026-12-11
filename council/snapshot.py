"""Snapshot Save/Load for Golden Commander + 6 Anonymous Lanes."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from core.param_compressor import CompressedWeights, compress_weights, decompress_weights
from .golden_commander import GoldenCommander


def save_snapshot(commander: GoldenCommander, path: str | Path) -> int:
    """Save router weights + 1.58-bit compressed lane brains to a compact JSON snapshot."""
    lanes_data = []
    for lane in commander.lanes:
        cw = compress_weights(lane.weights, standby=False)
        lanes_data.append({
            "lane_id": lane.lane_id,
            "mode": cw.mode,
            "scale": cw.scale,
            "original_count": cw.original_count,
            "payload_b64": base64.b64encode(cw.payload).decode("ascii"),
            "win_counts": lane.win_counts,
        })

    blob = {
        "version": 1,
        "router_weights": commander.router_weights,
        "lanes": lanes_data,
    }
    raw = json.dumps(blob, separators=(",", ":")).encode("utf-8")
    Path(path).write_bytes(raw)
    return len(raw)


def load_snapshot(path: str | Path) -> GoldenCommander:
    """Restore a GoldenCommander + 6 lanes from a saved snapshot."""
    blob = json.loads(Path(path).read_text(encoding="utf-8"))
    commander = GoldenCommander()
    commander.router_weights = blob["router_weights"]

    for item in blob["lanes"]:
        lane = commander.lanes[item["lane_id"]]
        cw = CompressedWeights(
            mode=item["mode"],
            payload=base64.b64decode(item["payload_b64"]),
            scale=item["scale"],
            original_count=item["original_count"],
            compression_ratio=1.0,
            cosine_sim=1.0,
        )
        lane.weights = decompress_weights(cw)
        lane.compressed = cw
        lane.win_counts = item.get("win_counts", {})
    return commander
