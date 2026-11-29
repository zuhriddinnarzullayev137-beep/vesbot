"""
Ovqatlanish bazasi va hisob-kitoblar.
Mahsulotlar — O'zbekistonda har bir bozorda topiladigan, o'rtacha narxdagi narsalar.
Qiymatlar 100 g uchun (pishgan/tayyor holda, agar boshqacha yozilmagan bo'lsa).
"""
from dataclasses import dataclass


@dataclass
class Ing:
    name: str
    kcal: float
    p: float          # oqsil
    f: float          # yog'
    c: float          # uglevod
    unit: int = 0     # 1 dona necha gramm (0 — gramda o'lchanadi)
    unit_name: str = "dona"
    kw: tuple = ()    # "yoqtirmayman" ro'yxati uchun kalit so'zlar


ING = {
    "suli":      Ing("Suli yormasi (quruq)", 370, 13, 7, 60, kw=("suli", "gerkules", "ovsyan")),
    "sut":       Ing("Sut 2,5%", 52, 3, 2.5, 4.7, kw=("sut", "laktoz")),
    "tuxum":     Ing("Tuxum", 155, 13, 11, 1, unit=55, kw=("tuxum",)),
    "non":       Ing("Non", 265, 8.5, 2, 53, kw=("non", "gluten", "bug'doy")),
    "un":        Ing("Un", 340, 10, 1, 72, kw=("un", "gluten", "bug'doy")),
    "guruch":    Ing("Guruch (pishgan)", 130, 2.7, 0.3, 28, kw=("guruch",)),
    "grechka":   Ing("Grechka (pishgan)", 110, 4, 1, 21, kw=("grechka",)),
    "makaron":   Ing("Makaron (pishgan)", 150, 5.5, 1, 30, kw=("makaron", "lag'mon", "gluten")),
    "kartoshka": Ing("Kartoshka (pishgan)", 80, 2, 0.1, 17, kw=("kartoshka",)),
    "tovuq":     Ing("Tovuq go'shti, terisiz (pishgan)", 165, 29, 5, 0, kw=("tovuq",)),
    "mol":       Ing("Mol go'shti (pishgan)", 220, 27, 12, 0, kw=("mol go'sht", "go'sht")),
    "qiyma":     Ing("Mol qiymasi (pishgan)", 250, 20, 18, 0, kw=("qiyma", "go'sht")),
    "baliq":     Ing("Baliq (pishirilgan)", 130, 20, 5, 0, kw=("baliq",)),
    "tvorog":    Ing("Tvorog 5%", 120, 17, 5, 3, kw=("tvorog", "sut")),
    "qatiq":     Ing("Qatiq", 55, 3, 2.5, 4, kw=("qatiq", "sut")),
    "kefir":     Ing("Kefir 1%", 40, 3, 1, 4, kw=("kefir", "sut")),
    "mosh":      Ing("Mosh (pishgan)", 105, 7, 0.4, 19, kw=("mosh",)),
    "noxat":     Ing("No'xat (pishgan)", 165, 9, 2.6, 27, kw=("no'xat", "noxat")),
    "loviya":    Ing("Loviya (pishgan)", 125, 8.5, 0.5, 22, kw=("loviya",)),
    "sabzavot":  Ing("Sabzavotlar (pomidor, bodring, karam, sabzi, piyoz)", 25, 1, 0.2, 5,
                     kw=("pomidor", "bodring", "karam", "sabzi", "piyoz")),
    "yog":       Ing("O'simlik yog'i", 900, 0, 100, 0, kw=("yog'",)),
    "banan":     Ing("Banan", 90, 1, 0.3, 21, unit=120, kw=("banan",)),
    "olma":      Ing("Olma", 50, 0.3, 0.2, 12, unit=150, kw=("olma",)),
    "yongoq":    Ing("Yong'oq", 650, 15, 65, 10, kw=("yong'oq", "yongoq")),
    "yeryongoq": Ing("Yeryong'oq", 570, 26, 49, 10, kw=("yeryong'oq", "arahis", "yong'oq")),
    "pista":     Ing("Kungaboqar pistasi (tozalangan)", 580, 21, 50, 20, kw=("pista", "semechka", "kungaboqar")),
    "mayiz":     Ing("Mayiz", 300, 3, 0.5, 72, kw=("mayiz",)),
    "asal":      Ing("Asal", 320, 0.3, 0, 80, kw=("asal",)),
    "osh":       Ing("Osh (palov)", 190, 6, 9, 22, kw=("osh", "palov", "guruch", "go'sht")),
    "shirguruch": Ing("Shirguruch (sutli guruch)", 110, 3.5, 3, 17, kw=("shirguruch", "guruch", "sut")),
}

