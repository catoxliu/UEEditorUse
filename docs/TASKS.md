# TASKS — 原子化编码任务书

> **执行者须知(每次开工前重读本节):**
>
> 1. 唯一规格来源:`docs/TECH_SPEC.md`(下称 SPEC)。本任务书只负责"切块与排序",所有接口、公式、常量、坐标约定以 SPEC 为准。任务描述与 SPEC 冲突时,**以 SPEC 为准并在 commit message 中注明**。
> 2. **一次只做一个任务。** 选择任务表中依赖已全部 DONE 的最小 ID 任务。
> 3. 每个任务的产出文件清单是**封闭集**:不得创建/修改清单之外的文件(测试夹具目录除外)。发现必须改其他文件才能完成 → 停下,在 commit message 与任务表 notes 中登记阻塞原因,不得自行扩大范围。
> 4. 完成定义(DoD),四项全满足才算 DONE:
>    a. 产出文件全部就位,含类型注解与 docstring;
>    b. 验收命令本地通过;
>    c. `pytest -m "not integration"` 全量仍绿(不许弄坏别人的测试);
>    d. `ruff check src tests` 无错误。
> 5. 每任务一个 commit,消息格式:`T0xx: <任务标题>`。完成后把任务表中该任务状态改为 DONE。
> 6. **全局禁止事项(任何任务都适用):**
>    - 禁止修改 `docs/plan/**`、`docs/TECH_SPEC.md`、本文件的任务规格(状态列除外)。
>    - 禁止修改已冻结契约(T002–T006 产物)的字段;确需变更 → 登记阻塞,等待人工升版。
>    - 禁止在 `src/vir/**` import 边界包/OS 库、出现引擎词汇(SPEC §8.1)。
>    - 禁止手填/硬编码容差阈值;一律经 `vir/tolerance/derive.py` 公式(SPEC §6)。
>    - 禁止裸 except、静默吞错、静默降级。
>    - 禁止用 `time.time()` 做时间戳;一律 `time.perf_counter()`。
>    - 禁止在单元测试中依赖显示器/真实输入/UE/网络。
> 7. 数值实现拿不准时:先写 SPEC 中公式的直接翻译,再跑验收测试;不要"优化"公式。
> 8. 任务粒度已按"1 个实现文件 + 1 个测试文件"切分;单文件 ≤ 400 行。

状态图例:TODO / DONE / BLOCKED(附原因)。

---

## 任务总表

| ID | 标题 | 依赖 | 轨道 | 状态 |
|---|---|---|---|---|
| T001 | 仓库脚手架 | — | B | DONE |
| T002 | 契约:Observation | T001 | B | DONE |
| T003 | 契约:Intent 与 PhaseWindows | T001 | B | DONE |
| T004 | 契约:Trace 与 Meta | T002,T003 | B | DONE |
| T005 | 契约:CalibrationBundle | T002 | B | DONE |
| T006 | 契约:Results 与 ProjectSpec | T002,T003 | B | DONE |
| T007 | 边界纪律静态测试 | T002–T006 | B | DONE |
| T008 | 坐标转换链 | T002 | B | DONE |
| T009 | Hartley + DLT 单应求解 | T008 | B | DONE |
| T010 | 1D 射影变换 | T008 | B | DONE |
| T011 | FaceCalibration:雅可比/反演/σ_w | T005,T009 | B | DONE |
| T012 | 凸包惩罚与误差地图 | T011 | B | DONE |
| T013 | 标定质量门禁 | T009,T010 | B | DONE |
| T014 | 标定流水线 build_calibration | T006,T011,T012,T013 | B | DONE |
| T015 | 意图重采样与 lag 估计 | T003,T008 | B | DONE |
| T016 | OLS 与稳健统计 | T001 | B | DONE |
| T017 | σ 模型 | T006 | B | DONE |
| T018 | 容差推导引擎 | T011,T016,T017 | B | DONE |
| T019 | 三档判定与聚合 | T006,T018 | B | DONE |
| T020 | Trace 落盘/加载 | T004,T005 | B | DONE |
| T021 | 合成 Trace 工厂 | T004,T005,T006,T015 | B | DONE |
| T022 | 故障注入变换 | T021 | B | DONE |
| T023 | A1/A2 Engaged/NotEngaged | T018,T019,T021 | B | DONE |
| T024 | A3 TracksCursor | T015,T018,T021,T022 | B | DONE |
| T025 | A4 DeltaSlope | T016,T018,T021,T022 | B | DONE |
| T026 | A5/A6 Continuity/Monotone | T018,T021,T022 | B | DONE |
| T027 | A7 Isolated | T018,T021,T022 | B | DONE |
| T028 | A8 AxisLocked | T011,T018,T021,T022 | B | DONE |
| T029 | A9 Clamped | T011,T018,T021 | B | DONE |
| T030 | A10 MetricDelta | T011,T018,T021 | B | DONE |
| T031 | A11 PerspectiveSize | T011,T018,T021 | B | DONE |
| T032 | A12 AppearanceChange | T018,T021 | B | DONE |
| T033 | A13 Settled | T016,T018,T021,T022 | B | DONE |
| T034 | 评估引擎 evaluate_trace | T023–T033 | B | DONE |
| T035 | selftest 自检框架 | T022,T034 | B | DONE |
| T036 | pHash 与颜色键控检测器 | T006 | B | DONE |
| T037 | 模板匹配检测器 | T036 | B | DONE |
| T038 | 跟踪器封装与重播种 | T036 | B | DONE |
| T039 | 匈牙利身份分配 | T002,T036 | B | DONE |
| T040 | 感知流水线 | T036–T039 | B | DONE |
| T041 | SSIM 与相机静止校验 | T001 | B | DONE |
| T042 | 噪声底标定 | T036,T041 | B | DONE |
| T043 | 色彩一致性校验 | T001 | B | DONE |
| T044 | 报告渲染 | T019,T034 | B | DONE |
| T045 | 失败诊断产物 | T020,T034 | B | DONE |
| T046 | Windows DPI/坐标工具 | T008 | A | DONE |
| T047 | DXGI 采集源 | T046 | A | DONE |
| T048 | SendInput 驱动与 120Hz 调度 | T046 | A | DONE |
| T049 | 输入能力探针 | T047,T048 | A | DONE |
| T050 | 合成被测应用 | T006 | B | DONE |
| T051 | synthetic_wall 项目数据与加载器 | T006,T050 | B | DONE |
| T052 | 会话编排与 CLI | T034,T040,T041,T044,T045,T051 | B | DONE |
| T053 | 端到端集成测试 | T047,T048,T050,T052 | A+B | DONE |
| T054 | UE S1 渲染确定性适配器 | T007 | A | DONE |
| T055 | UE S2 探针封装 | T049,T054 | A | DONE |
| T056 | M0 清单执行器 | T043,T049,T054,T055 | A | DONE |
| T057 | UE 项目模板与接入指南 | T051,T056 | A | DONE |
| T058 | CI 与总验收脚本 | T035,T052 | B | DONE |
| T059 | README 与操作手册 | T052,T058 | B | DONE |

