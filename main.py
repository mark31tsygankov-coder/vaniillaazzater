import os
from flask import Flask, request
from aiogram import Bot, Dispatcher, types
from aiogram.utils.executor import start_webhook
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ContentType
from datetime import datetime

# --- Переменные окружения ---
API_TOKEN = os.getenv("BOT_TOKEN")  # токен бота
BASE_URL = os.getenv("BASE_URL")    # https://имя-приложения.koyeb.app

WEBHOOK_PATH = "/webhook"
WEBHOOK_URL = BASE_URL + WEBHOOK_PATH
PORT = int(os.getenv("PORT", 8000))

bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)
app = Flask(__name__)

# --- Конфиг тем/групп ---
MAIN_CHAT_ID = -1003152263927  # Основная группа
# thread_id внутри группы
TOPIC_THREADS = {
    "🗣 Разговоры о важном": 34,
    "🎟 Талоны": 32,
    "📊 Оценки": 35,
    "🏠 Домашка": 42
}

# --- Главное меню ---
main_kb = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
for cmd in TOPIC_THREADS.keys():
    main_kb.add(KeyboardButton(cmd))

# --- Кнопки для Талоны ---
talon_kb = ReplyKeyboardMarkup(resize_keyboard=True)
talon_kb.add(KeyboardButton("❌ Отсутствует"))
talon_kb.add(KeyboardButton("🍽 Питается"))
talon_kb.add(KeyboardButton("👨‍👩‍👧‍👦 Многодетный(ая)"))

# --- Кнопки для оценок ---
grade_kb = ReplyKeyboardMarkup(resize_keyboard=True)
for g in ["2","3","4","5"]:
    grade_kb.add(KeyboardButton(g))

# --- Кто заполняет ---
role_kb = ReplyKeyboardMarkup(resize_keyboard=True)
role_kb.add(KeyboardButton("Староста"), KeyboardButton("Классный руководитель"))

# --- Предмет только ИЗО ---
subject_izo = "ИЗО"

# --- Хранение состояния пользователя ---
user_state = {}  # user_id -> dict {topic, step, fio, role}

# --- Старт ---
@dp.message_handler(commands=['start'])
async def start(message: types.Message):
    welcome = (
        "👋 Привет! Я твой школьный помощник 🤖\n\n"
        "Выбери раздел:\n"
        "🗣 Разговоры о важном\n"
        "🎟 Талоны\n"
        "📊 Оценки\n"
        "🏠 Домашка / Материалы урока"
    )
    await message.answer(welcome, reply_markup=main_kb)

# --- Выбор темы ---
@dp.message_handler(lambda m: m.text in TOPIC_THREADS.keys())
async def choose_topic(message: types.Message):
    user_state[message.from_user.id] = {"topic": message.text, "step": None, "fio": None, "role": None}
    topic = message.text
    if topic in ["🎟 Талоны","📊 Оценки"]:
        await message.answer("Выберите кто заполняет:", reply_markup=role_kb)
        user_state[message.from_user.id]["step"] = "select_role"
    else:
        await message.answer("Отправляйте текст, фото или файлы для этой темы.", reply_markup=main_kb)

# --- Основная обработка сообщений ---
@dp.message_handler(content_types=ContentType.ANY)
async def handle_all(message: types.Message):
    uid = message.from_user.id
    state = user_state.get(uid)
    if not state:
        await message.answer("⚠ Сначала выберите раздел.", reply_markup=main_kb)
        return

    topic = state["topic"]
    thread_id = TOPIC_THREADS[topic]

    # --- Разговоры о важном ---
    if topic == "🗣 Разговоры о важном":
        text = f"{datetime.now().strftime('%d.%m.%Y %H:%M')} | {message.from_user.full_name}:\n{message.text or ''}"
        if message.document:
            await bot.send_document(chat_id=MAIN_CHAT_ID, document=message.document.file_id, caption=text, message_thread_id=thread_id)
        elif message.photo:
            await bot.send_photo(chat_id=MAIN_CHAT_ID, photo=message.photo[-1].file_id, caption=text, message_thread_id=thread_id)
        elif message.text:
            await bot.send_message(chat_id=MAIN_CHAT_ID, text=text, message_thread_id=thread_id)
        await message.answer("✅ Отправлено.", reply_markup=main_kb)
        return

    # --- Талоны и оценки ---
    if state["step"] == "select_role" and message.text in ["Староста","Классный руководитель"]:
        state["role"] = message.text
        if topic == "🎟 Талоны":
            await message.answer("Выберите статус:", reply_markup=talon_kb)
            state["step"] = "select_talon"
        elif topic == "📊 Оценки":
            await message.answer(f"Предмет: {subject_izo}. Введите ФИО ученика:", reply_markup=main_kb)
            state["step"] = "enter_fio"
        return

    # --- Талоны ---
    if topic == "🎟 Талоны" and state["step"] == "select_talon" and message.text in ["❌ Отсутствует","🍽 Питается","👨‍👩‍👧‍👦 Многодетный(ая)"]:
        text = f"{datetime.now().strftime('%d.%m.%Y %H:%M')} | {message.text} | Заполнил: {state['role']} ({message.from_user.full_name})"
        await bot.send_message(chat_id=MAIN_CHAT_ID, text=text, message_thread_id=thread_id)
        await message.answer("✅ Отправлено.", reply_markup=main_kb)
        state["step"] = None
        return

    # --- Оценки ---
    if topic == "📊 Оценки":
        if state["step"] == "enter_fio" and message.text:
            state["fio"] = message.text
            await message.answer(f"ФИО: {message.text}. Теперь выберите оценку:", reply_markup=grade_kb)
            state["step"] = "select_grade"
        elif state["step"] == "select_grade" and message.text in ["2","3","4","5"]:
            caption = f"{datetime.now().strftime('%d.%m.%Y %H:%M')} | {subject_izo} — {state['fio']} → {message.text} | Выставил: {state['role']} ({message.from_user.full_name})"
            if message.photo:
                await bot.send_photo(chat_id=MAIN_CHAT_ID, photo=message.photo[-1].file_id, caption=caption, message_thread_id=thread_id)
            else:
                await bot.send_message(chat_id=MAIN_CHAT_ID, text=caption, message_thread_id=thread_id)
            await message.answer("✅ Оценка отправлена!", reply_markup=main_kb)
            state["step"] = None
        return

    # --- Домашка / Материалы ---
    if topic == "🏠 Домашка":
        caption = f"{datetime.now().strftime('%d.%m.%Y %H:%M')} | {message.from_user.full_name}"
        if message.document:
            await bot.send_document(chat_id=MAIN_CHAT_ID, document=message.document.file_id, caption=caption, message_thread_id=thread_id)
        elif message.photo:
            await bot.send_photo(chat_id=MAIN_CHAT_ID, photo=message.photo[-1].file_id, caption=caption, message_thread_id=thread_id)
        elif message.text:
            await bot.send_message(chat_id=MAIN_CHAT_ID, text=caption + "\n" + message.text, message_thread_id=thread_id)
        await message.answer("✅ Отправлено.", reply_markup=main_kb)
        return

# --- Webhook для Koyeb ---
@app.route(WEBHOOK_PATH, methods=["POST"])
async def webhook():
    update = types.Update(**request.json)
    await dp.process_update(update)
    return "ok"

if __name__ == "__main__":
    bot.set_webhook(WEBHOOK_URL)
    app.run(host="0.0.0.0", port=PORT)
