"""Make the narration or multi-character dialogue for a video: <clip>/audio/vo_raw.(mp3|wav).

    python audio_tools/make_voice.py <clip_dir>                 use the voice picked in settings.json
    python audio_tools/make_voice.py <clip_dir> --provider kokoro --voice am_puck
    python audio_tools/make_voice.py --list [provider]          show some voices you can pick

Supports both:
- Single narrator (`script.txt` plain prose — default for `"In this town..."` rule stories)
- Multi-speaker dialogue (`plan.json` `"voices": {"gojo": {"edge": "en-US-SteffanNeural", "pitch": "-4Hz"}, ...}`
  with `"speaker": "gojo"` per beat or `"gojo: Line text"` lines in `script.txt`)
- Music-only edits (`mode` in `("fight", "phonk_sync")` with empty `script.txt` -> skips TTS cleanly)
"""
import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import urllib.request
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import settings  # noqa: E402

DEFAULT_VOICE = {"edge": "en-US-GuyNeural", "kokoro": "am_eric", "elevenlabs": "TX3LPaxmHKxFdv7VOQHJ"}
SOME_VOICES = {
    "edge": ["en-US-GuyNeural (22yo young narrator, default)", "en-US-SteffanNeural (young man)",
             "en-US-AndrewNeural (storyteller man)", "en-US-BrianNeural (relaxed man)",
             "en-US-ChristopherNeural (deep man)", "en-US-EricNeural (bright man)", "en-US-AvaNeural (young woman)",
             "en-US-JennyNeural (friendly woman)", "en-US-AnaNeural (kid girl)", "en-GB-RyanNeural (British man)",
             "...all of them: python -m edge_tts --list-voices"],
    "kokoro": ["am_eric (22yo young man, default)", "am_liam (young man)", "am_puck (storyteller man)",
               "am_michael (man)", "am_adam (deep man)", "am_echo (man)",
               "af_heart (woman)", "af_bella (woman)", "af_nicole (soft woman)", "bm_george (British man)"],
    "elevenlabs": ["TX3LPaxmHKxFdv7VOQHJ (Liam, default)", "pNInz6obpgDQGcFmaJgB (Adam)",
                   "ErXwobaYiN019PkySvjV (Antoni)", "...or paste any voice id from elevenlabs.io/app/voice-library"],
}
KOKORO_DIR = os.path.join(os.path.expanduser("~"), ".cache", "kokoro")
KOKORO_FILES = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}


def edge(text, voice, speed, out_dir, pitch=None, filename="vo_raw.mp3"):
    import edge_tts
    rate = "%+d%%" % round((speed - 1.0) * 100)
    path = os.path.join(out_dir, filename)
    kw = {"rate": rate}
    if pitch and "Multilingual" not in voice:
        kw["pitch"] = pitch
    asyncio.run(edge_tts.Communicate(text, voice, **kw).save(path))
    if os.path.getsize(path) < 1000:
        raise RuntimeError("Microsoft sent back an empty voice file")
    return path


def kokoro_ready():
    return all(os.path.exists(os.path.join(KOKORO_DIR, f)) for f in KOKORO_FILES)


def kokoro_download():
    os.makedirs(KOKORO_DIR, exist_ok=True)
    for name, url in KOKORO_FILES.items():
        dst = os.path.join(KOKORO_DIR, name)
        if not os.path.exists(dst):
            print("downloading the free Kokoro voice model (%s, one time only)..." % name)
            urllib.request.urlretrieve(url, dst + ".part")
            os.replace(dst + ".part", dst)


def kokoro(text, voice, speed, out_dir, filename="vo_raw.wav"):
    import soundfile as sf
    from kokoro_onnx import Kokoro
    kokoro_download()
    tts = Kokoro(os.path.join(KOKORO_DIR, "kokoro-v1.0.onnx"), os.path.join(KOKORO_DIR, "voices-v1.0.bin"))
    samples, sr = tts.create(text, voice=voice, speed=float(speed), lang="en-us")
    path = os.path.join(out_dir, filename)
    sf.write(path, np.asarray(samples, dtype=np.float32), sr)
    return path


