import asyncio, json, os, time, urllib.request, urllib.error
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo,
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes,
)

import db as DB

TOKEN = os.getenv("BOT_TOKEN", "YOUR_TOKEN")
OWNER = int(os.getenv("OWNER_ID", "0"))
GH_TOKEN = os.getenv("GH_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "")
SUPPORT = "@Chauhanpramod9548"
_state = {}

BRAND = "AKATSUKI BOT HOSTING"
CREATOR = "Pramod Chauhan"
LINE = "━━━━━━━━━━━━━━━━━━━━━━━━━━"
THIN = "──────────────────────────"


def is_owner(uid): return uid == OWNER or uid == DB.load().get("owner")
def is_admin(uid):
    d = DB.load()
    return is_owner(uid) or uid in d.get("admins", [])


def maintenance_text():
    return (
        "⚙️ ʙᴏᴛ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ\n\n"
        "ᴡᴇ ᴀʀᴇ ᴘᴇʀꜰᴏʀᴍɪɴɢ ᴀ qᴜɪᴄᴋ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ᴜᴘᴅᴀᴛᴇ.\n"
        "ᴛʜɪs sᴇʀᴠɪᴄᴇ ᴡɪʟʟ ʙᴇ ᴀᴠᴀɪʟᴀʙʟᴇ ᴀɢᴀɪɴ sʜᴏʀᴛʟʏ.\n\n"
        "⏳ ᴘʟᴇᴀsᴇ ᴛʀʏ ᴀɢᴀɪɴ ʟᴀᴛᴇʀ."
    )


def header(title):
    return (
        "╭━━━━━━━━━━━━━━━━━━━━━━━━━━╮\n"
        f"┃  ⚡ <b>{BRAND}</b>\n"
        f"┃  ── {title}\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━━━━╯"
    )


def footer():
    return f"\n\n{THIN}\n🛡️ <i>Managed by {CREATOR}</i>"


def welcome_text(u, jobs_count):
    return (
        "╭━━━━━━━━━━━━━━━━━━━━━━━━━━╮\n"
        f"┃   🩸 <b>{BRAND}</b>\n"
        "┃   <i>Premium Cloud Hosting</i>\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━━━━╯\n\n"
        f"👋 <b>Welcome!</b>\n\n"
        f"💰 <b>Credits:</b> <code>{u['credits']}</code>\n"
        f"🤖 <b>Your Bots:</b> <code>{jobs_count}</code>\n"
        f"⚡ <b>Status:</b> 🟢 <i>Online</i>\n\n"
        f"{LINE}\n"
        "✨ <i>Host your Telegram bots 24/7</i>\n"
        "🚀 <i>Fast • Secure • Reliable</i>" + footer()
    )


async def check_force_join(ctx, uid):
    d = DB.load()
    not_joined = []
    for ch in d.get("channels", []):
        try:
            m = await ctx.bot.get_chat_member(ch, uid)
            if m.status not in ("member", "administrator", "creator"):
                not_joined.append(ch)
        except Exception:
            not_joined.append(ch)
    return not_joined


def force_join_kb(not_joined):
    rows = []
    for ch in not_joined:
        rows.append([InlineKeyboardButton(f"📢 Join {ch}", url=f"https://t.me/{ch.lstrip('@')}")])
    rows.append([InlineKeyboardButton("✅ Joined", callback_data="check_join")])
    return InlineKeyboardMarkup(rows)


def menu_kb(uid):
    rows = []
    if WEBAPP_URL:
        rows.append([InlineKeyboardButton("🩸 Open Mini App", web_app=WebAppInfo(url=WEBAPP_URL))])
    rows += [
        [InlineKeyboardButton("➕  Host New Bot", callback_data="host_new")],
        [InlineKeyboardButton("🤖  My Bots", callback_data="my_bots"),
         InlineKeyboardButton("📊  Stats", callback_data="stats")],
        [InlineKeyboardButton("📖  Guide", callback_data="guide"),
         InlineKeyboardButton("🛟  Support", callback_data="support")],
    ]
    if is_admin(uid):
        rows.append([InlineKeyboardButton("🛡️  Admin Panel", callback_data="admin")])
    return InlineKeyboardMarkup(rows)


def admin_kb(uid):
    rows = [
        [InlineKeyboardButton("👥  Users", callback_data="adm_users"),
         InlineKeyboardButton("🤖  All Jobs", callback_data="adm_jobs")],
        [InlineKeyboardButton("💰  Add Credits", callback_data="adm_addcr"),
         InlineKeyboardButton("💸  Remove Credits", callback_data="adm_remcr")],
        [InlineKeyboardButton("⚙️  Template Repo", callback_data="adm_tpl")],
        [InlineKeyboardButton("🎯  Pricing", callback_data="adm_pricing")],
        [InlineKeyboardButton("📢  Force Channels", callback_data="adm_channels")],
        [InlineKeyboardButton("👑  Manage Admins", callback_data="adm_admins")],
        [InlineKeyboardButton("📣  Broadcast", callback_data="adm_broadcast")],
        [InlineKeyboardButton("🛠  Maintenance", callback_data="adm_maint")],
    ]
    rows.append([InlineKeyboardButton("◀️  Back", callback_data="menu")])
    return InlineKeyboardMarkup(rows)


def job_kb(jid):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("▶️  Run / Re-run", callback_data=f"jrun_{jid}"),
         InlineKeyboardButton("📊  Status", callback_data=f"jstatus_{jid}")],
        [InlineKeyboardButton("🗑  Delete", callback_data=f"jdel_{jid}"),
         InlineKeyboardButton("◀️  Back", callback_data="my_bots")],
    ])