> 轨道 A(平台/UE)与轨道 B(内核)可并行;串行点只有 T002–T006(契约冻结)与 T018(容差引擎)。
> A 轨任务中依赖真机的验收标注为 integration/manual,不阻塞 B 轨。

---

## Phase 0 — 脚手架与契约冻结

### T001 仓库脚手架

**产出:** `pyproject.toml`、`.gitignore`、`src/vir/__init__.py`、`src/vir/errors.py`、`tests/test_smoke.py`
**规格:**
- pyproject:setuptools 布局 `src/`;包 `vir`, `vir_platform_win`, `vir_adapter_ue`(后两者先建空 `__init__.py` 占位目录允许);依赖与 extras 按 SPEC §2.1;`[project.scripts] vir = "vir.cli:main"`(cli 尚不存在,scripts 先注释掉,T052 启用);pytest 配置 `markers = ["integration"]`,`testpaths=["tests"]`;ruff 配置按 SPEC §2.3。
- `errors.py`:`VirError(Exception)`、`ContractError(VirError)`、`CalibrationError(VirError)`、`DegradedCapability(VirError)`(携带 `.code` 与 `.detail`)。
- `.gitignore`:`__pycache__/ .venv/ *.egg-info/ .pytest_cache/ .ruff_cache/ runs/ dist/`。
**验收:** `pip install -e .[dev]` 成功;`pytest` 绿(test_smoke 断言 `import vir` 与异常继承关系)。

### T002 契约:Observation

**产出:** `src/vir/contracts/__init__.py`、`src/vir/contracts/observation.py`、`tests/contracts/test_observation.py`
**规格:** SPEC §4.1 逐字段实现;`SCHEMA_VERSION="1.0"` 在 `__init__.py`;`handle_class` 用 `Field(alias="class")`,模型配置 `populate_by_name=True`;model_validator 强制 missing⇔(uv,bbox,appearance 全 None) 与 uv∈[0,1]²、bbox x0<x1,y0<y1。
**验收测试(必须逐条存在):**
- `test_missing_requires_none_fields`:state=missing 且 uv 非 None → ValidationError;
- `test_non_missing_requires_uv`:state=default 且 uv=None → ValidationError;
- `test_alias_roundtrip`:`model_dump_json(by_alias=True)` 含 `"class"`,再 parse 相等;
- `test_uv_range`:uv=(1.2,0.5) → ValidationError。

### T003 契约:Intent 与 PhaseWindows

**产出:** `src/vir/contracts/intent.py`、`tests/contracts/test_intent.py`
**规格:** SPEC §4.2 全部枚举与模型;PhaseWindows 校验器强制时序不等式链。
**验收:** `test_phase_order_rejected`(drag 在 press 前 → ValidationError);`test_phase_order_ok`;`test_intent_event_json_roundtrip`。

### T004 契约:Trace 与 Meta

**产出:** `src/vir/contracts/trace.py`、`tests/contracts/test_trace.py`
**规格:** SPEC §4.3;Trace 校验:frames.index 严格递增、frames.t 严格递增、observations 的 frame_index 必须存在于 frames;`intent_clock_domain` 必填无默认。
**验收:** `test_frames_must_increase`;`test_orphan_observation_rejected`;`test_clock_domain_required`(缺字段 → ValidationError);`test_trace_json_roundtrip`(构造最小合法 trace,序列化往返相等)。

### T005 契约:CalibrationBundle

**产出:** `src/vir/contracts/calibration.py`、`tests/contracts/test_calibration.py`
**规格:** SPEC §4.4 全部模型(H 校验 3×3 且 h33≈1;SigmaMapData/Edge1DData 字段:`SigmaMapData{origin_px:(x,y), cell_px:(w,h), grid: list[list[float]]}`,`Edge1DData{edge_id, a_world, b_world, abc:(a,b,c)}`)。
**验收:** `test_h_shape_and_h33`;`test_validity_enum`;`test_bundle_roundtrip`。

### T006 契约:Results 与 ProjectSpec

**产出:** `src/vir/contracts/results.py`、`src/vir/contracts/project.py`、`tests/contracts/test_results.py`、`tests/contracts/test_project.py`
**规格:** SPEC §4.5、§4.6 全部模型;`DegradationRecord` 在此文件;WorldReference.unit 只接受 "m";surface_note 为空串 → ValidationError;HandleSpec.drag_axis_world 校验为单位向量(±1e-6)。
**验收:** `test_unit_cm_rejected`;`test_surface_note_required`;`test_axis_must_be_unit`;`test_predicate_result_roundtrip`;`test_case_verdict_enum`。

### T007 边界纪律静态测试

**产出:** `tests/test_boundary.py`
**规格:** 用 `ast` 扫描 SPEC §8.1 四条规则:
1. 遍历 `src/vir/**/*.py` 的 import 语句,命中禁止模块 → fail(列出文件与行号);
2. 源码文本大小写不敏感搜索 `unreal|ue5|slate|umg|lumen` → fail;
3. `src/vir/assertions/**` 禁止 import `vir.ports|vir.perception|vir.orchestrator`;
4. `src/vir_platform_win/**`、`src/vir_adapter_ue/**` 禁止 import `vir.assertions|vir.tolerance`。
目录不存在时跳过对应规则(允许渐进创建)。
**验收:** `pytest tests/test_boundary.py` 绿;人为在临时 fixture 中构造违规文件时规则能检出(测试内用 tmp_path 验证扫描函数本身)。

---

## Phase 1 — 几何内核(M2)

### T008 坐标转换链

**产出:** `src/vir/geometry/__init__.py`、`src/vir/geometry/coords.py`、`tests/geometry/test_coords.py`
**规格:** SPEC §5.1 四函数;支持 (...,2) 批量;float64。
**验收:** `test_uv_px_roundtrip_zero_error`(随机 1000 点,allclose atol=1e-12);`test_client_screen_negative_origin`(monitor 负坐标);`test_batch_shape`。

### T009 Hartley + DLT 单应求解

