"""
"Ves yig'amz" Telegram boti (@Vesyigamz_bot)
Vazn yig'ish, vazn tashlash yoki vaznni saqlash uchun shaxsiy reja:
  • /start da: jins, yosh, bo'y, vazn, maqsad, zalga borish imkoni, yoqtirmagan mahsulotlar
  • Mifflin–St Jeor formulasi bo'yicha kunlik kaloriya va oqsil/yog'/uglevod
  • 7 kunlik aylanma ratsion (arzon, har kuni boshqa taom) — porsiyalar grammda
  • eslatmalar: uyg'onish + badantarbiya, nonushta, tamaddi, tushlik, kechki ovqat,
    suv, mashg'ulot (zal yoki uyda), yakshanba kuni tortilish
  • haftalik tortilish natijasiga qarab kaloriya avtomatik moslashadi

Ishga tushirish:  pip install -r requirements.txt  ->  python bot.py
"""
import asyncio
import html
import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (BufferedInputFile, CallbackQuery, InlineKeyboardButton,
                           InlineKeyboardMarkup, Message)

import nutrition as N

# ===================== SOZLAMALAR =====================
BOT_TOKEN = os.environ["BOT_TOKEN"]            # Render -> Environment
BACKUP_CHAT_ID = os.environ.get("BACKUP_CHAT_ID", "").strip()   # zaxira nusxa saqlanadigan chat (ixtiyoriy)
TZ = ZoneInfo("Asia/Tashkent")
DEFAULT_WAKE = "07:00"
BREAKFAST_AFTER_MIN = 30
SNACK_TIME = "11:30"
LUNCH_TIME = "14:00"
DINNER_TIME = "19:30"
NIGHT_SNACK_TIME = "22:00"      # faqat vazn yig'ishda
WATER_TIMES = ("10:30", "16:30")
WEIGH_DAY, WEIGH_TIME = 6, "10:00"   # yakshanba
GYM_REMIND_MIN = 60
HOME_REMIND_MIN = 10
GYM_DAYS_NEEDED = 3
DATA_FILE = Path(__file__).with_name("users.json")
# ======================================================

DAYS = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"]
DAYS_SHORT = ["Du", "Se", "Chor", "Pay", "Ju", "Sha", "Ya"]

GYM_WORKOUT = {
    "A": [
        ("Goblet squat (gantel bilan o'tirib-turish)", "3 × 10–12", "tizza oyoq uchidan chiqmasin"),
        ("Rumin tortishi (gantel/shtanga)", "3 × 10", "bel to'g'ri"),
        ("Yuqori blokni ko'krakka tortish", "3 × 10–12", "orqa mushaklari"),
        ("Gantel bilan jim (skameykada)", "3 × 10", "ko'krak va yelka"),
        ("Hip thrust (dumba ko'prigi, yuk bilan)", "3 × 12", "dumba"),
        ("Plank", "3 × 30–45 soniya", "qorin"),
    ],
    "B": [
        ("Leg press", "3 × 10–12", "bel o'rindiqdan ko'tarilmasin"),
        ("Hamla (lunges)", "3 × 10 har oyoqqa", "gantel bilan yoki yuksiz"),
        ("O'tirib blokni tortish (seated row)", "3 × 10–12", "kuraklar birlashsin"),
        ("Gantelni yuqoriga ko'tarish (o'tirib)", "3 × 10", "yelka"),
        ("Trenajerda oyoqlarni yonga ochish", "3 × 15", "dumbaning yon qismi"),
        ("Dead bug", "3 × 10", "qorin, belni himoya qiladi"),
    ],
}
HOME_WORKOUT = {
    "A": [
        ("O'tirib-turish (squat)", "3 × 15", "tovon yerdan ko'tarilmasin"),
        ("Otjimaniye (qiyin bo'lsa tizzada)", "3 × 8–12", "tana tekis chiziqda"),
        ("Dumba ko'prigi (yerda yotib)", "3 × 15", "tepada 1 soniya ushlang"),
        ("Stulga tayanib triceps (dips)", "3 × 10", "tirsak orqaga qarasin"),
        ("Plank", "3 × 30–45 soniya", "bel egilmasin"),
        ("Superman (qorin bilan yotib)", "3 × 12", "bel mushaklari"),
    ],
    "B": [
        ("Hamla (lunges)", "3 × 10 har oyoqqa", "tizza 90°"),
        ("Devorga tayanib o'tirish", "3 × 30–45 soniya", "son mushaklari"),
        ("Ikki 1,5 l suv butilkasi bilan egilib tortish", "3 × 12", "orqa mushaklari"),
        ("Bir oyoqli dumba ko'prigi", "3 × 10 har oyoqqa", "dumba"),
        ("Yon plank", "3 × 20 soniya har tomonga", "qorin yonlari"),
        ("Dead bug", "3 × 10", "qorin, belni himoya qiladi"),
    ],
}

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
bot = Bot(BOT_TOKEN)
dp = Dispatcher()


# ---------------- ma'lumotlarni saqlash ----------------
def load() -> dict:
    if DATA_FILE.exists():
        try:
            return json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except Exception:
            logging.exception("users.json o'qilmadi")
    return {}


USERS = load()
_backup_task = None
_last_backup_msg = None


