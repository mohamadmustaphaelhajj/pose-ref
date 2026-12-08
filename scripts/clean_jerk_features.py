"""Detect movement phases and plate pairs in clean-and-jerk footage."""

import cv2
import numpy as np
import torch

from train_pilot import JOINTS, decode

POSE_CHANNELS = 3 * len(JOINTS)
PHASE_CHANNELS = 5
BAR_CHANNELS = 4
SAMPLE_FRAMES = 48

# OpenCV hue ranges. Matching the same color on both ends helps reject
# spectators and platforms. Color and plate size are discarded before scoring.
HUES = ((0, 9), (170, 179), (10, 38), (39, 83), (90, 131))


def plate_pair(frame, wrists, torso):
    """Return the center of a plausible plate pair, or None."""
    mid_x, mid_y = wrists.mean(axis=0)
    height, width = frame.shape[:2]
    x0 = max(0, int(mid_x - 4.5 * torso))
    x1 = min(width, int(mid_x + 4.5 * torso) + 1)
    y0 = max(0, int(mid_y - 0.8 * torso))
    y1 = min(height, int(mid_y + 0.8 * torso) + 1)
    if x1 <= x0 or y1 <= y0:
        return None
    hsv = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_RGB2HSV)
    best = None
    for low, high in HUES:
        mask = cv2.inRange(hsv, (low, 105, 70), (high, 255, 255))
        count, _, stats, centers = cv2.connectedComponentsWithStats(mask, connectivity=8)
        left, right = [], []
        for index in range(1, count):
            _, _, w, h, area = stats[index]
            if not (0.18 * torso <= h <= 1.45 * torso and w >= 2 and w <= 1.35 * torso
                    and area >= 0.024 * torso ** 2 and area / (w * h) >= 0.32):
                continue
            x, y = centers[index] + [x0, y0]
            offset = abs(x - mid_x) / torso
            if not 0.8 <= offset <= 4.4 or abs(y - mid_y) > 0.65 * torso:
                continue
            (left if x < mid_x else right).append((x, y, area))
        for lx, ly, la in left:
            for rx, ry, ra in right:
                if min(la, ra) / max(la, ra) < 0.25 or abs(ly - ry) > 0.55 * torso:
                    continue
                alignment = (abs(ly - ry) + abs((ly + ry) / 2 - mid_y)) / torso
                centering = abs((lx + rx) / 2 - mid_x) / torso
                quality = alignment + 0.45 * centering + 0.18 * abs(np.log(la / ra))
                if best is None or quality < best[0]:
                    best = quality, np.array([(lx + rx) / 2, (ly + ry) / 2])
    return best[1] if best is not None and best[0] < 1.05 else None


def first_sustained(mask, start=0):
    """Return the first pair of consecutive visible samples in the state."""
    hits = np.flatnonzero(mask[:-1] & mask[1:])
    return next((int(index) for index in hits if index >= start), len(mask))


def phase_channels(points, valid):
    shoulders = points[:, [1, 2], 1].mean(axis=1)
    wrists = points[:, [5, 6], 1]
    elbows = points[:, [3, 4], 1]
    observed = valid & (points[:, [3, 4, 5, 6], 2] >= 0.5).all(axis=1)
    wrist_height = wrists.mean(axis=1)
    lower = observed & (wrist_height > 0.15)
    setup = first_sustained(lower)
    rack = observed & (abs(wrist_height - shoulders) <= 0.40) & ((elbows - wrists).mean(axis=1) > 0.05)
    rack_start = first_sustained(rack, setup + 1)
    overhead = observed & (wrists < shoulders[:, None] - 0.40).all(axis=1)
    overhead_start = first_sustained(overhead, rack_start + 1)
    return_start = first_sustained(observed & (wrist_height > shoulders - 0.15), overhead_start + 1)

    phases = np.zeros((len(points), PHASE_CHANNELS), dtype=np.float32)
    if setup < len(points):
        phases[setup:rack_start, 0] = 1
        phases[rack_start:overhead_start, 1] = 1
        phases[overhead_start:return_start, 2] = 1
        phases[return_start:, 3] = 1
    phases[:, :4] *= observed[:, None]
    phases[:, 4] = overhead
    starts = tuple(None if index == len(points) else index for index in (rack_start, overhead_start, return_start))
    return phases, starts


def extract_features(model, path, duration):
    frames = decode(path, duration, SAMPLE_FRAMES, 320, 180)
    points = model.track(frames, duration)
    normalized, valid = model.normalize(points, frames.shape[1:3])
    phases, starts = phase_channels(normalized, valid)
    hips = points[:, [7, 8], :2].mean(axis=1)
    shoulders = points[:, [1, 2], :2].mean(axis=1)
    lengths = np.linalg.norm(shoulders - hips, axis=1)
    bar = np.zeros((SAMPLE_FRAMES, BAR_CHANNELS), dtype=np.float32)
    centers = np.full((SAMPLE_FRAMES, 2), np.nan, dtype=np.float32)
    wrist_visible = valid & (points[:, [5, 6], 2] >= 0.5).all(axis=1)
    if valid.any():
        scale = np.median(lengths[valid])
        for index in np.flatnonzero(wrist_visible):
            candidate = plate_pair(frames[index], points[index, [5, 6], :2], lengths[index])
            if candidate is not None:
                centers[index] = candidate
                bar[index, :2] = (candidate - hips[index]) / scale
                bar[index, 2] = (shoulders[index, 1] - candidate[1]) / scale
                bar[index, 3] = 1
    features = np.column_stack((normalized.reshape(SAMPLE_FRAMES, -1), phases, bar))
    return torch.from_numpy(features.T.copy()), float(valid.mean()), starts, centers
