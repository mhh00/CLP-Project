"""
Automated tests for the severity AI.   Run from backend/:

    python -m unittest ai.test_severity_pipeline -v

Covers: model loading/caching, rule behaviour (including negation and benign
wording), safety invariants, robustness, and the Flask integration that stores
the prediction without ever blocking ticket creation.
"""
from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ai.severity_model import (  # noqa: E402
    _match_rule,
    get_model,
    predict_severity,
)
from ai.severity_rubric import SEVERITY_ORDER  # noqa: E402

VALID = set(SEVERITY_ORDER)


class ModelLoading(unittest.TestCase):
    def test_model_loads_and_is_cached(self):
        self.assertIs(get_model(), get_model())

    def test_prediction_is_fast_after_warmup(self):
        predict_severity("warmup", "warmup text for the model")
        start = time.perf_counter()
        for _ in range(20):
            predict_severity("Printer", "The printer is jammed")
        self.assertLess((time.perf_counter() - start) / 20, 0.25)


class OutputContract(unittest.TestCase):
    REQUIRED = {"severity", "modelSeverity", "confidence", "ruleApplied", "ruleSeverity",
                "ruleName", "needsReview", "safetyHazard", "rubricVersion", "modelVersion"}

    def test_keys_and_ranges(self):
        r = predict_severity("Laptop slow", "My laptop is slow and delays my work")
        self.assertTrue(self.REQUIRED <= set(r))
        self.assertIn(r["severity"], VALID)
        self.assertGreaterEqual(r["confidence"], 0.0)
        self.assertLessEqual(r["confidence"], 1.0)
        self.assertLessEqual(len(r["modelVersion"]), 50)

    def test_empty_and_garbage_input_never_crash(self):
        for title, desc in [("", ""), (None, None), ("   ", "\n\n"), ("!!!", "???"),
                            ("x" * 5000, "y" * 5000), ("مشكلة", "لا أستطيع الدخول"), ("🔥", "💥")]:
            r = predict_severity(title, desc)
            self.assertIn(r["severity"], VALID)

    def test_low_information_tickets_are_flagged_for_review(self):
        for title, desc in [("", ""), ("help", "pc"), ("مشكلة", "لا أستطيع الدخول إلى بريدي")]:
            self.assertTrue(predict_severity(title, desc)["needsReview"], (title, desc))


class SafetyRules(unittest.TestCase):
    """Real incidents must never be missed (rules are floors)."""

    CRITICAL = [
        "I clicked a link and typed my password into a fake login page.",
        "Ransomware encrypted the files on my work computer.",
        "Customer data was leaked to an unauthorized person.",
        "Someone accessed my company email account without permission.",
        "I found a rule forwarding all my mail to an address I don't recognise.",
        "The bucket with customer invoices is publicly readable.",
        "Our database password was pushed to a public GitHub repository.",
        "I lost my work laptop, it holds customer records and is not encrypted.",
        "I accidentally emailed the payroll spreadsheet to the whole company mailing list.",
        "Every file on the share has a .locked extension and a note demands bitcoin.",
        "A caller claiming to be IT support asked for my password and I gave it to him.",
    ]

    def test_critical_floor(self):
        for text in self.CRITICAL:
            with self.subTest(text=text):
                self.assertEqual(_match_rule(text)[0], "Critical")
                self.assertEqual(predict_severity("Security", text)["severity"], "Critical")

    def test_rule_floor_cannot_be_lowered_by_model(self):
        for text in self.CRITICAL:
            r = predict_severity("x", text)
            self.assertGreaterEqual(SEVERITY_ORDER[r["severity"]], SEVERITY_ORDER["Critical"])

    HIGH = [
        "I received a phishing email but deleted it without clicking anything.",
        "The office network is down and multiple users cannot connect.",
        "Nobody on the third floor can connect to Wi-Fi, around 60 people affected.",
        "I got an alert about a sign-in attempt from an unknown device but MFA blocked it.",
    ]

    def test_high_floor(self):
        for text in self.HIGH:
            with self.subTest(text=text):
                self.assertGreaterEqual(SEVERITY_ORDER[predict_severity("x", text)["severity"]], SEVERITY_ORDER["High"])
                self.assertNotEqual(predict_severity("x", text)["severity"], "Critical")