**产出:** `src/vir/geometry/homography.py`、`tests/geometry/test_homography.py`
**规格:** SPEC §5.3.1。Hartley:平移到质心、缩放到平均距离 √2;DLT 行构造按子文档 A §3.2;SVD 取最小右奇异向量;反归一化 `H = T_img⁻¹ · Hn · T_world`;h33 归一;condition_number = 归一化 DLT 矩阵 σ1/σ8。退化检查与异常按 SPEC。
**验收(全部用解析构造的透视 H 真值,seed=0):**
- `test_exact_4pt_recovery`:已知 H 投影 4 点 → 解出 H 与真值逐元素相对误差 < 1e-8;
- `test_noisy_6pt`:像素加 N(0,0.3) 噪声,6 点 → 重投影 RMS < 0.5 px;
- `test_collinear_rejected`:4 点共线 → CalibrationError;
- `test_h33_normalized`;`test_condition_number_finite`。

### T010 1D 射影变换

**产出:** `src/vir/geometry/projective1d.py`、`tests/geometry/test_projective1d.py`
**规格:** SPEC §5.3.2。
**验收:** `test_exact_3pt_recovery`(真值 a,b,c 生成 3 对应 → 恢复,atol=1e-8);`test_invert_roundtrip`;`test_degenerate_repeated_points_rejected`;`test_noisy_5pt`(噪声 0.3 px,反演误差 < 0.5 px)。

### T011 FaceCalibration:雅可比/反演/σ_w

**产出:** `src/vir/geometry/face.py`、`tests/geometry/test_face.py`
**规格:** SPEC §5.3.3 的类与公式(雅可比逐项按 SPEC 公式,不得用数值差分)。本任务 hull_penalty 先返回常数 1.5、is_extrapolated 先返回 False(T012 替换为真实现,接口不变)。
**验收:**
- `test_world_px_roundtrip`(透视 H,100 随机点,atol=1e-9);
- `test_local_scale_matches_numeric_jacobian`(解析 s vs 中心差分,rtol=1e-4);
- `test_scale_varies_with_depth`(近端 s > 远端 s,构造透视 H);
- `test_sigma_world_inverse_scale`(s=100 → σ_w=1.5·σ_px/100)。

### T012 凸包惩罚与误差地图

**产出:** `src/vir/geometry/errormap.py`、`tests/geometry/test_errormap.py`;**允许修改:** `src/vir/geometry/face.py`(接入 hull_penalty/is_extrapolated/sigma_map 查询)
**规格:** SPEC §5.3.3:凸包用 scipy.spatial.ConvexHull;内外判定用半平面叉积;惩罚 1.5/4.0/8.0(跨度=凸包最大直径);误差地图 32×32、bbox 外扩 10%、`min(σ_p/s, MC)×penalty`;MC:`mc_samples>0` 时对参考点像素加 N(0,σ_p) 重解 H,N 次统计每格反演 std(seed=0);双线性查询。
**验收:** `test_penalty_inside_is_1_5`;`test_penalty_outside_4_and_8`;`test_extrapolation_flag`;`test_sigma_map_grid_shape`;`test_mc_far_end_exceeds_first_order`(外推格 MC ≥ 解析值)。

### T013 标定质量门禁

**产出:** `src/vir/geometry/gates.py`、`tests/geometry/test_gates.py`
**规格:** SPEC §5.3.4 表逐行实现;返回失败代码列表;validity 推导函数 `derive_validity(failures) -> Literal["full","pixel_only","invalid"]`;sigma_H_rel 计算函数。
**验收:** 每个门禁代码一个测试(构造恰好越界/恰好达标的输入,边界值按 SPEC 的 ≥/< 判定);`test_validity_mapping` 三分支;`test_sigma_h_rel_formula`。

### T014 标定流水线 build_calibration

**产出:** `src/vir/geometry/calibrate.py`、`tests/geometry/test_calibrate.py`
**规格:** SPEC §5.3.5。locate_fn 注入式(测试传解析真值定位器);solve/holdout 分组;已知棱长一致性校验(反演长度 vs known_lengths);仅 3 点棱边路径产出 edges_1d + validity="pixel_only" + gate_failures 含 "only_1d";viewport 不匹配检查函数 `check_viewport(calib_data, trace_meta) -> DegradationRecord|None`。
**验收:** `test_full_calibration_validity_full`(合成透视墙面,4 solve + 3 holdout,定位噪声 0.2 px → full,留出残差 < 1 px);`test_bad_holdout_degrades_pixel_only`(故意给一个 holdout 错 5 px);`test_only_1d_path`;`test_viewport_mismatch_record`。

---

## Phase 2 — 统计与容差引擎

### T015 意图重采样与 lag 估计

**产出:** `src/vir/stats/__init__.py`、`src/vir/stats/resample.py`、`src/vir/stats/lag.py`、`tests/stats/test_resample.py`、`tests/stats/test_lag.py`
**规格:** SPEC §5.4。resample:逐轴 np.interp,范围外钳制。lag:沿轴投影;匀速段=0.2 s 滑窗内速度极差/均值 < 0.15;δ 网格 [0,0.2] 步长 0.001,Pearson corr 最大者;返回 LagResult(delta_s, corr, uniform_segment)。
**验收:** `test_resample_matches_linear_ground_truth`;`test_resample_clamps_outside`;`test_lag_recovers_known_delay`(合成 200 px/s 匀速 + 33 ms 延迟 → δ 误差 ≤ 2 ms);`test_lag_no_uniform_segment_flag`(纯变速信号 → uniform_segment=False)。

### T016 OLS 与稳健统计

**产出:** `src/vir/stats/ols.py`、`src/vir/stats/robust.py`、`tests/stats/test_ols.py`
**规格:** SPEC §5.4。ols_slope 返回 (slope, SE),SE=σ_resid/√Σ(x−x̄)²,σ_resid 用 n−2 自由度;p50/p95 用 np.percentile 默认线性插值。
**验收:** `test_slope_exact_noiseless`(slope=1,SE≈0);`test_slope_se_shrinks_with_travel`(行程×2 → SE 约减半,rtol=0.1);`test_percentiles_known_values`。

### T017 σ 模型

**产出:** `src/vir/tolerance/__init__.py`、`src/vir/tolerance/sigma.py`、`tests/tolerance/test_sigma.py`
**规格:** SPEC §6.1 逐字段;frozen dataclass;`sigma_px` RSS;`to_dict()/from_dict()`(供 TraceMeta.sigma_inputs 快照)。
**验收:** `test_default_sigma_px_with_quant`(≈1.2610,atol=1e-3);`test_default_sigma_static`(≈0.7681);`test_snapshot_roundtrip`。

### T018 容差推导引擎

