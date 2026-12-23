"""通过当前 KnowledgePilot 工具注册表暴露只读质检查询，不增加默认知识库权限。"""
from langgraph.prebuilt.tool_node import ToolRuntime
from pydantic import BaseModel, Field

from yuxi.agents.toolkits.registry import tool


class QualityInput(BaseModel):
    question: str = Field(min_length=1, max_length=400, description="用户的质检规程问题，保留型号和缺陷码")
    product: str = Field(default="", max_length=32, description="产品型号，缺失时留空，禁止自行猜测")
    defect: str = Field(default="", max_length=32, description="缺陷码，缺失时留空")
    kb_id: str = Field(default="", max_length=80, description="当前会话已授权的实验库 ID。只有一个实验库时可省略")


@tool(category="buildin", tags=["质检", "知识库"], display_name="质检规程复核", args_schema=QualityInput)
async def quality_review_lookup(question: str, runtime: ToolRuntime, product: str = "",
                                defect: str = "", kb_id: str = "") -> dict:
    """查询 QualityPilot 的 AX100 系列质检规程，返回核实的摘录及来源。
    只在 status=answer 时引用 answer 和 source。缺信息时追问，其余状态展示 reason，
    不能用通用检索绕开版本校验，不能编造答案。用户换产品时请按新条件重查。
    """
    from yuxi.agents.backends.knowledge_base_backend import resolve_visible_knowledge_bases_for_context
    from .domain import scope
    from .service import live

    if not getattr(getattr(runtime, "context", None), "uid", None):
        return {"status": "unavailable", "reason": "没有可用的会话身份。"}
    try:
        _, error = scope(product, defect, question)
        if error:
            return error
        context = runtime.context
        rows = await resolve_visible_knowledge_bases_for_context(context)
        enabled = {item["kb_id"] for item in rows if item.get("kb_id")}
        if not kb_id:
            demo = [row for row in rows if str(row.get("name", "")).startswith("QualityPilot-")]
            if len(demo) != 1:
                return {"status": "clarify", "reason": "请在会话启用一个质检实验库，或指定已启用的库。",
                        "options": [{"name": r.get("name"), "kb_id": r.get("kb_id")} for r in demo]}
            kb_id = demo[0]["kb_id"]
        result = await live(uid=context.uid, kb_id=kb_id, product=product, defect=defect,
                            question=question, enabled=enabled)
        if result["status"] != "answer":
            return {"status": result["status"], "reason": result["reason"]}
        item = result["evidence"][result["citation"]]
        return {"status": "answer", "answer": result["answer"], "kb_id": kb_id,
                **{key: item[key] for key in ("source", "revision", "file_id", "chunk_id")}}
    except PermissionError:
        return {"status": "unavailable", "reason": "该库不可访问或未在会话启用。"}
    except Exception:
        return {"status": "service_error", "reason": "质检服务暂时不可用。"}
