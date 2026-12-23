"""质检目录、证据校验与原文摘录。样本和业务规则可独立测试。"""
import hashlib
import json
import re
from pathlib import Path

from yuxi.knowledge.quality_review import review_candidates

DATA = Path(__file__).with_name("data")
CATALOG = json.loads((DATA / "catalog.json").read_text(encoding="utf-8-sig"))
DOCS = {row["source"]: (DATA / row["source"]).read_bytes() for row in CATALOG}
HASHES = {name: hashlib.sha256(data).hexdigest() for name, data in DOCS.items()}


def stop(status, reason):
    return {"status": status, "reason": reason, "evidence": [], "answer": "", "hits": 0}


def scope(product, defect, question):
    """显式条件优先。问题提到不同的型号或缺陷码时先澄清。"""
    values = []
    for selected, pattern, label in (
        (product, r"(?<![A-Z0-9])AX[0-9]+[A-Z]*(?![A-Z0-9])", "产品型号"),
        (defect, r"(?<![A-Z0-9])D[0-9]{3}(?![A-Z0-9])", "缺陷码"),
    ):
        found = set(re.findall(pattern, question.upper()))
        if selected.strip():
            found.add(selected.strip().upper())
        if len(found) > 1:
            return None, stop("clarify", f"{label}有冲突，请一次只查询一个，并核对输入框。")
        if not found:
            return None, stop("clarify", f"请补充{label}。")
        values.append(found.pop())
    p, d = values
    rules = [row for row in CATALOG if row["product"] == p and row["defect"] == d and row["status"] == "active"]
    if not rules:
        return None, stop("no_evidence", "目录中没有这个型号与缺陷码对应的现行规程。")
    if len(rules) != 1:
        return None, stop("conflict", "存在多个现行版本，需要人工复核。")
    return rules[0], None


def sample_hits():
    # 按样例目录顺序返回，不附加模拟检索分数。
    return [
        {"content": data.decode("utf-8-sig"),
         "metadata": {"file_id": f"demo-file-{i}", "chunk_id": f"demo-chunk-{i}", "source": name}}
        for i, (name, data) in enumerate(DOCS.items(), 1)
    ]


def document_state(rule, records, kb_id):
    """按库、精确文件名、文件内容摘要和入库状态校验。未通过时不返回正文。"""
    rows = [r for r in records if str(r.kb_id) == kb_id and not r.is_folder
            and str(r.filename).casefold() == rule["source"].casefold()]
    if not rows:
        return "missing", None
    if len(rows) > 1:
        return "conflict", None
    row = rows[0]
    if str(row.content_hash or "").lower() != HASHES[rule["source"]]:
        return "changed", None
    if row.status != "indexed":
        return ("error" if "error" in str(row.status) or row.status == "failed" else "pending"), None
    if not row.file_id:
        return "error", None
    return "ready", str(row.file_id)


def verify_hits(raw, stored, kb_id, file_id, source):
    """只接受能在 PostgreSQL 找到同库、同文件、同片段及相同正文的候选。"""
    known = {str(c.chunk_id): c.content for c in stored if str(c.kb_id) == kb_id and str(c.file_id) == file_id}
    result = []
    for hit in raw:
        if not isinstance(hit, dict) or not isinstance(hit.get("metadata"), dict):
            continue
        meta = hit["metadata"]
        cid = str(meta.get("chunk_id") or "")
        if str(meta.get("file_id")) != file_id or not cid or cid not in known:
            continue
        if str(meta.get("source", "")).casefold() != source.casefold() or hit.get("content") != known[cid]:
            continue
        result.append({"metadata": {"file_id": file_id, "chunk_id": cid, "source": source},
                       "content": known[cid]})
    return result


def excerpt(question, evidence):
    """只复制原文中的句子。未覆盖的问题留给人工，避免从规则猜出答案。"""
    if re.search(r"时限|多久|小时|分钟|几个工作日|截止|期限|几天|放行|合格|报废|能否出货|英文|价格|电话|地址|成本|费用|负责人姓名", question):
        return "", None
    if re.search(r"少拍|少一|漏拍|少传|缺[少图一]|不全|漏传|未拍", question):
        pattern = r"待补图|缺少任意"
    elif re.search(r"哪一?栏|照片编号|图片编号", question):
        pattern = r"编号填在|栏关联"
    elif re.search(r"交(?:给|由)|哪个[小]?组|谁|流转|复查部门|哪个部门", question):
        pattern = r"交给|交由"
    elif re.search(r"附件|照片|图片|拍几|哪些图|拍什么|几张图", question):
        pattern = r"照片|附件|上传.*图"
    elif re.search(r"表单|哪张表|什么表|复核表|记录单|QF-|填哪|用哪.*表|填写.*字段|填哪些", question, re.I):
        pattern = r"QF-\d+"
    elif re.search(r"表示|含义|什么意思|什么缺陷|缺陷描述", question):
        pattern = r"表示"
    else:
        return "", None
    for index, item in enumerate(evidence):
        sentences = re.split(r"(?<=[。！？])|\n+", item["content"])
        for sentence in sentences:
            if re.search(pattern, sentence):
                return sentence.strip(), index
    return "", None


def evaluate(rule, question, chunks):
    result = review_candidates(product=rule["product"], defect=rule["defect"], chunks=chunks, catalog=CATALOG)
    result.update(hits=len(chunks), answer="")
    if result["status"] != "matched":
        return result
    evidence = result["evidence"]
    answer, ref = excerpt(question, evidence)
    if not answer:
        result.update(status="insufficient_content", reason="找到了适用规程，但返回片段没有可直接摘录的答案。请查原文或人工核对。")
    else:
        result.update(status="answer", reason="已从现行规程摘录原文。", answer=answer, citation=ref)
    result["evidence"] = evidence
    return result


def replay(product, defect, question):
    rule, error = scope(product, defect, question)
    if error:
        return error
    return evaluate(rule, question, sample_hits())


def check_examples():
    cases = [json.loads(line) for line in (DATA / "review_cases.jsonl").read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    rows = []
    for case in cases:
        out = replay(case["product"], case["defect"], case["question"])
        source = out["evidence"][0]["source"] if out["evidence"] else None
        check = out["status"] == case["expected_action"] and source == case["expected_source"]
        if out["status"] == "answer":
            # 只测试固定样例的出处与关键内容，不代替模型评测。
            match = re.search(r"QF-\d+", case["reference"])
            expected = match.group() if match else case["reference"]
            check = check and expected in out["answer"]
        rows.append({"id": case["id"], "question": case["question"], "ok": check,
                     "status": out["status"], "source": source, "answer": out["answer"]})
    return {"total": len(rows), "passed": sum(row["ok"] for row in rows), "rows": rows}
