from pathlib import Path
import hashlib
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import core

class ArtifactContracts(unittest.TestCase):
    def test_source_and_artifact_digests(self):
        manifest = json.loads((ROOT / "results/manifest.json").read_text())
        for rel, digest in manifest["source_sha256"].items():
            self.assertEqual(hashlib.sha256((ROOT / rel).read_bytes()).hexdigest(), digest, rel)
        for rel, digest in manifest["artifact_sha256"].items():
            self.assertEqual(hashlib.sha256((ROOT / "results" / rel).read_bytes()).hexdigest(), digest, rel)

    def test_generator_reproduces_committed_inputs(self):
        self.assertEqual(core.generate(), json.loads((ROOT / "data/dataset.json").read_text()))

import copy
import tempfile

class IngestContracts(unittest.TestCase):
    def setUp(self):
        self.ledger = core.Ledger()
        self.addCleanup(self.ledger.close)
        self.pages = core.generate()["pages"]

    def test_partial_page_rolls_back_content_and_cursor(self):
        self.ledger.ingest(self.pages[0])
        with self.assertRaises(RuntimeError):
            self.ledger.ingest(self.pages[1], fail_after=1)
        self.assertEqual("p2", self.ledger.cursor)
        self.assertEqual(2, len(self.ledger.revisions()))

    def test_repeated_committed_page_is_idempotent(self):
        self.assertTrue(self.ledger.ingest(self.pages[0]))
        self.assertFalse(self.ledger.ingest(self.pages[0]))
        self.assertEqual(2, len(self.ledger.revisions()))

    def test_cursor_reuse_with_changed_body_is_rejected(self):
        self.ledger.ingest(self.pages[0])
        page = copy.deepcopy(self.pages[0]); page["articles"][0]["html"] = "changed"
        with self.assertRaises(ValueError): self.ledger.ingest(page)

    def test_missing_page_or_cursor_cycle_is_rejected(self):
        with self.assertRaises(ValueError): self.ledger.ingest(self.pages[1])
        page = copy.deepcopy(self.pages[0]); page["next_cursor"] = "start"
        with self.assertRaises(ValueError): self.ledger.ingest(page)

    def test_failed_status_cannot_advance(self):
        page = copy.deepcopy(self.pages[0]); page["status"] = 429
        with self.assertRaises(ValueError): self.ledger.ingest(page)
        self.assertEqual("start", self.ledger.cursor)

    def test_html_ignores_script_and_decodes_entities(self):
        row = core.article_record({"url":"https://example.test/a#x", "published_at":0,
              "html":"<p>A &amp; B</p><script>hidden()</script>"})
        self.assertEqual("A & B", row[2]); self.assertEqual("https://example.test/a",row[0])
        with self.assertRaises(ValueError): core.canonical_url("file:///secret")

    def test_orderly_reopen_preserves_revision_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "ledger.sqlite"
            first = core.Ledger(p); first.ingest(self.pages[0]); first.close()
            second = core.Ledger(p)
            try: self.assertEqual(("p2",2),(second.cursor,len(second.revisions())))
            finally: second.close()

    def test_experiment_replays_all_original_revisions(self):
        metrics, raw, _, _ = core.experiment(core.generate())
        self.assertEqual(5,metrics["guarded_retained_revisions"])
        self.assertEqual(3,metrics["baseline_retained_revisions"])
        self.assertEqual(0,metrics["guarded_duplicate_revisions"])

    def test_inline_markup_keeps_the_visible_text_identity(self):
        def record(html):
            return core.article_record({'url': 'https://example.test/a', 'published_at': 1, 'html': html})
        plain = record('<p>checkout time.</p><p>Next.</p>')
        emphasized = record('<p>check<em>out</em> time.</p><p>Next.</p>')
        self.assertEqual('checkout time. Next.', emphasized[2])
        self.assertEqual(plain[1], emphasized[1])
