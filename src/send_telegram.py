"""Send a rendered review MP4 to Telegram; never publish to TikTok."""
from __future__ import annotations
import argparse, http.client, json, os, secrets, ssl, time, urllib.request, urllib.error, tempfile
from pathlib import Path
MAX_VIDEO_BYTES = 50 * 1024 * 1024

class TelegramPreRequestError(OSError):
    """Connection setup failed before any HTTP request bytes could be sent."""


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
                    raise TelegramPreRequestError(
                        "HTTPS connection setup failed before the HTTP request was sent."
                    ) from None
                delay = 1 * (2 ** attempt)
                print(f"Telegram TLS connection setup failed; retrying safely in {delay}s (attempt {attempt + 2}/3).")
                time.sleep(delay)


class _RetryingHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(
            _RetryingHTTPSConnection, req,
            context=self._context,
        )


def _open_telegram_request(request, timeout: int):
    # Retries happen in HTTPSConnection.connect(), before the POST/body is sent.
    try:
        opener = urllib.request.build_opener(_RetryingHTTPSHandler())
    except Exception as exc:
        raise TelegramPreRequestError(
            "HTTPS handler initialization failed before the HTTP request was sent."
        ) from exc
    return opener.open(request, timeout=timeout)


def build_caption(data: dict) -> str:
    parts = [str(data.get("arabic_caption", "")).strip(), " ".join(data.get("hashtags_ar", [])), str(data.get("english_caption", "")).strip(), " ".join(data.get("hashtags_en", []))]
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


def _mark_outcome_uncertain(pending_path: Path | None, candidate_id: str | None, reason: str) -> None:
    """Persist a permanent ambiguity marker; later rejections cannot release this reservation."""
    if pending_path is None:
        return
    if not candidate_id:
        raise RuntimeError("Cannot record uncertain Telegram outcome without --candidate-id.")
    pending = json.loads(pending_path.read_text(encoding="utf-8"))
    if pending.get("candidate_id") != candidate_id or pending.get("status") != "sending_or_outcome_unknown":
        raise RuntimeError("Pending reservation does not match this uncertain Telegram send.")
    pending["outcome_uncertain"] = True
    pending["outcome_uncertain_reason"] = reason
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=pending_path.parent, delete=False) as tmp:
        json.dump(pending, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
        temp_name = tmp.name
    os.replace(temp_name, pending_path)


def _mark_not_sent(pending_path: Path | None, candidate_id: str | None, phase: str, http_status_code: int | None = None) -> None:
    if pending_path is None:
        return
    if not candidate_id:
        raise RuntimeError("Cannot safely release Telegram reservation without --candidate-id.")
    run_id = os.environ.get("GITHUB_RUN_ID", "").strip()
    if not run_id.isdigit() or int(run_id) <= 0:
        raise RuntimeError("Cannot safely release Telegram reservation without a valid GitHub run ID.")
    from quran_delivery_attempt import mark_not_sent_confirmed
    mark_not_sent_confirmed(pending_path, candidate_id, phase, int(run_id), http_status_code=http_status_code)


def _raise_explicit_rejection(exc: urllib.error.HTTPError, pending_path: Path | None,
                              candidate_id: str | None) -> None:
    if exc.code in {400, 401, 403, 429}:
        _mark_not_sent(pending_path, candidate_id, "telegram_explicit_rejection_before_delivery", http_status_code=exc.code)
        raise RuntimeError(
            f"Telegram explicitly rejected the video request (HTTP {exc.code}); "
            "the reservation is marked safe to release and no verses were recorded."
        ) from exc
    raise exc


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
        # A 429 is an explicit rejection, so one bounded retry is safe.
        if exc.code == 429:
            retry_after = exc.headers.get("Retry-After", "5")
            wait = max(1, int(retry_after)) if retry_after.isdigit() else 5
            print(f"Telegram explicitly rate-limited the request; retrying once in {wait}s.")
            time.sleep(wait)
            try:
                with _open_telegram_request(request, timeout=180) as response:
                    result = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as retry_exc:
                if retry_exc.code not in {400, 401, 403, 429}:
                    _mark_outcome_uncertain(pending_path, candidate_id, f"telegram_http_{retry_exc.code}")
                _raise_explicit_rejection(retry_exc, pending_path, candidate_id)
            except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as retry_exc:
                _mark_outcome_uncertain(pending_path, candidate_id, "transport_failure_after_429")
                raise RuntimeError("Telegram send outcome is unknown after a transport failure; manual reconciliation is required.") from retry_exc
            except (json.JSONDecodeError, UnicodeError) as retry_exc:
                _mark_outcome_uncertain(pending_path, candidate_id, "unreadable_response_after_429")
                raise RuntimeError("Telegram response was unreadable; manual reconciliation is required.") from retry_exc
        else:
            if exc.code not in {400, 401, 403, 429}:
                _mark_outcome_uncertain(pending_path, candidate_id, f"telegram_http_{exc.code}")
            _raise_explicit_rejection(exc, pending_path, candidate_id)
    except (json.JSONDecodeError, UnicodeError) as exc:
        _mark_outcome_uncertain(pending_path, candidate_id, "unreadable_telegram_response")
        raise RuntimeError("Telegram response was unreadable; manual reconciliation is required.") from exc
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, TelegramPreRequestError):
            _mark_not_sent(pending_path, candidate_id, "tls_handshake_before_http_request")
            raise RuntimeError(
                "Telegram connection setup failed before the HTTP request was sent; "
                "the reservation is marked safe to release."
            ) from exc
        _mark_outcome_uncertain(pending_path, candidate_id, "transport_failure")
        raise RuntimeError(
            "Telegram send outcome is unknown after a transport failure; "
            "the pending reservation must be reconciled before another send."
        ) from exc
    except (TimeoutError, ConnectionError, http.client.HTTPException) as exc:
        _mark_outcome_uncertain(pending_path, candidate_id, "transport_failure")
        raise RuntimeError(
            "Telegram send outcome is unknown after a transport failure; "
            "the pending reservation must be reconciled before another send."
        ) from exc
    if result is None:
        _mark_outcome_uncertain(pending_path, candidate_id, "missing_response")
        raise RuntimeError("Telegram delivery failed after four attempts.")
    if not isinstance(result, dict):
        _mark_outcome_uncertain(pending_path, candidate_id, "unreadable_response_shape")
        raise RuntimeError("Telegram response had an invalid JSON structure; manual reconciliation is required.")
    if not result.get("ok") or not isinstance(result.get("result"), dict):
        _mark_outcome_uncertain(pending_path, candidate_id, "unconfirmed_api_response")
        raise RuntimeError("Telegram API did not confirm delivery.")
    message = result["result"]
    message_id = message.get("message_id")
    if not isinstance(message_id, int) or message_id <= 0:
        _mark_outcome_uncertain(pending_path, candidate_id, "missing_message_id")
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
