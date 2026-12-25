import asyncio, json, os, time, urllib.request, urllib.error
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes,
)

import db as DB

TOKEN = os.getenv("BOT_TOKEN", "YOUR_TOKEN")
OWNER = int(os.getenv("OWNER_ID", "0"))
GH_TOKEN = os.getenv("GH_TOKEN", "")
_state = {}


def is_owner(uid): return uid == OWNER or uid == DB.load().get("owner")

def is_admin(uid):
    d = DB.load()
    return is_owner(uid) or uid in d.get("admins", [])


# ---------------- Premium UI helpers ----------------

LINE = "━━━━━━━━━━━━━━━━━━━━━━━━"
THIN = "────────────────────────"


def header(title: str):
    return (
        "╭━━━━━━━━━━━━━━━━━━━━━━━━╮\n"
        f"┃  ⚡ <b>{title}</b>\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━━╯"
    )


def welcome_text(u):
    return (
        "╭━━━━━━━━━━━━━━━━━━━━━━━━╮\n"
        "┃   🤖 <b>GH BOT HOSTER</b>\n"
        "┃   <i>Premium Cloud Hosting</i>\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━━╯\n\n"
        f"👋 <b>Welcome!</b>\n\n"
        f"💰 <b>Credits:</b> <code>{u['credits']}</code>\n"
        f"🤖 <b>Your Bots:</b> <code>{len(DB.get_jobs(DB.load(), 0)) if False else 0}</code>\n"
        f"⚡ <b>Status:</b> 🟢 Online\n\n"
        f"{THIN}\n"
        "✨ <i>Host your Telegram bots 24/7 — free!</i>\n"
        "🚀 <i>Powered by GitHub Actions</i>"
    )


def menu_kb(uid):
    rows = [
        [InlineKeyboardButton("➕  Host New Bot", callback_data="host_new")],
        [InlineKeyboardButton("🤖  My Bots", callback_data="my_bots"),
         InlineKeyboardButton("📊  Stats", callback_data="stats")],
        [InlineKeyboardButton("🛟  Help", callback_data="help")],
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
    ]
    if is_owner(uid):
        rows.append([InlineKeyboardButton("👑  Admins", callback_data="adm_admins")])
    rows.append([InlineKeyboardButton("◀️  Back", callback_data="menu")])
    return InlineKeyboardMarkup(rows)


def job_kb(jid):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("▶️  Run / Re-run", callback_data=f"jrun_{jid}"),
         InlineKeyboardButton("📊  Status", callback_data=f"jstatus_{jid}")],
        [InlineKeyboardButton("🗑  Delete", callback_data=f"jdel_{jid}"),
         InlineKeyboardButton("◀️  Back", callback_data="my_bots")],
    ])


# ---------------- Handlers ----------------

async def start(update: Update, ctx):
    uid = update.effective_user.id
    d = DB.load()
    if d["owner"] == 0:
        d["owner"] = uid
        DB.save(d)
    u = DB.ensure_user(d, uid)
    _state.pop(uid, None)
    await update.message.reply_text(
        welcome_text(u),
        parse_mode="HTML",
        reply_markup=menu_kb(uid),
    )


