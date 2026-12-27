#!/usr/bin/env python3

import sys, os, re, subprocess as _sp, shutil, platform as _plat, io, html, json, asyncio, logging, sqlite3, signal, shlex, time, zipfile, unicodedata, urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from contextlib import contextmanager

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

print("╭──────────────────────────────────────────╮", flush=True)
print("│   PROFESSOR ZAPPY HOSTING — BOOTSTRAP    │", flush=True)
print("╰──────────────────────────────────────────╯", flush=True)


def _bootstrap_python():
    deps = [
        ("telegram", "python-telegram-bot>=22.0,<23.0"),
        ("httpx", "httpx>=0.27,<0.29"),
        ("anyio", "anyio>=4.4.0"),
        ("sniffio", "sniffio>=1.3.0"),
        ("certifi", "certifi>=2024.8.30"),
        ("charset_normalizer", "charset-normalizer>=3.3.0"),
        ("idna", "idna>=3.7"),
        ("urllib3", "urllib3>=2.2.0"),
        ("requests", "requests>=2.32.0"),
    ]
    missing = []
    for mod, pkg in deps:
        try:
            __import__(mod)
        except Exception:
            missing.append(pkg)
    if not missing:
        print("   ✓ All Python deps present", flush=True)
        return
    print(f"   ↻ Installing {len(missing)} package(s)…", flush=True)
    for pkg in missing:
        print(f"      → {pkg}", flush=True)
    try:
        rc = _sp.run([sys.executable, "-m", "pip", "install", "--upgrade",
                      "--disable-pip-version-check", "--no-cache-dir"] + missing).returncode
    except Exception as e:
        print(f"   ✗ pip launch failed: {e}", flush=True)
        sys.exit(1)
    if rc != 0:
        print("   ✗ pip install failed — cannot continue", flush=True)
        sys.exit(1)
    for mod, pkg in deps:
        try:
            __import__(mod)
        except Exception:
            print(f"   ✗ Still missing after install: {mod}  ({pkg})", flush=True)
            sys.exit(1)
    print("   ✓ Python deps installed", flush=True)


def _bootstrap_node():
    node_on_path = shutil.which("node")
    npm_on_path = shutil.which("npm")
    if node_on_path and npm_on_path:
        try:
            v = _sp.check_output([node_on_path, "--version"]).decode().strip()
            print(f"   ✓ Node.js present ({v})", flush=True)
        except Exception:
            print("   ✓ Node.js present", flush=True)
        return
    print("   ↻ Node.js not found — downloading v20.18.1…", flush=True)
    import urllib.request, tarfile, tempfile
    arch = _plat.machine().lower()
    node_arch = "linux-arm64" if arch in ("aarch64", "arm64") else "linux-x64"
    ver = "v20.18.1"
    url = f"https://nodejs.org/dist/{ver}/node-{ver}-{node_arch}.tar.gz"
    candidates = ["/home/container/.node", os.path.expanduser("~/.node"), os.path.join(_SCRIPT_DIR, ".node")]
    dest = None
    for c in candidates:
        try:
            os.makedirs(c, exist_ok=True)
            test = os.path.join(c, ".wtest")
            open(test, "w").close()
            os.remove(test)
            dest = c
            break
        except Exception:
            continue
    if not dest:
        print("   ⚠ No writable path for Node.js — JS apps disabled", flush=True)
        return
    try:
        tmp = tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False)
        tmp.close()
        print(f"      → {url}", flush=True)
        urllib.request.urlretrieve(url, tmp.name)
        with tarfile.open(tmp.name, "r:gz") as tar:
            members = []
            for m in tar.getmembers():
                parts = m.name.split("/", 1)
                if len(parts) == 2:
                    m.name = parts[1]
                    members.append(m)
            try:
                tar.extractall(dest, members=members, filter="data")
            except TypeError:
                tar.extractall(dest, members=members)
        try:
            os.unlink(tmp.name)
        except Exception:
            pass
        for root, _dirs, files in os.walk(os.path.join(dest, "bin")):
            for f in files:
                try:
                    os.chmod(os.path.join(root, f), 0o755)
                except Exception:
                    pass
        nbin = os.path.join(dest, "bin")
        if nbin not in os.environ.get("PATH", ""):
            os.environ["PATH"] = nbin + os.pathsep + os.environ.get("PATH", "")
        try:
            v = _sp.check_output([os.path.join(nbin, "node"), "--version"]).decode().strip()
            print(f"   ✓ Node.js installed ({v}) at {dest}", flush=True)
        except Exception:
            print(f"   ✓ Node.js installed at {dest}", flush=True)
    except Exception as e:
        print(f"   ⚠ Node.js install failed ({e}) — JS apps disabled", flush=True)


print("\n[1/3] Python dependencies", flush=True)
_bootstrap_python()
print("\n[2/3] Node.js runtime", flush=True)
_bootstrap_node()
print("\n[3/3] Starting bot…\n", flush=True)

import httpx
from telegram import Update, BotCommand
from telegram.error import RetryAfter
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ChatMemberHandler, filters, ContextTypes
)


def _load_token():
    t = os.environ.get("BOT_TOKEN", "").strip()
    if t:
        return t
    f = Path(_SCRIPT_DIR) / "bot_token.txt"
    if f.exists():
        try:
            return f.read_text(encoding="utf-8").strip()
        except Exception:
            return ""
    return ""


BOT_TOKEN = _load_token()
OWNER_ID = int(os.environ.get("OWNER_ID", "7681558495"))
ADMIN_IDS = [OWNER_ID]
BOT_USERNAME = "zm_hosting_bot"

BRAND = "PROFESSOR ZAPPY HOSTING"
VERSION = "V2"
FORCE_CHANNELS = ["@oldzappy", "@old_zappy_support"]
UPDATES_URL = "https://t.me/oldzappy"
SUPPORT_URL = "https://t.me/old_zappy_support"
WHATSAPP_URL = "https://www.whatsapp.com/channel/0029Vb8wlKRK0IBfMz9V0H0X"
WEBSITE_URL = "https://zm-hosting.xo.je"
OWNER_USERNAME = "zappymods"

FREE_FILE_LIMIT = 3
FREE_ZIP_LIMIT = 3
FREE_TOTAL_LIMIT = 3
ALLOWED_UPLOAD = (".js", ".py", ".zip")
MAX_FILE_SIZE = 20 * 1024 * 1024
MAX_ZIP_TOTAL = 70 * 1024 * 1024
MAX_LOG_BYTES = 5 * 1024 * 1024

DB_PATH = str(Path(_SCRIPT_DIR) / "professor_zappy_host.db")
HOST_ROOT = str(Path(_SCRIPT_DIR) / "hosted_files")

LOG_LINES = 40
NODE_BIN = "/home/container/.node/bin"
MONITOR_INTERVAL = 10
MAX_RESTARTS = 5
RESTART_WINDOW = 600
PAGE_SIZE = 8
HIDDEN_ENV = ("BOT_TOKEN",)
GROUP_REDIRECT_COOLDOWN_SEC = 120

logging.basicConfig(format="%(asctime)s | %(levelname)s | %(message)s", level=logging.INFO)
log = logging.getLogger("pz_host")
for _name in ("httpx", "httpcore", "telegram", "telegram.ext"):
    logging.getLogger(_name).setLevel(logging.WARNING)

RUNNING = {}
SHOULD_RUN = set()
STARTING = set()
RESTARTS = {}
_JOIN_CACHE = {}
RICH = {"ok": True, "warned": False}
HTTP = {"client": None}
GROUP_REDIRECT_COOLDOWN = {}


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


BOOT_TIME = now()


def host_root():
    p = Path(HOST_ROOT).resolve()
    p.mkdir(parents=True, exist_ok=True)
    return p


@contextmanager
def db():
    c = sqlite3.connect(DB_PATH, timeout=15)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def _ensure_col(c, table, col, ddl):
    try:
        cols = [r[1] for r in c.execute(f"PRAGMA table_info({table})").fetchall()]
        if col not in cols:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")
    except Exception as e:
        log.warning(f"ensure_col {table}.{col}: {e}")


def init_db():
    with db() as c:
        try:
            c.execute("PRAGMA journal_mode=WAL")
        except Exception:
            pass
        c.executescript("""
            CREATE TABLE IF NOT EXISTS users(
                user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT,
                joined_at TEXT, uploads INTEGER DEFAULT 0,
                is_premium INTEGER DEFAULT 0, premium_until TEXT, banned INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS apps(
                id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, name TEXT,
                folder TEXT UNIQUE, file_name TEXT, file_type TEXT,
                has_deps INTEGER DEFAULT 0, created_at TEXT, last_run TEXT,
                status TEXT DEFAULT 'stopped'
            );
            CREATE TABLE IF NOT EXISTS app_env(
                app_id INTEGER, key TEXT, value TEXT, PRIMARY KEY(app_id, key)
            );
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS logs(
                id INTEGER PRIMARY KEY AUTOINCREMENT, admin_id INTEGER,
                action TEXT, details TEXT, created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS premium_plans(
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, days INTEGER,
                price TEXT, currency TEXT, description TEXT,
                is_active INTEGER DEFAULT 1, created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS payment_methods(
                id INTEGER PRIMARY KEY AUTOINCREMENT, method_name TEXT,
                account_number TEXT, account_name TEXT, instructions TEXT,
                is_active INTEGER DEFAULT 1, created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS referrals(
                referrer_id INTEGER, referred_id INTEGER PRIMARY KEY,
                created_at TEXT, rewarded INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS referral_rewards(
                user_id INTEGER PRIMARY KEY, rewarded_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_apps_user ON apps(user_id);
            CREATE INDEX IF NOT EXISTS idx_ref_referrer ON referrals(referrer_id);
        """)
        _ensure_col(c, "apps", "auto_restart", "auto_restart INTEGER DEFAULT 1")
        _ensure_col(c, "apps", "custom_cmd", "custom_cmd TEXT")
        _ensure_col(c, "apps", "pid", "pid INTEGER")
        for k, v in [
            ("maintenance", "off"),
            ("free_file_limit", str(FREE_FILE_LIMIT)),
            ("free_zip_limit", str(FREE_ZIP_LIMIT)),
            ("free_total_limit", str(FREE_TOTAL_LIMIT)),
            ("max_zip_mb", "70"),
            ("referral_needed", "3"),
            ("referral_reward_days", "7"),
        ]:
            c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
        if c.execute("SELECT COUNT(*) FROM premium_plans").fetchone()[0] == 0:
            for name, days, price, cur, desc in [
                ("1 Month Premium", 30, "500", "PKR", "Unlimited apps · Unlimited ZIP · Priority support"),
                ("3 Months Premium", 90, "1200", "PKR", "Save 20% — best for long-term hosting"),
                ("Lifetime Premium", 36500, "5000", "PKR", "One-time payment — lifetime access"),
            ]:
                c.execute(
                    "INSERT INTO premium_plans(name,days,price,currency,description,is_active,created_at) VALUES(?,?,?,?,?,1,?)",
                    (name, days, price, cur, desc, now().isoformat()))
        if c.execute("SELECT COUNT(*) FROM payment_methods").fetchone()[0] == 0:
            c.execute(
                "INSERT INTO payment_methods(method_name,account_number,account_name,instructions,is_active,created_at) VALUES(?,?,?,?,1,?)",
                ("Easypaisa", "0300-0000000", "PROFESSOR ZAPPY", "Send amount and share screenshot to support.", now().isoformat()))
            c.execute(
                "INSERT INTO payment_methods(method_name,account_number,account_name,instructions,is_active,created_at) VALUES(?,?,?,?,1,?)",
                ("JazzCash", "0300-0000000", "PROFESSOR ZAPPY", "Send amount and share screenshot to support.", now().isoformat()))


def add_user(uid, un, fn):
    with db() as c:
        ex = c.execute("SELECT 1 FROM users WHERE user_id=?", (uid,)).fetchone()
        if ex is None:
            c.execute("INSERT INTO users(user_id,username,first_name,joined_at) VALUES(?,?,?,?)",
                      (uid, un or "", fn or "", now().isoformat()))
        else:
            c.execute("UPDATE users SET username=?, first_name=? WHERE user_id=?", (un or "", fn or "", uid))
        return ex is None


def get_user(uid):
    with db() as c:
        r = c.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()
        return dict(r) if r else None


def all_users():
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM users WHERE banned=0 ORDER BY joined_at DESC").fetchall()]


def users_page(offset, limit):
    with db() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM users ORDER BY joined_at DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()]


def count_users():
    with db() as c:
        return c.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def count_apps():
    with db() as c:
        return c.execute("SELECT COUNT(*) FROM apps").fetchone()[0]


def count_premium():
    with db() as c:
        return c.execute("SELECT COUNT(*) FROM users WHERE is_premium=1").fetchone()[0]


def count_banned():
    with db() as c:
        return c.execute("SELECT COUNT(*) FROM users WHERE banned=1").fetchone()[0]


def is_premium(uid):
    with db() as c:
        r = c.execute("SELECT is_premium, premium_until FROM users WHERE user_id=?", (uid,)).fetchone()
        if not r or not r["is_premium"]:
            return False
        try:
            if r["premium_until"] and datetime.fromisoformat(r["premium_until"]) < now():
                c.execute("UPDATE users SET is_premium=0 WHERE user_id=?", (uid,))
                return False
        except Exception:
            pass
        return True


def premium_until(uid):
    with db() as c:
        r = c.execute("SELECT premium_until FROM users WHERE user_id=?", (uid,)).fetchone()
        return (r["premium_until"] or "")[:10] if r else ""


def set_premium(uid, days):
    u = (now() + timedelta(days=days)).isoformat()
    with db() as c:
        c.execute("UPDATE users SET is_premium=1, premium_until=? WHERE user_id=?", (u, uid))


def remove_premium(uid):
    with db() as c:
        c.execute("UPDATE users SET is_premium=0, premium_until=NULL WHERE user_id=?", (uid,))


def ban_user(uid):
    with db() as c:
        c.execute("UPDATE users SET banned=1 WHERE user_id=?", (uid,))


def unban_user(uid):
    with db() as c:
        c.execute("UPDATE users SET banned=0 WHERE user_id=?", (uid,))


def user_apps(uid):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM apps WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall()]


def count_user_zips(uid):
    with db() as c:
        return c.execute("SELECT COUNT(*) FROM apps WHERE user_id=? AND LOWER(name) LIKE '%.zip'", (uid,)).fetchone()[0]


def count_user_regular(uid):
    with db() as c:
        return c.execute("SELECT COUNT(*) FROM apps WHERE user_id=? AND LOWER(name) NOT LIKE '%.zip'", (uid,)).fetchone()[0]


def count_user_total(uid):
    with db() as c:
        return c.execute("SELECT COUNT(*) FROM apps WHERE user_id=?", (uid,)).fetchone()[0]


def get_app(aid):
    with db() as c:
        r = c.execute("SELECT * FROM apps WHERE id=?", (aid,)).fetchone()
        return dict(r) if r else None


def apps_page(offset, limit):
    with db() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM apps ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()]


def create_app(uid, name, folder, fn, ft, hd=0):
    with db() as c:
        cur = c.execute(
            "INSERT INTO apps(user_id,name,folder,file_name,file_type,has_deps,created_at,status) "
            "VALUES(?,?,?,?,?,?,?,'stopped')",
            (uid, name, folder, fn, ft, hd, now().isoformat()))
        c.execute("UPDATE users SET uploads=uploads+1 WHERE user_id=?", (uid,))
        return cur.lastrowid


def set_app_deps(aid):
    with db() as c:
        c.execute("UPDATE apps SET has_deps=1 WHERE id=?", (aid,))


def update_app_status(aid, st, lr=None):
    with db() as c:
        if lr:
            c.execute("UPDATE apps SET status=?, last_run=? WHERE id=?", (st, lr, aid))
        else:
            c.execute("UPDATE apps SET status=? WHERE id=?", (st, aid))


def set_app_pid(aid, pid):
    with db() as c:
        c.execute("UPDATE apps SET pid=? WHERE id=?", (pid, aid))


def set_auto_restart(aid, on):
    with db() as c:
        c.execute("UPDATE apps SET auto_restart=? WHERE id=?", (1 if on else 0, aid))


def set_custom_cmd(aid, cmd):
    with db() as c:
        c.execute("UPDATE apps SET custom_cmd=? WHERE id=?", (cmd or None, aid))


def delete_app_rows(aid):
    with db() as c:
        c.execute("DELETE FROM apps WHERE id=?", (aid,))
        c.execute("DELETE FROM app_env WHERE app_id=?", (aid,))


def get_env(app_id):
    with db() as c:
        return {r["key"]: r["value"] for r in c.execute("SELECT key,value FROM app_env WHERE app_id=?", (app_id,)).fetchall()}


def set_env(app_id, key, value):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO app_env(app_id,key,value) VALUES(?,?,?)", (app_id, key, value))


def del_env(app_id, key):
    with db() as c:
        c.execute("DELETE FROM app_env WHERE app_id=? AND key=?", (app_id, key))


def clear_env(app_id):
    with db() as c:
        c.execute("DELETE FROM app_env WHERE app_id=?", (app_id,))


def get_setting(k, d=None):
    with db() as c:
        r = c.execute("SELECT value FROM settings WHERE key=?", (k,)).fetchone()
        return r["value"] if r else d


def set_setting(k, v):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (k, v))


def get_int_setting(k, d):
    try:
        return int(get_setting(k, str(d)))
    except Exception:
        return d


def get_free_file_limit():
    return get_int_setting("free_file_limit", FREE_FILE_LIMIT)


def get_free_zip_limit():
    return get_int_setting("free_zip_limit", FREE_ZIP_LIMIT)


def get_free_total_limit():
    return get_int_setting("free_total_limit", FREE_TOTAL_LIMIT)


def get_max_zip_mb():
    return get_int_setting("max_zip_mb", 70)


def get_referral_needed():
    return get_int_setting("referral_needed", 3)


def get_referral_reward_days():
    return get_int_setting("referral_reward_days", 7)


def add_log(aid, act, det=""):
    with db() as c:
        c.execute("INSERT INTO logs(admin_id,action,details,created_at) VALUES(?,?,?,?)",
                  (aid, act, det, now().isoformat()))


def get_logs(n=15):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (n,)).fetchall()]


def get_plans(active_only=True):
    with db() as c:
        q = "SELECT * FROM premium_plans" + (" WHERE is_active=1" if active_only else "") + " ORDER BY days ASC"
        return [dict(r) for r in c.execute(q).fetchall()]


def get_plan(pid):
    with db() as c:
        r = c.execute("SELECT * FROM premium_plans WHERE id=?", (pid,)).fetchone()
        return dict(r) if r else None


def create_plan(name, days, price, currency, description):
    with db() as c:
        cur = c.execute(
            "INSERT INTO premium_plans(name,days,price,currency,description,is_active,created_at) VALUES(?,?,?,?,?,1,?)",
            (name, days, price, currency, description, now().isoformat()))
        return cur.lastrowid