async def check_maintenance(update, ctx):
    d = DB.load()
    if not d.get("maintenance"):
        return False
    uid = update.effective_user.id
    if is_admin(uid):
        return False
    if update.callback_query:
        await update.callback_query.message.edit_text(maintenance_text())
    else:
        await update.message.reply_text(maintenance_text())
    return True


# ---------- HANDLERS ----------

async def start(update: Update, ctx):
    if await check_maintenance(update, ctx):
        return
    uid = update.effective_user.id
    d = DB.load()
    if d["owner"] == 0:
        d["owner"] = uid
        DB.save(d)
    u = DB.ensure_user(d, uid)
    _state.pop(uid, None)
    not_joined = await check_force_join(ctx, uid)
    if not_joined:
        await update.message.reply_text(
            header("FORCE JOIN") + "\n\n🔒 <b>Pehle in channels ko join karo:</b>",
            parse_mode="HTML", reply_markup=force_join_kb(not_joined))
        return
    jobs = DB.get_jobs(d, uid)
    await update.message.reply_text(
        welcome_text(u, len(jobs)), parse_mode="HTML", reply_markup=menu_kb(uid))


async def cb(update: Update, ctx):
    q = update.callback_query
    uid = q.from_user.id
    await q.answer()
    if await check_maintenance(update, ctx):
        return
    d = DB.load()
    u = DB.ensure_user(d, uid)
    data = q.data

    if data == "check_join":
        not_joined = await check_force_join(ctx, uid)
        if not_joined:
            await q.edit_message_text(
                header("JOIN PENDING") + "\n\n⚠️ Abhi bhi join nahi kiya:",
                parse_mode="HTML", reply_markup=force_join_kb(not_joined))
            return
        jobs = DB.get_jobs(d, uid)
        await q.edit_message_text(welcome_text(u, len(jobs)),
                                  parse_mode="HTML", reply_markup=menu_kb(uid))
        return

    if data == "menu":
        _state.pop(uid, None)
        jobs = DB.get_jobs(d, uid)
        await q.edit_message_text(welcome_text(u, len(jobs)),
                                  parse_mode="HTML", reply_markup=menu_kb(uid))

    elif data == "guide":
        await q.edit_message_text(
            header("GUIDE — HOW TO USE") +
            "\n\n"
            "1️⃣ <b>Credits lo</b> — admin se ya apne credits se\n"
            "2️⃣ <b>My Firebases</b> jaisa yahan <b>Host New Bot</b> dabao\n"
            "3️⃣ apne bot ka <b>GitHub repo URL</b> bhejo (public)\n"
            "4️⃣ repo me <code>main.py</code> hona chahiye\n"
            "5️⃣ bot cloud pe 24/7 chalega — logs dekhne ke liye <b>My Bots</b> me <b>Status</b> dabao\n\n"
            f"{THIN}\n"
            "⚠️ <b>Common Errors:</b>\n"
            "• repo private hai → public karo\n"
            "• main.py nahi mila → repo me daalo\n"
            "• pip install fail → requirements.txt check karo\n"
            "• credits kam → admin se add karwao\n\n"
            "🛟 koi dikkat ho toh <b>Support</b> dabao." + footer(),
            parse_mode="HTML", reply_markup=menu_kb(uid))

    elif data == "support":
        await q.edit_message_text(
            header("SUPPORT") +
            f"\n\n🛟 <b>Madad chahiye?</b>\n\n"
            f"👤 Owner: <b>{CREATOR}</b>\n"
            f"💬 Telegram: {SUPPORT}\n\n"
            "📩 Message bhejo — jaldi reply milega.\n\n"
            "⚠️ <i>Message me apna user ID aur problem likhna.</i>" + footer(),
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("💬 Contact Support", url=f"https://t.me/{SUPPORT.lstrip('@')}")],
                [InlineKeyboardButton("◀️ Back", callback_data="menu")],
            ]))

    elif data == "host_new":
        cost = d["pricing"]["host_cost"]
        if u["credits"] < cost:
            await q.edit_message_text(
                header("CREDITS KAM HAIN") +
                f"\n\n❌ Aapke paas sirf <b>{u['credits']}</b> credits hain.\n"
                f"💎 Chahiye: <b>{cost}</b> credits\n\n"
                "💬 Admin se credits add karwao — Support button dabao." + footer(),
                parse_mode="HTML", reply_markup=menu_kb(uid))
            return
        _state[uid] = {"await": "repo_link", "cost": cost}
        await q.edit_message_text(
            header("HOST NEW BOT — STEP 1") +
            f"\n\n💸 <b>Cost:</b> {cost} credits\n\n"
            "📤 Apne bot ka <b>GitHub repo URL</b> bhejo:\n"
            "<code>https://github.com/username/myrepo</code>\n\n"
            f"{THIN}\n"
            "📁 Repo <b>public</b> hona chahiye\n"
            "📁 Repo me <code>main.py</code> hona chahiye" + footer(),
            parse_mode="HTML")

    elif data == "my_bots":
        jobs = DB.get_jobs(d, uid)
        if not jobs:
            await q.edit_message_text(
                header("MY BOTS") +
                "\n\n🤖 <i>Abhi koi bot host nahi kiya.</i>\n\n"
                "➕ <b>Host New Bot</b> se shuru karo!" + footer(),
                parse_mode="HTML", reply_markup=menu_kb(uid))
            return
        lines = [f"🟢 <code>{jid}</code>\n    ┗ {j['repo']}" for jid, j in jobs.items()]
        await q.edit_message_text(
            header("MY BOTS") + "\n\n" + "\n\n".join(lines) + footer(),
            parse_mode="HTML", reply_markup=menu_kb(uid))

    elif data == "stats":
        await q.edit_message_text(
            header("STATS") +
            f"\n\n👥 <b>Users:</b> {len(d['users'])}\n"
            f"🤖 <b>Jobs:</b> {len(d['jobs'])}\n"
            f"⚡ <b>Status:</b> 🟢 Online" + footer(),
            parse_mode="HTML", reply_markup=menu_kb(uid))

    elif data == "help":
        await q.edit_message_text(
            header("HELP") +
            "\n\n1️⃣ Admin se <b>credits</b> lo\n"
            "2️⃣ <b>Host New Bot</b> → GitHub repo URL bhejo\n"
            "3️⃣ Bot cloud pe <b>24/7</b> chalega\n"
            "4️⃣ <b>My Bots</b> se re-run / status dekho\n\n"
            f"{THIN}\n📁 Repo me <code>main.py</code> hona chahiye." + footer(),
            parse_mode="HTML", reply_markup=menu_kb(uid))

    elif data == "admin":
        if not is_admin(uid): return
        await q.edit_message_text(
            header("ADMIN PANEL") + "\n\n🛡️ Sab kuch yahan se control karo." + footer(),
            parse_mode="HTML", reply_markup=admin_kb(uid))

    elif data == "adm_users":
        if not is_admin(uid): return
        lines = [f"👤 <code>{k}</code> — {v.get('credits',0)} cr — {len(DB.get_jobs(d, int(k)))} bots"
                 for k, v in list(d["users"].items())[:50]]
        await q.edit_message_text(
            header("USERS") + "\n\n" + ("\n".join(lines) or "Koi user nahi") + footer(),
            parse_mode="HTML", reply_markup=admin_kb(uid))

    elif data == "adm_jobs":
        if not is_admin(uid): return
        lines = [f"🤖 <code>{jid}</code> — {j['repo']} (owner {j['owner']})"
                 for jid, j in list(d["jobs"].items())[:50]]
        await q.edit_message_text(
            header("ALL JOBS") + "\n\n" + ("\n".join(lines) or "Koi job nahi") + footer(),
            parse_mode="HTML", reply_markup=admin_kb(uid))

    elif data == "adm_addcr":
        if not is_admin(uid): return
        _state[uid] = {"await": "add_credits"}
        await q.edit_message_text(
            header("ADD CREDITS") +
            "\n\nFormat: <code>user_id amount</code>\nExample: <code>8132012927 100</code>" + footer(),
            parse_mode="HTML")

    elif data == "adm_remcr":
        if not is_admin(uid): return
        _state[uid] = {"await": "rem_credits"}
        await q.edit_message_text(
            header("REMOVE CREDITS") + "\n\nFormat: <code>user_id amount</code>" + footer(),
            parse_mode="HTML")

    elif data == "adm_tpl":
        if not is_admin(uid): return
        _state[uid] = {"await": "tpl_repo"}
        await q.edit_message_text(
            header("TEMPLATE REPO") +
            f"\n\nCurrent: <code>{d.get('template_repo','') or 'Not set'}</code>\n\n"
            "Naya format: <code>username/repo-name</code>" + footer(),
            parse_mode="HTML")

    elif data == "adm_pricing":
        if not is_admin(uid): return
        p = d["pricing"]
        await q.edit_message_text(
            header("PRICING") + f"\n\n💵 Host Cost: <b>{p['host_cost']}</b> credits" + footer(),
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("💵  Host Cost", callback_data="adm_price_host_cost")],
                [InlineKeyboardButton("◀️  Back", callback_data="admin")],
            ]))

    elif data.startswith("adm_price_"):
        if not is_admin(uid): return
        key = data.replace("adm_price_", "")
        _state[uid] = {"await": f"price_{key}"}
        await q.edit_message_text(
            f"Current <b>{key}</b>: {d['pricing'].get(key)}\n\nNaya value bhejo:",
            parse_mode="HTML")

    elif data == "adm_channels":
        if not is_admin(uid): return
        chs = d.get("channels", [])
        txt = "\n".join(f"📢 <code>{c}</code>" for c in chs) if chs else "<i>Koi channel nahi</i>"
        await q.edit_message_text(
            header("FORCE CHANNELS") + f"\n\n{txt}\n\n{THIN}\n"
            "Add: <code>add @channel</code>\nRemove: <code>rem @channel</code>" + footer(),
            parse_mode="HTML", reply_markup=admin_kb(uid))
        _state[uid] = {"await": "channels"}

    elif data == "adm_admins":
        if not is_owner(uid): return
        _state[uid] = {"await": "admins"}
        admins = d.get("admins", [])
        txt = "\n".join(f"👑 <code>{a}</code>" for a in admins) if admins else "Koi nahi"
        await q.edit_message_text(
            header("MANAGE ADMINS") + f"\n\n{txt}\n\n{THIN}\n"
            "<code>add 123456</code> ya <code>rem 123456</code>" + footer(),
            parse_mode="HTML", reply_markup=admin_kb(uid))

    elif data == "adm_broadcast":
        if not is_admin(uid): return
        _state[uid] = {"await": "broadcast"}
        await q.edit_message_text(
            header("BROADCAST") +
            "\n\n📣 Sab users ko message bhejo.\nApna message likho:" + footer(),
            parse_mode="HTML")

    elif data == "adm_maint":
        if not is_admin(uid): return
        cur = d.get("maintenance", False)
        await q.edit_message_text(
            header("MAINTENANCE") +
            f"\n\nCurrent: {'🟠 ON' if cur else '🟢 OFF'}\n\nToggle karo:" + footer(),
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🟠 Turn ON", callback_data="adm_maint_on"),
                 InlineKeyboardButton("🟢 Turn OFF", callback_data="adm_maint_off")],
                [InlineKeyboardButton("◀️  Back", callback_data="admin")],
            ]))

    elif data == "adm_maint_on":
        if not is_admin(uid): return
        d["maintenance"] = True; DB.save(d)
        await q.edit_message_text(maintenance_text())

    elif data == "adm_maint_off":
        if not is_admin(uid): return
        d["maintenance"] = False; DB.save(d)
        await q.edit_message_text(
            header("MAINTENANCE OFF") + "\n\n🟢 Bot is live now.",
            parse_mode="HTML", reply_markup=admin_kb(uid))

    elif data.startswith("j"):
        parts = data.split("_", 1)
        action, jid = parts[0], parts[1]
        job = d["jobs"].get(jid)
        if not job: return
        if job["owner"] != uid and not is_admin(uid): return

        if action == "jrun":
            msg = await trigger_workflow(job)
            await q.edit_message_text(
                header("RUN BOT") + f"\n\n▶️ {msg}" + footer(),
                parse_mode="HTML", reply_markup=job_kb(jid))
        elif action == "jstatus":
            msg = await get_run_status(job)
            await q.edit_message_text(
                header("STATUS") + f"\n\n📊 {msg}" + footer(),
                parse_mode="HTML", reply_markup=job_kb(jid))
        elif action == "jdel":
            d = DB.load(); d["jobs"].pop(jid, None); DB.save(d)
            await q.edit_message_text(
                header("DELETED") + "\n\n🗑 Bot delete ho gaya." + footer(),
                parse_mode="HTML", reply_markup=menu_kb(uid))


