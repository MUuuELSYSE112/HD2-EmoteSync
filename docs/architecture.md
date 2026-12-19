# How the native audio path works

[中文制作指南](authoring.md) · [English quick start](english.md)

The builder reads stock data on disk, writes a new patch in a temporary directory beside the destination, then opens the ZIP again to check it. Playback is entirely event-driven. The optional camera observes animation time and never requests an audio event.

```mermaid
flowchart LR
    A[Salute] --> B[Intro or dance]
    B --> C[Play cue]
    C --> D[Stop previous track]
    D --> E[Play stereo WEM]
    B -->|Move| F[Release]
    B -->|Finish| G[Hold]
    G -->|Move in stock mode| F
    F --> H[Stop song with 100 ms fade]
    F --> I[Return to idle]
```

## Stock profile

The Windows profile targets the six stock resources found in archive `18235e0c9ec0e636` on Build 27243501. The reader uses the DSAA index and decompresses the required DSAR ranges, including LZ4 blocks. It ignores deployed mod patches. [profile.py](../emotesync/profile.py) pins unmodified resources by SHA-256. A matching build number alone never authorizes an edit.

| Resource | Identifier | Change |
| --- | --- | --- |
| Salute intro | `070b422612518deb` | Keep stock, or insert one play marker into both copies of a custom clip. |
| Salute release | `39250e5b6313a0b2` | Stop at 0 and again at 0.55 s. Preserve the original keys and sounds. |
| Salute hold | `e32b270524630569` | Read-only reference. |
| Player state machine | `4d1c334d294dfa97` | Six direct movement exits from state 147 go to 148, then 0. Stock mode also redirects six hold exits from 149. |
| Player sound bank and dependency | `b24140866a2fb24b` | Rebuild the bank while retaining its name, dependency and original build header. |

## Wwise routing

Animation marker IDs, Wwise events and Stingray resources are separate identifiers. Reuse the native marker-to-event mapping. The builder preserves both stock stop actions and the original release sound.

| Animation marker | Wwise event | Sequence |
| --- | --- | --- |
| `6c943473` | `227117437` | Stock stop → stop song → play song |
| `47e68a70` | `1760637639` | Stock stop → stop song → play release sound |

The two extra stop actions are scoped to container `816354836` across emitters, so a fresh emitter on exit can still stop the previous voice. The mixer routes this container to UI/SFX with stereo positioning. Shared events may also start or stop another actor's song. Game music volume does not control this path.

All six random Sound objects resolve to the selected track. For PCM the six voices share one embedded recording to limit memory use. Vorbis keeps six copies under the original six media IDs, consistent with the earlier stereo dance prototype. Other bank media remain intact. [bank.py](../emotesync/bank.py) rebuilds aligned DIDX/DATA sections plus HIRC and validates the rendered layout.

## Verification

Run the game-independent tests from the repository root. They create small synthetic fixtures and run both optional camera entry points under Lua 5.1.

```powershell
py -3 -m pip install -r requirements-dev.txt
py -3 -m unittest discover -v
py -3 -m ruff check emotesync tests
```

For the stock integration check, set `HD2_TEST_GAME` to a matching installation. The check builds a temporary example, verifies movement and stop actions, compares the indexed media with stock, and rejects an intentionally damaged stop action. It does not deploy any files.

```powershell
$env:HD2_TEST_GAME = "D:\SteamLibrary\steamapps\common\Helldivers 2"
py -3 -m unittest tests.test_build.LocalBuild -v
```

The following additional tests were performed privately on the 1.0 builder using Wwise 2024.1.3 in offline rendering mode. The SDK test profile used a disposable copy of the bank with a standard SDK version field. The actual game package retains its stock header. Neither the SDK nor the recordings are needed by the unit suite.

| Input | Playback | Offline checks |
| --- | --- | --- |
| Original 12 s melody | PCM and Vorbis | Both durations 12,000 ms, 40 cancellation sequences per codec |
| Local 218.6 s track with a 218.8 s dance | PCM and Vorbis | Both durations 218,600 ms, 40 cancellation sequences per codec |

Each run checked a complete render, silence after release, and a sequence of three play requests across different emitters. A separate test compared a 12 s PCM render against WwiseConsole PCM output sample for sample. Those results cover offline audio and game-data structure. Verify real-time behavior for each new patch in game, including a cancellation before the first cut and a second play after moving.

## Working on a new build

Work from freshly read game data. Compare the two animation formats, bone layout, transition keys, bank header, voice children, event targets, mixer and exit cues before accepting new hashes. Keep input data, generated ZIPs, SDK components and third-party tracks outside version control.

[HD2MM manifest format](https://teutinsa.github.io/hd2mm-site/docs/manifest/v1.html) · [Community audio modding guide](https://boxofbiscuits97.github.io/HD2-Modding-Wiki/dev/audio/overview.html) · [License](../LICENSE)