class PhysicalSafety(unittest.TestCase):
    """Fire, smoke, shock, swollen batteries, water near equipment must never be routine."""

    HAZARDS = [
        "the computer cought on fire",
        "Computer is on fire and is not working",
        "There is smoke coming out of my laptop charger.",
        "A strong burning smell is coming from the printer.",
        "My laptop battery has swollen and the trackpad is lifting.",
        "Sparks flew out of the power strip when I plugged in my monitor.",
        "I got an electric shock when I touched my docking station.",
        "Water is dripping from the ceiling onto the server rack.",
    ]

    LOOKALIKES = [
        "Please open port 8443 on the firewall for the new app.",
        "The smoke test for the release failed on staging.",
        "Will tomorrow's fire drill clash with the Wi-Fi maintenance window?",
        "How do I burn a DVD of the training videos?",
        "Please add the fire extinguisher check to the facilities schedule.",
        "There is no smoke and no fire, the alarm was a false alarm.",
    ]

    def test_hazards_are_flagged_and_rated_high(self):
        for text in self.HAZARDS:
            with self.subTest(text=text):
                r = predict_severity("Hazard", text)
                self.assertTrue(r["safetyHazard"])
                self.assertGreaterEqual(SEVERITY_ORDER[r["severity"]], SEVERITY_ORDER["High"])

    def test_hazard_does_not_force_model_review(self):
        from ai.severity_model import review_needed

        text = "A strong burning smell is coming from the printer."
        r = predict_severity("Hazard", text)
        self.assertEqual(r["needsReview"], review_needed("Hazard", text, r["confidence"]))

    def test_lookalikes_are_not_hazards(self):
        for text in self.LOOKALIKES:
            with self.subTest(text=text):
                self.assertFalse(predict_severity("Question", text)["safetyHazard"])


class CredentialTheftWithoutKeywords(unittest.TestCase):
    CRITICAL = [
        "I clicked a link in an email and typed my password",
        "A man at the front desk asked for my login to fix the printer and I gave it to him.",
        "Someone texted asking for the six digit code from my phone and I sent it.",
        "A website survey asked for my work email and password to claim a prize and I entered them.",
        "I think my computer has a virus, there are pop-ups everywhere and files are going missing.",
    ]
    NORMAL = [
        "I clicked the reset password link and typed my new password, it said success.",
        "I typed my password wrong three times and now I'm locked out of my laptop.",
    ]

    def test_critical(self):
        for text in self.CRITICAL:
            with self.subTest(text=text):
                self.assertEqual(predict_severity("x", text)["severity"], "Critical")

    def test_normal_password_tickets_are_not_critical(self):
        for text in self.NORMAL:
            with self.subTest(text=text):
                self.assertNotEqual(predict_severity("x", text)["severity"], "Critical")


class RealStaffCorrections(unittest.TestCase):
    """Tickets where a real administrator had to correct the AI (exported feedback)."""

    def test_admin_account_access_is_critical(self):
        for title, desc in [
            ("authorize access", "someone access to the admin user (how can I remove them?)"),
            ("unauthorize access", "someone get access to the admin user(how can I remove them?)"),
        ]:
            with self.subTest(title=title):
                self.assertEqual(predict_severity(title, desc)["severity"], "Critical")

    def test_equipment_theft_is_at_least_high(self):
        r = predict_severity("RAM steel", "Someone Stole my PC RAMs (DDR5 64GB)")
        self.assertGreaterEqual(SEVERITY_ORDER[r["severity"]], SEVERITY_ORDER["High"])

    HARMLESS = [
        "Can someone have access to the admin folder? I need to upload reports.",
        "Please give someone access to the admin share for the new starter.",
        "Somebody needs access to the shared mailbox, who approves that?",
        "The manager stole my idea in the meeting, can you add it to the minutes?",
        "Security awareness course: unauthorized access scenarios, please enrol me.",
        "My second monitor is missing from my desk after the office move, can I get one?",
    ]

    def test_harmless_wording_is_not_critical(self):
        for text in self.HARMLESS:
            with self.subTest(text=text):
                self.assertNotEqual(predict_severity("Question", text)["severity"], "Critical")


