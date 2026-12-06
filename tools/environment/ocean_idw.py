"""Registered interpolation and JSON conversion for daily weather grids."""

import math
import numpy as np

RADIUS = 1
MIN_NEIGHBOURS = 3
MIN_SECTORS = 3


def serialized(values: np.ndarray) -> list[object]:
    return [None if not np.isfinite(v) else round(float(v), 7) for v in values.ravel()]


def direction_sector(di: int, dj: int) -> int:
    return int(math.floor((math.atan2(di, dj) + math.pi) * (8.0 / (2.0 * math.pi)))) % 8


def interpolate_group(
    arrays: list[np.ndarray], water: np.ndarray, missing: np.ndarray, circular: bool
) -> tuple[list[np.ndarray], int, int, int]:
    """Fill only supported water gaps using 8-neighbour inverse-distance weights."""
    values = np.stack(arrays, axis=-1).astype(float, copy=True)
    joint_missing = missing.copy()
    for k in range(values.shape[-1]):
        joint_missing |= ~np.isfinite(values[:, :, k])
    targets = np.argwhere(water & joint_missing)
    input_missing = int(len(targets))
    valid = water & np.all(np.isfinite(values), axis=-1) & ~joint_missing
    filled = 0

    for i, j in targets:
        weights: list[float] = []
        neighbours: list[np.ndarray] = []
        sectors: set[int] = set()
        for di in range(-RADIUS, RADIUS + 1):
            for dj in range(-RADIUS, RADIUS + 1):
                if di == 0 and dj == 0:
                    continue
                ni, nj = i + di, j + dj
                if ni < 0 or ni >= water.shape[0] or nj < 0 or nj >= water.shape[1]:
                    continue
                # The full bounding rectangle must be open water. This excludes
                # interpolation stencils that cross a physical land/obstacle cell.
                if not np.all(water[min(i, ni) : max(i, ni) + 1, min(j, nj) : max(j, nj) + 1]):
                    continue
                if not valid[ni, nj]:
                    continue
                weights.append(1.0 / float(di * di + dj * dj))
                neighbours.append(values[ni, nj, :])
                sectors.add(direction_sector(di, dj))
        if len(neighbours) < MIN_NEIGHBOURS or len(sectors) < MIN_SECTORS:
            continue
        w = np.asarray(weights, dtype=float)
        matrix = np.asarray(neighbours, dtype=float)
        if circular:
            angles = np.deg2rad(matrix[:, 0])
            sin_sum = float(np.sum(w * np.sin(angles)))
            cos_sum = float(np.sum(w * np.cos(angles)))
            if math.hypot(sin_sum, cos_sum) <= 1e-10 * float(w.sum()):
                continue
            estimate = np.asarray([math.degrees(math.atan2(sin_sum, cos_sum)) % 360.0])
        else:
            estimate = np.sum(matrix * w[:, None], axis=0) / float(w.sum())
        values[i, j, :] = estimate
        filled += 1

    residual = input_missing - filled
    return [values[:, :, k] for k in range(values.shape[-1])], input_missing, filled, residual
