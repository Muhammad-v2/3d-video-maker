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


async def edge_tts_generate(text: str, out_path: str, voice: str = "ru-RU-DmitryNeural", rate: str = "+8%"):
    import edge_tts
    communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
    await communicate.save(out_path)
    return os.path.getsize(out_path)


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
    scenes = load_scenes()
    meta = []
    voice_name = os.environ.get("TTS_VOICE", "ru-RU-DmitryNeural")

    for idx, (fname, text) in enumerate(scenes):
        out_path = os.path.join(AUDIO_DIR, fname)
        used = ""
        try:
            size = await edge_tts_generate(text, out_path, voice=voice_name)
            if size < 1000:
                raise RuntimeError("Empty audio file")
            used = f"edge-tts ({voice_name})"
        except Exception as e:
            print(f"[WARN] edge-tts failed for {fname}: {e}")
            try:
                gtts_fallback(text, out_path)
                used = "Google TTS fallback"
            except Exception as e2:
                print(f"[WARN] Google TTS failed for {fname}: {e2}")
                if os.path.exists(fname) and os.path.getsize(fname) > 1000:
                    shutil.copy(fname, out_path)
                    used = "existing local mp3"
                else:
                    raise

        dur = probe_duration(out_path)
        print(f"[OK] Scene {idx+1}: {out_path} ({dur:.2f}s) via {used}")
        meta.append({"index": idx, "file": out_path, "duration": dur, "text": text})

    bg_wav = os.path.join(AUDIO_DIR, "bg_music.wav")
    generate_bg_music(bg_wav, duration=30.0)
    print(f"[OK] Background music: {bg_wav}")

    with open(os.path.join(AUDIO_DIR, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    asyncio.run(main())
