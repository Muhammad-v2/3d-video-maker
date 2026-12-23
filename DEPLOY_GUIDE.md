# Подробная инструкция по бесплатному деплою (0 ₽)

Проект находится в:
`/storage/emulated/0/Documents/tg-shorts-3d-bot/`

Эта инструкция позволяет с телефона (через браузер) запустить полностью бесплатного Telegram-бота:
**Ты пишешь тему → Cloudflare Worker (0 ₽) → GitHub Actions (0 ₽, 16 ГБ ОЗУ) → Gemini API (0 ₽) + `edge-tts` + Playwright 1080×1920 + `ffmpeg` → готовый `.mp4` прилетает обратно в Telegram.**

---

## Что лежит в папке проекта

- `.github/workflows/render-short.yml` — сценарий сборки видео в GitHub Actions.
- `worker/telegram-webhook.js` — код бесплатного Cloudflare Worker (принимает сообщения из Telegram и запускает GitHub Actions).
- `generate_script.py` — генератор 5-сценного сценария `scenes.json` через бесплатный Gemini API (с резервным шаблоном).
- `render_voice.py` — озвучка сцен через `edge-tts` (`ru-RU-DmitryNeural` / `ru-RU-SvetlanaNeural`) + синтез фоновой музыки `audio/bg_music.wav`.
- `render_video.mjs` — покадровый рендер 900 кадров `1080×1920 @ 30fps` в headless Chromium.
- `index.html` — 2.5D/3D-анимация, хромакей стикеров и вшитые субтитры.
- `send_telegram.py` — отправка готового `out/short.mp4` (или уведомления об ошибке) в Telegram.
- `elon_young.jpg`, `elon_ceo.jpg`, `elon_mars.jpg` — плоские стикер-персонажи для роликов про Илона Маска.
- `scene1.mp3`–`scene5.mp3` — резервные аудиофайлы для теста Илона Маска.
- `package.json` — зависимость `playwright` для GitHub Actions.
- `.gitignore` — исключает временные папки `frames/`, `out/`, `audio/`, `node_modules/`.
- `README.md` — краткая справка.
- `DEPLOY_GUIDE.md` — эта подробная инструкция.

---

## Шаг 1. Создай Telegram-бота и узнай свой `chat_id`

1. Открой Telegram и найди официального бота **`@BotFather`**.
2. Отправь `/newbot`.
3. Введи имя бота (например: `Мои 3D Shorts`).
4. Введи username, заканчивающийся на `bot` (например: `my_shorts_3d_bot`).
5. Скопируй и сохрани **`TELEGRAM_BOT_TOKEN`** (выглядит примерно так: `1234567890:AAHxxxxxxxxxxxxxxxxxxxxxxxxx`).
6. Найди бота **`@userinfobot`**, нажми **Start** и сохрани свой числовой **`Id`** — это твой **`TELEGRAM_CHAT_ID`** (например: `512345678`).

> **Важно:** обязательно нажми **Start** в своём новом боте (отправь ему `/start`), иначе Telegram не разрешит боту писать тебе первым!

---

## Шаг 2. Получи бесплатный ключ Gemini API (для умных сценариев)

1. Зайди на **`https://aistudio.google.com/`** и войди через Google-аккаунт.
2. Нажми **Get API key → Create API key**.
3. Скопируй и сохрани ключ — это **`GEMINI_API_KEY`**.

> *Необязательно:* если пропустить этот шаг, бот всё равно будет работать (для темы *Илон Маск* — готовый крутой сценарий со стикерами; для других тем — универсальный шаблон).

---

## Шаг 3. Создай GitHub-репозиторий и загрузи все файлы

1. Зайди на **`https://github.com/new`**.
2. Название: `tg-shorts-3d-bot` (можно любой).
3. Тип: **Public** (для публичного репо GitHub Actions полностью безлимитен и бесплатен; для **Private** даётся **2000 бесплатных минут/мес** — это ~400–600 роликов!).
4. Нажми **Create repository**.
5. Загрузи **все файлы** из `/storage/emulated/0/Documents/tg-shorts-3d-bot/`:
   - **Через сайт GitHub с телефона:** кнопка **Add file → Upload files** (загрузи все обычные файлы из корня).
   - **Важно про скрытую папку `.github`!** Обычная загрузка файлов с телефона часто **не видит** папку `.github`. Поэтому создай файл вручную:
     1. Нажми **Add file → Create new file**.
     2. В поле имени файла введи точно:
        `.github/workflows/render-short.yml`
     3. Вставь содержимое файла `.github/workflows/render-short.yml` из папки проекта и нажми **Commit changes**.
   - Аналогично проверь, что на GitHub есть папка `worker/telegram-webhook.js` (если загружал вручную, создай файл `worker/telegram-webhook.js` и вставь код).

> **Альтернатива:** установи `git` и запушь всё одной командой, если работаешь через ПК или терминал.

---

## Шаг 4. Добавь Secrets в GitHub и сделай первый тестовый рендер

1. Открой свой репозиторий → **Settings → Secrets and variables → Actions**.
2. Нажми **New repository secret** и добавь по очереди:
   - `TELEGRAM_BOT_TOKEN` → токен из Шага 1
   - `TELEGRAM_CHAT_ID` → твой числовой ID из Шага 1
   - `GEMINI_API_KEY` → ключ из Шага 2
