import os, re, json, html, time, random, asyncio
from aiohttp import web
from docx import Document
from pypdf import PdfReader
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

BOT_TOKEN = "9077477594:AAHIdo3igO8n-lES8D6ABiBJMGEejsEZvE8"
ADMIN_ID = 5093041664
SUPPORT_URL = f"https://t.me{chr(47)}imtahan_sinaq_botudestek"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DB_FILE = "stats.json"
USER_DATA = {}
EXAM_TIME = 50 * 60
Q_LIMIT = 50

def load_stats():
    if os.path.exists(DB_FILE):
        try: return json.load(open(DB_FILE, encoding="utf-8"))
        except: return {"users": [], "exams": 0}
    return {"users": [], "exams": 0}

def save_stats(d):
    json.dump(d, open(DB_FILE, "w", encoding="utf-8"))

STATS = load_stats()

def track(uid, is_exam=False):
    if uid not in STATS["users"]: STATS["users"].append(uid)
    if is_exam: STATS["exams"] += 1
    save_stats(STATS)

def esc(t):
    return html.escape(str(t))

def parse_q(text):
    res = []
    for blk in re.split(r'(?=(?:^|\n|\s)\d+[\.\)]\s*)', text.strip()):
        m = re.search(r'^\s*\d+[\.\)]\s*(.*?)\s*[Aa][\)\.]\s*(.*?)\s*[Bb][\)\.]\s*(.*?)\s*[Cc][\)\.]\s*(.*?)\s*[Dd][\)\.]\s*(.*?)(?:\s*[Ee][\)\.]\s*(.*))?$', blk.strip(), re.DOTALL)
        if m:
            q = re.sub(r'\s+', ' ', m.group(1)).strip()
            raw = [re.sub(r'\s+', ' ', m.group(i)).strip() if m.group(i) else "" for i in range(2, 7)]
            opts = [o for o in raw if o]
            if q and raw[0] and len(opts) >= 2:
                res.append({"q": q, "ok": raw[0], "opts": opts})
    return res

def support_kb():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💬 Dəstək və Məlumat Qrupu", url=SUPPORT_URL)]])

@dp.message(Command("start"))
async def cmd_start(msg: types.Message):
    track(msg.from_user.id)
    await msg.answer(
        "👋 <b>Salam! Ödənişsiz İmtahan Simulyatoruna xoş gəlmisiniz.</b>\n\n"
        "📄 Suallar olan <b>Word (.docx)</b>, <b>PDF (.pdf)</b> və ya <b>Mətn (.txt)</b> faylını bura göndərin.\n\n"
        "⚙️ <b>İmkanlar:</b>\n"
        "• Suallar və variantlar tam qarışdırılır\n"
        "• Əvvəlki və növbəti suallara sərbəst keçid\n"
        "• Sonda yazılmayan sualları nəzərdən keçirmək və bütün səhvlərə baxmaq",
        reply_markup=support_kb(), parse_mode="HTML"
    )

@dp.message(Command("stat"))
async def cmd_stat(msg: types.Message):
    if msg.from_user.id == ADMIN_ID:
        await msg.answer(f"📊 <b>Statistika:</b>\n👥 İstifadəçilər: <b>{len(STATS['users'])}</b>\n📝 İmtahanlar: <b>{STATS['exams']}</b>", parse_mode="HTML")

