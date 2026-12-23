# QualityPilot · 制造业质检辅助复核

**同一缺陷码，换一个型号，复核表单可能就变了。** QualityPilot 根据产品型号、缺陷码和规程版本筛选证据，返回表单、附件或流转要求，并附上可核对的原文。

[离线演示文件](demo/index.html) · [查询流程与接口](docs/REVIEW.md) · [Windows 本地部署与排障](docs/WINDOWS.md) · [数据与凭据](SECURITY.md)

## 先试一个容易选错的例子

点击仓库上方 **Code → Download ZIP**，解压后用 Edge 或 Chrome 打开 `demo/index.html`。选「查表单」后按 Enter，展开「引用原文」。再切换型号，比较结果。演示页在浏览器本地计算，无需注册或配置模型。

| 查询条件 | 问题 | 预期结果 |
| --- | --- | --- |
| AX100 · D017 | 应填写哪张表？ | [现行 R02](backend/package/yuxi/qualitypilot/data/QF_AX100_D017_R02.md) 指定 **QF-217**，旧版 R01 已停用 |
| AX100S · D017 | 应填写哪张表？ | 该型号使用 [QF-308](backend/package/yuxi/qualitypilot/data/QF_AX100S_D017_R01.md) |
| AX100 · D017 | 必须在几小时内完成？ | 规程没有时限，提示依据不足 |
| AX100S · D071 | 能交给包装复核组吗？ | 目录缺少这一组合，不能沿用 AX100 的要求 |

样例中的产品、缺陷码和规程均为虚构。演示只检查资料和出处，不判断产品合格与否，也不作放行决定。

## 它怎样判断一段检索结果能不能用

在离线回放中，四个候选的相似度由样例预设。排第一的属于相似型号，排第二的来自停用规程，**第三条才是 AX100 / D017 的现行版本**。可以移除这条，观察系统如何处理证据不足。

```powershell
python scripts/quality_replay.py
python scripts/quality_replay.py --drop-current
```

有 Python 3.10 或更新版本即可。第一条命令保留第 3 个候选，第二条返回 `no_evidence`。这里的分数、排序和片段 ID 只用于演示。

## 三种运行方式

| 方式 | 能验证什么 | 依赖 |
| --- | --- | --- |
| [浏览器演示](demo/index.html) | 查询、切换型号、查看出处、运行 12 道样例题 | 浏览器 |
| [Python 回放](scripts/quality_replay.py) | 查看候选排序、筛选逻辑、缺失现行版本的处理 | Python 标准库 |
| [本地集成](docs/WINDOWS.md) | 登录、真实知识库检索、权限与原文复核、Agent 只读工具 | 匹配版本的 KnowledgePilot 源码、Docker Compose，按需配置嵌入与对话模型 |

## 代码入口

| 模块 | 实现 |
| --- | --- |
| 规程筛选 | [候选筛选](backend/package/yuxi/knowledge/quality_review.py) 依据[规程目录](backend/package/yuxi/qualitypilot/data/catalog.json)排除相近型号、停用版本和不可追溯片段 |
| 证据核对 | [校验与摘录](backend/package/yuxi/qualitypilot/domain.py) 处理条件冲突、核对文件与正文，从证据中摘录原句 |
| 检索与权限 | [知识库适配](backend/package/yuxi/qualitypilot/service.py) 支持向量、BM25 和混合检索，查询前后核对授权及文件状态 |
| 应用接入 | [FastAPI 路由](backend/server/routers/qualitypilot_router.py) 和 [Agent 工具](backend/package/yuxi/qualitypilot/tool.py) 共用复核逻辑 |
| 界面 | [Vue 质检页](web/src/views/QualityPilotView.vue) 与[复核对话组件](web/src/qualityPilot/ReviewChat.vue) 展示版本、原文与异常状态 |

## 测试

在仓库根目录依次运行。两组测试使用标准库，可离线执行。

```powershell
python tests/test_quality_review.py
python tests/test_qualitypilot.py
```

前一组有 14 项规则测试，后一组有 22 项本地与模拟服务测试，含查询中途撤销权限、文档被替换、检索超时等情形。演示页的「自检」覆盖 12 道固定题。实际检索效果需单独评测，固定题通过率不能代表产线准确率。

## 集成范围

本仓库提供 QualityPilot 质检模块、演示和本地组装工具。完整应用沿用 [KnowledgePilot](https://github.com/sunrise927/KnowledgePilot) 的工作台、用户管理和知识库基础设施。原项目源码由部署者另行取得，版本要求见[部署文档](docs/WINDOWS.md)。[项目来源与第三方声明](NOTICE.md)列出了组件范围。

维护者 [@xiaol1001](https://github.com/xiaol1001)