3. Теперь проверь, что всё работает **ещё до настройки бота**:
   1. Открой вкладку **Actions** в репозитории.
   2. Слева выбери **Render 3D Short MP4 & Send to Telegram**.
   3. Нажми **Run workflow** → оставь `История Илона Маска` → нажми зелёную кнопку **Run workflow**.
   4. Подожди **2–3 минуты**.
   5. Если всё зелёное — **готовый `short.mp4` (1080×1920) прилетит прямо в твой Telegram!** Также он будет доступен внизу запуска во вкладке **Artifacts → `short-mp4`**.

---

## Шаг 5. Создай GitHub Token для запуска из Telegram

1. Зайди в **`https://github.com/settings/personal-access-tokens/new`** (Fine-grained tokens).
2. **Token name:** `tg-shorts-bot`.
3. **Expiration:** выбери `1 year` или `90 days` (не забудь потом обновить, когда истечёт).
4. **Repository access:** выбери **Only select repositories** → отметь `tg-shorts-3d-bot`.
5. **Permissions → Repository permissions → Actions:** поставь **Read and write**.
6. Нажми **Generate token** и скопируй токен (начинается с `github_pat_...`) — это **`GITHUB_TOKEN`**.

---

## Шаг 6. Задеплой бесплатный Cloudflare Worker (0 ₽, не засыпает)

1. Зарегистрируйся (бесплатно, карта не нужна) на **`https://dash.cloudflare.com/`**.
2. В меню слева: **Workers & Pages → Create → Create Worker**.
3. Назови воркер, например: `tg-shorts-bot` → нажми **Deploy**.
4. Нажми **Edit code**:
   - Удали шаблонный код.
   - Полностью вставь код из файла **`worker/telegram-webhook.js`**.
   - Нажми **Deploy** (справа сверху).
5. Вернись в настройки воркера: **Settings → Variables and Secrets → Add**:
   - `TELEGRAM_BOT_TOKEN` *(Secret)* → токен от `@BotFather`
   - `GITHUB_TOKEN` *(Secret)* → `github_pat_...` из Шага 5
   - `GITHUB_REPO` *(Text)* → `твой_ник_github/tg-shorts-3d-bot` (БЕЗ `https://github.com/` и без `/` в конце!)
   - `ALLOWED_CHAT_ID` *(Text)* → твой числовой ID из Шага 1 (защита, чтобы чужие не тратили твои минуты Actions!)
   - `GITHUB_BRANCH` *(Text, необязательно)* → `main` (если основная ветка называется `master`, напиши `master`)
   - *(По желанию)* `WEBHOOK_SECRET` *(Secret)* → случайная строка из букв/цифр для защиты webhook.
6. Нажми **Deploy / Save** и скопируй URL воркера, например:
   `https://tg-shorts-bot.твойник.workers.dev`

---

## Шаг 7. Привяжи Telegram Webhook к Cloudflare Worker

Открой в любом браузере следующую ссылку (подставь свои значения **без** угловых скобок `<>`):

```text
https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook?url=https://<АДРЕС_ВОРКЕРА>.workers.dev
```

*(Если задавал `WEBHOOK_SECRET` в Шаге 6, добавь в конец `&secret_token=<WEBHOOK_SECRET>`.)*

Ожидаемый ответ в браузере:
```json
{"ok":true,"result":true,"description":"Webhook was set"}
```

---

## Как пользоваться ботом

1. Открой своего бота в Telegram.
2. Отправь `/start` — он ответит приветствием и подсказками.
3. Напиши любую тему, например:
   - `История Илона Маска` *(мужской голос, фирменные стикеры)*
   - `Как появился Bitcoin за 30 секунд` *(мужской голос, Gemini-сценарий)*
   - `ж: История Стива Джобса` *(женский голос Светланы)*
4. Бот мгновенно ответит: *«Принял тему… Запустил рендер на GitHub Actions (~2–3 мин)»*.
5. Через **2–3 минуты** в чат прилетит готовое **`1080×1920 .mp4`** видео с озвучкой, музыкой и субтитрами!

---

## Как обновлять проект в будущем

- Все исходники живут в **`/storage/emulated/0/Documents/tg-shorts-3d-bot/`**.
- Поменял `index.html`, `generate_script.py`, `render_voice.py` или добавил новые стикеры → обнови эти файлы в GitHub-репозитории (следующий запрос из Telegram сразу подхватит новую версию!).
- Поменял `worker/telegram-webhook.js` → обнови код и нажми **Deploy** в Cloudflare Worker.

---

## Частые ошибки и решения

| Проблема | Причина и решение |
|---|---|
| Бот молчит после сообщения | Проверь webhook в браузере: `https://api.telegram.org/bot<TOKEN>/getWebhookInfo`. Убедись, что нет ошибки в `last_error_message` и URL точный. |
| `HTTP 404` при запуске GitHub Actions | Проверь `GITHUB_REPO` (`ник/репо` без лишних слешей), ветку `GITHUB_BRANCH` (`main` или `master`) и что файл лежит **строго** по пути `.github/workflows/render-short.yml`. |
| `HTTP 403` от GitHub | У `GITHUB_TOKEN` нет права **Actions: Read and write** или не выбран твой репозиторий. |
| `HTTP 401` от Telegram | Неверный `TELEGRAM_BOT_TOKEN`. |
| Ошибка `chat not found` | Ты не нажал `/start` в своём боте или ошибся в `TELEGRAM_CHAT_ID`. |
| Gemini вернул ошибку | Проверь `GEMINI_API_KEY` или посмотри логи шага `Generate Script` в Actions — скрипт автоматически переключится на шаблон. |
| Ролик пришёл со странным голосом | В GitHub Actions в шаге `Generate Russian Neural Voiceover` посмотри, сработал ли `edge-tts` или резервный Google TTS. |
