"""Create the first local development configuration. Never read, replace or print a user's keys."""
import os
import secrets
from pathlib import Path


def initialize(root: Path) -> None:
    if not (root / "docker-compose.yml").is_file():
        raise SystemExit("当前为质检模块仓库。演示无需初始化。完整部署请先按 docs/WINDOWS.md 生成独立目录。")
    env = root / ".env"
    if env.exists() or env.is_symlink():
        raise SystemExit("已有 .env，未覆盖。修改模型配置请直接编辑本地 .env。")
    volumes = root / "docker" / "volumes"
    if volumes.is_symlink() or (volumes.exists() and any(volumes.iterdir())):
        raise SystemExit("检测到已有数据卷。为避免旧数据库与新口令不匹配，请恢复原配置或换空目录。")
    values = {
        "JWT_SECRET_KEY": secrets.token_hex(32),
        "YUXI_INSTANCE_ID": "instance-" + secrets.token_hex(16),
        "POSTGRES_USER": "qp_" + secrets.token_hex(6),
        "POSTGRES_PASSWORD": secrets.token_hex(24),
        "NEO4J_PASSWORD": secrets.token_hex(24),
        "MINIO_ACCESS_KEY": "qp" + secrets.token_hex(9),
        "MINIO_SECRET_KEY": secrets.token_hex(20),
        "DEEPSEEK_API_KEY": "",
        "SILICONFLOW_API_KEY": "",
        "TAVILY_API_KEY": "",
    }
    body = "".join(f"{name}={value}\n" for name, value in values.items())
    fd = os.open(env, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="ascii", newline="\n") as stream:
        stream.write(body)
    print("已在本机生成 .env。模型密钥留空，请自行按需填写。请妥善保管，勿上传或截图。")


if __name__ == "__main__":
    initialize(Path(__file__).resolve().parents[1])
