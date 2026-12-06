# TECH SPEC — 通用视觉交互回归框架(vir)实现规格

| 项 | 内容 |
|---|---|
| 文档版本 | 1.0(实现规格,冻结基线) |
| 上游文档 | `docs/plan/` 下 5 份规划文档(2026-12-06 版) |
| 本文性质 | **零歧义实现规格**。与规划文档冲突时,以本文 §12 决策记录为准 |
| 下游文档 | `docs/TASKS.md`(原子化任务书,逐条可执行) |
| 首个适配目标 | UE 建筑外墙 drag handle(参考实现);内核引擎无关 |

> **阅读约定:** 本文所有"必须 / MUST"为验收硬约束;"禁止 / MUST NOT"违反即任务验收失败。
> 所有数值常量以本文 §6、§7 表格为唯一权威来源,代码中不得出现表外魔法数字。

---

## 目录

1. 目标与范围
2. 技术栈与仓库布局
3. 全局约定(坐标 / 单位 / 时钟 / 错误 / 测试)
4. 数据契约(冻结,schema_version = "1.0")
5. 模块规格(逐模块接口与行为)
6. 统计与容差引擎(精确公式)
7. 谓词规格 A1–A13(精确判据)
8. 边界纪律与降级矩阵
9. CLI 与运行流程
10. 验收体系与里程碑映射
11. 开放问题的默认处置
12. 与规划文档的差异决策记录(ADR)

---

## 1. 目标与范围

### 1.1 交付物

一个 Python 包 `vir`(visual interaction regression)及两个边界包,实现规划文档的 L0–L6 分层:

- **内核 `vir`**:契约、几何标定、统计/容差推导、感知、断言引擎、Trace 存储/回放、故障注入、报告。不含任何引擎/项目/OS 专有代码。
- **平台边界 `vir_platform_win`**:Windows 采集(DXGI)、SendInput 注入、DPI/坐标链。
- **引擎边界 `vir_adapter_ue`**:S1 渲染确定性、S2 输入探针封装、M0 自检清单执行器。
- **项目数据 `projects/`**:S3/S4/S5 的 JSON 数据(首个可运行项目为 `synthetic_wall`)。
- **合成被测应用 `tools/synthetic_app/`**:可注入已知缺陷的假"墙 + handle"应用,用于无 UE 环境下的全链路验收(落实规划文档 §21.3"替身数据源")。

### 1.2 不在范围

编辑器 UI 自动化、场景内容正确性、VLM 的具体模型接入(L6 只交付接口与降级路径,里程碑 M7 按需实现)、Linux/macOS 平台实现。

### 1.3 三条硬规则(继承规划文档 §3,全文有效)

1. VLM 不进控制回路;其输出只能是假设,须经确定性检查。
2. 主传感器是专用检测器(≤1 px、≤20 ms),不是通用 grounder。
3. 断言对象是轨迹,不是终态。

---

## 2. 技术栈与仓库布局

### 2.1 技术栈(定死,不允许下游模型更换)

| 项 | 选择 | 版本约束 |
|---|---|---|
| 语言 | Python | ≥ 3.11 |
| 数值 | numpy, scipy | numpy ≥ 1.26, scipy ≥ 1.11 |
| 视觉 | opencv-contrib-python | ≥ 4.9(CSRT 跟踪器在 contrib 中) |
| 契约/校验 | pydantic | ≥ 2.5 |
| Windows 采集 | dxcam | ≥ 0.0.5,仅 `vir_platform_win` 可 import |
| 合成应用 | pygame | ≥ 2.5,仅 `tools/` 与 integration 测试可 import |
| 测试 | pytest | ≥ 8 |
| Lint | ruff | ≥ 0.4 |
| CLI | argparse(标准库) | — |

依赖分组:`pip install -e .` 装内核;`.[win]` 装 dxcam;`.[synth]` 装 pygame;`.[dev]` 装 pytest/ruff/pygame。
**内核代码必须能在无 Windows、无显示器环境(CI)下 import 并通过全部单元测试。**

### 2.2 仓库布局(定死)

```
UEEditorUse/
├─ pyproject.toml
├─ README.md
├─ docs/
│  ├─ TECH_SPEC.md            # 本文
│  ├─ TASKS.md                # 原子任务书
│  ├─ plan/                   # 上游规划文档(只读,禁止修改)
│  └─ ADAPTER_GUIDE.md        # UE 接入指南(T057 产出)
├─ src/
│  ├─ vir/                    # 🟢 内核(禁止 import 边界包/OS 专有库)
│  │  ├─ contracts/           # 数据契约(§4)
│  │  ├─ geometry/            # L3(§5.3)
│  │  ├─ stats/               # 重采样、lag、OLS、稳健统计(§5.4)
│  │  ├─ tolerance/           # σ 模型、容差推导、三档判定(§6)
│  │  ├─ assertions/          # A1–A13 + 评估引擎(§7)
│  │  ├─ perception/          # L2 检测/跟踪/身份(§5.6)
│  │  ├─ l0/                  # 噪声底、相机静止、色彩校验(§5.7)
│  │  ├─ trace/               # Trace 落盘/加载(§5.8)
│  │  ├─ testing/             # 合成 Trace、故障注入、selftest(§5.9)
│  │  ├─ report/              # 报告与失败产物(§5.10)
│  │  ├─ project/             # S3/S4/S5 数据模型加载与校验
│  │  ├─ ports/               # 内核定义的适配器协议(Protocol,§5.2)
│  │  ├─ orchestrator/        # 会话编排(§5.11)
│  │  └─ cli.py               # 入口 `vir`(§9)
│  ├─ vir_platform_win/       # 🔴 OS 边界:capture.py / input.py / dpi.py / probe.py
│  └─ vir_adapter_ue/         # 🔴 UE 边界:render.py / input_probe.py / m0.py
├─ projects/
│  ├─ synthetic_wall/         # 可运行的参考项目数据(world/spec/appearance/cases)
│  └─ ue_wall_TEMPLATE/       # UE 项目数据模板(含待澄清问题登记)
├─ tools/
│  └─ synthetic_app/          # 合成被测应用(pygame)
└─ tests/                     # 与 src/vir 子包一一对应;integration/ 单独标记
```

### 2.3 命名与代码风格

- 模块/函数 `snake_case`,类 `PascalCase`,常量 `UPPER_SNAKE`。
- 全部公开函数带类型注解与 docstring(docstring 首行一句话说明"做什么",不写"怎么做")。
- ruff 规则集:`E,F,I,UP,B`;行宽 100。
- 每个模块文件 ≤ 400 行;超过即拆分(任务书已按此粒度切分)。

---

## 3. 全局约定

### 3.1 坐标系与单位(单一定义,全仓遵守)

| 坐标系 | 定义 | 单位 | 使用位置 |
|---|---|---|---|
| **world** | 墙平面局部坐标 `(u,v)`,原点=该面左下角,u 沿底边,v 沿左侧边向上 | 米 | S3 数据、几何反演结果 |
| **px** | 视口客户区像素,**原点左上,y 向下** | 物理像素(float,允许亚像素) | 几何计算、σ、检测器输出内部 |
| **uv** | 视口归一化,`uv = (px_x / viewport_w, px_y / viewport_h)`,[0,1]²,y 向下 | 无量纲 | **全部契约字段**(Observation.uv、IntentEvent.x/y、bbox) |
| **screen** | 虚拟桌面物理像素(可负) | int | 仅 `vir_platform_win`(SendInput / 采集) |

