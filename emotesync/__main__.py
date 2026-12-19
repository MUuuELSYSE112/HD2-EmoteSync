# SPDX-License-Identifier: MPL-2.0
"""Command line for authors. Run from the checkout with python -m emotesync."""

import argparse
import json
import struct
import sys
import zipfile
from pathlib import Path

from . import __version__
from .audio import find_tool
from .builder import Build, build, inspect
from .common import BUILD
from .game import game_path
from .profile import load_stock


def paths(cmd):
    cmd.add_argument("--game", type=Path, help="Game root or data/ (default: HD2_GAME or Steam)")
    cmd.add_argument("--wwise", type=Path, help="Path to WwiseConsole.exe (2024.1)")
    cmd.add_argument("--ffmpeg", type=Path, help="Path to ffmpeg executable")


def parser():
    p = argparse.ArgumentParser(
        prog="python -m emotesync", description="Native Wwise music for HD2 salute animations"
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    paths(sub.add_parser("doctor", help="Check stock signatures and local tools; write nothing"))
    sub.add_parser("gui", help="Open the desktop builder (Tkinter)")
    sub.add_parser("inspect", help="Verify a ZIP built by this tool").add_argument(
        "archive", type=Path
    )
    for name, title in [
        ("demo", "Build an original 12-second stereo example"),
        ("build", "Build your own soundtrack"),
    ]:
        cmd = sub.add_parser(name, help=title)
        paths(cmd)
        cmd.add_argument(
            "--codec",
            choices=["auto", "pcm", "vorbis"],
            default="auto",
            help="auto: pass through WEM, encode other sources as PCM; vorbis uses WwiseConsole",
        )
        cmd.add_argument(
            "-o",
            "--out",
            "--output",
            dest="output",
            type=Path,
            required=True,
            help="New HD2MM .zip (outside the game)",
        )
        cmd.add_argument(
            "--force",
            action="store_true",
            help="Replace an existing output ZIP only after successful checks",
        )
        if name == "demo":
            cmd.set_defaults(name="Stereo Salute", author="HD2-EmoteSync")
            continue
        cmd.add_argument("--name", required=True, help="Stable mod title")
        cmd.add_argument("--author", required=True, help="Public author credit")
        cmd.add_argument(
            "--audio",
            type=Path,
            required=True,
            help="PCM WAV, Windows Vorbis or PCM WEM, or FFmpeg-readable music",
        )
        cmd.add_argument(
            "--motion",
            type=Path,
            help="91-bone raw HD2 clip or a single salute replacement patch/ZIP",
        )
        cmd.add_argument(
            "--cue", type=float, help="Play marker in the dance, seconds (default: 0.20)"
        )
        cmd.add_argument(
            "--trim-start",
            type=float,
            default=0.0,
            help="Discard this many source seconds before encoding",
        )
        cmd.add_argument(
            "--gain-db", type=float, default=0.0, help="Gain from -60 to 0 dB, via FFmpeg"
        )
        cmd.add_argument(
            "--fit", action="store_true", help="Explicitly pad or trim PCM to the dance window"
        )
        cmd.add_argument("--camera", type=Path, help="Optional camera JSON for a custom dance")
        cmd.add_argument(
            "--camera-mode",
            choices=["standalone", "addon"],
            default="standalone",
            help="Standalone Lua boot or an existing IAS-compatible host",
        )
    return p


def main(argv=None):
    args = vars(parser().parse_args(argv))
    action = args.pop("cmd")
    try:
        if action == "gui":
            from .gui import launch

            launch()
            return 0
        if action == "inspect":
            result = inspect(args["archive"])
        elif action == "doctor":
            game = game_path(args["game"])
            rows = load_stock(game)
            result = {"game": str(game), "profile": BUILD, "verified_assets": len(rows)}
            for label, tool in [("wwise", "WwiseConsole"), ("ffmpeg", "ffmpeg")]:
                path = find_tool(tool, args[label])
                result[label] = str(path) if path else None
            result["wem_passthrough"] = True
        else:
            args["game"] = game_path(args["game"])
            result = build(Build(**args), lambda msg: print(msg, file=sys.stderr, flush=True))
            result["output"] = str(args["output"].resolve())
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (
        ValueError,
        OSError,
        KeyError,
        IndexError,
        struct.error,
        RuntimeError,
        zipfile.BadZipFile,
        ImportError,
    ) as exc:
        print(f"HD2-EmoteSync: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
