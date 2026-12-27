"""Read-only slice of the Govee H5086 Bluetooth protocol.

Adapted from dkt01/govee-local-api (BSD-3-Clause, see LICENSE). Only the
session handshake and the power query are here. There is deliberately no
command that switches the plug or changes its settings.

A frame is 20 bytes: opcode (2), payload (17), XOR checksum (1). Bytes 0-15 are
AES-128-ECB; bytes 16-19 are XORed with an RC4 keystream from the same key.
"""

from __future__ import annotations

from dataclasses import dataclass
import os

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

PSK = b"MakingLifeSmarte"  # public, the same on every H5086
FRAME_LEN = 20
WRITE_CHAR = "00010203-0405-0607-0809-0a0b0c0d2b11"
NOTIFY_CHAR = "00010203-0405-0607-0809-0a0b0c0d2b10"

OP_HELLO = b"\xe7\x01"
OP_CONFIRM = b"\xe7\x02"
OP_POWER_QUERY = b"\xaa\x19"
OP_POWER_PUSH = b"\xee\x19"


@dataclass(frozen=True)
class PowerReading:
    """One power record. Energy is today's total and resets at midnight."""

    energy_wh: float
    voltage: float
    current: float
    power: float
    power_factor: int


def _rc4(key: bytes, length: int) -> bytes:
    s = list(range(256))
    j = 0
    for i in range(256):
        j = (j + s[i] + key[i % len(key)]) & 0xFF
        s[i], s[j] = s[j], s[i]
    out = bytearray()
    i = j = 0
    for _ in range(length):
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]
        out.append(s[(s[i] + s[j]) & 0xFF])
    return bytes(out)


def _checksum(data: bytes) -> int:
    value = 0
    for byte in data:
        value ^= byte
    return value


def _xor_tail(data: bytes, key: bytes) -> bytes:
    return bytes(a ^ b for a, b in zip(data[16:20], _rc4(key, 4), strict=True))


def build_frame(body: bytes) -> bytes:
    """Pad opcode + payload to 19 bytes and append the checksum."""
    if len(body) > FRAME_LEN - 1:
        raise ValueError("frame body too long")
    padded = body.ljust(FRAME_LEN - 1, b"\0")
    return padded + bytes([_checksum(padded)])


def encrypt(plain: bytes, key: bytes) -> bytes:
    enc = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return enc.update(plain[:16]) + enc.finalize() + _xor_tail(plain, key)


def decrypt(raw: bytes, key: bytes) -> bytes:
    dec = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
    return dec.update(raw[:16]) + dec.finalize() + _xor_tail(raw, key)


def frame_valid(plain: bytes) -> bool:
    return len(plain) == FRAME_LEN and _checksum(plain[:19]) == plain[19]


def hello() -> bytes:
    return encrypt(build_frame(OP_HELLO + os.urandom(17)), PSK)


def confirm() -> bytes:
    return encrypt(build_frame(OP_CONFIRM + os.urandom(17)), PSK)


def session_key(raw: bytes) -> bytes | None:
    """Return the session key if this is the plug's reply to hello()."""
    if len(raw) != FRAME_LEN:
        return None
    plain = decrypt(raw, PSK)
    return plain[2:18] if plain[:2] == OP_HELLO else None


def power_query(key: bytes) -> bytes:
    return encrypt(build_frame(OP_POWER_QUERY), key)


def parse_power(raw: bytes, key: bytes) -> PowerReading | None:
    """Decode a power frame; None for any other or implausible frame."""
    if len(raw) != FRAME_LEN:
        return None
    plain = decrypt(raw, key)
    if plain[:2] not in (OP_POWER_QUERY, OP_POWER_PUSH) or not frame_valid(plain):
        return None
    reading = PowerReading(
        energy_wh=int.from_bytes(plain[5:8], "big") / 10,
        voltage=int.from_bytes(plain[8:10], "big") / 100,
        current=int.from_bytes(plain[10:12], "big") / 100,
        power=int.from_bytes(plain[12:15], "big") / 100,
        power_factor=plain[15],
    )
    if not 50 <= reading.voltage <= 300 or reading.current > 20:
        return None
    return reading
