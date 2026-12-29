#!/usr/bin/env python3
# MIT License
#
# Copyright (c) 2026 puddingdaddy
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""按行读取口播稿，用 Qwen3-TTS 合成语音，并写出整段音频和字幕。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

# 官方 CustomVoice 小模型，适合在 CPU 上做中文口播。
MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="把逐行口播稿合成为语音和字幕")
    parser.add_argument("--input", required=True, help="UTF-8 文本，一行一句")
    parser.add_argument("--out-dir", default="out", help="输出目录，默认 out")
    parser.add_argument("--speaker", default="Serena", help="说话人，默认 Serena")
    parser.add_argument("--language", default="Chinese", help="语种，默认 Chinese")
    parser.add_argument("--device", default="cpu", help="推理设备，默认 cpu")
    parser.add_argument("--gap", type=float, default=0.25, help="句间静音秒数，默认 0.25")
    parser.add_argument("--tail", type=float, default=1.5, help="结尾静音秒数，默认 1.5")
    return parser.parse_args()


def read_sentences(path: Path) -> list[str]:
    """读取 UTF-8 文本，跳过空行。"""
    text = path.read_text(encoding="utf-8")
    sentences = [line.strip() for line in text.splitlines() if line.strip()]
    if not sentences:
        raise SystemExit(f"输入文件没有可合成的句子：{path}")
    return sentences


def to_mono_float32(wav: np.ndarray) -> np.ndarray:
    """把模型返回的波形整理成一维 float32。"""
    audio = np.asarray(wav, dtype=np.float32)
    if audio.ndim > 1:
        audio = np.squeeze(audio)
    if audio.ndim != 1:
        raise ValueError(f"无法识别的音频形状：{audio.shape}")
    return audio


def silence(seconds: float, sample_rate: int) -> np.ndarray:
    """生成指定时长的静音。"""
    samples = int(round(max(seconds, 0.0) * sample_rate))
    return np.zeros(samples, dtype=np.float32)


def format_srt_time(seconds: float) -> str:
    """把秒数写成 SRT 时间码。"""
    if seconds < 0:
        seconds = 0.0
    total_ms = int(round(seconds * 1000))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def write_srt(path: Path, cues: list[tuple[float, float, str]]) -> None:
    """写出一条字幕对应一句口播。"""
    blocks = []
    for index, (start, end, text) in enumerate(cues, start=1):
        blocks.append(
            f"{index}\n{format_srt_time(start)} --> {format_srt_time(end)}\n{text}\n"
        )
    path.write_text("\n".join(blocks), encoding="utf-8")


def load_model(device: str) -> Qwen3TTSModel:
    """按 CPU / float32 加载官方模型。"""
    print(f"正在加载模型 {MODEL_ID}（device={device}, dtype=float32）…", flush=True)
    return Qwen3TTSModel.from_pretrained(
        MODEL_ID,
        device_map=device,
        dtype=torch.float32,
    )


def synthesize_line(
    model: Qwen3TTSModel,
    text: str,
    language: str,
    speaker: str,
) -> tuple[np.ndarray, int]:
    """合成单句，返回波形和采样率。"""
    wavs, sample_rate = model.generate_custom_voice(
        text=text,
        language=language,
        speaker=speaker,
    )
    return to_mono_float32(wavs[0]), int(sample_rate)


def main() -> int:
    args = parse_args()
    input_path = Path(args.input)
    out_dir = Path(args.out_dir)
    sentences_dir = out_dir / "sentences"

    if not input_path.is_file():
        print(f"找不到输入文件：{input_path}", file=sys.stderr)
        return 1
    if args.gap < 0 or args.tail < 0:
        print("--gap 和 --tail 不能为负数", file=sys.stderr)
        return 1

    sentences = read_sentences(input_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    sentences_dir.mkdir(parents=True, exist_ok=True)

    model = load_model(args.device)

    clips: list[np.ndarray] = []
    sample_rate: int | None = None
    total = len(sentences)

    for index, sentence in enumerate(sentences, start=1):
        print(f"[{index}/{total}] {sentence}", flush=True)
        wav, sr = synthesize_line(model, sentence, args.language, args.speaker)
        if sample_rate is None:
            sample_rate = sr
        elif sr != sample_rate:
            raise RuntimeError(f"采样率不一致：{sample_rate} vs {sr}")

        sentence_path = sentences_dir / f"{index:03d}.wav"
        sf.write(sentence_path, wav, sample_rate)
        clips.append(wav)
        duration = len(wav) / sample_rate
        print(f"    已写出 {sentence_path}（{duration:.2f} 秒）", flush=True)

    assert sample_rate is not None

    # 按真实句长拼接：句间插入 gap，末尾再留一段 tail。
    pieces: list[np.ndarray] = []
    cues: list[tuple[float, float, str]] = []
    cursor = 0  # 当前已写入的采样点数

    for index, (sentence, wav) in enumerate(zip(sentences, clips), start=1):
        start = cursor / sample_rate
        pieces.append(wav)
        cursor += len(wav)
        end = cursor / sample_rate

        is_last = index == total
        if not is_last:
            gap = silence(args.gap, sample_rate)
            pieces.append(gap)
            cursor += len(gap)
        else:
            # 最后一句字幕一直显示到整段音频结束，包含结尾静音。
            tail = silence(args.tail, sample_rate)
            pieces.append(tail)
            cursor += len(tail)
            end = cursor / sample_rate

        cues.append((start, end, sentence))

    voiceover = np.concatenate(pieces) if pieces else np.zeros(0, dtype=np.float32)
    voiceover_path = out_dir / "voiceover.wav"
    captions_path = out_dir / "captions.srt"
    sf.write(voiceover_path, voiceover, sample_rate)
    write_srt(captions_path, cues)

    total_duration = len(voiceover) / sample_rate
    print(f"完成：{voiceover_path}（{total_duration:.2f} 秒）", flush=True)
    print(f"完成：{captions_path}（{len(cues)} 条字幕）", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
