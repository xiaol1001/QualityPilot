# QualityPilot · 智能体与知识库平台

QualityPilot 面向制造业团队，支持把设备手册、工艺文件和交接记录整理成可检索的知识库。用户在同一个工作台里就能让智能体查阅多份资料、比较条款、调用工具，并根据回答中的引用核对原文。

[平台能力](#平台能力) · [本地运行](#本地运行) · [离线演示](#离线演示) · [Windows 部署与排障](docs/WINDOWS.md)

> **“A17 设备更换滤芯后，维修工单和交接记录分别要填哪些字段？”**
>
> 智能体可以分别检索维修规范和交接制度，把两组要求列在一起，并标出各自的出处。接着追问“哪些字段需要两边都填？”，就能在同一会话里继续核对。

## 平台能力

| 模块 | 使用方式 |
| --- | --- |
| 智能体工作台 | 选择模型，为不同任务配置提示词、知识库和工具。在多轮对话中查看工具调用过程，复杂任务可交给子智能体处理。 |
| 文档与知识库 | 上传 PDF、Office 文档或图片，完成解析和分块后，在「检索测试」中查看问题匹配到了哪些段落。 |
| 检索增强生成（RAG） | 用向量检索匹配近义表达，用 BM25 查找型号、编号等精确词项。可混合两路结果，再按需启用重排序。 |
| 知识图谱 | 从文档中抽取实体和关系，浏览关联节点。启用图谱检索后，可沿实体关系补充相关文档片段。 |
| 工具与扩展 | 通过 MCP 接入外部工具，用 Skills 保存可复用的任务步骤。智能体按任务需要加载技能、调用已启用的工具。 |
| 协作与评估 | 按部门或成员设置知识库访问范围。建立评估题集，在「RAG 评估」中比较不同检索配置的效果。 |

## 一次提问如何找到依据

文档入库时，系统先解析文件、切分文本并建立索引。对话时，智能体根据问题选择检索或调用工具，拿到结果后再决定是否需要补查。

```mermaid
flowchart TD
    U["用户提问与会话上下文"] --> A["智能体选择下一步"]
    A -->|查资料| K["在已授权且启用的知识库中检索"]
    A -->|执行任务| T["调用内置工具或 MCP 工具"]
    K --> R["读取文档片段与出处"]
    R --> A
    T -->|返回结果| A
    A -->|完成| O["生成回答，按需附上引用"]
```

### 技术实现

前端使用 Vue 3、Vite 和 Pinia。FastAPI 提供对话、知识库和工具接口，LangChain 与 LangGraph 负责智能体执行和会话状态管理。原始文件存入 MinIO，业务数据保存在 PostgreSQL，Milvus 负责向量与全文检索。

耗时的智能体任务可通过后台运行接口提交。ARQ 将任务写入 Redis 队列，由 Worker 执行。客户端可以通过 SSE 订阅进度，断线后按事件 ID 续读，也可以主动取消任务。

## 本地运行

本仓库提供应用页面、业务接口、智能体工具、离线示例和[本地组装脚本](scripts/assemble.py)。**完整平台源码需另行准备**，匹配版本、获取方式与环境要求见 [Windows 部署指南](docs/WINDOWS.md)。

### 启动完整平台

准备 Python 3.10+ 和 Docker Desktop。按部署指南取得指定版本的源码 ZIP，将它放在本仓库的上一级目录，命名为 `platform-source.zip`。首次安装时，在仓库根目录打开 PowerShell，逐行执行。

```powershell
python scripts/assemble.py "..\platform-source.zip"
Set-Location ..\QualityPilot-Local
python scripts/init_local.py
docker compose config --quiet
docker compose pull minio
docker compose up -d --build
docker compose ps
```

初始化脚本只用于新目录。已有部署请保留原来的 `.env` 和数据卷，两者都不要提交到仓库。

服务就绪后，打开[本地工作台](http://localhost:5173)，首次登录时创建管理员账号。也可访问 [API 健康检查](http://localhost:5050/api/system/health) 查看服务状态。

### 跑通第一次知识库问答

1. 按[模型配置说明](docs/WINDOWS.md)启用对话模型和嵌入模型。前者生成回答，后者把问题和文档转成可比较的向量。
2. 用管理员账号打开「智能体扩展 → 知识库」，新建 Milvus 知识库。将下面两段虚构资料分别保存为 Markdown 文件，上传并完成解析和入库。

   | 文件名 | 示例内容 |
   | --- | --- |
   | `维修规范.md` | A17 更换滤芯后，维修工单需填写设备编号、滤芯批次和更换时间。 |
   | `交接制度.md` | A17 完成维护后，交接记录需填写设备编号、更换时间和接班人。 |

3. 在「检索测试」中查询 `A17`，确认两份文件都能被找到。随后在智能体对话中启用该库，提出开头的问题，并要求逐项标注出处。
4. 继续询问两张表的共同字段。对照原文，答案应为 **设备编号** 和 **更换时间**。如果答案缺项，先检查检索结果，再查看对话中的工具调用记录。

## 离线演示

### 制造业案例 · 质检辅助复核

同一个缺陷码可能对应不同型号的表单。这个示例按型号、缺陷码和规程版本核对原文，帮助复核人员找到填写依据。产品是否合格仍由质检人员判定。

点击 **Code → Download ZIP**，解压后用浏览器打开 `demo/index.html`。使用默认的 `AX100` 和 `D017`，点「查表单」后按 Enter。再把型号改为 `AX100S`，保持缺陷码不变，重复查询。展开两次回答的「引用原文」，可以看到表单从 [QF-217](backend/package/yuxi/qualitypilot/data/QF_AX100_D017_R02.md) 变为 [QF-308](backend/package/yuxi/qualitypilot/data/QF_AX100S_D017_R01.md)。

演示使用虚构规程，在浏览器本地运行，无需账号、模型或 Docker。完整平台中，[网页接口](backend/server/routers/qualitypilot_router.py)和[智能体工具](backend/package/yuxi/qualitypilot/tool.py)共用[检索与核对逻辑](backend/package/yuxi/qualitypilot/service.py)。详见[流程与接口](docs/REVIEW.md)。

<details>
<summary>运行离线回放与测试</summary>

在本仓库根目录使用 Python 3.10+ 执行，无需安装额外依赖。

```powershell
python scripts/quality_replay.py
python scripts/quality_replay.py --drop-current
python tests/test_quality_review.py
python tests/test_qualitypilot.py
```

默认回放会选中现行规程。移除现行版本后，预期返回 `no_evidence`。两组测试覆盖筛选规则、权限变化、文件替换和检索超时等情况，实际知识库的检索效果需另外评估。

</details>

---

[部署与排障](docs/WINDOWS.md) · [安全说明](SECURITY.md) · [第三方声明](NOTICE.md) · 维护者 [@xiaol1001](https://github.com/xiaol1001)
