# 开源口播工作流

用四个开源工具完成口播视频：写稿、配音、做分镜，最后剪辑导出。

本仓库只提供口播配音脚本、示例稿和说明。模型权重、安装包和其他软件请从官方网站获取。

## 安装

需要 Python 3.12。建议使用虚拟环境：

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -U qwen-tts soundfile numpy
```

首次运行会从 Hugging Face 下载模型 `Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice`。

## 运行示例

在仓库目录执行：

```bash
python voiceover.py --input script_example.txt
```

常用参数：

- `--input`：UTF-8 文本，一行一句
- `--out-dir`：输出目录，默认 `out`
- `--speaker`：说话人，默认 `Serena`
- `--language`：语种，默认 `Chinese`
- `--device`：推理设备，默认 `cpu`
- `--gap`：句间静音秒数，默认 `0.25`
- `--tail`：结尾静音秒数，默认 `1.5`

## 会得到哪些文件

仓库中的 `out/` 保存了使用 `script_example.txt` 生成的示范配音和字幕（未附带逐句音频）。

运行后默认写到 `out/`：

- `out/voiceover.wav`：全部句子按顺序拼接，句间留空隙，结尾再留一段静音
- `out/captions.srt`：一句一条字幕，时间按真实音频长度计算，最后一条显示到音频结束
- `out/sentences/001.wav`、`002.wav` …：每一句单独的音频

## 四个步骤

### 1. GenOffice 写稿

打开 GenOffice 新建文档，按一行一句写好口播稿，再保存为 UTF-8 纯文本。可以参考 [script_example.txt](script_example.txt)。

![GenOffice 写口播稿](docs/step1_genoffice.png)

- ① 左侧 AI 侧栏：使用 AI 辅助需要登录账号或填写自己的 API Key；只想离线写稿，可以关闭它。
- ② 主编辑区：一行写一句，方便后续按句生成字幕。
- ③ 底部状态栏：查看字数。

### 2. Qwen3-TTS 配音

使用本仓库的 `voiceover.py`，按行读取口播稿，一次生成完整配音和对应字幕。默认使用 `Qwen3-TTS-12Hz-0.6B-CustomVoice` 模型和 `Serena` 音色，在 CPU 上以 float32 运行。安装和运行方法见上文。

如果只想试听一两句，也可以用 Qwen3-TTS 官方自带的本地网页演示：

![Qwen3-TTS 本地网页演示](docs/step2_qwen_tts_web.png)

- ① Text：填入要合成的句子，一次一句。
- ② Language 和 Speaker：分别选择 Chinese 和 Serena。
- ③ Generate：点击生成，完成后可在右侧试听并下载这一句。

### 3. GIMP 做分镜

用 GIMP 制作封面和分镜图，导出为 PNG 等图片格式。

![GIMP 制作 1080p 分镜](docs/step3_gimp.png)

- ① 主画布：1920×1080，图中使用深色排版。
- ② 图层面板：图中的分镜只使用了一个图层；自己做分镜时，建议把底板、截图和文字分层放置。
- ③ 左侧工具箱：使用文字工具编辑画面上的文字。

### 4. 导入 Concat

1. 打开 Concat，新建项目。
2. 打开左侧 **Media** 面板，点击 **Import**，导入 `out/voiceover.wav`，再把它拖到时间线的音频轨道。
3. 打开左侧 **Captions** 面板，点击 **Import SRT...**，选择 `out/captions.srt`。Concat 会按字幕文件里的时间，在字幕轨道生成 7 条字幕，并与配音对齐。
4. 导入 GIMP 导出的分镜图，拖到视频轨道，对齐画面和声音。
5. 点击右上角 **Export** 导出成片。

#### 导入配音

![Concat 导入配音](docs/concat_import_audio.png)

- ① 左侧工具栏的 **Media**：打开媒体面板。
- ② **Import**：选择并导入 `voiceover.wav`。
- ③ 时间线底部的音频轨道：放入 `voiceover.wav`。

#### 导入字幕

![Concat 导入字幕](docs/concat_captions.png)

- ① 左侧工具栏的 **Captions**：打开字幕面板。
- ② 面板底部的 **Import SRT...**：选择 `captions.srt`。
- ③ 时间线最上方的字幕轨道：生成了 7 条粉色字幕片段。
- ④ 右上角的 **Export**：完成编排后，从这里导出成片。

#### 错误做法：把 SRT 当作媒体导入

不要用 **Media** 面板的 **Import** 导入字幕，也不要把 `captions.srt` 直接拖进媒体库或时间线。这样文件会被当成音频，放到时间线后无法解码，也不会生成字幕。

![错误做法：将 SRT 当作媒体导入](docs/concat_srt_as_media.png)

- ① 媒体库中的 `captions.srt` 被识别为音频，时长显示 0:00。
- ② 将它放到时间线后，Concat 提示音频解码失败。

## 商用说明

- Qwen3-TTS 的代码和权重使用 Apache-2.0。
- GIMP 使用 GPL-3.0。
- Concat 使用 AGPL-3.0。
- GenOffice 使用 Apache-2.0。
- 商用账号请避免使用标注为 CC-BY-NC 的语音模型。

使用前请再核对各项目当前许可证，以及你所在平台的发布规则。

## 测试环境

在云端 Apple 芯片 Mac 上测试，使用 CPU 和 float32。示范稿共 7 句，约 2 分 38 秒生成完，配音 41.5 秒、字幕 7 条。

## 官方链接

- Qwen3-TTS：https://github.com/QwenLM/Qwen3-TTS
- GenOffice：https://github.com/genspark-ai/genoffice
- GIMP：https://www.gimp.org/downloads/
- Concat：https://github.com/jub0t/Concat

## 许可证

本仓库代码使用 MIT 许可证，见 [LICENSE](LICENSE)。
