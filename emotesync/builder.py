# SPDX-License-Identifier: MPL-2.0
"""Build in isolation, validate from the serialized ZIP, then publish locally."""

import math
import os
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .archive import LUA, load_dance, read_archive, write_archive
from .audio import encode
from .bank import inspect_wem, replace_song, validate_song
from .common import BANK, BUILD, DEPENDENCY, ENTER, EXIT, MACHINE, RATE, Invalid, require
from .motion import (
    DANCE_START,
    STOCK_START,
    exit_clip,
    prepare_dance,
    route_movement,
    verify_exit,
    verify_intro,
    verify_movement,
)
from .profile import check_stock, load_stock


@dataclass(frozen=True)
class Build:
    game: Path
    output: Path
    audio: Path | None = None
    motion: Path | None = None
    name: str = "Salute Soundtrack"
    author: str = "Local author"
    cue: float | None = None
    trim_start: float = 0.0
    gain_db: float = 0.0
    fit: bool = False
    camera: Path | None = None
    camera_mode: str = "standalone"
    codec: str = "auto"
    wwise: Path | None = None
    ffmpeg: Path | None = None
    force: bool = False


def _label(text, limit):
    require(
        isinstance(text, str)
        and 1 <= len(text.strip()) <= limit
        and text.strip().isprintable()
        and not set(text).intersection('<>:"/\\|?*')
        and not text.strip().endswith("."),
        f"Use a printable label of 1–{limit} characters without path or Windows filename symbols",
    )
    return text.strip()


def _manifest(name, author, custom, camera):
    guid = uuid.uuid5(uuid.NAMESPACE_URL, "HD2-EmoteSync/v1/" + author + "/" + name)
    act = "Custom dance" if custom else "Standard salute"
    mode = act + " + native Wwise"
    if camera != "off":
        mode += " + camera (" + camera + ")"
    return {
        "Version": 1,
        "Guid": str(guid),
        "Name": name,
        "Author": author,
        "Description": f"{mode}. Move to stop. Volume: SFX. HD2 Build {BUILD}.",
        "Options": [
            {"Name": mode, "Description": "Play on salute; move to cancel.", "Include": ["Addon"]}
        ],
    }


def _readme(manifest, camera):
    tip = {
        "standalone": "Standalone camera uses the Lua boot entry. Disable other boot loaders.",
        "addon": "Camera needs an existing IAS-compatible Lua loader.",
        "off": "Native audio only. No script loader required.",
    }[camera]
    return f"""{manifest["Name"]} — {manifest["Author"]}
HD2-EmoteSync {__version__} | HD2 Build {BUILD}
Import this ZIP in HD2MM. Enable it, deploy, and restart the game.
Select Salute. Move to stop. Use the sound effects volume control.
{tip}
Only one salute replacement, player state machine and foley_player bank can win.
Other users of the same game events can start or stop the track.
Check the permissions for all input assets before sharing.

在 HD2MM 中导入 ZIP，启用、应用，重启游戏。使用原版敬礼开演，移动取消。
歌曲音量跟随音效。关闭其他敬礼、玩家状态机或 foley_player 音库替换。
同一声音事件被其他动作或角色调用时，也可能引发起播或停歌。
"""


def inspect(path):
    """Verify our own format from disk. Do not import or execute mod code."""
    manifest, rows, extras = read_archive(path)
    require(isinstance(manifest, dict), "Invalid mod manifest")
    name = _label(manifest.get("Name"), 80)
    author = _label(manifest.get("Author"), 64)
    scripts = {k: v for k, v in rows.items() if k[1] == LUA}
    require(
        set(rows) - set(scripts) == {MACHINE, ENTER, EXIT, BANK, DEPENDENCY},
        "Unexpected game resources",
    )
    stock, start, length = verify_intro(rows[ENTER])
    verify_exit(rows[EXIT])
    verify_movement(rows[MACHINE], stock)
    check_stock(DEPENDENCY, rows[DEPENDENCY])
    info = validate_song(rows[BANK])
    if length is not None:
        require(start + info.seconds <= length + 2 / RATE, "Audio extends beyond the dance")
    mode = "off"
    if scripts or extras:
        from .camera import verify_camera

        mode = verify_camera(scripts, extras, length)
    require(
        manifest == _manifest(name, author, not stock, mode),
        "Manifest differs from this package profile",
    )
    return dict(
        name=name,
        author=author,
        guid=manifest["Guid"],
        build=BUILD,
        mode="stock" if stock else "dance",
        camera=mode,
        cue_seconds=round(start, 6),
        audio_seconds=round(info.seconds, 6),
        audio_end_seconds=round(start + info.seconds, 6),
        dance_seconds=round(length, 6) if length is not None else None,
        movement_routes=12 if stock else 6,
        stop_times=[0, 0.55],
        fade_ms=100,
        rate=RATE,
        channels=2,
        frames=info.frames,
        codec=info.codec,
        song_voices=6,
        media_copies=1 if info.codec == "pcm" else 6,
        wem_sha256=info.digest,
    )