**产出:** `src/vir/tolerance/derive.py`、`tests/tolerance/test_derive.py`
**规格:** SPEC §6.2–§6.4 全表。z 值用 scipy.stats.norm.isf 现算;`ceil_to_half_px` 辅助函数;ToleranceRow/ToleranceContext pydantic 模型放本文件;A3 tau 为 dict{p50,p95,max},A13 为 dict{disp,trend};A7 k=norm.isf(alpha/(2·M·F)) clamp [3.09,5.0];A11 门槛 L≥30 在 row.notes 记 "requires_L_ge_30px";feasible 用 spec.delta_spec_px(像素域)或 delta_spec_m(世界域)对 MDR;calib=None 时世界域 row.feasible=False + notes "geometry_unavailable"。**禁止任何硬编码 τ 数值。**
**验收:**
- `test_ceil_to_half_px`(4.15→4.5,3.90→4.0,5.51→6.0,5.87→6.0);
- `test_reference_values_default_sigma`:A1 τ=4.5、A2 τ=4.0、A3 τ={2.0,4.0,8.0}、A6 τ=6.0、A7(M=3,F=120) τ=6.0、A13 τ₁=6.0(±0.5 px);
- `test_a3_excludes_quantization`(A3 σ < A1 σ);
- `test_mdr_and_feasible_flip`(delta_spec_px=3.0 → A1 feasible=False;=8.0 → True);
- `test_world_rows_scale_with_s`(s=100 与 s=10 的 A8 τ 比 ≈10);
- `test_sigma_change_propagates`(sigma_rnd×2 → 全部像素 τ 增大,无一处不变)。

### T019 三档判定与聚合

**产出:** `src/vir/tolerance/verdict.py`、`tests/tolerance/test_verdict.py`
**规格:** SPEC §6.5 + §4.5 聚合规则;`tier(value,tau)`;`tier_multi(dict_values, dict_taus) -> Status`(最差档);`aggregate(results: list[PredicateResult]) -> CaseVerdict`。
**验收:** `test_tier_boundaries`(τ−ε→PASS,τ→WATCH,1.5τ→FAIL);`test_aggregate_fail_dominates`;`test_infeasible_pass_becomes_infeasible`;`test_skipped_does_not_change_verdict`;`test_watch_aggregation`。

---

## Phase 3 — Trace 存储与合成数据

### T020 Trace 落盘/加载

**产出:** `src/vir/trace/__init__.py`、`src/vir/trace/store.py`、`tests/trace/test_store.py`
**规格:** SPEC §5.8。PNG 用 cv2.imwrite(内部 RGB→BGR 转换,加载反转);trace.json 用 by_alias;schema_version 不匹配 → ContractError;目录名 = run_id。
**验收:** `test_save_load_roundtrip_equal_model`;`test_frame_pixels_lossless`(随机图往返逐像素相等);`test_version_mismatch_raises`;`test_layout_paths`(frames/000000.png 存在)。

### T021 合成 Trace 工厂

**产出:** `src/vir/testing/__init__.py`、`src/vir/testing/synthetic.py`、`tests/testing/test_synthetic.py`
**规格:** SPEC §5.9.1 签名与行为。附加导出:`make_calibration(viewport, scale_px_per_m, perspective: bool) -> CalibrationBundle`(正对或解析透视 H,参考点=墙四角+3 留出,残差按噪声合成);`trace_to_px_arrays(trace, handle_id) -> (t, h_px)` 辅助。噪声 seed 显式。意图 120 Hz,两端 10% 时长梯形加减速,中段匀速。观测滞后 lag_s(对意图插值取值)。其他 handle 距目标 ≥100 px。
**验收:** `test_factory_contract_valid`(产物过 Trace 校验);`test_intent_rate_120hz`(drag 段事件间隔中位 ≈ 1/120);`test_observation_follows_intent_with_lag`(互相关峰在 lag_s±2ms);`test_deterministic_same_seed`(两 trace 序列化相等);`test_other_handles_static`(噪声内)。

### T022 故障注入变换

**产出:** `src/vir/testing/faults.py`、`tests/testing/test_faults.py`
**规格:** SPEC §5.9.2 八个函数;全部深拷贝;位移单位 px(内部转 uv);scale_response 绕 drag 起点缩放**位移**(不是绝对坐标);rebound_tail 在 settle 段从松开位置线性回滑;quantize_snap 把观测位置吸附到 step 网格。
**验收:** 每函数一个测试断言注入幅度精确(如 shift 后 drag 段每帧位移差 = dx_px±1e-9);`test_original_trace_untouched`;`test_scale_keeps_start_fixed`。

---

## Phase 4 — 谓词(M4/M5/TDD)

> 通用要求(每个谓词任务都适用,不再重复):
> - 签名与上下文按 SPEC §7;纯函数;SKIPPED 必带 reason;结果必含 value/tau/mdr/sigma/feasible。
> - 测试数据一律 `make_drag_trace` + `faults`;**每个谓词至少 4 个测试:完美 trace→PASS;注入 Δ→FAIL;注入 Δ/3→仍 PASS;前提缺失→SKIPPED(带 reason)**。Δ 取 SPEC §7 故障映射表的幅度;无对应注入的谓词自行构造等价扰动(在测试内直接改 trace 副本)。
> - τ 一律来自 T018 derive,不在谓词内重算阈值(A4 的数据相关 SE、A5 的速度项除外,按 SPEC 公式在谓词内计算并写回 result.sigma/value)。

### T023 A1/A2 Engaged/NotEngaged
**产出:** `src/vir/assertions/__init__.py`、`src/vir/assertions/a01_engaged.py`、`src/vir/assertions/a02_not_engaged.py`、`tests/assertions/test_a01_a02.py`
**要点:** SPEC §7 表 A1/A2;A2 语义="无响应"=PASS(ADR-8);A1 双条件(位移+state)。
**专项测试:** `test_a2_no_response_passes`(把 drag 段观测钉在原地+state 保持 hover → PASS);`test_a1_displacement_without_state_fails`。

### T024 A3 TracksCursor(核心)
**产出:** `src/vir/assertions/a03_tracks_cursor.py`、`tests/assertions/test_a03.py`
**要点:** SPEC §7 A3 行 + §6.4;流程=lag 拟合(匀速段)→残差→p50/p95/max 三判据独立 tier→最差档;delta_ms 写入 result.notes 与 value dict;missing 帧→FAIL(handle_lost);clock_domain 不符→SKIPPED。
**专项测试:** `test_lag_absorbed`(工厂 lag=33ms → PASS 且 value["delta_ms"]≈33±5);`test_shift5_fails_shift2_passes`;`test_spike15_fails_max_not_p50`(value dict 中 p50 判据 pass、max 判据 fail);`test_delay80_fails`;`test_missing_frame_fails_with_reason`;`test_clock_domain_skipped`。

