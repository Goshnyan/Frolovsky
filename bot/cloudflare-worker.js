const DEFAULT_WEBAPP_URL = "https://goshnyan.github.io/Frolovsky/";
const DEFAULT_BANNER_URL = "https://goshnyan.github.io/Frolovsky/tg-banner.png";

function escapeHtml(str) {
  return String(str == null ? "" : str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function buildWelcomeCaption(firstName) {
  const cleanName = String(firstName || "").trim();
  const hello = cleanName ? `Привет, ${escapeHtml(cleanName)}!` : "Привет!";
  return [
    `${hello} Добро пожаловать в <b>Frolovsky — справочник 102 группы</b> (СКФ РГУП · 1 курс ЗФО).`,
    "",
    "Собрал в одном месте всё, что пригодится на декабрьской сессии и при подготовке к зачётам и экзаменам:",
    "",
    "• <b>Предметы и работы</b> — точный расчёт твоих вариантов по ФИО и номеру зачётки (14 дисциплин, требования, сроки и статусы)",
    "• <b>Календарь сессии</b> — все 90 пар, аудитории, консультации и экспорт в Excel / календарь",
    "• <b>Титульник .docx</b> — генератор готового титульного листа по ГОСТ прямо на телефоне",
    "• <b>Преподаватели и группа</b> — контакты кафедр, каналы сдачи и общий список 102 группы",
    "• <b>Экзамены</b> — тренажёр со случайными билетами и полной базой (538 вопросов)",
    "",
    "Выбери нужный раздел прямо в Telegram или открой справочник в браузере кнопками ниже:"
  ].join("\n");
}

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
    const caption = buildWelcomeCaption(msg.from && msg.from.first_name);
    const replyMarkup = buildWelcomeKeyboard(webAppUrl, isPrivate);

    const sentPhoto = await callTelegram(env.BOT_TOKEN, "sendPhoto", {
      chat_id: msg.chat.id,
      photo: bannerUrl,
      caption,
      parse_mode: "HTML",
      reply_markup: replyMarkup
    });

    if (!sentPhoto) {
      await callTelegram(env.BOT_TOKEN, "sendMessage", {
        chat_id: msg.chat.id,
        text: caption,
        parse_mode: "HTML",
        reply_markup: replyMarkup,
        link_preview_options: { is_disabled: true }
      });
    }

    return new Response("ok", { status: 200 });
  }
};