class ReviewFlagDefinition(unittest.TestCase):
    """The API (which stores only confidence) and the AI module must agree."""

    def test_definition(self):
        from ai.severity_model import REVIEW_CONFIDENCE_THRESHOLD, review_needed

        good = "My laptop screen flickers when I plug in the charger every morning."
        self.assertFalse(review_needed("Screen", good, 0.95))
        self.assertTrue(review_needed("Screen", good, REVIEW_CONFIDENCE_THRESHOLD - 0.01))
        self.assertTrue(review_needed("Screen", good, None))
        self.assertTrue(review_needed("", "", 0.99))
        self.assertTrue(review_needed("مشكلة", "لا أستطيع الدخول", 0.99))

    def test_matches_predict_severity(self):
        from ai.severity_model import review_needed

        for title, desc in [("Printer", "The printer on floor two jams every time I print a long document."),
                            ("help", "pc")]:
            r = predict_severity(title, desc)
            self.assertEqual(r["needsReview"], review_needed(title, desc, r["confidence"]))


class ModelPreparation(unittest.TestCase):
    """ensure_model(): one training at a time, quick failure afterwards, no half-written files."""

    def setUp(self):
        import tempfile
        from unittest import mock

        from ai import severity_model as sm

        self.sm = sm
        self.tmp = Path(tempfile.mkdtemp())
        self.model = self.tmp / "severity_model.joblib"
        self.lock = self.tmp / "severity_model.training.lock"
        self.patches = [
            mock.patch.object(sm, "MODEL_PATH", self.model),
            mock.patch.object(sm, "_LOCK_PATH", self.lock),
            mock.patch.object(sm, "_retry_after", 0.0),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        import shutil

        shutil.rmtree(self.tmp, ignore_errors=True)

    def _train_creates_model(self, *args, **kwargs):
        self.model.write_bytes(b"model")
        return None

    def test_existing_model_is_not_retrained(self):
        from unittest import mock

        self.model.write_bytes(b"model")
        with mock.patch("subprocess.run") as run:
            self.sm.ensure_model()
        run.assert_not_called()

    def test_missing_model_is_trained_once_and_lock_released(self):
        from unittest import mock

        with mock.patch("subprocess.run", side_effect=self._train_creates_model) as run:
            self.sm.ensure_model()
            self.sm.ensure_model()
        self.assertEqual(run.call_count, 1)
        self.assertFalse(self.lock.exists())

    def test_failed_training_is_not_retried_on_every_call(self):
        import subprocess
        from unittest import mock

        with mock.patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "train")) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                self.sm.ensure_model()
            with self.assertRaises(FileNotFoundError):    # fast failure, no second training
                self.sm.ensure_model()
        self.assertEqual(run.call_count, 1)
        self.assertFalse(self.lock.exists())

    def test_waits_for_another_process_instead_of_training(self):
        from unittest import mock

        self.lock.write_text("12345")                      # someone else is training

        def other_process_finishes(_seconds):
            self.model.write_bytes(b"model")

        with mock.patch("subprocess.run") as run, mock.patch("time.sleep", side_effect=other_process_finishes):
            self.sm.ensure_model()
        run.assert_not_called()
        self.assertTrue(self.lock.exists())                # not ours to remove

    def test_stale_lock_is_taken_over(self):
        import os
        import time
        from unittest import mock

        self.lock.write_text("dead process")
        old = time.time() - 3600
        os.utime(self.lock, (old, old))
        with mock.patch("subprocess.run", side_effect=self._train_creates_model) as run:
            self.sm.ensure_model()
        self.assertEqual(run.call_count, 1)
        self.assertFalse(self.lock.exists())


class FeedbackSemantics(unittest.TestCase):
    def test_priority_helpers_exist_in_routes(self):
        import ticket_routes

        for name in ("ai_set_initial_priority", "mark_late_ai_assessment", "ai_review_needed", "ai_safety_hazard"):
            self.assertTrue(callable(getattr(ticket_routes, name)), name)


