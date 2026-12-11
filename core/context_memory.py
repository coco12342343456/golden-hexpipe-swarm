"""Zero-GC 6-Byte <BHHB> Context Memory (compatible with zero-gc-context-core)."""

from __future__ import annotations

import struct

SLOT_STRUCT = struct.Struct("<BHHB")
SLOT_SIZE = 6

FLAG_ACTIVE = 1 << 0
FLAG_PINNED = 1 << 1


def fnv1a_16(text: str) -> int:
    """16-bit FNV-1a hash of lowercased topic string."""
    h = 0x811C9DC5
    for b in text.lower().encode("utf-8"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return ((h >> 16) ^ (h & 0xFFFF)) & 0xFFFF


class ZeroGCContextMemory:
    """O(1) fixed-RAM 6-byte slot pool + hot ring buffer."""

    def __init__(self, max_slots: int = 256, hot_window: int = 6) -> None:
        self.max_slots = max_slots
        self.hot_window = hot_window
        self._warm_buf = bytearray(max_slots * SLOT_SIZE)
        self._summary_pool: list[str] = [""] * max_slots
        self._hot_ring: list[str] = []
        self._cursor = 0

    def record(
        self,
        topic: str,
        summary: str,
        *,
        intent: int = 0,
        priority: int = 8,
        pinned: bool = False,
    ) -> int:
        slot_id = self._cursor % self.max_slots
        self._cursor += 1

        meta = ((priority & 0x0F) << 4) | (intent & 0x0F)
        topic_hash = fnv1a_16(topic)
        flags = FLAG_ACTIVE | (FLAG_PINNED if pinned else 0)

        SLOT_STRUCT.pack_into(
            self._warm_buf,
            slot_id * SLOT_SIZE,
            meta,
            topic_hash,
            slot_id & 0xFFFF,
            flags,
        )
        self._summary_pool[slot_id] = f"[{topic}] {summary}"

        self._hot_ring.append(self._summary_pool[slot_id])
        if len(self._hot_ring) > self.hot_window:
            self._hot_ring.pop(0)
        return slot_id

    def recall(self, current_topic: str, top_k: int = 3) -> list[str]:
        target_hash = fnv1a_16(current_topic)
        scored: list[tuple[int, str]] = []

        for slot_id in range(self.max_slots):
            meta, topic_hash, ref_id, flags = SLOT_STRUCT.unpack_from(
                self._warm_buf, slot_id * SLOT_SIZE
            )
            if not (flags & FLAG_ACTIVE):
                continue
            priority = (meta >> 4) & 0x0F
            score = priority
            if flags & FLAG_PINNED:
                score += 50
            if topic_hash == target_hash:
                score += 30
            if score >= 10:
                scored.append((score, self._summary_pool[ref_id]))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [text for _, text in scored[:top_k]]
