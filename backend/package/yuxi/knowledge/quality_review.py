"""按受控目录筛选质检规程片段。只判断来源适用性，不做检索、生成或放行决定。"""

from collections.abc import Sequence


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _stop(status: str, reason: str) -> dict:
    return {"status": status, "reason": reason, "evidence": []}


def review_candidates(*, product: str, defect: str, chunks: list[dict], catalog: Sequence[dict]) -> dict:
    """输入来自一个已授权知识库的候选块、独立维护的规程目录。输出保留原始排名。

    教学版按文件全名关联目录，不能验证同名文件的真伪。真实部署需绑定库、文件和内容版本。
    这里只决定哪些候选可进入下一步。即使 matched，也要核实片段是否回答了具体问题。
    """
    product = _text(product).upper()
    defect = _text(defect).upper()
    if not product or not defect:
        missing = "、".join(name for name, value in (("产品型号", product), ("缺陷码", defect)) if not value)
        return _stop("clarify", f"请补充{missing}。")

    # 第一步：目录决定哪份规程有效。不能用召回排名或文件名大小代替版本管理。
    rules = [
        row for row in catalog
        if _text(row.get("product")).upper() == product
        and _text(row.get("defect")).upper() == defect
        and row.get("status") == "active"
    ]
    if not rules:
        return _stop("no_evidence", "目录没有对应的现行规程，需人工核对。")
    if len(rules) != 1:
        return _stop("conflict", "目录存在多条现行记录，请核对版本。")

    rule = rules[0]
    source, revision = _text(rule.get("source")), _text(rule.get("revision"))
    if not source or not revision:
        return _stop("invalid_input", "现行目录缺少文件名或版本。")
    if not isinstance(chunks, list):
        return _stop("invalid_input", "需要候选列表，请检查检索服务及返回格式。")

    # 第二步：只保留指定文件中有正文且能回溯到原块的片段。分数不参与版本判定。
    evidence = []
    seen = {}
    for rank, chunk in enumerate(chunks, start=1):
        if not isinstance(chunk, dict):
            continue
        meta = chunk.get("metadata")
        if not isinstance(meta, dict) or meta.get("source") != source:
            continue
        file_id = _text(meta.get("file_id")) or _text(chunk.get("file_id"))
        chunk_id = _text(meta.get("chunk_id")) or _text(chunk.get("id"))
        content = _text(chunk.get("content"))
        if not (file_id and chunk_id and content):
            continue
        key = (file_id, chunk_id)
        if key in seen:
            if seen[key] != content:
                return _stop("conflict", "同一片段编号出现不同正文，请核对索引。")
            continue
        seen[key] = content
        evidence.append({
            "source": source, "revision": revision, "rank": rank,
            "file_id": file_id, "chunk_id": chunk_id, "content": content,
        })

    # 第三步：找不到可用片段，或无法确定是哪个文件时，不用相似文件兜底。
    if not evidence:
        return _stop("no_evidence", "候选中缺少可追溯的现行规程片段，请复查召回与索引。")
    if len({item["file_id"] for item in evidence}) > 1:
        return _stop("conflict", "同名规程对应多个文件，请人工确认。")
    return {"status": "matched", "reason": "找到适用来源，仍需核对正文。", "evidence": evidence}
