# SPDX-License-Identifier: MPL-2.0
"""Wwise 154 player-foley profile. Rebuild the local bank, never ship a donor."""

import struct
from dataclasses import dataclass

from .common import BANK, MIB, RATE, align16, le32, require, sha, u32, u64

# Wwise object IDs are not Stingray resource IDs or animation cue IDs.
SONG = 816354836
OLD_PARENT = 883696720
MIXER = 537688000
UI_OUTPUT = 4061956780
PLAY_EVENT = 227117437
EXIT_EVENT = 1760637639
# Event -> (original stop, new song-only stop, original play, original play target)
ROUTES = {
    PLAY_EVENT: (180815437, 589681610, 265282682, SONG),
    EXIT_EVENT: (602155546, 581326734, 630598223, 496254022),
}
MEDIA_IDS = {944074458, 328483622, 902922255, 759984985, 455552639, 44689586}
SHARED_PCM = 944074458
PCM_PLUGIN = 0x10001
VORBIS_PLUGIN = 0x40001
MAX_WEM = 56 * MIB
MAX_SECONDS = 300


@dataclass(frozen=True)
class AudioInfo:
    frames: int
    digest: str
    codec: str

    @property
    def seconds(self):
        return self.frames / RATE


def pcm_wem(pcm: bytes) -> bytes:
    """Little-endian PCM16 stereo. Align the first sample to 64 bytes."""
    require(
        0 < len(pcm) <= RATE * 4 * MAX_SECONDS and not len(pcm) % 4, "Invalid stereo PCM length"
    )
    fmt = struct.pack("<HHIIHHHHI", 0xFFFE, 2, RATE, RATE * 4, 4, 16, 6, 0, 0x3102)
    return (
        b"RIFF"
        + le32(len(pcm) + 56)
        + b"WAVEfmt "
        + le32(len(fmt))
        + fmt
        + b"junk"
        + le32(4)
        + bytes(4)
        + b"data"
        + le32(len(pcm))
        + pcm
    )


def inspect_wem(wem: bytes) -> AudioInfo:
    """Accept the tested Windows PCM and Vorbis profiles only."""
    require(64 <= len(wem) <= MAX_WEM, "WEM exceeds 56 MiB or has an invalid header")
    require(
        wem[:4] == b"RIFF" and u32(wem, 4) + 8 == len(wem) and wem[8:16] == b"WAVEfmt ",
        "Expected a Windows RIFF WEM, not an Ogg or WAV renamed to .wem",
    )
    tag_id, channels, rate = struct.unpack_from("<HHI", wem, 20)
    require((channels, rate) == (2, RATE), "WEM must be stereo, 48000 Hz")
    if tag_id == 0xFFFE:
        codec = "pcm"
        require(
            u32(wem, 16) == 24
            and struct.unpack_from("<IHHHHI", wem, 28) == (RATE * 4, 4, 16, 6, 0, 0x3102),
            "Expected Wwise PCM16 stereo",
        )
    else:
        codec = "vorbis"
        require(
            tag_id == 0xFFFF and u32(wem, 16) == 66 and len(wem) <= 16 * MIB,
            "Use Windows Vorbis Quality High (max 16 MiB) or Wwise PCM16",
        )
    frames = 0
    pos = 12
    seen = set()
    while pos < len(wem):
        require(pos + 8 <= len(wem), "Truncated WEM chunk")
        tag = wem[pos : pos + 4]
        n = u32(wem, pos + 4)
        require(tag not in seen and pos + 8 + n <= len(wem), "Duplicate or overlong WEM chunk")
        require(tag not in (b"smpl", b"wsmp"), "Remove loop metadata from the WEM")
        if tag == b"data":
            if codec == "vorbis":
                frames = u32(wem, 44)
                require(0 < u32(wem, 60) < u32(wem, 64) < n, "Invalid Vorbis data offsets")
            else:
                require(n % 4 == 0, "Unaligned PCM frame")
                frames = n // 4
        seen.add(tag)
        pos += 8 + n
        if n % 2 and pos < len(wem) and wem[pos] == 0:
            pos += 1
    require(b"data" in seen, "Missing WEM data")
    require(0 < frames <= RATE * MAX_SECONDS, "Expected a non-empty track of at most 300 seconds")
    return AudioInfo(frames, sha(wem), codec)


