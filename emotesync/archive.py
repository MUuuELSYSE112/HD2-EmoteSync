# SPDX-License-Identifier: MPL-2.0
"""Bounded Stingray TOC and HD2MM ZIP I/O. No extraction or script execution."""

import json
import re
import struct
import zipfile
from collections import Counter
from pathlib import Path

from .common import ANIM, BOOT_PACKAGE, ENTER, MACHINE, MIB, STEM, align16, require, u32, u64
from .motion import MAX_CLIP

MAX_PATCH = 224 * MIB
LUA = 0xA14E8DFA2CD117E2
ROW = struct.Struct("<7Q6I")
GROUP = struct.Struct("<QQQII")
SIDE = (".stream", ".gpu_resources")
MAGIC = 0xF0000011


def _alignment(kind):
    return 64 if kind in (ANIM, MACHINE[1]) else 16


def pack(rows):
    """Group by type, with 16-byte data starts and one-based row IDs."""
    counts = Counter(k[1] for k in rows)
    require(rows and len(rows) <= 128, "Invalid number of patch resources")
    header = bytearray(72)
    struct.pack_into("<III", header, 0, MAGIC, len(counts), len(rows))
    for kind, count in sorted(counts.items()):
        header.extend(GROUP.pack(0, kind, count, 16, _alignment(kind)))
    table = len(header)
    header.extend(bytes(len(rows) * ROW.size))
    for i, ((ident, kind), payload) in enumerate(sorted(rows.items(), key=lambda item: item[0][1])):
        align16(header)
        ROW.pack_into(
            header,
            table + ROW.size * i,
            ident,
            kind,
            len(header),
            0,
            0,
            0,
            0,
            len(payload),
            0,
            0,
            16,
            _alignment(kind),
            i + 1,
        )
        header.extend(payload)
    align16(header)
    require(len(header) <= MAX_PATCH, "Patch too large")
    struct.pack_into("<Q", header, 32, len(header))
    return bytes(header)


def parse(buf, *, motion_only=False):
    """Motion import reads only the requested entry; all other payloads are ignored."""
    require(72 <= len(buf) <= MAX_PATCH and u32(buf) == MAGIC, "Not a supported HD2 patch")
    types, count = struct.unpack_from("<II", buf, 4)
    table = 72 + 32 * types
    end = table + count * 80
    require(0 < types <= 4096 and 0 < count <= 200000 and end <= len(buf), "Invalid HD2 TOC")
    if not motion_only:
        require(
            count <= 128 and u64(buf, 32) == len(buf) and len(buf) % 16 == 0,
            "Unexpected patch layout",
        )
        declared = []
        for i in range(types):
            zero, kind, n, align, other = GROUP.unpack_from(buf, 72 + i * 32)
            require(
                zero == 0 and 0 < n <= count and align == 16 and other == _alignment(kind),
                "Invalid type row",
            )
            declared.extend([kind] * n)
        require(len(declared) == count, "Incorrect type total")
    result = {}
    for i in range(count):
        f, t, at, stream, gpu, a, b, n, ss, gs, align, other, num = ROW.unpack_from(
            buf, table + 80 * i
        )
        key = (f, t)
        if motion_only and key != ENTER:
            continue
        require(
            key not in result and end <= at <= len(buf) - n and n > 0,
            "Invalid or duplicate patch resource",
        )
        if motion_only:
            require(
                n <= MAX_CLIP and not ss and not gs, "Motion has external data or exceeds 64 MiB"
            )
        else:
            require(
                t == declared[i]
                and at % 16 == 0
                and num == i + 1
                and align == 16
                and other == _alignment(t)
                and not any([stream, gpu, a, b, ss, gs]),
                "Invalid patch offsets or metadata",
            )
            end = at + n
        result[key] = buf[at : at + n]
    return result


def _read(z, member, limit):
    info = z.getinfo(member) if isinstance(member, str) else member
    require(
        not info.flag_bits & 1 and info.compress_type in (0, 8),
        "Expected a plain ZIP with Store/Deflate",
    )
    require(info.file_size <= limit, f"{info.filename} too large")
    data = z.read(info)
    require(len(data) == info.file_size, "Truncated archive member")
    return data


def load_dance(path):
    """Accept raw 91-bone bytes or recover just the salute entry from an author's mod."""
    path = Path(path)
    require(path.is_file(), "Motion file not found")
    require(path.stat().st_size <= 512 * MIB, "Motion input exceeds 512 MiB")
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            candidates = [
                f
                for f in z.infolist()
                if re.fullmatch(
                    rf"(?:.*/)?{BOOT_PACKAGE}\.patch_\d+", f.filename.replace("\\", "/").lower()
                )
            ]
            require(
                0 < len(candidates) <= 32 and sum(f.file_size for f in candidates) <= 512 * MIB,
                "Expected a small HD2MM ZIP containing a salute replacement",
            )
            found = []
            for f in candidates:
                rows = parse(_read(z, f, MAX_PATCH), motion_only=True)
                if ENTER in rows:
                    found.append(rows[ENTER])
                require(len(found) <= 1, "Multiple salute replacements: select one patch instead")
            require(found, "No 070b422612518deb salute animation in this ZIP")
            return found[0]
    require(path.stat().st_size <= MAX_PATCH, "Motion patch too large")
    data = path.read_bytes()
    if len(data) >= 4 and u32(data) == MAGIC:
        rows = parse(data, motion_only=True)
        require(ENTER in rows, "No 070b422612518deb salute animation in this patch")
        return rows[ENTER]
    require(len(data) <= MAX_CLIP, "Raw animation too large")
    return data


def write_archive(target, rows, manifest, note, extras):
    members = {
        "manifest.json": (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode(),
        STEM: pack(rows),
        **{STEM + ext: b"" for ext in SIDE},
        "README.txt": note.encode("utf-8-sig"),
        **extras,
    }
    with zipfile.ZipFile(target, "x") as z:
        for name, payload in members.items():
            # Reproducible member metadata, including across Windows and Linux.
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.create_system = 0
            info.external_attr = 32
            z.writestr(info, payload, compress_type=zipfile.ZIP_DEFLATED, compresslevel=4)


def read_archive(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        expected = {"manifest.json", STEM, *(STEM + ext for ext in SIDE), "README.txt"}
        require(
            len(names) == len(set(names)) and expected <= set(names) and len(names) <= 12,
            "Expected an HD2-EmoteSync ZIP without duplicates",
        )
        require(
            all(z.getinfo(STEM + ext).file_size == 0 for ext in SIDE), "Expected empty sidecars"
        )
        others = {name: _read(z, name, 4 * MIB) for name in names if name != STEM}
        manifest = json.loads(others.pop("manifest.json").decode("utf-8-sig"))
        others.pop("README.txt")
        for ext in SIDE:
            others.pop(STEM + ext)
        rows = parse(_read(z, STEM, MAX_PATCH))
    return manifest, rows, others