def save() -> None:
    DATA_FILE.write_text(json.dumps(USERS, ensure_ascii=False, indent=2), encoding="utf-8")
    _schedule_backup()


def _schedule_backup():
    """Render'da disk vaqtinchalik — shuning uchun ma'lumotlar Telegram chatiga ham saqlanadi."""
    global _backup_task
    if not BACKUP_CHAT_ID:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    if _backup_task and not _backup_task.done():
        return
    _backup_task = loop.create_task(_do_backup())


async def _do_backup():
    global _last_backup_msg
    await asyncio.sleep(60)
    data = json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "sent"} for k, v in USERS.items()},
                      ensure_ascii=False).encode()
    try:
        m = await bot.send_document(int(BACKUP_CHAT_ID), BufferedInputFile(data, "ves_bot_zaxira.json"),
                                    caption="🔒 Ves bot zaxira nusxasi (o'chirmang)",
                                    disable_notification=True)
        await bot.pin_chat_message(int(BACKUP_CHAT_ID), m.message_id, disable_notification=True)
        if _last_backup_msg:
            try:
                await bot.delete_message(int(BACKUP_CHAT_ID), _last_backup_msg)
            except Exception:
                pass
        _last_backup_msg = m.message_id
    except Exception as e:
        logging.warning("Zaxira saqlanmadi: %s", e)


async def restore_backup():
    global _last_backup_msg
    if not BACKUP_CHAT_ID or USERS:
        return
    try:
        chat = await bot.get_chat(int(BACKUP_CHAT_ID))
        pm = chat.pinned_message
        if pm and pm.document:
            buf = await bot.download(pm.document)
            USERS.update(json.loads(buf.read().decode()))
            _last_backup_msg = pm.message_id
            DATA_FILE.write_text(json.dumps(USERS, ensure_ascii=False, indent=2), encoding="utf-8")
            logging.info("Zaxiradan %d foydalanuvchi tiklandi", len(USERS))
    except Exception as e:
        logging.warning("Zaxira tiklanmadi: %s", e)


def user(uid) -> dict:
    u = USERS.setdefault(str(uid), {})
    u.setdefault("gym_days", [])
    u.setdefault("gym_time", None)
    u.setdefault("wake_time", DEFAULT_WAKE)
    u.setdefault("sessions", 0)
    u.setdefault("sent", {})
    u.setdefault("today_type", {})
    u.setdefault("history", [])
    u.setdefault("adj", 0)
    return u


def ready(u: dict) -> bool:
    return bool(u.get("goal") and u.get("weight") and u.get("gym_time"))


def hm_shift(hm: str, minutes: int) -> str:
    return (datetime.strptime(hm, "%H:%M") + timedelta(minutes=minutes)).strftime("%H:%M")


def parse_time(s: str):
    s = (s or "").strip().replace(".", ":").replace(" ", ":").replace("-", ":")
    if ":" not in s and s.isdigit():
        s += ":00"
    try:
        h, m = map(int, s.split(":")[:2])
        if 0 <= h < 24 and 0 <= m < 60:
            return f"{h:02d}:{m:02d}"
    except ValueError:
        pass
    return None


def parse_num(s: str):
    try:
        return float((s or "").strip().replace(",", ".").split()[0])
    except (ValueError, IndexError):
        return None


def kb(rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t, callback_data=d) for t, d in r]
                                                 for r in rows])


# ---------------- matnlar ----------------
DISCLAIMER = ("ℹ️ <i>Bu umumiy tavsiya. Surunkali kasallik, homiladorlik yoki dori qabul qilsangiz, "
              "rejani shifokor bilan kelishing.</i>")


def plan_text(u: dict) -> str:
    p = N.calc_plan(u)
    t = [f"📊 <b>Sizning rejangiz</b>",
         f"Maqsad: <b>{N.GOAL_NAME[p['goal']]}</b>",
         f"Bo'y {u['height']:.0f} sm, vazn {u['weight']:g} kg, TMI (BMI) {p['bmi']:.1f}\n",
         f"🔥 Kunlik me'yor: <b>{p['kcal']} kkal</b>",
         f"   (organizm sarfi ≈ {p['tdee']} kkal)",
         f"🥩 Oqsil: <b>{p['protein']} g</b>   🧈 Yog': {p['fat']} g   🍞 Uglevod: {p['carbs']} g",
         f"💧 Suv: <b>{p['water']} l</b> kuniga"]
    if p["goal"] == "gain":
        t.append("\n📈 Maqsad — haftasiga 0,25–0,5 kg qo'shish (asosan mushak hisobiga).")
    elif p["goal"] == "lose":
        t.append("\n📉 Maqsad — haftasiga 0,5–1 kg tashlash. Bundan tez ozish mushak va "
                 "sog'liqqa zarar, shuning uchun bot tezlikni nazorat qiladi.\n"
                 "🚶 Har kuni 8–10 ming qadam yuring.")
    for n in p["notes"]:
        t.append(f"\n⚠️ {n}")
    t.append("\n" + DISCLAIMER)
    return "\n".join(t)