### T025 A4 DeltaSlope
**产出:** `src/vir/assertions/a04_delta_slope.py`、`tests/assertions/test_a04.py`
**要点:** 意图/观测沿轴累计位移(观测先按 A3 的 δ 平移对齐——δ 由本谓词内调用 estimate_lag 获得,保持纯函数);OLS;τ=max(0.05, 3.29·SE);行程<300px 或 N<40 → SKIPPED(insufficient_travel),**禁止放宽阈值**。
**专项测试:** `test_scale_095_fails`(slope≈0.95);`test_perfect_slope_passes`;`test_short_travel_skipped`(travel_px=200);`test_no_attenuation_bias`(噪声只加在 h 上,slope 无系统性偏低,100 seed 均值 |slope−1|<0.01)。

### T026 A5/A6 Continuity/Monotone
**产出:** `src/vir/assertions/a05_continuity.py`、`src/vir/assertions/a06_monotone.py`、`tests/assertions/test_a05_a06.py`
**要点:** A5 速度自适应:v(t) 来自重采样意图差分;测量量 = max(|Δh|−vΔt);A6 沿轴反向累计幅度,单侧。
**专项测试:** `test_fast_drag_no_false_positive`(speed=2000 px/s 完美 trace → A5 PASS);`test_spike15_fails_a5`;`test_backstep_10px_fails_a6`(注入反向段);`test_backstep_2px_passes_a6`。

### T027 A7 Isolated
**产出:** `src/vir/assertions/a07_isolated.py`、`tests/assertions/test_a07.py`
**要点:** 其他 handle 相对 hover 末基线 max 位移;k 按 M、F Bonferroni(由 ctx 提供)。
**专项测试:** `test_move_other_8px_fails`;`test_move_other_2px_passes`;`test_no_others_skipped`。

### T028 A8 AxisLocked
**产出:** `src/vir/assertions/a08_axis_locked.py`、`tests/assertions/test_a08.py`
**要点:** px→world 反演;正交分量 = 位移·(−axis_y, axis_x);s 在 handle 位置查询;calib 缺失/pixel_only/外推 → SKIPPED。
**专项测试:** `test_cross_axis_20mm_fails`(用 make_calibration 的 s=100 → 2 px 横移换算注 20 mm?按 s 换算注入 20mm·s px);`test_axis_noise_passes`;`test_no_calib_skipped`;`test_extrapolated_skipped`。

### T029 A9 Clamped
**产出:** `src/vir/assertions/a09_clamped.py`、`tests/assertions/test_a09.py`
**要点:** 到限确证(连续 3 帧 |Δw|≤σ_w 且意图速度≥2px/帧)→ 极值比对 τ₂=max(3.3σ_w, limit_tol_spec=0.01m)→ 饱和段增量 τ₁;未确证 → SKIPPED(limit_not_reached)。测试内构造"拖过限"trace:观测在 limit 处截断(直接改副本)。
**专项测试:** `test_clamped_at_limit_passes`;`test_overshoot_30mm_fails`;`test_never_reached_skipped`;`test_no_limit_spec_skipped`。

### T030 A10 MetricDelta
**产出:** `src/vir/assertions/a10_metric_delta.py`、`tests/assertions/test_a10.py`
**要点:** before/after 各 5 帧均值反演;σ 按 SPEC §6.4 A10 式(σ_H_rel 来自 calib);snap_step_m 非 None → SKIPPED(snap_active)。
**专项测试:** `test_spec_delta_passes`(工厂 travel=400px, s=100 → delta_spec_m=4.0);`test_wrong_delta_05m_fails`(scale_response 使 Δw=3.5m);`test_far_end_tolerance_wider`(s=10 时 τ 为 s=100 的 ~10 倍);`test_snap_active_skipped`。

### T031 A11 PerspectiveSize
**产出:** `src/vir/assertions/a11_perspective_size.py`、`tests/assertions/test_a11.py`
**要点:** L_obs=hover 段 bbox max 边中位;L_exp=size_m·s;L_obs<30 → SKIPPED(too_small) 且必须体现在 result.reason。
**专项测试:** `test_correct_size_passes`(bbox 40px, size_m=0.4, s=100);`test_size_off_20pct_fails`;`test_small_handle_skipped`(bbox 20px);`test_tau_matches_formula`(L=40 → τ≈0.058,atol=0.005)。

### T032 A12 AppearanceChange
**产出:** `src/vir/assertions/a12_appearance_change.py`、`tests/assertions/test_a12.py`
**要点:** 期望"有变化"=PASS;显著变化阈值=max(3·1.4826·MAD_local, 8 灰度级);τ=max(0.02, p₀+3.29·√(p₀(1−p₀)/N));noise_floor/baseline 缺失 → SKIPPED。测试用合成 crop(纯色 vs 换色)构造 ctx.baseline_crops 与 NoiseFloor。
**专项测试:** `test_state_color_change_passes`;`test_no_change_fails`;`test_global_brightness_1pct_not_flagged`(2% 下限);`test_missing_baseline_skipped`。

### T033 A13 Settled
**产出:** `src/vir/assertions/a13_settled.py`、`tests/assertions/test_a13.py`
**要点:** settle 末 0.5s 双条件:max 成对位移 < τ₁ 且 |OLS 趋势| < 2.0 px/s;窗口不足 → SKIPPED。
**专项测试:** `test_settled_passes`;`test_rebound_5px_s_fails_trend_only`(value dict 标出哪个判据失败);`test_jump_10px_fails_disp`;`test_short_window_skipped`。

### T034 评估引擎 evaluate_trace
**产出:** `src/vir/assertions/engine.py`、`tests/assertions/test_engine.py`
**规格:**
```python
def evaluate_trace(trace: Trace, spec: HandleSpec, calib: CalibrationBundle | None,
                   sigma: SigmaInputs, case_predicates: list[str],
                   noise_floor=None, baseline_crops=None) -> CaseResult
```
流程:契约校验 → derive_tolerances → 逐谓词 evaluate(捕获 DegradedCapability → SKIPPED+DegradationRecord,其余异常不捕获)→ aggregate → delta_ms 从 A3 结果提取。**不 import ports/perception(T007 强制)。**
**验收:** `test_perfect_trace_all_pass`(A1,A3–A7,A13);`test_degradation_recorded_not_raised`;`test_deterministic`(同输入两次结果序列化相等);`test_infeasible_case_verdict`。

