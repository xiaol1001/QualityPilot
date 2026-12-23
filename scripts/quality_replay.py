"""在项目根目录运行 python scripts/quality_replay.py。仅使用本地文件和 Python 标准库。"""

import argparse
import json
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "backend/package/yuxi/qualitypilot/data"
# 单独加载规则文件，避免运行 yuxi/__init__.py 时启动项目所需的外部依赖。
MODULE = ROOT / "backend" / "package" / "yuxi" / "knowledge" / "quality_review.py"
review_candidates = runpy.run_path(str(MODULE))["review_candidates"]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def simulated_chunks() -> list[dict]:
    # 有意把相似型号和旧版放在正确文件前。此顺序与分数仅用于练习，不来自 Milvus。
    sources = [
        "QF_AX100S_D017_R01.md",
        "QF_AX100_D017_R01.md",
        "QF_AX100_D017_R02.md",
        "QF_AX100_D071_R01.md",
    ]
    return [
        {
            "content": (EXAMPLES / source).read_text(encoding="utf-8").strip(),
            "score": score,
            "metadata": {"source": source, "file_id": f"demo-file-{i}", "chunk_id": f"demo-chunk-{i}"},
        }
        for i, (source, score) in enumerate(zip(sources, [0.97, 0.93, 0.82, 0.74]), 1)
    ]


def read_candidates(path: Path) -> list[dict]:
    raw = load_json(path)
    if isinstance(raw, dict):
        if raw.get("status") == "failed":
            raise ValueError("上游报告检索失败，请先排查服务。")
        # query-test 直接返回列表。Agent 的 query_kb 通常返回带 results 的对象。
        raw = raw.get("results")
    if not isinstance(raw, list) or any(not isinstance(c, dict) for c in raw):
        raise ValueError("请输入检索测试的原始列表或包含 results 列表的 JSON 对象。")
    if len({str(c["kb_id"]) for c in raw if c.get("kb_id")}) > 1:
        raise ValueError("请逐个知识库回放，不要合并多个库的片段。")
    return raw


def main() -> None:
    parser = argparse.ArgumentParser(description="演示如何从候选片段中筛选适用规程。")
    parser.add_argument("--product", default="AX100", help="产品型号，留空请用 --product=")
    parser.add_argument("--defect", default="D017", help="缺陷码，例如 D071")
    parser.add_argument("--input", type=Path, help="从本地 JSON 文件读入原始检索结果")
    parser.add_argument("--drop-current", action="store_true", help="模拟缺少 AX100 D017 现行文件")
    args = parser.parse_args()
    if args.input and args.drop_current:
        parser.error("--drop-current 仅用于模拟数据。")
    try:
        catalog = load_json(EXAMPLES / "catalog.json")
        chunks = read_candidates(args.input) if args.input else simulated_chunks()
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.drop_current:
        chunks = [c for c in chunks if c["metadata"]["source"] != "QF_AX100_D017_R02.md"]

    print("数据来源：", "本地原始结果回放" if args.input else "离线模拟（排名、分数和 ID 为教学设定）")
    print(f"查询条件：{args.product or '未提供型号'} / {args.defect or '未提供缺陷码'}")
    for rank, chunk in enumerate(chunks, 1):
        meta = chunk.get("metadata")
        source = meta.get("source", "未知来源") if isinstance(meta, dict) else "未知来源"
        print(f"  #{rank}  {source}    分数 {chunk.get('score', '—')}")

    result = review_candidates(product=args.product, defect=args.defect, chunks=chunks, catalog=catalog)
    print(f"\n判断：{result['status']}  {result['reason']}")
    for item in result["evidence"]:
        print(f"保留：#{item['rank']}  {item['source']}  片段 {item['chunk_id']}")
        print(item["content"])


if __name__ == "__main__":
    main()
