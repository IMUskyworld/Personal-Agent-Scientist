# 同类项目调研（立项前必做）

调研日期：2026-12-24（通过 GitHub 公共 API 与项目 README 核验）。

这份调研回答四个问题：有哪些同类项目、哪些仍在活跃维护、它们做得好的地方与不足，以及 labloop 如何差异化。

## 1. 同类/竞品项目

| 项目 | 定位 | 主要解决的问题 |
| --- | --- | --- |
| [SakanaAI/AI-Scientist](https://github.com/SakanaAI/AI-Scientist) | 全自动开放科研 Agent | 从研究想法生成代码、跑实验并写出论文式结果 |
| [microsoft/RD-Agent](https://github.com/microsoft/RD-Agent) | 通用 R&D 自动化框架 | 用 LLM Agent 驱动数据与模型研发流程 |
| [AgentLaboratory](https://github.com/SamuelSchmidgall/AgentLaboratory) | 自主科研助手 | 围绕研究想法组织实验、实现与论文撰写流程 |
| [Optuna](https://github.com/optuna/optuna) | 超参优化框架 | 在 Python objective 上执行搜索（TPE、剪枝等） |
| [Weights & Biases](https://github.com/wandb/wandb) | 实验跟踪平台 | 记录 run、指标、产物与可视化 |
| [MLflow](https://github.com/mlflow/mlflow) | ML/LLM 实验与模型平台 | tracking、模型注册、部署与评估 |
| [Nevergrad](https://github.com/facebookresearch/nevergrad) | 无梯度优化工具箱 | 对任意可评估目标做黑盒优化 |

## 2. 活跃维护情况与做得好的地方

以下为调研时通过 GitHub API 看到的信号（star/fork/最近 pushed 时间）：

| 项目 | stars | forks | 最近 pushed | 观察 |
| --- | ---: | ---: | --- | --- |
| SakanaAI/AI-Scientist | 15,175 | 2,096 | 2026-12-09 | 活跃；端到端自动科研叙事完整，社区影响力大 |
| microsoft/RD-Agent | 15,909 | 2,165 | 2026-12-10 | 活跃；有文档、示例和持续迭代，工程化程度高 |
| AgentLaboratory | 5,978 | 809 | 2025-08-20 | 仍有维护信号；科研助手流程清晰 |
| Optuna | 15,274 | 1,547 | 2026-12-11 | 非常活跃；优化算法成熟、生态与集成广 |
| Weights & Biases | 11,395 | 951 | 2026-12-23 | 非常活跃；跟踪与可视化体验成熟 |
| MLflow | 30,048 | 6,825 | 2026-12-24 | 非常活跃；平台能力全，生态大 |
| Nevergrad | 4,249 | 393 | 2026-12-24 | 活跃；黑盒优化接口灵活 |

做得好的地方：

- **AI-Scientist / RD-Agent / AgentLaboratory** 把研究问题、假设、实现、实验、总结串成完整叙事，适合做端到端自动化研究；
- **Optuna / Nevergrad** 的搜索算法和剪枝能力成熟，适合纯数值优化；
- **W&B / MLflow** 的 run 记录、指标对比、产物管理与可视化生态成熟。

## 3. 它们的不足 / 未被满足的需求

- **端到端科研 Agent 往往绑定特定模板或论文目标**：对“任意已有训练脚本 + 任意指标输出格式”的轻量接入不够直接，且自动执行 LLM 生成代码带来较高安全与复现门槛。
- **优化框架要求用户把实验封装成 Python objective**：对已有 CLI/训练命令的最小改造不一定友好，也不负责交互确认、命令超时与进程树清理。
- **实验跟踪平台擅长记录和展示，不负责替你决定下一轮实验**：它们通常不做“从问题到下一轮矩阵”的本地闭环。
- **多数工具不强调“LLM 不可用时仍能完整跑通”**：无 key/离线环境下的确定性降级、显式失败不静默降级，以及结论与实测对账，常被忽略。
- **小型实验室场景缺少一体化本地产物**：自包含报告、可恢复 run、环境指纹、固定上下文可比性检查与预算护栏通常需要跨多个工具拼装。

## 4. labloop 如何站在巨人肩膀上差异化

labloop 不重复造搜索算法、实验跟踪平台或论文生成器，而是把差异化放在：

1. **通用命令 + 配方机制**：接手任何已有训练 CLI，命令模板和指标规则（stdout regex / CSV / JSON）独立于框架；YOLO 只是示例。
2. **研究循环而非记录平台**：问题 → 假设/矩阵 → 命令 → 执行 → 分析 → 下一轮建议 → 自包含报告，全部在本地一条链完成。
3. **可审计的诚实性**：最佳点、边界和可比性由实测数据推导；LLM 结论与数据不符会被修正并留痕；显式 LLM 失败不静默降级。
4. **执行安全与可恢复**：人工确认、超时杀进程树、流式日志、预算护栏、resume、环境指纹和密钥隔离，适合在个人工作站/3090 上整夜运行。
5. **双后端**：离线规则保证无 LLM 也可用；LLM 后端采用 OpenAI 兼容协议，便于接入 DeepSeek、Qwen 等不同端点（本次新增 provider 预设）。
6. **轻量本地产物**：不依赖云端看板或数据库，`study.json` / `result.json` / `analysis.json` / `report.html` 即可审计和贴到 issue/组会。

因此，labloop 的定位不是“再造一个 AI-Scientist 或 Optuna”，而是做一个**面向已有训练命令的、可恢复、可审计、LLM 可选的本地实验循环编排器**。后续应优先借鉴 Optuna 的重复实验/统计思想、W&B/MLflow 的 run 追踪思想，同时保持命令无关与本地优先的边界。