### T035 selftest 自检框架
**产出:** `src/vir/testing/selftest.py`、`tests/testing/test_selftest.py`
**规格:** SPEC §5.9.3 + §7 故障映射表。`run_selftest(seeds=30) -> SelftestReport`;每行 {fault, predicate, delta, detect_rate_full, detect_rate_third, ok};ok = full≥0.90 且 third≤0.10;JSON 可落盘。测试用 seeds=10 跑子集(shift5/scale095/spike15/move_other8/rebound)验证框架自身与判定逻辑(全表跑通放 T058 总验收)。
**验收:** `test_selftest_subset_all_ok`;`test_report_json_schema`;`test_third_delta_not_oversensitive`。

---

## Phase 5 — 感知(M3)

### T036 pHash 与颜色键控检测器
**产出:** `src/vir/perception/__init__.py`、`src/vir/perception/hash.py`、`src/vir/perception/color_key.py`、`tests/perception/test_hash.py`、`tests/perception/test_color_key.py`
**规格:** SPEC §5.6 表。Detection dataclass(uv_px, bbox_px, confidence)在本包 `__init__.py`。合成测试图:numpy 画纯色圆/矩形于噪声背景。
**验收:** `test_phash_identical_crop_zero_distance`;`test_phash_small_noise_distance_lt_0_1`;`test_centroid_subpixel_accuracy`(已知圆心,误差 < 0.3 px);`test_two_blobs_two_detections`;`test_no_target_returns_empty`(不抛错、不造 missing)。

### T037 模板匹配检测器
**产出:** `src/vir/perception/template.py`、`tests/perception/test_template.py`
**规格:** SPEC §5.6;金字塔 2 层粗定位 + 原图 ROI 精定位;峰值<0.7→None;抛物线亚像素。
**验收:** `test_template_locates_within_0_5px`;`test_scale_robust`(目标缩放 1.2×,scales 含 1.25 → 检出);`test_absent_returns_none`。

### T038 跟踪器封装与重播种
**产出:** `src/vir/perception/tracker.py`、`tests/perception/test_tracker.py`
**规格:** SPEC §5.6;TrackerWrapper.seed/update;`should_reseed(frame_i, det_px, trk_px)` = (frame_i % 5 == 0) or (‖det−trk‖ > 2.0)。
**验收:** `test_tracks_moving_blob_60_frames`(合成移动圆序列,全程误差 < 2 px);`test_reseed_policy_every_5`;`test_reseed_on_deviation`。

### T039 匈牙利身份分配
**产出:** `src/vir/perception/identity.py`、`tests/perception/test_identity.py`
**规格:** SPEC §5.6;代价 = 距离_px + 20·hash_distance;>50px 拒配;失踪保留 missing 占位;新目标新 id。
**验收:** `test_ids_stable_under_motion`(3 目标各移 5px,id 不变);`test_crossing_targets_keep_ids`(外观不同、位置交叉);`test_missing_keeps_id_placeholder`;`test_new_detection_new_id`。

### T040 感知流水线
**产出:** `src/vir/perception/pipeline.py`、`tests/perception/test_pipeline.py`
**规格:** SPEC §5.6 pipeline 行;A→B 降级;C 注册点默认抛 DegradedCapability("level_c_not_installed");拖动期 D + 周期校正;状态判别 = crop pHash 与各态基线最近者。输入合成帧序列(含 hover→active 换色)。
**验收:** `test_pipeline_output_contract_valid`;`test_drag_no_id_switch_120_frames`;`test_state_transition_detected`;`test_missing_explicit_when_occluded`(目标帧涂黑 → state=missing, id 保留);`test_level_c_degradation_registered`。

---

## Phase 6 — L0(M1)

### T041 SSIM 与相机静止校验
**产出:** `src/vir/l0/__init__.py`、`src/vir/l0/stillness.py`、`tests/l0/test_stillness.py`
**规格:** SPEC §5.7;SSIM 参数定死(11×11 高斯 σ=1.5);门限 0.98。
**验收:** `test_identical_images_ssim_1`;`test_shifted_camera_below_threshold`(图平移 10px → <0.98);`test_mild_noise_still_above`(N(0,2) 噪声 → ≥0.98);`test_check_returns_bool`。

### T042 噪声底标定
**产出:** `src/vir/l0/noise.py`、`tests/l0/test_noise.py`
**规格:** SPEC §5.7 noise 行(ADR-3):NoiseFloor{mad_map: np.ndarray, p0: float, sigma_rnd_px: float, n_frames: int};sigma_rnd_px = 注入检测器在 N 帧上质心逐轴 std 的 max;N<60 → VirError。
**验收:** `test_static_clean_frames_low_noise`(p0 < 0.001);`test_sigma_rnd_from_detector_jitter`(注入 mock 检测器,已知抖动 0.5 → sigma_rnd≈0.5±0.15);`test_insufficient_frames_raises`。

### T043 色彩一致性校验
**产出:** `src/vir/l0/colorcheck.py`、`tests/l0/test_colorcheck.py`
**规格:** SPEC §5.7;偏差 = |实测均值−期望|/255 逐通道,全部 < 2% 通过。
**验收:** `test_exact_patches_pass`;`test_gamma_shifted_fails`(模拟 HDR/sRGB 错配 gamma 2.2 → fail);`test_result_contains_per_patch_errors`。

---

## Phase 7 — 报告

### T044 报告渲染
**产出:** `src/vir/report/__init__.py`、`src/vir/report/render.py`、`tests/report/test_render.py`
**规格:** SPEC §5.10 render 行。report.md 每谓词一行含 value/τ/MDR/feasible/status;降级小节;σ 快照;标定 validity。
**验收:** `test_every_predicate_prints_mdr`(markdown 中每个谓词行含 "MDR");`test_infeasible_section_present`;`test_degradation_section_lists_codes`;`test_json_matches_models`(report.json 可 parse 回 CaseResult)。

### T045 失败诊断产物
**产出:** `src/vir/report/artifacts.py`、`tests/report/test_artifacts.py`
**规格:** SPEC §5.10 artifacts 四类产物;失败帧 ±5 帧;CSV 列名定死 `t,intent_x_px,intent_y_px,obs_x_px,obs_y_px,residual_px`。
**验收:** `test_csv_columns_and_rows`;`test_frames_annotated_saved`(失败帧 ±5 共 ≤11 张 PNG 存在);`test_lag_json_fields`;`test_world_csv_only_for_world_failure`。

---

## Phase 8 — Windows 平台(轨道 A)

> 本阶段单元测试不触真机:ctypes 结构体/换算逻辑可测;真机项打 integration。