转换链(规划文档 §12.1):`world ⇄H⇄ px ⇄ uv ⇄ screen`。

**决策(封死规划文档的歧义):单应矩阵 H 定义在 world(米) → px(物理像素),不是归一化坐标。**
理由:σ 全部以 px 计,局部尺度 s 单位 px/m,H 在 px 域使误差传播公式无需额外换算。
契约存储 uv;进入几何/断言计算前一律经 `vir.geometry.coords.uv_to_px(uv, viewport_size)` 转换。
`CalibrationBundle` 必须携带标定时的 `viewport_size`;加载时若与 trace 的 viewport 不一致 → 标定失效(§5.3.5)。

### 3.2 时钟

- 内核所有时间戳:`float` 秒,来源 `time.perf_counter()`(Windows 上即 QPC),域标记 `"os_monotonic"`。
- `Trace.meta.intent_clock_domain` ∈ `{"os_monotonic","engine_tick","device_monotonic"}`,**必填**。断言层只读该字段:若 ≠ `"os_monotonic"`,A3/A4 在结果 notes 中标注 `"clock_domain_mismatch"` 并按 §11 默认处置(拒绝评估 A3/A4,状态 SKIPPED)。
- 帧时间戳 = 采集回调收到帧的时刻(不是合成器呈现时刻);合成器延迟归入待估参数 δ。

### 3.3 数值与取整

- 求解一律 float64。
- **像素域阈值取整规则:`tau = ceil(tau_raw / 0.5) * 0.5`(向上取整到 0.5 px 网格)。** 世界域阈值不取整。
- 相对阈值(斜率、比值)保留 float,不取整。

### 3.4 错误处理

