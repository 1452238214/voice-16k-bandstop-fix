#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人声（用户）端 15–20 kHz 贯穿线修复（实测主峰 16–17.1 kHz 附近）。
处理：只取 ch0 -> 零相位 FIR 带阻（firwin2, 8193 taps）：
      <=15.6 kHz 直通；15.6~16.0 kHz 半余弦降到 0；16.0~17.1 kHz 截止；
      17.1~17.4 kHz 半余弦恢复；>=17.4 kHz 直通。
      输出 48 kHz / 16 bit PCM 单声道 WAV；保持帧数不变。

用法:
  python scripts/fix_voice_16k.py --input 人声原始.wav
  python scripts/fix_voice_16k.py --input 人声原始.wav --output 输出.wav
  python scripts/fix_voice_16k.py --input 人声原始.wav --detect-only

依赖: numpy, scipy（pip install -r requirements.txt）；输入需为 48 kHz / 16 bit PCM WAV。
"""
import argparse
import json
import os
import sys
import wave

import numpy as np
from scipy import signal

TAPS = 8193
LOW_EDGE = 15600.0   # 开始下降
LOW_STOP = 16000.0   # 降到 0
HIGH_STOP = 17100.0  # 保持 0 到此处
HIGH_EDGE = 17400.0  # 恢复到 1


def die(msg, code=2):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def read_wav_ch0(path):
    with wave.open(path, "rb") as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        die("只支持 16 bit PCM WAV，请先用全双工转 WAV 工具标准化: " + path)
    if sr != 48000:
        die("采样率必须是 48000 Hz，当前 %d Hz，请先标准化: %s" % (sr, path))
    x = np.frombuffer(raw, dtype="<i2").reshape(-1, ch)
    return sr, ch, n, x[:, 0].astype(np.float64)


def band_powers(x, sr):
    f, P = signal.welch(x, fs=sr, nperseg=1 << 15, noverlap=1 << 14, window="hann")

    def bp(lo, hi):
        return float(P[(f >= lo) & (f < hi)].mean())

    d = lambda v: round(10.0 * np.log10(max(v, 1e-20)), 1)
    p_pass = bp(0, 15600)
    p_15_156 = bp(15000, 15600)
    p_156_16 = bp(15600, 16000)
    p_line = bp(16000, 17100)
    p_17 = bp(17000, 17500)
    p_noise = bp(18000, 22000)
    return {
        "pass_lt_15.6_kHz_dB": d(p_pass),
        "15-15.6_kHz_dB": d(p_15_156),
        "15.6-16_kHz_dB": d(p_156_16),
        "16-17.1_kHz_dB": d(p_line),
        "17-17.5_kHz_dB": d(p_17),
        "18-22_kHz_dB": d(p_noise),
        "line_excess_dB": round(10 * np.log10(max(p_line, 1e-20) / max(p_noise, 1e-20)), 1),
    }


def stats_mono(x):
    return {
        "rms": round(float(np.sqrt(np.mean(x ** 2))), 1),
        "peak": int(np.abs(x).max()),
        "clip_samples": int((np.abs(x.astype(np.int32)) >= 32760).sum()),
    }


def main():
    ap = argparse.ArgumentParser(description="人声端 16k 贯穿线修复（只取 ch0，零相位 FIR 带阻 15.6-17.4k）")
    ap.add_argument("--input", required=True, help="人声轨 WAV（48kHz/16bit PCM）")
    ap.add_argument("--output", default="", help="输出 WAV（默认：输入同目录 <原名>_左声道_去16k线噪_48k16bit_mono.wav）")
    ap.add_argument("--detect-only", action="store_true", help="只诊断，不写输出文件")
    args = ap.parse_args()

    inp = os.path.abspath(args.input)
    if not os.path.isfile(inp):
        die("输入文件不存在: " + inp)
    sr, src_ch, frames, x = read_wav_ch0(inp)
    before = band_powers(x, sr)
    suspected = before["line_excess_dB"] >= 6.0
    report = {
        "input": inp, "sample_rate": sr, "channels": src_ch, "frames": frames,
        "duration_s": round(frames / sr, 3),
        "input_stats": stats_mono(x), "before": before,
        "suspected_16k_line": bool(suspected),
    }
    if not suspected:
        report["hint"] = ("未命中典型 16k 线噪特征（16–17.1k 相对 18–22k 无明显超出）。若截图确认 15–20k 仍有贯穿线，"
                          "可去掉 --detect-only 直接修复；若已修复过则无需处理。")
    if args.detect_only:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    freqs = np.linspace(0.0, sr / 2.0, 40001)
    gain = np.ones_like(freqs)
    m1 = (freqs > LOW_EDGE) & (freqs < LOW_STOP)
    gain[m1] = 0.5 * (1.0 + np.cos(np.pi * (freqs[m1] - LOW_EDGE) / (LOW_STOP - LOW_EDGE)))
    gain[(freqs >= LOW_STOP) & (freqs <= HIGH_STOP)] = 0.0
    m2 = (freqs > HIGH_STOP) & (freqs < HIGH_EDGE)
    gain[m2] = 0.5 * (1.0 - np.cos(np.pi * (freqs[m2] - HIGH_STOP) / (HIGH_EDGE - HIGH_STOP)))
    gain[freqs >= HIGH_EDGE] = 1.0
    taps = signal.firwin2(TAPS, freqs, gain, fs=sr)

    y = signal.fftconvolve(x, taps, mode="same")
    yi = np.clip(np.round(y), -32768, 32767).astype("<i2")

    if args.output:
        out = os.path.abspath(args.output)
    else:
        stem = os.path.splitext(os.path.basename(inp))[0]
        out = os.path.join(os.path.dirname(inp), stem + "_左声道_去16k线噪_48k16bit_mono.wav")
    with wave.open(out, "wb") as wo:
        wo.setnchannels(1); wo.setsampwidth(2); wo.setframerate(sr)
        wo.writeframes(yi.tobytes())

    y2 = yi.astype(np.float64)
    after = band_powers(y2, sr)
    pass_delta = after["pass_lt_15.6_kHz_dB"] - before["pass_lt_15.6_kHz_dB"]
    report.update({
        "output": out, "output_channels": 1,
        "frames_unchanged": int(yi.shape[0]) == frames,
        "output_stats": stats_mono(y2), "after": after,
        "passband_delta_dB": pass_delta,
        "filter": {"type": "zero-phase FIR band-stop (firwin2)", "taps": TAPS,
                   "low_edge_hz": LOW_EDGE, "low_stop_hz": LOW_STOP,
                   "high_stop_hz": HIGH_STOP, "high_edge_hz": HIGH_EDGE,
                   "resample": False, "channel_rule": "ch0 -> mono"},
    })
    report["ok"] = bool(
        int(yi.shape[0]) == frames and
        report["output_stats"]["clip_samples"] == 0 and
        after["16-17.1_kHz_dB"] <= before["16-17.1_kHz_dB"] - 10.0 and
        abs(pass_delta) <= 0.2
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["ok"]:
        sys.exit(4)


if __name__ == "__main__":
    main()