import json
import os
import sys
import urllib.error
import urllib.request
import uuid

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
VIDEO_PATH = os.environ.get("VIDEO_PATH", "out/short.mp4")
MODE = sys.argv[1] if len(sys.argv) > 1 else "video"


def send_message(text: str):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("[INFO] Telegram credentials not set; skipping send_message.")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = json.dumps({"chat_id": TELEGRAM_CHAT_ID, "text": text}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        print(f"[OK] Telegram message sent (HTTP {resp.status})")


def send_video(video_path: str, caption: str):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("[INFO] Telegram credentials not set; skipping send_video.")
        return
    if not os.path.exists(video_path):
        send_message("❌ Не удалось найти готовый MP4 файл. Проверь логи GitHub Actions.")
        sys.exit(1)

    size_mb = os.path.getsize(video_path) / (1024 * 1024)
    print(f"[INFO] Uploading {video_path} ({size_mb:.2f} MB) to Telegram chat {TELEGRAM_CHAT_ID}...")

    boundary = f"----AGYBoundary{uuid.uuid4().hex}"
    parts = []

    def add_field(name: str, value: str):
        parts.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                f"{value}\r\n"
            ).encode("utf-8")
        )

    add_field("chat_id", TELEGRAM_CHAT_ID)
    add_field("caption", caption[:1020])
    add_field("width", "1080")
    add_field("height", "1920")
    add_field("supports_streaming", "true")

    with open(video_path, "rb") as f:
        video_bytes = f.read()

    parts.append(
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="video"; filename="{os.path.basename(video_path)}"\r\n'
            f"Content-Type: video/mp4\r\n\r\n"
        ).encode("utf-8")
    )
    parts.append(video_bytes)
    parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendVideo"
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            print(f"[OK] Video sent to Telegram! (HTTP {resp.status})")
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="ignore")
        print(f"[ERROR] Telegram sendVideo failed: HTTP {e.code} {err}")
        sys.exit(1)


def main():
    if MODE == "error":
        prompt = os.environ.get("SHORT_PROMPT", "")
        run_url = os.environ.get("GITHUB_RUN_URL", "")
        msg = f"❌ Ошибка при рендере ролика «{prompt}»."
        if run_url:
            msg += f"\nЛоги: {run_url}"
        send_message(msg)
        return

    caption = "🎬 Готово! Твой Short."
    if os.path.exists("scenes.json"):
        try:
            with open("scenes.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("caption"):
                caption = data["caption"]
        except Exception:
            pass
    send_video(VIDEO_PATH, caption)
    yt = data.get("yt") if os.path.exists("scenes.json") else None
    if yt:
        tags = " ".join("#" + str(h).lstrip("#").replace(" ", "") for h in yt.get("hashtags", []))
        send_message("📝 Названия:\n" + "\n".join(f"• {t}" for t in yt.get("titles", [])))
        send_message(f"{yt.get('description', '')}\n\n{tags} #Shorts"[:4000])
        send_message("🏷 Теги: " + ", ".join(map(str, yt.get("tags", [])))[:4000])


if __name__ == "__main__":
    main()