# Bu mahsulotlar porsiyaga qarab o'zgartirilmaydi (sabzavotni xohlagancha yeyish mumkin)
FIXED = {"sabzavot"}

ALL, GAIN, LOSE = {"gain", "lose", "keep"}, {"gain", "keep"}, {"lose", "keep"}


@dataclass
class Meal:
    name: str
    items: list          # [(ing_key, gramm yoki dona soni)]
    recipe: str
    goals: set = None

    def __post_init__(self):
        if self.goals is None:
            self.goals = ALL


def _u(key, n):  # dona -> gramm
    return (key, ING[key].unit * n)


BREAKFASTS = [
    Meal("Sutli suli bo'tqasi + qaynatilgan tuxum",
         [("suli", 60), ("sut", 250), ("asal", 15), _u("tuxum", 2)],
         "Suli yormasini sutda 5–7 daqiqa qaynating, oxirida asal qo'shing. Tuxumni 8 daqiqa qaynating."),
    Meal("Pomidorli quymoq (tuxum) + non",
         [_u("tuxum", 3), ("sabzavot", 120), ("yog", 5), ("non", 80)],
         "Piyoz va pomidorni ozgina yog'da 3 daqiqa qovuring, tuxumni chaqib aralashtiring, qopqog'ini yopib 2 daqiqa pishiring."),
    Meal("Tvorog + qatiq + mayiz + non",
         [("tvorog", 150), ("qatiq", 150), ("mayiz", 20), ("non", 50)],
         "Tvorogni qatiq bilan aralashtiring, ustiga mayiz seping. Pishirish shart emas."),
    Meal("Shirguruch + qaynatilgan tuxum",
         [("shirguruch", 300), _u("tuxum", 1)],
         "Guruchni suvda yarim pishiring, keyin sut qo'shib 15 daqiqa past olovda qaynating. Ozgina tuz va shakar."),
    Meal("Sutli grechka + tuxum",
         [("grechka", 200), ("sut", 200), _u("tuxum", 2)],
         "Pishgan grechkaga issiq sut quying. Tuxumni qaynatib qo'shing."),
    Meal("Sutli omlet + non + bodring",
         [_u("tuxum", 3), ("sut", 50), ("yog", 5), ("non", 70), ("sabzavot", 100)],
         "Tuxumni sut va tuz bilan ko'pirtiring, yog'langan tovada qopqoq ostida 5 daqiqa pishiring."),
    Meal("Tvorogli quymoq (sirniki) + qatiq",
         [("tvorog", 180), _u("tuxum", 1), ("un", 30), ("yog", 10), ("qatiq", 100)],
         "Tvorog, tuxum va unni aralashtirib kichik kulcha qiling, ozgina yog'da har tomonini 3 daqiqadan qovuring."),
    Meal("Suli bo'tqasi + banan + yong'oq",
         [("suli", 60), ("sut", 250), _u("banan", 1), ("yongoq", 15)],
         "Suli yormasini sutda qaynating, ustiga to'g'ralgan banan va maydalangan yong'oq soling."),
]

