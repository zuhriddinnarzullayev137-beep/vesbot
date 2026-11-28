"""
"Ves yig'amz" Telegram boti (@Vesyigamz_bot)
Vazn olish rejasi asosida har kuni eslatadi:
  ⏰ uyg'onish + ertalabki badantarbiya (har kuni)
  🍳 nonushta (har kuni)
  🍽 tushlik (har kuni)
  🌙 kechki ovqat (har kuni)
  🏋️ sport zal — tanlangan 3 kunda, borishdan 1 soat oldin
Zal kunlari va vaqtini foydalanuvchi /start da o'zi belgilaydi.

Ishga tushirish:  pip install -r requirements.txt  ->  python bot.py
"""
import asyncio
import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (CallbackQuery, InlineKeyboardButton,
                           InlineKeyboardMarkup, Message)

# ===================== SOZLAMALAR =====================
BOT_TOKEN = os.environ["BOT_TOKEN"]   # token Render'dagi Environment bo'limida saqlanadi
TZ = ZoneInfo("Asia/Tashkent")
DEFAULT_WAKE = "07:00"       # uyg'onish (foydalanuvchi o'zgartira oladi)
BREAKFAST_AFTER_MIN = 30     # uyg'ongandan necha daqiqa keyin nonushta
LUNCH_TIME = "14:00"
DINNER_TIME = "20:00"
GYM_REMIND_MIN = 60          # zaldan necha daqiqa oldin eslatish
GYM_DAYS_NEEDED = 3          # rejada haftasiga 3 kun
DATA_FILE = Path(__file__).with_name("users.json")
# ======================================================

DAYS = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"]
DAYS_SHORT = ["Du", "Se", "Chor", "Pay", "Ju", "Sha", "Ya"]

LUNCH_MENU = {
    0: "Grechka + tovuq go'shti + salat",
    1: "Osh (o'rtacha likopcha) + achchiq-chuchuk",
    2: "Makaron + mol go'shti (qiyma)",
    3: "Guruch + baliq yoki tovuq",
    4: "Lag'mon",
    5: "Manti (5–6 dona) + qatiq",
    6: "Osh yoki somsa (2 dona) + salat",
}
DINNER_MENU = {
    0: "Mastava + non",
    1: "3 tuxumli omlet + non + sabzavot",
    2: "Mosh xo'rda + qatiq",
    3: "Dimlama",
    4: "Tvorog + 2 tuxum + non + salat",
    5: "Sho'rva (go'shtli)",
    6: "No'xat sho'rak + non",
}