### T046 Windows DPI/坐标工具
**产出:** `src/vir_platform_win/__init__.py`、`src/vir_platform_win/dpi.py`、`tests/platform/test_dpi.py`
**规格:** SPEC §5.12 dpi 行;`screen_to_absolute` 公式:`ax = round((x − vd_left) * 65535 / (vd_width − 1))`(VIRTUALDESK 语义),纯函数可测;Win32 调用薄封装(可 mock)。
**验收:** `test_absolute_normalization_corners`(虚拟桌面四角 → 0/65535);`test_negative_origin_monitor`;`test_uv_to_screen_chain_zero_error`(uv→px→screen→回 uv,误差 0)。真机 DPI 项标 integration。

### T047 DXGI 采集源
**产出:** `src/vir_platform_win/capture.py`、`tests/platform/test_capture.py`
**规格:** SPEC §5.12 capture 行;dxcam import 放函数内(lazy);grab 时间戳 = perf_counter;fps 校验。
**验收(单测):** `test_import_core_without_dxcam`(mock 掉 dxcam,模块可 import);`test_timestamp_monotonic_with_mock_source`。真机:`test_integration_capture_60fps`(integration 标记,≥55fps、时间戳严格递增)。

### T048 SendInput 驱动与 120Hz 调度
**产出:** `src/vir_platform_win/input.py`、`tests/platform/test_input.py`
**规格:** SPEC §5.12 input 行;INPUT 结构体 ctypes 定义;`schedule_stream(events, rate_hz)` 用 perf_counter 目标时刻逼近;每事件返回 IntentEvent(t=发出时刻);MockTransport 注入点(单测用记录型 transport)。
**验收(单测):** `test_intent_events_recorded`(mock transport,事件序列与输入一致,t 递增);`test_stream_rate_120hz_mock`(100 事件,间隔中位 8.3ms±2ms);`test_no_teleport_drag`(相邻 move 位移 ≤ v/rate·1.5)。真机注入 integration。

### T049 输入能力探针
**产出:** `src/vir_platform_win/probe.py`、`tests/platform/test_probe.py`
**规格:** SPEC §5.12 probe 行 + 子文档 C §4.2 五步;ProbeReport pydantic;判据 = 步骤 3/5 位移 > 3σ 且两次差 < 20%;σ 来自噪声底(传入)。探测逻辑与 IO 分离:`evaluate_probe(steps_data) -> ProbeReport` 纯函数。
**验收(单测):** `test_probe_pass_criteria`(合成 steps 数据);`test_probe_fail_no_displacement`;`test_probe_irreproducible_fails`(两次位移差 50%)。真机五步 integration。

---

## Phase 9 — 合成应用与端到端

### T050 合成被测应用
**产出:** `tools/synthetic_app/__init__.py`、`tools/synthetic_app/main.py`、`tools/synthetic_app/README.md`、`tests/synth/test_app_logic.py`
**规格:**
- pygame 窗口 1280×720,标题 `vir-synthetic-wall`;渲染一面透视墙(四边形由解析 H_true 投影,墙 4m×3m)与 4 个 handle(2 个 screen_space 恒定 16px 圆,2 个 world_space 尺寸随 s 变化);handle 颜色四态(default 蓝 / hover 黄 / active 红 / disabled 灰),HSV 键写入 README。
- 交互:真实 OS 鼠标(pygame 事件);命中半径 12px;拖动沿墙底边(世界 u 轴),1:1 跟随(经 H_true);limits [0.5, 3.5] m;松开即停(无回弹)。
- **缺陷注入 CLI flags(端到端验收的核心):**
  `--defect-shift-px 5`(渲染偏移)、`--defect-scale 0.95`(响应缩放)、`--defect-lag-ms 80`、`--defect-spike`(每 60 帧跳 15px)、`--defect-rebound-px-s 5`、`--defect-cross-mm 20`、`--defect-other-move-px 8`、`--defect-dead`(handle 不响应)。
- 逻辑与渲染分离:`WallModel` 类(纯逻辑,可单测)持有 handle 世界位置与缺陷变换;pygame 层只做绘制与事件转发。
- `--export-truth PATH`:退出时落盘 H_true、handle 真值轨迹 JSON(端到端对账用)。
**验收(单测,不弹窗):** `test_wall_model_drag_1to1`;`test_limits_clamp`;`test_defect_scale_applied`;`test_hit_radius`;`test_truth_export_schema`。

### T051 synthetic_wall 项目数据与加载器
**产出:** `src/vir/project/__init__.py`、`src/vir/project/loader.py`、`projects/synthetic_wall/world.json`、`projects/synthetic_wall/spec.json`、`projects/synthetic_wall/appearance.json`、`projects/synthetic_wall/cases.json`、`tests/project/test_loader.py`
**规格:**
- loader:`load_project(dir) -> ProjectSpec`(pydantic 校验,错误信息含文件与字段路径);`load_cases(dir) -> list[CaseSpec]`;CaseSpec pydantic 模型放 loader.py:`{case_id, handle_id, predicates: list[str], travel_px, speed_px_s, start_hint_uv, boundary_behavior: "clamp"|"cancel"|"continue"="clamp", priority}`。
- 数据与 T050 的 WallModel 常量一致(墙 4×3m、H_true 同源——把 H_true 数值写进 world.json 注释性字段 `plane_frame`,参考点=四角 solve + 3 已知点 holdout);appearance 四态 HSV 键取自 T050 README;cases.json 至少:P0_front_normal(A1,A3,A4,A5,A6,A13)、P0_miss_outside(A2)、P1_far_end(A3,A11)、P1_min_limit(A9)、P1_isolation(A7)。
**验收:** `test_load_synthetic_project_valid`;`test_bad_unit_rejected_message`;`test_cases_reference_existing_handles`;`test_appearance_covers_four_states`。

### T052 会话编排与 CLI
**产出:** `src/vir/orchestrator/__init__.py`、`src/vir/orchestrator/session.py`、`src/vir/cli.py`、`tests/orchestrator/test_session.py`;**允许修改:** `pyproject.toml`(启用 scripts 入口)
**规格:** SPEC §5.11 + §9。run_case 用注入的 FrameSource/InputDriver(单测传 T021 风格的 mock source/driver——回放合成帧与记录意图);evaluate 子命令只走 load_trace + evaluate_trace;退出码按 SPEC §9;`vir selftest` 调 T035;`vir derive` 落盘 tolerances.json。
**验收:** `test_run_case_with_mocks_produces_trace_and_result`(tmp_path 下 trace 目录 + report 存在);`test_evaluate_offline_equals_online`(同一 trace 离线评估与 run_case 内评估结果相等——Trace-first 核心验收);`test_cli_exit_codes`(PASS→0,FAIL→1,INFEASIBLE→2);`test_cli_evaluate_roundtrip`。

