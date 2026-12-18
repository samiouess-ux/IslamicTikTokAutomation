import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "build-quran-audio-inventory.yml"


class TelegramWorkflowSafetyContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = WORKFLOW.read_text(encoding="utf-8")

    def test_reservation_is_committed_before_telegram_send(self):
        reserve = self.text.index("- name: Reserve Telegram delivery attempt before sending")
        send = self.text.index("- name: Send one review-only video to Telegram for manual approval")
        self.assertLess(reserve, send)
        reserve_block = self.text[reserve:send]
        self.assertIn("quran_delivery_attempt.py reserve", reserve_block)
        self.assertIn("git add data/quran_delivery_pending.json", reserve_block)
        self.assertIn('git fetch origin "$GITHUB_REF_NAME"', reserve_block)
        self.assertIn('git -c rebase.autoStash=true rebase "origin/$GITHUB_REF_NAME"', reserve_block)
        self.assertIn('git push origin "HEAD:refs/heads/$GITHUB_REF_NAME"', reserve_block)
        self.assertNotIn("refs/heads/feature/telegram-review-notifications", reserve_block)


    def test_telegram_file_size_preflight_runs_before_reservation(self):
        preflight = self.text.index("- name: Preflight Telegram file size before reserving a delivery attempt")
        reserve = self.text.index("- name: Reserve Telegram delivery attempt before sending")
        send = self.text.index("- name: Send one review-only video to Telegram for manual approval")
        self.assertLess(preflight, reserve)
        self.assertLess(reserve, send)
        preflight_block = self.text[preflight:reserve]
        self.assertIn("50 * 1024 * 1024", preflight_block)
        self.assertIn("No delivery reservation was created", preflight_block)

    def test_confirmed_delivery_finalizes_history_after_sender_success(self):
        send = self.text.index("- name: Send one review-only video to Telegram for manual approval")
        finalize = self.text.index("- name: Record Telegram-confirmed Quran delivery history")
        sync = self.text.index("- name: Sync confirmed Quran delivery history to active branch")
        self.assertLess(send, finalize)
        self.assertLess(finalize, sync)
        finalize_block = self.text[finalize:sync]
        sync_block = self.text[sync:self.text.index("- name: Notify Telegram", sync)]
        self.assertIn('git fetch origin "$GITHUB_REF_NAME"', sync_block)
        self.assertIn('git push origin "HEAD:refs/heads/$GITHUB_REF_NAME"', sync_block)
        self.assertIn("quran_delivery_attempt.py", finalize_block)
        self.assertIn("finalize", finalize_block)
        self.assertIn("git add -A data/quran_delivery_history.json data/quran_delivery_pending.json data/quran_social_history.json", finalize_block)
        self.assertIn("quran_social_history.py", finalize_block)
        self.assertIn("steps.telegram_send.outcome == 'success'", self.text[finalize:sync])
        self.assertIn("load_history(Path(\"data/quran_social_history.json\"))", self.text[send:finalize])

    def test_unresolved_reservation_guard_runs_before_automatic_send(self):
        guard = self.text.index("- name: Block automatic sends when a previous Telegram outcome is unresolved")
        setup = self.text.index("- uses: actions/setup-python@v5")
        send = self.text.index("- name: Send one review-only video to Telegram for manual approval")
        self.assertLess(guard, setup)
        self.assertLess(guard, send)
        guard_block = self.text[guard:setup]
        self.assertIn("quran_delivery_attempt.py guard", guard_block)
        self.assertIn("data/quran_delivery_pending.json", guard_block)


    def test_test_now_dispatch_is_explicit_and_defaults_to_production_safe_false(self):
        dispatch = self.text[self.text.index("  workflow_dispatch:"):self.text.index("\npermissions:")]
        self.assertIn("test_only:", dispatch)
        self.assertIn("default: false", dispatch)
        self.assertIn("type: boolean", dispatch)

    def test_test_now_skips_production_reservation_and_history(self):
        guard = self.text[self.text.index("- name: Block automatic sends"):self.text.index("- uses: actions/setup-python")]
        reserve = self.text[self.text.index("- name: Reserve Telegram delivery"):self.text.index("- name: Send one review-only video")]
        finalize = self.text[self.text.index("- name: Record Telegram-confirmed"):self.text.index("- name: Sync confirmed")]
        sync = self.text[self.text.index("- name: Sync confirmed"):self.text.index("- name: Notify Telegram")]
        for block in (guard, reserve, finalize, sync):
            self.assertIn("inputs.test_only != true", block)

    def test_test_now_never_sends_and_manual_send_requires_both_approvals(self):
        send = self.text[self.text.index("- name: Send one review-only video"):self.text.index("- name: Record Telegram-confirmed")]
        self.assertIn("src/send_telegram.py", send)
        self.assertIn("github.event_name == 'workflow_dispatch'", send)
        self.assertIn("inputs.test_only != true", send)
        self.assertIn("inputs.send_to_telegram == true", send)
        self.assertIn("auto_publish", send)

    def test_telegram_send_is_review_only_and_never_tiktok_publish(self):
        send = self.text.index("- name: Send one review-only video to Telegram for manual approval")
        finalize = self.text.index("- name: Record Telegram-confirmed Quran delivery history")
        send_block = self.text[send:finalize]
        self.assertIn("src/send_telegram.py", send_block)
        self.assertIn("auto_publish", send_block)
        self.assertIn("TikTok publishing remains manual", send_block)


    def test_manual_telegram_send_requires_explicit_approval_and_not_test_mode(self):
        dispatch = self.text[self.text.index("  workflow_dispatch:"):self.text.index("\npermissions:")]
        self.assertIn("send_to_telegram:", dispatch)
        self.assertIn("default: false", dispatch)
        send = self.text[self.text.index("- name: Send one review-only video to Telegram"):self.text.index("- name: Record Telegram-confirmed")]
        self.assertIn("inputs.test_only != true", send)
        self.assertIn("inputs.send_to_telegram == true", send)

    def test_test_now_description_promises_no_telegram_delivery(self):
        dispatch = self.text[self.text.index("  workflow_dispatch:"):self.text.index("\npermissions:")]
        self.assertIn("TEST NOW: render a review-only preview; never send Telegram", dispatch)


    def test_failed_send_persists_only_verified_same_run_pending_record_without_masking_failure(self):
        send = self.text.index("- name: Send one review-only video to Telegram for manual approval")
        recovery = self.text.index("- name: Persist verified not-sent Telegram recovery after send failure")
        notify = self.text.index("- name: Notify Telegram if video preparation or delivery fails")
        block = self.text[recovery:notify]
        self.assertLess(send, recovery)
        self.assertLess(recovery, notify)
        self.assertIn("if: failure() && steps.telegram_send.outcome == 'failure'", block)
        self.assertIn('pending.get("status") != "not_sent_confirmed"', block)
        self.assertIn('pending.get("reservation_run_id")', block)
        self.assertIn('pending.get("failure_evidence_run_id")', block)
        self.assertIn("reservation_run_id == run_id", block)
        self.assertIn("evidence_run_id == run_id", block)
        self.assertIn("pending.get(\"http_status_code\") in {400, 401, 403, 429}", block)
        self.assertIn('"tls_handshake_before_http_request"', block)
        self.assertIn('"handler_initialization_before_http_request"', block)
        self.assertIn('git add -- data/quran_delivery_pending.json', block)
        self.assertIn('git diff --cached --name-only', block)
        self.assertIn('[skip ci]', block)
        self.assertIn('git pull --rebase origin "$GITHUB_REF_NAME"', block)
        self.assertEqual(block.count('git push origin "HEAD:refs/heads/$GITHUB_REF_NAME"'), 2)
        self.assertNotIn("--force", block)
        self.assertNotIn("continue-on-error", block)
        self.assertIn("if: failure() && steps.telegram_send.outcome != 'success'", self.text[notify:])


if __name__ == "__main__":
    unittest.main()
