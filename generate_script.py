import json
import os
import re
import urllib.error
import urllib.request

DEFAULT_ELON_SCENES = [
    {
        "badge": "СЦЕНА 1/5 • 12 ЛЕТ",
        "title": "ПЕРВЫЕ $500 ЗА ИГРУ",
        "text": "В двенадцать лет Илон Маск написал первую игру и продал её за пятьсот долларов.",
        "character": "young",
        "mood": "happy",
        "theme": "retro_room",
        "bigLabel": "$500",
    },
    {
        "badge": "СЦЕНА 2/5 • PAYPAL",
        "title": "ПЕРВЫЕ МИЛЛИОНЫ",
        "text": "Потом он рискнул всем в интернете, продал долю в PayPal и стал миллионером.",
        "character": "ceo",
        "mood": "confident",
        "theme": "neon_city",
        "bigLabel": "$$$",
    },
    {
        "badge": "СЦЕНА 3/5 • 2008",
        "title": "НА ГРАНИ БАНКРОТСТВА",
        "text": "Но в две тысячи восьмом Tesla и SpaceX чуть не обанкротились. Все говорили: конец!",
        "character": "ceo",
        "mood": "panic",
        "theme": "crisis_storm",
        "bigLabel": "2008",
    },
    {
        "badge": "СЦЕНА 4/5 • SPACEX",
        "title": "РАКЕТА В КОСМОС",
        "text": "Но вместо того чтобы сдаться, он запустил ракету, которая научилась возвращаться обратно!",
        "character": "ceo",
        "mood": "hero",
        "theme": "rocket_launch",
        "bigLabel": "LAUNCH",
    },
    {
        "badge": "СЦЕНА 5/5 • МАРС",
        "title": "ЦЕЛЬ: ГОРОД НА МАРСЕ",
        "text": "И сегодня его главная мечта — построить город на Марсе. А о чём мечтаешь ты?",
        "character": "mars",
        "mood": "wave",
        "theme": "mars_finale",
        "bigLabel": "MARS",
    },
]

GEMINI_SYSTEM_PROMPT = """Ты сценарист вирусных YouTube Shorts (30 секунд, на русском языке).
По теме пользователя верни СТРОГО валидный JSON (без markdown-блоков ```json) следующего формата:
{
  "title": "короткое название ролика",
  "caption": "цепляющее описание для Telegram (1-2 предложения + хештеги)",
  "useStickers": false,
  "scenes": [
    {
      "badge": "СЦЕНА 1/5 • ЗАВЯЗКА",
      "title": "КОРОТКИЙ ЗАГОЛОВОК (2-4 слова)",
      "text": "Живая фраза для озвучки (10-14 слов, идеально под ~5 секунд речи).",
      "character": "young",
      "mood": "happy",
      "theme": "retro_room",
      "bigLabel": "1999"
    }
  ]
}
Правила:
- Ровно 5 сцен, суммарно на 28-30 секунд речи (каждая фраза 9-14 слов, динамично и без воды).
- Первая фраза — резкий хук, который не даёт пролистнуть. Конкретные факты, имена, даты и цифры, короткие предложения, восклицания и вопросы.
- Разрешённые values для "character": "young", "ceo", "mars".
- Разрешённые values для "mood": "happy", "confident", "panic", "hero", "wave".
- Разрешённые values для "theme": "retro_room", "neon_city", "crisis_storm", "rocket_launch", "mars_finale".
- Последняя сцена должна заканчиваться вопросом к зрителю.
- Поле "useStickers": true ТОЛЬКО если тема ролика про Илона Маска, иначе false.
- Не добавляй никакого текста кроме JSON."""


def is_elon_topic(prompt: str) -> bool:
    p = prompt.lower()
    return any(k in p for k in ("илон", "маск", "elon", "musk", "spacex"))


def extract_json(raw: str) -> dict:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("JSON object not found in model response")
    return json.loads(cleaned[start : end + 1])


def call_gemini(prompt: str, api_key: str) -> dict:
    models = ["gemini-flash-latest", "gemini-2.5-flash", "gemini-flash-lite-latest"]
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": f"{GEMINI_SYSTEM_PROMPT}\n\nТема ролика: {prompt}"}
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.8,
            "responseMimeType": "application/json",
        },
    }
    data = json.dumps(payload).encode("utf-8")
    last_err = None
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            text = body["candidates"][0]["content"]["parts"][0]["text"]
            parsed = extract_json(text)
            if isinstance(parsed.get("scenes"), list) and len(parsed["scenes"]) == 5:
                print(f"[OK] Script generated via {model}")
                return parsed
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")[:300]
            last_err = f"{model}: HTTP {e.code} {err_body}"
            print(f"[WARN] {last_err}")
        except Exception as e:
            last_err = f"{model}: {e}"
            print(f"[WARN] {last_err}")
    raise RuntimeError(f"All Gemini models failed: {last_err}")