def ration_text(u: dict, wd: int) -> str:
    p = N.calc_plan(u)
    blocks = N.day_plan(u, wd)
    total = sum(b[3] for b in blocks)
    prot = sum(b[4] for b in blocks)
    t = [f"🗓 <b>{DAYS[wd]} — kunlik ratsion</b> (me'yor {p['kcal']} kkal)\n"]
    times = meal_times(u)
    for slot, meal, rows, kcal, pr in blocks:
        t.append(f"🕐 {times[slot]}\n" + N.meal_block(slot, meal, rows, kcal, pr, recipe=False))
    t.append(f"\n<b>Jami: ≈ {total} kkal, oqsil {prot} g</b>")
    t.append("Sabzavot va ko'katni xohlagancha qo'shishingiz mumkin. "
             "Yog'ni qoshiq bilan o'lchab soling — ko'z bilan solsangiz kaloriya oshib ketadi.")
    return "\n".join(t)


def week_text(u: dict) -> str:
    p = N.calc_plan(u)
    t = [f"📅 <b>Haftalik menyu</b> ({N.GOAL_NAME[p['goal']]}, {p['kcal']} kkal/kun)\n"]
    for wd in range(7):
        blocks = N.day_plan(u, wd)
        names = "\n".join(f"   {N.SLOT_TITLE[s][:2]} {m.name}" for s, m, *_ in blocks)
        t.append(f"<b>{DAYS[wd]}</b>\n{names}")
    t.append("\nGrammlari bilan to'liq ratsion: /ratsion")
    return "\n".join(t)


def meal_times(u: dict) -> dict:
    return {"breakfast": hm_shift(u["wake_time"], BREAKFAST_AFTER_MIN), "snack": SNACK_TIME,
            "lunch": LUNCH_TIME, "dinner": DINNER_TIME, "night": NIGHT_SNACK_TIME}


def meal_text(u: dict, slot: str, wd: int) -> str:
    for s, meal, rows, kcal, pr in N.day_plan(u, wd):
        if s == slot:
            head = {"breakfast": "Nonushta vaqti!", "snack": "Tamaddi vaqti!", "lunch": "Tushlik vaqti!",
                    "dinner": "Kechki ovqat vaqti!", "night": "Uxlashdan oldin yengil ovqat"}[slot]
            t = f"<b>{head}</b> ({DAYS[wd]})\n\n" + N.meal_block(s, meal, rows, kcal, pr)
            goal = N.calc_plan(u)["goal"]
            if slot == "breakfast" and goal == "gain":
                t += "\n\nNonushtani o'tkazib yubormang — vazn yig'ishning asosi kunlik kaloriya!"
            if slot == "lunch" and goal == "lose":
                t += "\n\n🍽 Avval salatni yeng, keyin asosiy taomni. Sekin chaynang — 20 daqiqada to'yish hissi keladi."
            if slot == "dinner":
                t += "\n\n😴 Kamida 7–8 soat uxlang — uyqu yetishmasa ishtaha va vazn nazorati buziladi."
            return t
    return ""


def wake_text(u: dict, wd: int) -> str:
    t = ("⏰ <b>Xayrli tong! Turish vaqti bo'ldi</b> ☀️\n\n"
         "Avval 1 stakan iliq suv iching 💧\n\n"
         "🤸 <b>Ertalabki badantarbiya (10 daqiqa)</b>\n"
         "1. Bo'yin va yelkani aylantirish — 1 daqiqa\n"
         "2. Qo'llarni aylantirish, oldinga-orqaga — 1 daqiqa\n"
         "3. Joyida yurish, tizzani ko'tarib — 2 daqiqa\n"
         "4. O'tirib-turish (yuksiz) — 2 × 12\n"
         "5. Devorga tayanib otjimaniye — 2 × 10\n"
         "6. Dumba ko'prigi (yerda yotib) — 2 × 12\n"
         "7. Cho'zilish: oyoq va bel — 2 daqiqa")
    if wd in u["gym_days"]:
        place = "zal" if u.get("gym") else "uyda mashq"
        t += f"\n\n🏋️ Bugun <b>{place} kuni</b> — soat {u['gym_time']} da."
    if wd == WEIGH_DAY:
        t += "\n\n⚖️ Bugun yakshanba — hojatxonadan keyin, nonushtadan oldin tarozida tortiling!"
    return t


def workout_text(u: dict, kind: str) -> str:
    goal = N.calc_plan(u)["goal"]
    if u.get("gym"):
        plan, head = GYM_WORKOUT[kind], f"🏋️ <b>Zalga 1 soat qoldi! (soat {u['gym_time']})</b>\n"
        snack = ("🍶 <b>Hozir tamaddi qiling:</b> 150 g tvorog + 1 qoshiq asal yoki 1 banan.\n"
                 if goal != "lose" else "🍏 Och bo'lsangiz: 1 olma yoki 1 stakan qatiq.\n")
        lines = [head, snack + "🎒 Forma va suv idishini oling.\n"]
    else:
        plan = HOME_WORKOUT[kind]
        lines = [f"🏠 <b>Uyda mashq vaqti! (soat {u['gym_time']})</b>\n",
                 "Gilamcha yoki adyol soling, suv tayyorlab qo'ying.\n"]
    lines += [f"📋 <b>Bugungi mashg'ulot — {kind} kuni</b>",
              "Boshida 5–10 daqiqa qizdirish: joyida yurish, qo'l-oyoqni aylantirish.\n"]
    for i, (name, sets, note) in enumerate(plan, 1):
        lines.append(f"{i}. <b>{name}</b> — {sets}\n    <i>{note}</i>")
    lines.append("\n⏱ Yondashuvlar orasida 60–90 soniya dam.\n"
                 "📈 Har hafta biroz qiyinlashtiring: takror yoki yukni oshiring.")
    if goal == "lose":
        lines.append("🚶 Mashqdan keyin 20–30 daqiqa tez yurish yoki velotrenajer — yog' yoqishni tezlashtiradi.")
    elif goal == "gain":
        lines.append("🚫 40+ daqiqa uzoq kardio qilmang — kaloriya kerak.\n"
                     "🍗 Mashqdan keyin 1 soat ichida oqsilli ovqat yeng.")
    return "\n".join(lines)