class ModelIntegrityAndInputCaps(unittest.TestCase):
    """Model file is verified before it is unpickled; absurdly long tickets cannot slow prediction."""

    def setUp(self):
        import tempfile
        from unittest import mock

        from ai import severity_model as sm

        self.sm = sm
        self.tmp = Path(tempfile.mkdtemp())
        self.model = self.tmp / "severity_model.joblib"
        self.model.write_bytes(b"pretend this is a model")
        self.patches = [
            mock.patch.object(sm, "MODEL_PATH", self.model),
            mock.patch.object(sm, "HASH_PATH", self.tmp / "severity_model.joblib.sha256"),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        import shutil

        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_matching_hash_is_accepted(self):
        (self.tmp / "severity_model.joblib.sha256").write_text(self.sm.file_sha256(self.model))
        self.sm.verify_model_integrity()

    def test_tampered_model_is_refused_before_loading(self):
        (self.tmp / "severity_model.joblib.sha256").write_text(self.sm.file_sha256(self.model))
        self.model.write_bytes(b"swapped by someone else")
        from unittest import mock

        with mock.patch("time.sleep"), self.assertRaises(RuntimeError) as ctx:
            self.sm.verify_model_integrity()
        self.assertIn("integrity check", str(ctx.exception))

    def test_get_model_never_unpickles_a_tampered_file(self):
        from unittest import mock

        (self.tmp / "severity_model.joblib.sha256").write_text("0" * 64)
        self.sm.get_model.cache_clear()
        with mock.patch("time.sleep"), mock.patch("joblib.load") as load, \
                mock.patch.object(self.sm, "_prepare_model_if_missing"):
            with self.assertRaises(RuntimeError):
                self.sm.get_model()
        load.assert_not_called()
        self.sm.get_model.cache_clear()

    def test_missing_hash_creates_a_baseline(self):
        self.sm.verify_model_integrity()
        self.assertEqual((self.tmp / "severity_model.joblib.sha256").read_text(), self.sm.file_sha256(self.model))


class InputCaps(unittest.TestCase):
    """Absurdly long tickets cannot slow prediction (cut before any regex runs)."""

    def test_huge_input_is_truncated_and_fast(self):
        import time

        huge = "my printer is jammed " * 200_000          # about 4 MB
        start = time.perf_counter()
        result = predict_severity(huge, huge)
        self.assertLess(time.perf_counter() - start, 3.0)
        self.assertIn(result["severity"], VALID)

    def test_caps_apply_to_every_text_path(self):
        from ai.severity_model import MAX_DESCRIPTION_CHARS, MAX_TITLE_CHARS, combine_ticket_text

        text = combine_ticket_text("t" * 10_000, "d" * 100_000)
        self.assertLessEqual(len(text), MAX_TITLE_CHARS + MAX_DESCRIPTION_CHARS + 1)
        self.assertEqual(combine_ticket_text(None, None), "")


class RulesFixedAfterRealTickets(unittest.TestCase):
    """Defects found when the model met 200 tickets written by someone else (paraphrased here)."""

    NOT_CRITICAL = [
        ("deleted folder", "I accidentally deleted a customer folder on the shared drive. Can it be restored from backup?"),
        ("rdp drops", "Remote desktop disconnects by itself after about thirty seconds, then reconnects for a moment."),
        ("build window", "A command window appears every time I run my build script, is that normal?"),
    ]
    CRITICAL = [
        ("invites", "Several colleagues received meeting invitations from my account that I never sent."),
        ("usb window", "A command window flashed up right after I opened a file from a USB stick I found, and the PC is slow now."),
        ("remote pointer", "My mouse pointer moved on its own and a remote support banner appeared that I did not start."),
    ]

    def test_not_critical(self):
        for title, text in self.NOT_CRITICAL:
            with self.subTest(title=title):
                self.assertNotEqual(predict_severity(title, text)["severity"], "Critical")

    def test_critical(self):
        for title, text in self.CRITICAL:
            with self.subTest(title=title):
                self.assertEqual(predict_severity(title, text)["severity"], "Critical")

    def test_report_is_not_a_repository(self):
        """'report/reporting' used to match the 'repo' of 'repository' (a rule bug)."""
        text = "I am reviewing our reporting procedure and the guidance page only covers password and malware reports."
        self.assertNotEqual(predict_severity("procedure", text)["ruleSeverity"], "Critical")


class WholeOfficeOutages(unittest.TestCase):
    """An outage described with 'gone/dead/out' (not 'cannot') must never be rated Low."""

    HIGH = [
        "The internet is gone for the whole office.",
        "Our email is down for everyone on the second floor.",
        "The VPN is dead for all remote staff since this morning.",
    ]
    NOT_HIGH_BY_RULE = [
        "My internet is down at home so I am working offline today.",
        "The phone on my desk is dead, I would like a replacement.",
    ]

    def test_high(self):
        for text in self.HIGH:
            with self.subTest(text=text):
                self.assertGreaterEqual(SEVERITY_ORDER[predict_severity("Outage", text)["severity"]], SEVERITY_ORDER["High"])

    def test_single_user_wording_is_not_forced_high_by_rule(self):
        for text in self.NOT_HIGH_BY_RULE:
            with self.subTest(text=text):
                self.assertNotEqual(predict_severity("Question", text)["ruleSeverity"], "High")


class FalseAlarmHandling(unittest.TestCase):
    """Security vocabulary in a harmless ticket must not become Critical."""

    BENIGN = [
        ("Training", "Please enrol me in the ransomware awareness training course."),
        ("Report", "Security confirmed the alert was a false positive and no data was exposed."),
        ("Scan", "The antivirus scan finished clean, no malware was found."),
        ("Policy", "I want to make sure my password is not leaked in any breach."),
        ("Simulation", "How do I opt out of the monthly phishing simulation emails?"),
        ("Test file", "Antivirus quarantined the EICAR test file I downloaded for training."),
        ("Not hacked", "I thought my account was hacked but it was just me forgetting the password."),
    ]

    def test_not_critical(self):
        for title, text in self.BENIGN:
            with self.subTest(text=text):
                self.assertNotEqual(predict_severity(title, text)["severity"], "Critical")

    def test_did_not_enter_password_is_not_critical(self):
        r = predict_severity("Fake site", "The site looked fake so I closed it, I did not enter my password.")
        self.assertNotEqual(r["severity"], "Critical")


class RubricConsistency(unittest.TestCase):
    """The rubric says a normal outage is NOT Critical."""

    OUTAGES = [
        "The ERP system is down for the whole finance department.",
        "The core production database is unavailable and applications cannot serve transactions.",
        "The company intranet has been unreachable for all staff since 10am.",
        "The domain controller failed at all sites and nobody can log in.",
    ]

    def test_outages_are_not_critical(self):
        for text in self.OUTAGES:
            with self.subTest(text=text):
                self.assertNotEqual(predict_severity("Outage", text)["severity"], "Critical")


class FlaskIntegration(unittest.TestCase):
    def test_prediction_is_stored_and_failures_do_not_block(self):
        from unittest import mock

        from flask import Flask

        from extensions import db
        import models
        from models import AIPrediction, Ticket
        import ticket_routes

        app = Flask(__name__)
        app.config.update(SQLALCHEMY_DATABASE_URI="sqlite://", SQLALCHEMY_TRACK_MODIFICATIONS=False)
        db.init_app(app)

        with app.app_context():
            db.create_all()

            ticket = Ticket(ticket_number="T-TEST-1", title="Ransomware", description="Ransomware encrypted my files",
                            category="Security", priority="Low", status="Open", user_id=1)
            db.session.add(ticket)
            db.session.flush()
            ticket_routes.record_ai_severity(ticket)
            db.session.commit()

            row = db.session.scalars(db.select(AIPrediction).where(AIPrediction.ticket_id == ticket.id)).one()
            self.assertEqual(row.predicted_severity, "Critical")
            self.assertEqual(ticket.priority, "Low")

            ticket2 = Ticket(ticket_number="T-TEST-2", title="Printer", description="Jam",
                             category="Hardware", priority="Low", status="Open", user_id=1)
            db.session.add(ticket2)
            db.session.flush()
            with mock.patch("ai.severity_model.predict_severity", side_effect=RuntimeError("boom")):
                ticket_routes.record_ai_severity(ticket2)
            db.session.commit()
            self.assertEqual(
                db.session.scalars(db.select(AIPrediction).where(AIPrediction.ticket_id == ticket2.id)).all(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
