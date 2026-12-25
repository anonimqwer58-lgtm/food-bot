import os
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit, urlunsplit

import asyncpg
from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

router = Router()
pool = None
TZ = timezone(timedelta(hours=int(os.getenv("TZ_OFFSET", "3"))))
SEX = {"m": "Мужской", "f": "Женский"}
DOCTOR = "До 18 лет норму калорий и цель подбирают только с врачом."
ACTIVITY = {"1.2": "Сидячая", "1.375": "Лёгкая (1–3 тренировки)",
            "1.55": "Средняя (3–5)", "1.725": "Высокая (6–7)"}
GOALS = {"lose": "Похудеть", "keep": "Держать вес", "gain": "Набрать мышцы"}


class Form(StatesGroup):
    sex = State()
    body = State()
    activity = State()
    goal = State()


def today():
    return datetime.now(TZ).date()


def norm(p):
    """(ккал, белки, жиры, углеводы, пояснение) или (None, причина)."""
    if p["age"] < 18:
        return None, DOCTOR
    if p["sex"] not in SEX:
        return None, "Заполни /profile заново."
    w, h = p["weight"], p["height"]
    bmr = 10 * w + 6.25 * h - 5 * p["age"] + (5 if p["sex"] == "m" else -161)
    kcal = bmr * p["activity"]
    goal, comment = p["goal"], ""
    if goal == "lose" and w / (h / 100) ** 2 < 18.5:
        goal, comment = "keep", "Вес уже ниже нормы, поэтому дефицит не считаю."
    kcal += {"lose": -200, "gain": 200, "keep": 0}[goal]
    kcal = round(max(kcal, 1500 if p["sex"] == "m" else 1200))
    protein = round(w * {"lose": 1.6, "gain": 1.8, "keep": 1.4}[goal])
    fat = round(w * 0.9)
    carbs = max(0, round((kcal - protein * 4 - fat * 9) / 4))
    return (kcal, protein, fat, carbs, comment), None


def parse_answer(text):
    def num(pattern):
        m = re.search(pattern + r"\D{0,15}?(\d+(?:[.,]\d+)?)", text)
        return float(m.group(1).replace(",", ".")) if m else None
    values = [num("Калорийность:"), num("Белки:"), num("Жиры:"), num("Углеводы:")]
    if None in values:
        return None
    name = re.search(r"Блюдо:\s*(.+)", text)
    return [name.group(1)[:100] if name else "Блюдо"] + values


def add_button():
    return keyboard({"add": "➕ В дневник"}, "diary")


def keyboard(options, prefix):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=v, callback_data=f"{prefix}:{k}")] for k, v in options.items()])


async def init_db():
    global pool
    u = urlsplit(os.environ["DATABASE_URL"])
    dsn = urlunsplit((u.scheme, u.netloc, u.path, "", ""))
    pool = await asyncpg.create_pool(dsn, ssl="require", min_size=0, max_size=3,
                                     statement_cache_size=0, max_inactive_connection_lifetime=60)
    await pool.execute("""
        CREATE TABLE IF NOT EXISTS users(id BIGINT PRIMARY KEY, sex TEXT, age INT,
            height REAL, weight REAL, activity REAL, goal TEXT);
        CREATE TABLE IF NOT EXISTS weights(id BIGINT, day DATE, weight REAL,
            PRIMARY KEY(id, day));
        CREATE TABLE IF NOT EXISTS meals(id BIGINT, msg BIGINT, day DATE, name TEXT,
            kcal REAL, protein REAL, fat REAL, carbs REAL, PRIMARY KEY(id, msg));
    """)


async def get_user(uid):
    return await pool.fetchrow("SELECT * FROM users WHERE id=$1", uid)


async def save_weight(uid, weight):
    await pool.execute("INSERT INTO weights VALUES($1,$2,$3) ON CONFLICT(id,day) "
                       "DO UPDATE SET weight=$3", uid, today(), weight)


