import asyncio, base64, json, os, time, urllib.request, urllib.error, threading
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo,
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes,
)
from aiohttp import web

import db as DB

TOKEN = os.getenv("BOT_TOKEN", "YOUR_TOKEN")
OWNER = int(os.getenv("OWNER_ID", "0"))
GH_TOKEN = os.getenv("GH_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "")
API_PORT = int(os.getenv("PORT", os.getenv("API_PORT", "8080")))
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


def header(title):
    return (
        "╭━━━━━━━━━━━━━━━━━━━━━━━━━━╮\n"
        f"┃  ⚡ <b>{BRAND}</b>\n"
        f"┃  ── {title}\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━━━━╯"
    )


def footer():
    return f"\n\n{THIN}\n🛡️ <i>Managed by {CREATOR}</i>"


def maintenance_text():
    return (
        "⚙️ ʙᴏᴛ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ\n\n"
        "ᴡᴇ ᴀʀᴇ ᴘᴇʀꜰᴏʀᴍɪɴɢ ᴀ qᴜɪᴄᴋ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ᴜᴘᴅᴀᴛᴇ.\n"
        "ᴛʜɪs sᴇʀᴠɪᴄᴇ ᴡɪʟʟ ʙᴇ ᴀᴠᴀɪʟᴀʙʟᴇ ᴀɢᴀɪɴ sʜᴏʀᴛʟʏ.\n\n"
        "⏳ ᴘʟᴇᴀsᴇ ᴛʀʏ ᴀɢᴀɪɴ ʟᴀᴛᴇʀ."
    )


def welcome_text(u, jobs_count, uid=None, name=None):
    who = f"👤 <b>{name or 'User'}</b>  •  🆔 <code>{uid or ''}</code>\n\n" if uid else ""
    return (
        "╭━━━━━━━━━━━━━━━━━━━━━━━━━━╮\n"
        f"┃   🩸 <b>{BRAND}</b>\n"
        "┃   <i>Premium Cloud Hosting</i>\n"
        "╰━━━━━━━━━━━━━━━━━━━━━━━━━━╯\n\n"
        f"{who}"
        "👋 <b>Welcome!</b>\n\n"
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
        return "❌ Template repo set nahi hai — contact admin"
    if not GH_TOKEN:
        return "❌ GH_TOKEN missing — contact admin"
    owner, repo = tpl.split("/", 1)
    url = f"https://api.github.com/repos/{owner}/{repo}/actions/workflows/run-bot.yml/dispatches"
    data = {"ref": "main", "inputs": {"bot_name": job.get("name", "bot"),
                                      "repo_url": job["repo"]}}
    st, res = _github_api(url, "POST", data, GH_TOKEN)
    if st in (204, 200):
        return "Bot deploy ho gaya ✅"
    if st == 403:
        return "❌ GH_TOKEN me repo+workflow permission nahi"
    if st == 404:
        return "❌ Template repo/workflow file nahi mili"
    return f"❌ Deploy fail: {st} {str(res)[:120]}"


async def get_run_status(job):
    d = DB.load()
    tpl = d.get("template_repo", "")
    if not tpl or "/" not in tpl:
        return "Template repo set nahi"
    owner, repo = tpl.split("/", 1)
    url = f"https://api.github.com/repos/{owner}/{repo}/actions/runs?per_page=5"
    st, res = _github_api(url, "GET", None, GH_TOKEN)
    if st == 200 and res.get("workflow_runs"):
        runs = res["workflow_runs"]
        for r in runs:
            if job.get("name", "") in (r.get("display_title") or ""):
                return f"Status: {r.get('status')} / {r.get('conclusion')}"
        r = runs[0]
        return f"Last: {r.get('status')} / {r.get('conclusion')}"
    return f"Status fail: {st}"


def _parse_repo_url(url):
    url = (url or "").rstrip("/")
    if "github.com/" not in url:
        return None, None
    parts = url.split("github.com/")[-1].split("/")
    if len(parts) >= 2:
        return parts[0], parts[1]
    return None, None


async def api_data(request):
    uid = request.query.get("uid")
    if not uid:
        return web.json_response({"ok": False, "error": "no uid"}, status=400)
    d = DB.load()
    u = DB.ensure_user(d, int(uid))
    jobs = DB.get_jobs(d, int(uid))
    return web.json_response({
        "ok": True,
        "credits": u["credits"],
        "host_cost": d["pricing"]["host_cost"],
        "bots": [{"id": k, "repo": v["repo"]} for k, v in jobs.items()],
    })


async def api_check(request):
    uid = request.query.get("uid")
    if not uid:
        return web.json_response({"ok": False, "error": "no uid"}, status=400)
    d = DB.load()
    u = DB.ensure_user(d, int(uid))
    checks = []
    cost = d["pricing"]["host_cost"]
    if u["credits"] >= cost:
        checks.append({"ok": True, "label": "Credits", "msg": f"✅ {u['credits']} credits available"})
    else:
        checks.append({"ok": False, "label": "Credits", "msg": f"❌ Sirf {u['credits']} credits, {cost} chahiye"})
    tpl = d.get("template_repo", "")
    if tpl and "/" in tpl:
        checks.append({"ok": True, "label": "Template", "msg": f"✅ {tpl}"})
    else:
        checks.append({"ok": False, "label": "Template", "msg": "❌ Admin ne template repo set nahi kiya"})
    if GH_TOKEN:
        checks.append({"ok": True, "label": "GitHub Token", "msg": "✅ Active"})
    else:
        checks.append({"ok": False, "label": "GitHub Token", "msg": "❌ GH_TOKEN missing"})
    if tpl and "/" in tpl:
        owner, repo = tpl.split("/", 1)
        st, _ = _github_api(f"https://api.github.com/repos/{owner}/{repo}", "GET", None, GH_TOKEN)
        if st == 200:
            checks.append({"ok": True, "label": "Repo Access", "msg": "✅ Template accessible"})
        else:
            checks.append({"ok": False, "label": "Repo Access", "msg": f"❌ GitHub error {st}"})
    if d.get("maintenance"):
        checks.append({"ok": False, "label": "Maintenance", "msg": "⚠️ Maintenance ON"})
    else:
        checks.append({"ok": True, "label": "Service", "msg": "✅ Online"})
    return web.json_response({"ok": True, "checks": checks})


async def api_autofix(request):
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    uid = data.get("uid")
    if not uid:
        return web.json_response({"ok": False, "error": "no uid"}, status=400)
    d = DB.load()
    u = DB.ensure_user(d, int(uid))
    fixed = []
    not_fixed = []

    tpl = d.get("template_repo", "")
    if not tpl or "/" not in tpl:
        not_fixed.append("Template repo admin ne set nahi kiya — contact admin")
    else:
        owner, repo = tpl.split("/", 1)
        st, _ = _github_api(f"https://api.github.com/repos/{owner}/{repo}", "GET", None, GH_TOKEN)
        if st != 200:
            not_fixed.append("Template repo inaccessible — contact admin")
        else:
            fixed.append("Template repo OK")

    if not GH_TOKEN:
        not_fixed.append("GH_TOKEN missing — contact admin")
    else:
        fixed.append("GitHub token OK")

    ut = d.get("user_gh_tokens", {}).get(str(uid), "")
    if ut:
        st, _ = _github_api("https://api.github.com/user", "GET", None, ut)
        if st == 200:
            fixed.append("Your GitHub token valid ✅")
        else:
            d["user_gh_tokens"].pop(str(uid), None)
            DB.save(d)
            fixed.append("Invalid GitHub token remove kar diya")

    cost = d["pricing"]["host_cost"]
    if u["credits"] < cost:
        not_fixed.append(f"Credits kam hain ({u['credits']}/{cost}) — admin se add karwao")
    else:
        fixed.append("Credits OK")

    if d.get("maintenance"):
        not_fixed.append("Bot maintenance mode me hai — admin se contact karo")
    else:
        fixed.append("Service online")

    bad_jobs = []
    for jid, j in list(d["jobs"].items()):
        if j.get("owner") != int(uid):
            continue
        owner, rname = _parse_repo_url(j.get("repo", ""))
        if not owner or not rname:
            bad_jobs.append(jid)
            continue
        st, _ = _github_api(f"https://api.github.com/repos/{owner}/{rname}", "GET", None, ut or GH_TOKEN)
        if st == 404:
            bad_jobs.append(jid)
    for jid in bad_jobs:
        d["jobs"].pop(jid, None)
        fixed.append(f"Broken job {jid} remove kar diya")

    DB.save(d)
    return web.json_response({"ok": True, "fixed": fixed, "not_fixed": not_fixed})


async def api_host(request):
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    uid = data.get("uid")
    repo = (data.get("repo") or "").strip()
    if not uid:
        return web.json_response({"ok": False, "error": "User ID missing"})
    if "github.com/" not in repo:
        return web.json_response({"ok": False, "error": "❌ Invalid repo URL"})
    d = DB.load()
    u = DB.ensure_user(d, int(uid))
    cost = d["pricing"]["host_cost"]
    if u["credits"] < cost:
        return web.json_response({"ok": False, "error": f"❌ Credits kam hain. Aapke paas: {u['credits']}, chahiye: {cost}"})
    tpl = d.get("template_repo", "")
    if not tpl or "/" not in tpl:
        return web.json_response({"ok": False, "error": "❌ Template repo missing — contact admin"})
    if not GH_TOKEN:
        return web.json_response({"ok": False, "error": "❌ GH token missing — contact admin"})
    owner, rname = _parse_repo_url(repo)
    if not owner or not rname:
        return web.json_response({"ok": False, "error": "❌ Invalid GitHub URL"})
    user_repo = f"{owner}/{rname}"
    user_token = d.get("user_gh_tokens", {}).get(str(uid), "")
    use_token = user_token or GH_TOKEN
    st, res = _github_api(f"https://api.github.com/repos/{user_repo}", "GET", None, use_token)
    if st == 404:
        return web.json_response({"ok": False, "error": f"❌ Repo not found / private: {user_repo}. Private hai toh GitHub Token daalo."})
    if st != 200:
        return web.json_response({"ok": False, "error": f"❌ GitHub error {st}. Token check karo."})
    found = False
    for fn in ("main.py", "bot.py", "app.py"):
        s2, _ = _github_api(f"https://api.github.com/repos/{user_repo}/contents/{fn}", "GET", None, use_token)
        if s2 == 200:
            found = True
            break
    if not found:
        return web.json_response({"ok": False, "error": "❌ Repo me main.py nahi mila."})
    jid = f"job_{uid}_{int(time.time())}"
    u["credits"] = max(0, u["credits"] - cost)
    d["jobs"][jid] = {"owner": int(uid), "repo": repo, "name": rname}
    DB.save(d)
    msg = await trigger_workflow(d["jobs"][jid])
    if "❌" in msg:
        d = DB.load()
        u2 = DB.ensure_user(d, int(uid))
        u2["credits"] += cost
        d["jobs"].pop(jid, None)
        DB.save(d)
        return web.json_response({"ok": False, "error": msg})
    return web.json_response({"ok": True, "job_id": jid, "balance": u["credits"], "message": msg})


async def api_save_token(request):
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    uid = data.get("uid")
    token = (data.get("token") or "").strip()
    if not uid:
        return web.json_response({"ok": False, "error": "no uid"}, status=400)
    d = DB.load()
    DB.ensure_user(d, int(uid))
    if token:
        d.setdefault("user_gh_tokens", {})[str(uid)] = token
    else:
        d.setdefault("user_gh_tokens", {}).pop(str(uid), None)
    DB.save(d)
    return web.json_response({"ok": True, "saved": bool(token)})


async def api_files_list(request):
    uid = request.query.get("uid")
    repo = request.query.get("repo", "")
    d = DB.load()
    user_token = d.get("user_gh_tokens", {}).get(str(uid), "")
    owner, rname = _parse_repo_url(repo)
    if not owner or not rname:
        return web.json_response({"ok": False, "error": "Invalid repo URL"})
    st, res = _github_api(f"https://api.github.com/repos/{owner}/{rname}/contents",
                          "GET", None, user_token or GH_TOKEN)
    if st != 200:
        return web.json_response({"ok": False, "error": f"GitHub error {st}"})
    files = [{"name": f["name"], "type": f["type"], "path": f["path"]} for f in res]
    return web.json_response({"ok": True, "files": files})


async def api_file_read(request):
    uid = request.query.get("uid")
    repo = request.query.get("repo", "")
    path = request.query.get("path", "")
    d = DB.load()
    user_token = d.get("user_gh_tokens", {}).get(str(uid), "")
    owner, rname = _parse_repo_url(repo)
    if not owner or not rname or not path:
        return web.json_response({"ok": False, "error": "Invalid params"})
    st, res = _github_api(f"https://api.github.com/repos/{owner}/{rname}/contents/{path}",
                          "GET", None, user_token or GH_TOKEN)
    if st != 200:
        return web.json_response({"ok": False, "error": f"Read fail {st}"})
    content = base64.b64decode(res.get("content", "")).decode("utf-8", "ignore")
    return web.json_response({"ok": True, "content": content, "sha": res.get("sha")})


async def api_file_write(request):
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"ok": False, "error": "bad json"}, status=400)
    uid = data.get("uid")
    repo = data.get("repo", "")
    path = data.get("path", "")
    content = data.get("content", "")
    sha = data.get("sha", "")
    d = DB.load()
    user_token = d.get("user_gh_tokens", {}).get(str(uid), "")
    token = user_token or GH_TOKEN
    if not token:
        return web.json_response({"ok": False, "error": "GitHub token missing"})
    owner, rname = _parse_repo_url(repo)
    if not owner or not rname:
        return web.json_response({"ok": False, "error": "Invalid repo URL"})
    payload = {
        "message": f"Update {path} via Akatsuki Bot Hoster",
        "content": base64.b64encode(content.encode()).decode(),
    }
    if sha:
        payload["sha"] = sha
    st, res = _github_api(f"https://api.github.com/repos/{owner}/{rname}/contents/{path}",
                          "PUT", payload, token)
    if st not in (200, 201):
        return web.json_response({"ok": False, "error": f"Save fail {st}"})
    asyncio.create_task(trigger_workflow({"name": rname, "repo": repo}))
    return web.json_response({"ok": True, "message": "Saved ✅ Bot redeploy ho raha hai..."})