LUNCHES = [
    Meal("Grechka + qaynatilgan tovuq + salat",
         [("grechka", 250), ("tovuq", 150), ("sabzavot", 150), ("yog", 5), ("non", 40)],
         "Grechkani 1:2 suvda 15 daqiqa pishiring. Tovuqni tuz, dafna bargi bilan 30 daqiqa qaynating. Salatga 1 choy qoshiq yog'."),
    Meal("Osh + achchiq-chuchuk",
         [("osh", 350), ("sabzavot", 150)],
         "Oddiy uy oshi. Ozish rejasida likopchani kichikroq oling va salatni ko'proq yeng."),
    Meal("Makaron + qiymali pomidor sousi",
         [("makaron", 250), ("qiyma", 100), ("sabzavot", 120), ("yog", 5)],
         "Qiymani piyoz bilan qovuring, pomidor qo'shib 10 daqiqa dimlang. Qaynatilgan makaron ustiga soling."),
    Meal("Guruch + baliq + salat",
         [("guruch", 220), ("baliq", 180), ("sabzavot", 150), ("yog", 5)],
         "Baliqni tuz-murch bilan duxovkada 20 daqiqa (200°) yoki bug'da pishiring. Guruchni oddiy qaynating."),
    Meal("Mosh xo'rda + non",
         [("mosh", 150), ("guruch", 100), ("mol", 50), ("sabzavot", 120), ("qatiq", 100), ("non", 50)],
         "Moshni 30 daqiqa qaynating, go'sht-piyoz-sabzi va guruch qo'shib yana 20 daqiqa pishiring. Qatiq bilan torting."),
    Meal("Go'shtli dimlama",
         [("kartoshka", 250), ("mol", 120), ("sabzavot", 200), ("yog", 5), ("non", 40)],
         "Qozonga go'sht, piyoz, sabzi, kartoshka, karamni qavatma-qavat tering, 1 stakan suv quyib 1 soat past olovda dimlang."),
    Meal("Loviyali sho'rva + non",
         [("loviya", 150), ("mol", 80), ("kartoshka", 100), ("sabzavot", 150), ("non", 60)],
         "Loviyani kechqurun suvga ivitib qo'ying. Go'sht bilan 1 soat qaynatib, kartoshka va sabzavot qo'shing."),
    Meal("No'xat sho'rak + salat",
         [("noxat", 200), ("mol", 60), ("sabzavot", 150), ("yog", 5), ("non", 50)],
         "Ivitilgan no'xatni go'sht bilan 1,5 soat qaynating, piyoz va ziravor qo'shing."),
    Meal("Uy lag'moni",
         [("makaron", 250), ("mol", 100), ("sabzavot", 200), ("yog", 10)],
         "Go'sht, qalampir, pomidor, karam va sarimsoqdan vaja tayyorlang, qaynatilgan lag'mon ustiga quying."),
    Meal("Tovuq sho'rva + non",
         [("tovuq", 150), ("kartoshka", 150), ("sabzavot", 150), ("non", 60)],
         "Tovuqni 40 daqiqa qaynating, kartoshka, sabzi, piyoz qo'shib yana 20 daqiqa pishiring."),
]

DINNERS = [
    Meal("Mastava",
         [("guruch", 120), ("mol", 80), ("kartoshka", 100), ("sabzavot", 150), ("qatiq", 100), ("non", 40)],
         "Go'shtni piyoz-sabzi bilan qovurib, suv quying; guruch va kartoshka qo'shib 25 daqiqa pishiring. Qatiq bilan."),
    Meal("Sabzavotli omlet + non",
         [_u("tuxum", 3), ("sabzavot", 200), ("yog", 5), ("non", 60)],
         "Sabzavotlarni 5 daqiqa qovuring, ustidan tuxum quyib qopqoq ostida pishiring."),
    Meal("Tvorog + sabzavot salati + non",
         [("tvorog", 200), ("sabzavot", 200), ("yog", 5), ("non", 50)],
         "Tvorogga tuz, ko'kat va sarimsoq qo'shib aralashtiring. Yonida yog'li salat."),
    Meal("Tovuq + kartoshka pyuresi + salat",
         [("tovuq", 150), ("kartoshka", 200), ("sut", 50), ("sabzavot", 150)],
         "Kartoshkani qaynatib, issiq sut bilan ezing. Tovuqni qaynating yoki duxovkada pishiring."),
    Meal("Baliq + grechka + salat",
         [("baliq", 150), ("grechka", 150), ("sabzavot", 150), ("yog", 5)],
         "Baliqni bug'da yoki duxovkada pishiring, grechkani oddiy qaynating."),
    Meal("Moshkichiri + qatiq",
         [("mosh", 150), ("guruch", 100), ("yog", 5), ("qatiq", 150)],
         "Moshni 20 daqiqa qaynating, guruch va piyoz qo'shib quyuq bo'tqa bo'lguncha pishiring."),
    Meal("Loviya salati + tuxum + non",
         [("loviya", 150), _u("tuxum", 2), ("sabzavot", 150), ("yog", 5), ("non", 50)],
         "Pishgan loviya, piyoz, pomidor va ko'katni aralashtirib, yog' va tuz qo'shing. Tuxumni qaynating."),
    Meal("Go'shtli karam dimlama",
         [("mol", 120), ("sabzavot", 300), ("kartoshka", 100), ("yog", 5)],
         "Go'sht, piyoz, sabzi, karam va kartoshkani qozonda 1 soat dimlang."),
]

