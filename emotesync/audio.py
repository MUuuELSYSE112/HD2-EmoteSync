# SPDX-License-Identifier: MPL-2.0
"""Local WwiseConsole conversion. Ready-made Vorbis WEMs need no audio tools."""

import math
import os
import shutil
import subprocess
import sys
import wave
from array import array
from pathlib import Path
from xml.etree import ElementTree as ET

from .bank import MAX_SECONDS, MAX_WEM, inspect_wem, pcm_wem
from .common import MIB, RATE, Invalid, require


def find_tool(tool, explicit=None):
    if explicit:
        path = Path(explicit).expanduser().resolve()
        require(path.is_file(), f"Cannot find {tool} at {path}")
        return path
    found = shutil.which(tool)
    if found:
        return Path(found).resolve()
    if tool == "WwiseConsole":
        roots = [
            Path(os.environ.get(k, "C:/Program Files (x86)")) / "Audiokinetic"
            for k in ("ProgramFiles(x86)", "ProgramFiles")
        ]
        if os.environ.get("WWISEROOT"):
            roots.insert(0, Path(os.environ["WWISEROOT"]).parent)
        for root in roots:
            choices = sorted(root.glob("Wwise2024.1*/Authoring/x64/Release/bin/WwiseConsole.exe"))
            if choices:
                return choices[-1].resolve()
    return None