def bar(value, target):
    filled = min(10, round(value / target * 10)) if target else 0
    left = target - value
    tail = f"осталось {left:.0f}" if left >= 0 else f"перебор {-left:.0f}"
    return f"{'🟩' * filled}{'⬜' * (10 - filled)}\n{value:.0f} из {target}, {tail}"


async def day_text(uid):
    s = await pool.fetchrow(
        "SELECT COALESCE(SUM(kcal),0) k, COALESCE(SUM(protein),0) p, COALESCE(SUM(fat),0) f, "
        "COALESCE(SUM(carbs),0) c FROM meals WHERE id=$1 AND day=$2", uid, today())
    total = f"Б {s['p']:.0f} г, Ж {s['f']:.0f} г, У {s['c']:.0f} г"
    user = await get_user(uid)
    if not user:
        return f"Сегодня: {s['k']:.0f} ккал ({total}).\nЗаполни /profile, чтобы видеть норму."
    n, reason = norm(user)
    if not n:
        return f"Сегодня: {s['k']:.0f} ккал ({total}).\n{reason}"
    return (f"📊 Калории сегодня\n{bar(s['k'], n[0])}\n\n"
            f"Белки: {s['p']:.0f}/{n[1]} г\nЖиры: {s['f']:.0f}/{n[2]} г\n"
            f"Углеводы: {s['c']:.0f}/{n[3]} г\n{n[4]}")


@router.message(Command("profile"))
async def profile(message: Message, state: FSMContext):
    old = (await state.get_data()).get("prompt")
    if old:
        try:
            await message.bot.delete_message(message.chat.id, old)
        except TelegramBadRequest:
            pass
    await state.clear()
    await state.set_state(Form.sex)
    sent = await message.answer("Твой пол?", reply_markup=keyboard(SEX, "sex"))
    await state.update_data(prompt=sent.message_id)
    await cleanup(message)


async def cleanup(message: Message):
    try:
        await message.delete()
    except TelegramBadRequest:
        pass


async def show(message: Message, state: FSMContext, text, markup=None):
    """Меняет сообщение анкеты вместо отправки нового."""
    prompt = (await state.get_data()).get("prompt")
    try:
        await message.bot.edit_message_text(text=text, chat_id=message.chat.id,
                                            message_id=prompt, reply_markup=markup)
    except TelegramBadRequest:
        pass


@router.callback_query(Form.sex, F.data.startswith("sex:"))
async def set_sex(call: CallbackQuery, state: FSMContext):
    await state.update_data(sex=call.data.split(":")[1])
    await state.set_state(Form.body)
    await call.message.edit_text("Напиши возраст, рост (см) и вес (кг) через пробел.\nНапример: 25 170 65")
    await call.answer()


@router.message(Form.body, F.text, ~F.text.startswith("/"))
async def set_body(message: Message, state: FSMContext):
    await cleanup(message)
    try:
        age, height, weight = map(float, message.text.replace(",", ".").split())
        assert 5 <= age <= 100 and 100 <= height <= 230 and 25 <= weight <= 300
    except (ValueError, AssertionError):
        await show(message, state, "Не понял. Напиши возраст, рост и вес, например: 25 170 65")
        return
    if age < 18:
        await pool.execute("DELETE FROM users WHERE id=$1", message.from_user.id)
        await show(message, state, DOCTOR)
        await state.clear()
        return
    await state.update_data(age=int(age), height=height, weight=weight)
    await state.set_state(Form.activity)
    await show(message, state, "Активность за неделю?", keyboard(ACTIVITY, "act"))


@router.callback_query(Form.activity, F.data.startswith("act:"))
async def set_activity(call: CallbackQuery, state: FSMContext):
    await state.update_data(activity=float(call.data.split(":")[1]))
    await state.set_state(Form.goal)
    await call.message.edit_text("Цель?", reply_markup=keyboard(GOALS, "goal"))
    await call.answer()


