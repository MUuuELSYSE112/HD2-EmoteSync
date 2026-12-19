# SPDX-License-Identifier: MPL-2.0
"""Exercise both generated Lua wrappers against a moving camera in a Lua 5.1 VM."""

import json
import unittest
from pathlib import Path

from emotesync.camera import build_camera, parse_track, verify_camera
from emotesync.common import Invalid

try:
    from lupa.lua51 import LuaRuntime
except ImportError:
    LuaRuntime = None

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples/camera.json"


class Shots(unittest.TestCase):
    def test_bad_input(self):
        example = json.loads(SAMPLE.read_text("utf8"))
        for patch in [
            {"eye": [0, 0, 1.0]},
            {"at": 1},
            {"fov": float("nan")},
            {"at": False},
            {"cut": "true"},
            {"execute": "bad"},
            {"look": [0, 0, 1, 1]},
        ]:
            with self.subTest(patch=patch), self.assertRaises(Invalid):
                parse_track({**example, "shots": [{**example["shots"][0], **patch}]}, 10.0)

    def test_cut_and_timing(self):
        timeline = parse_track(json.loads(SAMPLE.read_text("utf8")), 12.0)
        self.assertEqual([round(v[0], 4) for v in timeline if v[-1]], [3.0, 6.0, 9.6])

    def test_license_and_tamper(self):
        for mode in ("addon", "standalone"):
            scripts, extras = build_camera(SAMPLE, mode, 12.0)
            self.assertEqual(mode, verify_camera(scripts, extras, 12.0))
            code = next(iter(scripts.values()))[8:]
            self.assertIn(b"SPDX-License-Identifier: MPL-2.0", code)
            self.assertEqual(code.startswith(b"-- IAS-Addon: 1 "), mode == "addon")
            self.assertEqual(extras["LICENSE"], (ROOT / "LICENSE").read_bytes())
            extras["camera.json"] = b"{}"
            with self.assertRaises(Invalid):
                verify_camera(scripts, extras, 12.0)

    @unittest.skipUnless(LuaRuntime, "install lupa for optional Lua checks")
    def test_replay_and_release(self):
        for mode in ("standalone", "addon"):
            with self.subTest(mode=mode):
                scripts, _ = build_camera(SAMPLE, mode, 12.0)
                vm = LuaRuntime(unpack_returned_tuples=True)
                vm.execute((ROOT / "tests/camera_fixture.lua").read_text("utf8"))
                vm.globals().host = vm.execute(next(iter(scripts.values()))[8:].decode("utf8"))
                vm.execute("exercise()")