def _run(args, folder):
    # The converter only works in this build's temporary directory, not an
    # existing authoring project. Keep its scratch files out of the repo.
    env = {**os.environ, "TMP": str(folder), "TEMP": str(folder), "TMPDIR": str(folder)}
    if os.name == "nt" and "wwiseconsole" in str(args[0]).lower():
        for key in ["APPDATA", "LOCALAPPDATA"]:
            child = folder / key
            child.mkdir(exist_ok=True)
            env[key] = str(child)
    try:
        job = subprocess.run(
            [str(a) for a in args],
            cwd=folder,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=600,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise Invalid(f"{Path(args[0]).name} timed out") from exc
    if job.returncode:
        log = job.stdout.decode("utf8", "replace").strip()
        raise Invalid(f"{Path(args[0]).name} returned {job.returncode}: {log[-1800:]}")


def demo_audio(path):
    """Generate a 12 s stereo cue with alternating pitches and panning."""
    notes = (220, 330, 440, 550, 495, 330, 440, 660, 330, 440, 550, 825, 660, 550, 440, 330)

    def samples():
        for i in range(24):
            pitch = notes[i % len(notes)]
            for j in range(RATE // 2):
                t = j / RATE
                env = min(1.0, t * 120) * math.exp(-7 * t) * min(1.0, (0.5 - t) * 80)
                v = env * (
                    0.32 * math.sin(math.tau * pitch * t)
                    + 0.09 * math.sin(math.tau * 2 * pitch * t)
                )
                bass = 0.16 * math.sin(math.tau * 110 * t) * env if i % 2 == 0 else 0.0
                left, right = (0.5, 1.0) if i % 2 else (1.0, 0.5)
                yield round((v * left + bass) * 32767)
                yield round((v * right + bass) * 32767)

    pcm = array("h", samples())
    if sys.byteorder != "little":
        pcm.byteswap()
    with wave.open(str(path), "wb") as f:
        f.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        f.writeframes(pcm.tobytes())


def _pcm(path):
    try:
        with wave.open(str(path), "rb") as f:
            if (f.getframerate(), f.getnchannels(), f.getsampwidth(), f.getcomptype()) != (
                RATE,
                2,
                2,
                "NONE",
            ):
                return None
            return f.getnframes()
    except (EOFError, wave.Error):
        return None


def _prepare(source, dest, ffmpeg, trim, gain, fit_frames):
    frames = _pcm(source) if source.suffix.lower() == ".wav" else None
    if frames and not gain:
        require(trim < frames, "Trim removes the entire input")
        count = fit_frames if fit_frames is not None else frames - trim
        require(0 < count <= MAX_SECONDS * RATE, "Audio must be 0–300 s after trimming")
        with wave.open(str(source), "rb") as f:
            f.setpos(trim)
            take = min(count, frames - trim)
            pcm = f.readframes(take)
        require(len(pcm) == 4 * take, "Truncated PCM audio")
        with wave.open(str(dest), "wb") as f:
            f.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
            f.writeframes(pcm + bytes(4 * (count - take)))
        return count
    program = find_tool("ffmpeg", ffmpeg)
    require(
        program,
        "FFmpeg is required here. Use --ffmpeg PATH, a stereo 48 kHz PCM16 WAV or a ready WEM.",
    )
    filters = [f"aresample={RATE}", f"atrim=start_sample={trim}", "asetpts=PTS-STARTPTS"]
    if gain:
        filters.append(f"volume={gain:g}dB")
    _run(
        [
            program,
            "-nostdin",
            "-v",
            "error",
            "-n",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            source,
            "-map",
            "0:a:0",
            "-vn",
            "-af",
            ",".join(filters),
            "-t",
            str(MAX_SECONDS + 1),
            "-ar",
            RATE,
            "-ac",
            2,
            "-c:a",
            "pcm_s16le",
            dest,
        ],
        dest.parent,
    )
    actual = _pcm(dest)
    require(
        actual and (actual <= MAX_SECONDS * RATE or fit_frames),
        "Audio is empty or exceeds 300 s; trim it or explicitly fit it to a motion",
    )
    if fit_frames is not None and actual != fit_frames:
        raw = dest.with_name("decoded.wav")
        dest.rename(raw)
        return _prepare(raw, dest, None, 0, 0, fit_frames)
    return actual


def encode(
    folder,
    source=None,
    *,
    wwise=None,
    ffmpeg=None,
    trim_seconds=0.0,
    gain_db=0.0,
    fit_frames=None,
    codec="auto",
):
    """Return a standalone WEM. folder must be a fresh private working folder."""
    folder = Path(folder).resolve()
    require(codec in ("auto", "pcm", "vorbis"), "Unknown audio codec")
    require(
        math.isfinite(trim_seconds) and 0 <= trim_seconds <= MAX_SECONDS, "Invalid --trim-start"
    )
    require(math.isfinite(gain_db) and -60 <= gain_db <= 0, "--gain-db must be between -60 and 0")
    if fit_frames is not None:
        require(0 < fit_frames <= MAX_SECONDS * RATE, "Invalid target duration")
    if source is None:
        source = folder / "example.wav"
        demo_audio(source)
    else:
        source = Path(source).resolve()
    require(
        source.is_file() and source.stat().st_size <= 512 * MIB,
        "Choose a local audio file of at most 512 MiB",
    )
    if source.suffix.lower() == ".wem":
        require(
            not (trim_seconds or gain_db or fit_frames is not None),
            "WEM passthrough cannot trim, adjust gain or fit. Use a PCM WAV instead.",
        )
        require(source.stat().st_size <= MAX_WEM, "WEM exceeds 56 MiB")
        wem = source.read_bytes()
        require(codec in ("auto", inspect_wem(wem).codec), "A supplied WEM cannot be transcoded")
        return wem
    require(
        source.suffix.lower()
        in {".wav", ".flac", ".ogg", ".mp3", ".opus", ".m4a", ".aac", ".aif", ".aiff"},
        "Use WAV, FLAC, MP3, Ogg, Opus, AAC, M4A, AIFF or a prepared .wem",
    )
    wavefile = folder / "song.wav"
    count = _prepare(source, wavefile, ffmpeg, round(trim_seconds * RATE), gain_db, fit_frames)
    if codec != "vorbis":
        with wave.open(str(wavefile), "rb") as f:
            data = pcm_wem(f.readframes(count))
        require(inspect_wem(data).frames == count, "PCM conversion lost samples")
        return data
    console = find_tool("WwiseConsole", wwise)
    require(console, "Install Wwise Authoring 2024.1, pass --wwise PATH or select --codec pcm")
    project = folder / "Convert" / "Convert.wproj"
    _run([console, "create-new-project", project, "--platform", "Windows"], folder)
    sources = ET.Element("ExternalSourcesList", SchemaVersion="1", Root=str(folder))
    ET.SubElement(
        sources,
        "Source",
        Path=str(wavefile),
        Conversion="Vorbis Quality High",
        Destination="song.wav",
    )
    source_list = folder / "song.wsources"
    ET.ElementTree(sources).write(source_list, encoding="utf-8", xml_declaration=True)
    _run(
        [
            console,
            "convert-external-source",
            project,
            "--source-file",
            source_list,
            "--output",
            folder / "wem",
            "--platform",
            "Windows",
        ],
        folder,
    )
    target = folder / "wem" / "Windows" / "song.wem"
    require(
        target.is_file() and target.stat().st_size <= 16 * MIB,
        "Wwise produced no WEM or exceeded 16 MiB",
    )
    data = target.read_bytes()
    require(inspect_wem(data).frames == count, "Wwise changed the sample count")
    return data
