# HD2-EmoteSync

Give the HELLDIVERS 2 salute a soundtrack. The game plays your recording with its own Wwise engine, fades it out when you move and starts over on the next salute. You can pair it with your own HD2 dance and optional camera shots.

[中文首页](../README.md) · [Format and verification](architecture.md) · [License](../LICENSE) · [Contributors](../CONTRIBUTORS.md)

## Build a working example

You need a local Steam installation on Windows and [64-bit Python](https://www.python.org/downloads/windows/) 3.10 or newer with Tk, pip and venv. Python 3.12 is recommended. The current profile checks the stock resources used by Steam Build **27243501**. If the game changes one of those resources, the builder stops and reports the mismatch.

1. [Download the source ZIP](https://github.com/MUuuELSYSE112/HD2-EmoteSync/archive/refs/heads/main.zip) and extract it to a writable folder outside the game. Double-click **Start.cmd**. On the first run it creates a project-local virtual environment and installs `lz4`.
2. Check the detected game directory. Leave the audio and motion fields empty and click **Build ZIP**. The tool generates a 12-second stereo melody, reads stock assets, builds a patch and checks the result.
3. Close the game. Import the resulting `dist/Salute.zip` into HD2MM, enable it, deploy and relaunch. Disable other salute, player state machine and player foley replacements for the test.
4. Select **Salute** on the ship. Listen for alternating left and right notes. Walk to stop. Salute again to restart. The track follows the game's **sound effects** volume.

The generated audio-only patch needs no runtime helper, external audio player, IAS or MMD component. The game files stay untouched until you deploy your mod in the manager.

## CLI

Run these from the extracted repository root. You can substitute your virtual environment's Python for `py -3`.

```powershell
py -3 -m pip install -r requirements.txt
py -3 -m emotesync doctor
py -3 -m emotesync demo -o dist/Example.zip
py -3 -m emotesync inspect dist/Example.zip
```

If discovery fails, pass `--game "D:\SteamLibrary\steamapps\common\Helldivers 2"` after the subcommand, or set `HD2_GAME`. A missing optional converter in the doctor output does not affect the PCM demo.

### Add a soundtrack to the stock salute

Substitute your own credit, title and file path. The stock cue fires at 0.533 seconds. Both the intro and the hold state route movement to the release animation.

```powershell
py -3 -m emotesync build --name "Bridge Radio" --author "YourName" --audio local/song.wav -o dist/Radio.zip
```

| Source | Authoring tools |
| --- | --- |
| 48 kHz stereo 16-bit PCM WAV | Python and lz4. Default output is Wwise PCM. |
| MP3, FLAC, Ogg, Opus, AAC, M4A, AIFF and other WAVs | Add [FFmpeg](https://ffmpeg.org/download.html) to PATH or use `--ffmpeg PATH`. |
| Ready Windows Vorbis or PCM16 WEM | Pass-through with `--codec auto`. Keep editing options off. |
| Smaller output for long tracks | Use `--codec vorbis` with Wwise Authoring 2024.1. Point `--wwise` to WwiseConsole.exe if needed. |

The track limit is 300 seconds. PCM uses about 11 MiB per minute. Vorbis WEM files must fit within 16 MiB. Keep name and author stable for upgrades. Change the title for a separate mod. Use a new output name or specify `--force` for a checked replacement.

### Pair a song with your own dance

Supply an uncompressed, dual-copy 91-bone HD2 animation, a patch file or an HD2MM ZIP with a single matching replacement for the salute intro. The importer reads just the matching clip. Convert and retarget VMD or FBX motion to HD2 first.

```powershell
py -3 -m emotesync build --name "My Dance" --author "YourName" --motion local/dance.zip --audio local/song.wav --cue 0.20 --fit --camera examples/camera.json -o dist/Dance.zip
```

- `--cue` sets the start event on the dance timeline. The default is 0.20 s. `--trim-start` cuts seconds from the recording. Use it only when needed. `--gain-db` accepts -60 to 0 dB and uses FFmpeg for gain changes.
- `--fit` explicitly trims or pads to the remaining dance time. Without it, a track extending past the animation is rejected. Shorter audio ends early. Supply an editable input such as WAV to change the length or gain.
- For a 218.8 s animation and a cue at 0.2 s, the audio window is 218.6 s. Check `audio_end_seconds` with `inspect`.
- The [camera JSON](../examples/camera.json) is optional. Omit it for the regular game view. Positions are in meters from the starting avatar pose, X right, Y forward, Z up. Set `eye`, `look` and vertical `fov` in degrees. Start at zero, then increase `at` in seconds or fractions of the clip. A key with `"cut": true` holds the preceding view until the cut.
- The experimental camera defaults to the standalone Lua boot slot. Avoid other boot replacements. Use `--camera-mode addon` with an existing IAS-compatible host. The ZIP includes editable camera source and MPL notices.

## Compatibility and sharing

Enable one track at a time. A shared game sound event can be triggered by another action or another avatar. Audio remains local to clients with the mod. Disable the package and redeploy to restore the game. Test timing, cancellation, replay and camera release on the ship before publishing.

The public repository contains tools and an original synthetic demo. Supply your own installation and authorized materials. Check rights to songs, motion, game data and other inputs separately. See the [MPL 2.0 guide](licensing.md) for framework source distribution. Report problems with your game Build, the failing command, and a short error message in [Issues](https://github.com/MUuuELSYSE112/HD2-EmoteSync/issues). Keep private assets and local paths out of reports.