@dp.message(F.document)
async def on_doc(msg: types.Message):
    uid = msg.from_user.id
    track(uid)
    fn = msg.document.file_name.lower()
    if not fn.endswith((".txt", ".docx", ".pdf")):
        return await msg.answer("⚠️ Yalnız <b>.docx</b>, <b>.pdf</b> və ya <b>.txt</b> göndərin.", parse_mode="HTML")
    w = await msg.answer("⏳ Fayl oxunur...")
    f = await bot.get_file(msg.document.file_id)
    path = f"tmp_{uid}_{msg.document.file_name}"
    await bot.download_file(f.file_path, path)
    text = ""
    try:
        if fn.endswith(".txt"): text = open(path, encoding="utf-8", errors="ignore").read()
        elif fn.endswith(".docx"):
            doc = Document(path)
            text = "\n".join([p.text for p in doc.paragraphs] + [" ".join(c.text for c in r.cells) for t in doc.tables for r in t.rows])
        elif fn.endswith(".pdf"): text = "\n".join(p.extract_text() or "" for p in PdfReader(path).pages)
    finally:
        if os.path.exists(path): os.remove(path)
    await w.delete()
    if len(text.strip()) < 20:
        return await msg.answer("❌ <b>PDF şəkil (skan) formatındadır!</b> Word (.docx) faylı göndərin.", parse_mode="HTML")
    qs = parse_q(text)
    if not qs:
        return await msg.answer("❌ <b>Suallar tanınmadı.</b> Formatın <code>1. Sual A) ... B) ...</code> olduğuna əmin olun.", parse_mode="HTML")
    USER_DATA[uid] = {"pool": qs, "exam": None}
    cnt = min(Q_LIMIT, len(qs))
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"📝 İmtahana Başla ({cnt} sual)", callback_data="start_exam")],
        [InlineKeyboardButton(text="💬 Dəstək və Məlumat Qrupu", url=SUPPORT_URL)]
    ])
    await msg.answer(f"✅ <b>Hazırdır!</b> Cəmi <b>{len(qs)}</b> sual tapıldı.", reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data == "start_exam")
async def start_exam(cb: types.CallbackQuery):
    uid = cb.from_user.id
    info = USER_DATA.get(uid)
    if not info or not info.get("pool"): return await cb.answer("Əvvəlcə fayl göndərin!", show_alert=True)
    track(uid, is_exam=True)
    sel = random.sample(info["pool"], min(Q_LIMIT, len(info["pool"])))
    eqs = [{"q": q["q"], "opts": random.sample(q["opts"], len(q["opts"])), "ok": q["ok"]} for q in sel]
    info["exam"] = {"qs": eqs, "idx": 0, "ans": {}, "t0": time.time()}
    await cb.message.delete()
    await send_q(cb.message.chat.id, uid)

async def send_q(cid, uid):
    ex = USER_DATA.get(uid, {}).get("exam")
    if not ex: return
    rem = int((EXAM_TIME - (time.time() - ex["t0"])) / 60)
    if rem <= 0: return await finish(cid, uid, True)
    qi, tot = ex["idx"], len(ex["qs"])
    qd, chosen = ex["qs"][qi], ex["ans"].get(qi)
    lets = ["A", "B", "C", "D", "E"]
    opt_txt, btns = "", []
    for i, o in enumerate(qd["opts"]):
        opt_txt += f"\n<b>{lets[i]})</b> {esc(o)}{' ✅' if chosen == o else ''}\n"
        btns.append(InlineKeyboardButton(text=f"• {lets[i]} •" if chosen == o else lets[i], callback_data=f"ans_{i}"))
    nav = []
    if qi > 0: nav.append(InlineKeyboardButton(text="⬅️ Əvvəlki", callback_data="nav_prev"))
    if qi < tot - 1: nav.append(InlineKeyboardButton(text="Növbəti ➡️", callback_data="nav_next"))
    rows = [btns] + ([nav] if nav else []) + [[InlineKeyboardButton(text="🛑 İmtahanı bitir", callback_data="fin_now")]]
    txt = f"❓ <b>Sual {qi+1}/{tot}</b> | ✅ Cavablanıb: <b>{len(ex['ans'])}/{tot}</b> | ⏳ <b>{rem} dəq</b>\n────────────────────\n<b>{esc(qd['q'])}</b>\n{opt_txt}"
    await bot.send_message(cid, txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

async def check_end(cid, uid):
    ex = USER_DATA.get(uid, {}).get("exam")
    if not ex: return
    unans = [i for i in range(len(ex["qs"])) if i not in ex["ans"]]
    if unans:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"🔄 Yazılmayanları nəzərdən keçir ({len(unans)})", callback_data="go_unans")],
            [InlineKeyboardButton(text="🛑 İmtahanı bitir", callback_data="fin_now")]
        ])
        await bot.send_message(cid, f"📌 <b>Sonuncu suala çatdınız!</b>\nHələ yazılmamış <b>{len(unans)}</b> sualınız var:", reply_markup=kb, parse_mode="HTML")
    else:
        await finish(cid, uid, False)

@dp.callback_query(F.data.startswith("ans_"))
async def on_ans(cb: types.CallbackQuery):
    uid = cb.from_user.id
    ex = USER_DATA.get(uid, {}).get("exam")
    if not ex: return await cb.answer("Aktiv imtahan yoxdur.", show_alert=True)
    qi = ex["idx"]
    ex["ans"][qi] = ex["qs"][qi]["opts"][int(cb.data.split("_").pop())]
    await cb.message.delete()
    if qi + 1 < len(ex["qs"]):
        ex["idx"] += 1
        await send_q(cb.message.chat.id, uid)
    else:
        await check_end(cb.message.chat.id, uid)

