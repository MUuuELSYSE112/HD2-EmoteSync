# SPDX-License-Identifier: MPL-2.0
"""Salute movement routes and the 91-bone HD2 animation stream."""

import math
import struct

from .common import ENTER, EXIT, HOLD, MACHINE, PLAY_CUE, STOP_CUE, le32, require, u32, u64
from .profile import check_stock

MOVEMENT = (0x1E84C4C3, 0x35E140A3, 0x9969805B, 0x7A44E542, 0xF7829B41, 0xD9FED16B)
REPLAY = 0x97E150A4
END_EMOTE = 0x5D1D1963
STOCK_START = 16 / 30
DANCE_START = 0.20
EXIT_TIMES = (0.0, 0.55)
MAX_CLIP = 64 * 1024 * 1024


def _state(data, index, asset):
    # Engine layer 9 is zero-based index 8 on disk.
    root = u32(data, 8)
    layer = root + u32(data, root + 4 + 8 * 4)
    require(u32(data, 4) == 31 and u32(data, layer + 8) == 380, "Unrecognized player state machine")
    at = layer + u32(data, layer + 12 + 4 * index)
    require(
        u32(data, at + 12) == 1 and u64(data, at + u32(data, at + 16)) == asset[0],
        f"Unexpected clip for state {index}",
    )
    count, keys, n, targets = struct.unpack_from("<4I", data, at + 40)
    require(
        count < 4096
        and n < 4096
        and keys + count * 8 == targets
        and at + targets + n * 16 <= len(data),
        "Invalid state transition table",
    )
    slots = {}
    for j in range(count):
        event, slot = struct.unpack_from("<II", data, at + keys + 8 * j)
        if slot & 0x80000000:  # Conditional transition, not a direct target.
            continue
        require(slot < n and event not in slots, "Invalid transition slot")
        slots[event] = at + targets + slot * 16
    return slots, u32(data, at + 72)


def _movement_slots(data, stock_salute):
    entry, done = _state(data, 147, ENTER)
    exit_, rest = _state(data, 148, EXIT)
    hold, _ = _state(data, 149, HOLD)
    require(
        u32(data, entry[done]) == 149
        and u32(data, exit_[rest]) == 0
        and u32(data, entry[END_EMOTE]) == u32(data, hold[END_EMOTE]) == 148
        and u32(data, entry[REPLAY]) == u32(data, exit_[REPLAY]) == u32(data, hold[REPLAY]) == 147,
        "Unexpected completion or replay route",
    )
    for event in MOVEMENT:
        require(u32(data, exit_[event]) == 0, "Exit does not return to idle")
        yield entry[event]
        # In stock mode the audio can outlast the 0.983 s intro.
        if stock_salute:
            yield hold[event]


def route_movement(stock, stock_salute):
    check_stock(MACHINE, stock)
    out = bytearray(stock)
    for off in _movement_slots(stock, stock_salute):
        require(u32(stock, off) == 0, "Expected an unmodified cancellation target")
        struct.pack_into("<I", out, off, 148)
    return bytes(out)


def verify_movement(data, stock_salute):
    restored = bytearray(data)
    for off in _movement_slots(data, stock_salute):
        require(u32(data, off) == 148, "Movement does not play the release clip")
        struct.pack_into("<I", restored, off, 0)
    check_stock(MACHINE, restored)


def _header(clip, compressed):
    require(3100 <= len(clip) <= MAX_CLIP and not len(clip) % 2, "Invalid animation length")
    half = len(clip) // 2
    flags, bones, duration, total = struct.unpack_from("<IIfI", clip)
    require(
        not flags and bones == 91 and total == len(clip) and 0 < duration <= 300,
        "Expected a 91-bone HD2 animation of up to 300 seconds",
    )
    require(
        clip[:12] == clip[half : half + 12]
        and u32(clip, half + 12) == 0
        and clip[16:half] == clip[half + 16 :],
        "Mismatched animation copies",
    )
    require(struct.unpack_from("<HI", clip, half - 6) == (3, half - 4), "Invalid clip terminator")
    prefix = 1524 if compressed else 3702
    marker = b"\xff" if compressed else b"\x00"
    require(
        half > prefix + 6 and clip[26:58] == marker * 32,
        "Custom motion must be a dual-copy, uncompressed HD2 clip (91 bones)",
    )
    return prefix, half - 6, duration