WORKOUT = {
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

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
bot = Bot(BOT_TOKEN)
dp = Dispatcher()


# ---------------- ma'lumotlarni saqlash ----------------
def load() -> dict:
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return {}


def save() -> None:
    DATA_FILE.write_text(json.dumps(USERS, ensure_ascii=False, indent=2), encoding="utf-8")


USERS = load()


def user(uid) -> dict:
    u = USERS.setdefault(str(uid), {})
    u.setdefault("gym_days", [])
    u.setdefault("gym_time", None)
    u.setdefault("wake_time", DEFAULT_WAKE)
    u.setdefault("sessions", 0)     # A/B navbati uchun
    u.setdefault("sent", {})
    u.setdefault("today_type", {})
    return u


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


# ---------------- eslatma matnlari ----------------
def wake_text(u: dict, wd: int) -> str:
    gym = wd in u["gym_days"]
    t = ("⏰ <b>Xayrli tong! Turish vaqti bo'ldi</b> ☀️\n\n"
         "Avval 1 stakan iliq suv iching 💧\n\n"
         "🤸 <b>Ertalabki badantarbiya (10 daqiqa)</b>\n"
         "1. Bo'yin va yelkani aylantirish — 1 daqiqa\n"
         "2. Qo'llarni aylantirish, oldinga-orqaga — 1 daqiqa\n"
         "3. Joyida yurish, tizzani ko'tarib — 2 daqiqa\n"
         "4. O'tirib-turish (yuksiz) — 2 × 12\n"
         "5. Devorga tayanib otjimaniye — 2 × 10\n"
         "6. Dumba ko'prigi (yerda yotib) — 2 × 12\n"
         "7. Cho'zilish: oyoq va bel — 2 daqiqa\n\n"
         "Yengil bajaring, terlab charchamang — kuch zal uchun kerak 💪")
    if gym:
        t += f"\n\n🏋️ Bugun <b>zal kuni</b> — soat {u['gym_time']} da."
    return t


def breakfast_text() -> str:
    return ("🍳 <b>Nonushta vaqti!</b> (≈650 kkal)\n\n"
            "• 60 g suli bo'tqasi 250 ml sutda + 1 osh qoshiq asal\n"
            "• 2 dona qaynatilgan tuxum\n"
            "• Choy (shakarsiz yoki 1 qoshiq shakar bilan)\n\n"
            "Nonushtani o'tkazib yubormang — vazn olishning asosi kunlik kaloriya!\n"
            "🎒 Universitetga banan + yong'oq yoki qatiq olib oling.")


def lunch_text(wd: int) -> str:
    return (f"🍽 <b>Tushlik vaqti! ({DAYS[wd]})</b> (≈800 kkal)\n\n"
            f"Bugungi menyu: <b>{LUNCH_MENU[wd]}</b>\n\n"
            "• Asosiy taom — o'rtacha likopcha\n"
            "• Go'sht, tovuq yoki baliq ≈150 g (oqsil — eng muhimi)\n"
            "• Pomidor-bodring salati + 1 choy qoshiq yog'\n"
            "• ½ dona non\n\n"
            "💧 Ovqatdan oldin ko'p choy/suv ichmang — ishtaha pasayadi.")


def dinner_text(wd: int, gym_today: bool) -> str:
    t = (f"🌙 <b>Kechki ovqat vaqti! ({DAYS[wd]})</b> (≈550 kkal)\n\n"
         f"Bugungi menyu: <b>{DINNER_MENU[wd]}</b>\n"
         "yoki: tovuq + makaron + salat\n\n"
         "🥛 Uxlashdan oldin 1 stakan kefir yoki sut (+ 2–3 dona o'rik qoqi)\n"
         "😴 Kamida 7–8 soat uxlang — mushak uyquda o'sadi.")
    if gym_today:
        t += "\n\n✅ Bugun zal bo'ldi — kechki ovqatda oqsilni ko'proq yeng!"
    return t


def gym_text(kind: str, gym_time: str) -> str:
    lines = [f"🏋️ <b>Zalga 1 soat qoldi! (soat {gym_time})</b>\n",
             "🍶 <b>Hozir tamaddi qiling:</b> 150 g tvorog + 1 qoshiq asal yoki mayiz, "
             "1 tilim non yoki 1 olma.\n🎒 Forma va suv idishini oling (bugun +0,5 l suv).\n",
             f"📋 <b>Bugungi mashg'ulot — {kind} kuni</b>",
             "Boshida 5–10 daqiqa yengil yugurish yoki velotrenajer.\n"]
    for i, (name, sets, note) in enumerate(WORKOUT[kind], 1):
        lines.append(f"{i}. <b>{name}</b> — {sets}\n    <i>{note}</i>")
    lines.append("\n⏱ Yondashuvlar orasida 60–90 soniya dam.\n"
                 "📈 Oxirgi 2 takror qiyin bo'lsin, texnika buzilmasin.\n"
                 "🚫 40+ daqiqa uzoq kardio qilmang.\n"
                 "🍗 Zaldan keyin 1 soat ichida oqsilli ovqat yeng.")
    return "\n".join(lines)


def schedule_text(u: dict) -> str:
    wake = u["wake_time"]
    lines = ["🗓 <b>Sizning haftalik jadvalingiz</b>\n",
             f"Har kuni:\n⏰ {wake} — uyg'onish + badantarbiya\n"
             f"🍳 {hm_shift(wake, BREAKFAST_AFTER_MIN)} — nonushta\n"
             f"🍽 {LUNCH_TIME} — tushlik\n🌙 {DINNER_TIME} — kechki ovqat\n"]
    for d in range(7):
        gym = ""
        if d in u["gym_days"] and u["gym_time"]:
            gym = f"\n    🏋️ zal {u['gym_time']} (eslatma {hm_shift(u['gym_time'], -GYM_REMIND_MIN)} da)"
        lines.append(f"<b>{DAYS[d]}</b>\n    🍽 {LUNCH_MENU[d]}\n    🌙 {DINNER_MENU[d]}{gym}")
    lines.append("\nZal mashg'ulotlari navbat bilan almashadi: A → B → A → B …\n\n"
                 "/bugun — bugungi reja\n/kunlar — zal kunlarini o'zgartirish\n"
                 "/vaqt — zal vaqtini o'zgartirish\n/uygonish — uyg'onish vaqtini o'zgartirish\n"
                 "/stop — eslatmalarni to'xtatish")
    return "\n".join(lines)


# ---------------- sozlash suhbati ----------------
class Setup(StatesGroup):
    gym_time = State()
    wake_time = State()


def days_kb(selected: list) -> InlineKeyboardMarkup:
    btn = [InlineKeyboardButton(text=("✅ " if i in selected else "") + DAYS_SHORT[i],
                                callback_data=f"day:{i}") for i in range(7)]
    return InlineKeyboardMarkup(inline_keyboard=[
        btn[:4], btn[4:],
        [InlineKeyboardButton(text=f"➡️ Davom etish ({len(selected)}/{GYM_DAYS_NEEDED})",
                              callback_data="day:ok")]])


DAYS_QUESTION = ("🏋️ <b>1-savol: haftaning qaysi kunlari sport zalga borasiz?</b>\n\n"
                 f"Rejada haftasiga {GYM_DAYS_NEEDED} kun mashg'ulot bor. "
                 "Kunlarni tanlang (masalan, Du, Chor, Ju) va «Davom etish»ni bosing:")


@dp.message(CommandStart())
async def start(msg: Message, state: FSMContext):
    await state.clear()
    u = user(msg.from_user.id)
    u["gym_days"] = []
    save()
    await msg.answer(
        f"Assalomu alaykum, {msg.from_user.first_name}! 💪\n\n"
        "Men sizning vazn olish rejangiz bo'yicha yordamchingizman. Har kuni:\n"
        "⏰ ertalab uyg'otaman va badantarbiyani eslataman\n"
        "🍳 nonushta, 🍽 tushlik, 🌙 kechki ovqat vaqtini aytaman\n"
        "🏋️ zalga borishingizdan 1 soat oldin eslataman\n\n"
        "Boshlash uchun bir nechta savol beraman 👇", parse_mode="HTML")
    await msg.answer(DAYS_QUESTION, parse_mode="HTML", reply_markup=days_kb([]))


@dp.message(Command("kunlar"))
async def change_days(msg: Message, state: FSMContext):
    await state.clear()
    u = user(msg.from_user.id)
    await msg.answer(DAYS_QUESTION, parse_mode="HTML", reply_markup=days_kb(u["gym_days"]))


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
        await cb.message.edit_text(f"✅ Zal kunlari: <b>{', '.join(DAYS[d] for d in u['gym_days'])}</b>",
                                   parse_mode="HTML")
        await cb.message.answer("🕐 <b>2-savol: zalga soat nechada borasiz?</b>\n"
                                "Vaqtni yozing, masalan: <code>17:30</code>", parse_mode="HTML")
        await state.set_state(Setup.gym_time)
        await cb.answer()
        return
    d = int(val)
    if d in u["gym_days"]:
        u["gym_days"].remove(d)
    else:
        u["gym_days"].append(d)
    await cb.message.edit_reply_markup(reply_markup=days_kb(u["gym_days"]))
    if len(u["gym_days"]) > GYM_DAYS_NEEDED:
        await cb.answer(f"Rejada {GYM_DAYS_NEEDED} kun tavsiya qilinadi — mushak dam olishi ham kerak 🙂")
    else:
        await cb.answer()


@dp.message(Command("vaqt"))
async def change_gym_time(msg: Message, state: FSMContext):
    await msg.answer("🕐 Zalga soat nechada borasiz? (masalan <code>18:00</code>)", parse_mode="HTML")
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
    await msg.answer(f"✅ Zal vaqti: <b>{t}</b>. Har zal kuni soat "
                     f"<b>{hm_shift(t, -GYM_REMIND_MIN)}</b> da eslataman.", parse_mode="HTML")
    if first_setup:
        await msg.answer(f"⏰ <b>3-savol: ertalab soat nechada uyg'otay?</b>\n"
                         f"Masalan <code>06:30</code>. Rejadagidek {DEFAULT_WAKE} bo'lsa, "
                         f"<code>{DEFAULT_WAKE}</code> deb yozing.", parse_mode="HTML")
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
    await msg.answer("🎉 Hammasi tayyor! Ertadan boshlab eslatib turaman.", parse_mode="HTML")
    await msg.answer(schedule_text(u), parse_mode="HTML")


def kind_for(u: dict, date_key: str) -> str:
    if date_key not in u["today_type"]:
        u["today_type"] = {date_key: "A" if u["sessions"] % 2 == 0 else "B"}
    return u["today_type"][date_key]


@dp.message(Command("bugun"))
async def today(msg: Message):
    u = user(msg.from_user.id)
    now = datetime.now(TZ)
    wd = now.weekday()
    w = u["wake_time"]
    t = (f"📅 <b>Bugun — {DAYS[wd]}</b>\n\n"
         f"⏰ {w} — uyg'onish + badantarbiya\n"
         f"🍳 {hm_shift(w, BREAKFAST_AFTER_MIN)} — nonushta\n"
         f"🍽 {LUNCH_TIME} — {LUNCH_MENU[wd]}\n"
         f"🌙 {DINNER_TIME} — {DINNER_MENU[wd]}\n")
    if wd in u["gym_days"] and u["gym_time"]:
        kind = kind_for(u, now.strftime("%Y-%m-%d"))
        save()
        t += f"🏋️ {u['gym_time']} — zal, <b>{kind} kuni</b>"
    else:
        t += "🏋️ Bugun zal yo'q — dam oling 😌"
    await msg.answer(t, parse_mode="HTML")


@dp.message(Command("jadval"))
async def show_schedule(msg: Message):
    await msg.answer(schedule_text(user(msg.from_user.id)), parse_mode="HTML")


@dp.message(Command("stop"))
async def stop(msg: Message, state: FSMContext):
    await state.clear()
    USERS.pop(str(msg.from_user.id), None)
    save()
    await msg.answer("Eslatmalar to'xtatildi. Qayta boshlash uchun /start bosing.")


# ---------------- eslatmalarni yuboruvchi sikl ----------------
async def send_once(uid: str, u: dict, key: str, text: str):
    if u["sent"].get(key):
        return
    u["sent"][key] = True
    save()
    try:
        await bot.send_message(int(uid), text, parse_mode="HTML")
    except Exception as e:
        logging.warning("Xabar yuborilmadi %s: %s", uid, e)


async def scheduler():
    while True:
        now = datetime.now(TZ)
        hm, dk, wd = now.strftime("%H:%M"), now.strftime("%Y-%m-%d"), now.weekday()
        for uid in list(USERS):
            u = user(uid)
            if not u["gym_time"]:        # sozlash tugamagan
                continue
            u["sent"] = {k: v for k, v in u["sent"].items() if k.startswith(dk)}
            gym_today = wd in u["gym_days"]

            if hm == u["wake_time"]:
                await send_once(uid, u, f"{dk}:wake", wake_text(u, wd))
            if hm == hm_shift(u["wake_time"], BREAKFAST_AFTER_MIN):
                await send_once(uid, u, f"{dk}:breakfast", breakfast_text())
            if hm == LUNCH_TIME:
                await send_once(uid, u, f"{dk}:lunch", lunch_text(wd))
            if hm == DINNER_TIME:
                await send_once(uid, u, f"{dk}:dinner", dinner_text(wd, gym_today))
            if gym_today and hm == hm_shift(u["gym_time"], -GYM_REMIND_MIN):
                if not u["sent"].get(f"{dk}:gym"):
                    kind = kind_for(u, dk)
                    u["sessions"] += 1
                    await send_once(uid, u, f"{dk}:gym", gym_text(kind, u["gym_time"]))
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
    asyncio.create_task(scheduler())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