def _chunks(bank):
    require(
        len(bank) > 48
        and u32(bank) == 0x78A3F4A5
        and u32(bank, 4) + 16 == len(bank)
        and u64(bank, 8) == BANK[0],
        "Invalid foley_player wrapper",
    )
    chunks = {}
    cursor = 16
    while cursor < len(bank):
        require(cursor + 8 <= len(bank), "Truncated SoundBank")
        name = bank[cursor : cursor + 4]
        size = u32(bank, cursor + 4)
        cursor += 8
        require(name not in chunks and cursor + size <= len(bank), "Malformed SoundBank section")
        chunks[name] = bank[cursor : cursor + size]
        cursor += size
    require(
        list(chunks) == [b"BKHD", b"DIDX", b"DATA", b"HIRC"] and u32(chunks[b"BKHD"]) == 0x9211BC36,
        "Unexpected bank profile; do not mix game revisions",
    )
    return chunks


def _objects(data):
    objects = {}
    pos = 4
    require(0 < u32(data) < 100000, "Invalid HIRC count")
    for _ in range(u32(data)):
        require(pos + 9 <= len(data), "Truncated HIRC entry")
        kind, n, key = struct.unpack_from("<BII", data, pos)
        require(4 <= n <= len(data) - pos - 5 and key not in objects, "Invalid HIRC object")
        objects[key] = (kind, data[pos + 9 : pos + 5 + n])
        pos += 5 + n
    require(pos == len(data), "HIRC size mismatch")
    return objects


def _media(chunks):
    seen = set()
    buf = memoryview(chunks[b"DATA"])
    require(len(chunks[b"DIDX"]) == 3216 * 12, "Unexpected DIDX length")
    end = 0
    for ident, start, length in struct.iter_unpack("<III", chunks[b"DIDX"]):
        require(
            ident not in seen and end <= start and start % 16 == 0 and length <= len(buf) - start,
            "Bad DIDX offset, length or media ID",
        )
        end = start + length
        seen.add(ident)
        yield ident, buf[start:end]


def _get(objs, key, kind):
    require(key in objs and objs[key][0] == kind, f"Missing Wwise object {key} of type {kind}")
    return objs[key][1]


def _voices(objs, pcm=False):
    container = _get(objs, SONG, 5)
    require(u32(container, 60) == 6, "Expected six random sounds")
    children = struct.unpack_from("<6I", container, 64)
    voices = {}
    for key in children:
        sound = _get(objs, key, 2)
        expected = PCM_PLUGIN if pcm else VORBIS_PLUGIN
        require(
            len(sound) > 34
            and u32(sound, 26) == SONG
            and u32(sound, 0) == expected
            and sound[4] == 0,
            "Unexpected embedded sound or codec",
        )
        voices[key] = u32(sound, 5)
    require(
        len(voices) == 6 and set(voices.values()) == ({SHARED_PCM} if pcm else MEDIA_IDS),
        "Unexpected media selection",
    )
    return voices


def _mixer():
    # Actor-Mixer, explicit non-spatialized UI/SFX output, no auxiliary sends.
    # Keep the v0.8 stereo routing and -9 dB make-up gain.
    return (
        struct.pack("<III", 0x010001, UI_OUTPUT, 0)
        + bytes([13, 3, 5, 6, 30])
        + struct.pack("<fff", -9, 85, 0)
        + bytes.fromhex("00 01 14 00000000 10010000000a 00000000")
        + le32(1)
        + le32(SONG)
    )


def _song_stop(stock_stop):
    require(
        len(stock_stop) == 17
        and stock_stop[:2] == b"\x03\x01"
        and u32(stock_stop, 2) == 995081252
        and u32(stock_stop, 9) == 100,
        "Unexpected game stop action",
    )
    # 0x0102 stops this container even when the exit uses a different emitter.
    return struct.pack("<HI", 0x0102, SONG) + stock_stop[6:]


