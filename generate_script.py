from datetime import datetime, timedelta, timezone
import json
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request

SYSTEM = """Ты сценарист вирусных YouTube Shorts на русском. Сделай ролик по теме пользователя: короткие сцены, их количество указано в запросе.
Расскажи это как историю одного героя: проблема, что он пробовал, поворот, решение, вывод. Простой разговорный язык, короткие фразы. Первая фраза - резкий хук. Больше кадров hero и duo (duo - разговор двух людей). Только конкретные проверенные факты, имена, даты, цифры. Если в теме заложено неверное утверждение, не подтверждай его, а объясни, как на самом деле по данным науки. Последняя сцена - призыв подписаться.
Структура: хук, интрига, развитие с конкретикой, неожиданный поворот, вывод и вопрос зрителю. Каждая фраза тянет к следующей, без воды.
Добавь yt: {"titles": [3 цепляющих названия до 70 знаков], "description": 2-3 предложения, "hashtags": [8 штук], "tags": [12 штук]}.
Не копируй чужие названия, используй их только как подсказку о том, что интересно зрителю.
Верни только JSON: {"title": str, "yt": object, "scenes": [{"text": str, "visual": str, "place": str, "mood": str, "sticker": str, "icon": str, "icon2": str, "big": str, "items": [str]}]}
text: 5-10 слов для озвучки. visual: hero|duo|phone|window|cards|number|path (не повторяй два раза подряд, выбирай по смыслу).
place: room|office|street|night|stage|nature|space. mood: neutral|happy|shock|sad|think|point.
sticker: 1-3 слова. icon, icon2: по одному эмодзи по смыслу. big: число или короткое слово для visual=number.
items: 2-3 пункта по 1-2 слова для phone, window, cards, path."""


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
    models = ["gemini-flash-latest", "gemini-3.5-flash-lite", "gemini-flash-lite-latest"]
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": f"{SYSTEM}\n\nТема ролика: {prompt}"}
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
    for attempt in range(5):
        if attempt:
            wait = 20 * attempt
            print(f"[INFO] Gemini перегружен, повтор через {wait} с")
            time.sleep(wait)
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            req = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=90) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                text = body["candidates"][0]["content"]["parts"][0]["text"]
                parsed = extract_json(text)
                if isinstance(parsed.get("scenes"), list) and len(parsed["scenes"]) >= 1:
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


STYLES = ["история одного героя", "интересные факты, кадры hero и number", "топ-подборка по пунктам, кадры cards и path", "объяснение простыми словами, диалог двух людей"]
LENGTHS = ["6-8", "10-12", "14-16"]


def trends(topic, key):
    """Titles and hashtags of popular recent Shorts on this topic (YouTube Data API)."""
    if not key:
        return ""
    try:
        since = (datetime.now(timezone.utc) - timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
        q = urllib.parse.urlencode({"part": "snippet", "q": topic[:100], "type": "video", "videoDuration": "short",
                                    "order": "viewCount", "maxResults": 10, "publishedAfter": since,
                                    "relevanceLanguage": "ru", "key": key})
        with urllib.request.urlopen("https://www.googleapis.com/youtube/v3/search?" + q, timeout=20) as r:
            items = json.load(r).get("items", [])
        return "\n".join("- " + i["snippet"]["title"] for i in items)
    except Exception as e:
        print(f"[WARN] тренды недоступны: {type(e).__name__}")
        return ""


def main():
    prompt = (os.environ.get("SHORT_PROMPT") or "История биткоина").strip()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("[ERROR] Нет GEMINI_API_KEY в секретах GitHub")
    o = [int(v) for v in (os.environ.get("SHORT_OPTIONS") or "0,1,0,0").split(",")]
    style, length, color, music = (o + [0, 0, 0, 0])[:4]
    ask = f"Тема: {prompt}\nФормат: {STYLES[style]}\nКоличество сцен: {LENGTHS[length]}"
    extra = json.loads(os.environ.get("SHORT_EXTRA") or "{}")
    if prompt == "Авто-тема":
        ask = ask.replace(prompt, "придумай сам свежую неизбитую тему, случайное число " + str(random.randrange(10**6)), 1)
    if extra.get("plot"):
        ask += "\nСюжет: " + extra["plot"]
    if extra.get("wishes"):
        ask += "\nОбязательно учти пожелания: " + extra["wishes"]
    lines = [v.strip() for v in str(extra.get("script", "")).split("\n") if v.strip()]
    if len(lines) == 1:
        lines = [v for v in re.split(r"(?<=[.!?…])\s+", lines[0]) if v]
    if lines:
        ask += ("\nСценарий готов. Сделай ровно по одной сцене на каждую строку, в том же порядке, text не меняй, "
                "подбери только картинку:\n" + "\n".join(lines))
    found = trends(prompt, os.environ.get("YOUTUBE_API_KEY", "").strip())
    if found:
        ask += "\nПопулярные сейчас Shorts по теме:\n" + found
    data = call_gemini(ask, api_key)
    data["color"], data["music"] = color, "off" if music else "on"
    scenes = [s for s in data.get("scenes", []) if str(s.get("text", "")).strip()]
    if lines:  # the author's own words are voiced exactly as written
        scenes = [{**(scenes[i % len(scenes)] if scenes else {}), "text": t} for i, t in enumerate(lines)]
    elif len(scenes) < 4:
        raise SystemExit("[ERROR] Gemini вернул слишком мало сцен")
    for i, s in enumerate(scenes):
        s["id"] = i
        s["items"] = [str(v) for v in (s.get("items") or [])][:3]
    data["scenes"], data["prompt"] = scenes, prompt
    data["seed"] = random.randrange(1, 10**6)
    data.setdefault("title", prompt)
    with open("scenes.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    for s in scenes:
        print(f"{s['id']+1}. [{s.get('visual')}] {s['text']}")


if __name__ == "__main__":
    main()
