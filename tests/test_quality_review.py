"""直接用 Python 运行本文件即可。与检索模型无关的离线规则回归测试。"""

import json
import runpy
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "backend" / "package" / "yuxi" / "knowledge" / "quality_review.py"
review_candidates = runpy.run_path(str(MODULE))["review_candidates"]


def hit(source, file_id, chunk_id="c1", score=0.90):
    return {
        "content": "有可回溯的规程原文",
        "metadata": {"source": source, "file_id": file_id, "chunk_id": chunk_id},
        "score": score,
    }


class ReviewTests(unittest.TestCase):
    def setUp(self):
        path = ROOT / "backend/package/yuxi/qualitypilot/data/catalog.json"
        self.catalog = json.loads(path.read_text(encoding="utf-8"))
        self.target = "QF_AX100_D017_R02.md"
        self.other = hit("QF_AX100S_D017_R01.md", "other", score=0.97)
        self.retired = hit("QF_AX100_D017_R01.md", "old", score=0.93)
        self.current = hit(self.target, "current", score=0.82)
        self.another_defect = hit("QF_AX100_D071_R01.md", "other-code", score=0.74)
        self.chunks = [self.other, self.retired, self.current, self.another_defect]

    def review(self, chunks=None, product="AX100", defect="D017"):
        return review_candidates(
            product=product, defect=defect,
            chunks=self.chunks if chunks is None else chunks, catalog=self.catalog,
        )

    def assert_stopped(self, result, expected):
        self.assertEqual(result["status"], expected)
        self.assertEqual(result["evidence"], [])

    def test_lower_ranked_current_revision_wins(self):
        before = deepcopy(self.chunks)
        result = self.review()
        self.assertEqual(result["status"], "matched")
        self.assertEqual([(x["rank"], x["source"]) for x in result["evidence"]], [(3, self.target)])
        self.assertEqual(self.chunks, before)

    def test_case_and_spaces(self):
        self.assertEqual(self.review(product=" ax100s ", defect="d017")["evidence"][0]["file_id"], "other")

    def test_same_product_different_code(self):
        self.assertEqual(self.review(defect="D071")["evidence"][0]["file_id"], "other-code")

    def test_missing_fields_need_clarification(self):
        for product, defect in [("", "D017"), ("AX100", " "), ("", "")]:
            self.assert_stopped(self.review(product=product, defect=defect), "clarify")

    def test_wrong_and_retired_candidates_only(self):
        self.assert_stopped(self.review([self.other, self.retired, self.another_defect]), "no_evidence")

    def test_empty_hits_or_unknown_product(self):
        self.assert_stopped(self.review([]), "no_evidence")
        self.assert_stopped(self.review(product="AX10"), "no_evidence")

    def test_conflicting_catalog_entries(self):
        self.catalog.append(dict(self.catalog[2], revision="R03", source="conflict.md"))
        self.assert_stopped(self.review(), "conflict")

    def test_same_filename_different_files(self):
        self.assert_stopped(self.review([self.current, hit(self.target, "duplicate")]), "conflict")

    def test_missing_fields_do_not_leak(self):
        candidates = [None, {}, {"metadata": None}, hit(self.target, ""), hit(self.target, "a", "")]
        candidates.append(dict(self.current, content="   "))
        self.assert_stopped(self.review(candidates), "no_evidence")

    def test_deduplication_and_multiple_chunks(self):
        chunks = [self.current, deepcopy(self.current), hit(self.target, "current", "c2")]
        self.assertEqual([i["rank"] for i in self.review(chunks)["evidence"]], [1, 3])

    def test_same_id_different_body(self):
        self.assert_stopped(self.review([self.current, dict(self.current, content="冲突的正文")]), "conflict")

    def test_agent_result_fields(self):
        item = {"id": "block", "file_id": "file", "metadata": {"source": self.target}, "content": "原文"}
        self.assertEqual(self.review([item])["evidence"][0]["chunk_id"], "block")

    def test_service_failure_is_not_a_hit(self):
        self.assert_stopped(self.review({"status": "failed"}), "invalid_input")

    def test_file_name_is_exact(self):
        self.assert_stopped(self.review([hit("old_" + self.target, "fake")]), "no_evidence")


if __name__ == "__main__":
    unittest.main(verbosity=2)