# ---------- GITHUB API ----------

def _github_api(url, method="GET", data=None, token=None):
    req = urllib.request.Request(url, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "akatsuki-hoster")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
        req.data = json.dumps(data).encode()
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode()
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="ignore")
        return e.code, {"error": body[:300]}
    except Exception as e:
        return 0, {"error": str(e)}


async def trigger_workflow(job):
    d = DB.load()
    tpl = d.get("template_repo", "")
    if not tpl or "/" not in tpl:
        return "Setup incomplete — admin se contact karo."
    owner, repo = tpl.split("/", 1)
    url = f"https://api.github.com/repos/{owner}/{repo}/actions/workflows/run-bot.yml/dispatches"
    data = {"ref": "main", "inputs": {"bot_name": job.get("name", "bot"),
                                      "repo_url": job["repo"]}}
    st, res = _github_api(url, "POST", data, GH_TOKEN)
    if st in (204, 200):
        return "Bot deploy ho gaya ✅ (cloud pe chal raha hai)"
    return f"Deploy fail: {st} — {str(res)[:100]}"


async def get_run_status(job):
    d = DB.load()
    tpl = d.get("template_repo", "")
    if not tpl or "/" not in tpl:
        return "Setup incomplete."
    owner, repo = tpl.split("/", 1)
    url = f"https://api.github.com/repos/{owner}/{repo}/actions/runs?per_page=1"
    st, res = _github_api(url, "GET", None, GH_TOKEN)
    if st == 200 and res.get("workflow_runs"):
        r = res["workflow_runs"][0]
        return f"Status: {r.get('status')} / {r.get('conclusion')}"
    return f"Status fail: {st}"


