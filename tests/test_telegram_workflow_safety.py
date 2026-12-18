import json
import subprocess
import sys
import tempfile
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


    def test_failed_send_recovery_step_uses_fail_closed_script_and_safe_push(self):
        send = self.text.index("- name: Send one review-only video to Telegram for manual approval")
        recovery = self.text.index("- name: Persist verified not-sent Telegram recovery after send failure")
        notify = self.text.index("- name: Notify Telegram if video preparation or delivery fails")
        block = self.text[recovery:notify]
        send_block = self.text[send:recovery]
        self.assertIn("id: telegram_send", send_block)
        self.assertLess(send, recovery)
        self.assertLess(recovery, notify)
        self.assertIn("if: failure() && steps.telegram_send.outcome == 'failure'", block)
        self.assertIn("rc=0", block)
        self.assertIn("|| rc=$?", block)
        self.assertIn('if [ "$rc" -ne 0 ]; then', block)
        self.assertIn("exit 0", block)
        self.assertIn("src/verify_not_sent_recovery.py", block)
        self.assertIn("git add -- data/quran_delivery_pending.json", block)
        self.assertIn("[skip ci]", block)
        self.assertIn('git pull --rebase --autostash origin "$GITHUB_REF_NAME"', block)
        self.assertEqual(block.count('git push origin "HEAD:refs/heads/$GITHUB_REF_NAME"'), 2)
        self.assertNotIn("--force", block)
        self.assertNotIn("continue-on-error", block)
        self.assertIn("if: failure() && steps.telegram_send.outcome != 'success'", self.text[notify:])
        permissions = self.text[self.text.index("permissions:"):self.text.index("jobs:")]
        self.assertIn("contents: write", permissions)

    def _run_recovery_verifier(self, record, run_id=7654321):
        with tempfile.TemporaryDirectory() as directory:
            pending = Path(directory) / "quran_delivery_pending.json"
            pending.write_text(json.dumps(record), encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(ROOT / "src" / "verify_not_sent_recovery.py"),
                 "--pending", str(pending), "--run-id", str(run_id)],
                capture_output=True, text=True, check=False,
            )

    def test_recovery_verifier_rejects_unreadable_or_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            for filename, content in (("missing.json", None), ("invalid.json", "{broken")):
                pending = Path(directory) / filename
                if content is not None:
                    pending.write_text(content, encoding="utf-8")
                result = subprocess.run(
                    [sys.executable, str(ROOT / "src" / "verify_not_sent_recovery.py"),
                     "--pending", str(pending), "--run-id", "7654321"],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 2)

    def _valid_not_sent_record(self):
        return {
            "status": "not_sent_confirmed",
            "reservation_run_id": 7654321,
            "failure_evidence_run_id": 7654321,
            "http_status_code": 400,
            "http_request_sent": True,
            "transport_phase": "telegram_http_response",
        }

    def test_recovery_verifier_accepts_valid_proof_and_same_run(self):
        result = self._run_recovery_verifier(self._valid_not_sent_record())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_recovery_verifier_rejects_missing_proof(self):
        record = self._valid_not_sent_record()
        record.pop("http_status_code")
        record["transport_phase"] = "unknown"
        self.assertEqual(self._run_recovery_verifier(record).returncode, 2)

    def test_recovery_verifier_rejects_different_run_id(self):
        record = self._valid_not_sent_record()
        record["failure_evidence_run_id"] = 7654322
        self.assertEqual(self._run_recovery_verifier(record).returncode, 2)

    def test_recovery_verifier_rejects_uncertain_status(self):
        record = self._valid_not_sent_record()
        record["status"] = "sending_or_outcome_unknown"
        self.assertEqual(self._run_recovery_verifier(record).returncode, 2)

    def test_recovery_verifier_rejects_http_404(self):
        record = self._valid_not_sent_record()
        record["http_status_code"] = 404
        self.assertEqual(self._run_recovery_verifier(record).returncode, 2)

    def test_recovery_verifier_rejects_permanent_uncertain_marker(self):
        record = self._valid_not_sent_record()
        record["outcome_uncertain"] = True
        self.assertEqual(self._run_recovery_verifier(record).returncode, 2)

    def test_recovery_shell_does_not_call_git_when_verifier_returns_nonzero(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            log = root / "git-calls.log"
            fake_python = bin_dir / "python"
            fake_python.write_text(
                '#!/bin/sh\ncase "$1" in *verify_not_sent_recovery.py) exit 2;; esac\nexit 99\n',
                encoding="utf-8",
            )
            fake_git = bin_dir / "git"
            fake_git.write_text(
                '#!/bin/sh\necho "$*" >> "$GIT_CALL_LOG"\nexit 0\n',
                encoding="utf-8",
            )
            fake_python.chmod(0o755)
            fake_git.chmod(0o755)
            start = self.text.index("- name: Persist verified not-sent Telegram recovery after send failure")
            end = self.text.index("- name: Notify Telegram if video preparation or delivery fails", start)
            block = self.text[start:end]
            run_lines = block.split("        run: |\n", 1)[1].splitlines()
            shell_script = "\n".join(line[10:] if line.startswith("          ") else line for line in run_lines)
            env = dict(os.environ)
            env.update({"PATH": str(bin_dir) + ":" + env.get("PATH", ""),
                        "GIT_CALL_LOG": str(log), "GITHUB_RUN_ID": "7654321",
                        "GITHUB_REF_NAME": "test-branch"})
            result = subprocess.run(["bash", "-e", "-c", shell_script], env=env,
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(log.exists() and log.read_text(encoding="utf-8").strip())


if __name__ == "__main__":
    unittest.main()