SNACKS = [
    Meal("Banan + yong'oq", [_u("banan", 1), ("yongoq", 20)], "Tayyor tamaddi."),
    Meal("Qatiq + non", [("qatiq", 250), ("non", 40)], "Tayyor tamaddi."),
    Meal("Tvorog + asal", [("tvorog", 150), ("asal", 10)], "Tvorogga asal qo'shib aralashtiring."),
    Meal("Olma + yeryong'oq", [_u("olma", 1), ("yeryongoq", 25)], "Tayyor tamaddi."),
    Meal("Kefir + mayiz", [("kefir", 250), ("mayiz", 20)], "Tayyor tamaddi."),
    Meal("2 ta qaynatilgan tuxum + bodring", [_u("tuxum", 2), ("sabzavot", 100)], "Tuxumni 8 daqiqa qaynating."),
    Meal("Sut + non", [("sut", 250), ("non", 40)], "Tayyor tamaddi."),
    Meal("Kungaboqar pistasi + olma", [("pista", 25), _u("olma", 1)], "Tayyor tamaddi."),
]

# Kunlik kaloriyaning ovqatlar bo'yicha taqsimoti
SHARES = {
    "gain": {"breakfast": .25, "snack": .12, "lunch": .28, "dinner": .23, "night": .12},
    "lose": {"breakfast": .25, "snack": .10, "lunch": .35, "dinner": .30},
    "keep": {"breakfast": .25, "snack": .10, "lunch": .35, "dinner": .30},
}
SLOT_POOL = {"breakfast": (BREAKFASTS, 0), "snack": (SNACKS, 0), "lunch": (LUNCHES, 0),
             "dinner": (DINNERS, 0), "night": (SNACKS, 4)}
SLOT_TITLE = {"breakfast": "🍳 Nonushta", "snack": "🍎 Tamaddi", "lunch": "🍽 Tushlik",
              "dinner": "🌙 Kechki ovqat", "night": "🥛 Uxlashdan oldin"}

GOAL_NAME = {"gain": "vazn yig'ish 📈", "lose": "vazn tashlash 📉", "keep": "vaznni saqlash ⚖️"}


# ---------------- hisob-kitob ----------------
def bmi(weight: float, height_cm: float) -> float:
    return weight / (height_cm / 100) ** 2


def calc_plan(u: dict) -> dict:
    """Mifflin–St Jeor formulasi + faollik koeffitsienti + maqsad bo'yicha kaloriya va BJU."""
    w, h, a, sex = u["weight"], u["height"], u["age"], u["sex"]
    goal = u["goal"]
    b = bmi(w, h)
    notes = []
    eff = goal
    if a < 18:
        eff = "keep"
        notes.append("Siz hali o'sish yoshidasiz — dieta qilish o'rniga to'g'ri va to'yimli "
                     "ovqatlanish rejasi tuzildi. Vaznni o'zgartirish bo'yicha ota-onangiz va "
                     "shifokor bilan maslahatlashing.")
    elif goal == "lose" and b < 18.5:
        eff = "keep"
        notes.append(f"Tana massasi indeksingiz {b:.1f} — me'yordan past. Ozish sog'liqqa zarar "
                     "berishi mumkin, shuning uchun vaznni saqlash rejasi tuzildi. Shifokorga uchrashing.")
    elif goal == "gain" and b >= 30:
        eff = "keep"
        notes.append(f"Tana massasi indeksingiz {b:.1f} — vazn yig'ish tavsiya etilmaydi. "
                     "Vaznni saqlash rejasi tuzildi; shifokor bilan maslahatlashing.")

    bmr = 10 * w + 6.25 * h - 5 * a + (5 if sex == "m" else -161)
    activity = 1.55 if u.get("gym") else 1.4
    tdee = bmr * activity

    if eff == "gain":
        kcal = tdee + (250 if b >= 25 else 350)
    elif eff == "lose":
        deficit = 250 if b < 20 else min(500, 0.2 * tdee)
        kcal = tdee - deficit
    else:
        kcal = tdee
    kcal += u.get("adj", 0)

    floor = 1600 if sex == "m" else 1400
    if eff in ("lose", "keep"):
        kcal = max(kcal, min(floor, tdee))
    kcal = round(kcal / 10) * 10

    ref_w = min(w, 25 * (h / 100) ** 2)           # ortiqcha vaznda oqsil "ideal" vaznga hisoblanadi
    prot_k = {"gain": 1.8, "lose": 1.8, "keep": 1.4}[eff]
    protein = round((w if eff == "gain" else ref_w) * prot_k)
    fat = round(kcal * 0.27 / 9)
    carbs = max(0, round((kcal - protein * 4 - fat * 9) / 4))
    water = round(w * 0.033, 1)
    return dict(goal=eff, bmi=b, bmr=round(bmr), tdee=round(tdee), kcal=kcal,
                protein=protein, fat=fat, carbs=carbs, water=water, notes=notes)


