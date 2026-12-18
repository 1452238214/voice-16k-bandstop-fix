# 人声（用户）端 16k 贯穿线修复

针对全双工录音里 **人声（用户）侧声轨** 的典型缺陷：频谱在 **15–20 kHz** 出现一条贯穿全程的亮线（实测主峰约在 16–17.1 kHz 附近，常见于手机/录音设备底噪或充电/电路干扰）。本仓库是一个可反复执行的命令行工具：自动诊断 → 按固定 SOP 做带阻 → 只取左声道 ch0 输出符合项目规范的 48 kHz / 16 bit 单声道 WAV，并给出前后频谱指标。

## 症状自查（给员工看）

- 人声轨频谱在 **15–20 kHz** 有一条横贯全程的亮线/细线；
- 线很细但很直、从开头贯穿到结尾，不随说话停顿消失；
- 听感可能只是“发尖”“有高频滋滋声”，但频谱/质检会打回。

若豆包轨在 12 kHz 有黑直线，请用另一仓库：<https://github.com/1452238214/doubao-12k-blackline-fix>。

## 处理原理（给 AI / 技术同学看）

- **只取第 0 声道（ch0，左声道）**，输出单声道（项目规则：用户侧声轨只取左声道）；
- **零相位 FIR 带阻**：`scipy.signal.firwin2`，**8193 taps**
  - ≤ 15.6 kHz：直通（增益 1）
  - 15.6 → 16.0 kHz：半余弦降到 0
  - 16.0 → 17.1 kHz：完全截止（增益 0）
  - 17.1 → 17.4 kHz：半余弦恢复到 1
  - ≥ 17.4 kHz：直通（增益 1）
- `fftconvolve(..., mode='same')`，保持原采样率、位深、帧数不变；只做 `round` + `int16` 限幅；
- 通带（<15.6 kHz）变化应 ≤ 0.2 dB，听感不变；
- 不做重采样、不做降噪、不修改豆包轨。

## 环境要求

- Python 3.9+
- `pip install -r requirements.txt`（numpy、scipy）
- 输入必须是 **48 kHz / 16 bit PCM WAV**。若原始文件是 m4a/44.1k/其他格式，请先用：
  <https://github.com/1452238214/full-duplex-audio-to-wav> 转换成标准 WAV（`--role voice` 已自动只取左声道并输出单声道，但本脚本仍会对任何 48k/16bit 输入再取一次 ch0，可直接跑）。

## 快速开始

```bash
pip install -r requirements.txt

# 只看诊断，不改文件
python scripts/fix_voice_16k.py --input "人声轨.wav" --detect-only

# 直接修复（默认输出到输入同目录：<原名>_左声道_去16k线噪_48k16bit_mono.wav）
python scripts/fix_voice_16k.py --input "人声轨.wav"

# 指定输出路径
python scripts/fix_voice_16k.py --input "人声轨.wav" --output "人声轨_修复.wav"
```

脚本会打印 JSON 报告，关键字段：`before` / `after`（各频段功率 dB、线噪超出量 `line_excess_dB`）、`suspected_16k_line`、`frames_unchanged`、`output_stats`、`passband_delta_dB`、`ok`。

### 诊断判据（参考）

- `line_excess_dB = (16–17.1k 平均功率) − (18–22k 平均功率) ≥ 6 dB` → `suspected_16k_line = true`
- 修复后：16–17.1k 应降 ≥10 dB，通带（<15.6k）变化 ≤ 0.2 dB，`ok = true`。

### 实测样例（供验收参考）

| 指标 | 修复前 | 修复后 |
|---|---|---|
| 16–17.1 kHz | −17.7 dB | −54.6 dB |
| 15.6–16 kHz | −24.1 dB | −33.3 dB |
| 17–17.5 kHz | −32.6 dB | −52.9 dB |
| 18–22 kHz | −54.6 dB | −51.6 dB |
| 通带 Δ | — | 0.0 dB |
| RMS / Peak / 削波 | 1233.9 / 23847 / 0 | 1233.9 / 23846 / 0 |
| 输出声道 | 输入 stereo | mono（ch0；原文件 ch0/ch1 完全一致） |
| 帧数 | 11703296 | 11703296（不变） |

## 仓库结构

```
README.md
SKILL.md          # 给 AI（豆包工作）看的操作说明；员工不用读
scripts/fix_voice_16k.py
requirements.txt
LICENSE
```

## 常见问题

- **输入是双声道，输出为什么是单声道？** 项目要求人声轨只取左声道（ch0）为单声道；双声道的两个声道可能不完全一致，统一取 ch0 避免前后不一致。
- **检测 `suspected_16k_line=false` 还要修吗？** 若肉眼/截图确认 15–20k 仍有贯穿线，可直接运行（不带 `--detect-only`）强制修复；若 16–17.1k 已与 18–22k 底噪相当，说明已处理过，不需重复。
- **听感会变闷吗？** 不会，带阻中心在 16 kHz 以上，人声与可闻频段（<15.6 kHz）直通，仅滤掉高频线噪。

## License

MIT