def water_text(u: dict) -> str:
    p = N.calc_plan(u)
    return (f"💧 <b>Suv ichish vaqti!</b>\n1–2 stakan suv iching. Kunlik me'yoringiz ≈ <b>{p['water']} l</b>.\n"
            "Choy ham hisobga kiradi, lekin shirin ichimlik va gazli suv — yo'q.")


def schedule_text(u: dict) -> str:
    goal = N.calc_plan(u)["goal"]
    wake = u["wake_time"]
    place = "zal" if u.get("gym") else "uyda mashq"
    remind = GYM_REMIND_MIN if u.get("gym") else HOME_REMIND_MIN
    lines = ["🗓 <b>Kunlik jadvalingiz</b>\n",
             f"⏰ {wake} — uyg'onish + badantarbiya",
             f"🍳 {hm_shift(wake, BREAKFAST_AFTER_MIN)} — nonushta",
             f"💧 {WATER_TIMES[0]} — suv",
             f"🍎 {SNACK_TIME} — tamaddi",
             f"🍽 {LUNCH_TIME} — tushlik",
             f"💧 {WATER_TIMES[1]} — suv",
             f"🌙 {DINNER_TIME} — kechki ovqat"]
    if goal == "gain":
        lines.append(f"🥛 {NIGHT_SNACK_TIME} — uxlashdan oldin yengil ovqat")
    days = ", ".join(DAYS[d] for d in u["gym_days"]) or "—"
    lines.append(f"\n🏋️ {place.capitalize()}: <b>{days}</b>, soat {u['gym_time']} "
                 f"(eslatma {remind} daqiqa oldin)")
    lines.append(f"⚖️ Har yakshanba {WEIGH_TIME} da tortilish so'raladi")
    lines.append("\n<b>Buyruqlar:</b>\n"
                 "/ratsion — bugungi ratsion (grammlari bilan)\n"
                 "/hafta — 7 kunlik menyu\n"
                 "/reja — kaloriya va oqsil me'yori\n"
                 "/vazn — vaznni kiritish\n"
                 "/bugun — bugungi kun tartibi\n"
                 "/kunlar — mashq kunlari  /vaqt — mashq vaqti\n"
                 "/uygonish — uyg'onish vaqti\n"
                 "/start — anketani qaytadan to'ldirish\n"
                 "/stop — eslatmalarni to'xtatish")
    return "\n".join(lines)


# ---------------- anketa ----------------
class Setup(StatesGroup):
    age = State()
    height = State()
    weight = State()
    dislikes = State()
    gym_time = State()
    wake_time = State()
    weigh = State()


def days_kb(selected: list) -> InlineKeyboardMarkup:
    btn = [InlineKeyboardButton(text=("✅ " if i in selected else "") + DAYS_SHORT[i],
                                callback_data=f"day:{i}") for i in range(7)]
    return InlineKeyboardMarkup(inline_keyboard=[
        btn[:4], btn[4:],
        [InlineKeyboardButton(text=f"➡️ Davom etish ({len(selected)} kun)", callback_data="day:ok")]])


def days_question(u: dict) -> str:
    if u.get("gym"):
        return ("🏋️ <b>Haftaning qaysi kunlari sport zalga borasiz?</b>\n\n"
                f"Haftasiga {GYM_DAYS_NEEDED} kun tavsiya qilinadi (masalan Du, Chor, Ju). "
                "Kunlarni belgilab «Davom etish»ni bosing:")
    return ("🏠 <b>Uyda mashq qilamiz.</b> Haftaning qaysi kunlari mashq qilasiz?\n\n"
            f"Haftasiga {GYM_DAYS_NEEDED} kun tavsiya qilinadi. Kunlarni belgilab «Davom etish»ni bosing:")


@dp.message(CommandStart())
async def start(msg: Message, state: FSMContext):
    await state.clear()
    old = USERS.get(str(msg.from_user.id), {})
    USERS[str(msg.from_user.id)] = {"wake_time": old.get("wake_time", DEFAULT_WAKE),
                                    "history": old.get("history", [])}
    user(msg.from_user.id)
    save()
    await msg.answer(
        f"Assalomu alaykum, {html.escape(msg.from_user.first_name or '')}! 💪\n\n"
        "Men sizga <b>vazn yig'ish</b> yoki <b>vazn tashlash</b>da yordam beraman:\n"
        "📊 kunlik kaloriya va oqsil me'yoringizni hisoblayman\n"
        "🍽 har kuni boshqa, arzon va mazali ratsion tuzaman (grammlari bilan)\n"
        "⏰ uyg'onish, ovqat, suv va mashq vaqtini eslatib turaman\n"
        "⚖️ har hafta vazningizni so'rab, rejani moslab boraman\n\n"
        "Boshlash uchun bir nechta savol beraman 👇", parse_mode="HTML")
    await msg.answer("👤 <b>1. Jinsingiz?</b>", parse_mode="HTML",
                     reply_markup=kb([[("👨 Erkak", "sex:m"), ("👩 Ayol", "sex:f")]]))


