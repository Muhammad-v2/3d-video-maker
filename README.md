# Telegram-бот → 3D Shorts в MP4 (100% бесплатно, 0 ₽)

Отправляешь боту в Telegram **любую идею/промпт** → через ~2–3 минуты получаешь готовое вертикальное видео **`1080×1920 30fps .mp4`** с **живой нейронной русской озвучкой** (`edge-tts`), фоновой музыкой, 3D-сценами и субтитрами!

## Как это работает (бесплатный стек)
1. **Telegram Bot** (`@BotFather`) — принимает твой промпт.
2. **Cloudflare Worker** (`worker/telegram-webhook.js`, **бесплатно, не засыпает**) — мгновенно принимает webhook и запускает GitHub Actions.
3. **GitHub Actions** (`.github/workflows/render-short.yml`, **бесплатно, 16 ГБ ОЗУ**):
   - `generate_script.py` — пишет сценарий на 5 сцен через бесплатный **Gemini API** (с fallback на шаблон).
   - `render_voice.py` — озвучивает через **`edge-tts`** (`ru-RU-DmitryNeural` / `ru-RU-SvetlanaNeural`) + музыка `bg_music.wav`.
   - `render_video.mjs` — рендерит **900 кадров `1080×1920 @ 30fps`** в headless Chromium.
   - `ffmpeg` — собирает H.264/AAC `out/short.mp4` (`< 50 МБ` под Telegram).
   - `send_telegram.py` — отправляет готовый `.mp4` прямо тебе в чат!

---

## Настройка за 5 минут

### Шаг 1. Создай бота в Telegram
1. Напиши `@BotFather` → `/newbot` → сохрани `TELEGRAM_BOT_TOKEN`.
2. Узнай свой `chat_id` (например, через `@userinfobot` или команду `/id` после запуска Worker).

### Шаг 2. Залей проект на GitHub и добавь Secrets
1. Создай репозиторий на GitHub и загрузи туда все файлы (включая `.github/workflows/render-short.yml`).
2. Открой **Settings → Secrets and variables → Actions → New repository secret** и добавь:
   - `TELEGRAM_BOT_TOKEN` — токен от `@BotFather`
   - `TELEGRAM_CHAT_ID` — твой числовой ID (для ручных запусков)
   - `GEMINI_API_KEY` — бесплатный ключ с `aistudio.google.com` *(если не добавить, будет работать шаблонный сценарий / Илон Маск)*

### Шаг 3. Создай GitHub Token (для запуска из Telegram)
1. **GitHub → Settings → Developer settings → Fine-grained tokens → Generate new token**
2. Выбери свой репозиторий и право **Actions: Read and write**.
3. Сохрани токен.

### Шаг 4. Задеплой бесплатный Cloudflare Worker
1. Зайди на `dash.cloudflare.com` → **Workers & Pages → Create Worker** (0 ₽, карта не нужна).
2. Вставь код из `worker/telegram-webhook.js` и нажми **Deploy**.
3. В **Settings → Variables and Secrets** добавь:
   - `TELEGRAM_BOT_TOKEN` — токен бота
   - `GITHUB_TOKEN` — токен из Шага 3
   - `GITHUB_REPO` — `твой_ник/имя_репозитория`
   - `ALLOWED_CHAT_ID` — твой `chat_id` *(чтоб никто чужой не тратил лимиты)*
4. Скопируй URL воркера (вида `https://my-bot.xxx.workers.dev`).

### Шаг 5. Привяжи webhook к Telegram
Открой в браузере (подставь свои значения):
```text
https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook?url=https://<ТВОЙ_WORKER>.workers.dev
```
Если в ответе `"ok":true` — всё готово!

## Как пользоваться
- Просто напиши боту: `История Стива Джобса` или `Как появился Bitcoin`
- Для **женского голоса** начни с `ж: `, например: `ж: История Илона Маска`
- Через ~2–3 минуты бот пришлёт готовый **`short.mp4`** прямо в чат!