# ---------- MESSAGE HANDLER ----------

async def on_msg(update: Update, ctx):
    if await check_maintenance(update, ctx):
        return
    uid = update.effective_user.id
    text = (update.message.text or "").strip()
    d = DB.load()
    DB.ensure_user(d, uid)
    aw = _state.get(uid, {}).get("await")

    if aw == "repo_link":
        cost = _state[uid].get("cost", d["pricing"]["host_cost"])
        u = DB.ensure_user(d, uid)
        if u["credits"] < cost:
            await update.message.reply_text(f"❌ Credits kam hain ({cost}).")
            _state.pop(uid, None); return
        repo = text.strip()
        if not (repo.startswith("https://github.com/") or repo.startswith("http://github.com/")):
            await update.message.reply_text("❌ Valid GitHub repo URL bhejo."); return
        jid = f"job_{uid}_{int(time.time())}"
        u["credits"] = max(0, u["credits"] - cost)
        d["jobs"][jid] = {"owner": uid, "repo": repo, "name": repo.split("/")[-1]}
        DB.save(d); _state.pop(uid, None)
        await update.message.reply_text(
            header("BOT HOSTED") +
            f"\n\n✅ ID: <code>{jid}</code>\n💸 -{cost} credits\n💰 Balance: <b>{u['credits']}</b>" + footer(),
            parse_mode="HTML", reply_markup=job_kb(jid))
        msg = await trigger_workflow(d["jobs"][jid])
        await update.message.reply_text(f"▶️ {msg}")

    elif aw == "tpl_repo":
        val = text.strip()
        if "/" not in val:
            await update.message.reply_text("Format: username/repo-name"); return
        d = DB.load(); d["template_repo"] = val; DB.save(d); _state.pop(uid, None)
        await update.message.reply_text(
            header("TEMPLATE SET") + f"\n\n✅ <code>{val}</code>" + footer(),
            parse_mode="HTML", reply_markup=admin_kb(uid))

    elif aw == "add_credits":
        try: tid, amt = text.split(); tid, amt = int(tid), int(amt)
        except Exception:
            await update.message.reply_text("Format: user_id amount"); return
        d = DB.load(); u2 = DB.ensure_user(d, tid); u2["credits"] += amt; DB.save(d)
        _state.pop(uid, None)
        await update.message.reply_text(
            header("CREDITS ADDED") +
            f"\n\n✅ +{amt}\n👤 User: <code>{tid}</code>\n💰 New: <b>{u2['credits']}</b>" + footer(),
            parse_mode="HTML", reply_markup=admin_kb(uid))

    elif aw == "rem_credits":
        try: tid, amt = text.split(); tid, amt = int(tid), int(amt)
        except Exception:
            await update.message.reply_text("Format: user_id amount"); return
        d = DB.load(); u2 = DB.ensure_user(d, tid)
        u2["credits"] = max(0, u2["credits"] - amt); DB.save(d)
        _state.pop(uid, None)
        await update.message.reply_text(
            header("CREDITS REMOVED") +
            f"\n\n💸 -{amt}\n👤 User: <code>{tid}</code>\n💰 New: <b>{u2['credits']}</b>" + footer(),
            parse_mode="HTML", reply_markup=admin_kb(uid))

    elif aw and aw.startswith("price_"):
        try: val = int(text)
        except Exception:
            await update.message.reply_text("Number bhejo."); return
        key = aw.replace("price_", "")
        d = DB.load(); d["pricing"][key] = val; DB.save(d); _state.pop(uid, None)
        await update.message.reply_text(
            header("PRICE UPDATED") + f"\n\n✅ <b>{key}</b> = <b>{val}</b>" + footer(),
            parse_mode="HTML")

    elif aw == "channels":
        try:
            parts = text.split()
            if parts[0] == "add":
                ch = parts[1] if parts[1].startswith("@") else "@" + parts[1]
                d = DB.load()
                if ch not in d["channels"]: d["channels"].append(ch); DB.save(d)
                await update.message.reply_text(f"✅ Channel added: {ch}")
            elif parts[0] == "rem":
                ch = parts[1] if parts[1].startswith("@") else "@" + parts[1]
                d = DB.load()
                if ch in d["channels"]: d["channels"].remove(ch); DB.save(d)
                await update.message.reply_text(f"✅ Channel removed: {ch}")
        except Exception:
            await update.message.reply_text("Format: add @channel / rem @channel")
        _state.pop(uid, None)

    elif aw == "admins":
        try:
            parts = text.split()
            if parts[0] == "add":
                tid = int(parts[1]); d = DB.load()
                if tid not in d["admins"]: d["admins"].append(tid); DB.save(d)
                await update.message.reply_text(f"✅ Admin added: {tid}")
            elif parts[0] == "rem":
                tid = int(parts[1]); d = DB.load()
                if tid in d["admins"]: d["admins"].remove(tid); DB.save(d)
                await update.message.reply_text(f"✅ Admin removed: {tid}")
        except Exception:
            await update.message.reply_text("Format: add 123456 / rem 123456")
        _state.pop(uid, None)

    elif aw == "broadcast":
        _state.pop(uid, None)
        d = DB.load()
        sent = 0
        for uid_s in d["users"].keys():
            try:
                await ctx.bot.send_message(int(uid_s), text, parse_mode="HTML")
                sent += 1
            except Exception:
                pass
        await update.message.reply_text(
            header("BROADCAST DONE") + f"\n\n📣 Sent to <b>{sent}</b> users." + footer(),
            parse_mode="HTML", reply_markup=admin_kb(uid))


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_msg))
    app.run_polling()


if __name__ == "__main__":
    main()
