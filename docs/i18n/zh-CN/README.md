# UEEditorUse — 通用视觉交互回归框架(vir)

[English](../../../README.md)

> 引擎无关的视觉交互回归框架。内核 `vir` 只消费契约与数据;Windows 与 UE 是挂在
> 5 个接缝上的适配器。首个参考项目:`synthetic_wall`(可注入已知缺陷的合成墙)。

## 当前状态

T001–T059 全部实现。内核可在无 Windows、无显示器、无 UE 的环境下完成全部单元测试;
真机项(`tests/e2e`、UE 16 项 M0、UE 模板数据)按任务书标记为 manual/integration。

| 里程碑 | 判定命令 | 状态 |
|---|---|---|
| 契约冻结(T001–T007) | `pytest tests/contracts tests/test_boundary.py` | 通过 |
| M2 几何(T008–T014) | `pytest tests/geometry` | 通过 |
| M4/M5 断言与回放(T015–T035) | `pytest tests/assertions tests/trace tests/stats tests/tolerance` + `vir selftest` | 通过 |
| M3 感知(T036–T040) | `pytest tests/perception` | 通过 |
| M1 L0(T041–T043) | `pytest tests/l0` | 通过 |
| 报告(T044–T045) | `pytest tests/report` | 通过 |
| Windows/探针(T046–T049) | `pytest tests/platform` | 通过(真机项需集成环境) |
| 合成应用与端到端(T050–T053) | `pytest tests/synth tests/orchestrator`;`pytest -m integration tests/e2e`(manual) | 单测通过;真机 manual |
| UE 接入(T054–T057) | `pytest tests/adapter_ue`;真机 `vir m0` | 单测通过;真机 manual |
| 收尾(T058–T059) | `python tools/acceptance.py` | 通过 |

## 快速开始

```bash
pip install -e ".[dev]"          # 内核 + pytest/ruff/pygame
pytest -m "not integration"      # 全部单元测试
vir selftest --seeds 10          # 故障注入自检
python tools/acceptance.py       # 总验收:边界 + 全量单测 + selftest(30 seeds)
```

合成应用(需显示器):

```bash
python tools/synthetic_app/main.py --export-truth runs/truth.json
python tools/synthetic_app/main.py --defect-scale 0.95
```

离线评估已有 trace:

```bash
vir evaluate --trace runs/<run_id> --project projects/synthetic_wall --case P0_front_normal
```

## 文档地图

| 文档 | 内容 |
|---|---|
| [docs/TECH_SPEC.md](../../TECH_SPEC.md) | 实现规格(唯一权威):契约、几何、容差、A1–A13、降级矩阵 |
| [docs/TASKS.md](../../TASKS.md) | 59 个原子任务、依赖、验收测试、状态 |
| [docs/OPERATIONS.md](../../OPERATIONS.md) | 标定、探针、容差重推导、失败排查、降级速查 |
| [docs/ADAPTER_GUIDE.md](../../ADAPTER_GUIDE.md) | 换引擎 / 换 project / 换交互的操作步骤 |
| [docs/plan/](../../plan/) | 上游规划文档(只读,解释"为什么") |

## 核心纪律

1. **Trace-first**:录一次、评估多次;断言是 trace 的纯函数。
2. **契约冻结**:Observation / Trace 定版后改字段必须升版。
3. **容差只准推导**:`vir/tolerance/derive.py` 公式,禁止手填阈值。
4. **内核零引擎/OS 依赖**:`tests/test_boundary.py` 静态强制。
5. **禁止静默降级**:SKIPPED / INFEASIBLE / DegradationRecord 显式进入报告。
