import asyncio
import json
import math
import os
import shutil
import struct
import subprocess
import urllib.parse
import urllib.request
import wave

AUDIO_DIR = "audio"
os.makedirs(AUDIO_DIR, exist_ok=True)


def load_scenes():
    if os.path.exists("scenes.json"):
        with open("scenes.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        return [(f"scene{i+1}.mp3", s["text"]) for i, s in enumerate(data["scenes"])]
    return [
        ("scene1.mp3", "В двенадцать лет Илон Маск написал первую игру и продал её за пятьсот долларов."),
        ("scene2.mp3", "Потом он рискнул всем в интернете, продал долю в PayPal и стал миллионером."),
        ("scene3.mp3", "Но в две тысячи восьмом Tesla и SpaceX чуть не обанкротились. Все говорили: конец!"),
        ("scene4.mp3", "Но вместо того чтобы сдаться, он запустил ракету, которая научилась возвращаться обратно!"),
        ("scene5.mp3", "И сегодня его главная мечта — построить город на Марсе. А о чём мечтаешь ты?"),
    ]


async def edge_tts_generate(text: str, out_path: str, voice: str, rate: str = "+18%"):
    """Saves speech and returns real word timings [{w, s, e}] in seconds."""
    import edge_tts
    com = edge_tts.Communicate(text, voice=voice, rate=rate, boundary="WordBoundary")
    words = []
    with open(out_path, "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                s = ch["offset"] / 1e7
                words.append({"w": ch["text"], "s": s, "e": s + ch["duration"] / 1e7})
    return words


def even_words(text: str, dur: float):
    """Fallback timings, proportional to word length."""
    ws = text.split()
    total = sum(len(w) for w in ws) or 1
    out, t = [], 0.0
    for w in ws:
        d = dur * len(w) / total
        out.append({"w": w, "s": t, "e": t + d})
        t += d
    return out


def gtts_fallback(text: str, out_path: str):
    q = urllib.parse.quote(text)
    url = f"https://translate.google.com/translate_tts?ie=UTF-8&tl=ru&client=tw-ob&q={q}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read()
    with open(out_path, "wb") as f:
        f.write(data)
    return len(data)


def generate_bg_music(out_wav: str, duration: float = 30.0, sr: int = 44100):
    """Synthesizes a subtle upbeat synthwave arpeggio + soft bass bed."""
    notes = [220.0, 261.63, 329.63, 392.0, 329.63, 261.63, 196.0, 246.94]
    mars_notes = [293.66, 369.99, 440.0, 587.33]
    total_samples = int(duration * sr)
    step_dur = 0.28

    with wave.open(out_wav, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(total_samples):
            t = i / sr
            step = int(t / step_dur)
            local_t = t - step * step_dur
            env = math.exp(-local_t * 6.5) * 0.14
            seq = mars_notes if t >= 24.0 else notes
            freq = seq[step % len(seq)]
            val = env * math.sin(2.0 * math.pi * freq * t)
            if t < 12.0 or t >= 18.0:
                val += (math.exp(-local_t * 5.0) * 0.08) * math.sin(2.0 * math.pi * (freq * 0.5) * t)
            fade = min(1.0, t / 0.8) * min(1.0, max(0.0, (duration - t) / 1.2))
            sample = max(-1.0, min(1.0, val * fade))
            frames.extend(struct.pack("<h", int(sample * 32767)))
        wf.writeframes(frames)


def probe_duration(path: str) -> float:
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                path,
            ],
            text=True,
        ).strip()
        return float(out)
    except Exception:
        return 5.5


async def main():
    with open("scenes.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    voice = os.environ.get("TTS_VOICE", "ru-RU-DmitryNeural")
    cursor, parts = 0.0, []

    for i, sc in enumerate(data["scenes"]):
        out_path = os.path.join(AUDIO_DIR, f"scene{i+1}.mp3")
        words = []
        try:
            words = await edge_tts_generate(sc["text"], out_path, voice)
            if os.path.getsize(out_path) < 1000:
                raise RuntimeError("Empty audio file")
        except Exception as e:
            print(f"[WARN] edge-tts failed, using Google TTS: {e}")
            words = []
            gtts_fallback(sc["text"], out_path)
        dur = probe_duration(out_path)
        if not words:
            words = even_words(sc["text"], dur)
        # cut trailing silence: the scene ends right after the last word
        length = min(dur, words[-1]["e"] + 0.2)
        wav = os.path.join(AUDIO_DIR, f"part{i+1}.wav")
        subprocess.check_call(["ffmpeg", "-y", "-v", "error", "-i", out_path,
                               "-af", "apad", "-t", f"{length:.3f}", "-ar", "44100", "-ac", "1", wav])
        length = probe_duration(wav)
        sc["start"], sc["end"], sc["duration"] = cursor, cursor + length, length
        sc["words"] = [{"w": w["w"], "s": cursor + w["s"], "e": cursor + w["e"]} for w in words]
        cursor += length
        parts.append(f"file 'part{i+1}.wav'")
        print(f"[OK] Scene {i+1}: {length:.2f}s, {len(words)} words")

    data["totalDuration"] = cursor
    with open("scenes.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    lst = os.path.join(AUDIO_DIR, "list.txt")
    with open(lst, "w") as f:
        f.write("\n".join(parts))
    subprocess.check_call(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                           "-c", "copy", os.path.join(AUDIO_DIR, "voice.wav")])
    generate_bg_music(os.path.join(AUDIO_DIR, "bg_music.wav"), duration=cursor)
    print(f"[OK] Total duration: {cursor:.2f}s")


if __name__ == "__main__":
    asyncio.run(main())
