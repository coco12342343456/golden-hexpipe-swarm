"""Dual-Mode AI Parameter Compressor: 1.58-bit Ternary (Active) / 1-bit Ultra-Sparse (Standby)."""

from __future__ import annotations

import math
import zlib
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CompressedWeights:
    mode: str  # "ternary_1.58b" or "sparse_1b"
    payload: bytes
    scale: float
    original_count: int
    compression_ratio: float
    cosine_sim: float


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def compress_weights(
    weights: list[float],
    *,
    standby: bool = False,
    threat_level: float = 0.0,
    frame_time_ms: float = 8.0,
    top_k_ratio: float = 0.15,
) -> CompressedWeights:
    """Auto-select 1.58-bit Ternary (active) or 1-bit Ultra-Sparse (standby/high-load)."""
    n = len(weights)
    if n == 0:
        return CompressedWeights("ternary_1.58b", b"", 1.0, 0, 1.0, 1.0)

    raw_bytes = n * 4  # float32 baseline
    use_sparse = standby or threat_level >= 0.80 or frame_time_ms > 16.6

    if not use_sparse:
        # 1.58-bit Ternary {-1, 0, +1}, packed 4 weights per byte + zlib
        mean_abs = sum(abs(w) for w in weights) / n
        scale = mean_abs if mean_abs > 1e-8 else 1.0
        thresh = 0.5 * scale

        packed = bytearray((n + 3) // 4)
        recon: list[float] = []
        for i, w in enumerate(weights):
            if w > thresh:
                code, val = 2, scale  # +1
            elif w < -thresh:
                code, val = 1, -scale  # -1
            else:
                code, val = 0, 0.0  # 0
            packed[i >> 2] |= code << ((i & 3) * 2)
            recon.append(val)

        payload = zlib.compress(bytes(packed), level=6)
        ratio = raw_bytes / max(1, len(payload))
        return CompressedWeights(
            mode="ternary_1.58b",
            payload=payload,
            scale=scale,
            original_count=n,
            compression_ratio=ratio,
            cosine_sim=_cosine_similarity(weights, recon),
        )

    # 1-bit Ultra-Sparse: keep top-K magnitude weights with delta-indexed signs
    k = max(1, int(n * top_k_ratio))
    ranked = sorted(range(n), key=lambda i: abs(weights[i]), reverse=True)[:k]
    ranked.sort()
    scale = sum(abs(weights[i]) for i in ranked) / k if k else 1.0

    buf = bytearray()
    prev = 0
    recon = [0.0] * n
    for idx in ranked:
        delta = idx - prev
        prev = idx
        sign = 1 if weights[idx] >= 0 else 0
        recon[idx] = scale if sign else -scale
        token = (delta << 1) | sign
        while token >= 0x80:
            buf.append((token & 0x7F) | 0x80)
            token >>= 7
        buf.append(token)

    payload = zlib.compress(bytes(buf), level=6)
    ratio = raw_bytes / max(1, len(payload))
    return CompressedWeights(
        mode="sparse_1b",
        payload=payload,
        scale=scale,
        original_count=n,
        compression_ratio=ratio,
        cosine_sim=_cosine_similarity(weights, recon),
    )


def decompress_weights(cw: CompressedWeights) -> list[float]:
    """Reconstruct float weights from compressed representation."""
    n = cw.original_count
    if n == 0:
        return []
    raw = zlib.decompress(cw.payload)
    out = [0.0] * n

    if cw.mode == "ternary_1.58b":
        for i in range(n):
            code = (raw[i >> 2] >> ((i & 3) * 2)) & 0x03
            if code == 2:
                out[i] = cw.scale
            elif code == 1:
                out[i] = -cw.scale
        return out

    # sparse_1b
    idx = 0
    pos = 0
    length = len(raw)
    while pos < length:
        shift = 0
        token = 0
        while True:
            b = raw[pos]
            pos += 1
            token |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
        sign = token & 1
        delta = token >> 1
        idx += delta
        if idx < n:
            out[idx] = cw.scale if sign else -cw.scale
    return out
