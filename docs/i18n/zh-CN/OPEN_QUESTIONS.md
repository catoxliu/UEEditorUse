# UE wall template — open questions

[English](../../../projects/ue_wall_TEMPLATE/OPEN_QUESTIONS.md)

Each answer changes data, not code. Until answered, the listed predicates are blocked.

## SPEC §11 open items

1. **handle 物理形式** — screen-space or world-space? *Blocks A11.*
2. **SendInput 是否被过滤** — probe first; fallback to P2/P3. *Blocks A1, A3–A10, A13.*
3. **尺寸上下限的判定基准** — inner/outer surface, thickness? *Blocks A9.*
4. **Δ_spec** — smallest meaningful regression. *Blocks feasibility of every predicate.*
5. **吸附规则 / 步长** — enabled? step size? *Blocks A10.*
6. **测试渲染 profile** — can cvars be fixed in this build? *Blocks A11, A12; changes sigma_rnd.*
7. **视口边界行为** — clamp / cancel / continue? *Blocks A9 and drag cases at the border.*
8. **intent_clock_domain ≠ os_monotonic** — can the adapter map ticks to QPC? *Blocks A3, A4.*

## Adapter §6.3 questions

9. **拖动轴** — single world axis or face-local axis, and does it rotate with the wall? *Blocks A8.*
10. **尺寸上下限基准** — same as item 3; confirm for UE project. *Blocks A9.*
11. **吸附步长** — numeric value and configurability. *Blocks A10.*
12. **拖到视口边界** — exact product behavior. *Blocks A9.*
13. **最小可接受回归幅度 Δ_spec** — numeric pixel or metre value. *Blocks feasible calculations.*
