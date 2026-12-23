# 来源与组件范围

- **QualityPilot** 质检模块由 [@xiaol1001](https://github.com/xiaol1001) 维护，包含适用规程筛选、证据校验、知识库适配、Agent 工具、质检界面、四份虚构规程和离线测试。
- **上游应用** 为 [sunrise927/KnowledgePilot](https://github.com/sunrise927/KnowledgePilot)。完整本地应用沿用其用户管理、工作台、模型接入、异步任务、沙箱和知识库等能力。适配基线为原始 ZIP 记录的提交 `6763df82a11ccb9cfa8c1ffb5142099116750a58`。本地组装后，上游自述保存在 `docs/UPSTREAM.md`。
- **离线演示** 内嵌 Vue 3.5.22 运行时，Vue 的 MIT 许可及版权声明保留在 `demo/index.html`。详见 [Vue 许可证](https://github.com/vuejs/core/blob/v3.5.22/LICENSE)。
- **许可范围** 适配基线的根目录未附整仓许可证。CLI 子包中的许可字段仅能说明该子包的情况。本仓库不代上游授予任何权利。获取、使用和分发相关组件前，请核对相应授权，并保留第三方声明。
