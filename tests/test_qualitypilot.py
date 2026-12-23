"""Run from the project root: python tests/test_qualitypilot.py. No DB, real model, or user data."""
import sys
import unittest
import types
import asyncio
import importlib
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "backend" / "package" / "yuxi"


def module(name, path=None, **attrs):
    m = types.ModuleType(name)
    if path:
        m.__path__ = [str(path)]
    vars(m).update(attrs)
    sys.modules[name] = m
    return m


# Standalone runner only. Do not load the full upstream app or its persistent stores.
yuxi = module("yuxi", BASE)
module("yuxi.knowledge", BASE / "knowledge")
from yuxi.qualitypilot import domain as d, service as svc

RULE = d.CATALOG[2]
KB = "kb_demo"
USER = NS(uid="sample-user", role="admin")
PARAM = dict(uid=USER.uid, kb_id=KB, product="AX100", defect="D017", question="复核表单编号？")
FILE = NS(file_id="demo-file-3", filename=RULE["source"], content_hash=d.HASHES[RULE["source"]],
          kb_id=KB, is_folder=False, status="indexed")
CHUNK = NS(chunk_id="demo-chunk-3", file_id=FILE.file_id, content=d.sample_hits()[2]["content"], kb_id=KB)
DB = {"name": "QualityPilot-示例", "kb_id": KB, "kb_type": "milvus", "embedding_model_spec": "demo/embed"}


class TestLocal(unittest.TestCase):
    def test_examples(self):
        report = d.check_examples()
        self.assertEqual((report["total"], report["passed"]), (12, 12))

    def test_multiple_product(self):
        self.assertEqual(d.scope("AX100", "D017", "AX100S 填什么表")[1]["status"], "clarify")

    def test_extract_from_text(self):
        self.assertIn("QF-471", d.replay("", "", "AX100 D071 表单号")["answer"])

    def test_no_fabricated_answer(self):
        output = d.replay("AX100", "D017", "时限要求是多少小时？")
        self.assertEqual(output["status"], "insufficient_content")
        self.assertEqual(output["answer"], "")

    def test_changed_file(self):
        self.assertEqual(d.document_state(RULE, [NS(**{**vars(FILE), "content_hash": "changed"})], KB)[0], "changed")

    def test_duplicate_name(self):
        self.assertEqual(d.document_state(RULE, [FILE, FILE], KB)[0], "conflict")

    def test_pending(self):
        self.assertEqual(d.document_state(RULE, [NS(**{**vars(FILE), "status":"parsed"})], KB)[0], "pending")

    def test_unknown_file(self):
        self.assertEqual(d.document_state(RULE, [FILE], "another")[0], "missing")

    def test_ignore_case_for_names_only(self):
        copy = NS(**{**vars(FILE), "filename": FILE.filename.lower()})
        self.assertEqual(d.document_state(RULE, [copy], KB), ("ready", FILE.file_id))

    def test_out_of_scope(self):
        self.assertFalse(d.verify_hits(d.sample_hits(), [CHUNK], "another", FILE.file_id, FILE.filename))

    def test_mismatched_file_id(self):
        self.assertFalse(d.verify_hits(d.sample_hits(), [CHUNK], KB, "different", FILE.filename))

    def test_chunk_mismatch(self):
        fake = NS(**{**vars(CHUNK), "content":"different text"})
        self.assertFalse(d.verify_hits(d.sample_hits(), [fake], KB, FILE.file_id, FILE.filename))


class TestService(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.api = NS(get_databases_by_uid=AsyncMock(return_value={"databases": [DB]}),
                      aquery=AsyncMock(return_value=d.sample_hits()))
        yuxi.knowledge_base = self.api
        self.files = AsyncMock(return_value=[FILE])
        self.records = AsyncMock(return_value=[CHUNK])
        module("yuxi.repositories")
        module("yuxi.repositories.knowledge_file_repository", KnowledgeFileRepository=lambda: NS(list_same_name_files=self.files))
        module("yuxi.repositories.knowledge_chunk_repository", KnowledgeChunkRepository=lambda: NS(list_by_chunk_ids=self.records))

    async def test_full_path(self):
        out = await svc.live(**PARAM)
        self.assertEqual(out["status"], "answer")
        self.assertIn("QF-217",out["answer"])
        self.assertEqual([e["rank"] for e in out["evidence"]], [3])
        self.assertEqual(self.api.aquery.await_args.kwargs["file_name"], FILE.filename)
        self.assertEqual(self.records.await_args.args[0], [CHUNK.chunk_id])

    async def test_unauthorized_kb(self):
        with self.assertRaises(PermissionError):
            await svc.live(**{**PARAM, "kb_id":"other"})
        self.api.aquery.assert_not_called()

    async def test_disabled_by_session(self):
        with self.assertRaises(PermissionError):
            await svc.live(**PARAM,enabled=set())
        self.api.aquery.assert_not_called()

    async def test_no_hits(self):
        self.api.aquery.return_value=[]
        self.assertEqual((await svc.live(**PARAM))["status"],"empty_search")

    async def test_timeout(self):
        self.api.aquery.side_effect=asyncio.TimeoutError
        self.assertEqual((await svc.live(**PARAM))["status"],"service_error")

    async def test_replaced_while_searching(self):
        self.files.side_effect=[[FILE], []]
        out=await svc.live(**PARAM)
        self.assertEqual((out["status"],out["evidence"]),("conflict", []))

    async def test_no_leak_on_removed_permission(self):
        self.api.get_databases_by_uid.side_effect=[{"databases":[DB]}, {"databases":[]}]
        with self.assertRaises(PermissionError):
            await svc.live(**PARAM)

    async def test_incorrect_postgres_data(self):
        self.records.return_value=[]
        out=await svc.live(**PARAM)
        self.assertEqual((out["status"],out["evidence"]),("conflict", []))

    async def test_wrong_mode(self):
        self.assertEqual((await svc.live(**PARAM, mode="fake"))["status"],"invalid_input")

    async def test_block_if_no_match(self):
        out = await svc.live(**{**PARAM, "product":"AX101"})
        self.assertEqual(out["status"],"no_evidence")
        self.api.aquery.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