@router.callback_query(Form.goal, F.data.startswith("goal:"))
async def set_goal(call: CallbackQuery, state: FSMContext):
    d = await state.get_data()
    uid = call.from_user.id
    await pool.execute(
        "INSERT INTO users VALUES($1,$2,$3,$4,$5,$6,$7) ON CONFLICT(id) DO UPDATE SET "
        "sex=$2, age=$3, height=$4, weight=$5, activity=$6, goal=$7",
        uid, d["sex"], d["age"], d["height"], d["weight"], d["activity"], call.data.split(":")[1])
    await save_weight(uid, d["weight"])
    await state.clear()
    await call.message.edit_text("Сохранил ✅\n\n" + await day_text(uid))
    await call.answer()


@router.message(Command("weight"), StateFilter("*"))
async def weight(message: Message):
    await cleanup(message)
    try:
        value = float(message.text.split()[1].replace(",", "."))
        assert 30 <= value <= 300
    except (IndexError, ValueError, AssertionError):
        await message.answer("Напиши так: /weight 64.5")
        return
    uid = message.from_user.id
    if not await get_user(uid):
        await message.answer("Сначала заполни /profile")
        return
    await pool.execute("UPDATE users SET weight=$2 WHERE id=$1", uid, value)
    await save_weight(uid, value)
    await message.answer("Вес обновил ✅\n\n" + await day_text(uid))


@router.callback_query(F.data == "diary:add")
async def add_meal(call: CallbackQuery):
    data = parse_answer(call.message.text or "")
    if not data:
        await call.answer("Не смог прочитать цифры", show_alert=True)
        return
    uid = call.from_user.id
    await pool.execute("INSERT INTO meals VALUES($1,$2,$3,$4,$5,$6,$7,$8) ON CONFLICT DO NOTHING",
                       uid, call.message.message_id, today(), *data)
    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(await day_text(uid))
    await call.answer("Добавлено")


@router.message(Command("today"))
async def show_today(message: Message):
    await message.answer(await day_text(message.from_user.id))


@router.message(Command("undo"))
async def undo(message: Message):
    name = await pool.fetchval(
        "DELETE FROM meals WHERE id=$1 AND msg=(SELECT MAX(msg) FROM meals WHERE id=$1 AND day=$2) "
        "RETURNING name", message.from_user.id, today())
    await message.answer(f"Убрал: {name}" if name else "Сегодня записей нет.")


@router.message(Command("report"))
async def report(message: Message):
    uid, since = message.from_user.id, today() - timedelta(days=29)
    days = await pool.fetch("SELECT SUM(kcal) k FROM meals WHERE id=$1 AND day>=$2 GROUP BY day", uid, since)
    weights = await pool.fetch("SELECT weight FROM weights WHERE id=$1 AND day>=$2 ORDER BY day", uid, since)
    user = await get_user(uid)
    if not user or not days:
        await message.answer("Мало данных: заполни /profile и добавляй еду в дневник.")
        return
    lines = ["📅 Отчёт за 30 дней", f"Дней с записями: {len(days)}",
             f"В среднем: {sum(d['k'] for d in days) / len(days):.0f} ккал"]
    n, _ = norm(user)
    if n:
        good = sum(abs(d["k"] - n[0]) <= n[0] * 0.1 for d in days)
        lines.append(f"Дней около нормы (±10%): {good}")
    if len(weights) > 1:
        diff = weights[-1]["weight"] - weights[0]["weight"]
        lines.append(f"Изменение веса: {diff:+.1f} кг")
        ok = {"lose": diff < 0, "gain": diff > 0, "keep": abs(diff) <= 1.5}[user["goal"]]
        lines.append(f"Цель «{GOALS[user['goal']]}»: " + ("идёшь по плану ✅" if ok else "пока не по плану"))
    else:
        lines.append("Чтобы видеть изменение веса, записывай его: /weight 64.5")
    await message.answer("\n".join(lines))


@router.message(Command("forget"))
async def forget(message: Message):
    for table in ("meals", "weights", "users"):
        await pool.execute(f"DELETE FROM {table} WHERE id=$1", message.from_user.id)
    await message.answer("Все твои данные удалены.")