- 内核自定义异常基类 `vir.errors.VirError`;子类:`ContractError`(数据不合契约)、`CalibrationError`(标定不可解/退化)、`DegradedCapability`(能力缺失,携带降级说明)。
- **禁止裸 `except:` 与静默吞错。** 任何降级必须产生 `DegradationRecord(code, detail)` 并进入报告(§8.2)。
- 检测不到 handle → `Observation(state="missing", uv=None)`,**不是**异常、不是空列表(规划文档反模式 #4)。

### 3.5 测试纪律

- 每个任务附带 pytest 验收测试,测试文件路径在任务书中定死。
- 单元测试禁止依赖:真实显示器、真实输入注入、UE、网络。需要的数据一律来自 `vir.testing.synthetic`。
- 集成测试打 `@pytest.mark.integration`,默认 `pytest -m "not integration"` 排除。
- 随机性一律显式 `np.random.default_rng(seed)`,默认 seed=0;禁止全局 `np.random.seed`。
- 浮点断言用 `pytest.approx` 或 `np.testing.assert_allclose`,容差在测试中显式写出。

---

## 4. 数据契约(冻结)

全部为 pydantic v2 模型,位于 `src/vir/contracts/`。`SCHEMA_VERSION = "1.0"` 常量在 `contracts/__init__.py`。
**契约冻结后(任务 T002–T006 完成),任何字段增删改必须:升 `SCHEMA_VERSION` 次版本 + 同步修改本文 §4 + 在 `docs/plan` 之外登记变更说明。下游模型无权自行改契约。**

### 4.1 `contracts/observation.py`

```python
class HandleClass(str, Enum):
    screen_space = "screen_space"
    world_space  = "world_space"

class HandleState(str, Enum):
    default  = "default"
    hover    = "hover"
    active   = "active"
    disabled = "disabled"
    missing  = "missing"          # 显式缺失,不得用"没检测到"表达

class Observation(BaseModel):
    id: str                        # 跨帧稳定标识(匈牙利匹配维护)
    uv: tuple[float, float] | None # state==missing 时必须为 None,否则必须在 [0,1]²
    confidence: float              # [0,1];missing 时为 0.0
    bbox: tuple[float, float, float, float] | None  # 归一化 (x0,y0,x1,y1);missing 时 None
    handle_class: HandleClass      # JSON 序列化别名 "class"(pydantic Field(alias="class"))
    state: HandleState
    appearance: str | None         # 64-bit pHash 的 16 位十六进制;missing 时 None
    # 校验器:missing ⇒ uv/bbox/appearance 全 None;非 missing ⇒ uv/bbox 非 None
```

### 4.2 `contracts/intent.py`

```python
class Button(str, Enum): none = "none"; left = "left"; right = "right"; middle = "middle"
class IntentKind(str, Enum): move = "move"; down = "down"; up = "up"
class Phase(str, Enum): hover = "hover"; drag = "drag"; settle = "settle"

class IntentEvent(BaseModel):
    t: float                       # 秒,clock_domain 见 Trace.meta
    x: float                       # uv 归一化
    y: float
    button: Button                 # 事件发生时的按键状态
    kind: IntentKind
    phase: Phase

class PhaseWindows(BaseModel):
    hover:  tuple[float, float]    # (t_start, t_end),秒
    drag:   tuple[float, float]
    settle: tuple[float, float]
    press_t: float                 # down 事件时刻
    release_t: float               # up 事件时刻
    # 校验:hover.t_end ≤ press_t ≤ drag.t_start < drag.t_end ≤ release_t ≤ settle.t_start
```

### 4.3 `contracts/trace.py`

```python
class FrameRef(BaseModel):
    t: float
    index: int                     # 0 起,严格递增
    full_path: str                 # 相对 trace 目录,PNG,BGR→RGB 统一后存储
    roi_path: str | None = None    # 可选 ROI .npz

class FrameObservations(BaseModel):
    t: float
    frame_index: int
    observations: list[Observation]

class TraceMeta(BaseModel):
    schema_version: str            # == SCHEMA_VERSION
    run_id: str                    # uuid4 hex
    case_id: str
    created_at: str                # ISO8601 本地时间
    viewport_rect: tuple[int, int, int, int]   # 客户区 (x,y,w,h),screen 物理像素
    dpi_scale: float
    monitor_origin: tuple[int, int]
    color_space: Literal["srgb", "hdr", "linear"]
    render_profile_id: str
    intent_clock_domain: Literal["os_monotonic", "engine_tick", "device_monotonic"]
    frame_clock_domain: Literal["os_monotonic"] = "os_monotonic"
    camera_fingerprint: str        # 参考帧 pHash + 硬件信息 sha256 前 16 位
    platform: str                  # 如 "windows-11" / "synthetic"
    sigma_inputs: dict             # 本次运行 SigmaInputs 的快照(§6.1)

class Trace(BaseModel):
    meta: TraceMeta
    frames: list[FrameRef]
    intent: list[IntentEvent]
    observations: list[FrameObservations]
    phases: PhaseWindows
    calibration_id: str | None     # 指向 trace 目录内 calibration.json;None=几何层不可用
    degradations: list[DegradationRecord] = []
    # 校验:frames.index 严格递增;frames.t 严格递增;observations.frame_index ⊆ frames.index
```

`DegradationRecord(code: str, detail: str)` 定义于 `contracts/results.py`。

### 4.4 `contracts/calibration.py`(落实子文档 A §11)

```python
class ReferencePoint(BaseModel):
    label: str
    world_uv: tuple[float, float]      # 米
    px: tuple[float, float]            # 视口像素(亚像素)
    role: Literal["solve", "holdout"]
    residual_px: float | None = None
    residual_world_m: float | None = None

class FaceCalibrationData(BaseModel):
    face_id: str
    H: list[list[float]]               # 3×3,world(m)→px,h33==1
    viewport_size: tuple[int, int]
    reference_points: list[ReferencePoint]
    condition_number: float
    heldout_residual_px_max: float | None
    heldout_residual_world_max_m: float | None
    sigma_p: float                     # 参考点定位误差,px
    sigma_H_rel: float                 # H 相对不确定度(§5.3.4)
    hull_polygon_px: list[tuple[float, float]]
    sigma_map: SigmaMapData            # 网格误差地图(§5.3.3)
    edges_1d: list[Edge1DData]         # 每条棱的 1D 射影变换 (a,b,c) + 端点
    validity: Literal["full", "pixel_only", "invalid"]
    gate_failures: list[str]           # 未通过的门禁项代码

class CalibrationBundle(BaseModel):
    faces: list[FaceCalibrationData]
    camera_fingerprint: str
    reference_frame_path: str          # 标定时参考帧 PNG
    calibration_timestamp: str         # ISO8601
    hardware_fingerprint: str
```

### 4.5 `contracts/results.py`

```python
class Status(str, Enum):
    PASS = "pass"; WATCH = "watch"; FAIL = "fail"
    SKIPPED = "skipped"                # 前提不满足/能力降级,必须带 reason

class PredicateResult(BaseModel):
    predicate: str                     # "A1".."A13"
    status: Status
    value: float | dict[str, float]    # 度量值(A3/A13 为 dict)
    tau: float | dict[str, float]
    mdr: float | dict[str, float] | None
    sigma: float | None
    feasible: bool                     # Δ_spec ≥ MDR
    reason: str | None                 # SKIPPED/降级原因
    notes: list[str] = []

class CaseVerdict(str, Enum):
    PASS = "pass"; WATCH = "watch"; FAIL = "fail"; INFEASIBLE = "infeasible"

class CaseResult(BaseModel):
    case_id: str
    verdict: CaseVerdict
    predicates: list[PredicateResult]
    degradations: list[DegradationRecord]
    delta_ms: float | None             # A3 估出的输入延迟
    artifacts_dir: str | None
```

**CaseVerdict 聚合规则(定死):**
任一 FAIL → `FAIL`;否则任一必需谓词 `feasible=False` 且其 status ∈ {PASS, WATCH} → `INFEASIBLE`;
否则任一 WATCH → `WATCH`;否则 `PASS`。SKIPPED 不改变 verdict,但必须出现在报告降级区。

### 4.6 `contracts/project.py`(S3/S4/S5 数据模型)

```python
class WorldReference(BaseModel):       # S3,projects/*/world.json
    face_id: str
    plane_frame: dict                  # origin(3), basis_u(3), basis_v(3), normal(3),世界全局系,米
    reference_points: list[dict]       # {label, world_uv:[u,v], role:"solve"|"holdout"}
    known_lengths: list[dict]          # {label, a:[u,v], b:[u,v], length_m}
    edge_definitions: list[dict]       # {edge_id, a:[u,v], b:[u,v], mid:[u,v]|None}
    unit: Literal["m"] = "m"           # 显式单位,拒绝 cm(子文档 C §5.4 陷阱)
    surface_note: str                  # 必填注释:内/外表面、是否含厚度

class HandleSpec(BaseModel):           # S4,projects/*/spec.json 的条目
    handle_id: str
    face_id: str
    handle_class: HandleClass          # 显式声明,禁止运行时判别
    drag_axis_world: tuple[float, float]   # 墙平面局部系单位向量
    limit_min_m: float | None
    limit_max_m: float | None
    delta_spec_m: float | None         # 一次拖动的规格位移
    delta_spec_px: float               # 最小可接受回归幅度(像素域),默认 3.0
    snap_step_m: float | None          # None = 吸附关
    expected_screen_size_m: float | None   # A11 用
    label: str
    priority: Literal["P0", "P1", "P2", "P3"]

class AppearanceKey(BaseModel):        # S5,projects/*/appearance.json 的条目
    handle_id: str
    state: HandleState                 # 不含 missing
    key_type: Literal["color", "template", "learned"]
    color_hsv_min: tuple[int, int, int] | None   # OpenCV HSV 量纲 H∈[0,180)
    color_hsv_max: tuple[int, int, int] | None
    template_ref: str | None           # 相对项目目录的 PNG
    template_scales: list[float] = [0.75, 1.0, 1.25]
    learned_model_ref: str | None = None
    absent_expected_in: list[HandleState] = []

class ProjectSpec(BaseModel):
    project_id: str
    world: list[WorldReference]
    handles: list[HandleSpec]
    appearance: list[AppearanceKey]
```

---

## 5. 模块规格

### 5.1 `vir/geometry/coords.py`

```python
def uv_to_px(uv: ArrayLike, viewport_size: tuple[int, int]) -> np.ndarray   # (...,2)
def px_to_uv(px: ArrayLike, viewport_size: tuple[int, int]) -> np.ndarray
def client_to_screen(px: ArrayLike, viewport_rect: tuple[int,int,int,int]) -> np.ndarray
def screen_to_client(px: ArrayLike, viewport_rect: tuple[int,int,int,int]) -> np.ndarray
```
纯函数,支持批量(最后一维为 2)。往返误差必须为 0(float64 内)。

### 5.2 `vir/ports/`(内核定义的适配器协议,`typing.Protocol`)

```python
class FrameSource(Protocol):
    def start(self) -> None: ...
    def grab(self) -> tuple[float, np.ndarray]: ...   # (t_perf_counter, HxWx3 uint8 RGB)
    def stop(self) -> None: ...

class InputDriver(Protocol):
    clock_domain: str                                  # "os_monotonic" 等
    def move(self, x_uv: float, y_uv: float) -> IntentEvent: ...
    def press(self, button: str) -> IntentEvent: ...
    def release(self, button: str) -> IntentEvent: ...
    # 返回的事件即意图记录,t 为发出时刻

class RenderDeterminism(Protocol):                     # S1
    def apply(self) -> dict: ...    # {profile_id, active_overrides, ignored_overrides, deterministic_gaps}

class WorldReferenceProvider(Protocol): ...            # S3:返回 WorldReference 数据
class SemanticSpecProvider(Protocol): ...              # S4:返回 HandleSpec 列表
class AppearanceKeyProvider(Protocol): ...             # S5:返回 AppearanceKey 列表
```

S3/S4/S5 的默认实现 = `vir/project/loader.py` 从 JSON 加载(数据即适配器,纪律 1"适配器必须哑")。
**断言评估阶段禁止调用任何 port**(Trace-first)。由 T007 边界测试静态检查 `vir/assertions/` 不 import `vir/ports/`。

### 5.3 `vir/geometry/`

#### 5.3.1 `homography.py`

```python
def hartley_normalize(pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:  # (归一化点, 3×3 T)
def solve_homography(world_pts: np.ndarray, px_pts: np.ndarray) -> HomographySolution
    # N≥4;Hartley 归一化 → DLT(每点两行,子文档 A §3.2)→ SVD 最小右奇异向量 → 反归一化 → h33=1
class HomographySolution:  # dataclass
    H: np.ndarray; condition_number: float   # σ1/σ8(归一化后 DLT 矩阵)
def apply_h(H, pts): ...   # 齐次乘法 + 除 w
```

前置退化检查(违反抛 `CalibrationError`):N<4;任意 3 个求解点构成的三角形面积(px 域)< 100 px² 或(world 域)< 1e-6 m²;解出的 |h33| < 1e-9;|det(H)| < 1e-12。

#### 5.3.2 `projective1d.py`

```python
def solve_projective_1d(t: np.ndarray, x: np.ndarray) -> tuple[float, float, float]
    # x = (a·t + b)/(c·t + 1);N≥3;两侧先归一化(均值0、平均绝对距离1);
    # 每点一行 [t, 1, -x·t] · (a,b,c)ᵀ = x → 齐次 SVD;反归一化;返回 (a,b,c)
def apply_1d(abc, t): ...
def invert_1d(abc, x): ...   # t = (b - x)/(x·c - a)
```
退化:3 点互异且 |t_i − t_j| > 1e-9,否则 `CalibrationError`。

#### 5.3.3 `face.py`

```python
class FaceCalibration:
    @classmethod
    def from_data(cls, d: FaceCalibrationData) -> "FaceCalibration": ...
    def world_to_px(self, world_uv: ArrayLike) -> np.ndarray
    def px_to_world(self, px: ArrayLike) -> np.ndarray          # H⁻¹
    def local_scale(self, world_uv: ArrayLike) -> np.ndarray    # s,px/m
    def sigma_world(self, world_uv: ArrayLike, sigma_px: float) -> np.ndarray
    def hull_penalty(self, px: ArrayLike) -> np.ndarray
    def is_extrapolated(self, px: ArrayLike) -> np.ndarray      # 凸包外判定
```

**雅可比公式(定死):** 记 `n_x = h11·u + h12·v + h13`,`n_y = h21·u + h22·v + h23`,`w = h31·u + h32·v + 1`,则
`∂x/∂u = (h11·w − n_x·h31)/w²`,`∂x/∂v = (h12·w − n_x·h32)/w²`(y 同理)。
`s = σmax(J)`(2×2 雅可比最大奇异值)。
`sigma_world = hull_penalty(px) · sigma_px / s`。

**凸包惩罚(定死,取代子文档 A §6.4 的区间表):**
- 点在参考点凸包内(含边界):penalty = **1.5**
- 凸包外:penalty = **4.0**(距凸包 ≤ 1 倍凸包最大跨度)或 **8.0**(> 1 倍跨度)
- `is_extrapolated=True` 的点:默认**禁止定量断言**(谓词输出 SKIPPED, reason="extrapolated");仅当运行配置 `allow_extrapolation=true` 时评估并在 notes 加 `"extrapolated"`。

误差地图 `SigmaMapData`:32×32 网格,覆盖凸包 bbox 外扩 10%,值 = `min(σ_p/s, MC估计) × penalty`;MC 默认关闭(`mc_samples=0`),开启时 N=1000、seed=0(子文档 A §6.6)。查询用双线性插值;`FaceCalibration.sigma_world` 默认走解析式,验收测试用 MC 校准。

#### 5.3.4 `gates.py`(子文档 A §8,门限定死)

```python
def run_gates(sol, holdout_px_err, holdout_world_err, known_length_rel_err) -> list[str]
```
| 代码 | 条件(失败即返回该代码) |
|---|---|
| `holdout_px` | max 留出像素残差 ≥ 1.0 px |
| `holdout_world` | max 留出世界残差 ≥ 0.005 m |
| `condition` | condition_number ≥ 100 |
| `length_consistency` | 任一已知棱长相对误差 ≥ 0.01 |
| `degenerate` | §5.3.1 退化检查失败 |
| `no_holdout` | 留出点 < 2 |

`validity`:无失败 → `"full"`;仅 `holdout_*`/`length_consistency`/`no_holdout` 失败 → `"pixel_only"`(禁 A8–A11);`degenerate`/`condition` 失败 → `"invalid"`。
`sigma_H_rel = rms(留出世界残差) / mean(known_lengths.length_m)`;无留出点时置 `float("inf")` 且 validity 不得为 full。

#### 5.3.5 `calibrate.py`

```python
def build_calibration(world: WorldReference, image: np.ndarray,
                      locate_fn: Callable, viewport_size: tuple[int,int],
                      sigma_p: float = 0.3) -> FaceCalibrationData
```
流程(子文档 A §5):输入参考帧(调用方负责 5 帧取中位数)→ `locate_fn(image, hint) -> (x,y)` 亚像素定位(默认实现 = `vir.perception` 角点函数;测试注入解析真值)→ solve/holdout 按 role 分组 → 求 H + 门禁 + 误差地图 + 1D 棱边变换 → 产出。
仅 3 点棱边可用时:产出 `edges_1d` 而 H 置 None 路径 → validity=`"pixel_only"`,gate_failures 含 `"only_1d"`。
加载校验:`FaceCalibrationData.viewport_size != trace.viewport_rect[2:]` → `DegradedCapability("calibration_viewport_mismatch")`,几何谓词全部 SKIPPED。

### 5.4 `vir/stats/`

```python
# resample.py
def resample_intent(intent: list[IntentEvent], frame_times: np.ndarray) -> np.ndarray  # (F,2) uv
    # 逐轴 np.interp;帧时刻在意图范围外 → 端点钳制(不抛错)
# lag.py
def estimate_lag(h_px: np.ndarray, c_px: np.ndarray, t: np.ndarray,
                 drag_axis: np.ndarray, delta_max_s: float = 0.2,
                 step_s: float = 0.001) -> LagResult   # delta_s, corr, uniform_segment: bool
    # 沿 drag_axis 投影两信号;匀速段=滑窗≥0.2s 内速度波动<15%;
    # 只在匀速段网格扫描 δ 最大化 Pearson corr;无匀速段→全段拟合+uniform_segment=False
# ols.py
def ols_slope(x: np.ndarray, y: np.ndarray) -> tuple[float, float]   # (slope, SE)
    # SE = σ_resid / sqrt(Σ(x−x̄)²)
# robust.py
def p50(x); def p95(x); def max_abs(x)   # np.percentile 线性插值法
```

### 5.5 `vir/tolerance/`(→ §6 公式)

- `sigma.py`:`SigmaInputs` dataclass + `sigma_px(inputs, include_quant: bool) -> float`
- `derive.py`:`derive_tolerances(spec: HandleSpec, calib: FaceCalibration|None, inputs: SigmaInputs, ctx: ToleranceContext) -> dict[str, ToleranceRow]`
  `ToleranceContext(handle_uv_px, viewport_size, other_handle_count, drag_frame_count, hover_baseline_p0, travel_px, mean_speed_px_s)`
  `ToleranceRow(predicate, domain, sigma_value, k, tau, mdr, feasible, notes)`(pydantic,可 JSON 落盘)
- `verdict.py`:`tier(value, tau) -> Status`(value < tau → PASS;tau ≤ value < 1.5·tau → WATCH;≥1.5·tau → FAIL)+ `aggregate(results) -> CaseVerdict`(§4.5 规则)

### 5.6 `vir/perception/`

| 文件 | 接口 | 规格 |
|---|---|---|
| `hash.py` | `phash64(crop: np.ndarray) -> str` | 标准 DCT pHash:灰度→32×32→DCT→左上 8×8(去 DC)→中位数二值化→64bit→16 hex;`hash_distance(a,b) -> float` = 汉明距离/64 ∈[0,1] |
| `color_key.py` | `detect_color_key(img_rgb, key: AppearanceKey) -> list[Detection]` | HSV inRange → 形态学开(3×3)→ 连通域(面积≥9 px)→ 每域二阶矩亚像素质心;`Detection(uv_px, bbox_px, confidence=域面积/最大域面积)`;img 输入 RGB,内部 cv2.cvtColor→HSV |
| `template.py` | `detect_template(img_rgb, template, scales) -> Detection|None` | 灰度 NCC(`cv2.matchTemplate TM_CCOEFF_NORMED`)+ 金字塔粗到细;峰值 < 0.7 → None;抛物线插值亚像素峰 |
| `tracker.py` | `class TrackerWrapper: seed(img, bbox_px); update(img) -> (px, ok)` | cv2.TrackerCSRT_create;`should_reseed(frame_i, det_px, trk_px)`:每 5 帧复检,偏差 > 2.0 px 即重播种 |
| `identity.py` | `assign_ids(prev: list[Observation], dets: list[Detection]) -> list[Observation]` | scipy `linear_sum_assignment`;代价 = 距离_px + 20.0·hash_distance;距离 > 50 px 的配对拒绝;未匹配旧 id → state=missing 占位(保留,不回收);新检测 → 新 id + notes 告警 |
| `pipeline.py` | `class PerceptionPipeline: init_from_keys(keys); process_frame(t, index, img) -> FrameObservations` | 首定位 A→B 逐级降级(C 为注册接口,默认 raise `DegradedCapability("level_c_not_installed")`);拖动期 D 跟踪 + 周期校正;状态判别 = bbox crop pHash 与各态基线比对,最近者胜 |

**纪律:** 检测器输出 px 域;pipeline 出口转 uv 写入契约。`missing` 只能由 identity/pipeline 产生,检测器返回空列表即可。

### 5.7 `vir/l0/`

| 文件 | 接口 | 规格 |
|---|---|---|
| `stillness.py` | `ssim(a_gray, b_gray) -> float`;`check_camera_still(ref, cur) -> bool` | 标准 SSIM(11×11 高斯窗,σ=1.5,C1=(0.01·255)²,C2=(0.03·255)²);门限 **0.98**,低于 → 本轮作废(`DegradedCapability("camera_moved")`) |
| `noise.py` | `noise_floor(frames: list[np.ndarray]) -> NoiseFloor` | N≥60 静态帧;逐像素 MAD map = median(\|x−median\|);`p0` = 显著变化像素占比基线(阈值 3·1.4826·MAD,下限 8 灰度级);**`sigma_rnd`(px)= 检测器在静态连拍上输出质心的逐轴 std 的最大值**(见 §12 ADR-3) |
| `colorcheck.py` | `check_color(img, patches: list[(rect, expected_rgb)]) -> ColorCheckResult` | 每色块实测均值 vs 期望,相对偏差 < 2% 通过;失败 → 拒绝运行(`VirError`) |

### 5.8 `vir/trace/store.py`

```python
def save_trace(trace: Trace, frames: dict[int, np.ndarray], root: Path) -> Path
def load_trace(trace_dir: Path) -> Trace
def load_frame(trace_dir: Path, ref: FrameRef) -> np.ndarray   # RGB uint8
```
落盘布局:`<root>/<run_id>/trace.json`(Trace 序列化,by_alias)+ `frames/000000.png` … + `calibration.json`(若有)+ `artifacts/`(报告产物)。PNG 无损;加载时校验 schema_version,不匹配 → `ContractError`。

### 5.9 `vir/testing/`

#### 5.9.1 `synthetic.py` — 合成 Trace 工厂(所有谓词测试的数据源)

```python
def make_drag_trace(
    *, travel_px: float = 400.0, duration_s: float = 2.0, fps: float = 60.0,
    speed_px_s: float = 200.0, viewport: tuple[int,int] = (1280, 720),
    start_px: tuple[float,float] = (400.0, 360.0), axis: tuple[float,float] = (1.0, 0.0),
    sigma_det: float = 0.3, sigma_trk: float = 0.5, sigma_rnd: float = 0.5,
    lag_s: float = 0.033, n_other_handles: int = 3,
    world_scale_px_per_m: float = 100.0, seed: int = 0,
    hover_s: float = 0.4, settle_s: float = 0.8,
) -> Trace
```
行为:三时段完整;意图 120 Hz 匀速插值(两端各 10% 时长加减速);观测 = 意图延迟 lag_s 后位置 + 高斯噪声 RSS(σ_det,σ_trk,σ_rnd);handle 状态 hover/active 正确转移;其他 handle 静止 + 噪声;可选附带解析已知的 `CalibrationBundle`(正对平面,H = 平移+缩放,`world_scale_px_per_m` 恒定)。
**工厂产出的"完美 trace"必须让 A1、A3–A7、A13 全 PASS**(这是工厂自身的验收测试)。

#### 5.9.2 `faults.py` — 故障注入(子文档 B §10.1 全表)

```python
def shift_handle(trace, handle_id, dx_px, dy_px=0, phase="drag") -> Trace   # 深拷贝,不改原 trace
def scale_response(trace, handle_id, factor, phase="drag") -> Trace        # 绕拖动起点缩放位移
def delay_handle(trace, handle_id, delay_s) -> Trace
def spike_frame(trace, handle_id, frame_index, dx_px) -> Trace
def cross_axis(trace, handle_id, dy_px) -> Trace
def move_other(trace, other_id, dx_px) -> Trace
def rebound_tail(trace, handle_id, rate_px_s) -> Trace                     # settle 段线性回滑
def quantize_snap(trace, handle_id, step_px) -> Trace
```

#### 5.9.3 `selftest.py` — 对测试的测试

对 §7 表列的每个 (fault, predicate) 对:以 ≥30 个 seed 生成合成 trace,注入幅度 Δ 与 Δ/3,统计翻转率。
验收(子文档 B §10.2):**Δ 检出率 ≥ 90%,Δ/3 检出率 ≤ 10%**。输出 JSON(`selftest_report.json`),CLI `vir selftest` 调用。

### 5.10 `vir/report/`

- `render.py`:`render_report(case_results: list[CaseResult], out_dir) -> None` → `report.json` + `report.md`。
  **每条谓词必须打印:value、τ、MDR、feasible、status**(子文档 B §8 格式);SKIPPED/降级/infeasible 必须有独立小节;报告头必须含 sigma_inputs 快照与标定 validity。
- `artifacts.py`:`dump_failure_artifacts(trace, result, out_dir)`:
  ① `curves.csv`(t, intent_x_px, intent_y_px, obs_x_px, obs_y_px, residual_px);
  ② 失败帧 ±5 帧 PNG(观测点十字标注,失败帧红框);
  ③ `lag.json`(δ、corr、残差分布 p50/p95/max);
  ④ 世界域失败时 `world.csv`(反演坐标与差值)。

### 5.11 `vir/orchestrator/session.py`

```python
def run_case(source: FrameSource, driver: InputDriver, perception: PerceptionPipeline,
             spec: HandleSpec, case: CaseSpec, out_root: Path,
             calib: CalibrationBundle | None, still_ref: np.ndarray | None) -> CaseResult
```
时序(规划文档 §9.3 + 子文档 C §2.2):静止校验 → hover(0.4 s)→ down → 120 Hz 插值拖动(时长按 travel/speed)→ up → settle(0.8 s)→ 停采 → save_trace → evaluate_trace → 失败产物 → CaseResult。
采集与注入并行线程;事件调度用 `perf_counter` 目标时刻自旋逼近(误差 < 2 ms)。
**evaluate_trace(trace, spec, calib, sigma_inputs) 是纯函数**,不触碰任何 port —— 离线回放走同一入口。

### 5.12 `vir_platform_win/`(全部 OS 专有代码只允许在这里)

| 文件 | 规格 |
|---|---|
| `dpi.py` | `enable_dpi_awareness()`(SetProcessDpiAwarenessContext, PER_MONITOR_AWARE_V2,进程最先调用);`get_client_rect(hwnd)`(GetClientRect+ClientToScreen);`get_monitor_info()`(原点/缩放);`screen_to_absolute(x,y)` → SendInput 的 [0,65535] 虚拟桌面归一化 |
| `capture.py` | `DxcamSource(region, target_fps=60)` 实现 FrameSource;grab 返回 (perf_counter, RGB);启动时校验实际 fps ≥ 55,否则 `DegradedCapability` |
| `input.py` | `SendInputDriver(viewport_rect, monitor_origin)` 实现 InputDriver;clock_domain="os_monotonic";MOUSEEVENTF_ABSOLUTE\|VIRTUALDESK;uv→screen→absolute 经 §5.1 转换链;每事件返回 IntentEvent;`schedule_stream(events, rate_hz=120)` 连续流,**禁止按下→跳终点→松开** |
| `probe.py` | 子文档 C §4.2 五步探针 → `ProbeReport(path, clock_domain, event_rate_hz, merge_behavior, steps[])` JSON;步骤 3/5 位移 > 3σ 且可重复 → P1 通过 |

### 5.13 `vir_adapter_ue/`

| 文件 | 规格 |
|---|---|
| `render.py` | `UeRenderDeterminism(config)` 实现 S1:通过 Engine.ini / 控制台注入候选 cvar(子文档 C §3.3 全表);**逐项回读验证生效性**,未生效进 `ignored_overrides`;shipping 无权限 → 直接返回方案 B 降级声明,不抛错 |
| `input_probe.py` | 封装 `vir_platform_win.probe`,附加 UE 检查项(焦点抢占、Slate 合并量化);输出 clock_domain 与 merge_behavior 量化字段(有效采样率/合并窗口/是否非线性) |
| `m0.py` | 子文档 C §8 的 16 项清单执行器:每项 `{id, name, status: pass/fail/manual, evidence, degradation}` → `m0_report.json`;技术不可自动项(如 #15 规格澄清)标 `manual` 并列出待答问题 |

---

## 6. 统计与容差引擎(精确公式)

### 6.1 σ 模型(`tolerance/sigma.py`)

```python
@dataclass(frozen=True)
class SigmaInputs:
    sigma_det: float = 0.3    # px,检测器
    sigma_trk: float = 0.5    # px,跟踪残余
    sigma_rnd: float = 0.5    # px,实测回填(§5.7 noise.py)
    sigma_q:   float = 1.0    # px,输入量化
    sigma_t:   float = 0.005  # s,时序残差(≈0.3 帧)
    alpha: float = 0.001
    beta:  float = 0.10

def sigma_px(i: SigmaInputs, include_quant: bool) -> float:
    comps = [i.sigma_det, i.sigma_trk, i.sigma_rnd] + ([i.sigma_q] if include_quant else [])
    return math.sqrt(sum(c*c for c in comps))
```
默认值:σ_px(含量化)= √1.59 = 1.2610 px;σ_static(A3 用,不含量化)= √0.59 = 0.7681 px。
**安全系数已体现在 k 与三档判定中,不再另乘 1.15**(消除规划文档"保留 15% 安全系数"的歧义,见 ADR-4)。

### 6.2 统计常数(由 α、β 计算,不得硬编码近似值)

```python
z_two   = norm.isf(alpha/2)          # 3.2905(文档中的 3.3)
z_one   = norm.isf(alpha)            # 3.0902(文档中的 3.09)
k_mdr   = z_two + norm.isf(beta)     # 4.5721(文档中的 4.57)
tau     = ceil_to_half_px(k * sigma) # 像素域;世界域不取整
MDR     = k_mdr * sigma_eff
feasible = (delta_spec >= MDR)
```

### 6.3 σ_q 计入规则(子文档 B §5.2,定死)

| 谓词 | include_quant |
|---|---|
| A3, A4 | **False**(比较对象是精确已知的意图轨迹) |
| A1, A2, A5, A6, A7, A13 | True |
| A8, A9, A10, A11 | True(经 σ_w = σ_px/s 传播) |
| A12 | 不适用(像素占比域) |

### 6.4 逐谓词 k 与 τ 推导表(实现 `derive.py` 的唯一依据)

| ID | σ 输入 | k | τ_raw | 取整 | MDR |
|---|---|---|---|---|---|
| A1 | σ_px(含q) | z_two | k·σ | 0.5px | k_mdr·σ |
| A2 | σ_px(含q) | z_one | k·σ | 0.5px | k_mdr·σ |
| A3 | σ_static;动态项 σ_dyn(t)=√(σ_static²+(v(t)·σ_t)²) | p50:2.6 / p95:5.2 / max:10.4 | {2.6,5.2,10.4}·σ_static | 各 0.5px | k_mdr·σ_static |
| A4 | SE(OLS,数据相关) | z_two | max(0.05, k·SE) | 不取整 | k_mdr·SE |
| A5 | √2·σ_px(含q) | z_two | k·σ(速度项 v·Δt 在判据中另加) | 0.5px | k_mdr·σ |
| A6 | √2·σ_px(含q) | z_one | k·σ | 0.5px | k_mdr·σ |
| A7 | σ_px(含q) | norm.isf(alpha/(2·M·F)),clamp [3.09, 5.0] | k·σ | 0.5px | k_mdr·σ |
| A8 | σ_px(含q)/s | z_two | k·σ_w | 不取整 | k_mdr·σ_w |
| A9 | σ_px(含q)/s | z_two | 饱和:k·σ_w;极值:max(k·σ_w, limit_tol_spec) | 不取整 | k_mdr·σ_w |
| A10 | √(σ_px²(1/s₁²+1/s₂²) + σ_H_rel²·\|Δw\|²) | z_two | k·σ | 不取整 | k_mdr·σ |
| A11 | σ_L=0.7 px;σ_rel=0.7/L_obs | z_two | k·σ_rel(相对) | 不取整 | k_mdr·σ_rel |
| A12 | √(p₀(1−p₀)/N_px) | z_two | max(0.02, p₀+k·σ) | 不取整 | — |
| A13 | √2·σ_px(含q) | z_two | τ₁=k·σ(0.5px 取整);τ₂=2.0 px/s(常数) | τ₁取整 | k_mdr·σ |

默认 σ 下本表复现规划文档数值:A1→4.5,A2→4.0,A3→{2.0,4.0,8.0},A6→6.0,A7(M=3,F=120)→6.0,A13→6.0 px。**单元测试断言公式与这些参考值(±0.5 px 内),不得反过来把参考值硬编码进实现。**

### 6.5 三档判定与 feasible

- `tier(value, tau)`:value < τ → PASS;τ ≤ value < 1.5τ → WATCH;value ≥ 1.5τ → FAIL。
- A3/A13 多判据:各判据独立 tier,谓词 status = 最差档;**分开报告**(子文档 B §4.3)。
- `feasible=False` 时照常计算,但 CaseVerdict 按 §4.5 规则升级为 INFEASIBLE,**禁止静默通过**。
- 多次运行聚合(N=3→2/N=5→4/N=10→9 通过)在 CLI `vir evaluate --repeat-gate` 层实现,不在单 trace 谓词内。

---

## 7. 谓词规格 A1–A13

通用签名(每个谓词一个文件,`vir/assertions/aXX_*.py`):

```python
def evaluate(trace: Trace, spec: HandleSpec, row: ToleranceRow,
             calib: FaceCalibration | None, ctx: PredicateContext) -> PredicateResult
```
`PredicateContext(viewport_size, sigma_inputs, noise_floor: NoiseFloor|None, baseline_crops: dict)`。
全部纯函数;不读文件之外的任何运行时状态;同输入必同输出。
公共前置:目标 handle 的观测序列按 `spec.handle_id` 过滤;uv→px;意图重采样到帧时间轴(§5.4)。

| ID | 文件 | 测量量与判据(精确) | SKIPPED 条件 |
|---|---|---|---|
| A1 | `a01_engaged.py` | press_t 后 0.25 s 窗口:‖h−h_press‖max > τ **且** state 出现 active。两者缺一 → FAIL | 无 active 态基线键(降级) |
| A2 | `a02_not_engaged.py` | drag 全窗口:max‖h−h_press‖ ≤ τ **且** 无 active 态。任一违反 → FAIL(负向用例期望"无响应",故"无响应"= PASS) | — |
| A3 | `a03_tracks_cursor.py` | ①§5.4 lag 拟合(仅匀速段)得 δ;②r(t)=‖h(t)−c(t−δ)‖(px,drag 段,active 帧);③p50/p95/max 三判据对 τ 表;④报告 delta_ms。drag 中任一帧 state=missing → FAIL(reason="handle_lost") | intent_clock_domain≠os_monotonic;drag 帧数 < 20 |
| A4 | `a04_delta_slope.py` | x=意图沿轴累计位移,y=观测沿轴累计位移(均相对 drag 起点,已按 δ 平移);OLS slope;判据 \|slope−1\| 对 τ | 行程 < 300 px 或样本 < 40(reason="insufficient_travel");clock domain 同上 |
| A5 | `a05_continuity.py` | 每相邻帧:‖Δh‖ − v(t)·Δt_frame,v 取意图重采样瞬时速度;max 超出量对 τ | — |
| A6 | `a06_monotone.py` | 沿拖动轴投影的逐帧位移,反向累计最大幅度对 τ(单侧) | — |
| A7 | `a07_isolated.py` | 其他每个 handle:drag 窗口内相对 hover 末基线的 max 位移;全体 max 对 τ | 其他 handle 数为 0 |
| A8 | `a08_axis_locked.py` | 观测 px 反演 world;位移在 drag_axis 正交方向分量的 max 对 τ(在 handle 当前位置查 s) | calib None / validity≠full / 外推区 |
| A9 | `a09_clamped.py` | ①确证到限:存在连续 3 帧 \|Δw\| ≤ σ_w 且同期意图速度 ≥ 2 px/帧;②饱和后 \|w−limit\| 对 τ₂;③饱和段增量对 τ₁ | spec 无 limit / calib 不可用 / 未确证到限(reason="limit_not_reached") |
| A10 | `a10_metric_delta.py` | w_before=hover 末 5 帧反演均值,w_after=settle 末 5 帧反演均值;Δw 沿轴;\|Δw−delta_spec\| 对 τ;σ 按 §6.4 A10 式(s₁,s₂ 取两点局部尺度) | spec 无 delta_spec_m / calib 不可用 / snap 开启且未提供 snap 修正(reason="snap_active",P2 用例后续支持) |
| A11 | `a11_perspective_size.py` | L_obs=max(bbox 宽,高)(px,drag 前 hover 段中位);L_exp=expected_screen_size_m·s(handle 位置);\|L_obs/L_exp−1\| 对 τ_rel | **L_obs < 30 px**(reason="too_small",必须入报告)/ calib 不可用 / spec 无尺寸 |
| A12 | `a12_appearance_change.py` | hover 段中位帧 bbox crop vs default 基线 crop:p=显著变化像素占比(阈值=max(3·1.4826·MAD_local, 8 灰度级));p > τ → 状态有反馈 = PASS(方向注意:期望"有变化") | noise_floor None / 无 default 基线 crop |
| A13 | `a13_settled.py` | settle 末 0.5 s:①max 成对位移对 τ₁;②位置 OLS 趋势 \|slope\| < 2.0 px/s。双条件同时满足才 PASS | settle 窗口 < 0.5 s |

**故障注入映射(selftest 的验收依据,子文档 B §10.1):**

| 注入(Δ 幅度) | 必须 FAIL | 必须仍 PASS |
|---|---|---|
| shift_handle +5 px | A3(p95 或 max) | A4 |
| shift_handle +2 px | —(不得翻转) | A3 |
| scale_response 0.95 | A4 | A1 |
| delay_handle +80 ms | A3 | A13 |
| spike_frame +15 px | A5、A3(max) | A3(p50) |
| cross_axis +20 mm(等价 px 按 s 换算) | A8 | A1 |
| move_other +8 px | A7 | A3 |
| rebound_tail 5 px/s | A13(趋势) | A5 |

---

## 8. 边界纪律与降级矩阵

### 8.1 静态强制(T007 测试,CI 必跑)

1. `src/vir/**` 禁止 import:`vir_platform_win`、`vir_adapter_ue`、`dxcam`、`pygame`、`ctypes`、`winreg`、`msvcrt`。
2. `src/vir/**` 源码(含注释)禁止出现词:`Unreal`、`UE5`、`Slate`、`UMG`、`Lumen`(大小写不敏感)。
3. `src/vir/assertions/**` 额外禁止 import `vir.ports`、`vir.perception`、`vir.orchestrator`(断言只消费契约)。
4. 适配器实现不得 import `vir.assertions` / `vir.tolerance`(依赖单向)。

### 8.2 降级矩阵(子文档 C §9,代码化为 `DegradationRecord.code`)

| code | 触发 | 失效谓词 | 报告要求 |
|---|---|---|---|
| `no_appearance_keys` | S5 缺失 | 全部 | 系统拒绝运行(VirError) |
| `no_input_path` | S2 三路径全失败 | A1,A3–A10,A13 | 显式"未验证输入路径" |
| `geometry_unavailable` | S3 缺失 / calib invalid | A8–A11 | "几何层不可用" |
| `spec_unconfirmed` | S4 字段 None | A9,A10 | "规格未确认" |
| `render_nondeterministic` | S1 失败,走方案 B | τ 全面重推导 | σ_px 上升 + 新 feasible |
| `camera_moved` | SSIM < 0.98 | 本轮全部作废 | 要求重跑 |
| `calibration_viewport_mismatch` | viewport 变化 | A8–A11 | 要求重标 |
| `extrapolated` | 凸包外 | 该定量断言 SKIPPED | 标记外推 |
| `level_c_not_installed` | 检测降级到 C | 该 handle 感知不可用 | 登记训练需求 |

**禁止静默降级。** 每个 code 必须出现在 report.md 的降级小节。

---

## 9. CLI 与运行流程

入口 `vir = vir.cli:main`(pyproject scripts)。子命令:

| 命令 | 行为 |
|---|---|
| `vir calibrate --project P --image IMG [--locate auto]` | 建标定 → calibration.json + 门禁报告 |
| `vir derive --project P --calibration C [--sigma-json S]` | 容差推导 → tolerances.json(全谓词 τ/MDR/feasible) |
| `vir run --project P --case CASE [--synthetic-app]` | 会话执行 → trace 目录 + 评估 + 报告 |
| `vir evaluate --trace DIR [--repeat-gate N]` | 离线重放评估(Trace-first 主路径) |
| `vir selftest [--seeds 30]` | 故障注入自检 → selftest_report.json,退出码非 0 即失败 |
| `vir probe --hwnd HWND` | 输入能力探针(Windows)→ probe_report.json |
| `vir m0 --project P` | M0 16 项清单 → m0_report.json |

退出码:0 全 PASS;1 存在 FAIL;2 存在 INFEASIBLE/降级但无 FAIL;3 运行错误。

---

## 10. 验收体系与里程碑映射

| 里程碑 | 判定命令 | 对应任务 |
|---|---|---|
| 契约冻结 | `pytest tests/contracts` 全绿 + T007 边界测试绿 | T001–T007 |
| M2(几何) | `pytest tests/geometry` 全绿(合成 H 解析真值,反演误差 < 1 px) | T008–T014 |
| M4/M5(断言+回放,纯内核) | `pytest tests/assertions tests/trace` 全绿 + `vir selftest` 达标 | T015–T035 |
| M3(感知) | `pytest tests/perception` 全绿(合成图集) | T036–T040 |
| M1(L0) | `pytest tests/l0` 全绿 | T041–T043 |
| 报告 | `pytest tests/report` 全绿 | T044–T045 |
| M0(平台探针) | Windows 真机 `vir probe` + `pytest -m integration tests/platform` | T046–T049 |
| 端到端(合成应用) | `pytest -m integration tests/e2e`:P0 绿;各 defect flag 红 | T050–T053 |
| M0(UE 接入) | 真机 `vir m0` 16 项逐项 pass/manual 有证据 | T054–T057 |
| M6 | UE 项目 P0/P1 用例全绿或显式降级 | T058–T059 后接入执行 |
| M7(VLM) | 本期只交付 `vir/l6` 接口占位与规则文档,不实现模型 | 不在任务书 |

**总验收:`pytest -m "not integration"` 全绿 + `vir selftest` 达标 + T007 边界测试绿。任何任务不得以破坏这三者为代价。**

---

## 11. 开放问题的默认处置(规划文档"待决策事项")

| # | 问题 | 默认处置(实现按此,答案到来后改数据不改代码) |
|---|---|---|
| 1 | handle 物理形式 | `HandleSpec.handle_class` 显式声明;synthetic 项目两类各一 |
| 2 | SendInput 是否被过滤 | 探针任务 T049 回答;失败走 P2/P3,clock_domain 字段已预留 |
| 3 | 尺寸上下限基准 | `WorldReference.surface_note` 必填;未确认时 limit 置 None → A9 SKIPPED |
| 4 | Δ_spec | `delta_spec_px` 默认 3.0;feasible=False 如实报告,禁止放宽 τ |
| 5 | 吸附规则 | `snap_step_m` 默认 None(关);开启时 A10 SKIPPED(reason="snap_active")直至 P2 支持 |
| 6 | 测试渲染 profile | S1 先尝试方案 A,失败自动方案 B(σ_rnd 实测回填) |
| 7 | 视口边界行为 | CaseSpec 提供 `boundary_behavior: clamp/cancel/continue`,模板默认 `clamp`,未确认则该用例标 manual |
| 8 | intent_clock_domain ≠ os_monotonic | A3/A4 SKIPPED(reason="clock_domain_mismatch");接入 P2 时需在适配器内做 tick↔QPC 映射后声明 os_monotonic |

---

## 12. 与规划文档的差异决策记录(ADR)

| # | 决策 | 理由 |
|---|---|---|
| ADR-1 | **H 定义在 world(m)→px**,契约存 uv,几何在 px 域计算 | 规划文档 §12(归一化)与子文档 A §3.1(建议归一化)同 σ(px)存在单位歧义;px 域使 s、σ_p、误差传播零换算。归一化仍用于契约与分辨率无关性 |
| ADR-2 | **像素域 τ 向上取整到 0.5 px 网格** | 规划文档只有"→ 取 4.5 px"等示例无规则;本规则精确复现全部示例值(A1 4.15→4.5,A2 3.90→4.0,A6 5.51→6.0,A13 5.87→6.0) |
| ADR-3 | **σ_rnd(px)= 检测器在静态连拍上的质心抖动 std**;MAD 灰度图只用于 A12 与图像差分门限 | 规划文档把"渲染噪声(灰度级)"与"σ_rnd(px)"混写,无换算定义;质心抖动是直接可测的 px 域量,物理意义正确 |
| ADR-4 | **取消额外 15% 安全系数**,σ_px=RSS 精确值,k 用 scipy 精确分位数 | 子文档 B §5.1"统一用 1.3 并保留 15%"语义不明;三档判定(1.5τ FAIL)已提供余量;精确公式可复算 |
| ADR-5 | **凸包惩罚定值化:内 1.5 / 外 4.0 / 远外 8.0**,默认禁止外推定量断言 | 子文档 A §6.4 给的是区间;取保守上界并允许 MC 校准;默认禁止外推是其"更保守做法" |
| ADR-6 | **A3 三判据系数 2.6/5.2/10.4 × σ_static** | 把子文档 B 的固定 2/4/8 px 还原为对 σ 的比例(默认 σ 下精确复现 2/4/8),使 σ 变化时阈值自动随推导更新(§21.2 的核心诉求) |
| ADR-7 | **新增合成被测应用(tools/synthetic_app)作为第一验收目标** | 落实 §21.3"每层都有替身";使 65% 内核工程量在无 UE 环境下可开发、可验收、可故障注入;UE 成为纯数据/开关接入 |
| ADR-8 | **A2 语义:负向用例"无响应"= PASS** | 消除"应不通过"的表述歧义(规划文档 §10.3);用例期望与谓词判定解耦 |
| ADR-9 | **feasible=False 的通过与降级用 SKIPPED/INFEASIBLE 显式建模** | 落实"禁止静默通过/静默降级"为类型系统约束而非口头纪律 |
| ADR-10 | **本期不实现级别 C(关键点网络)与 L6 VLM 模型**,只交付注册接口+降级 | M7 按需;避免任务书包含需训练数据的不可验收任务 |
