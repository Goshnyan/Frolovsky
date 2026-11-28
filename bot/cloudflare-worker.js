const DEFAULT_WEBAPP_URL = "https://goshnyan.github.io/Frolovsky/";
const DEFAULT_BANNER_URL = "https://goshnyan.github.io/Frolovsky/tg-banner.png";

const WELCOME_CAPTION = [
  "<b>Frolovsky — справочник 102 группы</b>",
  "СКФ РГУП · 1 курс ЗФО",
  "",
  "Всё нужное для сессии в одном месте:",
  "• расчёт твоих вариантов по 14 дисциплинам",
  "• календарь сессии (90 пар и консультации)",
  "• генератор готового титульника по ГОСТ (.docx)",
  "• тренажёр по экзаменам (538 вопросов)",
  "",
  "Открывай мини-приложение прямо в Telegram или переходи на сайт в браузере:"
].join("\n");

/** Build 3-row inline keyboard; uses web_app only in private chats (Telegram rejects web_app buttons in groups). */
function buildWelcomeKeyboard(webAppUrl, isPrivate) {
  const appBtn = (text, suffix = "") => {
    const target = `${webAppUrl}${suffix}`;
    return isPrivate ? { text, web_app: { url: target } } : { text, url: target };
  };

  return {
    inline_keyboard: [
      [appBtn("Открыть справочник 102 группы")],
      [appBtn("Календарь сессии", "?tab=calendar"), appBtn("Экзамены", "?tab=exams")],
      [appBtn("Титульник .docx", "?tab=useful"), { text: "Открыть в браузере", url: webAppUrl }]
    ]
  };
}

async function callTelegram(botToken, method, payload) {
  const resp = await fetch(`https://api.telegram.org/bot${botToken}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  const data = await resp.json().catch(() => ({ ok: false }));
  return Boolean(resp.ok && data && data.ok);
}

export default {
  async fetch(request, env) {
    if (request.method === "GET") {
      return new Response("Frolovsky 102 Telegram bot is running", { status: 200 });
    }
    if (request.method !== "POST") {
      return new Response("Method Not Allowed", { status: 405 });
    }
    if (!env.BOT_TOKEN) {
      return new Response("Missing BOT_TOKEN secret", { status: 500 });
    }
    if (env.WEBHOOK_SECRET) {
      const incomingSecret = request.headers.get("X-Telegram-Bot-Api-Secret-Token") || "";
      if (incomingSecret !== env.WEBHOOK_SECRET) {
        return new Response("Forbidden", { status: 403 });
      }
    }

    const update = await request.json().catch(() => null);
    const msg = update && update.message;
    if (!msg || !msg.chat || (msg.from && msg.from.is_bot)) {
      return new Response("ok", { status: 200 });
    }

    const isPrivate = msg.chat.type === "private";
    const text = typeof msg.text === "string" ? msg.text.trim() : "";
    const isStart = /^\/start(?:@\w+)?(?:\s|$)/i.test(text);
    if (!isPrivate && !isStart) {
      return new Response("ok", { status: 200 });
    }

    const webAppUrl = (env.WEBAPP_URL || DEFAULT_WEBAPP_URL).trim();
    const bannerUrl = (env.BANNER_URL || DEFAULT_BANNER_URL).trim();
    const replyMarkup = buildWelcomeKeyboard(webAppUrl, isPrivate);

    const sentPhoto = await callTelegram(env.BOT_TOKEN, "sendPhoto", {
      chat_id: msg.chat.id,
      photo: bannerUrl,
      caption: WELCOME_CAPTION,
      parse_mode: "HTML",
      reply_markup: replyMarkup
    });

    if (!sentPhoto) {
      await callTelegram(env.BOT_TOKEN, "sendMessage", {
        chat_id: msg.chat.id,
        text: WELCOME_CAPTION,
        parse_mode: "HTML",
        reply_markup: replyMarkup,
        link_preview_options: { is_disabled: true }
      });
    }

    return new Response("ok", { status: 200 });
  }
};