@dp.callback_query(F.data.startswith("sex:"))
async def got_sex(cb: CallbackQuery, state: FSMContext):
    u = user(cb.from_user.id)
    u["sex"] = cb.data.split(":")[1]
    save()
    await cb.message.edit_text(f"👤 Jins: <b>{'Erkak' if u['sex'] == 'm' else 'Ayol'}</b>", parse_mode="HTML")
    await cb.message.answer("🎂 <b>2. Yoshingiz nechada?</b> (masalan <code>20</code>)", parse_mode="HTML")
    await state.set_state(Setup.age)
    await cb.answer()


@dp.message(Setup.age)
async def got_age(msg: Message, state: FSMContext):
    a = parse_num(msg.text)
    if a is None or not 10 <= a <= 90:
        await msg.answer("Yoshni raqam bilan yozing, masalan <code>20</code>", parse_mode="HTML")
        return
    user(msg.from_user.id)["age"] = int(a)
    save()
    await msg.answer("📏 <b>3. Bo'yingiz necha sm?</b> (masalan <code>175</code>)", parse_mode="HTML")
    await state.set_state(Setup.height)


@dp.message(Setup.height)
async def got_height(msg: Message, state: FSMContext):
    h = parse_num(msg.text)
    if h is not None and 1.2 <= h <= 2.3:     # metrda yozilgan bo'lsa
        h *= 100
    if h is None or not 120 <= h <= 230:
        await msg.answer("Bo'yni santimetrda yozing, masalan <code>175</code>", parse_mode="HTML")
        return
    user(msg.from_user.id)["height"] = round(h)
    save()
    await msg.answer("⚖️ <b>4. Hozirgi vazningiz necha kg?</b> (masalan <code>62.5</code>)", parse_mode="HTML")
    await state.set_state(Setup.weight)


@dp.message(Setup.weight)
async def got_weight(msg: Message, state: FSMContext):
    w = parse_num(msg.text)
    if w is None or not 30 <= w <= 250:
        await msg.answer("Vaznni kilogrammda yozing, masalan <code>62.5</code>", parse_mode="HTML")
        return
    u = user(msg.from_user.id)
    u["weight"] = round(w, 1)
    u["history"] = [[datetime.now(TZ).strftime("%Y-%m-%d"), u["weight"]]]
    save()
    await state.clear()
    await msg.answer("🎯 <b>5. Maqsadingiz qanday?</b>", parse_mode="HTML",
                     reply_markup=kb([[("📈 Vazn yig'ish", "goal:gain")],
                                      [("📉 Vazn tashlash", "goal:lose")],
                                      [("⚖️ Vaznni saqlash, sog'lom ovqatlanish", "goal:keep")]]))


@dp.callback_query(F.data.startswith("goal:"))
async def got_goal(cb: CallbackQuery, state: FSMContext):
    u = user(cb.from_user.id)
    if not u.get("weight"):
        await cb.answer("Avval /start bosing", show_alert=True)
        return
    u["goal"] = cb.data.split(":")[1]
    u["adj"] = 0
    save()
    await cb.message.edit_text(f"🎯 Maqsad: <b>{N.GOAL_NAME[u['goal']]}</b>", parse_mode="HTML")
    await cb.message.answer("🏋️ <b>6. Sport zalga bora olasizmi?</b>", parse_mode="HTML",
                            reply_markup=kb([[("✅ Ha, bora olaman", "gymq:1")],
                                             [("🏠 Yo'q, uyda mashq qilaman", "gymq:0")]]))
    await cb.answer()


@dp.callback_query(F.data.startswith("gymq:"))
async def got_gym(cb: CallbackQuery, state: FSMContext):
    u = user(cb.from_user.id)
    u["gym"] = cb.data.endswith("1")
    save()
    await cb.message.edit_text("🏋️ " + ("Zalga boraman" if u["gym"] else "Uyda mashq qilaman"))
    await cb.message.answer(
        "🚫 <b>7. Yoqtirmaydigan yoki allergiya beradigan mahsulotingiz bormi?</b>\n"
        "Vergul bilan yozing (masalan: <code>baliq, sut, yong'oq</code>) — ularni menyuga qo'shmayman.",
        parse_mode="HTML", reply_markup=kb([[("✅ Yo'q, hammasini yeyman", "dis:none")]]))
    await state.set_state(Setup.dislikes)
    await cb.answer()


async def after_dislikes(msg: Message, uid: int, state: FSMContext):
    u = user(uid)
    await state.clear()
    await msg.answer(plan_text(u), parse_mode="HTML")
    u["gym_days"] = []
    save()
    await msg.answer(days_question(u), parse_mode="HTML", reply_markup=days_kb([]))


