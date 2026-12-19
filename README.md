# HD2-EmoteSync

**敬礼时播放自己的音乐，移动时停歌，再次敬礼从头播放。** 为《绝地潜兵 2》制作可直接导入 HD2MM 的原生 Wwise 音频 Mod。可以沿用游戏敬礼，也可以换成自己制作的舞蹈，加上自动分镜。

[English guide](docs/english.md) · [制作与排错](docs/authoring.md) · [工作原理](docs/architecture.md) · [MPL 2.0](LICENSE) · [贡献者](CONTRIBUTORS.md)

| 想做的效果 | 准备的文件 | 玩家运行条件 |
| --- | --- | --- |
| 听 12 秒立体声示例 | 无，工具现场合成 | 游戏和生成的补丁 |
| 给原版敬礼加一首歌 | 音频 | 游戏和生成的补丁 |
| 制作自己的单人舞 | 音频和已转好的 HD2 动作 | 游戏和生成的补丁 |
| 舞蹈自动运镜 | 上述文件和 [JSON 分镜](examples/camera.json) | 包内独立 Lua 入口，或沿用已有 IAS 引导 |

本项目独立于 IAS MMD。音乐由游戏内的 Wwise 负责。默认生成的原生配乐包无需 Lua、MMD 前置、外接播放器或 Wwise SDK。

## 从零做第一个包

准备 Windows 上的 Steam 游戏、[Python 3.10 或更新版](https://www.python.org/downloads/windows/)（推荐 64 位 3.12，含 pip 和 Tk）和 HD2MM。当前适配 **Steam Build 27243501** 所用的玩家资源。工具只读取本机原版数据，构建前比对六项资源。游戏更新后若资源有变化，工具会指出不匹配的项目。

1. [下载源码 ZIP](https://github.com/MUuuELSYSE112/HD2-EmoteSync/archive/refs/heads/main.zip)，解压到可写的独立目录，双击 **Start.cmd**。首次启动会在项目内创建 `.venv` 并下载 `lz4` 依赖。
2. 检查自动识别的游戏目录。第一次先留空音频和动作，点 **生成 Mod**。成功后得到 `dist/Salute.zip`。
3. 退出游戏，在 HD2MM 里导入**生成的 ZIP**，停用其他敬礼、玩家状态机和 `foley_player` 音库替换，启用新包并应用，重新启动游戏。
4. 在舰桥使用原版「敬礼」。听到左右交替的旋律后，按 W 移动，再次敬礼。歌曲音量跟随**音效音量**。
5. 回到工具，填写作品名和作者，选择自己的音频，换个输出文件名即可发布自己的版本。名称和作者共同决定 GUID，同名更新请保持两项一致。

**制作整曲的建议**　优先准备 48 kHz、双声道、16 位 PCM WAV。默认编码在本地完成，不需要安装 Wwise Authoring。MP3、FLAC 等格式需要 [FFmpeg](https://ffmpeg.org/download.html)。希望减小长曲包体时，选择 Vorbis 并安装 [Wwise Authoring](https://www.audiokinetic.com/en/download/) 2024.1。已经有兼容的 WEM 可以直接导入。

## 命令行

在解压后的项目根目录用 PowerShell 运行。也可以把 `py -3` 换成已有虚拟环境的 Python。

```powershell
py -3 -m pip install -r requirements.txt
py -3 -m emotesync doctor
py -3 -m emotesync demo -o dist/Example.zip
py -3 -m emotesync inspect dist/Example.zip
```

只换歌曲时，将自己的 WAV 文件放在 `local/song.wav`，然后执行下方命令。

```powershell
py -3 -m emotesync build --name "Bridge Radio" --author "YourName" --audio local/song.wav -o dist/Radio.zip
```

已有自己的敬礼舞蹈包时，工具只导入其中的起手动作。下例按动作长度裁切或补静音，并使用三次切镜的原创分镜。去掉 `--camera examples/camera.json` 就会保持游戏视角。

```powershell
py -3 -m emotesync build --name "My Dance" --author "YourName" --audio local/song.wav --motion local/dance.zip --cue 0.20 --fit --camera examples/camera.json -o dist/Dance.zip
```

如果 Steam 自动识别失败，在 `doctor`、`demo` 或 `build` 后加 `--game "D:\SteamLibrary\steamapps\common\Helldivers 2"`。更多参数见 [制作指南](docs/authoring.md)。

## 适用范围

- 当前每个包包含一首歌，占用原版敬礼。一次启用一个包。其他动作或角色若触发同一组游戏声音事件，也可能影响歌曲。联机队友不会通过这个包自动获得音频。
- 动作输入支持 91 骨、未压缩、双副本的 HD2 起手动画和含该资源的补丁。VMD、FBX 需要先完成重定向和导出。示例运行不需要动作素材。
- 自动运镜是实验功能。独立模式使用游戏的 Lua 启动入口，已有 IAS 引导请选 Addon。游戏音频处理与镜头运行相互独立。
- 已在本地以原版资源构建，使用 Wwise 2024.1.3 离线渲染验证整曲、取消和重播，以 Lua 5.1 回放验证镜头。公开工具生成的新包仍需在游戏中验收。[测试范围与复现步骤](docs/architecture.md#verification)

## 授权与贡献

框架代码采用 [MPL 2.0](LICENSE)，允许商用。分发包含框架代码的 Mod 时，请向接收者提供对应的 MPL 源码，包括已分发的修改。歌曲、动作、镜头数据和游戏资源各自遵循原授权。仓库提供源码和合成示例，游戏音库由每位作者在本机读取。[授权说明](docs/licensing.md) · [发布指南](docs/releasing.md)

项目发起与维护由 [MUuuELSYSE112](https://github.com/MUuuELSYSE112) 负责。**OpenAI Codex** 作为 AI 开发助手参与工具实现、离线验证、测试与文档编写。[完整贡献名单](CONTRIBUTORS.md)
