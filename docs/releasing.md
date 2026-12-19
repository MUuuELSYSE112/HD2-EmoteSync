# HD2-EmoteSync 发布指南

## 1. 仓库里放什么

将 [LICENSE](../LICENSE) 放在 GitHub 仓库根目录，保留 Mozilla 官方英文原文。以下段落可以复制到根目录的 `README.md`。若仓库已有说明，只需合并这段。

```markdown
## License · 授权

HD2-EmoteSync 的框架代码采用 [MPL 2.0](LICENSE)，允许商用。
分发框架时，请向接收者提供受该许可约束的对应源码，包括已分发的修改。
独立制作的曲包、动作、分镜和第三方资源按各自的授权使用。
详见[授权说明](docs/licensing.md)。

HD2-EmoteSync framework code is licensed under [MPL 2.0](LICENSE).
Commercial use is allowed. Recipients of a distributed build must be able
to obtain the matching covered source, including any distributed changes.
Independent content and third-party assets have their own terms.
```

## 2. 标记源码文件

对你有权采用 MPL 2.0 的框架文件，使用 [Mozilla 推荐的 SPDX 标识](https://www.mozilla.org/en-US/MPL/2.0/FAQ/)。保留现有版权和授权声明。需要补充署名时，按文件填写实际权利人。

**IAS Addon 入口**需要将加载器声明保留在第一行。以下是工具为镜头模块生成的文件头。

```lua
-- IAS-Addon: 1 mods/emotesync/director
-- SPDX-License-Identifier: MPL-2.0
```

**普通 Lua 模块**可以直接从许可标识开始。

```lua
-- SPDX-License-Identifier: MPL-2.0
```

**Python 文件**若已有解释器路径或编码声明，保留原位置，紧接着写入许可标识。

```python
# SPDX-License-Identifier: MPL-2.0
```

## 3. 分发舞蹈包时怎么附源码

工具启用自动镜头时，会在 ZIP 里附带 `director.lua`、实际使用的 `entry.lua`、分镜 JSON、许可和源码说明。原生音频模式不打包运行脚本。自行分发含 MPL 框架代码的成品时，可选择以下方式。

**随包提供。** 将本次实际使用的 MPL 源码放在包内的 `source/HD2-EmoteSync/`，把 `LICENSE` 和[配套说明](../templates/SOURCE-NOTICE.txt)放在包的根目录。源码放在补丁安装目录之外，便于管理器只部署游戏所需文件。

```text
发行包.zip
├── manifest.json
├── Addon/
├── LICENSE
├── SOURCE-NOTICE.txt
└── source/
    └── HD2-EmoteSync/
        └── 本次构建使用的可编辑框架源码
```

**单独下载。** 将对应源码作为同一版本的 Release 附件，或提供指向准确版本的固定链接。将随包说明中的源码路径换成实际链接，确认接收者能及时取得源码。若使用了未合并的修改，请把这些修改一起放入源码包。

## 4. 发布前核对

- 为框架代码保留原有声明。第三方或共同开发的文件先核对权利来源，尤其是从 IAS 工程引用的模块。
- 将曲目数据与通用逻辑拆开。工具会把 `camera.json` 的分镜数据写入镜头入口。分发带镜头的版本前，请确认你有权发布这份数据。
- 逐项核实歌曲、动作、分镜和游戏资源的使用范围。单独保存原作者、授权来源和收费条件。SDK、音库、个人测试包按各自授权处理。
- 打开发行包核对源码目录或下载链接，检查脚本能否加载。对照实际版本演练一次敬礼起播、移动停歌和镜头复位。

[授权说明](licensing.md) · [MPL 2.0 第 3 节](https://www.mozilla.org/en-US/MPL/2.0/#responsibilities) · [GitHub 仓库许可证说明](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository)