@dp.callback_query(F.data == "dis:none")
async def no_dislikes(cb: CallbackQuery, state: FSMContext):
    user(cb.from_user.id)["dislikes"] = ""
    save()
    await cb.message.edit_text("🍽 Cheklov yo'q — hamma taomlar menyuda.")
    await cb.answer()
    await after_dislikes(cb.message, cb.from_user.id, state)


@dp.message(Setup.dislikes)
async def got_dislikes(msg: Message, state: FSMContext):
    text = (msg.text or "").strip()
    u = user(msg.from_user.id)
    u["dislikes"] = "" if text.lower() in ("yo'q", "yoq", "-", "yo‘q") else text[:200]
    save()
    if u["dislikes"]:
        await msg.answer(f"✅ Menyuga qo'shilmaydi: <b>{html.escape(u['dislikes'])}</b>", parse_mode="HTML")
    await after_dislikes(msg, msg.from_user.id, state)


@dp.message(Command("kunlar"))
async def change_days(msg: Message, state: FSMContext):
    await state.clear()
    u = user(msg.from_user.id)
    if not u.get("goal"):
        await msg.answer("Avval /start bosib anketani to'ldiring.")
        return
    await msg.answer(days_question(u), parse_mode="HTML", reply_markup=days_kb(u["gym_days"]))


@dp.callback_query(F.data.startswith("day:"))
async def day_toggle(cb: CallbackQuery, state: FSMContext):
    u = user(cb.from_user.id)
    val = cb.data.split(":")[1]
    if val == "ok":
        if not u["gym_days"]:
            await cb.answer("Kamida bitta kunni tanlang", show_alert=True)
            return
        u["gym_days"].sort()
        save()
        await cb.message.edit_text(f"✅ Mashq kunlari: <b>{', '.join(DAYS[d] for d in u['gym_days'])}</b>",
                                   parse_mode="HTML")
        q = "zalga soat nechada borasiz?" if u.get("gym") else "uyda soat nechada mashq qilasiz?"
        await cb.message.answer(f"🕐 <b>{q.capitalize()}</b>\nVaqtni yozing, masalan: <code>17:30</code>",
                                parse_mode="HTML")
        await state.set_state(Setup.gym_time)
        await cb.answer()
        return
    d = int(val)
    if d in u["gym_days"]:
        u["gym_days"].remove(d)
    else:
        u["gym_days"].append(d)
    await cb.message.edit_reply_markup(reply_markup=days_kb(u["gym_days"]))
    if len(u["gym_days"]) > GYM_DAYS_NEEDED + 1:
        await cb.answer("Mushak dam olishi ham kerak — 3–4 kun yetarli 🙂")
    else:
        await cb.answer()


@dp.message(Command("vaqt"))
async def change_gym_time(msg: Message, state: FSMContext):
    await msg.answer("🕐 Mashq soat nechada? (masalan <code>18:00</code>)", parse_mode="HTML")
    await state.set_state(Setup.gym_time)


@dp.message(Setup.gym_time)
async def got_gym_time(msg: Message, state: FSMContext):
    t = parse_time(msg.text)
    if not t:
        await msg.answer("Tushunmadim 🙂 Vaqtni shunday yozing: <code>17:30</code>", parse_mode="HTML")
        return
    u = user(msg.from_user.id)
    first_setup = u["gym_time"] is None
    u["gym_time"] = t
    save()
    remind = GYM_REMIND_MIN if u.get("gym") else HOME_REMIND_MIN
    await msg.answer(f"✅ Mashq vaqti: <b>{t}</b>. Har mashq kuni soat "
                     f"<b>{hm_shift(t, -remind)}</b> da eslataman.", parse_mode="HTML")
    if first_setup:
        await msg.answer(f"⏰ <b>Ertalab soat nechada uyg'otay?</b>\n"
                         f"Masalan <code>06:30</code> yoki <code>{u['wake_time']}</code>", parse_mode="HTML")
        await state.set_state(Setup.wake_time)
    else:
        await state.clear()
        await msg.answer(schedule_text(u), parse_mode="HTML")


@dp.message(Command("uygonish"))
async def change_wake(msg: Message, state: FSMContext):
    await msg.answer("⏰ Ertalab soat nechada uyg'otay? (masalan <code>06:30</code>)", parse_mode="HTML")
    await state.set_state(Setup.wake_time)


@dp.message(Setup.wake_time)
async def got_wake(msg: Message, state: FSMContext):
    t = parse_time(msg.text)
    if not t:
        await msg.answer("Tushunmadim 🙂 Vaqtni shunday yozing: <code>07:00</code>", parse_mode="HTML")
        return
    u = user(msg.from_user.id)
    u["wake_time"] = t
    save()
    await state.clear()
    if not u.get("goal"):
        await msg.answer(f"✅ Uyg'onish vaqti: {t}")
        return
    await msg.answer("🎉 <b>Hammasi tayyor!</b> Bugundan boshlab eslatib turaman.", parse_mode="HTML")
    await msg.answer(schedule_text(u), parse_mode="HTML")
    await msg.answer(ration_text(u, datetime.now(TZ).weekday()), parse_mode="HTML")


# ---------------- ma'lumot buyruqlari ----------------
async def need_setup(msg: Message, u: dict) -> bool:
    if not ready(u):
        await msg.answer("Avval /start bosib anketani oxirigacha to'ldiring 🙂")
        return True
    return False