async def cb(update: Update, ctx):
    q = update.callback_query
    uid = q.from_user.id
    await q.answer()
    d = DB.load()
    u = DB.ensure_user(d, uid)
    data = q.data

    if data == "menu":
        _state.pop(uid, None)
        await q.edit_message_text(
            welcome_text(u),
            parse_mode="HTML", reply_markup=menu_kb(uid),
        )

    elif data == "host_new":
        cost = d["pricing"]["host_cost"]
        if u["credits"] < cost:
            await q.edit_message_text(
                header("CREDITS KAM HAIN") +
                f"\n\n❌ Aapke paas sirf <b>{u['credits']}</b> credits hain.\n"
                f"💎 Chahiye: <b>{cost}</b> credits\n\n"
                f"<i>Admin se credits add karwao.</i>",
                parse_mode="HTML", reply_markup=menu_kb(uid),
            )
            return
        _state[uid] = {"await": "repo_link", "cost": cost}
        await q.edit_message_text(
            header("HOST NEW BOT") +
            f"\n\n💸 <b>Cost:</b> {cost} credits\n\n"
            "📤 Apne bot ka <b>GitHub repo URL</b> bhejo (public):\n"
            "<code>https://github.com/username/myrepo</code>\n\n"
            f"{THIN}\n"
            "📁 Repo me <code>main.py</code> hona chahiye.",
            parse_mode="HTML",
        )

    elif data == "my_bots":
        jobs = DB.get_jobs(d, uid)
        if not jobs:
            await q.edit_message_text(
                header("MY BOTS") +
                "\n\n🤖 <i>Abhi koi bot host nahi kiya.</i>\n\n"
                "➕ <b>Host New Bot</b> se shuru karo!",
                parse_mode="HTML", reply_markup=menu_kb(uid),
            )
            return
        lines = []
        for jid, j in jobs.items():
            lines.append(f"🟢  <code>{jid}</code>\n    ┗ {j['repo']}")
        await q.edit_message_text(
            header("MY BOTS") + "\n\n" + "\n\n".join(lines),
            parse_mode="HTML", reply_markup=menu_kb(uid),
        )

    elif data == "stats":
        await q.edit_message_text(
            header("STATS") +
            f"\n\n👥 <b>Users:</b> {len(d['users'])}\n"
            f"🤖 <b>Jobs:</b> {len(d['jobs'])}\n"
            f"⚡ <b>Status:</b> 🟢 Online",
            parse_mode="HTML", reply_markup=menu_kb(uid),
        )

    elif data == "help":
        await q.edit_message_text(
            header("HELP") +
            "\n\n"
            "1️⃣ Admin se <b>credits</b> lo\n"
            "2️⃣ <b>Host New Bot</b> → GitHub repo URL bhejo\n"
            "3️⃣ Bot GitHub Actions pe <b>free</b> chalega\n"
            "4️⃣ <b>My Bots</b> se re-run / status dekho\n\n"
            f"{THIN}\n"
            "📁 Repo me <code>main.py</code> hona chahiye.",
            parse_mode="HTML", reply_markup=menu_kb(uid),
        )

    elif data == "admin":
        if not is_admin(uid): return
        await q.edit_message_text(
            header("ADMIN PANEL") +
            "\n\n🛡️ Yahan se sab control karo.",
            parse_mode="HTML", reply_markup=admin_kb(uid),
        )

    elif data == "adm_users":
        if not is_admin(uid): return
        lines = [f"👤  <code>{k}</code> — {v.get('credits',0)} cr — {len(DB.get_jobs(d, int(k)))} jobs"
                 for k, v in list(d["users"].items())[:50]]
        await q.edit_message_text(
            header("USERS") + "\n\n" + ("\n".join(lines) or "Koi user nahi"),
            parse_mode="HTML", reply_markup=admin_kb(uid),
        )

    elif data == "adm_jobs":
        if not is_admin(uid): return
        lines = [f"🤖  <code>{jid}</code> — {j['repo']} (owner {j['owner']})"
                 for jid, j in list(d["jobs"].items())[:50]]
        await q.edit_message_text(
            header("ALL JOBS") + "\n\n" + ("\n".join(lines) or "Koi job nahi"),
            parse_mode="HTML", reply_markup=admin_kb(uid),
        )

    elif data == "adm_addcr":
        if not is_admin(uid): return
        _state[uid] = {"await": "add_credits"}
        await q.edit_message_text(
            header("ADD CREDITS") +
            "\n\nFormat: <code>user_id amount</code>\n"
            "Example: <code>8132012927 100</code>",
            parse_mode="HTML",
        )

    elif data == "adm_remcr":
        if not is_admin(uid): return
        _state[uid] = {"await": "rem_credits"}
        await q.edit_message_text(
            header("REMOVE CREDITS") +
            "\n\nFormat: <code>user_id amount</code>",
            parse_mode="HTML",
        )

    elif data == "adm_tpl":
        if not is_admin(uid): return
        _state[uid] = {"await": "tpl_repo"}
        await q.edit_message_text(
            header("TEMPLATE REPO") +
            f"\n\nCurrent:\n<code>{d.get('template_repo','') or 'Not set'}</code>\n\n"
            "Naya format bhejo:\n<code>username/repo-name</code>",
            parse_mode="HTML",
        )

    elif data == "adm_pricing":
        if not is_admin(uid): return
        p = d["pricing"]
        await q.edit_message_text(
            header("PRICING") +
            f"\n\n💵 Host Cost: <b>{p['host_cost']}</b> credits",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("💵  Host Cost", callback_data="adm_price_host_cost")],
                [InlineKeyboardButton("◀️  Back", callback_data="admin")],
            ]),
        )

    elif data.startswith("adm_price_"):
        if not is_admin(uid): return
        key = data.replace("adm_price_", "")
        _state[uid] = {"await": f"price_{key}"}
        await q.edit_message_text(
            f"Current <b>{key}</b>: {d['pricing'].get(key)}\n\nNaya value bhejo:",
            parse_mode="HTML",
        )

    elif data == "adm_admins":
        if not is_owner(uid): return
        _state[uid] = {"await": "admins"}
        admins = d.get("admins", [])
        txt = "\n".join(f"👑 <code>{a}</code>" for a in admins) if admins else "Koi nahi"
        await q.edit_message_text(
            header("ADMINS") + f"\n\n{txt}\n\n{THIN}\n"
            "<code>add 123456</code> ya <code>rem 123456</code>",
            parse_mode="HTML", reply_markup=admin_kb(uid),
        )

    elif data.startswith("j"):
        parts = data.split("_", 1)
        action, jid = parts[0], parts[1]
        job = d["jobs"].get(jid)
        if not job: return
        if job["owner"] != uid and not is_admin(uid): return

        if action == "jrun":
            msg = await trigger_workflow(job)
            await q.edit_message_text(
                header("RUN BOT") + f"\n\n▶️ {msg}",
                parse_mode="HTML", reply_markup=job_kb(jid),
            )
        elif action == "jstatus":
            msg = await get_run_status(job)
            await q.edit_message_text(
                header("STATUS") + f"\n\n📊 {msg}",
                parse_mode="HTML", reply_markup=job_kb(jid),
            )
        elif action == "jdel":
            d = DB.load()
            d["jobs"].pop(jid, None)
            DB.save(d)
            await q.edit_message_text(
                header("DELETED") + "\n\n🗑 Bot delete ho gaya.",
                parse_mode="HTML", reply_markup=menu_kb(uid),
            )


