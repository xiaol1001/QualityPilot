# 在 Windows 上运行 QualityPilot

**只想看质检结果时，打开解压目录下的 `demo/index.html` 即可。** 以下步骤适用于需要登录、调用模型、连接 Milvus 和测试 Agent 工具的完整本地应用。网页由本机 Docker 启动，发布 GitHub 仓库不会把电脑变成服务器。

## 1　确认当前拿到的目录

| 根目录中有什么 | 从哪里开始 |
| --- | --- |
| 有 `docker-compose.yml`、`backend`、`web` 和 `scripts/init_local.py` | 已是本地集成版，直接到第 2 步 |
| 有 `integration/recipe.json` 和 `scripts/assemble.py` | 这是质检模块仓库，按下面步骤组装本地副本 |
| 以前就在使用，已有 `.env` 或 `docker/volumes` | 这是已有部署。保留原样，另建干净目录。两个版本不要同时占用相同端口 |

### 从模块仓库组装

需要 Python 3.10+ 和有权使用的 [KnowledgePilot](https://github.com/sunrise927/KnowledgePilot) 原始源码 ZIP。适配提交为 `6763df82a11ccb9cfa8c1ffb5142099116750a58`，可以在上游仓库定位到该提交后选择 **Code → Download ZIP**。获取受限或版本不同的情况下，仍可使用离线演示与规则测试。

将上游源码压缩包放在仓库外的同级目录，文件名设为 `KnowledgePilot-main.zip`。在 VS Code 打开质检模块仓库，打开 PowerShell 终端运行。

```powershell
python scripts/assemble.py "..\KnowledgePilot-main.zip"
```

成功后打开新建的同级目录 `QualityPilot-Local`，后续命令均在该目录执行。组装脚本核对指定源码内容，只复制清单内的文件，不会执行压缩包内的程序。遇到版本不符、已有数据或输出目录已存在，会停止操作。若希望保留另一份本地副本，可用 `--out "..\QualityPilot-Local-2"` 指定其他新目录。

## 2　检查 Windows 环境

安装并打开 [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)，使用 WSL 2 和 Linux 容器。使用较新的 Docker Engine 和 Compose。宿主机 Python 只负责初始化和离线测试，后端依赖由 Docker 构建。

```powershell
Test-Path .\docker-compose.yml
python --version
wsl --version
docker version
docker compose version
```

第一条应返回 `True`。看到 Docker 的 `Server` 信息再继续。若当前电脑已启动过另一份同端口工程，请先处理完正在运行的任务，再到**旧工程目录**执行 `docker compose stop`。本地演示和 GitHub 发布无需停服务。

## 3　首次生成配置并启动

仅在全新目录执行。每行成功后再执行下一行。

```powershell
python scripts/init_local.py
docker compose config --quiet
docker compose pull minio
docker compose up -d --build
docker compose ps
```

初始化会在本机生成 `.env`，包含随机登录签名密钥、实例编号、PostgreSQL、Neo4j 和 MinIO 凭据。脚本不会覆盖已有配置，不会把凭据打印到终端。模板 `.env.example` 保持空白。模型密钥按需填写，可先试样例回放。

看到 `api` 为 `healthy`、`web` 和 `worker` 运行后，访问 [工作台](http://localhost:5173) 和 [API 健康检查](http://localhost:5050/api/system/health)。首次进入登录页时自行创建超级管理员，手机号可以留空。没有预置账号或通用密码。请妥善保管本机配置，重建服务时需要与数据卷匹配。

## 4　按照使用场景配置

| 想使用的功能 | 需要准备什么 |
| --- | --- |
| 样例回放 | 登录后打开[质检复核](http://localhost:5173/quality)，选择「样例回放」，用 AX100 / D017 查表单，展开 R02 核对 QF-217 |
| 智能体对话 | 在本地 `.env` 填入所选供应商的 Key，重建服务，在「智能体管理 → 模型供应商」启用对应模型，创建新对话并选择这个分组 |
| 真实知识库 | 配置可用的嵌入模型。先在「智能体扩展 → 知识库」新建有嵌入配置的 Milvus 库，再到「质检复核 → 真实知识库 → 创建实验库」，选择来源并确认 |
| Agent 查规程 | 在智能体配置中启用「质检规程复核」工具和目标实验库，新开对话并要求调用工具。核查记录中是否实际出现 `quality_review_lookup` |

DeepSeek 官方对话模型对应 `DEEPSEEK_API_KEY`。如果从 SiliconFlow 分组选模型，使用 `SILICONFLOW_API_KEY`。对话模型接通只验证了聊天链路，入库和向量检索还需要嵌入服务。真实服务可能计费。首次用实验库只导入四份虚构规程，等待「4 / 4 已核对」再查，详见[复核说明](REVIEW.md)。

修改本地 `.env` 后执行以下命令，让 API 和 Worker 重新读取配置。

```powershell
docker compose up -d --no-deps --no-build --force-recreate api worker
```

## 5　常见故障

| 现象 | 建议操作 |
| --- | --- |
| PowerShell 找不到 `docker` | 完成 Docker Desktop 安装，完全退出并重新打开 VS Code。若安装器提示虚拟机平台权限不足，可由管理员启用所需 Windows 功能，按提示重启 |
| 只有 Client，出现 `WSL needs updating` | 运行 `wsl --status`、`wsl --update`。若旧版不支持或下载返回 403，从[微软 WSL 发布页](https://github.com/microsoft/WSL/releases)选与 CPU 匹配的稳定 MSI，安装后重开 Docker Desktop |
| 旧版提示 `pull access denied for minio/minio` | 这个版本已改用 `milvusdb/minio:RELEASE.2024-12-18T13-15-44Z`。先单独执行 `docker compose pull minio`，遇到多条 Interrupted 时先看第一条失败原因 |
| `failed to fetch anonymous token` 或 `auth.docker.io:443` 超时 | 检查 Docker Desktop 的网络和代理设置。分别尝试下方基础镜像拉取命令，确定失败的是哪一项。换镜像源前核对来源和版本 |
| 5173 打不开、API 未就绪 | 先查 `docker compose ps`，再在本机看 `docker compose logs --tail 60 api worker web`。若端口被占用，核对旧工程是否仍在运行 |
| `Missing credentials` 或提到 `OPENAI_API_KEY` | 先核对实际模型分组、环境变量名和容器是否已重建。兼容接口的错误文本可能提到 OpenAI。若默认模型仍在 SiliconFlow，先在系统设置中更换默认对话模型 |
| 质检接口 404 | 确认在集成版目录启动，`LITE_MODE` 应关闭。轻量模式会跳过知识库和质检接口 |
| 规程显示内容变化或未就绪 | 核对文件名、原文和入库状态。保留 UTF-8 和原换行，避免重复上传同名文件。真实检索没有结果时会提示原因 |
| 重建后数据库拒绝连接 | 核对原有 `.env` 与原有数据卷是否属于同一次初始化。不要给已有数据库重新随机生成一套口令 |

```powershell
docker pull python:3.13-slim
docker pull node:24-slim
docker pull node:24-alpine
docker pull ghcr.io/astral-sh/uv:0.11.26
```

日常暂停用 `docker compose stop`，恢复用 `docker compose start`。修改代码或构建配置后按需再执行 `docker compose up -d --build`。保留 `docker/volumes`，勿将删卷当作常规排障操作。

此配置面向受信任的本地环境。宿主机仅将 5173、5050、9000 映射到 127.0.0.1，容器间使用内部网络。沙箱管理服务需要访问 Docker 套接字。请阅读[安全说明](../SECURITY.md)，不要把开发环境直接暴露到公网。

[Windows 安装 WSL](https://learn.microsoft.com/zh-cn/windows/wsl/install) · [Compose 配置检查](https://docs.docker.com/reference/cli/docker/compose/config/) · [Docker 端口发布](https://docs.docker.com/engine/network/port-publishing/) · [Milvus 对象存储配置](https://milvus.io/docs/v2.5.x/configure_minio.md)
