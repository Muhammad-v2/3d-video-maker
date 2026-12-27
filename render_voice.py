import asyncio
import json
import random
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


async def edge_tts_generate(text: str, out_path: str, voice: str, rate: str = "+8%"):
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


def generate_bg_music(out_wav: str, duration: float = 30.0, sr: int = 44100, hits=()):
    """Quiet music, different every time, plus a pop on each scene change."""
    base = random.choice([196.0, 220.0, 246.94, 261.63, 293.66])
    ratios = [1, 1.25, 1.5, 2, 1.125, 1.667]
    seq = [base * random.choice(ratios) for _ in range(8)]
    step = random.uniform(0.24, 0.34)
    buf = []
    for i in range(int(duration * sr)):
        t = i / sr
        lt = t % step
        v = math.exp(-lt * 7) * 0.06 * math.sin(2 * math.pi * seq[int(t / step) % 8] * t)
        buf.append(v * min(1.0, t / 0.5) * min(1.0, max(0.0, duration - t)))
    for h in hits:
        for i in range(int(0.09 * sr)):
            j = int(h * sr) + i
            if j < len(buf):
                t = i / sr
                buf[j] += 0.3 * math.exp(-t * 45) * math.sin(2 * math.pi * (500 * t + 2500 * t * t))
    with wave.open(out_wav, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32767)) for v in buf))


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
        # one voice for the whole video: retry, never switch to another engine
        for attempt in range(5):
            try:
                words = await edge_tts_generate(sc["text"], out_path, voice)
                if os.path.getsize(out_path) < 1000:
                    raise RuntimeError("Empty audio file")
                break
            except Exception as e:
                print(f"[WARN] edge-tts, попытка {attempt+1}: {e}")
                if attempt == 4:
                    raise SystemExit(f"Голос {voice} не отвечает, попробуй другой")
                await asyncio.sleep(3 * (attempt + 1))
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
                           "-af", "highpass=f=80,equalizer=f=250:t=q:w=1:g=-3,equalizer=f=3500:t=q:w=1:g=3,treble=g=2:f=8000",
                           os.path.join(AUDIO_DIR, "voice.wav")])
    generate_bg_music(os.path.join(AUDIO_DIR, "bg_music.wav"), duration=cursor, hits=[s["start"] for s in data["scenes"][1:]])
    if data.get("music") == "off":
        subprocess.check_call(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", f"{cursor:.3f}", os.path.join(AUDIO_DIR, "bg_music.wav")])
    print(f"[OK] Total duration: {cursor:.2f}s")


if __name__ == "__main__":
    asyncio.run(main())
