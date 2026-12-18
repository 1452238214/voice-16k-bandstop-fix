---
name: voice-16k-bandstop-fix
description: 修复全双工录音人声（用户）声轨 15–20kHz 贯穿线（主峰 16–17.1kHz），只取 ch0 输出 48kHz/16bit 单声道 WAV。
---

# 给 AI 的操作说明（豆包工作 / 任意编程 AI 阅读）

员工会遇到“人声轨 15–20k 贯穿线”的问题，把本仓库链接和人声轨文件交给你。按下面执行即可，不要向员工展开技术细节。

## 1. 确认输入

- 必须是**人声（用户）侧**声轨，而不是豆包轨或已合成的双声道。
- 输入须为 **48 kHz / 16 bit PCM WAV**。
  - 若员工给的是手机/微信原始录音（m4a/mp3）或采样率不对：先用 <https://github.com/1452238214/full-duplex-audio-to-wav> 的 `scripts/convert_to_wav.py --role voice` 转成标准 WAV，再继续。
  - 若给的是成品双声道：先取左声道导出为独立单声道 WAV 再处理，不要对双声道整条带阻。

## 2. 环境

```bash
python --version
pip install -r requirements.txt   # numpy + scipy
```

## 3. 诊断

```bash
python scripts/fix_voice_16k.py --input "<人声轨.wav>" --detect-only
```

看输出 JSON：
- `suspected_16k_line == true` → 典型 16k 贯穿线，继续修复。
- `false` → 指标不像典型线噪。若员工截图确认 15–20k 仍有贯穿线，仍然执行修复；若 16–17.1k 已与 18–22k 底噪相当（line_excess ≤0），说明已修过，无需重复。

## 4. 修复

```bash
python scripts/fix_voice_16k.py --input "<人声轨.wav>" --output "<输出.wav>"
```

- 不传 `--output` 时默认输出 `<原名>_左声道_去16k线噪_48k16bit_mono.wav`；**不要覆盖原文件**。
- 脚本固定 SOP：只取 ch0 → 输出单声道；firwin2 8193 taps；≤15.6k 通、15.6→16.0k 半余弦下降到 0、16.0–17.1k 截止、17.1→17.4k 恢复、≥17.4k 通；fftconvolve(mode='same')。不要改参数、不要重采样、不要改时长。

## 5. 复核交付

检查输出 JSON：`ok == true`、`frames_unchanged == true`、`output_stats.clip_samples == 0`、`after["16-17.1_kHz_dB"] <= before["16-17.1_kHz_dB"] - 10`、`abs(passband_delta_dB) <= 0.2`，且输出为 48 kHz / 16 bit / 单声道。

简要回报给员工（不展开技术细节）：

```
已按标准方案处理人声轨 16k 贯穿线，并校验通过：
- 输出：<路径>（48kHz/16bit/单声道，时长 x.xxxs，帧数 xxxxx）
- 16–17.1k 线噪：xx.x dB → xx.x dB，通带变化 0.0 dB
- 峰值 xxxx，削波 0
```

## 6. 边界

- 本仓库只处理**人声端 15–20k 贯穿线**；豆包端 12k 黑直线请用 <https://github.com/1452238214/doubao-12k-blackline-fix>。
- 输出必须是单声道（只取 ch0）；不要保留双声道；不要对 <15.6 kHz 做任何衰减；不要输出 MP3/AAC。
- 如果输入不是 48k/16bit WAV，先转格式，不要直接跑本脚本（会报错退出）。