def fallback_payload(prompt: str) -> dict:
    topic = prompt.strip() or "История Илона Маска"
    if is_elon_topic(topic):
        return {
            "title": "История Илона Маска",
            "caption": "🚀 История Илона Маска за 30 секунд!\n#илонмаск #shorts #мотивация",
            "useStickers": True,
            "scenes": DEFAULT_ELON_SCENES,
        }
    short_topic = topic[:32].strip()
    return {
        "title": short_topic,
        "caption": f"🎬 {topic}\n#shorts #история",
        "useStickers": False,
        "scenes": [
            {
                "badge": "СЦЕНА 1/5 • НАЧАЛО",
                "title": short_topic.upper(),
                "text": f"Вот как начиналась невероятная история на тему: {topic}.",
                "character": "young",
                "mood": "happy",
                "theme": "retro_room",
                "bigLabel": "START",
            },
            {
                "badge": "СЦЕНА 2/5 • РОСТ",
                "title": "ПЕРВЫЙ ПРОРЫВ",
                "text": "Сначала никто не верил в успех, но упорство и смелые решения дали результат.",
                "character": "ceo",
                "mood": "confident",
                "theme": "neon_city",
                "bigLabel": "UP",
            },
            {
                "badge": "СЦЕНА 3/5 • КРИЗИС",
                "title": "ОПАСНЫЙ ПОВОРОТ",
                "text": "Затем наступил самый тяжёлый момент, когда всё едва не рухнуло в один миг.",
                "character": "ceo",
                "mood": "panic",
                "theme": "crisis_storm",
                "bigLabel": "!",
            },
            {
                "badge": "СЦЕНА 4/5 • ПРОРЫВ",
                "title": "НОВЫЙ УРОВЕНЬ",
                "text": "Но вместо того чтобы сдаться, был сделан главный шаг вперёд, который изменил всё!",
                "character": "ceo",
                "mood": "hero",
                "theme": "rocket_launch",
                "bigLabel": "BOOM",
            },
            {
                "badge": "СЦЕНА 5/5 • ИТОГ",
                "title": "ЧТО ДАЛЬШЕ?",
                "text": "Эта история доказывает: смелые идеи меняют мир. А какую тему разобрать следующей?",
                "character": "mars",
                "mood": "wave",
                "theme": "mars_finale",
                "bigLabel": "NEXT",
            },
        ],
    }


def normalize_payload(payload: dict, prompt: str) -> dict:
    scenes = payload.get("scenes", [])[:5]
    cursor = 0.0
    norm_scenes = []
    for idx, s in enumerate(scenes):
        norm_scenes.append(
            {
                "id": idx,
                "start": cursor,
                "end": cursor + 6.0,
                "duration": 6.0,
                "badge": str(s.get("badge") or f"СЦЕНА {idx+1}/5"),
                "title": str(s.get("title") or "").upper(),
                "text": str(s.get("text") or "").strip(),
                "character": s.get("character") if s.get("character") in ("young", "ceo", "mars") else "ceo",
                "mood": s.get("mood") if s.get("mood") in ("happy", "confident", "panic", "hero", "wave") else "confident",
                "theme": s.get("theme") if s.get("theme") in ("retro_room", "neon_city", "crisis_storm", "rocket_launch", "mars_finale") else "neon_city",
                "bigLabel": str(s.get("bigLabel") or ""),
            }
        )
        cursor += 6.0

    use_stickers = bool(payload.get("useStickers")) and is_elon_topic(prompt)
    if is_elon_topic(prompt) and "useStickers" not in payload:
        use_stickers = True

    return {
        "prompt": prompt,
        "title": str(payload.get("title") or prompt)[:80],
        "caption": str(payload.get("caption") or f"🎬 {prompt}\n#shorts"),
        "useStickers": use_stickers,
        "totalDuration": 30.0,
        "scenes": norm_scenes,
    }


def main():
    prompt = os.environ.get("SHORT_PROMPT", "").strip() or "История Илона Маска"
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    print(f"[INFO] Prompt: {prompt}")

    payload = None
    if api_key:
        try:
            payload = call_gemini(prompt, api_key)
        except Exception as e:
            print(f"[WARN] Gemini generation failed, using fallback: {e}")
    else:
        print("[INFO] GEMINI_API_KEY not set — using built-in template script.")

    if payload is None and not is_elon_topic(prompt):
        raise SystemExit("[ERROR] Сценарий не создан: проверь GEMINI_API_KEY и ответ Gemini выше")
    if payload is None:
        payload = fallback_payload(prompt)

    normalized = normalize_payload(payload, prompt)
    with open("scenes.json", "w", encoding="utf-8") as f:
        json.dump(normalized, f, ensure_ascii=False, indent=2)
    print("[OK] Wrote scenes.json:")
    for s in normalized["scenes"]:
        print(f"  {s['id']+1}. [{s['badge']}] {s['title']} -> {s['text']}")


if __name__ == "__main__":
    main()