def _join(prefix, body):
    size = len(prefix) + len(body) + 6
    rest = prefix[16:] + body + struct.pack("<HI", 3, size - 4)
    return prefix[:12] + le32(2 * size) + rest + prefix[:12] + bytes(4) + rest


def _cue(ident, when):
    return struct.pack("<HIf", 2, ident, when)


def _packed_markers(clip):
    pos, end, _ = _header(clip, True)
    while pos < end:
        tag = struct.unpack_from("<H", clip, pos)[0]
        group = tag >> 14
        if tag == 2:
            ident, t = struct.unpack_from("<If", clip, pos + 2)
            yield pos, ident, t
            pos += 10
        else:
            require(group, "Invalid compressed clip key")
            pos += 8 if group == 3 else 10
    require(pos == end, "Truncated compressed clip")


def exit_clip(stock):
    check_stock(EXIT, stock)
    start, end, _ = _header(stock, True)
    marks = list(_packed_markers(stock))
    require([round(t, 4) for _, _, t in marks] == [0, 0.1667, 0.55], "Release clip changed")
    # Place the two new stops before the original same-time hand sounds.
    split = marks[-1][0]
    body = _cue(STOP_CUE, 0) + stock[start:split] + _cue(STOP_CUE, 0.55) + stock[split:end]
    return _join(stock[:start], body)


def verify_exit(clip):
    start, end, _ = _header(clip, True)
    stops = [(p, t) for p, k, t in _packed_markers(clip) if k == STOP_CUE]
    require(tuple(round(t, 5) for _, t in stops) == EXIT_TIMES, "Release needs both stop markers")
    body = bytearray(clip[start:end])
    for pos, _ in reversed(stops):
        del body[pos - start : pos - start + 10]
    stock = _join(clip[:start], body)
    check_stock(EXIT, stock)
    require(clip == exit_clip(stock), "Stop cues in wrong positions")


def prepare_dance(clip, cue):
    """Preserve all pose keys; reject clips with unrelated game events."""
    start, end, duration = _header(clip, False)
    require(0 < cue < duration, "Cue must be inside the dance (time in seconds)")
    pos = start
    previous = -1.0
    insert = None
    remove = []
    while pos < end:
        kind, bone, t = struct.unpack_from("<HIf", clip, pos)
        require(0 <= t <= duration + 0.0001 and t >= previous, "Out-of-order animation keys")
        previous = t
        if kind == 2:
            require(bone in (PLAY_CUE, STOP_CUE), "Unexpected sound marker: export a clean motion")
            remove.append(pos)
            require(len(remove) <= 8, "Too many sound markers")
            pos += 10
            continue
        require(kind in (4, 5) and bone < 91, "Invalid bone key")
        if t >= cue and insert is None:
            insert = pos - 10 * len(remove)
        xyz = struct.unpack_from("<3f" if kind == 4 else "<4f", clip, pos + 10)
        require(all(map(math.isfinite, xyz)), "Non-finite pose")
        if kind == 5:
            require(0.94 < sum(v * v for v in xyz) < 1.06, "Invalid quaternion")
        pos += 22 if kind == 4 else 26
    require(
        pos == end and insert is not None and abs(previous - duration) < 0.0001,
        "Last motion key must reach the end of the animation",
    )
    body = bytearray(clip[start:end])
    for at in reversed(remove):
        del body[at - start : at - start + 10]
    body[insert - start : insert - start] = _cue(PLAY_CUE, cue)
    return _join(clip[:start], body), duration


def verify_intro(clip):
    if clip[26:58] == b"\xff" * 32:
        check_stock(ENTER, clip)
        events = list(_packed_markers(clip))
        plays = [t for _, ident, t in events if ident == PLAY_CUE]
        require(len(plays) == 1 and abs(plays[0] - STOCK_START) < 0.00001, "Bad stock play cue")
        return True, STOCK_START, None
    start, end, _ = _header(clip, False)
    pos = start
    while pos < end:
        tag = struct.unpack_from("<H", clip, pos)[0]
        if tag == 2:
            break
        require(tag in (4, 5), "Unknown dance key type")
        pos += 22 if tag == 4 else 26
    require(pos < end and u32(clip, pos + 2) == PLAY_CUE, "Missing animation play marker")
    cue = struct.unpack_from("<f", clip, pos + 6)[0]
    canonical, duration = prepare_dance(clip, cue)
    require(canonical == clip, "Duplicate, late or inconsistent song cue")
    return False, cue, duration
