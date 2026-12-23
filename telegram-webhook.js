/**
 * FREE Telegram Bot Webhook -> GitHub Actions Trigger (Cloudflare Worker)
 * 0 ₽, never sleeps, 100,000 requests/day free!
 *
 * Required Worker Environment Variables (Secrets):
 *   TELEGRAM_BOT_TOKEN  - token from @BotFather
 *   GITHUB_TOKEN        - GitHub Fine-grained PAT (Actions: Read & write)
 *   GITHUB_REPO         - "username/repo-name"
 *   ALLOWED_CHAT_ID     - (recommended) your numeric Telegram chat ID
 *   WEBHOOK_SECRET      - (optional) secret token checked on X-Telegram-Bot-Api-Secret-Token
 */

const VOICES = {
  d: ['ru-RU-DmitryNeural', 'Дмитрий'],
  s: ['ru-RU-SvetlanaNeural', 'Светлана'],
  a: ['en-US-AndrewMultilingualNeural', 'Эндрю (живой)'],
  v: ['en-US-AvaMultilingualNeural', 'Ава (живая)'],
};

async function tg(env, method, body) {
  await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${method}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

async function tgSend(token, chatId, text) {
  await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ chat_id: chatId, text }),
  });
}

export default {
  async fetch(request, env) {
    if (request.method !== 'POST') {
      return new Response('OK - Telegram 3D Shorts Bot Worker is running.');
    }

    if (env.WEBHOOK_SECRET) {
      const secretHeader = request.headers.get('X-Telegram-Bot-Api-Secret-Token');
      if (secretHeader !== env.WEBHOOK_SECRET) {
        return new Response('Unauthorized', { status: 401 });
      }
    }

    let update;
    try {
      update = await request.json();
    } catch {
      return new Response('Bad Request', { status: 400 });
    }

    const cb = update.callback_query;
    const msg = cb ? cb.message?.reply_to_message : update.message;
    if (cb) {
      await tg(env, 'answerCallbackQuery', { callback_query_id: cb.id });
    }
    if (!msg || !msg.text) {
      return new Response('OK');
    }

    const chatId = String(msg.chat.id);
    const rawText = msg.text.trim();

    // Access control (if ALLOWED_CHAT_ID is set)
    if (env.ALLOWED_CHAT_ID && chatId !== String(env.ALLOWED_CHAT_ID).trim()) {
      await tgSend(env.TELEGRAM_BOT_TOKEN, chatId, '⛔ Этот бот личный. Доступ закрыт.');
      return new Response('OK');
    }

    if (rawText === '/start' || rawText === '/help') {
      await tgSend(
        env.TELEGRAM_BOT_TOKEN,
        chatId,
        [
          '👋 Привет! Я создаю 30-секундные 2.5D/3D Shorts в MP4 (1080×1920) бесплатно.',
          '',
          'Просто напиши мне идею или тему, например:',
          '• История Илона Маска',
          '• Как появился Bitcoin за 30 секунд',
          '• История Стива Джобса',
          '',
          'После темы выбери голос кнопкой.',
          'Рендер идёт ~2–3 минуты, потом я пришлю готовое видео прямо сюда!',
        ].join('\n')
      );
      return new Response('OK');
    }

    if (rawText === '/id') {
      await tgSend(env.TELEGRAM_BOT_TOKEN, chatId, `Твой chat_id: ${chatId}`);
      return new Response('OK');
    }

    const prompt = rawText;

    if (prompt.length < 3) {
      await tgSend(env.TELEGRAM_BOT_TOKEN, chatId, 'Напиши тему чуть подробнее (минимум 3 символа).');
      return new Response('OK');
    }

    if (!cb) {
      const btn = (k) => ({ text: VOICES[k][1], callback_data: k });
      await tg(env, 'sendMessage', {
        chat_id: chatId,
        text: '🎙 Выбери голос:',
        reply_parameters: { message_id: msg.message_id },
        reply_markup: { inline_keyboard: [[btn('d'), btn('s')], [btn('a'), btn('v')]] },
      });
      return new Response('OK');
    }
    const [voice, voiceLabel] = VOICES[cb.data] || VOICES.d;
    await tg(env, 'deleteMessage', { chat_id: chatId, message_id: cb.message.message_id });

    const ghUrl = `https://api.github.com/repos/${env.GITHUB_REPO}/actions/workflows/render-short.yml/dispatches`;
    const ghRes = await fetch(ghUrl, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${env.GITHUB_TOKEN}`,
        Accept: 'application/vnd.github+json',
        'Content-Type': 'application/json',
        'User-Agent': 'tg-shorts-bot-worker',
      },
      body: JSON.stringify({
        ref: env.GITHUB_BRANCH || 'main',
        inputs: {
          prompt: prompt.slice(0, 300),
          chat_id: chatId,
          voice,
        },
      }),
    });

    if (ghRes.ok) {
      await tgSend(
        env.TELEGRAM_BOT_TOKEN,
        chatId,
        `🎬 Принял тему: «${prompt}»\n🎙 Голос: ${voiceLabel}\n\nЗапустил рендер на GitHub Actions (~2–3 мин). Как только MP4 будет готов, пришлю его сюда!`
      );
    } else {
      const errText = await ghRes.text();
      await tgSend(
        env.TELEGRAM_BOT_TOKEN,
        chatId,
        `❌ Не удалось запустить GitHub Actions (HTTP ${ghRes.status}):\n${errText.slice(0, 200)}`
      );
    }

    return new Response('OK');
  },
};