def _edit_hierarchy(objects, size, pcm):
    voices = _voices(objects)
    additions = {MIXER} | {route[1] for route in ROUTES.values()}
    require(not additions.intersection(objects), "Wwise ID collision")
    result = {}
    for ident, (kind, payload) in objects.items():
        if ident == OLD_PARENT:
            children = list(struct.unpack("<14I", payload[35:]))
            require(
                kind == 7 and u32(payload, 31) == 14 and children.count(SONG) == 1,
                "Wrong foley mixer",
            )
            children.remove(SONG)
            payload = payload[:31] + le32(len(children)) + struct.pack("<13I", *children)
        elif ident == SONG:
            require(u32(payload, 8) == OLD_PARENT, "Wrong song parent")
            payload = payload[:8] + le32(MIXER) + payload[12:]
        elif ident in voices:
            require(len(payload) == 80, "Unknown sound positioning block")
            if pcm:
                # Keep all six Sound nodes. Reference one shared PCM recording
                # so a long track does not inflate the bank by six times.
                payload = le32(PCM_PLUGIN) + payload[4:5] + le32(SHARED_PCM) + payload[9:]
            payload = (
                payload[:13]
                + le32(size)
                + payload[17:30]
                + bytes([0, 0, 0, 1, 20, 0, 0, 0, 0])
                + payload[70:]
            )
        elif ident in ROUTES:
            stop, cut, play, target = ROUTES[ident]
            require(
                kind == 4
                and payload == struct.pack("<BII", 2, stop, play)
                and u32(_get(objects, play, 3), 2) == target,
                "Unexpected event actions",
            )
            result[cut] = 3, _song_stop(_get(objects, stop, 3))
            payload = struct.pack("<BIII", 3, stop, cut, play)
        result[ident] = kind, payload
        if ident == SONG:
            result[MIXER] = 7, _mixer()
    require(len(result) == len(objects) + 3, "Incomplete song routing")
    out = bytearray(le32(len(result)))
    for ident, (kind, data) in result.items():
        out.extend(struct.pack("<BII", kind, len(data) + 4, ident))
        out.extend(data)
    return out


def replace_song(stock: bytes, wem: bytes) -> bytes:
    """Keep stock event IDs, indexed media IDs and every unrelated sound."""
    pcm = inspect_wem(wem).codec == "pcm"
    sections = _chunks(stock)
    objects = _objects(sections[b"HIRC"])
    require(len(objects) == 12975, "Unexpected player bank HIRC count")
    index = bytearray()
    data = bytearray()
    used = set()
    for ident, payload in _media(sections):
        if ident in MEDIA_IDS:
            used.add(ident)
            if not pcm or ident == SHARED_PCM:
                payload = wem
        align16(data)
        index.extend(struct.pack("<III", ident, len(data), len(payload)))
        data.extend(payload)
    require(used == MEDIA_IDS, "Missing song candidate in stock bank")
    sections[b"DIDX"] = index
    sections[b"DATA"] = data
    sections[b"HIRC"] = _edit_hierarchy(objects, len(wem), pcm)
    out = bytearray(stock[:16])
    for name, payload in sections.items():
        out.extend(name + le32(len(payload)))
        out.extend(payload)
    struct.pack_into("<I", out, 4, len(out) - 16)
    return bytes(out)


def validate_song(bank: bytes) -> AudioInfo:
    """Walk event -> ordered actions -> container -> six sounds -> WEMs."""
    chunks = _chunks(bank)
    objects = _objects(chunks[b"HIRC"])
    require(len(objects) == 12978, "Unexpected HIRC object count")
    require(
        _get(objects, MIXER, 7) == _mixer() and u32(_get(objects, SONG, 5), 8) == MIXER,
        "Stereo mixer or UI output missing",
    )
    require(
        SONG not in struct.unpack("<13I", _get(objects, OLD_PARENT, 7)[35:]),
        "Old parent still linked",
    )
    for event, (stop, cut, play, target) in ROUTES.items():
        require(
            _get(objects, event, 4) == struct.pack("<BIII", 3, stop, cut, play),
            "Wrong action order",
        )
        require(
            _get(objects, cut, 3) == _song_stop(_get(objects, stop, 3)),
            "Missing cross-emitter stop",
        )
        require(
            _get(objects, play, 3)[:6] == struct.pack("<HI", 0x0403, target), "Wrong play target"
        )
    media = {k: v for k, v in _media(chunks) if k in MEDIA_IDS}
    require(media.keys() == MEDIA_IDS, "Missing embedded music")
    first = media[SHARED_PCM]
    info = inspect_wem(first.tobytes())
    for key, ident in _voices(objects, info.codec == "pcm").items():
        payload = objects[key][1]
        require(
            len(media[ident]) == u32(payload, 13)
            and payload[33:35] == b"\x01\x14"
            and media[ident] == first,
            "Inconsistent song candidate",
        )
    return info
