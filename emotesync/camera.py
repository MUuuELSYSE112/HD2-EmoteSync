# SPDX-License-Identifier: MPL-2.0
"""Compile numeric shots into the optional camera driver. Never run user scripts."""

import json
import math
import struct
from pathlib import Path

from .archive import LUA
from .common import MIB, Invalid, require

HERE = Path(__file__).resolve().parent
BOOT = 0xF476DF93691895FA
ADDON = 0x5F7F2B6BB39F255D
ADDON_HEADER = "-- IAS-Addon: 1 mods/emotesync/director\n"
SOURCE = "source/HD2-EmoteSync/"


def _number(v, low, high):
    require(
        type(v) in (int, float) and low <= v <= high and math.isfinite(v),
        f"Expected camera number in [{low}, {high}]",
    )
    return float(v)


def _vector(shot, key):
    v = shot.get(key)
    require(isinstance(v, list) and len(v) == 3, f"Each camera {key} needs three numbers")
    return [_number(x, -100, 100) for x in v]


def parse_track(doc, duration):
    require(
        isinstance(doc, dict) and set(doc) == {"unit", "shots"}, "Camera JSON needs unit and shots"
    )
    unit = doc["unit"]
    shots = doc["shots"]
    require(unit in ("seconds", "fraction"), "Use seconds or fraction for camera unit")
    require(isinstance(shots, list) and 1 <= len(shots) <= 12000, "Use 1 to 12000 shots")
    timeline = []
    for item in shots:
        require(
            isinstance(item, dict) and set(item) <= {"at", "eye", "look", "fov", "cut"},
            "Unsupported camera field",
        )
        t = _number(item.get("at"), 0, 1 if unit == "fraction" else duration + 0.0001)
        if unit == "fraction":
            t *= duration
        require(
            t > timeline[-1][0] if timeline else t == 0,
            "Shots must start at 0 and be strictly ordered",
        )
        p, a = _vector(item, "eye"), _vector(item, "look")
        require(math.dist(p, a) > 0.01, "Camera eye and look must differ")
        fov = _number(item.get("fov"), 10, 120)
        cut = item.get("cut", False)
        require(isinstance(cut, bool), "cut must be true or false")
        timeline.append((t, *p, *a, math.radians(fov), int(cut)))
    return timeline


def _compile(doc, mode, length):
    require(
        mode in ("standalone", "addon") and length is not None, "A camera requires a custom dance"
    )
    frames = parse_track(doc, length)
    encoded = ",\n".join("  {" + ",".join(repr(x) for x in row) + "}" for row in frames)
    template = (HERE / "director.lua").read_text("utf8")
    header = ADDON_HEADER if mode == "addon" else ""
    program = header + template.replace(
        "-- @settings",
        f"local DURATION={length!r}\nlocal ADDON={'true' if header else 'false'}\nlocal SHOTS={{\n{encoded}\n}}",
    )
    raw = program.encode("utf8")
    key = ADDON if header else BOOT
    # Ship editable code and the independent shot data, not a compiled-only runtime.
    extras = {
        "LICENSE": (HERE.parent / "LICENSE").read_bytes(),
        "SOURCE-NOTICE.txt": (HERE.parent / "templates/SOURCE-NOTICE.txt").read_bytes(),
        SOURCE + "director.lua": template.encode("utf8"),
        SOURCE + "entry.lua": raw,
        "camera.json": (
            json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        ).encode("utf8"),
    }
    return {(key, LUA): struct.pack("<II", len(raw), 2) + raw}, extras


def _json(raw):
    require(len(raw) <= 4 * MIB, "Camera JSON too large")
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except (RecursionError, ValueError) as e:
        raise Invalid("Invalid camera JSON") from e


def build_camera(path, mode, length):
    path = Path(path)
    require(
        path.is_file() and path.stat().st_size <= 4 * MIB, "Choose a camera JSON file up to 4 MiB"
    )
    return _compile(_json(path.read_bytes()), mode, length)


def verify_camera(scripts, extras, length):
    require(
        len(scripts) == 1 and "camera.json" in extras, "Expected one camera driver and its source"
    )
    mode = "addon" if (ADDON, LUA) in scripts else "standalone"
    expected, files = _compile(_json(extras["camera.json"]), mode, length)
    require(expected == scripts and files == extras, "Camera payload, source or license differs")
    return mode