@dp.callback_query(F.data == "go_unans")
async def on_unans(cb: types.CallbackQuery):
    uid = cb.from_user.id
    ex = USER_DATA.get(uid, {}).get("exam")
    if not ex: return await cb.answer("Aktiv imtahan yoxdur.", show_alert=True)
    unans = [i for i in range(len(ex["qs"])) if i not in ex["ans"]]
    await cb.message.delete()
    if unans:
        ex["idx"] = unans[0]
        await send_q(cb.message.chat.id, uid)
    else:
        await finish(cb.message.chat.id, uid, False)

@dp.callback_query(F.data == "nav_prev")
async def on_prev(cb: types.CallbackQuery):
    uid = cb.from_user.id
    ex = USER_DATA.get(uid, {}).get("exam")
    if not ex: return await cb.answer("Aktiv imtahan yoxdur.", show_alert=True)
    if ex["idx"] > 0: ex["idx"] -= 1
    await cb.message.delete()
    await send_q(cb.message.chat.id, uid)

@dp.callback_query(F.data == "nav_next")
async def on_next(cb: types.CallbackQuery):
    uid = cb.from_user.id
    ex = USER_DATA.get(uid, {}).get("exam")
    if not ex: return await cb.answer("Aktiv imtahan yoxdur.", show_alert=True)
    await cb.message.delete()
    if ex["idx"] + 1 < len(ex["qs"]):
        ex["idx"] += 1
        await send_q(cb.message.chat.id, uid)
    else:
        await check_end(cb.message.chat.id, uid)

@dp.callback_query(F.data == "fin_now")
async def on_fin(cb: types.CallbackQuery):
    await cb.message.delete()
    await finish(cb.message.chat.id, cb.from_user.id, False)

async def finish(cid, uid, tout):
    info = USER_DATA.get(uid)
    if not info or not info.get("exam"): return
    ex = info["exam"]
    info["exam"] = None
    tot, ok, bad, unans, mlist = len(ex["qs"]), 0, 0, 0, []
    for i, qd in enumerate(ex["qs"]):
        if i in ex["ans"]:
            if ex["ans"][i] == qd["ok"]: ok += 1
            else: bad += 1; mlist.append((i+1, qd["q"], ex["ans"][i], qd["ok"]))
        else: unans += 1; mlist.append((i+1, qd["q"], "⚪ Cavabsız", qd["ok"]))
    hdr = "⏰ <b>Vaxt bitdi!</b>\n\n" if tout else "🏁 <b>İmtahan yekunlaşdı!</b>\n\n"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Yenidən İmtahan Ver", callback_data="start_exam")],
        [InlineKeyboardButton(text="💬 Dəstək və Məlumat Qrupu", url=SUPPORT_URL)]
    ])
    res = f"{hdr}✅ Doğru: <b>{ok}/{tot}</b> ({round(ok/tot*100,1)}%)\n❌ Səhv: <b>{bad}</b>\n⚪ Cavabsız: <b>{unans}</b>"
    await bot.send_message(cid, res, reply_markup=kb, parse_mode="HTML")
    if mlist:
        msg = "📋 <b>Səhv və cavabsız suallar:</b>\n\n"
        for n, q, y, c in mlist:
            part = f"<b>{n}. {esc(q)}</b>\n❌ Sizin: {esc(y)}\n✅ Doğru: {esc(c)}\n\n"
            if len(msg) + len(part) > 3500:
                await bot.send_message(cid, msg, parse_mode="HTML")
                msg = part
            else: msg += part
        if msg.strip(): await bot.send_message(cid, msg, parse_mode="HTML")

async def health(req):
    return web.Response(text="Bot 7/24 islekdir!")

async def start_web():
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.environ.get("PORT", 8080))).start()

async def main():
    await start_web()
    while True:
        try:
            print("Bot Render serverinde 7/24 ise dusdu...")
            await dp.start_polling(bot)
        except Exception as e:
            print(f"Xeta: {e}")
            await asyncio.sleep(5)

if __name__ == "__main__":
    asyncio.run(main())
