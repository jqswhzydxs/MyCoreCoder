# CoreCoder 智能编程助手

基于开源 CoreCoder 二次开发，面向本地代码仓库问答与编码任务，重点完善**模型输出治理、仓库混合检索和任务断点恢复**，并提供项目长期记忆与 MCP 知识服务接入。

[项目背景](#项目背景) · [二次开发职责](#二次开发职责与开源边界) · [核心设计](#核心设计) · [快速开始](#快速开始) · [验证与复现](#验证与复现) · [完整文档](文档/文档导航.md)

**技术栈：** Python、OpenAI 兼容 API、LangChain、LangGraph、RAG、SQLite / FTS5、Chroma、MCP SDK、pytest。

## 项目背景

在代码仓库场景中，仅把问题发给大模型还不够：模型需要读取当前源码、遵守项目约束，并在多轮工具调用中正确处理失败与中断。本项目围绕以下问题展开：

| 场景中的问题 | 本项目的处理方式 |
| --- | --- |
| 自然语言问题与函数名、错误信息等代码标识符难以同时匹配 | 结合 FTS5 关键词检索与 Chroma 向量检索，通过 RRF 融合排名 |
| 模型返回的 JSON 格式错误，或引用了不存在的证据 | 版本化 Prompt、结构化校验、引用校验与有限修复 |
| 会话切换后需要重复说明项目偏好，旧偏好又可能干扰新任务 | 使用按项目隔离的长期记忆，支持审核、改写、删除与过期管理 |
| 长任务中断后从头执行，可能重复调用模型或修改文件 | 使用 LangGraph、SQLite 检查点、稳定任务身份和工具回执恢复执行 |
| 模型声称完成，但文件修改或测试结果不符合要求 | 由验证器根据文件状态、命令退出码和测试结果判断完成状态 |

选择 CoreCoder 作为基础，是因为它的 Agent 主循环和工具调用路径清晰，适合在保留原有编码能力的同时，研究和实现检索、模型治理及执行可靠性。项目以本地 CLI 和 Python API 为主要入口，提供可复现的离线演示。

典型使用场景包括：根据当前源码回答“某个模块如何工作”，执行文件修改并验证结果，以及在任务中断后继续执行已有工作流。

## 二次开发职责与开源边界

### 上游提供的能力

本项目基于 [he-yufeng/CoreCoder](https://github.com/he-yufeng/CoreCoder) 的 **0.8.0** 版本，二次开发基点为提交 [`bd64cfe7ad2789fa0ab1b3a689ad160567b5cdb0`](https://github.com/he-yufeng/CoreCoder/commit/bd64cfe7ad2789fa0ab1b3a689ad160567b5cdb0)。

上游已具备基础 Agent 工具调用循环、模型接口、文件与 Shell 工具、上下文压缩、权限确认、hooks、终端交互、会话、基础 MCP 客户端以及文件级 checkpoint / undo。这些是本项目复用的基础。

### 本人的二次开发工作

我的工作重点是模型治理、仓库 RAG 和可恢复工作流，围绕这些模块进行设计、实现与集成、异常场景排查及离线验证；项目记忆和知识 MCP 服务作为配套能力接入。

| 工作方向 | 具体职责与实现 | 源码入口 |
| --- | --- | --- |
| **模型输出治理** | 使用 LangChain 组织版本化 Prompt，结合 Pydantic Schema 与业务规则校验输出；格式或引用错误最多修复一次，初始请求与修复共享调用次数及 Token 预算 | [Prompt 注册](corecoder/prompts/registry.py)、[结构化调用链](corecoder/integrations/langchain_bridge.py)、[模型网关](corecoder/integrations/model_gateway.py) |
| **仓库混合检索** | 构建 FTS5 与 Chroma 双路检索及 RRF 融合；通过内容哈希实现增量索引与向量复用，为答案提供文件路径、行范围和源码版本信息 | [索引构建](corecoder/knowledge/indexer.py)、[排名融合](corecoder/knowledge/retriever.py)、[引用校验](corecoder/knowledge/citations.py) |
| **工作流断点恢复** | 使用 LangGraph 编排高层阶段，以 SQLite 保存检查点；结合稳定任务身份、子运行映射、幂等回执和文件哈希对账，复用已完成步骤并处理副作用状态不明的情况 | [图工作流](corecoder/workflows/graph.py)、[运行时桥接](corecoder/workflows/runtime_bridge.py)、[运行存储](corecoder/run_store.py) |
| 项目长期记忆 | 使用 SQLite 保存项目偏好与候选经验，支持审核、跨会话召回、改写、删除和过期清理，防止其他项目及失效记忆进入当前上下文 | [记忆服务](corecoder/memory/service.py)、[记忆策略](corecoder/memory/policy.py) |
| MCP 知识服务 | 基于 MCP SDK 暴露 `knowledge_search`、`knowledge_get_chunk` 两个只读工具，供 Agent 和独立客户端复用；处理同步与异步桥接、超时取消及子进程回收 | [MCP 服务](corecoder/mcp_servers/knowledge.py)、[SDK 桥接](corecoder/integrations/mcp_sdk_bridge.py) |

此外，本分支增加了结构化运行状态、工具契约与调度、运行预算、Trace、外部证据验证和可干预 Runtime，作为上述功能的执行与观测基础。相关设计见[模块设计](文档/模块设计/设计索引.md)与[运行时协议](文档/运行架构/可干预运行时协议.md)。

Python 包名与命令继续使用 `corecoder`；部分历史材料中的 **ReliableCoder** 指本分支的可靠性改造层。上游作者信息、Git 历史与 MIT 许可证予以保留。

## 整体架构

```mermaid
flowchart TD
    U[用户问题或编码任务] --> E[CLI / Python API]
    E --> G[LangGraph 高层工作流 · 可选]
    G --> K[仓库检索与项目记忆]
    K --> P[版本化 Prompt / 输出校验 / 模型网关]
    P --> Q[带源码引用的回答]
    G --> A[编码 Agent]
    E --> A
    A --> T[参数、权限与预算检查 / 工具调度]
    T --> V[文件与测试证据验证]
    V --> R[结构化任务结果]
    G -. 阶段检查点 .-> C[(SQLite 工作流存储)]
    A -. 工具回执与运行状态 .-> S[(SQLite RunStore)]
```

LangGraph 负责检索、记忆召回、规划、回答或执行等高层阶段；编码工具继续由原 Agent 及其可靠性扩展执行。基础 Agent 可以直接使用，高层工作流按需启用。

## 核心设计

### 1. 模型输出经过校验后才能进入执行流程

Prompt 按模板 ID、版本和内容哈希管理。模型输出先通过字段、类型等结构校验，再检查引用是否属于当前证据集合。可修复错误最多触发一次修复请求；仍不合规时明确失败，修复过程与首次调用共用预算。

模型负责提出计划和工具调用请求，应用程序负责校验与执行。输出格式正确、引用存在和任务实际完成分别判断。

### 2. 混合检索兼顾自然语言与代码标识符

FTS5 适合函数名、类名、配置项和错误信息等精确匹配，Chroma 负责向量检索。两路结果使用 RRF 按排名融合，避免直接相加不同量纲的原始分数。

索引记录文件哈希、片段行范围和快照身份；未变化的内容可复用向量，文件重命名后更新路径与引用。回答前后检查源码新鲜度，避免继续引用已变化的文件。关键词模式可以完全在本地运行；语义及混合检索需要配置 Embedding 服务。

### 3. 项目记忆有独立的生命周期

显式确认的偏好可以跨会话复用，模型自动提取的经验先进入候选状态，审核后再启用。召回时过滤其他项目、已删除、被替代和过期的记录。

记忆用于补充历史约束，当前源码仍是仓库问答的事实依据。

### 4. 恢复任务时同时检查步骤记录与实际副作用

仅保存图检查点无法覆盖“文件已经修改，但成功回执尚未保存”的故障窗口。因此，高层工作流使用稳定身份绑定原始输入和可信配置，底层运行时保存工具回执，并对支持的文件写入进行哈希对账。

已完成步骤直接复用；同一终态运行再次恢复时直接读取结果。对于 Bash、外部 MCP 等无法确认是否完成的非幂等操作，保守进入 `UNKNOWN`，等待状态核查或人工处理。恢复继续使用原有预算和截止时间。

### 5. 完成状态由执行证据决定

`Agent.run()` 返回结构化状态、退出原因和验证证据，`Agent.chat()` 保留兼容接口。验证器检查文件内容或可信配置提供的测试命令，证据满足条件后才能进入 `VERIFIED`。

运行过程支持事件流、Trace、暂停、继续、取消以及安全点上的补充指令，便于观察和干预长任务。

## 快速开始

基础 Agent 支持 Python 3.10+，知识检索、图工作流和 MCP 扩展要求 Python 3.11+。体验完整功能建议使用 Python 3.12。以下命令均在仓库根目录执行。

### 安装

```bash
git clone https://github.com/jqswhzydxs/MyCoreCoder.git
cd MyCoreCoder
python -m venv .venv
```

激活虚拟环境：

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

安装完整演示与测试所需依赖：

```bash
python -m pip install -e ".[dev,knowledge,graph,mcp]"
```

只体验基础可靠性演示时，可安装 `.[dev]`。依赖安装需要下载软件包；下面的离线演示在运行时使用模型替身，无需 API Key，也不调用付费模型。

### 运行离线演示

```bash
# 模型接口、Prompt、检索、记忆、图工作流与 MCP 的完整链路
python -m examples.full_stack_demo

# 模拟“文件已修改、回执未保存”时崩溃，恢复后验证结果
python -m examples.reliablecoder_demo

# 运行中的事件观察、补充指令与安全点重规划
python -m examples.steerable_agent_demo
```

完整链路演示会实际使用 SQLite、FTS5、Chroma、LangChain、LangGraph 与 MCP；模型响应和向量由固定替身提供。演示检查记忆变更是否进入请求上下文、源码更新后引用是否刷新，以及恢复时是否复用已完成结果。

可靠性演示会在临时工作区创建带错误的文件，执行修改、注入中断、恢复任务，再真实运行 pytest 验证。更多示例见[离线演示指南](文档/使用指南/离线演示指南.md)。

### 在当前仓库进行本地检索

```bash
# 预览索引范围
python -m corecoder knowledge index --root . --dry-run

# 本地关键词建索引、检索与问答流程演示
python -m corecoder knowledge index --root . --mode lexical
python -m corecoder knowledge search RunStore --root . --mode lexical
python -m corecoder ask "RunStore 如何恢复任务？" --root . --mode lexical --offline-fixture --sources
```

`lexical` 建索引与搜索不需要 Embedding 服务。`--offline-fixture` 用于演示问答流程；真实答案生成需要配置 Chat，真实语义检索还需要独立配置 Embedding。接入说明见[完整链路运行与验收](文档/使用指南/完整链路运行与验收.md)及 [Embedding 配置示例](examples/embedding-bailian.example.toml)。

启动绑定当前仓库的只读知识 MCP 服务：

```bash
python -m corecoder mcp serve-knowledge --root . --mode lexical
```

客户端配置可参考 [knowledge-mcp.json](examples/knowledge-mcp.json)，将示例中的项目根目录替换为实际绝对路径。

## 验证与复现

项目使用单元测试、固定模型响应和故障注入验证边界行为。以下是**已归档的离线记录**，仅对应记录中的源码与环境：

| 验证内容 | 记录中的结果 | 证据 |
| --- | --- | --- |
| Prompt 输出契约 | v1、v2 各通过 14/14 项，覆盖接受、修复与拒绝行为 | [提示词契约评估](文档/评估报告/模型与提示词/提示词契约评估.md) |
| 图工作流恢复 | 12/12 项，包括缺失回执、未知副作用、并发恢复、暂停和预算等场景 | [工作流契约评估](文档/评估报告/工作流恢复/工作流契约评估.md) |
| 文件写入故障恢复 | 指定故障场景中物理写入 1 次，终态再次恢复新增模型请求 0 次 | [完整链路验收记录](evals/results/full-stack/acceptance.json) |
| 多入口来源一致性 | 图问答、Agent MCP 调用与独立 SDK 客户端使用一致的源码快照及片段 | [完整链路验收记录](evals/results/full-stack/acceptance.json) |

这些结果验证的是流程与工程约束。真实模型下的回答质量、检索命中率和调用成本改善需要另行实验；当前 README 不将固定替身结果换算为真实模型效果提升。

重新运行相关检查：

```bash
# 离线测试与代码检查
python -m pytest tests --ignore=tests/test_live_smoke.py -q
python -m ruff check corecoder tests examples

# 完整链路验收：输出当前源码对应的新报告
python -m evals.full_stack_runner --output .corecoder/acceptance/offline.json

# 维护文档与已签入的基准证据检查
python scripts/check_workspace_docs.py
python -m evals.readme_benchmark --check
```

基础可靠性另有 40 条确定性用例及 [baseline / candidate 对照报告](文档/评估报告/基础可靠性/对照评估.md)。其中 baseline 是本分支关闭自动持久化恢复的受控消融，两组都使用固定脚本模型。

## 目录结构

```text
.
├── README.md                 # 项目介绍、二次开发职责与快速开始
├── 项目说明.md               # 详细运行参考与基础可靠性基准
├── corecoder/
│   ├── agent.py              # Agent 主循环与运行入口
│   ├── integrations/         # 模型网关、LangChain 与 MCP SDK 桥接
│   ├── prompts/              # 版本化 Prompt 与输出 Schema
│   ├── knowledge/            # 仓库索引、检索与引用问答
│   ├── memory/               # 项目长期记忆
│   ├── workflows/            # LangGraph 编排、检查点与持久预算
│   ├── mcp_servers/          # 只读知识 MCP 服务
│   ├── run_store.py          # 运行状态、工具回执与恢复
│   └── verification.py       # 完成状态的证据验证
├── examples/                 # 可运行演示
├── tests/                    # 自动化测试
├── evals/                    # 固定用例、评估程序与机器可读记录
├── scripts/                  # 文档与指标维护脚本
└── 文档/                     # 模块设计、架构决策、使用指南与评估报告
```

## 当前边界

- 离线演示使用固定模型和向量替身。真实 Chat / Embedding API 可单独接入，真实质量实验与人工复核按[实验规范](文档/评估报告/真实质量实验与人工复核规范.md)进行。
- 恢复机制对支持的文件操作进行状态对账；外部服务的副作用仍取决于服务端幂等或状态查询能力，不承诺任意外部操作全局只执行一次。
- SQLite 运行存储与工作流认领面向本机使用，多机协调与网络文件系统互斥需要额外设计。
- 工具权限与验证命令依赖可信调用方配置。Shell 执行不构成系统级沙箱，第三方阻塞调用的强制中断仍需要原生超时或进程隔离。

## 进一步阅读

- [文档总导航](文档/文档导航.md)：按使用场景和模块查阅资料。
- [模块设计](文档/模块设计/设计索引.md)：状态机、工具契约、检索、记忆与恢复机制。
- [架构决策](文档/架构决策/决策索引.md)：保留显式 Agent 主循环、SQLite 持久化与外部证据验收的取舍。
- [详细项目说明](项目说明.md)：运行接口、基础可靠性能力及自动生成的对照基准。
- [开发维护指南](文档/开发维护/贡献指南.md)：本地验证和贡献约定。

## 许可证与致谢

本项目沿用 [MIT License](LICENSE)。感谢 [CoreCoder](https://github.com/he-yufeng/CoreCoder) 提供基础 Agent 实现与原理教程；二次开发在保留上游归属的基础上，补充本文所述的模型治理、仓库知识、项目记忆和恢复能力。
