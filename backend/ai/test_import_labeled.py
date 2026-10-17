"""Tests for import_labeled_tickets.py.   Run from backend/:  python -m unittest ai.test_import_labeled -v"""
from __future__ import annotations

import io
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

import pandas as pd

from ai import dataset
from ai import import_labeled_tickets as imp

WORDS = ("router printer laptop screen keyboard mouse vpn email calendar invoice server database backup monitor dock headset "
         "camera scanner license password token firewall switch cable battery charger tablet phone desk office floor meeting "
         "report budget sales payroll warehouse shipping customer vendor contract deadline outage slow crash freeze error "
         "update install upgrade reset locked missing broken noisy flickering dead stuck delayed refused blocked shared folder "
         "drive cloud wifi network login access admin account profile mailbox attachment signature template spreadsheet macro "
         "browser extension certificate proxy dns gateway tunnel remote desktop session timeout permission group policy driver").split()


def fake_tickets(n: int, seed: int) -> pd.DataFrame:
    """Varied-looking tickets built from random words so they are NOT near-duplicates of each other."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        words = rng.sample(WORDS, 14)
        rows.append({"title": " ".join(words[:3]), "description": " ".join(words[3:]), "label": LABELS[i % 4]})
    return pd.DataFrame(rows)


LABELS = ["Low", "Medium", "High", "Critical"]


class ImporterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.patches = [
            mock.patch.object(imp, "DATA_DIR", self.tmp),
            mock.patch.object(imp, "HUMAN_TRAIN_PATH", self.tmp / "human_train.csv"),
            mock.patch.object(imp, "HOLDOUT_PATH", self.tmp / "holdout_human.csv"),
            mock.patch.object(imp, "DISAGREE_PATH", self.tmp / "labeling_disagreements.csv"),
            mock.patch.object(imp, "known_texts", lambda: ["the quick brown fox has an unrelated old training ticket about nothing"]),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        import shutil

        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_import(self, *csvs, extra=()):
        argv = ["import_labeled_tickets.py"]
        for c in csvs:
            argv += ["--input", str(c)]
        argv += list(extra)
        out = io.StringIO()
        self.exit_message = None
        try:
            with mock.patch.object(sys, "argv", argv), redirect_stdout(out):
                imp.main()
        except SystemExit as stop:
            self.exit_message = str(stop)
        return out.getvalue()

    def sheet(self, name, df):
        path = self.tmp / name
        df.to_csv(path, index=False)
        return path

    def test_invalid_labels_stop_the_import_and_write_nothing(self):
        df = fake_tickets(20, 1)
        df.loc[3, "label"] = "Urgent"
        df.loc[5, "label"] = ""
        out = self.run_import(self.sheet("a.csv", df))
        self.assertIn("INVALID", out)
        self.assertIn("Fix those rows", self.exit_message or "")
        self.assertFalse((self.tmp / "human_train.csv").exists())

    def test_import_splits_roughly_70_30_and_writes_both_files(self):
        self.run_import(self.sheet("a.csv", fake_tickets(200, 2)))
        train = pd.read_csv(self.tmp / "human_train.csv")
        test = pd.read_csv(self.tmp / "holdout_human.csv")
        self.assertEqual(len(train) + len(test), 200)
        self.assertTrue(0.18 <= len(test) / 200 <= 0.42, len(test))
        self.assertEqual(set(test.columns), {"group", "title", "description", "expected"})
        self.assertFalse(set(train["title"]) & set(test["title"]))

    def test_reimporting_the_same_sheet_changes_nothing(self):
        sheet = self.sheet("a.csv", fake_tickets(120, 3))
        self.run_import(sheet)
        before = (self.tmp / "human_train.csv").read_text(), (self.tmp / "holdout_human.csv").read_text()
        out = self.run_import(sheet)
        after = (self.tmp / "human_train.csv").read_text(), (self.tmp / "holdout_human.csv").read_text()
        self.assertEqual(before, after)
        self.assertIn("already imported", out)

    def test_a_second_batch_never_moves_earlier_tickets_between_train_and_test(self):
        self.run_import(self.sheet("a.csv", fake_tickets(120, 4)))
        test1 = set(pd.read_csv(self.tmp / "holdout_human.csv")["title"])
        train1 = set(pd.read_csv(self.tmp / "human_train.csv")["title"])
        self.run_import(self.sheet("b.csv", fake_tickets(120, 5)))
        test2 = set(pd.read_csv(self.tmp / "holdout_human.csv")["title"])
        train2 = set(pd.read_csv(self.tmp / "human_train.csv")["title"])
        self.assertTrue(test1 <= test2)
        self.assertTrue(train1 <= train2)
        self.assertFalse(test1 & train2)

    def test_exact_and_near_duplicates_are_dropped(self):
        df = fake_tickets(40, 6)
        dup = df.iloc[[0]].copy()                                  # exact duplicate
        near = df.iloc[[1]].copy()
        near["description"] = near["description"].str.cat(pd.Series(["please"], index=near.index), sep=" ")   # near copy
        out = self.run_import(self.sheet("a.csv", pd.concat([df, dup, near], ignore_index=True)))
        total = len(pd.read_csv(self.tmp / "human_train.csv")) + len(pd.read_csv(self.tmp / "holdout_human.csv"))
        self.assertEqual(total, 40)
        self.assertIn("near-copy", out)

    def test_copies_of_existing_data_are_dropped(self):
        df = fake_tickets(30, 7)
        df.loc[0, "title"] = "the quick brown fox"
        df.loc[0, "description"] = "has an unrelated old training ticket about nothing"
        out = self.run_import(self.sheet("a.csv", df))
        total = len(pd.read_csv(self.tmp / "human_train.csv")) + len(pd.read_csv(self.tmp / "holdout_human.csv"))
        self.assertEqual(total, 29)
        self.assertIn("near-copy of an existing ticket", out)

    def test_second_labeler_reports_kappa_and_keeps_only_agreements(self):
        df = fake_tickets(80, 8)
        df["label2"] = df["label"]
        flip = [2, 9, 14, 20, 33]
        df.loc[flip, "label2"] = "Low"
        df.loc[[i for i in flip if df.loc[i, "label"] == "Low"], "label2"] = "High"
        out = self.run_import(self.sheet("a.csv", df))
        self.assertIn("Cohen's kappa", out)
        disagreements = pd.read_csv(self.tmp / "labeling_disagreements.csv")
        self.assertEqual(len(disagreements), len(flip))
        total = len(pd.read_csv(self.tmp / "human_train.csv")) + len(pd.read_csv(self.tmp / "holdout_human.csv"))
        self.assertEqual(total, 80 - len(flip))

    def test_changed_labels_are_updated_in_place_only_when_asked(self):
        df = fake_tickets(100, 12)
        sheet = self.sheet("a.csv", df)
        self.run_import(sheet)
        train_before = pd.read_csv(self.tmp / "human_train.csv")
        victim = train_before.iloc[0]["title"]
        old_label = train_before.iloc[0]["label"]
        new_label = "Critical" if old_label != "Critical" else "Low"
        df.loc[df["title"] == victim, "label"] = new_label
        sheet = self.sheet("a.csv", df)

        self.run_import(sheet)                                      # no flag: ignored
        self.assertEqual(pd.read_csv(self.tmp / "human_train.csv").set_index("title").loc[victim, "label"], old_label)

        out = self.run_import(sheet, extra=["--update-labels"])
        after = pd.read_csv(self.tmp / "human_train.csv")
        self.assertEqual(after.set_index("title").loc[victim, "label"], new_label)
        self.assertIn("1 had a changed label", out)
        self.assertEqual(len(after), len(train_before))              # same ticket, same side of the split

    def test_dry_run_writes_nothing(self):
        out = self.run_import(self.sheet("a.csv", fake_tickets(50, 9)), extra=["--dry-run"])
        self.assertIn("Dry run", out)
        self.assertFalse((self.tmp / "human_train.csv").exists())
        self.assertFalse((self.tmp / "holdout_human.csv").exists())

    def test_scenarios_stay_on_one_side_of_the_split(self):
        df = fake_tickets(120, 10)
        df["scenario"] = ["s%d" % (i // 3) for i in range(120)]     # 3 tickets per scenario
        self.run_import(self.sheet("a.csv", df))
        train = pd.read_csv(self.tmp / "human_train.csv")
        test = pd.read_csv(self.tmp / "holdout_human.csv")
        self.assertFalse(set(train["scenario"].dropna()) & set(test["group"]))

    def test_loader_reads_the_output_with_higher_weight(self):
        self.run_import(self.sheet("a.csv", fake_tickets(100, 11)))
        with mock.patch.object(dataset, "HUMAN_TRAIN_PATH", self.tmp / "human_train.csv"):
            human = dataset.load_human_train(self.tmp / "human_train.csv")
        self.assertGreater(len(human), 50)
        self.assertTrue((human["weight"] == dataset.HUMAN_WEIGHT).all())
        self.assertTrue(human["label"].isin(LABELS).all())
        self.assertEqual(set(human["source"]), {"human"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