def update_plan_field(pid, field, value):
    if field not in ("name", "days", "price", "currency", "description", "is_active"):
        return
    with db() as c:
        c.execute(f"UPDATE premium_plans SET {field}=? WHERE id=?", (value, pid))


def delete_plan(pid):
    with db() as c:
        c.execute("DELETE FROM premium_plans WHERE id=?", (pid,))


def get_payment_methods(active_only=True):
    with db() as c:
        q = "SELECT * FROM payment_methods" + (" WHERE is_active=1" if active_only else "") + " ORDER BY id ASC"
        return [dict(r) for r in c.execute(q).fetchall()]


def get_payment_method(pid):
    with db() as c:
        r = c.execute("SELECT * FROM payment_methods WHERE id=?", (pid,)).fetchone()
        return dict(r) if r else None


def create_payment_method(name, number, acc_name, instructions):
    with db() as c:
        cur = c.execute(
            "INSERT INTO payment_methods(method_name,account_number,account_name,instructions,is_active,created_at) VALUES(?,?,?,?,1,?)",
            (name, number, acc_name, instructions, now().isoformat()))
        return cur.lastrowid


def update_payment_field(pid, field, value):
    if field not in ("method_name", "account_number", "account_name", "instructions", "is_active"):
        return
    with db() as c:
        c.execute(f"UPDATE payment_methods SET {field}=? WHERE id=?", (value, pid))


def delete_payment_method(pid):
    with db() as c:
        c.execute("DELETE FROM payment_methods WHERE id=?", (pid,))


def get_referral_count(uid):
    with db() as c:
        return c.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (uid,)).fetchone()[0]


def add_referral(referrer_id, referred_id):
    if referrer_id == referred_id:
        return False
    with db() as c:
        ex = c.execute("SELECT 1 FROM referrals WHERE referred_id=?", (referred_id,)).fetchone()
        if ex:
            return False
        c.execute("INSERT INTO referrals(referrer_id,referred_id,created_at,rewarded) VALUES(?,?,?,0)",
                  (referrer_id, referred_id, now().isoformat()))
    return True


def get_referral_leaderboard(limit=10):
    with db() as c:
        return [dict(r) for r in c.execute("""
            SELECT r.referrer_id, COUNT(*) as cnt, u.first_name, u.username
            FROM referrals r LEFT JOIN users u ON u.user_id=r.referrer_id
            GROUP BY r.referrer_id ORDER BY cnt DESC LIMIT ?
        """, (limit,)).fetchall()]


def check_and_reward_referral(uid):
    needed = get_referral_needed()
    days = get_referral_reward_days()
    if needed <= 0 or days <= 0:
        return False
    with db() as c:
        if c.execute("SELECT 1 FROM referral_rewards WHERE user_id=?", (uid,)).fetchone():
            return False
        cnt = c.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=?", (uid,)).fetchone()[0]
        if cnt < needed:
            return False
    set_premium(uid, days)
    with db() as c:
        c.execute("INSERT OR IGNORE INTO referral_rewards(user_id,rewarded_at) VALUES(?,?)", (uid, now().isoformat()))
        c.execute("UPDATE referrals SET rewarded=1 WHERE referrer_id=?", (uid,))
    return True


def referral_link(uid):
    return f"https://t.me/{BOT_USERNAME}?start=ref_{uid}"


def esc(s):
    return html.escape(str(s), quote=False)


def plain(h):
    return html.unescape(re.sub(r"<[^>]+>", "", str(h)))


def human_size(b):
    if not b:
        return "0 B"
    b = float(b)
    for u in ["B", "KB", "MB", "GB"]:
        if b < 1024:
            return f"{b:.1f} {u}"
        b /= 1024
    return f"{b:.1f} TB"


def safe_name(n):
    n = os.path.basename(str(n).replace("\\", "/"))
    stem, ext = os.path.splitext(n)
    stem = re.sub(r"[^A-Za-z0-9_.-]", "_", stem).strip("._") or "file"
    ext = re.sub(r"[^A-Za-z0-9.]", "", ext)[:10]
    return stem[:40] + ext


def app_folder(uid, fn):
    return f"{uid}_{safe_name(os.path.splitext(fn)[0])}_{int(time.time())}"


def app_log_path(folder):
    return host_root() / folder / "app.log"


def safe_int(v, d=0):
    try:
        return int(v)
    except Exception:
        return d


def dw(s):
    t = 0
    for ch in str(s):
        if unicodedata.combining(ch) or ch in ("️", "‍"):
            continue
        t += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return t


def clip(s, n):
    s = str(s)
    if dw(s) <= n:
        return s
    out, w = "", 0
    for ch in s:
        cw = dw(ch)
        if w + cw > n - 1:
            break
        out += ch
        w += cw
    return out + "…"


def pad(s, n):
    return s + " " * max(0, n - dw(s))


def bar(p, n=10):
    p = max(0, min(100, int(p)))
    f = int(round(n * p / 100))
    return "▰" * f + "▱" * (n - f)


def mask(v):
    v = str(v)
    if len(v) <= 4:
        return "••••"
    return v[:2] + "•" * min(8, len(v) - 2)