### T053 端到端集成测试
**产出:** `tests/e2e/test_synthetic_e2e.py`、`tests/e2e/README.md`
**规格:** `@pytest.mark.integration`(需 Windows 真机+显示器)。流程:启动 synthetic_app 子进程 → DxcamSource + SendInputDriver → 标定(用 --export-truth 的参考点像素提示)→ vir run P0 → 断言 PASS;再以 `--defect-scale 0.95` 启动 → A4 必 FAIL;`--defect-lag-ms 80` → A3 必 FAIL 且 delta_ms≈80±15。README 写明手动运行步骤。
**验收:** 真机 `pytest -m integration tests/e2e` 三场景符合预期;CI 上 collection 不报错(自动 skip)。

---

## Phase 10 — UE 边界(轨道 A)

### T054 UE S1 渲染确定性适配器
**产出:** `src/vir_adapter_ue/__init__.py`、`src/vir_adapter_ue/render.py`、`tests/adapter_ue/test_render.py`
**规格:** SPEC §5.13 render 行。实现 `UeRenderDeterminism(config_path, mode)`:mode="ini" 写 Engine.ini 的 [SystemSettings] 候选 cvar(子文档 C §3.3 全表,含 r.AntiAliasingMethod=0、r.ScreenPercentage=100、t.MaxFPS 等);mode="noop" 直接返回方案 B 声明。**逐项回读:** ini 模式下重读文件确认写入;运行时生效性无法确认的项一律进 ignored_overrides(诚实原则)。输出 dict 按 SPEC §5.2 RenderDeterminism 协议。
**验收:** `test_ini_written_and_readback`(tmp_path ini);`test_locked_cvar_goes_to_ignored`;`test_noop_mode_returns_plan_b_degradation`;`test_no_judgment_logic`(适配器不含噪声合格判断——代码审查项)。

### T055 UE S2 探针封装
**产出:** `src/vir_adapter_ue/input_probe.py`、`tests/adapter_ue/test_input_probe.py`
**规格:** SPEC §5.13;包装 vir_platform_win.probe.evaluate_probe(不复制判定逻辑);附加字段:focus_swallowed(首击被吞检测步骤)、merge_quant{effective_rate_hz, merge_window_ms, nonlinear: bool};输出 clock_domain。合并量化从意图时间戳与观测位移序列估计(纯函数 `quantify_merge(intent_ts, obs_ts) -> dict`)。
**验收:** `test_merge_quantification_synthetic`(120Hz 意图 vs 60Hz 观测 → effective_rate≈60);`test_clock_domain_declared`;`test_focus_swallow_step_present`。

### T056 M0 清单执行器
**产出:** `src/vir_adapter_ue/m0.py`、`tests/adapter_ue/test_m0.py`
**规格:** SPEC §5.13 m0 行;16 项清单(子文档 C §8)硬编码为数据表(项 id、名称、检查函数或 manual、失败降级 code);执行器逐项跑,technical 项接 T043/T049/T054 产物,manual 项输出待答问题清单;`m0_report.json`。
**验收:** `test_all_16_items_present`;`test_manual_items_listed_with_questions`;`test_failure_maps_to_degradation_code`;`test_report_json_schema`。

### T057 UE 项目模板与接入指南
**产出:** `projects/ue_wall_TEMPLATE/world.json`、`projects/ue_wall_TEMPLATE/spec.json`、`projects/ue_wall_TEMPLATE/appearance.json`、`projects/ue_wall_TEMPLATE/OPEN_QUESTIONS.md`、`docs/ADAPTER_GUIDE.md`
**规格:** 模板值全部为显式占位(`"__FILL_ME__"` 或 null),loader 校验必须拒绝未填模板(这是测试点);OPEN_QUESTIONS.md 列 SPEC §11 的 8 项与子文档 C §6.3 五问,每问含"阻塞哪个谓词";ADAPTER_GUIDE 按子文档 C §10 的换引擎/换 project/换交互三清单展开为操作步骤。
**验收:** `test_unfilled_template_rejected_by_loader`;`test_open_questions_cover_8_items`;文档人工 review。

---

## Phase 11 — 收尾

### T058 CI 与总验收脚本
**产出:** `.github/workflows/ci.yml`、`tools/acceptance.py`、`tests/test_acceptance_smoke.py`
**规格:** CI:windows-latest + ubuntu-latest 矩阵,`pip install -e .[dev]` → `ruff check` → `pytest -m "not integration"`;acceptance.py:依次跑 边界测试/全量单测/`run_selftest(seeds=30)` 全表,输出汇总 JSON,任一失败退出码 1。
**验收:** 本地 `python tools/acceptance.py` 通过(selftest 全表达标:Δ≥90%、Δ/3≤10%);CI 配置语法有效。

### T059 README 与操作手册
**产出:** `README.md`、`docs/OPERATIONS.md`
**规格:** README:项目定位(引擎无关框架+适配器)、快速开始(install → vir selftest → 合成应用端到端)、文档地图(SPEC/TASKS/plan)、当前状态表(里程碑×任务映射);OPERATIONS:标定流程、探针流程、容差重推导流程(σ 变化→vir derive→禁止手改)、失败排查(先看 artifacts 区分产品缺陷 vs 传感器误判)、降级矩阵速查。
**验收:** 文档中的每条命令可在本仓实际执行(selftest/derive/evaluate 路径);人工 review。

---

## 附录:下游模型执行提示

- **卡住时的优先级:** 读 SPEC 对应节 → 读 docs/plan 对应子文档 → 在测试中构造最小反例定位 → 仍不明则标 BLOCKED 并写明歧义点。禁止自行发明规格。
- **最容易被做错的五处(提前警告):**
  1. H 在 px 域不是 uv 域(SPEC §3.1 / ADR-1);
  2. A3/A4 的 σ 不含量化项(SPEC §6.3);
  3. 阈值必须公式推导 + 0.5px 向上取整,不是抄规划文档表格(SPEC §6.4);
  4. missing 是显式状态,检测器空结果 ≠ missing(SPEC §3.4);
  5. 断言是纯函数,评估阶段不碰任何适配器/实时状态(SPEC §5.11)。
- **每个谓词任务的节奏:** 先写"完美 trace → PASS"测试并跑红 → 实现 → 绿 → 补注入/SKIPPED 测试。这是 TDD,不是可选风格。