def _github_api(url, method="GET", data=None, token=None):
    req = urllib.request.Request(url, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "gh-bot-hoster")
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
        return "Template repo set nahi hai!"
    owner, repo = tpl.split("/", 1)
    gh_token = GH_TOKEN
    url = f"https://api.github.com/repos/{owner}/{repo}/actions/workflows/run-bot.yml/dispatches"
    data = {
        "ref": "main",
        "inputs": {
            "bot_name": job.get("name", "bot"),
            "repo_url": job["repo"],
        },
    }
    st, res = _github_api(url, "POST", data, gh_token)
    if st in (204, 200):
        return "Workflow triggered ✅ (GitHub Actions pe chalega)"
    return f"Trigger fail: {st} {res}"


async def get_run_status(job):
    d = DB.load()
    tpl = d.get("template_repo", "")
    if not tpl or "/" not in tpl:
        return "Template repo set nahi."
    owner, repo = tpl.split("/", 1)
    gh_token = GH_TOKEN
    url = f"https://api.github.com/repos/{owner}/{repo}/actions/runs?per_page=1"
    st, res = _github_api(url, "GET", None, gh_token)
    if st == 200 and res.get("workflow_runs"):
        r = res["workflow_runs"][0]
        return f"Last run: {r.get('status')} / {r.get('conclusion')}"
    return f"Status fetch fail: {st}"


async def on_msg(update: Update, ctx):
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
            await update.message.reply_text("❌ Valid GitHub repo URL bhejo.")
            return
        jid = f"job_{uid}_{int(time.time())}"
        u["credits"] = max(0, u["credits"] - cost)
        d["jobs"][jid] = {"owner": uid, "repo": repo, "name": repo.split("/")[-1]}
        DB.save(d)
        _state.pop(uid, None)
        await update.message.reply_text(
            header("BOT HOSTED") +
            f"\n\n✅ ID: <code>{jid}</code>\n"
            f"💸 -{cost} credits\n"
            f"💰 Balance: <b>{u['credits']}</b>",
            parse_mode="HTML", reply_markup=job_kb(jid),
        )
        msg = await trigger_workflow(d["jobs"][jid])
        await update.message.reply_text(f"▶️ {msg}")

    elif aw == "tpl_repo":
        val = text.strip()
        if "/" not in val:
            await update.message.reply_text("Format: username/repo-name"); return
        d = DB.load(); d["template_repo"] = val; DB.save(d); _state.pop(uid, None)
        await update.message.reply_text(
            header("TEMPLATE SET") + f"\n\n✅ <code>{val}</code>",
            parse_mode="HTML", reply_markup=admin_kb(uid),
        )

    elif aw == "add_credits":
        try: tid, amt = text.split(); tid, amt = int(tid), int(amt)
        except Exception:
            await update.message.reply_text("Format: user_id amount"); return
        d = DB.load(); u2 = DB.ensure_user(d, tid); u2["credits"] += amt; DB.save(d)
        _state.pop(uid, None)
        await update.message.reply_text(
            header("CREDITS ADDED") +
            f"\n\n✅ +{amt} credits\n👤 User: <code>{tid}</code>\n💰 New: <b>{u2['credits']}</b>",
            parse_mode="HTML", reply_markup=admin_kb(uid),
        )

    elif aw == "rem_credits":
        try: tid, amt = text.split(); tid, amt = int(tid), int(amt)
        except Exception:
            await update.message.reply_text("Format: user_id amount"); return
        d = DB.load(); u2 = DB.ensure_user(d, tid)
        u2["credits"] = max(0, u2["credits"] - amt); DB.save(d)
        _state.pop(uid, None)
        await update.message.reply_text(
            header("CREDITS REMOVED") +
            f"\n\n💸 -{amt} credits\n👤 User: <code>{tid}</code>\n💰 New: <b>{u2['credits']}</b>",
            parse_mode="HTML", reply_markup=admin_kb(uid),
        )

    elif aw and aw.startswith("price_"):
        try: val = int(text)
        except Exception:
            await update.message.reply_text("Number bhejo."); return
        key = aw.replace("price_", "")
        d = DB.load(); d["pricing"][key] = val; DB.save(d); _state.pop(uid, None)
        await update.message.reply_text(
            header("PRICE UPDATED") + f"\n\n✅ <b>{key}</b> = <b>{val}</b>",
            parse_mode="HTML",
        )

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


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_msg))
    app.run_polling()


if __name__ == "__main__":
    main()
