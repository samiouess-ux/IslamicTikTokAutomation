"""Unit tests for Telegram review delivery safeguards."""
import json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "src"))
from send_telegram import MAX_VIDEO_BYTES, _RetryingHTTPSConnection, build_caption, send_video
class TelegramDeliveryTests(unittest.TestCase):
    def test_caption_is_bilingual_without_review_notice(self):
        caption = build_caption({"arabic_caption":"سورة الإخلاص","english_caption":"Surah Al-Ikhlas","hashtags_ar":["#القرآن"],"hashtags_en":["#Quran"]})
        self.assertIn("سورة الإخلاص", caption); self.assertIn("Surah Al-Ikhlas", caption)
        self.assertNotIn("لم يتم النشر على TikTok", caption)
    def test_caption_over_limit_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "1024"): build_caption({"english_caption":"x" * 1100})
    def test_missing_credentials_fail_before_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; video.write_bytes(b"mp4"); caption.write_text("{}",encoding="utf-8")
            with patch("send_telegram._open_telegram_request") as call:
                with self.assertRaisesRegex(ValueError,"GitHub Secrets"): send_video(video,caption,"","chat")
                call.assert_not_called()
    def test_successful_api_response_confirms_delivery_without_review_notice(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"arabic_caption":"مراجعة","english_caption":"Review"}),encoding="utf-8")
            class Response:
                def __enter__(self): return self
                def __exit__(self,*args): return False
                def read(self): return b'{"ok":true,"result":{"message_id":123}}'
            with patch("send_telegram._open_telegram_request", return_value=Response()) as call:
                message=send_video(video,caption,"token","chat-id")
            self.assertEqual(message["message_id"],123)
            request=call.call_args.args[0]
            self.assertIn("sendVideo",request.full_url)
            self.assertIn(b"FAKE-MP4-BYTES",request.data)
            self.assertNotIn("لم يتم النشر على TikTok".encode(),request.data)
    def test_success_without_message_id_is_not_confirmed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            class Response:
                def __enter__(self): return self
                def __exit__(self,*args): return False
                def read(self): return b'{"ok":true,"result":{"video":{"file_id":"x"}}}'
            with patch("send_telegram._open_telegram_request", return_value=Response()):
                with self.assertRaisesRegex(RuntimeError,"message_id"):
                    send_video(video,caption,"token","chat-id")
    def test_success_persists_telegram_confirmation_to_pending_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; pending=p/"pending.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            pending.write_text(json.dumps({"candidate_id":"candidate-1","status":"sending_or_outcome_unknown","reservation_run_id":12345,"ayah_references":["89:1"]}),encoding="utf-8")
            class Response:
                def __enter__(self): return self
                def __exit__(self,*args): return False
                def read(self): return b'{"ok":true,"result":{"message_id":456}}'
            with patch("send_telegram._open_telegram_request", return_value=Response()):
                send_video(video,caption,"token","chat-id",pending,"candidate-1")
            saved=json.loads(pending.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"],"telegram_confirmed")
            self.assertEqual(saved["telegram_message_id"],456)
            self.assertIn("telegram_confirmed_at_utc",saved)

    def test_explicit_http_400_marks_reservation_safe_to_release(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; pending=p/"pending.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            pending.write_text(json.dumps({"candidate_id":"candidate-1","status":"sending_or_outcome_unknown","reservation_run_id":12345,"ayah_references":["89:1"]}),encoding="utf-8")
            error=urllib.error.HTTPError("https://api.telegram.org",400,"bad request",{},None)
            with patch.dict("os.environ",{"GITHUB_RUN_ID":"12345"}):
                with patch("send_telegram._open_telegram_request",side_effect=error):
                    with self.assertRaisesRegex(RuntimeError,"explicitly rejected"):
                        send_video(video,caption,"token","chat",pending,"candidate-1")
            saved=json.loads(pending.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"],"not_sent_confirmed")
            self.assertFalse(saved["http_request_sent"])
            self.assertEqual(saved["transport_phase"],"telegram_explicit_rejection_before_delivery")

    def test_ambiguous_http_500_keeps_reservation_unresolved(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; pending=p/"pending.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            pending.write_text(json.dumps({"candidate_id":"candidate-1","status":"sending_or_outcome_unknown","ayah_references":["89:1"]}),encoding="utf-8")
            error=urllib.error.HTTPError("https://api.telegram.org",500,"server error",{},None)
            with patch("send_telegram._open_telegram_request",side_effect=error):
                with self.assertRaises(urllib.error.HTTPError):
                    send_video(video,caption,"token","chat",pending,"candidate-1")
            saved=json.loads(pending.read_text())
            self.assertEqual(saved["status"],"sending_or_outcome_unknown")
            self.assertIs(saved["outcome_uncertain"],True)

    def test_unreadable_telegram_response_marks_permanent_uncertainty(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return b"not-json"
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; pending=p/"pending.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            pending.write_text(json.dumps({"candidate_id":"candidate-1","status":"sending_or_outcome_unknown","ayah_references":["89:1"]}),encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError,"unreadable"):
                with patch("send_telegram._open_telegram_request",return_value=Response()):
                    send_video(video,caption,"token","chat",pending,"candidate-1")
            saved=json.loads(pending.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"],"sending_or_outcome_unknown")
            self.assertIs(saved["outcome_uncertain"],True)

    def test_ok_true_without_message_id_marks_permanent_uncertainty(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return b'{"ok":true,"result":{}}'
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; pending=p/"pending.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            pending.write_text(json.dumps({"candidate_id":"candidate-1","status":"sending_or_outcome_unknown","ayah_references":["89:1"]}),encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError,"message_id"):
                with patch("send_telegram._open_telegram_request",return_value=Response()):
                    send_video(video,caption,"token","chat",pending,"candidate-1")
            saved=json.loads(pending.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"],"sending_or_outcome_unknown")
            self.assertIs(saved["outcome_uncertain"],True)

    def test_pre_request_tls_failure_marks_reservation_releasable(self):
        import urllib.error
        from send_telegram import TelegramPreRequestError
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; pending=p/"pending.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            pending.write_text(json.dumps({"candidate_id":"candidate-1","status":"sending_or_outcome_unknown","reservation_run_id":12345,"ayah_references":["89:1"]}),encoding="utf-8")
            error=urllib.error.URLError(TelegramPreRequestError("TLS setup failed"))
            with patch.dict("os.environ",{"GITHUB_RUN_ID":"12345"}):
                with patch("send_telegram._open_telegram_request",side_effect=error):
                    with self.assertRaisesRegex(RuntimeError,"before the HTTP request"):
                        send_video(video,caption,"token","chat",pending,"candidate-1")
            saved=json.loads(pending.read_text())
            self.assertEqual(saved["status"],"not_sent_confirmed")
            self.assertFalse(saved["http_request_sent"])



    def test_http_401_403_and_429_are_the_only_other_confirmed_rejections(self):
        import urllib.error
        for code in (401, 403, 429):
            with self.subTest(http_code=code), tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; pending=p/"pending.json"
                video.write_bytes(b"FAKE-MP4-BYTES")
                caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
                pending.write_text(json.dumps({"candidate_id":"candidate-1","status":"sending_or_outcome_unknown","reservation_run_id":12345,"ayah_references":["89:1"]}),encoding="utf-8")
                error=urllib.error.HTTPError("https://api.telegram.org",code,"rejected",{"Retry-After":"1"},None)
                failures=[error,error] if code == 429 else [error]
                with patch.dict("os.environ",{"GITHUB_RUN_ID":"12345"}):
                    with patch("send_telegram.time.sleep"):
                        with patch("send_telegram._open_telegram_request",side_effect=failures):
                            with self.assertRaisesRegex(RuntimeError,"explicitly rejected"):
                                send_video(video,caption,"token","chat",pending,"candidate-1")
                saved=json.loads(pending.read_text(encoding="utf-8"))
                self.assertEqual(saved["status"],"not_sent_confirmed")
                self.assertEqual(saved["http_status_code"],code)

    def test_http_429_then_timeout_keeps_run_uncertain_and_reservation_blocked(self):
        import urllib.error
        from quran_delivery_attempt import guard_no_pending
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; pending=p/"pending.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            pending.write_text(json.dumps({"candidate_id":"candidate-1","status":"sending_or_outcome_unknown","reservation_run_id":12345,"ayah_references":["89:1"]}),encoding="utf-8")
            rate_limited=urllib.error.HTTPError("https://api.telegram.org",429,"rate limited",{"Retry-After":"1"},None)
            with patch("send_telegram._open_telegram_request",side_effect=[rate_limited,urllib.error.URLError("timeout")]) as call:
                with self.assertRaisesRegex(RuntimeError,"manual reconciliation"):
                    send_video(video,caption,"token","chat",pending,"candidate-1")
            self.assertEqual(call.call_count,2)
            saved=json.loads(pending.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"],"sending_or_outcome_unknown")
            self.assertIs(saved["outcome_uncertain"],True)
            with self.assertRaisesRegex(RuntimeError,"Unresolved Telegram"):
                guard_no_pending(pending)

    def test_timeout_then_429_in_same_run_keeps_permanent_uncertainty(self):
        import urllib.error
        from quran_delivery_attempt import guard_no_pending
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; pending=p/"pending.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            pending.write_text(json.dumps({"candidate_id":"candidate-1","status":"sending_or_outcome_unknown","reservation_run_id":12345,"ayah_references":["89:1"]}),encoding="utf-8")
            with patch.dict("os.environ",{"GITHUB_RUN_ID":"12345"}):
                with patch("send_telegram._open_telegram_request",side_effect=urllib.error.URLError("timeout")):
                    with self.assertRaisesRegex(RuntimeError,"outcome is unknown"):
                        send_video(video,caption,"token","chat",pending,"candidate-1")
                rate_limited=urllib.error.HTTPError("https://api.telegram.org",429,"rate limited",{"Retry-After":"1"},None)
                with patch("send_telegram.time.sleep"):
                    with patch("send_telegram._open_telegram_request",side_effect=[rate_limited,rate_limited]):
                        with self.assertRaisesRegex(RuntimeError,"previously uncertain"):
                            send_video(video,caption,"token","chat",pending,"candidate-1")
            saved=json.loads(pending.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"],"sending_or_outcome_unknown")
            self.assertIs(saved["outcome_uncertain"],True)
            with self.assertRaisesRegex(RuntimeError,"Unresolved Telegram"):
                guard_no_pending(pending)

    def test_http_404_is_not_a_confirmed_rejection(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"; pending=p/"pending.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            pending.write_text(json.dumps({"candidate_id":"candidate-1","status":"sending_or_outcome_unknown","reservation_run_id":12345,"ayah_references":["89:1"]}),encoding="utf-8")
            error=urllib.error.HTTPError("https://api.telegram.org",404,"not found",{},None)
            with patch("send_telegram._open_telegram_request",side_effect=error):
                with self.assertRaises(urllib.error.HTTPError):
                    send_video(video,caption,"token","chat",pending,"candidate-1")
            saved=json.loads(pending.read_text(encoding="utf-8"))
            self.assertEqual(saved["status"],"sending_or_outcome_unknown")
            self.assertIs(saved["outcome_uncertain"],True)

    def test_over_50mb_fails_before_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"
            with video.open("wb") as f: f.truncate(MAX_VIDEO_BYTES+1)
            caption.write_text(json.dumps({}),encoding="utf-8")
            with patch("send_telegram._open_telegram_request") as call:
                with self.assertRaisesRegex(ValueError,"50 MB"): send_video(video,caption,"token","chat")
                call.assert_not_called()

    def test_network_failure_is_not_retried_because_send_outcome_is_ambiguous(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            with patch("send_telegram._open_telegram_request", side_effect=urllib.error.URLError("timeout")) as call:
                with self.assertRaisesRegex(RuntimeError, "outcome is unknown"):
                    send_video(video,caption,"token","chat-id")
                self.assertEqual(call.call_count, 1)

    def test_server_error_is_not_retried_automatically(self):
        import urllib.error
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); video=p/"review.mp4"; caption=p/"caption.json"
            video.write_bytes(b"FAKE-MP4-BYTES")
            caption.write_text(json.dumps({"english_caption":"Review"}),encoding="utf-8")
            error = urllib.error.HTTPError("https://api.telegram.org", 500, "server error", {}, None)
            with patch("send_telegram._open_telegram_request", side_effect=error) as call:
                with self.assertRaises(urllib.error.HTTPError):
                    send_video(video,caption,"token","chat-id")
                self.assertEqual(call.call_count, 1)


    def test_tls_connection_reset_retries_before_request_is_sent(self):
        with patch("http.client.HTTPSConnection.connect", side_effect=[ConnectionResetError("TLS handshake reset"), None]) as connect:
            with patch("send_telegram.time.sleep") as sleep:
                _RetryingHTTPSConnection("api.telegram.org").connect()
        self.assertEqual(connect.call_count, 2)
        sleep.assert_called_once_with(1)

    def test_tls_connection_setup_stops_after_three_safe_attempts(self):
        with patch("http.client.HTTPSConnection.connect", side_effect=ConnectionResetError("TLS handshake reset")) as connect:
            with patch("send_telegram.time.sleep"):
                with self.assertRaisesRegex(OSError, "before the HTTP request"):
                    _RetryingHTTPSConnection("api.telegram.org").connect()
        self.assertEqual(connect.call_count, 3)

if __name__ == "__main__": unittest.main()
