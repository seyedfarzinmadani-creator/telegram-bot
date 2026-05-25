"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Instagram Downloader Bot - Telegram
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
نصب:
  pip install "python-telegram-bot==20.7" yt-dlp
"""

import os, re, sys, logging, tempfile
from pathlib import Path

# ══════════════════════════════════════════
#   ⚙️  تنظیمات
# ══════════════════════════════════════════
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
MAX_FILE_MB = 50
PROXY = None   # اگه پروکسی لازم داشتی اینجا بذار مثلاً: "socks5://127.0.0.1:2080"
# ══════════════════════════════════════════

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(message)s",
    level=logging.INFO
)
log = logging.getLogger(__name__)

# ── بررسی پکیج‌ها ─────────────────────────
try:
    from telegram import Update
    from telegram.ext import (
        Application, ApplicationBuilder,
        CommandHandler, MessageHandler,
        filters, ContextTypes
    )
    from telegram.request import HTTPXRequest
except ImportError:
    print("❌ پکیج python-telegram-bot نصب نیست!")
    print('   اجرا کن: pip install "python-telegram-bot==20.7"')
    sys.exit(1)

try:
    import yt_dlp
except ImportError:
    print("❌ yt-dlp نصب نیست!")
    print("   اجرا کن: pip install yt-dlp")
    sys.exit(1)


# ── توابع کمکی ────────────────────────────
def is_instagram(url: str) -> bool:
    return bool(re.search(
        r'(https?://)?(www\.)?instagram\.com/(p|reel|tv|stories)/[A-Za-z0-9_\-]+',
        url
    ))

def clean_url(url: str) -> str:
    url = url.strip()
    if not url.startswith("http"):
        url = "https://" + url
    m = re.search(
        r'(https?://(?:www\.)?instagram\.com/(?:p|reel|tv|stories/[^/]+)/[A-Za-z0-9_\-]+)',
        url
    )
    return (m.group(1) + "/") if m else url


# ── دانلود با yt-dlp ──────────────────────
def download(url: str, outdir: str) -> dict:
    url = clean_url(url)
    opts = {
        'outtmpl': os.path.join(outdir, '%(id)s.%(ext)s'),
        'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
        'merge_output_format': 'mp4',
        'quiet': True,
        'no_warnings': True,
        'http_headers': {
            'User-Agent': (
                'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) '
                'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
            ),
        },
    }
    if PROXY:
        opts['proxy'] = PROXY

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            files = []
            entries = info.get('entries') or [info]
            for e in entries:
                if not e:
                    continue
                fp = ydl.prepare_filename(e)
                if not os.path.exists(fp):
                    base = os.path.splitext(fp)[0]
                    for ext in ('.mp4', '.webm', '.mkv', '.jpg', '.jpeg', '.png'):
                        if os.path.exists(base + ext):
                            fp = base + ext
                            break
                if os.path.exists(fp):
                    sz = os.path.getsize(fp) / 1024 / 1024
                    files.append({
                        'path': fp,
                        'size_mb': round(sz, 1),
                        'title': (e.get('title') or 'Instagram')[:60],
                        'type': 'video' if fp.endswith(('.mp4','.webm','.mkv')) else 'photo'
                    })

            if not files:
                for f in Path(outdir).iterdir():
                    if f.suffix.lower() in ('.mp4','.webm','.mkv','.jpg','.jpeg','.png'):
                        sz = f.stat().st_size / 1024 / 1024
                        files.append({
                            'path': str(f),
                            'size_mb': round(sz, 1),
                            'title': f.stem[:60],
                            'type': 'video' if f.suffix.lower() in ('.mp4','.webm','.mkv') else 'photo'
                        })

            if files:
                return {'ok': True, 'files': files}
            return {'ok': False, 'err': 'فایلی دانلود نشد'}

    except yt_dlp.utils.DownloadError as e:
        msg = str(e).lower()
        if 'private' in msg:
            return {'ok': False, 'err': '🔒 این پست خصوصی است'}
        if 'login' in msg:
            return {'ok': False, 'err': '🔒 نیاز به لاگین دارد'}
        if '404' in msg or 'not found' in msg:
            return {'ok': False, 'err': '❌ پست پیدا نشد'}
        return {'ok': False, 'err': f'❌ {str(e)[:200]}'}
    except Exception as e:
        return {'ok': False, 'err': f'❌ خطا: {str(e)[:200]}'}


# ── هندلرهای تلگرام ───────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 سلام!\n\n"
        "لینک پست، ریلز یا استوری اینستاگرام رو بفرست تا دانلود کنم 📥\n\n"
        "✅ ویدیو، ریلز، عکس، آلبوم، IGTV\n"
        "⚠️ فقط پست‌های عمومی (public)\n\n"
        "دستور /help برای راهنما"
    )

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 راهنما:\n\n"
        "۱. اینستاگرام → روی پست بزن ⋯\n"
        "۲. Copy Link رو انتخاب کن\n"
        "۳. لینک رو اینجا بفرست\n\n"
        "مثال:\nhttps://www.instagram.com/reel/ABC123/"
    )

async def handle_link(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()

    if not is_instagram(url):
        await update.message.reply_text(
            "⚠️ لینک اینستاگرام شناسایی نشد!\n"
            "لطفاً یک لینک معتبر بفرست.\n\n"
            "مثال: https://www.instagram.com/reel/..."
        )
        return

    msg = await update.message.reply_text("⏳ در حال دانلود، صبر کن...")

    with tempfile.TemporaryDirectory() as tmpdir:
        result = download(url, tmpdir)

        if not result['ok']:
            await msg.edit_text(f"دانلود ناموفق\n\n{result['err']}")
            return

        files = result['files']
        await msg.edit_text(f"✅ آماده شد! در حال ارسال {len(files)} فایل...")

        for i, fi in enumerate(files):
            fp, sz, title, ftype = fi['path'], fi['size_mb'], fi['title'], fi['type']
            if sz > MAX_FILE_MB:
                await update.message.reply_text(
                    f"⚠️ فایل {i+1} بیش از {MAX_FILE_MB}MB است ({sz} MB) — قابل ارسال نیست"
                )
                continue
            caption = f"📥 {title}\n💾 {sz} MB"
            try:
                with open(fp, 'rb') as f:
                    if ftype == 'video':
                        await update.message.reply_video(
                            video=f, caption=caption, supports_streaming=True,
                            read_timeout=120, write_timeout=120, connect_timeout=30
                        )
                    else:
                        await update.message.reply_photo(photo=f, caption=caption)
            except Exception as e:
                log.error(f"Send error: {e}")
                await update.message.reply_text(f"❌ ارسال فایل {i+1} شکست خورد: {str(e)[:100]}")

        try:
            await msg.delete()
        except:
            pass

async def on_error(update: object, ctx: ContextTypes.DEFAULT_TYPE):
    log.error("Unhandled error:", exc_info=ctx.error)


# ── اجرای اصلی ────────────────────────────
def main():
    if not BOT_TOKEN:
        print("❌ BOT_TOKEN تنظیم نشده!")
        print("   فایل را باز کن و توکن @BotFather را جای‌گزین کن")
        sys.exit(1)

    print("🤖 ربات Instagram Downloader شروع به کار کرد")
    print("   Ctrl+C برای توقف\n")

    # تنظیم timeout بالاتر برای جلوگیری از خطای TimedOut
    request = HTTPXRequest(
        connection_pool_size=8,
        connect_timeout=30.0,
        read_timeout=60.0,
        write_timeout=60.0,
        pool_timeout=30.0,
        proxy=PROXY,
    )

    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .request(request)
        .get_updates_request(HTTPXRequest(
            connect_timeout=30.0,
            read_timeout=60.0,
            proxy=PROXY,
        ))
        .build()
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))
    app.add_error_handler(on_error)

    # polling با timeout بالاتر
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        timeout=30,
        poll_interval=1.0,
        drop_pending_updates=True,   # ← آپدیت‌های قدیمی رو نادیده بگیر
    )


if __name__ == "__main__":
    main()
