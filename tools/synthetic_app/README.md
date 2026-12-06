# synthetic_app

`vir-synthetic-wall` — a pygame wall with four draggable handles and injectable defects.

Run:

```
python tools/synthetic_app/main.py [--defect-scale 0.95] [--export-truth truth.json]
```

Handle colors (HSV, OpenCV scale H∈[0,180)):

| state | H | S | V |
|---|---|---|---|
| default | 120 | 255 | 255 |
| hover | 30 | 255 | 255 |
| active | 0 | 255 | 255 |
| disabled | 0 | 0 | 128 |

World-space handles use these keys unchanged; screen-space handles use S−20.
Wall: 4 m × 3 m, limits [0.5, 3.5] m along the bottom edge.
