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

    const msg = update.message;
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
          'Совет: начни с "ж: " для женского голоса (например: ж: История Tesla).',
          'Рендер идёт ~2–3 минуты, потом я пришлю готовое видео прямо сюда!',
        ].join('\n')
      );
      return new Response('OK');
    }

    if (rawText === '/id') {
      await tgSend(env.TELEGRAM_BOT_TOKEN, chatId, `Твой chat_id: ${chatId}`);
      return new Response('OK');
    }

    // Optional voice shortcut: "ж: ..." for female voice
    let voice = 'ru-RU-DmitryNeural';
    let prompt = rawText;
    if (/^(ж|f)\s*:\s*/i.test(rawText)) {
      voice = 'ru-RU-SvetlanaNeural';
      prompt = rawText.replace(/^(ж|f)\s*:\s*/i, '').trim();
    }

    if (prompt.length < 3) {
      await tgSend(env.TELEGRAM_BOT_TOKEN, chatId, 'Напиши тему чуть подробнее (минимум 3 символа).');
      return new Response('OK');
    }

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
      const voiceLabel = voice.includes('Svetlana') ? 'женский' : 'мужской';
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