def uptime_str(started):
    if not started:
        return "—"
    d = int((now() - started).total_seconds())
    dd, r = divmod(d, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    if dd:
        return f"{dd}d {h}h {m}m"
    if h:
        return f"{h}h {m}m {s}s"
    return f"{m}m {s}s"


def fdate(s):
    return (s or "")[:10] or "—"


def btn_kw(text, cb=None, url=None, style=None):
    d = {"text": text}
    if url:
        d["url"] = url
    else:
        d["callback_data"] = cb
    if style:
        d["style"] = style
    return d


def P(t, cb=None, url=None):
    return btn_kw(t, cb, url, "primary")


def G(t, cb=None, url=None):
    return btn_kw(t, cb, url, "success")


def R(t, cb=None, url=None):
    return btn_kw(t, cb, url, "danger")


class S:
    def __init__(self, title="", icon="", kb=None):
        self.title = title
        self.icon = icon
        self.kb = kb or []
        self.blocks = []

    def p(self, t):
        self.blocks.append(("p", t))
        return self

    def table(self, head, rows, aligns=None):
        self.blocks.append(("table", head, rows, aligns))
        return self

    def kv(self, rows, head=("Information", "Details")):
        return self.table(head, [[f"{e} {l}", v] for e, l, v in rows])

    def quote(self, t):
        self.blocks.append(("quote", t))
        return self

    def hr(self):
        self.blocks.append(("hr",))
        return self

    def ul(self, items):
        self.blocks.append(("ul", items))
        return self

    def code(self, t):
        self.blocks.append(("code", t))
        return self

    def fold(self, summary, t):
        self.blocks.append(("fold", summary, t))
        return self


def render_rich(s):
    out = []
    if s.title:
        out.append(f"<h3>{s.icon + ' ' if s.icon else ''}{s.title}</h3>")
    for b in s.blocks:
        k = b[0]
        if k == "p":
            out.append(f"<p>{b[1]}</p>")
        elif k == "table":
            head, rows, aligns = b[1], b[2], b[3]
            aligns = aligns or ("left",) * len(head)
            t = ["<table bordered striped>"]
            t.append("<tr>" + "".join(
                f'<th align="{aligns[i]}" valign="middle">{h}</th>' for i, h in enumerate(head)) + "</tr>")
            for r in rows:
                t.append("<tr>" + "".join(
                    f'<td align="{aligns[i]}" valign="middle">{c if str(c).strip() else "—"}</td>'
                    for i, c in enumerate(r)) + "</tr>")
            t.append("</table>")
            out.append("".join(t))
        elif k == "quote":
            out.append(f"<blockquote>{b[1]}</blockquote>")
        elif k == "hr":
            out.append("<hr/>")
        elif k == "ul":
            out.append("<ul>" + "".join(f"<li>{i}</li>" for i in b[1]) + "</ul>")
        elif k == "code":
            out.append(f"<pre>{esc(b[1]) or '(empty)'}</pre>")
        elif k == "fold":
            out.append(f"<details><summary>{b[1]}</summary><p>{b[2]}</p></details>")
    return "".join(out)


def classic_table(head, rows):
    cols = len(head)
    data = [[plain(c) for c in r] for r in rows]
    cap = max(8, 42 // cols)
    widths = []
    for i in range(cols):
        w = max([dw(head[i])] + [dw(clip(r[i], cap)) for r in data])
        widths.append(min(w, cap))
    top = "┌" + "┬".join("─" * (w + 2) for w in widths) + "┐"
    mid = "├" + "┼".join("─" * (w + 2) for w in widths) + "┤"
    bot = "└" + "┴".join("─" * (w + 2) for w in widths) + "┘"
    lines = [top, "│ " + " │ ".join(pad(clip(head[i], widths[i]), widths[i]) for i in range(cols)) + " │", mid]
    for r in data:
        lines.append("│ " + " │ ".join(pad(clip(r[i], widths[i]), widths[i]) for i in range(cols)) + " │")
    lines.append(bot)
    return "<pre>" + esc("\n".join(lines)) + "</pre>"


def render_classic(s):
    out = []
    if s.title:
        out.append(f"{s.icon + ' ' if s.icon else ''}<b>{s.title}</b>")
    for b in s.blocks:
        k = b[0]
        if k == "p":
            out.append(b[1])
        elif k == "table":
            out.append(classic_table(b[1], b[2]))
        elif k == "quote":
            out.append(f"<blockquote>{b[1]}</blockquote>")
        elif k == "hr":
            out.append("──────────────")
        elif k == "ul":
            out.append("\n".join(f"• {i}" for i in b[1]))
        elif k == "code":
            out.append(f"<pre>{esc(b[1]) or '(empty)'}</pre>")
        elif k == "fold":
            out.append(f"<blockquote expandable><b>{b[1]}</b>\n{b[2]}</blockquote>")
    return "\n\n".join(out)[:4000]


class ApiError(Exception):
    def __init__(self, code, desc):
        super().__init__(f"{code}: {desc}")
        self.code = code
        self.desc = desc or ""


async def api(method, payload):
    if HTTP["client"] is None:
        HTTP["client"] = httpx.AsyncClient(timeout=httpx.Timeout(40.0, connect=15.0))
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    for _ in range(3):
        r = await HTTP["client"].post(url, json=payload)
        try:
            data = r.json()
        except Exception:
            raise ApiError(r.status_code, r.text[:200])
        if data.get("ok"):
            return data["result"]
        code = data.get("error_code", 0)
        desc = data.get("description", "")
        if code == 429:
            wait = safe_int((data.get("parameters") or {}).get("retry_after"), 1)
            await asyncio.sleep(min(wait, 10) + 0.5)
            continue
        raise ApiError(code, desc)
    raise ApiError(429, "flood control")


def _mid(res, fallback):
    if isinstance(res, dict) and res.get("message_id"):
        return res["message_id"]
    return fallback


async def push(chat_id, s, message_id=None):
    markup = {"inline_keyboard": s.kb} if s.kb else None
    if RICH["ok"]:
        try:
            body = {"chat_id": chat_id, "rich_message": {"html": render_rich(s)}}
            if markup:
                body["reply_markup"] = markup
            if message_id:
                body["message_id"] = message_id
                res = await api("editMessageText", body)
            else:
                res = await api("sendRichMessage", body)
            return _mid(res, message_id)
        except ApiError as e:
            d = e.desc.lower()
            if "not modified" in d:
                return message_id
            if e.code == 404 or "method" in d and "not" in d or "unknown" in d and "rich" in d:
                RICH["ok"] = False
            if not RICH["warned"]:
                RICH["warned"] = True
                log.warning(f"rich message failed, using classic fallback: {e}")
        except Exception as e:
            log.warning(f"rich transport error: {e}")
    body = {"chat_id": chat_id, "text": render_classic(s), "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True}}
    if markup:
        body["reply_markup"] = markup
    if message_id:
        body["message_id"] = message_id
        try:
            res = await api("editMessageText", body)
            return _mid(res, message_id)
        except ApiError as e:
            d = e.desc.lower()
            if "not modified" in d:
                return message_id
            if "not found" in d or "can't be edited" in d or "message to edit" in d:
                body.pop("message_id", None)
                res = await api("sendMessage", body)
                return _mid(res, None)
            raise
    res = await api("sendMessage", body)
    return _mid(res, None)


async def show(q, s):
    if not q.message:
        return None
    return await push(q.message.chat.id, s, q.message.message_id)


async def safe_answer(q, text=None, alert=False):
    try:
        await q.answer(text=(text[:200] if text else None), show_alert=bool(alert and text))
    except Exception:
        pass


async def run_blocking(fn, *a):
    return await asyncio.get_running_loop().run_in_executor(None, fn, *a)


class Loader:
    FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(self, chat_id, message_id, title, steps, icon="⏳"):
        self.chat_id = chat_id
        self.mid = message_id
        self.title = title
        self.steps = steps
        self.icon = icon
        self.cur = 0
        self.i = 0
        self.pct = 0
        self.note = ""
        self.task = None
        self.lock = asyncio.Lock()

    def screen(self):
        s = S(self.title, self.icon)
        rows = []
        for i, name in enumerate(self.steps):
            if i < self.cur:
                st = "✅ Done"
            elif i == self.cur:
                st = f"{self.FRAMES[self.i % len(self.FRAMES)]} Working…"
            else:
                st = "⏳ Waiting"
            rows.append([f"{i + 1}. {name}", st])
        s.table(("Step", "Status"), rows)
        s.p(f"<b>{bar(self.pct)}  {int(self.pct)}%</b>")
        if self.note:
            s.quote(self.note)
        return s

    async def render(self):
        async with self.lock:
            try:
                self.mid = await push(self.chat_id, self.screen(), self.mid) or self.mid
            except Exception as e:
                log.debug(f"loader render: {e}")

    async def _tick(self):
        try:
            while True:
                await asyncio.sleep(1.2)
                self.i += 1
                hi = (self.cur + 1) / max(1, len(self.steps)) * 100 - 3
                self.pct = min(hi, self.pct + 2)
                await self.render()
        except asyncio.CancelledError:
            return

    async def start(self):
        await self.render()
        self.task = asyncio.create_task(self._tick())

    async def step(self, n, note=""):
        self.cur = n
        self.pct = max(self.pct, n / max(1, len(self.steps)) * 100)
        self.note = note
        await self.render()

    async def stop(self):
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except BaseException:
                pass
            self.task = None
        async with self.lock:
            pass


def build_env(extra=None):
    env = os.environ.copy()
    for k in HIDDEN_ENV:
        env.pop(k, None)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["NPM_CONFIG_UPDATE_NOTIFIER"] = "false"
    env["NPM_CONFIG_FUND"] = "false"
    env["NPM_CONFIG_AUDIT"] = "false"

    paths = []

    node_bin = Path(NODE_BIN)
    if node_bin.exists():
        paths.append(str(node_bin))

    for p in os.environ.get("PATH", "").split(os.pathsep):
        if p and p not in paths:
            paths.append(p)

    local_bin = Path("/home/container/.local/bin")
    if local_bin.exists() and str(local_bin) not in paths:
        paths.append(str(local_bin))

    old = env.get("PATH", "")
    if old:
        for p in old.split(os.pathsep):
            if p and p not in paths:
                paths.append(p)

    env["PATH"] = os.pathsep.join(dict.fromkeys(paths))

    if extra:
        env.update({str(k): str(v) for k, v in extra.items()})
    return env


def node_available():
    try:
        return _sp.run(["node", "--version"], capture_output=True, timeout=10, env=build_env()).returncode == 0
    except Exception:
        return False


def npm_available():
    try:
        return sp.run(["npm", "--version"], capture_output=True, timeout=10, env=build_env()).returncode == 0
    except Exception:
        return False


def node_version():
    try:
        r = sp.run(["node", "--version"], capture_output=True, timeout=10, env=build_env())
        if r.returncode == 0:
            return r.stdout.decode().strip()
    except Exception:
        pass
    return ""


def project_dir_for(fp, entry_rel):
    fp = fp.resolve()
    if entry_rel and entry_rel != "__npm_start__":
        entry_path = (fp / entry_rel).resolve()
        cur = entry_path.parent if (entry_path.is_file() or not entry_path.exists()) else entry_path
    else:
        cur = fp
    while True:
        if (cur / "package.json").exists():
            return cur
        if cur == fp or cur.parent == cur:
            break
        cur = cur.parent
    if (fp / "package.json").exists():
        return fp
    c = []
    for p in fp.rglob("package.json"):
        if "node_modules" not in p.parts:
            c.append(p.parent)
    if c:
        c.sort(key=lambda p: len(str(p)))
        return c[0]
    return fp


def read_package_json(fp):
    p = fp / "package.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        return None


def find_project_in_zip(fp):
    pkgs = [p for p in fp.rglob("package.json") if "node_modules" not in p.parts]
    if not pkgs:
        return None
    pkgs.sort(key=lambda p: len(str(p)))
    best = pkgs[0]
    proj_dir = best.parent
    entry_rel = None
    try:
        pkg = json.loads(best.read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        pkg = None
    if pkg:
        main = pkg.get("main")
        if main:
            cand = proj_dir / main
            if cand.exists() and cand.is_file():
                entry_rel = str(cand.relative_to(fp))
            else:
                for ext in (".js", ".mjs", ".cjs"):
                    c2 = proj_dir / (main + ext)
                    if c2.exists() and c2.is_file():
                        entry_rel = str(c2.relative_to(fp))
                        break
        if not entry_rel and (pkg.get("scripts") or {}).get("start"):
            entry_rel = "__npm_start__"
    if not entry_rel:
        jss = sorted([p for p in proj_dir.rglob("*.js") if "node_modules" not in p.parts])
        if jss:
            pref = [p for p in jss if p.name in ("index.js", "main.js", "app.js", "bot.js", "server.js")]
            chosen = pref[0] if pref else jss[0]
            entry_rel = str(chosen.relative_to(fp))
    return proj_dir, entry_rel


def detect_entry(fp):
    try:
        res = find_project_in_zip(fp)
    except Exception as e:
        log.warning(f"find_project: {e}")
        res = None
    if res and res[1]:
        return res[1], "js"
    pys = sorted([p for p in fp.rglob("*.py") if not p.name.startswith("_")
                  and p.name != "setup.py" and "_deps" not in p.parts and "node_modules" not in p.parts])
    if pys:
        cand = [p for p in pys if p.name in ("main.py", "app.py", "bot.py")]
        ch = cand[0] if cand else pys[0]
        return str(ch.relative_to(fp)), "py"
    jss = sorted([p for p in fp.rglob("*.js") if "node_modules" not in p.parts])
    if jss:
        cand = [p for p in jss if p.name in ("index.js", "main.js", "app.js", "bot.js", "server.js")]
        ch = cand[0] if cand else jss[0]
        return str(ch.relative_to(fp)), "js"
    return None, None


def extract_zip(data, fp):
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        total = sum(i.file_size for i in zf.infolist())
        if total > get_max_zip_mb() * 1024 * 1024:
            raise RuntimeError(f"ZIP is larger than the {get_max_zip_mb()}MB extraction limit")
        zf.extractall(fp)


def install_deps_py(fp):
    fp = fp.resolve()
    target = (fp / "_deps").resolve()
    req = fp / "requirements.txt"
    if not req.exists():
        for r in fp.rglob("requirements.txt"):
            if "_deps" not in r.parts and "node_modules" not in r.parts:
                req = r
                break
    if not req.exists():
        return True, "No requirements.txt"
    target.mkdir(parents=True, exist_ok=True)
    env = build_env()
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    env["PIP_NO_CACHE_DIR"] = "1"
    cmd = [sys.executable, "-m", "pip", "install", "--target", str(target), "--upgrade",
           "--no-cache-dir", "--disable-pip-version-check", "-r", str(req)]
    try:
        r = sp.run(cmd, cwd=str(req.parent), capture_output=True, timeout=900, env=env)
        if r.returncode == 0:
            return True, "Python packages installed"
        return False, (r.stderr or b"").decode("utf-8", errors="ignore")[-600:] or "pip failed"
    except sp.TimeoutExpired:
        return False, "pip timed out"
    except Exception as e:
        return False, str(e)


def install_deps_js(fp, entry_rel=None):
    fp = fp.resolve()
    work = project_dir_for(fp, entry_rel) if entry_rel else fp
    pkg = work / "package.json"
    if not pkg.exists():
        return True, "No package.json"
    if not npm_available():
        return False, "npm is not installed on this host"
    log_file = work / "npm_install.log"
    env = build_env()
    attempts = []
    if (work / "package-lock.json").exists():
        attempts.append(["npm", "ci", "--no-audit", "--no-fund", "--legacy-peer-deps"])
    attempts += [
        ["npm", "install", "--no-audit", "--no-fund", "--include=dev", "--legacy-peer-deps"],
        ["npm", "install", "--no-audit", "--no-fund", "--legacy-peer-deps"],
        ["npm", "install", "--no-audit", "--no-fund", "--force"],
        ["npm", "install", "--no-audit", "--no-fund"],
    ]
    last = ""
    for i, cmd in enumerate(attempts):
        try:
            with open(log_file, "a", encoding="utf-8", errors="ignore") as lf:
                lf.write(f"\n\n===== TRY {i + 1}: {' '.join(cmd)} (cwd={work}) =====\n")
                lf.flush()
                r = sp.run(cmd, cwd=str(work), stdout=lf, stderr=sp.STDOUT, timeout=1200, env=env)
            if r.returncode == 0:
                nm = work / "node_modules"
                if nm.exists() and any(nm.iterdir()):
                    return True, f"npm packages installed ({len([x for x in nm.iterdir() if x.is_dir()])} pkgs)"
                last = "npm exit 0 but node_modules empty"
                continue
            last = f"npm method {i + 1} failed (code {r.returncode})"
        except sp.TimeoutExpired:
            last = f"npm method {i + 1} timed out"
        except FileNotFoundError:
            last = "npm not found"
            break
        except Exception as e:
            last = str(e)
    return False, last or "npm install failed"


def install_deps(fp, ftype, entry_rel=None):
    if ftype == "py":
        return install_deps_py(fp)
    if ftype == "js":
        return install_deps_js(fp, entry_rel)
    return True, "Nothing to install"


def is_running(folder):
    i = RUNNING.get(folder)
    if not i:
        return False
    p = i.get("proc")
    return p is not None and p.poll() is None


def _kill_group(p, sig):
    try:
        os.killpg(os.getpgid(p.pid), sig)
    except Exception:
        try:
            if sig == signal.SIGKILL:
                p.kill()
            else:
                p.terminate()
        except Exception:
            pass


def stop_process(folder):
    i = RUNNING.get(folder)
    if not i:
        return False
    p = i.get("proc")
    if p and p.poll() is None:
        _kill_group(p, signal.SIGTERM)
        try:
            p.wait(timeout=5)
        except Exception:
            _kill_group(p, signal.SIGKILL)
            try:
                p.wait(timeout=3)
            except Exception:
                pass
    try:
        i["log_fh"].close()
    except Exception:
        pass
    RUNNING.pop(folder, None)
    try:
        set_app_pid(i.get("app_id"), None)
    except Exception:
        pass
    return True


def stop_app(app, status="stopped"):
    SHOULD_RUN.discard(app["folder"])
    RESTARTS.pop(app["folder"], None)
    stop_process(app["folder"])
    update_app_status(app["id"], status)


def stop_all_processes():
    for folder in list(RUNNING.keys()):
        SHOULD_RUN.discard(folder)
        stop_process(folder)


def kill_stale(pid):
    try:
        cwd = os.readlink(f"/proc/{pid}/cwd")
        if str(host_root()) in cwd:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
            return True
    except Exception:
        pass
    return False


def tail_text(path, n_lines, max_bytes=65536):
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - max_bytes))
        data = f.read().decode("utf-8", errors="ignore")
    return "\n".join(data.splitlines()[-n_lines:]).strip()


def read_log(folder, n=LOG_LINES):
    p = app_log_path(folder)
    if not p.exists():
        return "(no output yet)"
    try:
        return tail_text(p, n) or "(no output yet)"
    except Exception as e:
        return f"(error: {e})"


def rotate_log(path):
    try:
        if path.exists() and path.stat().st_size > MAX_LOG_BYTES:
            keep = tail_text(path, 4000, 1024 * 1024)
            path.write_text(keep + "\n", encoding="utf-8")
    except Exception:
        pass


def entry_workdir(app, fp):
    if app["file_type"] == "py":
        ep = (fp / app["file_name"]).resolve()
        return ep.parent if ep.parent.exists() else fp
    return project_dir_for(fp, app["file_name"])


def _resolve_cmd(app, fp, env):
    if app["file_type"] == "py":
        deps = (fp / "_deps").resolve()
        if deps.exists():
            old = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = str(deps) + (os.pathsep + old if old else "")
        work = entry_workdir(app, fp)
        if app.get("custom_cmd"):
            try:
                return shlex.split(app["custom_cmd"]), work, "custom"
            except ValueError as e:
                return None, None, f"Bad custom command: {e}"
        entry = (fp / app["file_name"]).resolve()
        if not entry.exists():
            return None, None, f"Entry not found: {app['file_name']}"
        return [sys.executable, "-u", entry.name], work, "python"
    if app["file_type"] == "js":
        if not node_available():
            return None, None, "Node.js is not installed"
        work = project_dir_for(fp, app["file_name"])
        paths_np = []
        nm = work / "node_modules"
        if nm.exists():
            paths_np.append(str(nm))
        nm_root = fp / "node_modules"
        if nm_root.exists() and nm_root != nm:
            paths_np.append(str(nm_root))
        if paths_np:
            old_np = env.get("NODE_PATH", "")
            if old_np:
                paths_np.append(old_np)
            env["NODE_PATH"] = os.pathsep.join(paths_np)
        if app.get("custom_cmd"):
            try:
                return shlex.split(app["custom_cmd"]), work, "custom"
            except ValueError as e:
                return None, None, f"Bad custom command: {e}"
        pkg = read_package_json(work)
        has_start = bool(pkg and (pkg.get("scripts") or {}).get("start"))
        if app["file_name"] == "__npm_start__":
            if not has_start:
                return None, None, "No start script in package.json"
            if not npm_available():
                return None, None, "npm is not installed"
            return ["npm", "start"], work, "npm"
        entry_abs = (fp / app["file_name"]).resolve()
        if not entry_abs.exists():
            return None, None, f"Entry not found: {app['file_name']}"
        try:
            rel = str(entry_abs.relative_to(work))
        except Exception:
            rel = app["file_name"]
        return ["node", rel], work, "node"
    return None, None, "Unsupported file type"


def start_process(app):
    folder = app["folder"]
    fp = (host_root() / folder).resolve()
    if not fp.exists():
        return False, "Project folder is missing"
    if is_running(folder):
        return False, "Already running"
    old = RUNNING.pop(folder, None)
    if old:
        try:
            old["log_fh"].close()
        except Exception:
            pass
    env = build_env(get_env(app["id"]))
    cmd, cwd, tag = _resolve_cmd(app, fp, env)
    if cmd is None:
        return False, tag
    log_file = fp / "app.log"
    rotate_log(log_file)
    log_fh = open(log_file, "a", encoding="utf-8", errors="ignore")
    log_fh.write(f"\n\n===== START {now().isoformat()} =====\n")
    log_fh.write(f"[root] {fp}\n[file] {app['file_name']}\n[type] {app['file_type']}\n")
    log_fh.write(f"[cwd] {cwd}\n[cmd] {' '.join(cmd)}\n[env] {len(get_env(app['id']))} vars\n\n")
    log_fh.flush()
    try:
        p = sp.Popen(cmd, cwd=str(cwd), stdout=log_fh, stderr=sp.STDOUT, env=env, start_new_session=True)
    except FileNotFoundError as e:
        log_fh.close()
        return False, f"Runtime not found ({cmd[0]}): {e}"
    except Exception as e:
        log_fh.close()
        return False, str(e)
    RUNNING[folder] = {"proc": p, "log_fh": log_fh, "cmd": " ".join(cmd),
                       "started": now(), "app_id": app["id"]}
    set_app_pid(app["id"], p.pid)
    return True, "started"


def verify_alive(folder, wait_sec=10):
    i = RUNNING.get(folder)
    if not i:
        return False, "Process was not started"
    p = i["proc"]
    for _ in range(wait_sec * 2):
        if p.poll() is not None:
            break
        time.sleep(0.5)
    code = p.poll()
    if code is None:
        return True, "alive"
    try:
        i["log_fh"].flush()
        i["log_fh"].close()
    except Exception:
        pass
    RUNNING.pop(folder, None)
    set_app_pid(i.get("app_id"), None)
    return False, f"Process exited with code {code}"


def status_badge(a):
    if is_running(a["folder"]):
        return "🟢 Running"
    if a.get("status") in ("error", "crashed"):
        return "🟠 Crashed"
    return "🔴 Stopped"


def type_badge(a):
    return "🐍 Python" if a["file_type"] == "py" else "🟨 Node.js"


def plan_badge(uid):
    return "⭐ Premium" if is_premium(uid) else "🆓 Free"


def own_app(aid, uid):
    a = get_app(aid)
    if a and (a["user_id"] == uid or uid in ADMIN_IDS):
        return a
    return None


async def group_redirect(chat_id, user):
    if not user:
        return
    key = (chat_id, user.id)
    now_ts = time.time()
    if now_ts - GROUP_REDIRECT_COOLDOWN.get(key, 0) < GROUP_REDIRECT_COOLDOWN_SEC:
        return
    GROUP_REDIRECT_COOLDOWN[key] = now_ts
    s = S("HELLO!", "👋")
    s.p("<b>I work only in PRIVATE chat</b> — that's where you can host your Python &amp; Node.js apps 24/7.\n\n"
        "Tap the button below to open me in DM 👇")
    s.kb = [[G("🚀 Open Private Chat", url=f"https://t.me/{BOT_USERNAME}?start=fromgroup")]]
    try:
        await push(chat_id, s)
    except Exception:
        pass


def main_kb(uid):
    rows = [
        [P("👤 Account", "acct"), P("📂 My Apps", "apps:0")],
        [P("🚀 Upload App", "up:file"), G("📦 Upload ZIP", "up:zip")],
        [G("💎 Premium", "prem"), G("👥 Referral", "referral")],
        [G("🏆 Leaderboard", "leaderboard"), P("📖 Help", "help")],
        [R("📏 Limits", "limits"), P("📊 Stats", "stats")],
        [G("🎧 Support", url=SUPPORT_URL), G("📢 Main Channel ↗", url=UPDATES_URL)],
        [P("👨‍💻 Developer ↗", url=SUPPORT_URL)],
    ]
    if uid in ADMIN_IDS:
        rows.insert(0, [R("⚙️ Admin Panel", "admin")])
    return rows


def back_row(cb="home"):
    return [P("◀️ Back", cb)]


def scr_dashboard(u):
    apps = user_apps(u.id)
    running = sum(1 for a in apps if is_running(a["folder"]))
    s = S("PROFESSOR ZAPPY HOSTING", "🚀")
    s.p("<i>Host Python &amp; Node.js bots 24/7 — upload, configure and go live in seconds.</i>")
    s.kv([
        ("👑", "Creator", f'<a href="{SUPPORT_URL}">PROFESSOR ZAPPY</a>'),
        ("🚀", "Version", VERSION),
        ("🤖", "Mode Bot", "HOSTING BOT"),
        ("🟢", "Status", "Online"),
        ("💎", "Your Plan", plan_badge(u.id)),
        ("📦", "Your Apps", f"{len(apps)} total · {running} running"),
    ])
    s.hr()
    s.p("<b>💎 Choose an option below:</b>")
    s.kb = main_kb(u.id)
    return s


def scr_join(uid, status):
    s = S("ACCESS REQUIRED", "🔐")
    s.p("Join our channels to unlock the hosting panel, then tap <b>Continue</b>.")
    rows = []
    for ch in FORCE_CHANNELS:
        ok = status.get(ch)
        rows.append([f'<a href="https://t.me/{ch.lstrip("@")}">{esc(ch)}</a>', "✅ Joined" if ok else "❌ Not joined"])
    s.table(("Channel", "Status"), rows)
    kb = []
    for ch in FORCE_CHANNELS:
        lb = "📢 Join Updates" if "support" not in ch else "💬 Join Support"
        kb.append([btn_kw(lb, url=f"https://t.me/{ch.lstrip('@')}", style="primary")])
    kb.append([G("✅ I Have Joined — Continue", "verify_join")])
    s.kb = kb
    return s


def scr_banned():
    s = S("ACCESS DENIED", "🚫")
    s.p("Your account has been banned. Contact support if you think this is a mistake.")
    s.kb = [[P("🎧 Support", url=SUPPORT_URL)]]
    return s


def scr_maintenance():
    s = S("UNDER MAINTENANCE", "🛠")
    s.p("We are upgrading the platform. Your running apps are safe — please check back in a few minutes.")
    s.kb = [[P("📢 Updates", url=UPDATES_URL)]]
    return s


def scr_account(u):
    row = get_user(u.id) or {}
    apps = user_apps(u.id)
    running = sum(1 for a in apps if is_running(a["folder"]))
    plan = plan_badge(u.id)
    if is_premium(u.id) and premium_until(u.id):
        plan += f" · until {premium_until(u.id)}"
    s = S("ACCOUNT INFO", "👤")
    s.kv([
        ("🙍", "Name", esc(clip(u.first_name or "—", 20))),
        ("🔖", "Username", f"@{esc(u.username)}" if u.username else "—"),
        ("🆔", "User ID", f"<code>{u.id}</code>"),
        ("💎", "Plan", plan),
        ("📦", "Total Apps", str(len(apps))),
        ("🟢", "Running", str(running)),
        ("📅", "Joined", fdate(row.get("joined_at"))),
    ])
    s.kb = [[P("📂 My Apps", "apps:0"), G("💎 Premium", "prem")], back_row()]
    return s


def scr_limits(u):
    prem = is_premium(u.id)
    s = S("ACCOUNT LIMITS", "📏")
    fu = count_user_regular(u.id)
    zu = count_user_zips(u.id)
    tu = count_user_total(u.id)
    s.kv([
        ("📄", "Files", "♾️ Unlimited" if prem else f"{fu} / {get_free_file_limit()}"),
        ("📦", "ZIP Projects", "♾️ Unlimited" if prem else f"{zu} / {get_free_zip_limit()}"),
        ("🗂", "Total Apps", "♾️ Unlimited" if prem else f"{tu} / {get_free_total_limit()}"),
        ("💾", "Max File Size", human_size(MAX_FILE_SIZE)),
        ("🗜", "Max ZIP Extract", f"{get_max_zip_mb()} MB"),
        ("♻️", "Auto-Restart", "Enabled"),
        ("💎", "Your Plan", plan_badge(u.id)),
    ], head=("Limit", "Value"))
    if not prem:
        s.quote("Upgrade to <b>Premium</b> to remove every limit and get priority support.")
        s.kb = [[R("👑 Buy Premium", "prem")], back_row()]
    else:
        s.kb = [back_row()]
    return s


def scr_stats(u):
    apps = user_apps(u.id)
    running = sum(1 for a in apps if is_running(a["folder"]))
    nv = node_version()
    s = S("PLATFORM STATS", "📊")
    s.kv([
        ("👥", "Total Users", str(count_users())),
        ("📦", "Your Apps", str(len(apps))),
        ("🟢", "Your Running", str(running)),
        ("🐍", "Python", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"),
        ("🟨", "Node.js", nv or "Not installed"),
        ("📦", "npm", "Installed" if npm_available() else "Not installed"),
        ("⏱", "Bot Uptime", uptime_str(BOOT_TIME)),
    ])
    s.kb = [[P("🔄 Refresh", "stats")], back_row()]
    return s


def scr_premium(u):
    plans = get_plans(active_only=True)
    s = S("PREMIUM PLANS", "💎")
    s.p("<i>Unlock unlimited apps, unlimited ZIPs, priority support and more.</i>")
    s.table(("Feature", "🆓 Free", "⭐ Premium"), [
        ["📄 Files", str(get_free_file_limit()), "♾️ Unlimited"],
        ["📦 ZIP projects", str(get_free_zip_limit()), "♾️ Unlimited"],
        ["🗂 Total Apps", str(get_free_total_limit()), "♾️ Unlimited"],
        ["♻️ Auto-restart", "✅", "✅"],
        ["⚡ Support", "Standard", "Priority"],
        ["🔒 Storage", "Standard", "Permanent"],
    ])
    s.p(f"<b>Your current plan:</b> {plan_badge(u.id)}")
    if not plans:
        s.quote("No plans configured yet. Please contact support.")
        s.kb = [[G("🎧 Support", url=SUPPORT_URL)], back_row()]
        return s
    s.p("<b>💎 Choose a plan to purchase:</b>")
    kb = []
    for p in plans:
        kb.append([G(
            f"💎 {clip(p['name'], 22)} — {p['price']} {p['currency']} · {p['days']}d",
            f"plan:{p['id']}")])
    kb.append([G("👥 Refer & Earn Free Premium", "referral"), P("🎧 Support", url=SUPPORT_URL)])
    kb.append(back_row())
    s.kb = kb
    return s


def scr_plan_country(u, plan):
    s = S(f"BUY — {esc(clip(plan['name'], 22))}", "🌍")
    s.kv([
        ("💎", "Plan", esc(clip(plan["name"], 24))),
        ("💰", "Price", f"{plan['price']} {plan['currency']}"),
        ("⏱", "Duration", f"{plan['days']} day(s)"),
    ])
    if plan.get("description"):
        s.quote(esc(plan["description"]))
    s.p("<b>Please select your country to continue:</b>")
    s.kb = [
        [G("🇵🇰 Pakistan", f"plan_pk:{plan['id']}")],
        [P("🌍 Other Country", f"plan_other:{plan['id']}")],
        [R("◀️ Back", "prem")],
    ]
    return s


def scr_plan_pk(u, plan):
    methods = get_payment_methods(active_only=True)
    s = S("PAKISTAN PAYMENT", "🇵🇰")
    s.kv([
        ("💎", "Plan", esc(clip(plan["name"], 24))),
        ("💰", "Price", f"{plan['price']} {plan['currency']}"),
    ])
    if not methods:
        s.p("<i>No payment methods configured yet. Please contact support.</i>")
        s.kb = [[G("🎧 Contact Support", url=SUPPORT_URL)], [P("◀️ Back", "prem")]]
        return s
    s.p("<b>Transfer the amount to any of these accounts:</b>")
    rows = []
    for m in methods:
        rows.append([
            esc(clip(m["method_name"], 14)),
            f"<code>{esc(clip(m['account_number'], 20))}</code>",
            esc(clip(m.get("account_name") or "—", 18)),
        ])
    s.table(("Method", "Number", "Account Name"), rows)
    s.quote("After transfer, share the screenshot with <b>support</b> to activate your plan.")
    s.kb = [
        [G("💬 Send Payment Proof", url=SUPPORT_URL)],
        [R("◀️ Back", "prem")],
    ]
    return s


def scr_plan_other_prompt(plan):
    s = S("OTHER COUNTRY", "🌍")
    s.kv([
        ("💎", "Plan", esc(clip(plan["name"], 24))),
        ("💰", "Price", f"{plan['price']} {plan['currency']}"),
    ])
    s.p("<b>Please send your country name</b> (e.g. <i>India, Bangladesh, UAE…</i>)")
    s.p("<i>Send /cancel to abort.</i>")
    s.kb = [[R("❌ Cancel", "prem")]]
    return s


def scr_plan_other(u, plan, country):
    msg = f"I wanted to buy {plan['name']} which cost {plan['price']} {plan['currency']}. I am from {country}."
    encoded = urllib.parse.quote(msg)
    s = S("CONTACT ADMIN", "🌐")
    s.kv([
        ("💎", "Plan", esc(clip(plan["name"], 24))),
        ("💰", "Price", f"{plan['price']} {plan['currency']}"),
        ("🌍", "Country", esc(country)),
    ])
    s.quote("Tap the button below — it will open a chat with our admin, pre-filled. Just hit send!")
    s.kb = [
        [G("💬 Contact Admin", url=f"https://t.me/{OWNER_USERNAME}?text={encoded}")],
        [P("🎧 Support", url=SUPPORT_URL)],
        [R("◀️ Back", "prem")],
    ]
    return s


def scr_referral(u):
    cnt = get_referral_count(u.id)
    needed = get_referral_needed()
    days = get_referral_reward_days()
    link = referral_link(u.id)
    rewarded = False
    with db() as c:
        rewarded = bool(c.execute("SELECT 1 FROM referral_rewards WHERE user_id=?", (u.id,)).fetchone())
    s = S("REFERRAL PROGRAM", "👥")
    s.p("<i>Invite friends — earn <b>Premium for FREE</b> when they join through your link!</i>")
    s.kv([
        ("🔗", "Your Link", f"<code>{esc(link)}</code>"),
        ("👥", "Total Referrals", str(cnt)),
        ("🎯", "Needed for Reward", str(needed)),
        ("🎁", "Reward", f"{days} days Premium"),
        ("🏆", "Status", "✅ Rewarded" if rewarded else ("🎉 Ready!" if cnt >= needed else "📈 In progress")),
    ])
    progress = 100 if (rewarded or cnt >= needed) else int(100 * cnt / max(1, needed))
    s.p(f"<b>{bar(progress)}  {progress}%</b>")
    s.quote("Share your link — every new user who starts the bot with your link counts toward your reward.")
    share_url = f"https://t.me/share/url?url={urllib.parse.quote(link)}&text={urllib.parse.quote('🚀 Host your bots 24/7 with PROFESSOR ZAPPY HOSTING!')}"
    s.kb = [
        [G("📤 Share Your Link", url=share_url)],
        [P("🏆 Leaderboard", "leaderboard")],
        back_row(),
    ]
    return s


def scr_leaderboard(u):
    rows = get_referral_leaderboard(10)
    s = S("REFERRAL LEADERBOARD", "🏆")
    if not rows:
        s.p("<i>No referrals yet — be the first!</i>")
    else:
        table = []
        for i, r in enumerate(rows, 1):
            name = r["first_name"] or "—"
            if r["username"]:
                name = f"@{r['username']}"
            table.append([f"#{i}", esc(clip(name, 18)), str(r["cnt"])])
        s.table(("Rank", "User", "Referrals"), table)
    s.quote(f"Top referrers earn <b>free Premium</b> — get {get_referral_needed()} referrals to unlock {get_referral_reward_days()} days!")
    s.kb = [[P("👥 My Referral", "referral")], back_row()]
    return s


def scr_help(u):
    s = S("HELP CENTER", "📖")
    s.p("<b>How to host in 4 steps</b>")
    s.ul([
        "🚀 Upload your <code>.py</code> / <code>.js</code> file or a <code>.zip</code> project",
        "📦 Send deps (<code>requirements.txt</code> / <code>package.json</code>) or let them be auto-detected",
        "🔑 Add tokens &amp; keys in <b>ENV Vars</b>",
        "▶️ Tap <b>Run</b> and watch the live status",
    ])
    rows = [
        ["/start", "Open dashboard"],
        ["/files", "My apps"],
        ["/premium", "Plans &amp; pricing"],
        ["/support", "Contact us"],
        ["/skip", "Skip dependencies"],
        ["/cancel", "Cancel current action"],
    ]
    if u.id in ADMIN_IDS:
        rows += [["/admin", "Admin panel"], ["/setpremium", "uid days"], ["/ban · /unban", "uid"]]
    s.table(("Command", "What it does"), rows)
    s.kb = [[G("💎 Premium", "prem"), G("👥 Referral", "referral")], [P("🎧 Support", url=SUPPORT_URL)], back_row()]
    return s

def _find_node_bin():
    candidates = [
        "/home/container/.node/bin",
        os.path.expanduser("~/.node/bin"),
        os.path.join(_SCRIPT_DIR, ".node", "bin"),
    ]
    for c in candidates:
        if os.path.isdir(c) and os.path.isfile(os.path.join(c, "node")):
            return c
    return None

NODE_BIN = _find_node_bin() or "/home/container/.node/bin"

def scr_upload(u, kind):
    prem = is_premium(u.id)
    s = S("UPLOAD ZIP" if kind == "zip" else "UPLOAD APP", "📦" if kind == "zip" else "🚀")
    if kind == "zip":
        used = "♾️" if prem else f"{count_user_zips(u.id)} / {get_free_zip_limit()}"
        s.kv([
            ("📎", "Accepted", ".zip"),
            ("🗜", "Max Extract", f"{get_max_zip_mb()} MB"),
            ("📊", "Usage", used),
        ], head=("Requirement", "Value"))
        s.quote("Auto-detects <b>🐍 Python</b> (requirements.txt) and <b>🟨 Node.js</b> (package.json), sub-folders included.")
        s.p("<b>Send your .zip file now 👇</b>")
    else:
        used = "♾️" if prem else f"{count_user_regular(u.id)} / {get_free_file_limit()}"
        s.kv([
            ("📎", "Accepted", ".py · .js"),
            ("💾", "Max Size", human_size(MAX_FILE_SIZE)),
            ("📊", "Usage", used),
        ], head=("Requirement", "Value"))
        s.quote("🐍 Python → <code>requirements.txt</code>\n🟨 Node.js → <code>package.json</code>")
        s.p("<b>Send your .py or .js file now 👇</b>")
    s.kb = [[R("❌ Cancel", "cancel")]]
    return s


def scr_need_deps(app, size):
    s = S("FILE RECEIVED", "✅")
    s.kv([
        ("📄", "Entry", f"<code>{esc(app['file_name'])}</code>"),
        ("🏷", "Type", type_badge(app)),
        ("📦", "Size", human_size(size)),
        ("📁", "Folder", f"<code>{esc(clip(app['folder'], 28))}</code>"),
    ])
    deps_file = "requirements.txt" if app["file_type"] == "py" else "package.json"
    s.p(f"📦 Send <code>{deps_file}</code> as <b>text or file</b>, or skip.")
    if app["file_type"] == "py":
        s.code("python-telegram-bot==22.0\nrequests\naiohttp")
    else:
        s.code('{"name":"mybot","main":"index.js","dependencies":{"telegraf":"^4.15.0"}}')
    s.kb = [[R("⏭ Skip Deps", "skip"), R("❌ Cancel", "cancel")]]
    return s


def scr_ready(app, note=""):
    s = S("READY TO LAUNCH", "✅")
    s.kv([
        ("📄", "Entry", f"<code>{esc(app['file_name'])}</code>"),
        ("🏷", "Type", type_badge(app)),
        ("📦", "Dependencies", note or ("✅ Found" if app.get("has_deps") else "⏭ Skipped")),
        ("📁", "Folder", f"<code>{esc(clip(app['folder'], 28))}</code>"),
    ])
    s.quote("🔑 <b>Tip:</b> add your tokens &amp; keys in <b>ENV Vars</b> before the first run.")
    s.kb = [
        [G("▶️ Run Now", f"run:{app['id']}"), P("🔑 ENV Vars", f"env:{app['id']}")],
        [P("📂 Open App", f"app:{app['id']}"), P("🏠 Dashboard", "home")],
    ]
    return s


def scr_apps(uid, page=0):
    apps = user_apps(uid)
    s = S("MY APPS", "📂")
    if not apps:
        s.p("<i>No apps yet — upload your first bot and go live in seconds.</i>")
        s.kb = [[G("🚀 Upload App", "up:file"), G("📦 Upload ZIP", "up:zip")], back_row()]
        return s
    pages = max(1, (len(apps) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    chunk = apps[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    rows, nums = [], []
    for i, a in enumerate(chunk, page * PAGE_SIZE + 1):
        r = is_running(a["folder"])
        rows.append([str(i), status_badge(a), esc(clip(a["name"], 22)), "🐍 PY" if a["file_type"] == "py" else "🟨 JS"])
        nums.append(btn_kw(f"{i} {'🟢' if r else '🔴'}", f"app:{a['id']}", style="success" if r else "danger"))
    s.table(("#", "Status", "App", "Type"), rows, aligns=("center", "left", "left", "left"))
    s.p(f"<i>Page {page + 1}/{pages} · {len(apps)} app(s) — tap a number to manage</i>")
    kb = [nums[i:i + 4] for i in range(0, len(nums), 4)]
    nav = []
    if page > 0:
        nav.append(P("◀️ Prev", f"apps:{page - 1}"))
    if page < pages - 1:
        nav.append(P("Next ▶️", f"apps:{page + 1}"))
    if nav:
        kb.append(nav)
    kb.append([G("➕ New App", "up:file"), P("🔄 Refresh", f"apps:{page}")])
    kb.append(back_row())
    s.kb = kb
    return s


def app_kb(app):
    aid = app["id"]
    r = is_running(app["folder"])
    row1 = [R("⏹ Stop", f"stop:{aid}") if r else G("▶️ Run", f"run:{aid}"), P("🔄 Restart", f"restart:{aid}")]
    return [
        row1,
        [P("📜 Logs", f"logs:{aid}"), P("📁 Files", f"files:{aid}")],
        [P("🔑 ENV Vars", f"env:{aid}"), P("⚙️ Settings", f"set:{aid}")],
        [R("🗑 Delete", f"del:{aid}"), P("◀️ Back", "apps:0")],
    ]


def scr_app(app):
    r = is_running(app["folder"])
    info = RUNNING.get(app["folder"]) or {}
    deps_label = "requirements.txt" if app["file_type"] == "py" else "package.json"
    rows = [
        ("⚙️", "Status", status_badge(app)),
        ("⏱", "Uptime", uptime_str(info.get("started")) if r else "—"),
        ("🏷", "Type", type_badge(app)),
        ("📄", "Entry", f"<code>{esc(clip(app['file_name'], 26))}</code>"),
        ("📦", "Dependencies", f"✅ {deps_label}" if app["has_deps"] else "⏭ Skipped"),
        ("🔑", "ENV Vars", f"{len(get_env(app['id']))} set"),
        ("♻️", "Auto-Restart", "🟢 ON" if app.get("auto_restart", 1) else "🔴 OFF"),
        ("📅", "Created", fdate(app.get("created_at"))),
        ("🕒", "Last Run", fdate(app.get("last_run"))),
    ]
    s = S(esc(clip(app["name"], 26)), "🐍" if app["file_type"] == "py" else "🟨")
    s.kv(rows)
    s.kb = app_kb(app)
    return s


def scr_started(app, lg):
    info = RUNNING.get(app["folder"]) or {}
    s = S("APP STARTED", "✅")
    s.kv([
        ("📦", "App", esc(clip(app["name"], 24))),
        ("⚙️", "Status", "🟢 Running"),
        ("⏱", "Uptime", uptime_str(info.get("started"))),
        ("🧠", "Command", f"<code>{esc(clip(info.get('cmd', '—'), 30))}</code>"),
    ])
    s.p("<b>📜 First output</b>")
    s.code(lg[-900:])
    s.kb = app_kb(app)
    return s


def scr_failed(app, reason, lg):
    s = S("LAUNCH FAILED", "❌")
    s.kv([
        ("📦", "App", esc(clip(app["name"], 24))),
        ("⚠️", "Reason", esc(clip(reason, 60))),
    ], head=("Information", "Details"))
    s.p("<b>📜 Last output</b>")
    s.code(lg[-1500:])
    s.quote("💡 A full log file was sent below. Check your ENV vars and dependencies, then try again.")
    s.kb = app_kb(app)
    return s


def scr_logs(app):
    out = read_log(app["folder"], LOG_LINES)
    if len(out) > 3000:
        out = out[-3000:]
    s = S(f"LOGS — {esc(clip(app['name'], 20))}", "📜")
    s.p(f"{status_badge(app)} · last {LOG_LINES} lines")
    s.code(out)
    s.kb = [
        [P("🔄 Refresh", f"logs:{app['id']}"), P("📎 Download", f"dllog:{app['id']}")],
        [P("📂 Open App", f"app:{app['id']}")],
    ]
    return s


def scr_env(app, note=""):
    envs = get_env(app["id"])
    s = S(f"ENV VARS — {esc(clip(app['name'], 18))}", "🔑")
    if envs:
        s.table(("Key", "Value"), [[f"<code>{esc(clip(k, 22))}</code>", esc(mask(v))] for k, v in list(envs.items())[:15]])
    else:
        s.p("<i>No variables yet — add tokens, API keys, database URLs…</i>")
    s.quote("Values are masked and passed to your app as environment variables.")
    if note:
        s.p(note)
    kb = [[G("➕ Add Variable", f"envadd:{app['id']}")]]
    dels = [R(f"🗑 {clip(k, 14)}", f"envdel:{app['id']}:{k}") for k in list(envs.keys())[:8]]
    for i in range(0, len(dels), 2):
        kb.append(dels[i:i + 2])
    if envs:
        kb.append([R("🧹 Clear All", f"envclr:{app['id']}")])
    kb.append([P("📂 Open App", f"app:{app['id']}")])
    s.kb = kb
    return s


def scr_settings(app):
    s = S(f"SETTINGS — {esc(clip(app['name'], 18))}", "⚙️")
    s.kv([
        ("♻️", "Auto-Restart", "🟢 ON" if app.get("auto_restart", 1) else "🔴 OFF"),
        ("🛠", "Start Command", f"<code>{esc(clip(app.get('custom_cmd') or 'default', 28))}</code>"),
    ], head=("Setting", "Value"))
    s.quote(f"Crashed apps restart automatically, up to {MAX_RESTARTS} times per {RESTART_WINDOW // 60} minutes.")
    aid = app["id"]
    s.kb = [
        [P("♻️ Toggle Auto-Restart", f"setar:{aid}")],
        [G("🛠 Set Start Command", f"setcmd:{aid}"), R("🧽 Reset", f"setcmdclr:{aid}")],
        [P("📂 Open App", f"app:{aid}")],
    ]
    return s


def scr_files(app):
    fp = (host_root() / app["folder"]).resolve()
    items = []
    if fp.exists():
        for p in sorted(fp.rglob("*")):
            if "node_modules" in p.parts or "_deps" in p.parts:
                continue
            if p.is_file():
                try:
                    items.append((str(p.relative_to(fp)), p.stat().st_size))
                except Exception:
                    pass
            if len(items) >= 15:
                break
    s = S(f"FILES — {esc(clip(app['name'], 18))}", "📁")
    if items:
        s.table(("File", "Size"), [[f"<code>{esc(clip(r, 30))}</code>", human_size(sz)] for r, sz in items])
    else:
        s.p("<i>Empty folder</i>")
    s.p(f"<i>{len(items)} file(s) shown</i>")
    s.kb = [[G("➕ Add File", f"addfile:{app['id']}"), P("🔑 ENV", f"env:{app['id']}")],
            [P("📂 Open App", f"app:{app['id']}")]]
    return s


def scr_prompt(title, icon, lines, cancel_cb="cancel", examples=None):
    s = S(title, icon)
    s.p(lines)
    if examples:
        s.code(examples)
    s.p("<i>Send /cancel to abort.</i>")
    s.kb = [[R("❌ Cancel", cancel_cb)]]
    return s


def scr_confirm(title, icon, text, yes_label, yes_cb, no_cb):
    s = S(title, icon)
    s.quote(text)
    s.kb = [[R(yes_label, yes_cb)], [P("◀️ Cancel", no_cb)]]
    return s


def scr_result(title, icon, text, kb=None):
    s = S(title, icon)
    s.p(text)
    s.kb = kb or [[P("🏠 Dashboard", "home")]]
    return s


def admin_kb():
    return [
        [P("📊 Stats", "admin"), P("👥 Users", "a_users:0")],
        [G("📢 Broadcast", "a_bcast"), G("⭐ Premium", "a_prem")],
        [P("💎 Premium Plans", "a_plans"), P("💳 Payment Methods", "a_paymeth")],
        [P("⚙️ Limits & Referral", "a_limits"), P("🧾 Logs", "a_logs")],
        [R("🚫 Ban", "a_ban"), G("✅ Unban", "a_unban")],
        [P("🚷 Banned", "a_banned"), P("📁 All Apps", "a_apps:0")],
        [P("🛠 Maintenance", "a_maint")],
        [R("⏹ Stop All Apps", "a_stopall")],
        back_row(),
    ]


def scr_admin():
    rc = sum(1 for v in RUNNING.values() if v["proc"].poll() is None)
    s = S("ADMIN PANEL", "⚙️")
    s.kv([
        ("👥", "Users", str(count_users())),
        ("⭐", "Premium", str(count_premium())),
        ("🚫", "Banned", str(count_banned())),
        ("📦", "Apps", str(count_apps())),
        ("🟢", "Running", str(rc)),
        ("💎", "Premium Plans", str(len(get_plans(active_only=False)))),
        ("💳", "Payment Methods", str(len(get_payment_methods(active_only=False)))),
        ("🟨", "Node.js", node_version() or "❌"),
        ("📦", "npm", "✅" if npm_available() else "❌"),
        ("🛠", "Maintenance", get_setting("maintenance", "off").upper()),
        ("⏱", "Bot Uptime", uptime_str(BOOT_TIME)),
        ("🎨", "Rich UI", "ON" if RICH["ok"] else "Fallback"),
    ])
    s.kb = admin_kb()
    return s


def scr_admin_users(page):
    total = count_users()
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    us = users_page(page * PAGE_SIZE, PAGE_SIZE)
    s = S("USERS", "👥")
    if us:
        s.table(("ID", "Name", "State"), [
            [f"<code>{r['user_id']}</code>", esc(clip(r["first_name"] or "—", 14)),
             "🚫 Banned" if r["banned"] else ("⭐ Premium" if r["is_premium"] else "✅ Active")] for r in us])
    else:
        s.p("<i>No users.</i>")
    s.p(f"<i>Page {page + 1}/{pages} · {total} users</i>")
    nav = []
    if page > 0:
        nav.append(P("◀️ Prev", f"a_users:{page - 1}"))
    if page < pages - 1:
        nav.append(P("Next ▶️", f"a_users:{page + 1}"))
    s.kb = ([nav] if nav else []) + [back_row("admin")]
    return s


def scr_admin_apps(page):
    total = count_apps()
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    rows = apps_page(page * PAGE_SIZE, PAGE_SIZE)
    s = S("ALL APPS", "📁")
    kb = []
    if rows:
        s.table(("State", "App", "Owner"), [
            ["🟢" if is_running(r["folder"]) else "🔴", esc(clip(r["name"], 16)), f"<code>{r['user_id']}</code>"] for r in rows])
        for r in rows:
            if is_running(r["folder"]):
                kb.append([R(f"⏹ {clip(r['name'], 18)}", f"stop:{r['id']}")])
    else:
        s.p("<i>No apps.</i>")
    s.p(f"<i>Page {page + 1}/{pages} · {total} apps</i>")
    nav = []
    if page > 0:
        nav.append(P("◀️ Prev", f"a_apps:{page - 1}"))
    if page < pages - 1:
        nav.append(P("Next ▶️", f"a_apps:{page + 1}"))
    if nav:
        kb.append(nav)
    kb.append(back_row("admin"))
    s.kb = kb
    return s


def scr_admin_banned():
    with db() as c:
        rows = c.execute("SELECT user_id, first_name FROM users WHERE banned=1 LIMIT 40").fetchall()
    s = S("BANNED USERS", "🚷")
    if rows:
        s.table(("ID", "Name"), [[f"<code>{r['user_id']}</code>", esc(clip(r["first_name"] or "—", 18))] for r in rows])
    else:
        s.p("<i>No banned users.</i>")
    s.kb = [[G("✅ Unban User", "a_unban")], back_row("admin")]
    return s


def scr_admin_logs():
    rows = get_logs(12)
    s = S("RECENT LOGS", "🧾")
    if rows:
        s.table(("Time", "Admin", "Action"), [
            [(r["created_at"] or "")[5:16].replace("T", " "), f"<code>{r['admin_id']}</code>",
             esc(clip(f"{r['action']} {r['details'] or ''}", 22))] for r in rows])
    else:
        s.p("<i>No logs yet.</i>")
    s.kb = [back_row("admin")]
    return s


def scr_admin_plans():
    plans = get_plans(active_only=False)
    s = S("PREMIUM PLANS", "⭐")
    if plans:
        s.table(("ID", "Name", "Days", "Price", "Active"), [
            [f"<code>{p['id']}</code>", esc(clip(p["name"], 18)), str(p["days"]),
             f"{p['price']} {p['currency']}", "✅" if p["is_active"] else "❌"]
            for p in plans
        ])
    else:
        s.p("<i>No plans configured yet.</i>")
    kb = [[G("➕ Add New Plan", "a_plan_add")]]
    for p in plans[:8]:
        kb.append([
            P(f"✏️ {clip(p['name'], 16)}", f"a_plan_edit:{p['id']}"),
            R("🗑 Delete", f"a_plan_del:{p['id']}"),
        ])
    kb.append(back_row("admin"))
    s.kb = kb
    return s


def scr_admin_plan_edit(plan):
    s = S(f"EDIT — {esc(clip(plan['name'], 20))}", "✏️")
    s.kv([
        ("🆔", "ID", f"<code>{plan['id']}</code>"),
        ("💎", "Name", esc(plan["name"])),
        ("⏱", "Days", str(plan["days"])),
        ("💰", "Price", f"{plan['price']} {plan['currency']}"),
        ("📝", "Description", esc(clip(plan.get("description") or "—", 40))),
        ("📢", "Active", "✅ Yes" if plan["is_active"] else "❌ No"),
    ])
    pid = plan["id"]
    s.kb = [
        [P("✏️ Edit Name", f"a_plan_field:{pid}:name"), P("⏱ Edit Days", f"a_plan_field:{pid}:days")],
        [P("💰 Edit Price", f"a_plan_field:{pid}:price"), P("🌍 Edit Currency", f"a_plan_field:{pid}:currency")],
        [P("📝 Edit Description", f"a_plan_field:{pid}:description")],
        [G("📢 Toggle Active", f"a_plan_toggle:{pid}")],
        [P("◀️ Back", "a_plans")],
    ]
    return s


def scr_admin_paymeth():
    methods = get_payment_methods(active_only=False)
    s = S("PAYMENT METHODS (PK)", "💳")
    if methods:
        s.table(("ID", "Method", "Number", "Name"), [
            [f"<code>{m['id']}</code>", esc(clip(m["method_name"], 14)),
             f"<code>{esc(clip(m['account_number'], 16))}</code>",
             esc(clip(m.get("account_name") or "—", 16))]
            for m in methods
        ])
    else:
        s.p("<i>No payment methods configured yet.</i>")
    kb = [[G("➕ Add Method", "a_paymeth_add")]]
    for m in methods[:8]:
        kb.append([
            P(f"✏️ {clip(m['method_name'], 14)}", f"a_paymeth_edit:{m['id']}"),
            R("🗑 Delete", f"a_paymeth_del:{m['id']}"),
        ])
    kb.append(back_row("admin"))
    s.kb = kb
    return s


def scr_admin_paymeth_edit(m):
    s = S(f"EDIT — {esc(clip(m['method_name'], 20))}", "✏️")
    s.kv([
        ("🆔", "ID", f"<code>{m['id']}</code>"),
        ("💳", "Method", esc(m["method_name"])),
        ("🔢", "Number", f"<code>{esc(m['account_number'])}</code>"),
        ("👤", "Account Name", esc(m.get("account_name") or "—")),
        ("📝", "Instructions", esc(clip(m.get("instructions") or "—", 40))),
        ("📢", "Active", "✅ Yes" if m["is_active"] else "❌ No"),
    ])
    mid = m["id"]
    s.kb = [
        [P("✏️ Edit Method Name", f"a_paymeth_field:{mid}:method_name")],
        [P("🔢 Edit Number", f"a_paymeth_field:{mid}:account_number")],
        [P("👤 Edit Account Name", f"a_paymeth_field:{mid}:account_name")],
        [P("📝 Edit Instructions", f"a_paymeth_field:{mid}:instructions")],
        [G("📢 Toggle Active", f"a_paymeth_toggle:{mid}")],
        [P("◀️ Back", "a_paymeth")],
    ]
    return s


def scr_admin_limits():
    s = S("LIMITS & REFERRAL SETTINGS", "⚙️")
    s.table(("Setting", "Value"), [
        ["📄 Free File Limit", str(get_free_file_limit())],
        ["📦 Free ZIP Limit", str(get_free_zip_limit())],
        ["🗂 Free Total Apps", str(get_free_total_limit())],
        ["🗜 Max ZIP Size (MB)", str(get_max_zip_mb())],
        ["🎯 Referrals Needed", str(get_referral_needed())],
        ["🎁 Referral Reward (days)", str(get_referral_reward_days())],
    ])
    s.quote("Tap any button to change its value. Changes apply immediately to all users.")
    s.kb = [
        [P("📄 Free File Limit", "a_limit:free_file_limit"),
         P("📦 Free ZIP Limit", "a_limit:free_zip_limit")],
        [P("🗂 Free Total Apps", "a_limit:free_total_limit"),
         P("🗜 Max ZIP MB", "a_limit:max_zip_mb")],
        [P("🎯 Referrals Needed", "a_limit:referral_needed"),
         G("🎁 Reward Days", "a_limit:referral_reward_days")],
        [P("◀️ Back", "admin")],
    ]
    return s


async def check_join(uid, ctx, force=False):
    t = time.time()
    if not force and uid in _JOIN_CACHE and t - _JOIN_CACHE[uid][1] < 120 and _JOIN_CACHE[uid][0]:
        return True, {ch: True for ch in FORCE_CHANNELS}
    status = {}
    for ch in FORCE_CHANNELS:
        try:
            m = await ctx.bot.get_chat_member(ch, uid)
            status[ch] = m.status in ("member", "administrator", "creator", "restricted")
        except Exception as e:
            log.warning(f"force join {ch}: {e}")
            err = str(e).lower()
            if any(k in err for k in ("forbidden", "chat_admin_required", "chat not found", "kicked", "not found")):
                status[ch] = True
            else:
                status[ch] = False
    ok = all(status.values())
    _JOIN_CACHE[uid] = (ok, t)
    return ok, status


async def reply_screen(update, ctx, s):
    chat_id = update.effective_chat.id
    mid = await push(chat_id, s)
    if mid:
        ctx.user_data["panel"] = (chat_id, mid)
    return mid


async def panel_show(update, ctx, s):
    chat_id = update.effective_chat.id
    p = ctx.user_data.get("panel")
    mid = await push(chat_id, s, p[1] if p and p[0] == chat_id else None)
    if mid:
        ctx.user_data["panel"] = (chat_id, mid)
    return mid


async def kill_msg(m):
    try:
        await m.delete()
    except Exception:
        pass


async def gate(update, ctx):
    u = update.effective_user
    if not u:
        return False
    add_user(u.id, u.username, u.first_name)
    row = get_user(u.id)
    q = update.callback_query
    if row and row["banned"]:
        if q:
            await safe_answer(q, "🚫 Your account is banned.", True)
        else:
            await reply_screen(update, ctx, scr_banned())
        return False
    if u.id in ADMIN_IDS:
        return True
    if get_setting("maintenance") == "on":
        if q:
            await safe_answer(q, "🛠 The platform is under maintenance. Please try again shortly.", True)
        else:
            await reply_screen(update, ctx, scr_maintenance())
        return False
    ok, st = await check_join(u.id, ctx)
    if not ok:
        if q:
            await safe_answer(q, "🔒 Join our channels first to use the bot.", True)
            await show(q, scr_join(u.id, st))
        else:
            await reply_screen(update, ctx, scr_join(u.id, st))
        return False
    return True


async def cmd_start(update, ctx):
    u = update.effective_user
    c = update.effective_chat
    if not u or not c:
        return
    is_new = add_user(u.id, u.username, u.first_name)
    if is_new:
        args = ctx.args or []
        if args and args[0].startswith("ref_"):
            ref_id = safe_int(args[0].split("_", 1)[1])
            if ref_id and ref_id != u.id:
                if add_referral(ref_id, u.id):
                    rewarded = check_and_reward_referral(ref_id)
                    try:
                        ref_row = get_user(ref_id)
                        if ref_row:
                            t = S("🎉 NEW REFERRAL", "🎉")
                            t.kv([
                                ("👤", "New User", esc(clip(u.first_name or "—", 20))),
                                ("🆔", "ID", f"<code>{u.id}</code>"),
                                ("📊", "Your Referrals", str(get_referral_count(ref_id))),
                            ])
                            if rewarded:
                                t.quote(f"🏆 <b>You've been rewarded with {get_referral_reward_days()} days of Premium!</b>")
                                t.p("Your plan has been upgraded automatically. Enjoy!")
                            await push(ref_id, t)
                    except Exception as e:
                        log.warning(f"referral notif: {e}")
        if u.id not in ADMIN_IDS:
            un = f"@{u.username}" if u.username else "No username"
            s = S("NEW USER", "🆕")
            s.kv([
                ("👤", "Name", esc(clip(u.first_name or "—", 20))),
                ("🔖", "Username", esc(un)),
                ("🆔", "ID", f"<code>{u.id}</code>"),
                ("📅", "Time", f"{now().strftime('%Y-%m-%d %H:%M')} UTC"),
                ("📈", "Total Users", str(count_users())),
            ])
            for aid in ADMIN_IDS:
                if aid == u.id:
                    continue
                try:
                    await push(aid, s)
                except Exception:
                    pass
    if c.type in ("group", "supergroup"):
        s = S("HELLO!", "👋")
        s.p("<b>I work only in PRIVATE chat</b> — that's where you can host your Python &amp; Node.js apps 24/7.\n\n"
            "Tap the button below to open me in DM 👇")
        s.kb = [[G("🚀 Open Private Chat", url=f"https://t.me/{BOT_USERNAME}?start=fromgroup")]]
        await push(c.id, s)
        return
    if not await gate(update, ctx):
        return
    ctx.user_data.clear()
    await reply_screen(update, ctx, scr_dashboard(u))


async def cmd_help(update, ctx):
    if await gate(update, ctx):
        await reply_screen(update, ctx, scr_help(update.effective_user))


async def cmd_premium(update, ctx):
    if await gate(update, ctx):
        await reply_screen(update, ctx, scr_premium(update.effective_user))


async def cmd_files(update, ctx):
    if await gate(update, ctx):
        await reply_screen(update, ctx, scr_apps(update.effective_user.id, 0))


async def cmd_website(update, ctx):
    if await gate(update, ctx):
        await reply_screen(update, ctx, scr_result(
            "OFFICIAL WEBSITE", "🌐", "Visit our website for docs, updates and plans.",
            [[P("🌐 Open Website", url=WEBSITE_URL)], back_row()]))


async def cmd_support(update, ctx):
    if await gate(update, ctx):
        await reply_screen(update, ctx, scr_result(
            "CONTACT & SUPPORT", "🎧", "<i>We are here to help — reach us anywhere.</i>",
            [[G("💬 Support Group", url=SUPPORT_URL)], [P("📢 Updates Channel", url=UPDATES_URL)],
             [G("🟢 WhatsApp Channel", url=WHATSAPP_URL)], back_row()]))


async def cmd_cancel(update, ctx):
    for k in ("state", "pending_app_id", "env_app_id", "env_key", "cmd_app_id", "extra_app_id",
              "plan_id_pending", "plan_field_pending", "paymeth_field_pending",
              "paymeth_id_pending", "limit_key_pending", "plan_new"):
        ctx.user_data.pop(k, None)
    await reply_screen(update, ctx, scr_result("CANCELLED", "❌", "Action cancelled."))


async def skip_deps_common(update, ctx, via_q=None):
    if ctx.user_data.get("state") != "await_deps":
        return None, "ℹ️ Nothing to skip right now."
    app_id = ctx.user_data.get("pending_app_id")
    ctx.user_data["state"] = None
    ctx.user_data.pop("pending_app_id", None)
    app = get_app(app_id) if app_id else None
    if not app:
        return None, "❌ Session expired. Upload again."
    return scr_ready(app, "⏭ Skipped"), None


async def cmd_skip(update, ctx):
    if not await gate(update, ctx):
        return
    s, err = await skip_deps_common(update, ctx)
    await panel_show(update, ctx, s or scr_result("SKIP", "ℹ️", err))


def admin_only(u):
    return u and u.id in ADMIN_IDS


async def cmd_admin(update, ctx):
    if not admin_only(update.effective_user):
        return
    await reply_screen(update, ctx, scr_admin())


async def cmd_stats(update, ctx):
    if not admin_only(update.effective_user):
        return
    await reply_screen(update, ctx, scr_admin())


async def cmd_users(update, ctx):
    if not admin_only(update.effective_user):
        return
    await reply_screen(update, ctx, scr_admin_users(0))


async def cmd_broadcast(update, ctx):
    if not admin_only(update.effective_user):
        return
    ctx.user_data["state"] = "await_bcast"
    await reply_screen(update, ctx, scr_prompt(
        "BROADCAST MODE", "📢", "Send the message (text, photo or file) to deliver to <b>all users</b>.", "cancel_bcast"))


async def cmd_maintenance(update, ctx):
    if not admin_only(update.effective_user):
        return
    new = "on" if get_setting("maintenance", "off") == "off" else "off"
    set_setting("maintenance", new)
    add_log(update.effective_user.id, "maintenance", new)
    await reply_screen(update, ctx, scr_admin())


async def cmd_stopall(update, ctx):
    if not admin_only(update.effective_user):
        return
    n = await stop_everything(update.effective_user.id)
    await reply_screen(update, ctx, scr_result("APPS STOPPED", "⏹", f"Stopped <b>{n}</b> app(s).", [back_row("admin")]))


async def stop_everything(admin_id):
    n = len(RUNNING)
    with db() as c:
        c.execute("UPDATE apps SET status='stopped', pid=NULL")
    await run_blocking(stop_all_processes)
    SHOULD_RUN.clear()
    add_log(admin_id, "stop_all", str(n))
    return n


async def cmd_setpremium(update, ctx):
    if not admin_only(update.effective_user):
        return
    a = ctx.args or []
    if len(a) < 2:
        await reply_screen(update, ctx, scr_result(
            "SET PREMIUM", "⭐", "Usage: <code>/setpremium &lt;uid&gt; &lt;days&gt;</code>\nUse <code>0</code> days to remove."))
        return
    try:
        t, d = int(a[0]), int(a[1])
    except ValueError:
        await reply_screen(update, ctx, scr_result("SET PREMIUM", "❌", "Invalid numbers."))
        return
    await reply_screen(update, ctx, scr_result("SET PREMIUM", "✅", apply_premium(update.effective_user.id, t, d)))


def apply_premium(admin_id, t, d):
    if not get_user(t):
        return f"❌ User <code>{t}</code> not found."
    if d <= 0:
        remove_premium(t)
        add_log(admin_id, "remove_premium", str(t))
        return f"✅ Premium removed from <code>{t}</code>."
    set_premium(t, d)
    add_log(admin_id, "set_premium", f"{t} {d}d")
    return f"✅ Premium set for <code>{t}</code> — <b>{d}</b> day(s)."


async def cmd_ban(update, ctx):
    if not admin_only(update.effective_user):
        return
    a = ctx.args or []
    if not a or not a[0].lstrip("-").isdigit():
        await reply_screen(update, ctx, scr_result("BAN", "🚫", "Usage: <code>/ban &lt;uid&gt;</code>"))
        return
    t = int(a[0])
    if t in ADMIN_IDS:
        await reply_screen(update, ctx, scr_result("BAN", "⚠️", "You cannot ban an admin."))
        return
    ban_user(t)
    add_log(update.effective_user.id, "ban", str(t))
    await reply_screen(update, ctx, scr_result("BANNED", "🚫", f"Banned <code>{t}</code>."))


async def cmd_unban(update, ctx):
    if not admin_only(update.effective_user):
        return
    a = ctx.args or []
    if not a or not a[0].lstrip("-").isdigit():
        await reply_screen(update, ctx, scr_result("UNBAN", "✅", "Usage: <code>/unban &lt;uid&gt;</code>"))
        return
    t = int(a[0])
    unban_user(t)
    add_log(update.effective_user.id, "unban", str(t))
    await reply_screen(update, ctx, scr_result("UNBANNED", "✅", f"Unbanned <code>{t}</code>."))


async def finalize_deps(update, ctx, deps):
    app_id = ctx.user_data.get("pending_app_id")
    app = get_app(app_id) if app_id else None
    if not app:
        ctx.user_data.clear()
        await panel_show(update, ctx, scr_result("SESSION EXPIRED", "❌", "Please upload your file again."))
        return
    fp = (host_root() / app["folder"]).resolve()
    fp.mkdir(parents=True, exist_ok=True)
    if app["file_type"] == "py":
        work = fp
        ep = (fp / app["file_name"]).parent
        if ep != fp:
            work = ep
        (work / "requirements.txt").write_text(deps, encoding="utf-8")
        if work != fp:
            try:
                shutil.copy(str(work / "requirements.txt"), str(fp / "requirements.txt"))
            except Exception:
                pass
        dn = f"✅ requirements.txt saved ({len(deps)} chars)"
    else:
        work = project_dir_for(fp, app["file_name"])
        (work / "package.json").write_text(deps, encoding="utf-8")
        dn = f"✅ package.json saved ({len(deps)} chars)"
    set_app_deps(app_id)
    app = get_app(app_id)
    ctx.user_data["state"] = None
    ctx.user_data.pop("pending_app_id", None)
    await panel_show(update, ctx, scr_ready(app, dn))


async def do_run_app(bot, app, chat_id, msg_id, restart=False):
    folder = app["folder"]
    fp = (host_root() / folder).resolve()
    STARTING.add(folder)
    loader = Loader(chat_id, msg_id, f"{'RESTARTING' if restart else 'STARTING'} — {esc(clip(app['name'], 18))}",
                    ["Preparing environment", "Installing dependencies", "Launching process", "Health check"], "🚀")
    final = None
    crash_log = None
    try:
        await loader.start()
        if restart or is_running(folder):
            await run_blocking(stop_app, app)
        if not fp.exists():
            final = scr_failed(app, "Project folder is missing", "(no output)")
            update_app_status(app["id"], "error")
            return
        await loader.step(1, "📦 Resolving packages — this can take a minute for big projects.")
        ok, info = await run_blocking(install_deps, fp, app["file_type"], app["file_name"])
        if not ok:
            update_app_status(app["id"], "error")
            final = scr_failed(app, "Dependency install failed", info)
            return
        await loader.step(2, f"✅ {esc(info)}")
        SHOULD_RUN.add(folder)
        ok2, info2 = await run_blocking(start_process, app)
        if not ok2:
            SHOULD_RUN.discard(folder)
            update_app_status(app["id"], "error")
            final = scr_failed(app, info2, read_log(folder, 20))
            return
        await loader.step(3, "🩺 Watching the process for a few seconds…")
        alive, ai = await run_blocking(verify_alive, folder)
        if alive:
            update_app_status(app["id"], "running", now().isoformat())
            RESTARTS.pop(folder, None)
            loader.cur = len(loader.steps)
            loader.pct = 100
            final = scr_started(get_app(app["id"]), read_log(folder, 12))
        else:
            SHOULD_RUN.discard(folder)
            update_app_status(app["id"], "error")
            final = scr_failed(app, ai, read_log(folder, 30))
            crash_log = fp / "app.log"
    except Exception as e:
        log.exception("do_run_app")
        SHOULD_RUN.discard(folder)
        update_app_status(app["id"], "error")
        final = scr_failed(app, f"Internal error: {e}", "(no output)")
    finally:
        await loader.stop()
        STARTING.discard(folder)
        if final is None:
            final = scr_failed(app, "Unknown error", "(no output)")
        final.kb = app_kb(get_app(app["id"]) or app)
        try:
            await push(chat_id, final, loader.mid or msg_id)
        except Exception as e:
            log.warning(f"final push: {e}")
        if crash_log and crash_log.exists():
            try:
                with open(crash_log, "rb") as fh:
                    await bot.send_document(chat_id=chat_id, document=fh,
                                            filename=f"{safe_name(app['name'])}_app.log",
                                            caption=f"📜 Full log — {app['name']}")
            except Exception as e:
                log.warning(f"log send: {e}")
            for cand in (project_dir_for(fp, app["file_name"]), fp):
                npm_log = cand / "npm_install.log"
                if npm_log.exists() and npm_log.stat().st_size > 0:
                    try:
                        with open(npm_log, "rb") as fh:
                            await bot.send_document(chat_id=chat_id, document=fh,
                                                    filename=f"{safe_name(app['name'])}_npm.log",
                                                    caption=f"📦 npm log — {app['name']}")
                    except Exception as e:
                        log.warning(f"npm log send: {e}")
                    break


async def cb_noop(q, ctx, u, a):
    return None


async def cb_home(q, ctx, u, a):
    ctx.user_data.clear()
    ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
    await show(q, scr_dashboard(u))


async def cb_cancel(q, ctx, u, a):
    for k in ("state", "pending_app_id", "env_app_id", "env_key", "cmd_app_id", "extra_app_id",
              "plan_id_pending", "plan_field_pending", "paymeth_field_pending",
              "paymeth_id_pending", "limit_key_pending", "plan_new"):
        ctx.user_data.pop(k, None)
    await show(q, scr_dashboard(u))
    return ("❌ Cancelled", False)


async def cb_cancel_bcast(q, ctx, u, a):
    ctx.user_data.pop("state", None)
    await show(q, scr_admin())
    return ("❌ Broadcast cancelled", False)


async def cb_acct(q, ctx, u, a):
    await show(q, scr_account(u))


async def cb_limits(q, ctx, u, a):
    await show(q, scr_limits(u))


async def cb_stats(q, ctx, u, a):
    await show(q, scr_stats(u))
    return ("🔄 Updated", False)


async def cb_prem(q, ctx, u, a):
    await show(q, scr_premium(u))


async def cb_help(q, ctx, u, a):
    await show(q, scr_help(u))


async def cb_up(q, ctx, u, a):
    kind = a[0] if a else "file"
    if not is_premium(u.id):
        total = count_user_total(u.id)
        if total >= get_free_total_limit():
            return (f"⭐ TOTAL APP LIMIT REACHED\n\nFree plan allows {get_free_total_limit()} app(s) total. "
                    "Upgrade to Premium for unlimited uploads.", True)
        if kind == "zip" and count_user_zips(u.id) >= get_free_zip_limit():
            return (f"⭐ ZIP LIMIT REACHED\n\nFree plan allows {get_free_zip_limit()} ZIP projects. "
                    "Upgrade to Premium for unlimited uploads.", True)
        if kind != "zip" and count_user_regular(u.id) >= get_free_file_limit():
            return (f"⭐ FILE LIMIT REACHED\n\nFree plan allows {get_free_file_limit()} files. "
                    "Upgrade to Premium for unlimited uploads.", True)
    ctx.user_data["state"] = "await_file"
    ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
    await show(q, scr_upload(u, kind))


async def cb_apps(q, ctx, u, a):
    await show(q, scr_apps(u.id, safe_int(a[0] if a else 0)))


async def cb_app(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    await show(q, scr_app(app))


async def cb_run(q, ctx, u, a, restart=False):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    if app["folder"] in STARTING:
        return ("⏳ This app is already starting — hang tight.", True)
    if not restart and is_running(app["folder"]):
        await show(q, scr_app(app))
        return ("ℹ️ Already running", False)
    ctx.application.create_task(do_run_app(ctx.bot, app, q.message.chat.id, q.message.message_id, restart))
    return ("🔄 Restarting your app…" if restart else "🚀 Launching your app…", False)


async def cb_restart(q, ctx, u, a):
    return await cb_run(q, ctx, u, a, True)


async def cb_stop(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    await run_blocking(stop_app, app)
    app = get_app(app["id"])
    if u.id in ADMIN_IDS and app["user_id"] != u.id:
        await show(q, scr_admin_apps(0))
    else:
        await show(q, scr_app(app))
    return ("⏹ App stopped", False)


async def cb_logs(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    await show(q, scr_logs(app))
    return ("📜 Logs updated", False)


async def cb_dllog(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    p = app_log_path(app["folder"])
    if not p.exists() or p.stat().st_size == 0:
        return ("📭 No log file yet — run the app first.", True)
    try:
        with open(p, "rb") as fh:
            await ctx.bot.send_document(chat_id=q.message.chat.id, document=fh,
                                        filename=f"{safe_name(app['name'])}_app.log",
                                        caption=f"📜 Full log — {app['name']}")
    except Exception as e:
        return (f"❌ Could not send the log: {str(e)[:120]}", True)
    return ("📎 Log file sent below", False)


async def cb_env(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    await show(q, scr_env(app))


async def cb_envadd(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    ctx.user_data["state"] = "await_env_key"
    ctx.user_data["env_app_id"] = app["id"]
    ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
    await show(q, scr_prompt("ADD VARIABLE", "🔑", "Send the variable <b>KEY</b> name.",
                             f"env:{app['id']}", "BOT_TOKEN\nAPI_ID\nMONGO_URL"))


async def cb_envdel(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app or len(a) < 2:
        return ("❌ App not found.", True)
    del_env(app["id"], a[1])
    await show(q, scr_env(app, f"✅ Deleted <code>{esc(a[1])}</code>"))
    return ("🗑 Variable deleted", False)


async def cb_envclr(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    await show(q, scr_confirm("CLEAR ALL VARIABLES?", "🧹",
                              "Every ENV variable of this app will be removed permanently.",
                              "🧹 Yes, Clear All", f"envclrok:{app['id']}", f"env:{app['id']}"))


async def cb_envclrok(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    clear_env(app["id"])
    await show(q, scr_env(app))
    return ("🧹 All variables cleared", True)


async def cb_set(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    await show(q, scr_settings(app))


async def cb_setar(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    new = 0 if app.get("auto_restart", 1) else 1
    set_auto_restart(app["id"], new)
    app = get_app(app["id"])
    await show(q, scr_settings(app))
    return ("♻️ Auto-restart is now " + ("ON" if new else "OFF"), False)


async def cb_setcmd(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    ctx.user_data["state"] = "await_custom_cmd"
    ctx.user_data["cmd_app_id"] = app["id"]
    ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
    await show(q, scr_prompt("CUSTOM START COMMAND", "🛠", "Send the command that launches your app.",
                             f"set:{app['id']}", "python bot.py\npython -m mypackage\nnode index.js\nnpm start"))


async def cb_setcmdclr(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    set_custom_cmd(app["id"], None)
    await show(q, scr_settings(get_app(app["id"])))
    return ("🧽 Start command reset to default", False)


async def cb_files(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    await show(q, scr_files(app))


async def cb_addfile(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    ctx.user_data["state"] = "await_extra_file"
    ctx.user_data["extra_app_id"] = app["id"]
    ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
    await show(q, scr_prompt("ADD FILE", "➕", "Send any file to place it inside this app's folder.\n\n"
                             "Great for <code>.env</code>, JSON configs, images or extra modules.", f"files:{app['id']}"))


async def cb_del(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    await show(q, scr_confirm("DELETE APP?", "⚠️",
                              f"<b>{esc(clip(app['name'], 28))}</b> will be stopped and all of its files deleted permanently.",
                              "🗑 Yes, Delete", f"delok:{app['id']}", f"app:{app['id']}"))
    return ("⚠️ This cannot be undone", False)


async def cb_delok(q, ctx, u, a):
    app = own_app(safe_int(a[0]) if a else 0, u.id)
    if not app:
        return ("❌ App not found.", True)
    await run_blocking(stop_app, app)
    p = host_root() / app["folder"]
    if p.exists():
        await run_blocking(lambda: shutil.rmtree(p, ignore_errors=True))
    delete_app_rows(app["id"])
    add_log(u.id, "delete_app", app["name"])
    await show(q, scr_apps(u.id, 0))
    return (f"🗑 {clip(app['name'], 40)} deleted", True)


async def cb_skip(q, ctx, u, a):
    s, err = await skip_deps_common(None, ctx)
    if not s:
        return (err, True)
    await show(q, s)
    return ("⏭ Dependencies skipped", False)


async def cb_referral(q, ctx, u, a):
    await show(q, scr_referral(u))


async def cb_leaderboard(q, ctx, u, a):
    await show(q, scr_leaderboard(u))


async def cb_plan(q, ctx, u, a):
    plan = get_plan(safe_int(a[0] if a else 0))
    if not plan or not plan["is_active"]:
        return ("❌ Plan not available.", True)
    await show(q, scr_plan_country(u, plan))


async def cb_plan_pk(q, ctx, u, a):
    plan = get_plan(safe_int(a[0] if a else 0))
    if not plan:
        return ("❌ Plan not found.", True)
    await show(q, scr_plan_pk(u, plan))


async def cb_plan_other(q, ctx, u, a):
    plan = get_plan(safe_int(a[0] if a else 0))
    if not plan:
        return ("❌ Plan not found.", True)
    ctx.user_data["state"] = "await_country"
    ctx.user_data["plan_id_pending"] = plan["id"]
    await show(q, scr_plan_other_prompt(plan))


async def cb_admin(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    await show(q, scr_admin())


async def cb_a_users(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    await show(q, scr_admin_users(safe_int(a[0] if a else 0)))


async def cb_a_banned(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    await show(q, scr_admin_banned())


async def cb_a_apps(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    await show(q, scr_admin_apps(safe_int(a[0] if a else 0)))


async def cb_a_bcast(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    ctx.user_data["state"] = "await_bcast"
    ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
    await show(q, scr_prompt("BROADCAST MODE", "📢",
                             "Send the message (text, photo or file) to deliver to <b>all users</b>.", "cancel_bcast"))


async def cb_a_prem(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    ctx.user_data["state"] = "await_prem"
    ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
    await show(q, scr_prompt("PREMIUM MANAGER", "⭐",
                             "Send <code>user_id days</code> to grant Premium.\nUse <code>0</code> days to remove it.",
                             "admin", "7681558495 30\n7681558495 0"))


async def cb_a_ban(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    ctx.user_data["state"] = "await_ban"
    ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
    await show(q, scr_prompt("BAN USER", "🚫", "Send the <b>user ID</b> to ban.", "admin"))


async def cb_a_unban(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    ctx.user_data["state"] = "await_unban"
    ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
    await show(q, scr_prompt("UNBAN USER", "✅", "Send the <b>user ID</b> to unban.", "admin"))


async def cb_a_maint(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    new = "on" if get_setting("maintenance", "off") == "off" else "off"
    set_setting("maintenance", new)
    add_log(u.id, "maintenance", new)
    await show(q, scr_admin())
    return (f"🛠 Maintenance mode is now {new.upper()}", True)


async def cb_a_logs(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    await show(q, scr_admin_logs())


async def cb_a_stopall(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    await show(q, scr_confirm("STOP ALL APPS?", "⏹",
                              f"This will stop <b>{len(RUNNING)}</b> running app(s) for every user.",
                              "⏹ Yes, Stop Everything", "a_stopallok", "admin"))


async def cb_a_stopallok(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    n = await stop_everything(u.id)
    await show(q, scr_admin())
    return (f"⏹ Stopped {n} app(s)", True)


async def cb_a_plans(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    await show(q, scr_admin_plans())


async def cb_a_plan_add(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    ctx.user_data["state"] = "await_plan_name"
    ctx.user_data["plan_new"] = {}
    await show(q, scr_prompt("NEW PLAN — NAME", "💎", "Send the <b>plan name</b> (e.g. <code>1 Month Premium</code>).",
                             "a_plans", "1 Month Premium"))


async def cb_a_plan_edit(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    plan = get_plan(safe_int(a[0] if a else 0))
    if not plan:
        return ("❌ Plan not found.", True)
    await show(q, scr_admin_plan_edit(plan))


async def cb_a_plan_del(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    plan = get_plan(safe_int(a[0] if a else 0))
    if not plan:
        return ("❌ Plan not found.", True)
    await show(q, scr_confirm("DELETE PLAN?", "⚠️",
                              f"<b>{esc(clip(plan['name'], 30))}</b> will be permanently removed.",
                              "🗑 Yes, Delete", f"a_plan_delok:{plan['id']}", "a_plans"))


async def cb_a_plan_delok(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    plan_id = safe_int(a[0] if a else 0)
    plan = get_plan(plan_id)
    if plan:
        delete_plan(plan_id)
        add_log(u.id, "del_plan", plan["name"])
        await show(q, scr_admin_plans())
        return (f"🗑 Deleted plan {clip(plan['name'], 30)}", True)
    return ("❌ Plan not found.", True)


async def cb_a_plan_field(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    if len(a) < 2:
        return ("❌ Invalid.", True)
    pid = safe_int(a[0])
    field = a[1]
    plan = get_plan(pid)
    if not plan:
        return ("❌ Plan not found.", True)
    ctx.user_data["state"] = "await_plan_field_value"
    ctx.user_data["plan_id_pending"] = pid
    ctx.user_data["plan_field_pending"] = field
    prompts = {
        "name": "Send the <b>new name</b>.",
        "days": "Send the <b>new duration in days</b> (number).",
        "price": "Send the <b>new price</b>.",
        "currency": "Send the <b>new currency code</b> (e.g. PKR).",
        "description": "Send the <b>new description</b>.",
    }
    await show(q, scr_prompt(f"EDIT — {field.upper()}", "✏️", prompts.get(field, "Send the new value."), f"a_plan_edit:{pid}"))


async def cb_a_plan_toggle(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    pid = safe_int(a[0] if a else 0)
    plan = get_plan(pid)
    if not plan:
        return ("❌ Plan not found.", True)
    new = 0 if plan["is_active"] else 1
    update_plan_field(pid, "is_active", new)
    await show(q, scr_admin_plan_edit(get_plan(pid)))
    return (f"📢 Plan {'activated' if new else 'deactivated'}", False)


async def cb_a_paymeth(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    await show(q, scr_admin_paymeth())


async def cb_a_paymeth_add(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    ctx.user_data["state"] = "await_paymeth_add"
    await show(q, scr_prompt(
        "NEW PAYMENT METHOD", "💳",
        "Send 3 lines:\n<code>Method Name\nAccount Number\nAccount Name</code>\nOptional 4th line: <i>instructions</i>.",
        "a_paymeth", "Easypaisa\n0300-1234567\nPROFESSOR ZAPPY\nSend screenshot to support"))


async def cb_a_paymeth_edit(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    m = get_payment_method(safe_int(a[0] if a else 0))
    if not m:
        return ("❌ Not found.", True)
    await show(q, scr_admin_paymeth_edit(m))


async def cb_a_paymeth_del(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    m = get_payment_method(safe_int(a[0] if a else 0))
    if not m:
        return ("❌ Not found.", True)
    await show(q, scr_confirm("DELETE METHOD?", "⚠️",
                              f"<b>{esc(clip(m['method_name'], 30))}</b> will be removed.",
                              "🗑 Yes, Delete", f"a_paymeth_delok:{m['id']}", "a_paymeth"))


async def cb_a_paymeth_delok(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    mid = safe_int(a[0] if a else 0)
    m = get_payment_method(mid)
    if m:
        delete_payment_method(mid)
        add_log(u.id, "del_paymeth", m["method_name"])
        await show(q, scr_admin_paymeth())
        return (f"🗑 Deleted {clip(m['method_name'], 30)}", True)
    return ("❌ Not found.", True)


async def cb_a_paymeth_field(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    if len(a) < 2:
        return ("❌ Invalid.", True)
    mid = safe_int(a[0])
    field = a[1]
    m = get_payment_method(mid)
    if not m:
        return ("❌ Not found.", True)
    ctx.user_data["state"] = "await_paymeth_field_value"
    ctx.user_data["paymeth_id_pending"] = mid
    ctx.user_data["paymeth_field_pending"] = field
    prompts = {
        "method_name": "Send the <b>new method name</b>.",
        "account_number": "Send the <b>new account number</b>.",
        "account_name": "Send the <b>new account name</b>.",
        "instructions": "Send the <b>new instructions</b>.",
    }
    await show(q, scr_prompt(f"EDIT — {field.upper()}", "✏️", prompts.get(field, "Send the new value."), f"a_paymeth_edit:{mid}"))


async def cb_a_paymeth_toggle(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    mid = safe_int(a[0] if a else 0)
    m = get_payment_method(mid)
    if not m:
        return ("❌ Not found.", True)
    new = 0 if m["is_active"] else 1
    update_payment_field(mid, "is_active", new)
    await show(q, scr_admin_paymeth_edit(get_payment_method(mid)))
    return (f"📢 Method {'activated' if new else 'deactivated'}", False)


async def cb_a_limits(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    await show(q, scr_admin_limits())


async def cb_a_limit(q, ctx, u, a):
    if u.id not in ADMIN_IDS:
        return ("⛔ Admins only", True)
    key = a[0] if a else ""
    if key not in ("free_file_limit", "free_zip_limit", "free_total_limit",
                   "max_zip_mb", "referral_needed", "referral_reward_days"):
        return ("❌ Invalid setting.", True)
    ctx.user_data["state"] = "await_limit_value"
    ctx.user_data["limit_key_pending"] = key
    labels = {
        "free_file_limit": "Free File Limit", "free_zip_limit": "Free ZIP Limit",
        "free_total_limit": "Free Total Apps", "max_zip_mb": "Max ZIP Size (MB)",
        "referral_needed": "Referrals Needed", "referral_reward_days": "Referral Reward Days",
    }
    cur = get_setting(key, "0")
    await show(q, scr_prompt(f"SET — {labels.get(key, key.upper())}", "⚙️",
                             f"Current: <code>{esc(cur)}</code>\nSend the <b>new value</b> (non-negative number).",
                             "a_limits"))


ROUTES = {
    "noop": cb_noop, "home": cb_home, "cancel": cb_cancel, "cancel_bcast": cb_cancel_bcast,
    "acct": cb_acct, "limits": cb_limits, "stats": cb_stats, "prem": cb_prem, "help": cb_help,
    "up": cb_up, "apps": cb_apps, "app": cb_app, "run": cb_run, "restart": cb_restart,
    "stop": cb_stop, "logs": cb_logs, "dllog": cb_dllog,
    "env": cb_env, "envadd": cb_envadd, "envdel": cb_envdel, "envclr": cb_envclr,
    "envclrok": cb_envclrok, "set": cb_set, "setar": cb_setar, "setcmd": cb_setcmd,
    "setcmdclr": cb_setcmdclr, "files": cb_files, "addfile": cb_addfile,
    "del": cb_del, "delok": cb_delok, "skip": cb_skip,
    "referral": cb_referral, "leaderboard": cb_leaderboard,
    "plan": cb_plan, "plan_pk": cb_plan_pk, "plan_other": cb_plan_other,
    "admin": cb_admin, "a_users": cb_a_users, "a_banned": cb_a_banned, "a_apps": cb_a_apps,
    "a_bcast": cb_a_bcast, "a_prem": cb_a_prem, "a_ban": cb_a_ban, "a_unban": cb_a_unban,
    "a_maint": cb_a_maint, "a_logs": cb_a_logs, "a_stopall": cb_a_stopall,
    "a_stopallok": cb_a_stopallok,
    "a_plans": cb_a_plans, "a_plan_add": cb_a_plan_add, "a_plan_edit": cb_a_plan_edit,
    "a_plan_del": cb_a_plan_del, "a_plan_delok": cb_a_plan_delok,
    "a_plan_field": cb_a_plan_field, "a_plan_toggle": cb_a_plan_toggle,
    "a_paymeth": cb_a_paymeth, "a_paymeth_add": cb_a_paymeth_add,
    "a_paymeth_edit": cb_a_paymeth_edit, "a_paymeth_del": cb_a_paymeth_del,
    "a_paymeth_delok": cb_a_paymeth_delok, "a_paymeth_field": cb_a_paymeth_field,
    "a_paymeth_toggle": cb_a_paymeth_toggle,
    "a_limits": cb_a_limits, "a_limit": cb_a_limit,
}


async def on_callback(update, ctx):
    q = update.callback_query
    u = q.from_user
    data = q.data or ""
    if not q.message:
        await safe_answer(q, "⌛ This menu expired. Send /start to open a fresh one.", True)
        return
    add_user(u.id, u.username, u.first_name)
    row = get_user(u.id)
    if row and row["banned"]:
        await safe_answer(q, "🚫 Your account is banned.", True)
        return
    if data == "verify_join":
        ok, st = await check_join(u.id, ctx, force=True)
        if not ok:
            await safe_answer(q, "❌ You haven't joined all the channels yet.\n\nJoin them, then tap Continue again.", True)
            await show(q, scr_join(u.id, st))
            return
        await safe_answer(q, "✅ Access granted — welcome aboard!", False)
        ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
        await show(q, scr_dashboard(u))
        return
    if not await gate(update, ctx):
        return
    ctx.user_data["panel"] = (q.message.chat.id, q.message.message_id)
    parts = data.split(":")
    fn = ROUTES.get(parts[0])
    if not fn:
        await safe_answer(q, "⚠️ Unknown action.", True)
        return
    try:
        res = await fn(q, ctx, u, parts[1:])
    except Exception as e:
        log.exception(f"callback {data}")
        await safe_answer(q, f"⚠️ Something went wrong ({type(e).__name__}). Please try again.", True)
        return
    if isinstance(res, tuple):
        await safe_answer(q, res[0], res[1])
    else:
        await safe_answer(q)


async def do_broadcast(bot, chat_id, panel_id, src_chat, src_mid):
    users = all_users()
    sent = failed = 0
    total = len(users)
    for n, r in enumerate(users, 1):
        try:
            await bot.copy_message(chat_id=r["user_id"], from_chat_id=src_chat, message_id=src_mid)
            sent += 1
        except RetryAfter as e:
            await asyncio.sleep(e.retry_after + 1)
            try:
                await bot.copy_message(chat_id=r["user_id"], from_chat_id=src_chat, message_id=src_mid)
                sent += 1
            except Exception:
                failed += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
        if n % 25 == 0 and n < total:
            s = S("BROADCASTING", "📢")
            s.p(f"<b>{bar(n * 100 / max(1, total))}  {int(n * 100 / max(1, total))}%</b>")
            s.kv([("📤", "Sent", str(sent)), ("⚠️", "Failed", str(failed)), ("👥", "Total", str(total))], head=("Metric", "Value"))
            try:
                await push(chat_id, s, panel_id)
            except Exception:
                pass
    add_log(chat_id, "broadcast", f"sent={sent} failed={failed}")
    s = S("BROADCAST COMPLETE", "✅")
    s.kv([("📤", "Sent", str(sent)), ("⚠️", "Failed", str(failed)), ("👥", "Total", str(total))], head=("Metric", "Value"))
    s.kb = [back_row("admin")]
    try:
        await push(chat_id, s, panel_id)
    except Exception:
        pass


async def start_broadcast(update, ctx):
    msg = update.effective_message
    if not msg:
        return
    ctx.user_data["state"] = None
    p = ctx.user_data.get("panel")
    chat_id = update.effective_chat.id
    s = S("BROADCASTING", "📢")
    s.p(f"<b>{bar(0)}  0%</b>")
    mid = await push(chat_id, s, p[1] if p and p[0] == chat_id else None)
    ctx.application.create_task(do_broadcast(ctx.bot, chat_id, mid, chat_id, msg.message_id))


async def on_document(update, ctx):
    msg = update.effective_message
    if not msg or not msg.document:
        return
    u = update.effective_user
    if not u:
        return
    if not await gate(update, ctx):
        return
    doc = msg.document
    state = ctx.user_data.get("state")
    name = doc.file_name or "file"
    ext = os.path.splitext(name)[1].lower()
    fs = doc.file_size or 0
    chat_id = update.effective_chat.id

    if state == "await_bcast" and u.id in ADMIN_IDS:
        await start_broadcast(update, ctx)
        return

    if state == "await_extra_file":
        aid = ctx.user_data.get("extra_app_id")
        app = own_app(aid, u.id) if aid else None
        if not app:
            ctx.user_data.clear()
            await panel_show(update, ctx, scr_result("SESSION EXPIRED", "❌", "Please open the app again."))
            return
        if fs > MAX_FILE_SIZE:
            await alert_msg(update, f"❌ File too big (max {human_size(MAX_FILE_SIZE)}).")
            return
        fp = (host_root() / app["folder"]).resolve()
        fp.mkdir(parents=True, exist_ok=True)
        loader = Loader(chat_id, (ctx.user_data.get("panel") or (0, None))[1], "ADDING FILE", ["Downloading", "Saving"], "➕")
        await loader.start()
        try:
            tf = await doc.get_file()
            await tf.download_to_drive(custom_path=str(fp / safe_name(name)))
            await loader.step(1)
        except Exception as e:
            await loader.stop()
            await panel_show(update, ctx, scr_result("UPLOAD FAILED", "❌", f"<code>{esc(str(e)[:200])}</code>",
                                                     [[P("📁 Files", f"files:{app['id']}")]]))
            return
        await loader.stop()
        ctx.user_data["state"] = None
        ctx.user_data.pop("extra_app_id", None)
        await panel_show(update, ctx, scr_result("FILE ADDED", "✅", f"<code>{esc(safe_name(name))}</code> was added to your app.",
                                                 [[P("📁 Files", f"files:{app['id']}"), P("📂 Open App", f"app:{app['id']}")]]))
        await kill_msg(msg)
        return

    if state == "await_deps":
        aid = ctx.user_data.get("pending_app_id")
        app = get_app(aid) if aid else None
        ftype = app["file_type"] if app else "py"
        if ext in (".txt", ".json") or name.lower() in ("requirements.txt", "package.json"):
            try:
                tf = await doc.get_file()
                content = await tf.download_as_bytearray()
                deps = bytes(content).decode("utf-8", errors="ignore")
            except Exception as e:
                await alert_msg(update, f"❌ Could not read the file: {str(e)[:120]}")
                return
            if not deps.strip():
                await alert_msg(update, "❌ That file is empty.")
                return
            await finalize_deps(update, ctx, deps.strip())
            await kill_msg(msg)
            return
        hint = "requirements.txt" if ftype == "py" else "package.json"
        await alert_msg(update, f"ℹ️ Send {hint} as a .txt/.json file, paste it as text, or tap Skip.")
        return

    if state != "await_file":
        await reply_screen(update, ctx, scr_result(
            "UPLOAD FIRST", "ℹ️", "Tap <b>Upload App</b> or <b>Upload ZIP</b> before sending a file.",
            [[G("🚀 Upload App", "up:file"), G("📦 Upload ZIP", "up:zip")], [P("🏠 Dashboard", "home")]]))
        return

    if ext not in ALLOWED_UPLOAD:
        await alert_msg(update, "❌ Only .py, .js and .zip files are allowed.")
        return
    if fs > MAX_FILE_SIZE:
        await alert_msg(update, f"❌ Maximum file size is {human_size(MAX_FILE_SIZE)}.")
        return
    if not is_premium(u.id):
        total = count_user_total(u.id)
        if total >= get_free_total_limit():
            await alert_msg(update, f"⭐ Total app limit reached ({get_free_total_limit()}). Upgrade to Premium for unlimited uploads.")
            return
        if ext == ".zip" and count_user_zips(u.id) >= get_free_zip_limit():
            await alert_msg(update, f"⭐ ZIP limit reached ({get_free_zip_limit()}). Upgrade to Premium for unlimited uploads.")
            return
        if ext != ".zip" and count_user_regular(u.id) >= get_free_file_limit():
            await alert_msg(update, f"⭐ File limit reached ({get_free_file_limit()}). Upgrade to Premium for unlimited uploads.")
            return

    panel = ctx.user_data.get("panel")
    loader = Loader(chat_id, panel[1] if panel and panel[0] == chat_id else None,
                    f"UPLOADING — {esc(clip(name, 18))}", ["Downloading", "Extracting", "Detecting entry point"], "📤")
    await loader.start()
    host_root()
    sname = safe_name(name)
    folder = app_folder(u.id, sname)
    fp = (host_root() / folder).resolve()
    fp.mkdir(parents=True, exist_ok=True)
    try:
        tf = await doc.get_file()
        if ext == ".zip":
            content = await tf.download_as_bytearray()
            await loader.step(1)
            await run_blocking(extract_zip, bytes(content), fp)
        else:
            await tf.download_to_drive(custom_path=str(fp / sname))
            await loader.step(1)
        await loader.step(2)
    except Exception as e:
        await loader.stop()
        await run_blocking(lambda: shutil.rmtree(fp, ignore_errors=True))
        await panel_show(update, ctx, scr_result("UPLOAD FAILED", "❌", f"<code>{esc(str(e)[:200])}</code>",
                                                 [[G("🔁 Try Again", f"up:{'zip' if ext == '.zip' else 'file'}"), P("🏠 Dashboard", "home")]]))
        return

    if ext == ".zip":
        main_file, main_ext = await run_blocking(detect_entry, fp)
        if not main_file:
            await loader.stop()
            await run_blocking(lambda: shutil.rmtree(fp, ignore_errors=True))
            await panel_show(update, ctx, scr_result(
                "NO ENTRY FILE", "❌",
                "No entry file found in this ZIP.\n\nInclude a <code>package.json</code> (Node.js) or a <code>.py</code> file (Python).",
                [[G("🔁 Try Again", "up:zip"), P("🏠 Dashboard", "home")]]))
            return
    else:
        main_file, main_ext = sname, ext[1:]

    await loader.stop()
    app_id = create_app(u.id, name, folder, main_file, main_ext, 0)
    app = get_app(app_id)

    existing = None
    if main_ext == "py":
        cand = (fp / main_file).parent / "requirements.txt"
        if cand.exists():
            existing = cand
        elif (fp / "requirements.txt").exists():
            existing = fp / "requirements.txt"
    else:
        proj = project_dir_for(fp, main_file)
        if (proj / "package.json").exists():
            existing = proj / "package.json"

    if existing:
        try:
            content = existing.read_text(encoding="utf-8", errors="ignore").strip()
        except Exception:
            content = ""
        if content:
            set_app_deps(app_id)
            app = get_app(app_id)
            ctx.user_data["state"] = None
            ctx.user_data.pop("pending_app_id", None)
            await panel_show(update, ctx, scr_ready(app, f"✅ {existing.name} found"))
            await kill_msg(msg)
            return

    ctx.user_data["state"] = "await_deps"
    ctx.user_data["pending_app_id"] = app_id
    await panel_show(update, ctx, scr_need_deps(app, fs))
    await kill_msg(msg)


async def alert_msg(update, text):
    msg = update.effective_message
    if not msg:
        return
    try:
        m = await msg.reply_text(text)
        await asyncio.sleep(0)
        asyncio.get_running_loop().call_later(6, lambda: asyncio.ensure_future(kill_msg(m)))
    except Exception:
        pass


async def on_text(update, ctx):
    try:
        msg = update.effective_message
        if not msg:
            return
        text = msg.text
        if text is None:
            return
        u = update.effective_user
        if not u:
            return
        chat = update.effective_chat
        if not chat:
            return
        if chat.type != "private":
            if u.id not in ADMIN_IDS:
                await group_redirect(chat.id, u)
            return
        if not await gate(update, ctx):
            return
        state = ctx.user_data.get("state")

        if state == "await_env_key":
            aid = ctx.user_data.get("env_app_id")
            key = text.strip().upper().replace(" ", "_")
            await kill_msg(msg)
            if not re.match(r"^[A-Z_][A-Z0-9_]*$", key) or len(key) > 32:
                await panel_show(update, ctx, scr_prompt("ADD VARIABLE", "🔑",
                                 "❌ Invalid key. Use A-Z, 0-9 and _ (max 32 chars).\n\nSend the <b>KEY</b> again.",
                                 f"env:{aid}", "BOT_TOKEN\nAPI_ID\nMONGO_URL"))
                return
            ctx.user_data["env_key"] = key
            ctx.user_data["state"] = "await_env_val"
            await panel_show(update, ctx, scr_prompt("ADD VARIABLE", "🔑",
                             f"Key: <code>{esc(key)}</code>\n\nNow send the <b>value</b>. Your message is deleted right after for safety.",
                             f"env:{aid}"))
            return

        if state == "await_env_val":
            aid = ctx.user_data.get("env_app_id")
            key = ctx.user_data.get("env_key")
            val = text.strip()
            await kill_msg(msg)
            app = own_app(aid, u.id) if aid else None
            if not app or not key:
                ctx.user_data.clear()
                await panel_show(update, ctx, scr_result("SESSION EXPIRED", "❌", "Please open the app again."))
                return
            if not val:
                await panel_show(update, ctx, scr_prompt("ADD VARIABLE", "🔑", "❌ Empty value. Send the <b>value</b> again.", f"env:{aid}"))
                return
            set_env(aid, key, val)
            for k in ("state", "env_app_id", "env_key"):
                ctx.user_data.pop(k, None)
            await panel_show(update, ctx, scr_env(app, f"✅ Saved <code>{esc(key)}</code>"))
            return

        if state == "await_custom_cmd":
            aid = ctx.user_data.get("cmd_app_id")
            app = own_app(aid, u.id) if aid else None
            await kill_msg(msg)
            if not app:
                ctx.user_data.clear()
                await panel_show(update, ctx, scr_result("SESSION EXPIRED", "❌", "Please open the app again."))
                return
            cmd = text.strip()
            try:
                ok = bool(cmd) and bool(shlex.split(cmd))
            except ValueError:
                ok = False
            if not ok:
                await panel_show(update, ctx, scr_prompt("CUSTOM START COMMAND", "🛠", "❌ Invalid command. Send it again.", f"set:{aid}"))
                return
            set_custom_cmd(aid, cmd)
            ctx.user_data["state"] = None
            ctx.user_data.pop("cmd_app_id", None)
            await panel_show(update, ctx, scr_settings(get_app(aid)))
            return

        if state == "await_deps":
            t = text.strip()
            await kill_msg(msg)
            if t.lower() in ("skip", "-", "none", "no"):
                s, err = await skip_deps_common(update, ctx)
                await panel_show(update, ctx, s or scr_result("SKIP", "ℹ️", err))
                return
            if not t:
                return
            await finalize_deps(update, ctx, t)
            return

        if state == "await_bcast" and u.id in ADMIN_IDS:
            await start_broadcast(update, ctx)
            return

        if state == "await_prem" and u.id in ADMIN_IDS:
            parts = text.split()
            await kill_msg(msg)
            if len(parts) < 2 or not parts[0].lstrip("-").isdigit() or not parts[1].lstrip("-").isdigit():
                await panel_show(update, ctx, scr_prompt("PREMIUM MANAGER", "⭐", "❌ Format: <code>user_id days</code>", "admin"))
                return
            ctx.user_data["state"] = None
            msg2 = apply_premium(u.id, int(parts[0]), int(parts[1]))
            await panel_show(update, ctx, scr_result("PREMIUM MANAGER", "⭐", msg2, [[G("⭐ Another", "a_prem")], back_row("admin")]))
            return

        if state in ("await_ban", "await_unban") and u.id in ADMIN_IDS:
            t = text.strip()
            await kill_msg(msg)
            if not t.lstrip("-").isdigit():
                await panel_show(update, ctx, scr_prompt("USER ID", "🆔", "❌ Send a numeric <b>user ID</b>.", "admin"))
                return
            tid = int(t)
            ctx.user_data["state"] = None
            if state == "await_ban":
                if tid in ADMIN_IDS:
                    msg2 = "⚠️ You cannot ban an admin."
                elif not get_user(tid):
                    msg2 = f"❌ User <code>{tid}</code> not found."
                else:
                    ban_user(tid)
                    add_log(u.id, "ban", str(tid))
                    msg2 = f"🚫 Banned <code>{tid}</code>."
            else:
                unban_user(tid)
                add_log(u.id, "unban", str(tid))
                msg2 = f"✅ Unbanned <code>{tid}</code>."
            await panel_show(update, ctx, scr_result("DONE", "✅", msg2, [back_row("admin")]))
            return

        if state == "await_country":
            country = text.strip()
            await kill_msg(msg)
            if not country or len(country) > 40:
                await panel_show(update, ctx, scr_result("INVALID", "❌", "Please send a valid country name."))
                return
            plan_id = ctx.user_data.get("plan_id_pending")
            plan = get_plan(plan_id) if plan_id else None
            ctx.user_data["state"] = None
            ctx.user_data.pop("plan_id_pending", None)
            if not plan:
                await panel_show(update, ctx, scr_result("SESSION EXPIRED", "❌", "Please pick a plan again."))
                return
            await panel_show(update, ctx, scr_plan_other(u, plan, country))
            return

        if state == "await_plan_name" and u.id in ADMIN_IDS:
            await kill_msg(msg)
            name = text.strip()
            if not name or len(name) > 40:
                await panel_show(update, ctx, scr_prompt("NEW PLAN — NAME", "💎", "❌ Send a valid name (max 40 chars).", "a_plans"))
                return
            ctx.user_data["plan_new"] = {"name": name}
            ctx.user_data["state"] = "await_plan_days"
            await panel_show(update, ctx, scr_prompt("NEW PLAN — DAYS", "⏱", "Send the plan duration in <b>days</b> (e.g. <code>30</code>).", "a_plans", "30"))
            return

        if state == "await_plan_days" and u.id in ADMIN_IDS:
            await kill_msg(msg)
            try:
                days = int(text.strip())
                if days <= 0 or days > 100000:
                    raise ValueError
            except Exception:
                await panel_show(update, ctx, scr_prompt("NEW PLAN — DAYS", "⏱", "❌ Send a positive number of days.", "a_plans"))
                return
            ctx.user_data.setdefault("plan_new", {})["days"] = days
            ctx.user_data["state"] = "await_plan_price"
            await panel_show(update, ctx, scr_prompt("NEW PLAN — PRICE", "💰", "Send the price (numbers, e.g. <code>500</code>).", "a_plans", "500"))
            return

        if state == "await_plan_price" and u.id in ADMIN_IDS:
            await kill_msg(msg)
            price = text.strip()
            if not price or len(price) > 16:
                await panel_show(update, ctx, scr_prompt("NEW PLAN — PRICE", "💰", "❌ Send a valid price.", "a_plans"))
                return
            ctx.user_data.setdefault("plan_new", {})["price"] = price
            ctx.user_data["state"] = "await_plan_currency"
            await panel_show(update, ctx, scr_prompt("NEW PLAN — CURRENCY", "🌍", "Send the currency code (e.g. <code>PKR</code>, <code>USD</code>, <code>INR</code>).", "a_plans", "PKR"))
            return

        if state == "await_plan_currency" and u.id in ADMIN_IDS:
            await kill_msg(msg)
            cur = text.strip().upper()
            if not cur or len(cur) > 8:
                await panel_show(update, ctx, scr_prompt("NEW PLAN — CURRENCY", "🌍", "❌ Send a currency code.", "a_plans"))
                return
            ctx.user_data.setdefault("plan_new", {})["currency"] = cur
            ctx.user_data["state"] = "await_plan_desc"
            await panel_show(update, ctx, scr_prompt("NEW PLAN — DESCRIPTION", "📝", "Send a short description (or /skip to leave blank).", "a_plans", "Unlimited apps + priority support"))
            return

        if state == "await_plan_desc" and u.id in ADMIN_IDS:
            await kill_msg(msg)
            desc = text.strip()
            if desc == "/skip":
                desc = ""
            p = ctx.user_data.get("plan_new") or {}
            if not p.get("name"):
                ctx.user_data["state"] = None
                await panel_show(update, ctx, scr_result("ERROR", "❌", "Missing plan data."))
                return
            create_plan(p["name"], p.get("days", 30), p.get("price", "0"), p.get("currency", "PKR"), desc)
            ctx.user_data["state"] = None
            ctx.user_data.pop("plan_new", None)
            add_log(u.id, "add_plan", p["name"])
            await panel_show(update, ctx, scr_result("PLAN CREATED", "✅",
                                                     f"Plan <b>{esc(p['name'])}</b> added successfully.",
                                                     [back_row("a_plans")]))
            return

        if state == "await_plan_field_value" and u.id in ADMIN_IDS:
            await kill_msg(msg)
            field = ctx.user_data.get("plan_field_pending")
            pid = ctx.user_data.get("plan_id_pending")
            val = text.strip()
            if field == "days":
                try:
                    val = int(val)
                    if val <= 0:
                        raise ValueError
                except Exception:
                    await panel_show(update, ctx, scr_result("INVALID", "❌", "Days must be a positive number."))
                    return
            elif field == "price":
                if not val or len(val) > 16:
                    await panel_show(update, ctx, scr_result("INVALID", "❌", "Send a valid price."))
                    return
            elif field == "currency":
                val = val.upper()
                if not val or len(val) > 8:
                    await panel_show(update, ctx, scr_result("INVALID", "❌", "Send a currency code."))
                    return
            update_plan_field(pid, field, val)
            ctx.user_data["state"] = None
            ctx.user_data.pop("plan_field_pending", None)
            ctx.user_data.pop("plan_id_pending", None)
            plan = get_plan(pid)
            if plan:
                await panel_show(update, ctx, scr_admin_plan_edit(plan))
            else:
                await panel_show(update, ctx, scr_admin_plans())
            return

        if state == "await_paymeth_add" and u.id in ADMIN_IDS:
            await kill_msg(msg)
            lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
            if len(lines) < 3:
                await panel_show(update, ctx, scr_result(
                    "INVALID FORMAT", "❌",
                    "Send 3 lines:\n<code>Method Name\nAccount Number\nAccount Name</code>\nOptional 4th line: instructions."))
                return
            name, number, acc_name = lines[0], lines[1], lines[2]
            instructions = lines[3] if len(lines) > 3 else ""
            create_payment_method(name, number, acc_name, instructions)
            ctx.user_data["state"] = None
            add_log(u.id, "add_paymeth", name)
            await panel_show(update, ctx, scr_result("PAYMENT METHOD ADDED", "✅",
                                                     f"<b>{esc(name)}</b> added successfully.",
                                                     [back_row("a_paymeth")]))
            return

        if state == "await_paymeth_field_value" and u.id in ADMIN_IDS:
            await kill_msg(msg)
            field = ctx.user_data.get("paymeth_field_pending")
            mid = ctx.user_data.get("paymeth_id_pending")
            val = text.strip()
            if not val:
                await panel_show(update, ctx, scr_result("INVALID", "❌", "Value cannot be empty."))
                return
            update_payment_field(mid, field, val)
            ctx.user_data["state"] = None
            ctx.user_data.pop("paymeth_field_pending", None)
            ctx.user_data.pop("paymeth_id_pending", None)
            m = get_payment_method(mid)
            if m:
                await panel_show(update, ctx, scr_admin_paymeth_edit(m))
            else:
                await panel_show(update, ctx, scr_admin_paymeth())
            return

        if state == "await_limit_value" and u.id in ADMIN_IDS:
            await kill_msg(msg)
            key = ctx.user_data.get("limit_key_pending")
            val = text.strip()
            try:
                n = int(val)
                if n < 0:
                    raise ValueError
            except Exception:
                await panel_show(update, ctx, scr_result("INVALID", "❌", "Send a non-negative number."))
                return
            set_setting(key, str(n))
            ctx.user_data["state"] = None
            ctx.user_data.pop("limit_key_pending", None)
            add_log(u.id, "set_limit", f"{key}={n}")
            await panel_show(update, ctx, scr_admin_limits())
            return

        await reply_screen(update, ctx, scr_result(
            "USE THE MENU", "ℹ️", "Use the buttons below to navigate.", [[P("🏠 Dashboard", "home")]]))
    except Exception as e:
        log.exception(f"on_text error: {e}")


async def on_group_cmd(update, ctx):
    try:
        msg = update.effective_message
        if not msg or not msg.text:
            return
        parts = msg.text.split()
        if not parts:
            return
        cmd = parts[0].split("@")[0].lower()
        if cmd == "/start":
            return
        u = update.effective_user
        if not u:
            return
        if u.id in ADMIN_IDS:
            return
        await group_redirect(update.effective_chat.id, u)
    except Exception as e:
        log.debug(f"on_group_cmd: {e}")


async def on_photo(update, ctx):
    msg = update.effective_message
    if not msg:
        return
    u = update.effective_user
    if not u:
        return
    if update.effective_chat.type != "private":
        return
    if ctx.user_data.get("state") != "await_bcast" or u.id not in ADMIN_IDS:
        return
    await start_broadcast(update, ctx)


async def on_chat_member(update, ctx):
    m = update.my_chat_member
    if not m:
        return
    ch = m.chat
    st = m.new_chat_member.status
    if st in ("member", "administrator") and ch.type in ("group", "supergroup"):
        s = S("THANKS FOR ADDING ME!", "👋")
        s.p("🔥 <b>PROFESSOR ZAPPY HOSTING</b>\n🐍 Python + 🟨 Node.js hosting\n\n"
            "I work in <b>private chat</b> — tap below to open me in DM 👇")
        s.kb = [[G("🚀 Open Private Chat", url=f"https://t.me/{BOT_USERNAME}?start=fromgroup")]]
        try:
            await push(ch.id, s)
        except Exception:
            pass


async def err_handler(update, ctx):
    e = ctx.error
    log.error(f"Update error: {type(e).__name__}: {e}")
    try:
        t = str(e).lower()
        if any(k in t for k in ("forbidden", "blocked", "chat not found", "deactivated", "not modified")):
            return
        if update is not None and getattr(update, "callback_query", None):
            await safe_answer(update.callback_query, "⚠️ Something went wrong. Please try again.", True)
        elif update is not None and getattr(update, "effective_chat", None):
            await push(update.effective_chat.id, scr_result("OOPS", "⚠️", "Something went wrong. Please try again."))
    except Exception:
        pass


async def auto_restart_monitor(app):
    while True:
        try:
            await asyncio.sleep(MONITOR_INTERVAL)
            for folder in list(SHOULD_RUN):
                if is_running(folder) or folder in STARTING:
                    continue
                with db() as c:
                    r = c.execute("SELECT * FROM apps WHERE folder=?", (folder,)).fetchone()
                if not r:
                    SHOULD_RUN.discard(folder)
                    continue
                a = dict(r)
                if not a.get("auto_restart", 1):
                    SHOULD_RUN.discard(folder)
                    update_app_status(a["id"], "crashed")
                    continue
                t = time.time()
                hist = [x for x in RESTARTS.get(folder, []) if t - x < RESTART_WINDOW]
                if len(hist) >= MAX_RESTARTS:
                    SHOULD_RUN.discard(folder)
                    RESTARTS.pop(folder, None)
                    update_app_status(a["id"], "crashed")
                    s = S("APP KEEPS CRASHING", "🟠")
                    s.p(f"<b>{esc(clip(a['name'], 24))}</b> crashed {MAX_RESTARTS} times in {RESTART_WINDOW // 60} minutes, so auto-restart was paused.")
                    s.quote("Open the logs, fix the error, then run it again.")
                    s.kb = [[P("📜 Logs", f"logs:{a['id']}"), G("▶️ Run", f"run:{a['id']}")]]
                    try:
                        await push(a["user_id"], s)
                    except Exception:
                        pass
                    continue
                hist.append(t)
                RESTARTS[folder] = hist
                log.info(f"[auto-restart] {folder}")
                ok, _ = await run_blocking(start_process, a)
                if ok:
                    update_app_status(a["id"], "running", now().isoformat())
                else:
                    update_app_status(a["id"], "error")
        except asyncio.CancelledError:
            break
        except Exception as e:
            log.error(f"monitor error: {e}")


async def post_init(app):
    global BOT_USERNAME
    host_root()
    me = await app.bot.get_me()
    BOT_USERNAME = me.username
    try:
        await app.bot.set_my_commands([
            BotCommand("start", "Open dashboard"),
            BotCommand("files", "My apps"),
            BotCommand("premium", "Plans & pricing"),
            BotCommand("support", "Contact support"),
            BotCommand("help", "Help center"),
            BotCommand("cancel", "Cancel current action"),
        ])
    except Exception as e:
        log.warning(f"set commands: {e}")
    revive = []
    with db() as c:
        for r in c.execute("SELECT * FROM apps WHERE pid IS NOT NULL OR status='running'").fetchall():
            if r["pid"]:
                kill_stale(r["pid"])
            c.execute("UPDATE apps SET pid=NULL WHERE id=?", (r["id"],))
            if r["status"] == "running" and (r["auto_restart"] if r["auto_restart"] is not None else 1):
                revive.append(r["folder"])
    for f in revive:
        SHOULD_RUN.add(f)
    print(f"🤖 Bot: @{BOT_USERNAME}")
    print(f"📁 Host root: {host_root()}")
    print(f"🐍 Python: {sys.executable}")
    nv = node_version()
    print(f"🟨 Node.js: {'✅ ' + nv if nv else '❌ not installed'}")
    print(f"📦 npm: {'✅' if npm_available() else '❌ not installed'}")
    print(f"♻️ Reviving {len(revive)} app(s) after restart")
    app.bot_data["monitor_task"] = asyncio.create_task(auto_restart_monitor(app))
    print("♻️ Auto-restart monitor: ON")


async def post_shutdown(app):
    t = app.bot_data.get("monitor_task")
    if t:
        t.cancel()
    stop_all_processes()
    if HTTP["client"] is not None:
        try:
            await HTTP["client"].aclose()
        except Exception:
            pass


def main():
    if not BOT_TOKEN:
        print("✗ BOT_TOKEN is missing.")
        print("  Set the BOT_TOKEN environment variable or put the token in bot_token.txt next to this file.")
        sys.exit(1)
    init_db()
    host_root()
    app = (Application.builder().token(BOT_TOKEN).concurrent_updates(True)
           .post_init(post_init).post_shutdown(post_shutdown).build())

    private = filters.ChatType.PRIVATE
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help, filters=private))
    app.add_handler(CommandHandler("premium", cmd_premium, filters=private))
    app.add_handler(CommandHandler("files", cmd_files, filters=private))
    app.add_handler(CommandHandler("skip", cmd_skip, filters=private))
    app.add_handler(CommandHandler("cancel", cmd_cancel, filters=private))
    app.add_handler(CommandHandler("website", cmd_website, filters=private))
    app.add_handler(CommandHandler("support", cmd_support, filters=private))

    app.add_handler(CommandHandler("admin", cmd_admin, filters=private))
    app.add_handler(CommandHandler("stats", cmd_stats, filters=private))
    app.add_handler(CommandHandler("users", cmd_users, filters=private))
    app.add_handler(CommandHandler("broadcast", cmd_broadcast, filters=private))
    app.add_handler(CommandHandler("maintenance", cmd_maintenance, filters=private))
    app.add_handler(CommandHandler("stopall", cmd_stopall, filters=private))
    app.add_handler(CommandHandler("setpremium", cmd_setpremium, filters=private))
    app.add_handler(CommandHandler("ban", cmd_ban, filters=private))
    app.add_handler(CommandHandler("unban", cmd_unban, filters=private))

    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.Document.ALL, on_document))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    app.add_handler(MessageHandler(filters.COMMAND & filters.ChatType.GROUPS, on_group_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(ChatMemberHandler(on_chat_member, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_error_handler(err_handler)

    app.run_polling(drop_pending_updates=True, allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
