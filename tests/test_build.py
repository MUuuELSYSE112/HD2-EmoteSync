# SPDX-License-Identifier: MPL-2.0
"""Self-contained format tests and a guarded integration test for local game owners."""

import os
import struct
import tempfile
import unittest
import wave
import zipfile
from io import BytesIO
from pathlib import Path

from emotesync import archive, bank, motion
from emotesync.audio import encode
from emotesync.builder import Build, build, inspect
from emotesync.common import BANK, ENTER, EXIT, MACHINE, RATE, STEM, Invalid
from emotesync.stock import Bundle


def animation(duration=1.0):
    """Minimal structural fixture only. Contains no game data."""
    prefix = bytearray(3702)
    struct.pack_into("<IIf", prefix, 0, 0, 91, duration)
    body = b"".join(struct.pack("<HI5f", 5, 1, t, 0, 0, 0, 1) for t in (0.1, 0.2, duration))
    return motion._join(bytes(prefix), body)


class StreamTests(unittest.TestCase):
    def test_logical_range_across_two_blocks(self):
        import lz4.block

        raw = b"abcdef"
        part = lz4.block.compress(b"ghijk", store_size=False)
        header = struct.pack("<4s4xI20x", b"DSAR", 2)
        table = struct.pack("<QQIIB7x", 0, 96, len(raw), len(raw), 0) + struct.pack(
            "<QQIIB7x", 6, 102, 5, len(part), 3
        )
        f = BytesIO(header + table + raw + part)
        f.name = "synthetic"
        b = Bundle(f)
        self.assertEqual(b.read(3, 6), b"defghi")
        self.assertEqual(b.read(6, 2), b"gh")
        with self.assertRaises(Invalid):
            b.read(10, 2)

    def test_music_and_explicit_fitting(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "audio.wav"
            with wave.open(str(source), "wb") as wav:
                wav.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
                wav.writeframes(struct.pack("<hh", 7, 13) * 10 + struct.pack("<hh", 22, 33) * 50)
            wem = encode(root, source, trim_seconds=10 / RATE, fit_frames=54)
            info = bank.inspect_wem(wem)
            self.assertEqual((info.frames, info.codec), (54, "pcm"))
            self.assertEqual(wem[64:], struct.pack("<hh", 22, 33) * 50 + bytes(16))
            p = root / "input.wem"
            p.write_bytes(wem)
            self.assertEqual(encode(root, p), wem)
            with self.assertRaises(Invalid):
                encode(root, p, trim_seconds=0.2)
            with self.assertRaises(Invalid):
                encode(root, p, codec="vorbis")
            with self.assertRaises(Invalid):
                encode(root, source, trim_seconds=1)

    def test_damage_and_wrong_format(self):
        wem = bank.pcm_wem(bytes(200))
        wrong_rate = wem[:24] + struct.pack("<I", 44100) + wem[28:]
        for data in [b"", b"OggS", wem[:-1], wrong_rate, wem + b"\0", wem[:-20] + b"ABC"]:
            with self.subTest(n=len(data)), self.assertRaises(Invalid):
                bank.inspect_wem(data)

    def test_marker_order_and_rebuild(self):
        clip = animation()
        modified, duration = motion.prepare_dance(clip, 0.2)
        self.assertEqual(duration, 1.0)
        self.assertEqual(len(modified), len(clip) + 20)
        self.assertEqual(modified[3702 + 26 : 3702 + 36], struct.pack("<HIf", 2, 0x6C943473, 0.2))
        self.assertEqual(motion.prepare_dance(modified, 0.2)[0], modified)
        recued, _ = motion.prepare_dance(modified, 0.45)
        self.assertEqual(recued, motion.prepare_dance(clip, 0.45)[0])
        self.assertAlmostEqual(motion.verify_intro(recued)[1], 0.45)

    def test_bad_clip_copies_and_times(self):
        clip = animation()
        for cue in [0, -1, 1.0, float("inf"), float("nan")]:
            with self.assertRaises(Invalid):
                motion.prepare_dance(clip, cue)
        with self.assertRaises(Invalid):
            motion.prepare_dance(clip[:-1] + b"\x03", 0.2)
        with self.assertRaises(Invalid):
            motion.prepare_dance(animation(0.18), 0.1)
        changed = bytearray(clip)
        struct.pack_into("<I", changed, 4, 90)
        with self.assertRaises(Invalid):
            motion.prepare_dance(bytes(changed), 0.15)

    def test_patch_and_donor_isolation(self):
        clip = animation()
        raw = archive.pack({ENTER: clip, EXIT: b"unused", (5, archive.LUA): b"ignore me"})
        self.assertEqual(archive.parse(raw)[ENTER], clip)
        with tempfile.TemporaryDirectory() as td:
            donor = Path(td) / "dance.zip"
            with zipfile.ZipFile(donor, "w") as z:
                z.writestr(STEM, raw)
                z.writestr("../../unrelated.lua", b"never extract or run this")
            self.assertEqual(archive.load_dance(donor), clip)
            with zipfile.ZipFile(donor, "a") as z:
                z.writestr("variant/" + STEM, raw)
            with self.assertRaises(Invalid):
                archive.load_dance(donor)

    def test_incomplete_patch(self):
        raw = archive.pack({ENTER: animation()})
        with self.assertRaises(Invalid):
            archive.parse(raw[:-1])
        buf = bytearray(raw)
        struct.pack_into("<Q", buf, 72 + 32 + 16, 4)
        with self.assertRaises(Invalid):
            archive.parse(buf)

    def test_existing_output_is_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "original.zip"
            p.write_bytes(b"preserve")
            game = Path(td) / "game"
            with self.assertRaises(Invalid):
                build(Build(game, p))
            with self.assertRaises(Invalid):
                build(Build(game, p, force=True, motion=p))
            with self.assertRaises(Invalid):
                build(Build(game, game / "data" / "oops.zip"))
            self.assertEqual(p.read_bytes(), b"preserve")


@unittest.skipUnless(
    os.environ.get("HD2_TEST_GAME"), "set HD2_TEST_GAME for the local integration test"
)
class LocalBuild(unittest.TestCase):
    def test_stock_music_zip(self):
        from emotesync.profile import load_stock

        path = Path(os.environ["HD2_TEST_GAME"])
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "example.zip"
            result = build(Build(path, target))
            self.assertEqual(result, inspect(target))
            self.assertEqual(result["frames"], 12 * RATE)
            self.assertEqual(result["movement_routes"], 12)
            _, rows, extras = archive.read_archive(target)
            raw = load_stock(path)
            self.assertFalse(extras)
            self.assertEqual(rows[ENTER], raw[ENTER])
            self.assertEqual(
                sum(a != b for a, b in zip(rows[MACHINE], raw[MACHINE], strict=True)), 12
            )
            self.assertEqual(len(rows[EXIT]) - len(raw[EXIT]), 40)
            before = dict(bank._media(bank._chunks(raw[BANK])))
            after = dict(bank._media(bank._chunks(rows[BANK])))
            self.assertEqual(before.keys(), after.keys())
            self.assertEqual([k for k in before if before[k] != after[k]], [bank.SHARED_PCM])
            changed = bytearray(rows[BANK])
            marker = struct.pack("<HI", 0x0102, bank.SONG)
            self.assertEqual(changed.count(marker), 2)
            changed[changed.index(marker)] = 3
            with self.assertRaises(Invalid):
                bank.validate_song(bytes(changed))