def _paths(cfg):
    target = Path(cfg.output).expanduser().absolute()
    require(target.suffix.lower() == ".zip", "Use a .zip output path")
    require(not target.is_symlink(), "Refusing to replace a symbolic link")
    actual = target.resolve()
    game = Path(cfg.game).expanduser().resolve()
    protected = (
        game.parent if game.name.lower() == "data" and (game / "bundles.nxa").exists() else game
    )
    require(not actual.is_relative_to(protected), "Keep the output outside the game directory")
    for src in (cfg.motion, cfg.camera, cfg.audio):
        if src:
            require(actual != Path(src).resolve(), "Output would overwrite an input")
    require(
        not target.exists() or (cfg.force and target.is_file()),
        "Output exists. Choose another filename or pass --force.",
    )
    return game, target


def build(cfg: Build, log=lambda message: None):
    game, target = _paths(cfg)
    name = _label(cfg.name, 80)
    author = _label(cfg.author, 64)
    stock = cfg.motion is None
    if stock:
        require(
            cfg.cue is None and not cfg.fit and not cfg.camera,
            "--cue, --fit and --camera need a custom --motion",
        )
    require(
        cfg.camera is not None or cfg.camera_mode == "standalone",
        "--camera-mode addon needs --camera",
    )
    log("Reading stock player resources and verifying the game profile")
    source = load_stock(game)
    start = STOCK_START
    duration = None
    intro = source[ENTER]
    if not stock:
        start = DANCE_START if cfg.cue is None else cfg.cue
        require(math.isfinite(start) and start > 0, "Expected a positive cue time")
        intro, duration = prepare_dance(load_dance(cfg.motion), start)
    rows = {
        ENTER: intro,
        EXIT: exit_clip(source[EXIT]),
        MACHINE: route_movement(source[MACHINE], stock),
        DEPENDENCY: source[DEPENDENCY],
    }
    camera = "off"
    extras = {}
    if cfg.camera:
        from .camera import build_camera

        camera = cfg.camera_mode
        script, extras = build_camera(cfg.camera, camera, duration)
        rows.update(script)
    manifest = _manifest(name, author, not stock, camera)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".emotesync-") as tmp:
        folder = Path(tmp)
        log("Preparing audio locally (Wwise, 48 kHz stereo)")
        fit = round((duration - start) * RATE) if cfg.fit else None
        wem = encode(
            folder,
            cfg.audio,
            wwise=cfg.wwise,
            ffmpeg=cfg.ffmpeg,
            trim_seconds=cfg.trim_start,
            gain_db=cfg.gain_db,
            fit_frames=fit,
            codec=cfg.codec,
        )
        info = inspect_wem(wem)
        if duration is not None:
            require(
                start + info.seconds <= duration + 2 / RATE,
                f"Audio ends at {start + info.seconds:.4f}s but motion ends at {duration:.4f}s. "
                "Trim the source, or use --fit on non-WEM input to pad or trim explicitly.",
            )
        log("Rebuilding six song voices, their mixer and both events")
        rows[BANK] = replace_song(source[BANK], wem)
        del source
        candidate = folder / "checked.zip"
        write_archive(candidate, rows, manifest, _readme(manifest, camera), extras)
        del rows
        log("Re-reading the ZIP, movement paths, markers, media and stop actions")
        result = inspect(candidate)
        require(result["wem_sha256"] == info.digest, "Embedded WEM does not match the input")
        if cfg.force:
            os.replace(candidate, target)
        else:
            # Exclusive destination. Keep existing files intact even in a race.
            try:
                os.link(candidate, target)
            except FileExistsError:
                raise Invalid("Destination already exists") from None
            except OSError:
                import shutil

                with target.open("xb") as dst:
                    try:
                        with candidate.open("rb") as src:
                            shutil.copyfileobj(src, dst)
                    except Exception:
                        dst.close()
                        target.unlink(missing_ok=True)
                        raise
    return result
