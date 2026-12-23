"""真实检索适配器。网页和 Agent 使用同一条校验路径，不自动切换到样例。"""
import asyncio

from .domain import CATALOG, document_state, evaluate, scope, stop, verify_hits

STATES = {
    "missing": ("no_evidence", "当前知识库中没有对应规程，请检查所选库及入库进度。"),
    "pending": ("pending", "规程尚未完成入库，请稍后刷新。"),
    "changed": ("conflict", "文件与随包审核样本的内容摘要不同，已停止引用。"),
    "error": ("service_error", "文件解析或索引失败，请在任务中心核对。"),
    "conflict": ("conflict", "有多个同名文件，需人工核对。"),
}


async def available(uid):
    from yuxi import knowledge_base

    if not uid:
        return []
    response = await knowledge_base.get_databases_by_uid(str(uid))
    return [row for row in response.get("databases", [])
            if row.get("kb_id") and str(row.get("kb_type", "")).lower() == "milvus"]


async def checked(uid, kb_id, enabled=None):
    if not uid or not kb_id or (enabled is not None and kb_id not in enabled):
        raise PermissionError("不可访问")
    for row in await available(uid):
        if row["kb_id"] == kb_id:
            return row
    raise PermissionError("不可访问")


async def binding(kb_id, rule):
    from yuxi.repositories.knowledge_file_repository import KnowledgeFileRepository

    records = await KnowledgeFileRepository().list_same_name_files(kb_id=kb_id, filename=rule["source"])
    return document_state(rule, records, kb_id)


async def manifest(uid, kb_id):
    await checked(uid, kb_id)
    rows = []
    for rule in CATALOG:
        state, _ = await binding(kb_id, rule)
        rows.append({**rule, "state": state})
    return rows


async def search(kb_id, file_id, rule, question, mode):
    from yuxi import knowledge_base
    from yuxi.repositories.knowledge_chunk_repository import KnowledgeChunkRepository

    q = f"{rule['product']} {rule['defect']} 复核记录 {question}"
    raw = await asyncio.wait_for(
        knowledge_base.aquery(q, kb_id=kb_id, file_name=rule["source"], search_mode=mode,
                              use_graph_retrieval=False, use_reranker=False,
                              final_top_k=8, bm25_top_k=8, similarity_threshold=0.0),
        timeout=50,
    )
    if not isinstance(raw, list):
        return stop("service_error", "检索服务返回了意外的数据格式。")
    if not raw:
        return stop("empty_search", "检索没有返回片段。请核查索引或模型服务，也可以更换检索模式后重试。")
    ids = [str(item["metadata"]["chunk_id"]) for item in raw
           if isinstance(item, dict) and isinstance(item.get("metadata"), dict)
           and str(item["metadata"].get("file_id")) == file_id and item["metadata"].get("chunk_id")]
    rows = await KnowledgeChunkRepository().list_by_chunk_ids(ids) if ids else []
    hits = verify_hits(raw, rows, kb_id, file_id, rule["source"])
    if not hits:
        return stop("conflict", "候选与文件或数据库原文不一致，未选用任何片段。")
    result = evaluate(rule, question, hits)
    result["hits"] = len(raw)
    # 恢复过滤前的名次，避免把过滤后的次序当作 Milvus 原排名。
    positions = {}
    for rank, item in enumerate(raw, 1):
        meta = item.get("metadata") if isinstance(item, dict) else None
        if isinstance(meta, dict):
            positions.setdefault((str(meta.get("file_id")), str(meta.get("chunk_id"))), rank)
    for item in result["evidence"]:
        item["rank"] = positions.get((item["file_id"], item["chunk_id"]), item["rank"])
    return result


async def live(*, uid, kb_id, product, defect, question, mode="vector", enabled=None):
    await checked(uid, kb_id, enabled)
    if mode not in {"vector", "keyword", "hybrid"}:
        return stop("invalid_input", "请选择向量、关键词或混合检索。")
    rule, error = scope(product, defect, question)
    if error:
        return error
    state, file_id = await binding(kb_id, rule)
    if state != "ready":
        return stop(*STATES[state])
    try:
        result = await search(kb_id, file_id, rule, question, mode)
    except (TimeoutError, asyncio.TimeoutError):
        return stop("service_error", "知识库检索超时，请检查服务后重试。")
    except Exception:
        return stop("service_error", "无法完成检索，请核对模型设置和服务日志。")
    await checked(uid, kb_id, enabled)
    if await binding(kb_id, rule) != ("ready", file_id):
        return stop("conflict", "查询期间规程发生变化，请重新查询。")
    return result
