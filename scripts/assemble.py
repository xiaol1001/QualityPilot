"""Build a fresh, local-only checkout from a verified KnowledgePilot ZIP and this add-on.

No downloads, package installation, code execution from the archive or reading .env.
Only named, hash-checked source files are used. Never extract the whole ZIP.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import tempfile
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
MAX_FILE = 12 * 1024 * 1024
MAX_TOTAL = 40 * 1024 * 1024


def safe_name(name: str) -> str:
    p = PurePosixPath(name)
    if (not p.parts or p.is_absolute() or p.as_posix() != name or ".." in p.parts
            or ":" in name or "\\" in name or any(part.rstrip(" .") != part for part in p.parts)):
        raise ValueError("文件清单含有异常路径。")
    if (any(part in {".git", ".backup", "volumes", "__pycache__", "node_modules"}
            for part in p.parts) or (p.name.startswith(".env") and p.name != ".env.example")
            or p.name.endswith((".env", ".log", ".pem", ".sqlite", ".db", ".key"))):
        raise ValueError("已拦截本机配置或数据路径。")
    return name


def upstream(archive: Path, recipe: dict) -> dict[str, bytes]:
    files = {}
    message = ("源码版本不匹配。请使用部署前的原始 ZIP，目标提交为 " + recipe["revision"]
               + "。不要使用有 .env 或数据卷的部署备份。")
    with ZipFile(archive) as z:
        entries = z.infolist()
        roots = {e.filename[:-len("docker-compose.yml")] for e in entries
                 if e.filename.endswith("/docker-compose.yml") or e.filename == "docker-compose.yml"}
        if len(roots) != 1 or len(entries) > 1500:
            raise ValueError(message)
        root = roots.pop()
        if any(PurePosixPath(e.filename).name == ".env" or "/docker/volumes/" in e.filename
               or "/.git/" in e.filename or "/.backup/" in e.filename for e in entries):
            raise ValueError(message)
        if len(entries) != len(set(z.namelist())):
            raise ValueError("压缩包存在重复路径，已停止。")
        total, digest = 0, hashlib.sha256()
        for name in sorted(recipe["inputs"]):
            entry = z.getinfo(root + safe_name(name))
            total += entry.file_size
            if entry.file_size > MAX_FILE or total > MAX_TOTAL or entry.external_attr >> 28 == 10:
                raise ValueError(message)
            data = z.read(entry)
            digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
            files[name] = data
        if digest.hexdigest() != recipe["tree_digest"]:
            raise ValueError(message)
    return files


def assemble(archive: Path, out: Path) -> None:
    if out.exists() or out.is_symlink() or out.is_relative_to(ROOT):
        raise ValueError("输出必须在当前仓库外，请使用尚不存在的新目录。")
    if not out.parent.is_dir():
        raise ValueError("请先创建目标目录的父目录。")
    recipe = json.loads((ROOT / "integration/recipe.json").read_text(encoding="utf-8"))
    files = upstream(archive, recipe)
    files["docs/UPSTREAM.md"] = files.pop("README.md")
    for name, edits in recipe["edits"].items():
        lines = files[name].decode("utf-8").splitlines(keepends=True)
        boundary = len(lines)
        for start, end, new in reversed(edits):
            if not 0 <= start <= end <= boundary:
                raise ValueError("集成清单行号异常。")
            lines[start:end] = [new]
            boundary = start
        files[name] = "".join(lines).encode("utf-8")
    for name in [*recipe["additions"], "README.md"]:
        local = ROOT / safe_name(name)
        if local.resolve() != local or name in files:
            raise ValueError("新增文件路径冲突或存在链接。")
        if name == "README.md":
            local = ROOT / "integration/LOCAL.md.in"
        files[name] = local.read_bytes()
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".qp-") as staging:
        staged = Path(staging) / "source"
        for name, raw in files.items():
            target = staged / safe_name(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        if out.exists() or out.is_symlink():
            raise ValueError("目标目录已存在。")
        os.rename(staged, out)
    print("已生成独立本地工程，共", len(files), "个文件。未启动 Docker，未生成密钥。")
    print("下一步请在新目录中打开 README.md。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="从匹配的 KnowledgePilot 原始源码 ZIP 组装本地开发版")
    parser.add_argument("archive", type=Path, help="合法取得的未部署源码 ZIP")
    parser.add_argument("--out", type=Path, default=ROOT.parent / "QualityPilot-Local")
    args = parser.parse_args()
    try:
        if args.out.is_symlink():
            raise ValueError("目标目录不能是链接。")
        assemble(args.archive.resolve(strict=True), args.out.resolve())
    except (BadZipFile, OSError, ValueError, KeyError, RuntimeError) as error:
        raise SystemExit(f"组装停止，原工程保持不变。{error}") from None