@dp.message(Command("ratsion"))
async def cmd_ration(msg: Message):
    u = user(msg.from_user.id)
    if await need_setup(msg, u):
        return
    await msg.answer(ration_text(u, datetime.now(TZ).weekday()), parse_mode="HTML")


@dp.message(Command("hafta"))
async def cmd_week(msg: Message):
    u = user(msg.from_user.id)
    if await need_setup(msg, u):
        return
    await msg.answer(week_text(u), parse_mode="HTML")


@dp.message(Command("reja"))
async def cmd_plan(msg: Message):
    u = user(msg.from_user.id)
    if await need_setup(msg, u):
        return
    await msg.answer(plan_text(u), parse_mode="HTML")


@dp.message(Command("jadval"))
async def show_schedule(msg: Message):
    u = user(msg.from_user.id)
    if await need_setup(msg, u):
        return
    await msg.answer(schedule_text(u), parse_mode="HTML")


def kind_for(u: dict, date_key: str) -> str:
    if date_key not in u["today_type"]:
        u["today_type"] = {date_key: "A" if u["sessions"] % 2 == 0 else "B"}
    return u["today_type"][date_key]


@dp.message(Command("bugun"))
async def today(msg: Message):
    u = user(msg.from_user.id)
    if await need_setup(msg, u):
        return
    now = datetime.now(TZ)
    wd = now.weekday()
    times = meal_times(u)
    t = [f"📅 <b>Bugun — {DAYS[wd]}</b>\n", f"⏰ {u['wake_time']} — uyg'onish + badantarbiya"]
    for slot, meal, rows, kcal, pr in N.day_plan(u, wd):
        t.append(f"{N.SLOT_TITLE[slot][:2]} {times[slot]} — {meal.name} (≈{kcal} kkal)")
    if wd in u["gym_days"]:
        kind = kind_for(u, now.strftime("%Y-%m-%d"))
        save()
        place = "zal" if u.get("gym") else "uyda mashq"
        t.append(f"🏋️ {u['gym_time']} — {place}, <b>{kind} kuni</b>")
    else:
        t.append("🏋️ Bugun mashq yo'q — dam oling 😌")
    t.append("\nGrammlari bilan: /ratsion")
    await msg.answer("\n".join(t), parse_mode="HTML")


# ---------------- tortilish ----------------
@dp.message(Command("vazn"))
async def cmd_weight(msg: Message, state: FSMContext):
    u = user(msg.from_user.id)
    if await need_setup(msg, u):
        return
    await msg.answer("⚖️ Bugungi vazningizni yozing (kg), masalan <code>63.2</code>", parse_mode="HTML")
    await state.set_state(Setup.weigh)


def adjust_after_weigh(u: dict, new_w: float) -> str:
    """Haftalik o'zgarishga qarab kaloriyani moslaydi. Matn ko'rinishidagi xulosa qaytaradi."""
    today = datetime.now(TZ).date()
    hist = u["history"]
    prev = None
    for d, w in reversed(hist):
        days = (today - datetime.strptime(d, "%Y-%m-%d").date()).days
        if days >= 5:
            prev = (days, w)
            break
    hist.append([today.strftime("%Y-%m-%d"), new_w])
    u["history"] = hist[-30:]
    u["weight"] = new_w
    if not prev:
        return "Natija saqlandi. Kaloriya keyingi haftadan boshlab moslanadi."
    days, w0 = prev
    last = u.get("last_adj")
    if last and (today - datetime.strptime(last, "%Y-%m-%d").date()).days < 5:
        sign = "+" if new_w - w0 >= 0 else ""
        return (f"{days} kunda o'zgarish: <b>{sign}{new_w - w0:.1f} kg</b>.\n"
                "Kaloriya shu hafta allaqachon moslangan — keyingi tortilishda yana ko'rib chiqaman.")
    u["last_adj"] = today.strftime("%Y-%m-%d")
    weekly = (new_w - w0) * 7 / days
    goal = N.calc_plan(u)["goal"]
    adj, msg = u.get("adj", 0), ""
    if goal == "gain":
        if weekly < 0.15:
            adj += 150
            msg = "Vazn deyarli qo'shilmadi — kunlik kaloriyani <b>+150 kkal</b> oshirdim."
        elif weekly > 0.6:
            adj -= 100
            msg = "Vazn juda tez oshyapti (yog' ko'payishi mumkin) — kaloriyani <b>100 kkal</b> kamaytirdim."
        else:
            msg = "Zo'r tezlik! Shunday davom etamiz 💪"
    elif goal == "lose":
        if weekly < -1.0 and len(hist) <= 2:
            msg = ("Birinchi haftada tez ozish normal — asosan organizmdagi ortiqcha suv chiqadi. "
                   "Kaloriyani hozircha o'zgartirmayman.")
        elif weekly < -1.0:
            adj += 150
            msg = "Juda tez ozyapsiz — bu mushak va sog'liq uchun zararli. Kaloriyani <b>+150 kkal</b> oshirdim."
        elif weekly > -0.2:
            adj -= 100
            msg = ("Vazn deyarli kamaymadi — kaloriyani <b>100 kkal</b> kamaytirdim. "
                   "Yog' va shirinliklarni o'lchab yeyishni tekshiring, qadamni ko'paytiring.")
        else:
            msg = "Zo'r tezlik! Shunday davom etamiz 💪"
    else:
        if weekly > 0.4:
            adj -= 100
            msg = "Vazn oshyapti — kaloriyani <b>100 kkal</b> kamaytirdim."
        elif weekly < -0.4:
            adj += 100
            msg = "Vazn kamayyapti — kaloriyani <b>100 kkal</b> oshirdim."
        else:
            msg = "Vazn barqaror — ajoyib! ✅"
    u["adj"] = max(-500, min(500, adj))
    sign = "+" if new_w - w0 >= 0 else ""
    return f"{days} kunda o'zgarish: <b>{sign}{new_w - w0:.1f} kg</b>.\n{msg}"