def disliked(meal: Meal, dislikes: str) -> bool:
    text = (dislikes or "").lower().replace("‘", "'").replace("’", "'").replace("`", "'")
    if not text.strip():
        return False
    for key, _ in meal.items:
        for kw in ING[key].kw:
            if kw in text:
                return True
    return False


def pick_meal(slot: str, wd: int, goal: str, dislikes: str) -> Meal:
    pool, offset = SLOT_POOL[slot]
    cands = [m for m in pool if goal in m.goals and not disliked(m, dislikes)]
    if not cands:
        cands = [m for m in pool if goal in m.goals] or pool
    return cands[(wd + offset) % len(cands)]


def portion(meal: Meal, target_kcal: float):
    fixed_k = sum(g * ING[k].kcal / 100 for k, g in meal.items if k in FIXED)
    scal_k = sum(g * ING[k].kcal / 100 for k, g in meal.items if k not in FIXED)
    s = (target_kcal - fixed_k) / scal_k if scal_k else 1
    s = max(0.5, min(2.0, s))
    rows, kcal, prot = [], 0.0, 0.0
    for k, g in meal.items:
        ing = ING[k]
        grams = g if k in FIXED else g * s
        if ing.unit:
            n = max(1, round(grams / ing.unit))
            grams = n * ing.unit
            label = f"{n} {ing.unit_name}"
        else:
            step = 5 if grams < 60 else 10
            grams = max(step, round(grams / step) * step)
            label = f"{grams} g"
        kcal += grams * ing.kcal / 100
        prot += grams * ing.p / 100
        rows.append((ing.name, label))
    return rows, round(kcal), round(prot)


def day_plan(u: dict, wd: int) -> list:
    """[(slot, meal, rows, kcal, protein)] — haftaning shu kuni uchun ratsion."""
    p = calc_plan(u)
    out = []
    for slot, share in SHARES[p["goal"]].items():
        meal = pick_meal(slot, wd, p["goal"], u.get("dislikes", ""))
        if slot == "night":   # kunduzgi tamaddi bilan bir xil bo'lmasin
            day_snack = pick_meal("snack", wd, p["goal"], u.get("dislikes", ""))
            if meal is day_snack:
                pool = [m for m in SNACKS if m is not day_snack and not disliked(m, u.get("dislikes", ""))]
                if pool:
                    meal = pool[wd % len(pool)]
        rows, kcal, prot = portion(meal, p["kcal"] * share)
        out.append((slot, meal, rows, kcal, prot))
    return out


def meal_block(slot, meal, rows, kcal, prot, recipe=True) -> str:
    lines = [f"{SLOT_TITLE[slot]}: <b>{meal.name}</b>"]
    lines += [f"   • {name} — {label}" for name, label in rows]
    lines.append(f"   ≈ {kcal} kkal, oqsil {prot} g")
    if recipe and meal.recipe != "Tayyor tamaddi.":
        lines.append(f"   👩‍🍳 <i>{meal.recipe}</i>")
    return "\n".join(lines)