def start_api_server():
    def run():
        app = web.Application()
        app.router.add_get("/api/data", api_data)
        app.router.add_get("/api/check", api_check)
        app.router.add_post("/api/autofix", api_autofix)
        app.router.add_post("/api/host", api_host)
        app.router.add_post("/api/token", api_save_token)
        app.router.add_get("/api/files", api_files_list)
        app.router.add_get("/api/file", api_file_read)
        app.router.add_post("/api/file", api_file_write)
        web.run_app(app, host="0.0.0.0", port=API_PORT, print=None)
    threading.Thread(target=run, daemon=True).start()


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
    name = update.effective_user.first_name or update.effective_user.username or "User"
    await update.message.reply_text(
        welcome_text(u, len(jobs), uid, name), parse_mode="HTML", reply_markup=menu_kb(uid))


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
        name = q.from_user.first_name or "User"
        await q.edit_message_text(welcome_text(u, len(jobs), uid, name),
                                  parse_mode="HTML", reply_markup=menu_kb(uid))
        return

    if data == "menu":
        _state.pop(uid, None)
        jobs = DB.get_jobs(d, uid)
        name = q.from_user.first_name or "User"
        await q.edit_message_text(welcome_text(u, len(jobs), uid, name),
                                  parse_mode="HTML", reply_markup=menu_kb(uid))

    elif data == "guide":
        await q.edit_message_text(
            header("A-TO-Z GUIDE") +
            "\n\n1️⃣ Admin se <b>credits</b> lo\n"
            "2️⃣ GitHub pe repo banao (public/private) + <code>main.py</code>\n"
            "3️⃣ private ho toh 🔐 GitHub Token daalo\n"
            "4️⃣ <b>Host New Bot</b> → repo URL bhejo\n"
            "5️⃣ bot cloud pe <b>24/7</b> chalega\n"
            "6️⃣ <b>My Bots</b> se code edit karo — auto redeploy\n"
            "7️⃣ 🔍 Check → 🛠️ Auto-Fix" + footer(),
            parse_mode="HTML", reply_markup=menu_kb(uid))

    elif data == "support":
        await q.edit_message_text(
            header("SUPPORT") +
            f"\n\n🛟 <b>Madad chahiye?</b>\n\n👤 Owner: <b>{CREATOR}</b>\n"
            f"💬 Telegram: {SUPPORT}\n\n📩 Message bhejo." + footer(),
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
                f"\n\n❌ Aapke paas <b>{u['credits']}</b> credits hain.\n"
                f"💎 Chahiye: <b>{cost}</b> credits" + footer(),
                parse_mode="HTML", reply_markup=menu_kb(uid))
            return
        _state[uid] = {"await": "repo_link", "cost": cost}
        await q.edit_message_text(
            header("HOST NEW BOT") +
            f"\n\n💸 <b>Cost:</b> {cost} credits\n\n"
            "📤 Apne bot ka <b>GitHub repo URL</b> bhejo:\n"
            "<code>https://github.com/username/myrepo</code>\n\n"
            f"{THIN}\n📁 Repo me <code>main.py</code> hona chahiye" + footer(),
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

    elif data == "admin":
        if not is_admin(uid): return
        await q.edit_message_text(
            header("ADMIN PANEL") + "\n\n🛡️ Sab control yahan se." + footer(),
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


async def on_webapp(update: Update, ctx):
    try:
        raw = update.message.web_app_data.data
        data = json.loads(raw)
    except Exception:
        await update.message.reply_text("❌ Invalid data from Mini App.")
        return
    uid = update.effective_user.id
    action = data.get("action")
    d = DB.load()
    u = DB.ensure_user(d, uid)

    if action in ("host_new", "host"):
        repo = (data.get("repo") or "").strip()
        if not repo:
            _state[uid] = {"await": "repo_link", "cost": d["pricing"]["host_cost"]}
            await update.message.reply_text(
                "📤 <b>Host New Bot</b>\n\nApne bot ka GitHub repo URL bhejo:\n"
                "<code>https://github.com/username/myrepo</code>",
                parse_mode="HTML")
            return
        cost = d["pricing"]["host_cost"]
        if u["credits"] < cost:
            await update.message.reply_text(
                f"❌ Credits kam hain ({cost} chahiye, aapke paas {u['credits']}).")
            return
        if "github.com/" not in repo:
            await update.message.reply_text("❌ Valid GitHub repo URL bhejo.")
            return
        jid = f"job_{uid}_{int(time.time())}"
        u["credits"] = max(0, u["credits"] - cost)
        d["jobs"][jid] = {"owner": uid, "repo": repo, "name": repo.split("/")[-1]}
        DB.save(d)
        msg = await trigger_workflow(d["jobs"][jid])
        await update.message.reply_text(
            f"✅ Bot hosted: <code>{jid}</code>\n💸 -{cost} credits\n"
            f"💰 Balance: {u['credits']}\n\n▶️ {msg}",
            parse_mode="HTML", reply_markup=job_kb(jid))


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
        if "github.com/" not in repo:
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
    start_api_server()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(cb))
    app.add_handler(MessageHandler(filters.StatusUpdate.WEB_APP_DATA, on_webapp))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_msg))
    app.run_polling()


if __name__ == "__main__":
    main()