async def process_weight(msg: Message, w: float):
    u = user(msg.from_user.id)
    u["await_weight"] = False
    before = N.calc_plan(u)["goal"]
    summary = adjust_after_weigh(u, round(w, 1))
    save()
    p = N.calc_plan(u)
    t = f"✅ Vazn: <b>{w:g} kg</b>\n{summary}\n\n🔥 Yangi kunlik me'yor: <b>{p['kcal']} kkal</b>, oqsil {p['protein']} g"
    if p["goal"] != before:
        t += "\n\n⚠️ " + " ".join(p["notes"])
    first = u["history"][0][1]
    t += f"\n📈 Boshlanishdan beri: {u['weight'] - first:+.1f} kg"
    await msg.answer(t, parse_mode="HTML")


@dp.message(Setup.weigh)
async def got_weigh(msg: Message, state: FSMContext):
    w = parse_num(msg.text)
    if w is None or not 30 <= w <= 250:
        await msg.answer("Vaznni kilogrammda yozing, masalan <code>63.2</code>", parse_mode="HTML")
        return
    await state.clear()
    await process_weight(msg, w)


@dp.message(Command("stop"))
async def stop(msg: Message, state: FSMContext):
    await state.clear()
    USERS.pop(str(msg.from_user.id), None)
    save()
    await msg.answer("Eslatmalar to'xtatildi. Qayta boshlash uchun /start bosing.")


@dp.message(Command("id"))
async def cmd_id(msg: Message):
    await msg.answer(f"Bu chat ID: <code>{msg.chat.id}</code>", parse_mode="HTML")


@dp.message(StateFilter(None), F.text)
async def free_text(msg: Message):
    u = user(msg.from_user.id)
    w = parse_num(msg.text)
    if u.get("await_weight") and w is not None and 30 <= w <= 250:
        await process_weight(msg, w)
        return
    if not ready(u):
        await msg.answer("Boshlash uchun /start bosing 🙂")
    else:
        await msg.answer("Buyruqlar: /ratsion, /hafta, /reja, /vazn, /bugun, /jadval")


# ---------------- eslatmalarni yuboruvchi sikl ----------------
async def send_once(uid: str, u: dict, key: str, text: str):
    if u["sent"].get(key) or not text:
        return
    u["sent"][key] = True
    save()
    try:
        await bot.send_message(int(uid), text, parse_mode="HTML")
    except Exception as e:
        logging.warning("Xabar yuborilmadi %s: %s", uid, e)


async def tick(now: datetime):
    hm, dk, wd = now.strftime("%H:%M"), now.strftime("%Y-%m-%d"), now.weekday()
    for uid in list(USERS):
        u = user(uid)
        if not ready(u):
            continue
        u["sent"] = {k: v for k, v in u["sent"].items() if k.startswith(dk)}
        goal = N.calc_plan(u)["goal"]
        times = meal_times(u)

        if hm == u["wake_time"]:
            await send_once(uid, u, f"{dk}:wake", wake_text(u, wd))
        for slot in N.SHARES[goal]:
            if hm == times[slot]:
                await send_once(uid, u, f"{dk}:{slot}", meal_text(u, slot, wd))
        if hm in WATER_TIMES:
            await send_once(uid, u, f"{dk}:water{hm}", water_text(u))
        if wd in u["gym_days"]:
            remind = GYM_REMIND_MIN if u.get("gym") else HOME_REMIND_MIN
            if hm == hm_shift(u["gym_time"], -remind) and not u["sent"].get(f"{dk}:gym"):
                kind = kind_for(u, dk)
                u["sessions"] += 1
                await send_once(uid, u, f"{dk}:gym", workout_text(u, kind))
        if wd == WEIGH_DAY and hm == WEIGH_TIME and not u["sent"].get(f"{dk}:weigh"):
            u["await_weight"] = True
            await send_once(uid, u, f"{dk}:weigh",
                            "⚖️ <b>Haftalik tortilish vaqti!</b>\n\nOch qoringa tortilib, vazningizni "
                            "shu yerga yozing, masalan <code>63.2</code>.\n"
                            "Natijaga qarab kaloriyangizni moslab beraman.")


async def scheduler():
    while True:
        try:
            await tick(datetime.now(TZ))
        except Exception:
            logging.exception("Eslatma siklida xato")
        await asyncio.sleep(20)


async def health(request):
    return web.Response(text="ok")


async def start_web():
    """Render bepul tarifi uchun: port ochiq bo'lishi va UptimeRobot /health ni tekshirib turishi kerak."""
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.environ.get("PORT", 10000))).start()


async def main():
    await start_web()
    await restore_backup()
    asyncio.create_task(scheduler())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
