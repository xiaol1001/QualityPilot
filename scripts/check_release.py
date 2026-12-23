"""First-import check for the GitHub source folder. Run before the first commit.

Compares paths and file contents with the distribution manifest. No upload or write.
Local-only files must stay outside the repository even if .gitignore hides them.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "integration/distribution.json"


def main() -> int:
    if not (ROOT / MANIFEST).is_file():
        print("找不到首发清单，请重新核对 GitHub 版目录。")
        return 1
    expected = json.loads((ROOT / MANIFEST).read_text(encoding="utf-8"))
    found = set()
    invalid = []
    todo = [ROOT]
    while todo:
        for p in todo.pop().iterdir():
            if p == ROOT / ".git":
                continue
            if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
                invalid.append("link")
                continue
            if p.is_dir():
                if p.name == "__pycache__":
                    continue
                todo.append(p)
                continue
            name = p.relative_to(ROOT).as_posix()
            if name == MANIFEST:
                continue
            found.add(name)
            if name not in expected:
                continue  # Never read unknown files, such as a private configuration.
            if not p.is_file() or p.stat().st_size > 2_000_000:
                invalid.append(name)
                continue
            content = p.read_bytes().replace(b"\r\n", b"\n")
            if hashlib.sha256(content).hexdigest() != expected[name]:
                invalid.append(name)
    lost = set(expected) - found
    extra = found - set(expected)
    if invalid or lost or extra:
        print(f"与首发版本不同。缺少 {len(lost)} 个，多出 {len(extra)} 个，改变或链接 {len(invalid)} 个。")
        if lost:
            print("缺少的发布文件", ", ".join(sorted(lost)[:6]))
        if invalid:
            print("已改变的发布文件", ", ".join(sorted(invalid)[:6]))
        print("首次提交前请用干净副本复核。不会读取额外文件的内容。")
        return 1
    print(f"首发文件核对通过，共 {len(expected) + 1} 个文件（含清单）。")
    print("仅核对本地文件。提交前还需检查 GitHub Desktop 的 Changes 和 History。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError):
        raise SystemExit("无法读取发布文件或清单，已停止。") from None
