# HD2-EmoteSync 授权说明

**HD2-EmoteSync 的框架代码采用 [Mozilla Public License 2.0](../LICENSE)（MPL-2.0）。** 个人和团队都可以使用、修改和分发框架，包括收费发布。MPL 以源文件为单位规定共享义务。以下是常见的 Mod 制作场景，正式条款见 [LICENSE](../LICENSE)。

## 做 Mod 时，哪些文件要提供源码？

| 你的做法 | 分发时怎么处理 |
| --- | --- |
| 自己改镜头脚本，留在本机使用 | 私下修改和测试，无需公开源码。 |
| 用工具生成动作补丁，成品只含自己原创的动作数据 | 你可以为这些数据单独选择许可，也可以收费。 |
| 把框架脚本原样放进舞蹈包 | 保留许可、版权等声明。随包交付可编辑的脚本和 MPL 2.0 全文，是一种简便做法。 |
| 修改框架文件，或把其中的代码复制到新文件 | 向接收者提供这些文件的完整源码，包含你分发的改动，并按 MPL 2.0 授权。 |
| 另写独立插件，通过接口调用框架 | 未包含框架代码的独立文件可使用自己的许可。一起交付的框架部分仍按 MPL 2.0 处理。 |

**发给谁？** 让收到该版本的人能取得对应源码即可。可以随包提供，也可以告知接收者如何及时下载。提供源码最多只能收取交付源码的成本。接收者保有 MPL 赋予的再分发权。

**提供哪一版？** 请提供构建该版本时使用的、方便继续编辑的 MPL 源文件。如果你改过框架，只链接到上游原版会漏掉你的改动。即使框架原封未动，分发其可执行形式时也要告知源码获取方式。

## 音乐、动作和游戏资源

歌曲录音、VMD 动作、镜头轨、模型、贴图、游戏原始数据和第三方工具由各自权利人授权。发布者应逐项确认改编、分发、商用和署名条件。例如，发布《极乐净土》舞蹈包前，请分别核对歌曲、动作和分镜的授权，并按要求标注作者。

Wwise SDK、IAS 组件和其他第三方代码沿用各自适用的条款。引用项目名称仅用于说明兼容性。源码中原有的许可、版权、专利、担保及责任说明应予保留。

## English

HD2-EmoteSync framework code is licensed under the [Mozilla Public License 2.0](../LICENSE). Commercial use and paid distribution are allowed. Private changes can stay private.

When distributing covered source files, including modifications and new source files containing covered code, keep the applicable notices and make the covered source available under MPL 2.0. Tell recipients how to obtain the license. For executable distributions, including unmodified builds, tell recipients how to obtain the matching, editable source in a timely manner by reasonable means, at no more than the cost of distributing it to them.

Separate files that contain no covered code may use other terms. Music, motion and camera data, models, game assets, third-party software and SDKs are governed by their respective rights and licenses. Check permissions for each item before distributing a mod.

[查看发布示例](releasing.md) · [Mozilla 官方条款，第 3 节](https://www.mozilla.org/en-US/MPL/2.0/#responsibilities) · [Mozilla 官方问答](https://www.mozilla.org/en-US/MPL/2.0/FAQ/)