def elevenlabs(text, voice, speed, out_dir, filename="vo_raw.mp3"):
    key = settings.key("ELEVENLABS_API_KEY")
    if not key:
        raise RuntimeError("no ELEVENLABS_API_KEY in keys.env")
    req = urllib.request.Request(
        "https://api.elevenlabs.io/v1/text-to-speech/%s" % voice,
        data=json.dumps(dict(text=text, model_id="eleven_multilingual_v2",
                             voice_settings=dict(stability=0.45, similarity_boost=0.8,
                                                 speed=max(0.7, min(1.2, speed))))).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    path = os.path.join(out_dir, filename)
    try:
        data = urllib.request.urlopen(req, timeout=300).read()
    except urllib.error.HTTPError as e:
        raise RuntimeError("ElevenLabs said no (HTTP %d): %s" % (e.code, e.read()[:300].decode("utf8", "replace")))
    open(path, "wb").write(data)
    return path


PROVIDERS = dict(edge=edge, kokoro=kokoro, elevenlabs=elevenlabs)


def _synth_one(text, provider, voice, speed, pitch, out_dir, filename):
    order = [provider] + [p for p in ("edge", "kokoro") if p != provider]
    for i, p in enumerate(order):
        v = (voice if i == 0 else None) or DEFAULT_VOICE[p]
        v = v.split(" ")[0]
        try:
            if p == "edge":
                return PROVIDERS[p](text, v, speed, out_dir, pitch=pitch, filename=filename), p, v
            return PROVIDERS[p](text, v, speed, out_dir, filename=filename), p, v
        except Exception as e:  # noqa: BLE001
            print("the %s voice did not work: %s" % (p, e))
    raise RuntimeError("All TTS providers failed for line: %r" % text)


def _extract_dialogue_turns(clip, raw_text):
    """Return list of `(speaker, clean_line)` if multi-voice dialogue is configured, else None."""
    pp = os.path.join(clip, "plan.json")
    plan = json.load(open(pp, encoding="utf-8-sig")) if os.path.exists(pp) else {}
    voices = plan.get("voices") or {}
    beats = plan.get("beats") or []

    # Check if beats explicitly specify per-beat speakers or plan has voices map
    if any(b.get("speaker") for b in beats) and beats:
        turns = []
        for b in beats:
            t = (b.get("text") or "").strip()
            if not t:
                continue
            sp = b.get("speaker") or "narrator"
            m = re.match(r"^([A-Za-z0-9_]+)\s*:\s*(.+)$", t)
            if m and m.group(1).lower() in voices:
                sp, t = m.group(1), m.group(2).strip()
            turns.append((sp, t))
        if turns:
            return turns, plan

    # Check `Speaker: text` lines inside script.txt when `voices` map exists or >=2 speaker prefixes
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    parsed = []
    speakers_seen = set()
    for ln in lines:
        m = re.match(r"^([A-Za-z0-9_]{1,20})\s*:\s*(.+)$", ln)
        if m:
            parsed.append((m.group(1), m.group(2).strip()))
            speakers_seen.add(m.group(1).lower())
        else:
            parsed.append(("narrator", ln))
    if voices or len(speakers_seen) >= 2:
        return parsed, plan
    return None, plan


def make(clip, provider=None, voice=None, speed=None):
    cfg = settings.load()["voice"]
    provider = provider or cfg.get("provider", "edge")
    base_speed = float(speed or cfg.get("speed", 1.1))
    sp_path = os.path.join(clip, "script.txt")
    raw_text = open(sp_path, encoding="utf8").read().strip() if os.path.exists(sp_path) else ""
    out_dir = os.path.join(clip, "audio")
    os.makedirs(out_dir, exist_ok=True)
    for old in ("vo_raw.mp3", "vo_raw.wav", "spoken_text.txt"):
        p = os.path.join(out_dir, old)
        if os.path.exists(p):
            os.remove(p)

    turns, plan = _extract_dialogue_turns(clip, raw_text)
    mode = plan.get("mode", "rule_story")

    # Music-only fight/phonk clips do not require spoken narration
    if not raw_text and not turns:
        if mode in ("fight", "phonk_sync"):
            print("music-only %s mode: skipping TTS" % mode)
            return None
        sys.exit("script.txt is empty and mode is %r" % mode)

    if turns:
        voices_cfg = {k.lower(): v for k, v in (plan.get("voices") or {}).items()}
        sr = 24000
        gap_sec = 0.06 if mode in ("skit", "fight", "phonk_sync") else 0.14
        gap = np.zeros(int(gap_sec * sr), dtype=np.float32)
        chunks = []
        spoken_lines = []
        for idx, (sp, line_txt) in enumerate(turns):
            vcfg = voices_cfg.get(sp.lower(), {})
            sp_prov = vcfg.get("provider", provider)
            sp_voice = vcfg.get(sp_prov) or vcfg.get("voice") or voice or cfg.get(sp_prov + "_voice")
            sp_speed = float(vcfg.get("speed", base_speed))
            sp_pitch = vcfg.get("pitch", cfg.get("edge_pitch", "+13Hz"))
            tmp_src = "_turn_%03d.mp3" % idx
            tmp_wav = os.path.join(out_dir, "_turn_%03d.wav" % idx)
            raw_path, used_p, used_v = _synth_one(line_txt, sp_prov, sp_voice, sp_speed, sp_pitch, out_dir, tmp_src)
            subprocess.run([
                "ffmpeg", "-v", "error", "-y", "-i", raw_path,
                "-af", "silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:stop_duration=0.05:stop_threshold=-45dB",
                "-ar", str(sr), "-ac", "1", tmp_wav,
            ], check=True)
            with wave.open(tmp_wav) as wf:
                arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            chunks.append(arr)
            chunks.append(gap)
            spoken_lines.append(line_txt)
            for p_rm in (raw_path, tmp_wav):
                if os.path.exists(p_rm):
                    os.remove(p_rm)
            print("  turn %d (%s -> %s:%s): %s" % (idx, sp, used_p, used_v, line_txt))

        full = np.concatenate(chunks) if chunks else np.zeros(sr, dtype=np.float32)
        out_wav = os.path.join(out_dir, "vo_raw.wav")
        with wave.open(out_wav, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes((np.clip(full, -1.0, 1.0) * 32767).astype(np.int16).tobytes())
        with open(os.path.join(out_dir, "spoken_text.txt"), "w", encoding="utf8") as f:
            f.write(" ".join(spoken_lines))
        print("multi-voice dialogue made (%d turns) -> %s" % (len(turns), out_wav))
        return out_wav

    text = re.sub(r"\s+", " ", raw_text).strip()
    try:
        path, used_p, used_v = _synth_one(
            text, provider, voice or cfg.get(provider + "_voice"), base_speed,
            cfg.get("edge_pitch", "+13Hz"), out_dir, "vo_raw.mp3" if provider != "kokoro" else "vo_raw.wav",
        )
        print("voice made with %s (%s) -> %s" % (used_p, used_v, path))
        return path
    except RuntimeError:
        sys.exit("No voice could be made. Check your internet, or record yourself and save it as "
                 + os.path.join(out_dir, "vo_raw.mp3"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip", nargs="?")
    ap.add_argument("--provider", choices=list(PROVIDERS))
    ap.add_argument("--voice")
    ap.add_argument("--speed", type=float)
    ap.add_argument("--list", nargs="?", const="all")
    a = ap.parse_args()
    if a.list:
        for p, vs in SOME_VOICES.items():
            if a.list in ("all", p):
                print(p + ":")
                for v in vs:
                    print("   " + v)
        return
    if not a.clip:
        ap.error("give the clip folder, e.g. bounce/clips/my_video")
    make(a.clip, a.provider, a.voice, a.speed)


if __name__ == "__main__":
    main()
