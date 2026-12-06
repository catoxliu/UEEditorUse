# UE wall template — open questions

Each answer changes data, not code. Until answered, the listed predicates are blocked.

[Simplified Chinese reference](../../docs/i18n/zh-CN/OPEN_QUESTIONS.md)

## SPEC section 11 open items

1. **Handle physical form** — screen-space or world-space? *Blocks A11.*
2. **SendInput filtering** — probe first; fall back to P2/P3. *Blocks A1, A3–A10 and A13.*
3. **Size-limit basis** — inner surface, outer surface or including thickness? *Blocks A9.*
4. **Delta_spec** — smallest meaningful regression. *Blocks feasibility of every predicate.*
5. **Snap rule and step** — enabled? step size? *Blocks A10.*
6. **Test render profile** — can cvars be fixed in this build? *Blocks A11 and A12; changes sigma_rnd.*
7. **Viewport boundary behavior** — clamp, cancel or continue? *Blocks A9 and border drag cases.*
8. **intent_clock_domain != os_monotonic** — can the adapter map ticks to QPC? *Blocks A3 and A4.*

## Adapter section 6.3 questions

9. **Drag axis** — single world axis or face-local axis, and does it rotate with the wall? *Blocks A8.*
10. **Size-limit basis** — same as item 3; confirm for the UE project. *Blocks A9.*
11. **Snap step** — numeric value and configurability. *Blocks A10.*
12. **Viewport-boundary drag** — exact product behavior. *Blocks A9.*
13. **Minimum acceptable regression Delta_spec** — numeric pixel or metre value. *Blocks feasibility.*
