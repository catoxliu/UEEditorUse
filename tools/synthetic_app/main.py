"""Synthetic perspective wall with draggable handles and injectable defects."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

from vir.contracts.observation import HandleClass, HandleState
from vir.geometry.coords import px_to_uv
from vir.geometry.face import local_scale_from_homography
from vir.geometry.homography import apply_h

VIEWPORT = (1280, 720)
WALL_SIZE_M = (4.0, 3.0)
LIMITS_M = (0.5, 3.5)
HIT_RADIUS_PX = 12.0
H_TRUE = np.array([[120.0, 20.0, 100.0], [10.0, 110.0, 50.0], [0.01, 0.005, 1.0]], dtype=np.float64)
H_INV = np.linalg.inv(H_TRUE)


def _hsv_for(state: HandleState, class_name: HandleClass) -> tuple[int, int, int]:
    table = {
        HandleState.default: (120, 255, 255),
        HandleState.hover: (30, 255, 255),
        HandleState.active: (0, 255, 255),
        HandleState.disabled: (0, 0, 128),
    }
    if class_name is HandleClass.screen_space:
        base = table[state]
        return (base[0], max(0, base[1] - 20), base[2])
    return table[state]


class WallModel:
    """Pure logic model for the synthetic wall (no pygame dependency)."""

    HANDLES: dict[str, dict[str, Any]] = {
        "h_world_left": {
            "world": (1.0, 0.5),
            "class": HandleClass.world_space,
            "size_m": 0.4,
        },
        "h_world_right": {
            "world": (2.0, 0.5),
            "class": HandleClass.world_space,
            "size_m": 0.4,
        },
        "h_screen_left": {
            "world": (1.5, 0.8),
            "class": HandleClass.screen_space,
            "size_px": 16.0,
        },
        "h_screen_right": {
            "world": (2.5, 0.8),
            "class": HandleClass.screen_space,
            "size_px": 16.0,
        },
    }

    def __init__(self, **defects: float | bool) -> None:
        self.world = {
            handle_id: np.array(spec["world"], dtype=np.float64)
            for handle_id, spec in self.HANDLES.items()
        }
        self.states = {handle_id: HandleState.default for handle_id in self.HANDLES}
        self.active_id: str | None = None
        self.start_world: np.ndarray | None = None
        self.hover_id: str | None = None
        self.defects = defects
        self.time_s = 0.0
        self.frame_index = 0
        self.release_world: np.ndarray | None = None
        self.release_time = 0.0
        self.other_offset_px = np.zeros(2, dtype=np.float64)
        self.lag_buffer: list[tuple[float, np.ndarray]] = []

    def handle_size_px(self, handle_id: str) -> float:
        spec = self.HANDLES[handle_id]
        if spec["class"] is HandleClass.screen_space:
            return float(spec["size_px"])
        world = self.world[handle_id]
        scale = float(local_scale_from_homography(H_TRUE, world))
        return float(spec["size_m"]) * scale

    def handle_pixel(self, handle_id: str) -> np.ndarray:
        world = self.world[handle_id].copy()
        shift = float(self.defects.get("defect_shift_px", 0.0) or 0.0)
        if handle_id != self.active_id:
            world = world + np.array([0.0, 0.0])
        point = apply_h(H_TRUE, world)
        if self.defects.get("defect_cross_mm") and handle_id == self.active_id:
            point = point + np.array([0.0, float(self.defects["defect_cross_mm"]) / 1000.0 * 100.0])
        point = point + np.array([shift, 0.0])
        if handle_id not in (self.active_id, None) and self.active_id is not None:
            point = point + self.other_offset_px
        if (
            self.defects.get("defect_spike")
            and self.active_id == handle_id
            and self.frame_index % 60 == 0
        ):
            point = point + np.array([15.0, 0.0])
        return point

    def hit_test(self, point_px: tuple[float, float]) -> str | None:
        best: str | None = None
        best_distance = HIT_RADIUS_PX
        for handle_id in self.HANDLES:
            center = self.handle_pixel(handle_id)
            distance = float(np.linalg.norm(np.asarray(point_px) - center))
            if distance <= best_distance:
                best_distance = distance
                best = handle_id
        return best

    def hover(self, point_px: tuple[float, float]) -> None:
        hovered = self.hit_test(point_px)
        for handle_id in self.HANDLES:
            if handle_id == self.active_id:
                continue
            self.states[handle_id] = (
                HandleState.hover if handle_id == hovered else HandleState.default
            )
        self.hover_id = hovered

    def press(self, point_px: tuple[float, float]) -> str | None:
        handle_id = self.hit_test(point_px)
        if handle_id is None:
            return None
        self.active_id = handle_id
        self.start_world = self.world[handle_id].copy()
        self.states[handle_id] = HandleState.active
        self.other_offset_px = np.zeros(2, dtype=np.float64)
        return handle_id

    def _pointer_world(self, point_px: tuple[float, float]) -> np.ndarray:
        return apply_h(H_INV, np.asarray(point_px, dtype=np.float64))

    def move(self, point_px: tuple[float, float]) -> None:
        if self.active_id is None:
            self.hover(point_px)
            return
        pointer = self._pointer_world(point_px)
        target_u = float(pointer[0])
        target_u = min(max(target_u, LIMITS_M[0]), LIMITS_M[1])
        if self.defects.get("defect_dead"):
            target_u = float(self.start_world[0])
        factor = float(self.defects.get("defect_scale", 1.0) or 1.0)
        target_u = float(self.start_world[0]) + factor * (target_u - float(self.start_world[0]))
        target_u = min(max(target_u, LIMITS_M[0]), LIMITS_M[1])
        if self.defects.get("defect_other_move_px") and self.active_id:
            self.other_offset_px = np.array([float(self.defects["defect_other_move_px"]), 0.0])
        world = self.world[self.active_id].copy()
        world[0] = target_u
        lag_ms = float(self.defects.get("defect_lag_ms", 0.0) or 0.0)
        self.lag_buffer.append((self.time_s, world.copy()))
        if lag_ms > 0.0:
            cutoff = self.time_s - lag_ms / 1000.0
            delayed = [item for item in self.lag_buffer if item[0] <= cutoff]
            if delayed:
                world = delayed[-1][1].copy()
                world[1] = self.world[self.active_id][1]
        self.world[self.active_id] = world

    def release(self) -> None:
        if self.active_id is None:
            return
        self.release_world = self.world[self.active_id].copy()
        self.release_time = self.time_s
        self.states[self.active_id] = HandleState.default
        self.active_id = None
        self.other_offset_px = np.zeros(2, dtype=np.float64)

    def tick(self, dt_s: float) -> None:
        self.time_s += dt_s
        self.frame_index += 1
        rate = float(self.defects.get("defect_rebound_px_s", 0.0) or 0.0)
        if self.release_world is not None and rate > 0.0:
            elapsed = self.time_s - self.release_time
            rebound_world = -rate * elapsed * 0.01
            for handle_id, spec in self.HANDLES.items():
                world = self.world[handle_id]
                world[0] = min(
                    max(float(spec["world"][0]) + rebound_world, LIMITS_M[0]), LIMITS_M[1]
                )
            if elapsed > 0.5:
                self.release_world = None

    def handle_uv(self, handle_id: str) -> tuple[float, float]:
        point = self.handle_pixel(handle_id)
        uv = px_to_uv(point, VIEWPORT)
        return (float(uv[0]), float(uv[1]))

    def export_truth(self) -> dict[str, Any]:
        return {
            "version": "1.0",
            "H_true": H_TRUE.tolist(),
            "viewport": list(VIEWPORT),
            "wall_size_m": list(WALL_SIZE_M),
            "handles": {
                handle_id: {
                    "world": [float(value) for value in self.world[handle_id]],
                    "class": spec["class"].value,
                    "state": self.states[handle_id].value,
                    "pixel": [float(value) for value in self.handle_pixel(handle_id)],
                }
                for handle_id, spec in self.HANDLES.items()
            },
        }


def _draw_wall(surface: Any, pygame: Any) -> None:
    corners = apply_h(H_TRUE, np.array([[0.0, 0.0], [4.0, 0.0], [4.0, 3.0], [0.0, 3.0]]))
    pygame.draw.polygon(surface, (70, 70, 90), [tuple(point) for point in corners], 3)
    bottom = apply_h(H_TRUE, np.array([[0.0, 0.0], [4.0, 0.0]]))
    pygame.draw.line(surface, (120, 120, 160), tuple(bottom[0]), tuple(bottom[1]), 2)


def _state_color(state: HandleState, class_name: HandleClass) -> tuple[int, int, int]:
    hsv = _hsv_for(state, class_name)
    import colorsys

    r, g, b = colorsys.hsv_to_rgb(hsv[0] / 180.0, hsv[1] / 255.0, hsv[2] / 255.0)
    return (int(r * 255), int(g * 255), int(b * 255))


def main(argv: list[str] | None = None) -> int:
    """Run the interactive synthetic application."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--defect-shift-px", type=float, default=0.0)
    parser.add_argument("--defect-scale", type=float, default=1.0)
    parser.add_argument("--defect-lag-ms", type=float, default=0.0)
    parser.add_argument("--defect-spike", action="store_true")
    parser.add_argument("--defect-rebound-px-s", type=float, default=0.0)
    parser.add_argument("--defect-cross-mm", type=float, default=0.0)
    parser.add_argument("--defect-other-move-px", type=float, default=0.0)
    parser.add_argument("--defect-dead", action="store_true")
    parser.add_argument("--export-truth", type=Path)
    args = parser.parse_args(argv)

    import pygame

    model = WallModel(
        defect_shift_px=args.defect_shift_px,
        defect_scale=args.defect_scale,
        defect_lag_ms=args.defect_lag_ms,
        defect_spike=args.defect_spike,
        defect_rebound_px_s=args.defect_rebound_px_s,
        defect_cross_mm=args.defect_cross_mm,
        defect_other_move_px=args.defect_other_move_px,
        defect_dead=args.defect_dead,
    )
    pygame.init()
    screen = pygame.display.set_mode(VIEWPORT)
    pygame.display.set_caption("vir-synthetic-wall")
    clock = pygame.time.Clock()
    dragging = False
    running = True
    while running:
        dt = clock.tick(60) / 1000.0
        model.tick(dt)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEMOTION:
                if dragging:
                    model.move(event.pos)
                else:
                    model.hover(event.pos)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                dragging = model.press(event.pos) is not None
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                model.release()
                dragging = False
        screen.fill((18, 18, 22))
        _draw_wall(screen, pygame)
        for handle_id, spec in WallModel.HANDLES.items():
            center = model.handle_pixel(handle_id)
            size = model.handle_size_px(handle_id)
            color = _state_color(model.states[handle_id], spec["class"])
            pygame.draw.circle(
                screen, color, (int(center[0]), int(center[1])), max(4, int(size / 2))
            )
        pygame.display.flip()

    if args.export_truth is not None:
        args.export_truth.parent.mkdir(parents=True, exist_ok=True)
        args.export_truth.write_text(json.dumps(model.export_truth(), indent=2), encoding="utf-8")
    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
