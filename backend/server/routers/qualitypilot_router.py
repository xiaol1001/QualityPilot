"""QualityPilot 读接口及管理员显式启动的独立实验库导入。"""
import asyncio
import hashlib
from io import BytesIO
from time import perf_counter
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field

from server.utils.auth_middleware import get_admin_user, get_required_user
from yuxi.qualitypilot.domain import CATALOG, DOCS, check_examples, replay
from yuxi.qualitypilot.service import available, checked, live, manifest

qualitypilot = APIRouter(prefix="/qualitypilot", tags=["QualityPilot"])
_seed_lock = asyncio.Lock()


class RequestData(BaseModel):
    source: Literal["demo", "knowledge"]
    kb_id: str = Field(default="", max_length=80)
    product: str = Field(default="", max_length=32)
    defect: str = Field(default="", max_length=32)
    question: str = Field(min_length=1, max_length=400)
    mode: Literal["vector", "keyword", "hybrid"] = "vector"


class SampleSetup(BaseModel):
    template_id: str = Field(min_length=1, max_length=80)
    confirmed: Literal[True]


def demo_name(uid):
    suffix = hashlib.sha256(str(uid).encode("utf-8")).hexdigest()[:10]
    return f"QualityPilot-质检实验-{suffix}"


def unavailable():
    return HTTPException(403, "未获得该知识库的访问权限。")


@qualitypilot.get("/options")
async def options(user=Depends(get_required_user)):
    rows = await available(user.uid)
    return {"databases": [{"kb_id": r["kb_id"], "name": r["name"], "mine": r["name"] == demo_name(user.uid),
                           "can_template": bool(r.get("embedding_model_spec"))} for r in rows],
            "catalog": CATALOG, "can_create": user.role in {"admin", "superadmin"}}


@qualitypilot.get("/manifest/{kb_id}")
async def get_manifest(kb_id: str, user=Depends(get_required_user)):
    try:
        return {"rows": await manifest(user.uid, kb_id)}
    except PermissionError:
        raise unavailable() from None


@qualitypilot.post("/query")
async def query(body: RequestData, user=Depends(get_required_user)):
    start = perf_counter()
    question = body.question.strip()
    if not question:
        raise HTTPException(422, "请输入需要核对的问题。")
    if body.source == "demo":
        result = replay(body.product, body.defect, question)
    else:
        if not body.kb_id:
            raise HTTPException(422, "请选择知识库。")
        try:
            result = await live(uid=user.uid, kb_id=body.kb_id, product=body.product,
                                defect=body.defect, question=question, mode=body.mode)
        except PermissionError:
            raise unavailable() from None
        except Exception:
            raise HTTPException(503, "知识库暂不可用，请查看服务日志。") from None
    return {**result, "source_mode": body.source, "kb_id": body.kb_id if body.source == "knowledge" else "",
            "elapsed_ms": round((perf_counter() - start) * 1000, 1)}


@qualitypilot.get("/checks")
async def checks(user=Depends(get_required_user)):
    return check_examples()


@qualitypilot.post("/sample")
async def create_sample(body: SampleSetup, user=Depends(get_admin_user)):
    """只写入新建的独立实验库。模板库只读嵌入模型名，不复制文档或权限。"""
    from server.routers.knowledge_router import add_documents, create_database, upload_file
    from yuxi.repositories.knowledge_base_repository import KnowledgeBaseRepository

    try:
        await checked(user.uid, body.template_id)
    except PermissionError:
        raise unavailable() from None
    template = await KnowledgeBaseRepository().get_by_kb_id(body.template_id)
    if not template or template.kb_type != "milvus" or not template.embedding_model_spec:
        raise HTTPException(400, "所选库没有可复用的嵌入模型。")
    name = demo_name(user.uid)
    async with _seed_lock:
        prior = next((r for r in await available(user.uid) if r["name"] == name), None)
        if prior:
            return {"status": "exists", "kb_id": prior["kb_id"], "name": name}
        try:
            new = await create_database(
                database_name=name, description="虚构质检规程，仅供 QualityPilot 联调。",
                embedding_model_spec=template.embedding_model_spec, kb_type="milvus",
                additional_params={}, llm_model_spec=None,
                share_config={"access_level": "user", "user_uids": [str(user.uid)], "department_ids": []},
                current_user=user,
            )
        except HTTPException as exc:
            if exc.status_code == 409:
                raise HTTPException(409, "同名库已存在。请刷新库列表，不会覆盖已有库。") from None
            raise HTTPException(400, "创建实验库失败，请核实原库的嵌入模型是否仍可用。") from None
        kb_id = new["kb_id"]
        if kb_id == body.template_id:
            raise HTTPException(409, "无法确认新库标识，已停止导入。")
        paths, hashes, sizes = [], {}, {}
        try:
            for filename, data in DOCS.items():
                stream = UploadFile(file=BytesIO(data), filename=filename, size=len(data))
                try:
                    info = await upload_file(file=stream, kb_id=kb_id, current_user=user)
                finally:
                    await stream.close()
                path = info["file_path"]
                paths.append(path)
                hashes[path] = info["content_hash"]
                sizes[path] = info["size"]
            job = await add_documents(kb_id=kb_id, items=paths, current_user=user, params={
                "content_type": "file", "content_hashes": hashes, "file_sizes": sizes, "auto_index": True,
            })
        except Exception:
            raise HTTPException(503, "新库已创建，但导入未完成。请刷新列表，在实验库中核对并补传缺少的样例。") from None
    return {"status": job["status"], "task_id": job.get("task_id"), "kb_id": kb_id, "name": name}
