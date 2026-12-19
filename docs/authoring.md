# 制作自己的 Wwise 配乐 Mod

[返回首页](../README.md) · [分镜示例](../examples/camera.json) · [技术说明](architecture.md)

## 选择音频路径

| 手里的文件 | 工具设置 | 本机需要 |
| --- | --- | --- |
| 48 kHz 双声道 PCM16 WAV | Auto 或 PCM | Python 和 lz4 |
| MP3、FLAC、OGG、Opus、M4A、AAC、AIFF 或其他 WAV | Auto 或 PCM | 另装 FFmpeg |
| 兼容 Windows Wwise PCM16 或 Vorbis WEM | Auto | Python 和 lz4，音频直接使用 |
| 计划制作小体积整曲 | Vorbis | WwiseConsole 2024.1，非标准 WAV 另需 FFmpeg |

默认 Auto 将 WEM 原样封装，其他文件转为无损 PCM。每分钟双声道 PCM 约占 11 MiB。原生素材每个包最多 300 秒，Vorbis WEM 上限 16 MiB，PCM WEM 上限 56 MiB。选择适合短音效或整曲的路径即可。

安装 Python 后，双击仓库的 `Start.cmd`。命令行用户在项目目录执行 `py -3 -m pip install -r requirements.txt`。如果已运行过启动器，可使用 `.\.venv\Scripts\python.exe -m emotesync gui`。查看本机识别结果用 `py -3 -m emotesync doctor`。其中 `wwise` 或 `ffmpeg` 为 `null` 表示该可选工具未找到。

如需手动指定位置，在图形界面选择文件，或传入 `--wwise "…\WwiseConsole.exe"` 和 `--ffmpeg "…\ffmpeg.exe"`。Windows 上会尝试读取 Steam 库，也可把环境变量 `HD2_GAME` 设为游戏目录。

## 原版敬礼

```powershell
py -3 -m emotesync build --name "Morning Call" --author "YourName" --audio local/intro.wav -o dist/Morning.zip
```

起播标记位于原版敬礼第 0.533 秒。角色约 0.98 秒后保持敬礼，音乐继续。移动会经过收手动作，淡出音乐。原版模式不接受自定义起播点、自动裁切和运镜。

## 让舞蹈和音乐对齐

准备一份你有权使用的单人敬礼动画。可以传入原始 `.animation`、HD2 补丁主文件或只含一份目标敬礼动作的 ZIP。工具按资源 ID `070b422612518deb` 读取动作，忽略原包里的脚本、旧音轨、状态机和其他资源。若一个 ZIP 有多个动作选项，请单独选中所需的补丁主文件。

下例演示如何处理带有 0.2 秒前导静音的音乐。示例文件名请换成你自己的文件。

```powershell
py -3 -m emotesync build --name "Solo" --author "YourName" --motion local/dance.zip --audio local/song.flac --trim-start 0.2 --cue 0.2 --gain-db -4 --codec vorbis -o dist/Solo.zip
py -3 -m emotesync inspect dist/Solo.zip
```

- `--cue` 控制游戏在舞蹈开始多久后触发播放，默认 0.20 秒。
- `--trim-start` 从音源开头移除指定秒数，默认保留全曲。开头已经有音乐时，请保留首拍。
- `--gain-db` 支持 -60 至 0 dB。调整增益会调用 FFmpeg。优先在音源中处理响度，给混音留出余量。
- `--fit` 明确允许按可用时长截掉尾部或补齐静音。工具保留原速。默认拒绝越过舞蹈终点的长音频。较短音频会提前结束。
- 成品 WEM 直接使用，调整时长或增益时请改用源 WAV。若文件中包含预设循环点，请先重新导出单次播放版本。

例如动作长度 218.8 秒，起播点 0.2 秒，完整音轨应为 218.6 秒，即每声道 10,492,800 个采样帧。检查 `inspect` 输出的 `audio_end_seconds` 和 `dance_seconds`，再在游戏里试听开头、中段和结尾。

## 自动镜头

复制 [examples/camera.json](../examples/camera.json) 并修改。指定 `--camera local/shots.json` 后，选择 `--camera-mode standalone` 或 `--camera-mode addon`。默认 standalone 将镜头脚本装入启动入口。启用其他接管该入口的加载器时，请切换到兼容的 IAS Addon 模式或去掉镜头。

```json
{
  "unit": "seconds",
  "shots": [
    {"at": 0, "eye": [0, 4, 1.2], "look": [0, 0, 1.0], "fov": 36},
    {"at": 2, "eye": [1, 3, 1.5], "look": [0, 0, 1.3], "fov": 31},
    {"at": 3, "eye": [-1, 3, 1.2], "look": [0, 0, 1.0], "fov": 40, "cut": true}
  ]
}
```

- 时间跟随动作层，第一项为 0，后续严格递增。`seconds` 按秒，`fraction` 按整支舞的比例（0 到 1）。最后一项保持到舞蹈结束。
- `eye` 为机位，`look` 为注视点。坐标相对开舞时角色的位置和朝向，单位米。X 向右、Y 向前、Z 向上。建议确保相邻两段插值时视线长度始终大于零。
- `fov` 是垂直视场角，单位度，范围 10 到 120。默认线性插值。某项设 `cut: true` 时，上一镜会一直保持到该项的时刻。
- 采用此功能会把镜头脚本及可编辑源码、分镜数据、许可和源码说明打进 ZIP。公开发布前请核对你对分镜数据的分发授权。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| 找不到游戏或版本不匹配 | 指向 Steam 的 Helldivers 2 文件夹或其中的 data。若提示资源签名变化，记录游戏 Build 和报错中的资源 ID，等待新配置。 |
| 只能敬礼，听不到音乐 | 检查音效音量、是否导入生成的 ZIP、是否应用并重启。只启用一份敬礼、状态机与对应音库补丁。 |
| 取消后有残音 | 检查是否有另一个 Mod 覆盖玩家状态机、收手动画或音库。使用 inspect 校验 ZIP，重新部署后再试。 |
| 舞蹈动作导入失败 | 需要 91 骨、未压缩、双副本的游戏动画。先把 VMD 转成目标游戏格式，再选对应的敬礼补丁。 |
| 音乐正常但镜头没动 | 确认引用了 JSON，启动入口与所选模式相符。镜头脚本在找不到唯一可用镜头或本机角色时让游戏保持自己的视角。 |
| 同名 Mod 被管理器当成更新 | 工具按作者和作品名生成稳定 GUID。给不同作品使用不同名称。 |
| 输出已存在 | 选择新路径，或明确传入 `--force`。构建和回读通过后才会替换已有 ZIP。 |

恢复原版时，在 HD2MM 里关闭生成的包，重新应用并重启。
