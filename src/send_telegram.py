"""Send a rendered review MP4 to Telegram; never publish to TikTok."""
from __future__ import annotations
import argparse, http.client, json, os, secrets, ssl, time, urllib.request, urllib.error, tempfile
from pathlib import Path
MAX_VIDEO_BYTES = 50 * 1024 * 1024

class _RetryingHTTPSConnection(http.client.HTTPSConnection):
    """Retry only TLS/TCP connection setup, before any HTTP request bytes are sent."""
    def connect(self) -> None:
        for attempt in range(3):
            try:
                super().connect()
                return
            except (OSError, ssl.SSLError):
                self.close()
                if attempt == 2:
                    raise
                delay = 1 * (2 ** attempt)
                print(f"Telegram TLS connection setup failed; retrying safely in {delay}s (attempt {attempt + 2}/3).")
                time.sleep(delay)


class _RetryingHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(
            _RetryingHTTPSConnection, req,
            context=self._context, check_hostname=self._check_hostname,
        )


def _open_telegram_request(request, timeout: int):
    # Retries happen in HTTPSConnection.connect(), before the POST/body is sent.
    opener = urllib.request.build_opener(_RetryingHTTPSHandler())
    return opener.open(request, timeout=timeout)


def build_caption(data: dict) -> str:
    parts = [str(data.get("arabic_caption", "")).strip(), " ".join(data.get("hashtags_ar", [])), str(data.get("english_caption", "")).strip(), " ".join(data.get("hashtags_en", [])), "للمراجعة فقط — لم يتم النشر على TikTok. النشر يدوي بعد مراجعتك."]
    caption = "\n\n".join(part for part in parts if part)
    if len(caption) > 1024: raise ValueError(f"Telegram caption exceeds 1024 characters ({len(caption)}).")
    return caption

def _record_confirmed_pending(pending_path: Path | None, candidate_id: str | None, message: dict) -> None:
    if pending_path is None:
        return
    if not candidate_id:
        raise ValueError("--candidate-id is required when --pending is supplied.")
    pending = json.loads(pending_path.read_text(encoding="utf-8"))
    if pending.get("candidate_id") != candidate_id or pending.get("status") != "sending_or_outcome_unknown":
        raise RuntimeError("Pending reservation does not match this Telegram send; refusing to record confirmation.")
    from datetime import datetime, timezone
    pending["status"] = "telegram_confirmed"
    pending["telegram_message_id"] = message["message_id"]
    pending["telegram_confirmed_at_utc"] = datetime.now(timezone.utc).isoformat()
    pending["recovery_note"] = "Telegram API confirmed this message; the next scheduled run can safely reconcile it into delivery history."
    pending_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=pending_path.parent, delete=False) as tmp:
        json.dump(pending, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
        temp_name = tmp.name
    os.replace(temp_name, pending_path)


def send_video(video_path: Path, caption_path: Path, token: str, chat_id: str,
               pending_path: Path | None = None, candidate_id: str | None = None) -> dict:
    if not token.strip() or not chat_id.strip(): raise ValueError("Both TG_BOT_TOKEN and TELEGRAM_CHAT_ID must be configured as GitHub Secrets.")
    if not video_path.is_file() or video_path.stat().st_size == 0: raise FileNotFoundError(f"Review MP4 is missing or empty: {video_path}")
    size = video_path.stat().st_size
    if size > MAX_VIDEO_BYTES: raise ValueError(f"Review MP4 is {size / (1024 * 1024):.1f} MB; Telegram sendVideo limit is 50 MB.")
    caption = build_caption(json.loads(caption_path.read_text(encoding="utf-8")))
    boundary = "----IslamicTikTok" + secrets.token_hex(16)
    chunks = []
    for name, value in [("chat_id", chat_id), ("caption", caption), ("supports_streaming", "true")]:
        chunks.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode("utf-8"))
    chunks.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"video\"; filename=\"{video_path.name}\"\r\nContent-Type: video/mp4\r\n\r\n".encode("utf-8"))
    chunks.extend([video_path.read_bytes(), f"\r\n--{boundary}--\r\n".encode("ascii")])
    body = b"".join(chunks)
    url = f"https://api.telegram.org/bot{token.strip()}/sendVideo"
    request = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with _open_telegram_request(request, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # A 429 is an explicit Telegram rejection and can be retried safely.
        # 5xx and transport failures are ambiguous: Telegram may have accepted
        # the upload before the response was lost. Never resend automatically.
        if exc.code == 429:
            retry_after = exc.headers.get("Retry-After", "5")
            wait = max(1, int(retry_after)) if retry_after.isdigit() else 5
            print(f"Telegram explicitly rate-limited the request; retrying once in {wait}s.")
            time.sleep(wait)
            with _open_telegram_request(request, timeout=180) as response:
                result = json.loads(response.read().decode("utf-8"))
        else:
            raise
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        raise RuntimeError(
            "Telegram send outcome is unknown after a transport failure; "
            "the pending reservation must be reconciled before another send."
        ) from exc
    if result is None:
        raise RuntimeError("Telegram delivery failed after four attempts.")
    if not result.get("ok") or not isinstance(result.get("result"), dict): raise RuntimeError("Telegram API did not confirm delivery.")
    message = result["result"]
    message_id = message.get("message_id")
    if not isinstance(message_id, int) or message_id <= 0:
        raise RuntimeError("Telegram API response did not include a valid message_id; delivery cannot be recorded.")
    _record_confirmed_pending(pending_path, candidate_id, message)
    print(f"Telegram confirmed delivery: message_id={message_id}, size_mb={size / (1024 * 1024):.1f}. TikTok publishing remains manual.")
    return message

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--caption", type=Path, required=True)
    parser.add_argument("--pending", type=Path)
    parser.add_argument("--candidate-id")
    args = parser.parse_args()
    send_video(args.video, args.caption, os.environ.get("TG_BOT_TOKEN", ""),
               os.environ.get("TELEGRAM_CHAT_ID", ""), args.pending, args.candidate_id)

if __name__ == "__main__": main()
