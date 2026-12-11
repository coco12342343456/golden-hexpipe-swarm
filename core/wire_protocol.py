"""6-Byte <BHHB> Wire Protocol (HexPipe-6L compatible)."""

from __future__ import annotations

import struct
from dataclasses import dataclass

FRAME_STRUCT = struct.Struct("<BHHB")
FRAME_SIZE = 6
MAX_PARAM = 4096

# Whitelisted Opcodes
OP_EMERGENCY_HALT = 0x00
OP_SPATIAL_NODE_SYNC = 0x01
OP_VFX_PULSE_TRIGGER = 0x02
OP_PROCEDURAL_AUDIO = 0x03
OP_TELEMETRY_PING = 0x04
OP_WATCHDOG_LOCK = 0xFF

WHITELIST_OPCODES = frozenset({
    OP_EMERGENCY_HALT,
    OP_SPATIAL_NODE_SYNC,
    OP_VFX_PULSE_TRIGGER,
    OP_PROCEDURAL_AUDIO,
    OP_TELEMETRY_PING,
    OP_WATCHDOG_LOCK,
})

PRIVILEGED_OPCODES = frozenset({OP_EMERGENCY_HALT, OP_WATCHDOG_LOCK})


@dataclass(frozen=True, slots=True)
class HexFrame:
    opcode: int
    param_a: int
    param_b: int
    checksum: int


def compute_checksum(raw_5: bytes) -> int:
    return raw_5[0] ^ raw_5[1] ^ raw_5[2] ^ raw_5[3] ^ raw_5[4]


def clamp_param(value: int) -> int:
    if value < 0:
        return 0
    if value > MAX_PARAM:
        return MAX_PARAM
    return int(value)


def pack_frame(opcode: int, param_a: int, param_b: int) -> bytes:
    """Pack a 6-byte <BHHB> frame with XOR checksum."""
    pa = clamp_param(param_a)
    pb = clamp_param(param_b)
    body = struct.pack("<BHH", opcode & 0xFF, pa, pb)
    chk = compute_checksum(body)
    return body + bytes((chk,))


def unpack_frame(data: bytes) -> HexFrame:
    """Unpack and validate length & XOR checksum of a 6-byte frame."""
    if len(data) != FRAME_SIZE:
        raise ValueError(f"Invalid frame length: {len(data)} (expected {FRAME_SIZE})")
    opcode, param_a, param_b, checksum = FRAME_STRUCT.unpack(data)
    expected = compute_checksum(data[:5])
    if checksum != expected:
        raise ValueError(f"Checksum mismatch: got {checksum:#04x}, expected {expected:#04x}")
    return HexFrame(opcode=opcode, param_a=param_a, param_b=param_b, checksum=checksum)
