# 操作手册

[English](../../OPERATIONS.md)

## 1. 标定流程

1. 准备 `projects/<name>/world.json`:墙面局部坐标系、4 个以上 solve 参考点、
   ≥2 个 holdout、已知棱长、可选棱边 `mid` 点。`surface_note` 必填。
2. 采参考帧(相机固定,建议 5 帧取中位)。
3. 调用 `vir.geometry.calibrate.build_calibration(world, image, locate_fn, viewport_size, sigma_p)`。
4. 检查输出:
   - `validity=="full"` 才能做 A8–A11;
   - `gate_failures` 必须为空;
   - `heldout_residual_px_max < 1.0`、`heldout_residual_world_max_m < 0.005`;
   - `condition_number < 100`。
5. 保存为 `calibration.json`(目录与 trace 同级)。viewport 与 trace 不一致时,
   加载会产出 `calibration_viewport_mismatch`,几何谓词 SKIPPED。

## 2. 输入探针流程

1. 运行平台探针(Windows):`vir probe --hwnd <HWND>`,执行五步。
2. 步骤 3/5 判据:位移 > 3σ 且两次重复位移差 < 20%。
3. UE 侧用 `vir_adapter_ue.input_probe.run_ue_probe(...)` 包装,附加:
   `clock_domain`、`merge_quant{effective_rate_hz, merge_window_ms, nonlinear}`、
   `focus_swallowed`。
4. `clock_domain != "os_monotonic"` 时 A3/A4 会 SKIPPED(`clock_domain_mismatch`),
   不允许猜测。

## 3. 容差重推导

σ 变化(渲染 profile、噪声底、DPI)后必须重新推导:

```bash
vir derive --project projects/synthetic_wall \
  --calibration runs/<run_id>/calibration.json \
  --sigma-json runs/sigma.json \
  --out tolerances.json
```

- 禁止手改 `tolerances.json`。
- 像素域 τ 向上取整到 0.5 px;世界域不取整。
- `feasible=false` 表示 `Δ_spec < MDR`:照常报告,CaseVerdict 升级为 INFEASIBLE,
  禁止放宽 τ。
- 查看 `row.notes` 中的 `geometry_unavailable`、`spec_unconfirmed`、`requires_L_ge_30px`。

## 4. 失败排查

先看 `runs/<run_id>/artifacts/`:

| 产物 | 用途 |
|---|---|
| `curves.csv` | 意图/观测轨迹与逐帧残差 |
| `frame_XXXXXX.png` | 失败帧 ±5 帧,十字=观测,红框=失败帧 |
| `lag.json` | δ、相关系数、残差 p50/p95/max |
| `world.csv` | 世界域失败时的反演坐标与增量 |

判定顺序:

1. `report.md` 的降级小节:先排除能力缺失(几何、输入、时钟域)。
2. `curves.csv` 是否出现单帧毛刺(A5)还是整段平移(A3)或增益(A4)。
3. `lag.json` 的 δ 是否异常增大(输入延迟/合并)。
4. 只有排除传感器与几何问题后,才归因产品缺陷。

## 5. 降级矩阵速查

| code | 触发 | 失效谓词 |
|---|---|---|
| `no_appearance_keys` | S5 缺失 | 全部(拒绝运行) |
| `no_input_path` | S2 三路径全失败 | A1,A3–A10,A13 |
| `geometry_unavailable` | S3 缺失 / calib invalid | A8–A11 |
| `spec_unconfirmed` | S4 字段 None | A9,A10 |
| `render_nondeterministic` | S1 失败 | τ 重推导 |
| `camera_moved` | SSIM < 0.98 | 本轮全部作废 |
| `calibration_viewport_mismatch` | viewport 变化 | A8–A11 |
| `extrapolated` | 凸包外 | 该定量断言 SKIPPED |
| `level_c_not_installed` | 检测降级到 C | 该 handle 感知不可用 |

所有 code 必须出现在 `report.md` 的 `## Degradations` 小节。
