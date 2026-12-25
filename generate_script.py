import json
import os
import random
import re
import time
import urllib.error
import urllib.request

SYSTEM = """Ты сценарист вирусных YouTube Shorts на русском. Сделай ролик по теме пользователя: 10-12 коротких сцен.
Расскажи это как историю одного героя: проблема, что он пробовал, поворот, решение, вывод. Простой разговорный язык, короткие фразы. Первая фраза - резкий хук. Больше кадров hero и duo (duo - разговор двух людей). Только конкретные проверенные факты, имена, даты, цифры. Если в теме заложено неверное утверждение, не подтверждай его, а объясни, как на самом деле по данным науки. Последняя сцена - призыв подписаться.
Верни только JSON: {"title": str, "scenes": [{"text": str, "visual": str, "place": str, "mood": str, "sticker": str, "icon": str, "icon2": str, "big": str, "items": [str]}]}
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
                if isinstance(parsed.get("scenes"), list) and len(parsed["scenes"]) >= 8:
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


def main():
    prompt = (os.environ.get("SHORT_PROMPT") or "История биткоина").strip()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("[ERROR] Нет GEMINI_API_KEY в секретах GitHub")
    data = call_gemini(prompt, api_key)
    scenes = [s for s in data.get("scenes", []) if str(s.get("text", "")).strip()]
    if len(scenes) < 4:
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
