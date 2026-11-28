# Frolovsky — справочник 102 группы (СКФ РГУП)

Одностраничный адаптивный сайт без сборщиков (чистый `HTML + CSS + JS` + `data.js`) с поддержкой офлайн-режима (**PWA**), **генератором титульного листа `.docx`**, **трекером статуса работ**, **живым бронированием тем**, **календарём сессии (`.ics`)** и шаблоном **Telegram-бота** (`bot/bot.py`).

---

## 1. Структура файлов

- `index.html` — весь интерфейс (светлая/тёмная тема, профиль студента и предупреждения о нюансах, виджет ближайшей пары и прогресса, 6 вкладок, трекер статусов, генератор `.docx`, живое бронирование тем).
- `data.js` — база 14 дисциплин (`window.SUBJECTS_DATA`), 30 студентов (`window.GROUP_STUDENTS`), 86 занятий декабря (`window.SCHEDULE_DATA`) и конфиг `window.SUPABASE_CONFIG`.
- `manifest.json`, `icon.svg`, `sw.js` — файлы PWA для установки на экран смартфона и офлайн-работы.
- `bot/` — готовый Telegram-бот на Python (`aiogram 3`), который читает расписание напрямую из `../data.js`, открывает справочник кнопкой Mini App и рассылает вечерние напоминания о парах.

---

## 2. Быстрый локальный запуск и публикация

- **Локально:** откройте `index.html` двойным кликом в браузере (все расчёты, календарь и генератор `.docx` работают офлайн; Service Worker для PWA активируется только по `https://` или `localhost`).
- **GitHub Pages:** создайте публичный репозиторий, залейте содержимое папки `сайт_группы_102` в ветку `main` и включите `Settings -> Pages -> Deploy from a branch (main / root)`.
- **Vercel:** `Add New Project` -> `Framework Preset: Other` -> `Deploy`.

---

## 3. Подключение к Telegram Mini App (`@BotFather`) и запуск бота-напоминалки (`bot/`)

### Кнопка Mini App через `@BotFather`
1. Создайте бота через `/newbot` и получите токен.
2. Откройте `/mybots` -> **Bot Settings** -> **Menu Button** -> **Configure menu button** и укажите HTTPS-ссылку на опубликованный сайт.

### Запуск Telegram-бота с расписанием и напоминаниями (`/today`, `/tomorrow`, `/next`, `/notify_on`)
1. Перейдите в папку `bot/` и установите зависимости (Python 3.10+):
   ```bash
   pip install -r requirements.txt
   ```
2. Скопируйте `.env.example` в `.env` и заполните `BOT_TOKEN` и `WEBAPP_URL`:
   ```env
   BOT_TOKEN=123456:ABC...
   WEBAPP_URL=https://ваш-логин.github.io/ваш-репозиторий/
   REMINDER_HOUR=20
   REMINDER_MINUTE=0
   ```
3. Запустите бота:
   ```bash
   python bot.py
   ```

---

## 4. Подключение общей базы Supabase (список группы + живое бронирование тем)

По умолчанию (когда `url` и `anonKey` в `data.js` пустые) список группы и живое бронирование тем работают локально в `localStorage`.

Чтобы синхронизировать номера зачёток и бронирование тем для всей группы 102:

1. Создайте бесплатный проект на `https://supabase.com`.
2. В **SQL Editor -> New Query** выполните SQL для обеих таблиц:

```sql
-- 1. Общий список студентов группы 102
CREATE TABLE IF NOT EXISTS public.group_102_students (
  num INTEGER PRIMARY KEY,
  last_name TEXT NOT NULL,
  first_name TEXT NOT NULL,
  middle_name TEXT DEFAULT '',
  record_book TEXT DEFAULT '',
  updated_at TIMESTAMPTZ DEFAULT now()
);

ALTER TABLE public.group_102_students ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Allow public read" ON public.group_102_students FOR SELECT USING (true);
CREATE POLICY "Allow public insert" ON public.group_102_students FOR INSERT WITH CHECK (true);
CREATE POLICY "Allow public update" ON public.group_102_students FOR UPDATE USING (true) WITH CHECK (true);

-- 2. Живое бронирование свободных тем (История РФ, ИГПР, Философия, Логика)
CREATE TABLE IF NOT EXISTS public.group_102_bookings (
  booking_key TEXT PRIMARY KEY,
  work_id TEXT NOT NULL,
  variant_id INTEGER NOT NULL,
  student_fio TEXT NOT NULL,
  student_num INTEGER,
  updated_at TIMESTAMPTZ DEFAULT now()
);

ALTER TABLE public.group_102_bookings ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Allow public read bookings" ON public.group_102_bookings FOR SELECT USING (true);
CREATE POLICY "Allow public insert bookings" ON public.group_102_bookings FOR INSERT WITH CHECK (true);
CREATE POLICY "Allow public update bookings" ON public.group_102_bookings FOR UPDATE USING (true) WITH CHECK (true);
CREATE POLICY "Allow public delete bookings" ON public.group_102_bookings FOR DELETE USING (true);

GRANT USAGE ON SCHEMA public TO anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.group_102_students TO anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.group_102_bookings TO anon, authenticated;
```

3. Скопируйте **Project URL** и **anon / public key** из `Project Settings -> API` в `window.SUPABASE_CONFIG` в начале файла `data.js`:

```js
window.SUPABASE_CONFIG = {
  url: "https://ваш-проект.supabase.co",
  anonKey: "ваш-anon-public-key",
  table: "group_102_students",
  bookingsTable: "group_102_bookings"
};
```

---

## 5. Встроенные инструменты на сайте
- **Генератор готового титульного листа (`.docx`)** — во вкладке **«Полезное»** или по кнопке **«📄 Титульник .docx»** прямо на главной панели (и кнопка **«📄 Титульник»** внутри карточки каждой работы). Формирует `.docx` с ГОСТ-полями и шапкой СКФ РГУП полностью в браузере без интернета.
- **Трекер статуса работ** — отметки `Не начато` / `В процессе` / `В Фемиде` / `Зачтено` прямо в каждой карточке + общий фильтр во вкладке **«Общий список всех работ»** и виджет прогресса под профилем.
- **PWA-установка** — в браузере телефона (Chrome / Safari на HTTPS) выберите *«Добавить на главный экран»*, чтобы справочник открывался как приложение и работал без сети.
