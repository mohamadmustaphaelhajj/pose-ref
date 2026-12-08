"""Measure short arm and bar movements during a video-derived jerk window."""

import subprocess

import numpy as np

from clean_jerk_features import plate_pair
from compare_overhead_control import longest_run, visible_arms

FPS = 12
WINDOW_S = 6
WIDTH, HEIGHT = 640, 360


def overhead_mask(points):
    rise = points[:, 1:3, 1] - points[:, 5:7, 1]
    return visible_arms(points) & (rise > 0.30).all(axis=1)


def window_start(coarse, duration):
    """Position the window from pose alone, using the tail when the catch is uncertain."""
    hold = longest_run(overhead_mask(coarse))
    latest = max(0.0, duration - WINDOW_S)
    if hold.stop - hold.start < 2:
        return latest
    catch = hold.start * duration / len(coarse)
    return min(latest, max(0.0, catch - 1.0))


def extract_window(path, start, duration, tracker):
    raw = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "1",
        "-filter_threads", "1", "-ss", str(start), "-i", str(path),
        "-t", str(duration), "-map", "0:v:0", "-an",
        "-vf", f"fps={FPS}:start_time=0,scale={WIDTH}:{HEIGHT}",
        "-c:v", "rawvideo", "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "pipe:1",
    ], timeout=60)
    frames = np.frombuffer(raw, np.uint8).reshape(-1, HEIGHT, WIDTH, 3)
    if not len(frames):
        raise ValueError(f"No frames decoded from {path}")
    points = tracker.track(frames, len(frames) / FPS)
    normalized, valid = tracker.normalize(points, (HEIGHT, WIDTH))
    bar = np.full(len(points), np.nan, dtype=np.float32)
    hips, shoulders, wrists = (points[:, j:j + 2, :2].mean(axis=1) for j in (7, 1, 5))
    torso = np.linalg.norm(shoulders - hips, axis=1)
    for i in np.flatnonzero(valid & overhead_mask(normalized)):
        pair = plate_pair(frames[i], points[i, 5:7, :2], torso[i])
        if pair is not None:
            bar[i] = (pair[1] - wrists[i, 1]) / torso[i]
    return normalized, bar


def arm_angles(points):
    upper = points[:, 1:3, :2] - points[:, 3:5, :2]
    lower = points[:, 5:7, :2] - points[:, 3:5, :2]
    product = np.linalg.norm(upper, axis=2) * np.linalg.norm(lower, axis=2)
    cosine = (upper * lower).sum(axis=2) / np.maximum(product, 1e-6)
    return np.degrees(np.arccos(np.clip(cosine, -1, 1)))


def feature_vector(points, bar, stride=1):
    """Compare elbow extension and flexion within a single observed overhead run."""
    points, bar = points[::stride], bar[::stride]
    hold = longest_run(overhead_mask(points))
    angles = arm_angles(points[hold])
    # Ignore isolated one-frame swings in the projected angles.
    if len(angles) >= 3:
        angles = np.median(np.stack((angles[:-2], angles[1:-1], angles[2:])), axis=0)
    gain, relock = 0.0, 0.0
    search = round(1.5 * FPS / stride)
    if len(angles) >= 2:
        catch = angles[:search]
        gain = float((catch - np.minimum.accumulate(catch, axis=0)).max())
        earlier = np.maximum.accumulate(angles, axis=0)
        later = np.maximum.accumulate(angles[::-1], axis=0)[::-1]
        relock = float((np.minimum(earlier, later) - angles).max())
    overhead = bar[hold]
    present = overhead[np.isfinite(overhead)]
    bar_range = 0.0
    if len(present) >= 3:
        bar_range = float(np.percentile(present, 90) - np.percentile(present, 10))
    return (gain, relock), (bar_range,), len(present), len(overhead)
