"""Prepare an external voiceover: tighten pauses, speed to a target length, force-align every word.

    python bounce/tools/vo_prep.py <clip_dir> <script.txt> [target_seconds=89] [max_pause]

Reads <clip_dir>/audio/vo_raw.(mp3|wav) (or builds silent vo.wav for music-only fight/phonk modes).
Writes <clip_dir>/audio/vo.wav (48 kHz mono) and <clip_dir>/timings.json.
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "audio_tools"))
import narrate as N  # noqa: E402

clip, script = sys.argv[1], sys.argv[2]
target = float(sys.argv[3]) if len(sys.argv) > 3 else 89.0

pp = os.path.join(clip, "plan.json")
plan = json.load(open(pp, encoding="utf-8-sig")) if os.path.exists(pp) else {}
mode = plan.get("mode", "rule_story")
default_pause = 0.08 if mode in ("skit", "fight", "phonk_sync", "meme") else 0.22
maxp = float(sys.argv[4]) if len(sys.argv) > 4 else default_pause

A = os.path.join(clip, "audio")
os.makedirs(A, exist_ok=True)
raw_list = [os.path.join(A, f) for f in sorted(os.listdir(A)) if f.startswith("vo_raw")]
SR = N.SR


def read(path, sr):
    tmp = os.path.join(A, "_tmp.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-ar", str(sr), "-ac", "1", tmp], check=True)
    f = wave.open(tmp)
    a = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768
    f.close()
    return a


def write(path, a, sr):
    w = wave.open(path, "w")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    w.close()


out48 = os.path.join(A, "vo.wav")
if not raw_list:
    # Music-only fight / phonk edit: emit silent 48 kHz bed + empty word timings
    write(out48, np.zeros(int(max(1.0, target) * 48000), dtype=np.float32), 48000)
    json.dump(dict(words=[], times=[], duration=round(float(target), 3)), open(os.path.join(clip, "timings.json"), "w"), indent=0)
    print("music-only %s mode: silent vo.wav (%.1fs)" % (mode, target))
    sys.exit(0)

raw = raw_list[0]
a = read(raw, SR)
a = N.tidy(a, SR, maxp)
d0 = len(a) / SR
speed = min(1.25, max(1.0, d0 / target))
tight = os.path.join(A, "_tight.wav")
write(tight, a, SR)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tight, "-filter:a", "atempo=%.4f" % speed, "-ar", "48000",
                "-ac", "1", out48], check=True)
a = read(out48, SR)
dur = len(a) / SR
spoken_file = os.path.join(A, "spoken_text.txt")
src_txt = spoken_file if os.path.exists(spoken_file) else script
toks = open(src_txt, encoding="utf8").read().split() if os.path.exists(src_txt) else []
align = N.aligner()
T = align(a, toks) if toks else []
T = N.fill(T, toks, dur) if toks else []
json.dump(dict(words=toks, times=[[round(s, 3), round(e, 3)] for s, e in T], duration=round(dur, 3)),
          open(os.path.join(clip, "timings.json"), "w"), indent=0)
miss = sum(1 for x in (align(a, toks) if toks else []) if x is None)
print("raw %.1fs  tidy %.1fs  speed %.3f  final %.1fs  words %d  unaligned %d (mode=%s, max_pause=%.2fs)" % (
    len(read(raw, SR)) / SR, d0, speed, dur, len(toks), miss, mode, maxp))
