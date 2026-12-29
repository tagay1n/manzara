"""RGB arrays in, measurements and candidate pixels out. No filesystem or model state."""

from math import atan2, degrees, isfinite
from statistics import median

import cv2 as cv
import numpy as np

VERSION = "103"
# Survey caches depend only on analyze(), independently of correction recipes.
ANALYSIS_VERSION = "103"
# Promotion is a code review decision, never inferred from one good page.
MATURITY = {
    "rotate": "supervised",
    "deskew": "supervised",
    "crop": "supervised",
    "split": "supervised",
    "lighting": "experimental",
    "contrast": "experimental",
    "margin": "experimental",
    "finger": "supervised",
    "backdrop": "supervised",
    "faded": "experimental",
    "perspective": "experimental",
    "dewarp": "experimental",
    "despeckle": "experimental",
}


def _real(value, low, high):
    if type(value) not in (int, float) or not isfinite(value) or not low <= value <= high:
        raise ValueError(f"Expected a number between {low} and {high}")
    return float(value)


def _points(values, count):
    if not isinstance(values, list) or len(values) != count:
        raise ValueError(f"Expected {count} normalized coordinates")
    return [_real(x, 0, 1) for x in values]


def _gray(rgb):
    return cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)


_SIDES = ("left", "top", "right", "bottom")


def _runs(rgb, side):
    """Measure the almost-black scanner bed, ignoring isolated dust within it."""
    rotated = np.rot90(rgb, _SIDES.index(side))
    depth = max(1, round(rotated.shape[1] * 0.12))
    dark = rotated[:, :depth].max(axis=2) <= 42
    _, labels, stats, _ = cv.connectedComponentsWithStats((~dark).astype("uint8"))
    x, y, width, height, area = stats.T
    # Only bridge tiny islands completely surrounded by scanner black.
    enclosed = (x > 0) & (x + width < depth) & (y > 0) & (y + height < len(dark))
    dust = (area <= 10) & enclosed
    dust[0] = False
    dark |= dust[labels]
    # A larger dust fleck can leave a short bar across an otherwise smooth edge.
    # Bridge it only when the two adjacent edge measurements agree beyond it.
    initial = (~dark).argmax(axis=1)
    small = enclosed & (area > 10) & (area <= 36) & (width <= 7) & (height <= 7)
    small[0] = False
    ids = np.flatnonzero(small)
    if ids.size:
        above = initial[y[ids] - 1]
        below = initial[y[ids] + height[ids]]
        small[ids] = (abs(above - below) <= 2) & (np.minimum(above, below) > x[ids] + width[ids] + 2)
        dark |= small[labels]
    widths = (~dark).argmax(axis=1)
    # Decline solid bands deeper than the safety limit and isolated edge flecks.
    widths[widths < 2] = 0
    return widths, dark.all(axis=1)


def _edge_findings(rgb):
    """Flag places where scanner black might have merged with a printed shape."""
    edges = []
    jumps = {}
    for side in _SIDES:
        runs, _ = _runs(rgb, side)
        if np.count_nonzero(runs) < 0.02 * len(runs):
            continue
        edges.append(side)
        # Match the coordinate system of manually bounded masks.
        if side in ("top", "right"):
            runs = runs[::-1]
        depth = rgb.shape[1] if side in ("left", "right") else rgb.shape[0]
        change = np.abs(np.diff(runs))
        indices = np.flatnonzero(change >= max(8, depth * 0.006))
        if indices.size:
            groups = np.split(indices, np.flatnonzero(np.diff(indices) > len(runs) * 0.06) + 1)
            jumps[side] = [
                [round(int(group[0]) / (len(runs) - 1), 5), round(int(group[-1] + 1) / (len(runs) - 1), 5)]
                for group in groups
            ]
    return edges, jumps


def backdrop_mask(rgb, sides):
    if not isinstance(sides, (list, dict)) or not sides or any(side not in _SIDES for side in sides):
        raise ValueError("Choose one or more scanner-bed edges")
    mask = np.zeros(rgb.shape[:2], dtype="uint8")
    solid = {}
    for side in sides:
        runs, solid[side] = _runs(rgb, side)
        view = np.rot90(mask, _SIDES.index(side))
        if isinstance(sides, dict):
            # A dark illustration touching the bed can extend a run inside the paper.
            # Only shorten runs. Measure from top to bottom or left to right.
            limits = sides[side]
            if isinstance(limits, dict):
                threshold = limits.get("threshold")
                if (
                    set(limits) != {"limit", "threshold"}
                    or type(threshold) is not int
                    or not 42 <= threshold <= 145
                ):
                    raise ValueError("Expected limit points and an integer bed threshold from 42 to 145")
                limits = limits["limit"]
                # Reflections on an exposed scanner rail interrupt a black run.
                # Follow only its attached fringe for at most 0.4% of the width.
                strip = np.rot90(rgb, _SIDES.index(side))[:, : max(1, round(view.shape[1] * 0.12))]
                level = strip.max(axis=2)
                light = level > threshold
                extent = np.where(light.any(axis=1), light.argmax(axis=1), strip.shape[1])
                extra = max(2, round(view.shape[1] * 0.004))
                # The outermost pixels may be reflections in front of the black core.
                # A continuous path from the exterior must reach that core. Never
                # bridge a paper gap, even if a printed rule lies immediately behind it.
                band = level[:, :extra]
                core = (band <= 42) & (np.arange(band.shape[1]) < extent[:, None])
                supported = core.any(axis=1)
                reach = np.where(runs >= 2, runs + extra, np.where(supported, extra, 0))
                runs = np.maximum(runs, np.minimum(extent, reach))
            if not isinstance(limits, list) or not 2 <= len(limits) <= 64:
                raise ValueError("Expected 2 to 64 points along the page edge")
            points = np.array([_points(pair, 2) for pair in limits])
            if np.any(np.diff(points[:, 0]) <= 0) or points[:, 1].max() > 0.12:
                raise ValueError("Expected increasing positions and depths up to 0.12")
            positions = np.linspace(0, 1, len(runs))
            if side in ("top", "right"):
                positions = positions[::-1]
            cap = np.interp(positions, *points.T, left=0, right=0) * view.shape[1]
            runs = np.minimum(
                np.where(solid[side], round(view.shape[1] * 0.12), runs), np.floor(cap).astype(int)
            )
        if np.count_nonzero(runs) < 0.02 * len(runs):
            raise ValueError(f"No sustained near-black backdrop on the {side}")
        depth = int(runs.max())
        view[:, :depth] |= np.arange(depth) < runs[:, None]
    if isinstance(sides, dict):
        return mask
    # At a corner two long black strips can each exceed the depth limit.
    # Restrict their intersection to a small, contiguous exterior rectangle.
    for i, side in enumerate(_SIDES):
        above = _SIDES[(i + 1) % 4]
        if side in solid and above in solid:
            view = np.rot90(mask, i)
            rows = solid[side][: view.shape[0] // 25]
            cols = solid[above][::-1][: view.shape[1] // 25]
            height = np.logical_and.accumulate(rows).sum()
            width = np.logical_and.accumulate(cols).sum()
            view[:height, :width] = 1
    return mask


def _paper(rgb):
    gray = _gray(rgb)
    sample = rgb[gray >= np.percentile(gray, 85)]
    return tuple(int(v) for v in np.median(sample, axis=0))


def _baselines(gray):
    """Estimate tilt from separated runs of letter-sized components, ignoring long rules."""
    h, w = gray.shape
    mask = cv.adaptiveThreshold(gray, 255, cv.ADAPTIVE_THRESH_GAUSSIAN_C, cv.THRESH_BINARY_INV, 31, 14)
    n, labels, stats, _ = cv.connectedComponentsWithStats(mask)
    widths, heights = stats[:, 2], stats[:, 3]
    letters = (widths >= 2) & (widths < w * 0.045) & (heights > h * 0.003) & (heights < h * 0.045)
    letters[0] = False
    if n < 20 or letters.sum() < 20:
        return None, 0.0, 0
    size = int(np.median(heights[letters]))
    kernel = cv.getStructuringElement(cv.MORPH_RECT, (max(5, size * 2), 1))
    runs = cv.dilate(letters[labels].astype("uint8"), kernel)
    angles, bands = [], set()
    for c in cv.findContours(runs, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_NONE)[0]:
        x, y, width, height = cv.boundingRect(c)
        if width < 0.12 * w or height > max(3 * size, 0.12 * width):
            continue
        vx, vy, _, _ = cv.fitLine(c, cv.DIST_L1, 0, 0.01, 0.01).ravel()
        angle = degrees(atan2(float(vy), float(vx)))
        if abs(angle) <= 8:
            angles.append(angle)
            bands.add(int(6 * y / h))
    if not angles:
        return None, 0.0, 0
    tilt = median(angles)
    support = sum(abs(a - tilt) < 0.35 for a in angles)
    confidence = min(1.0, support / 10) * support / len(angles) * min(1.0, len(bands) / 3)
    return round(tilt, 3), round(confidence, 3), len(angles)


def _bent_staples(dark, left):
    """Look for two isolated bindings with legs splayed into a diamond."""
    h = dark.shape[0]
    span = round(h * 0.003) * 2 + 1
    shapes = cv.morphologyEx(dark, cv.MORPH_CLOSE, np.ones((span, span), "uint8"))
    pairs = []
    for x, y, w, height, area in cv.connectedComponentsWithStats(shapes)[2][1:].tolist():
        if not (0.05 * h < height < 0.095 * h and 0.2 * height < w < 0.55 * height):
            continue
        if not 0.1 < area / (w * height) < 0.55:
            continue
        part = dark[y : y + height, x : x + w]
        tip = max(1, height // 8)
        ends = np.nonzero(np.vstack((part[:tip], part[-tip:])))[1]
        middle = np.nonzero(part[3 * tip : 5 * tip])[1]
        if ends.size and middle.size and np.ptp(ends) < 0.6 * w and np.ptp(middle) > 0.65 * w:
            pairs.append((left + x + w / 2, y + height / 2, height))
    if len(pairs) == 2:
        top, bottom = sorted(pairs, key=lambda p: p[1])
        if 0.1 * h < top[1] < 0.38 * h and 0.62 * h < bottom[1] < 0.9 * h and 0.8 < top[2] / bottom[2] < 1.25:
            return top[:2], bottom[:2]
    return None, None


def _staples(rgb):
    """Locate two pairs of short vertical staple legs near the spine of a center spread."""
    h, w = rgb.shape[:2]
    if h < 800:
        return None
    left = int(0.46 * w)
    gray = _gray(rgb[:, left : int(0.54 * w)])
    dark = cv.morphologyEx((gray < 125).astype("uint8"), cv.MORPH_CLOSE, np.ones((3, 1), "uint8"))
    # Opening can break a printed frame or drawing into apparent staple legs.
    # Exclude marks attached to tall structures before measuring stroke lengths.
    _, labels, stats, _ = cv.connectedComponentsWithStats(dark)
    isolated = (stats[:, cv.CC_STAT_HEIGHT] <= 0.11 * h).astype("uint8")
    isolated[0] = 0
    strokes = cv.morphologyEx(isolated[labels], cv.MORPH_OPEN, np.ones((round(0.012 * h), 1), "uint8"))
    legs = [
        (left + x + dx / 2, y + dy / 2)
        for x, y, dx, dy, _ in cv.connectedComponentsWithStats(strokes)[2][1:].tolist()
        if 0.015 * h <= dy <= 0.04 * h and 2 <= dx <= 0.18 * dy
    ]

    def pair(low, high):
        zone = [(x, y) for x, y in legs if low * h < y < high * h]
        if len(zone) > 32:
            return None
        matches = [
            ((x + u) / 2, (y + v) / 2)
            for x, y in zone
            for u, v in zone
            if abs(x - u) < 0.003 * w and 0.026 * h < v - y < 0.06 * h
        ]
        if not matches or np.ptp(matches, axis=0)[0] > 0.006 * w:
            return None
        return np.median(matches, axis=0)

    top, bottom = pair(0.1, 0.38), pair(0.62, 0.9)
    if top is None or bottom is None:
        top, bottom = _bent_staples(dark, left)
    if top is None or bottom is None:
        return None
    x, y = top
    u, v = bottom
    slope = (u - x) / (v - y)
    if abs(slope) < 0.06 and abs((y + v) / h - 1) < 0.12:
        return dict(
            at=round(float((x + (h / 2 - y) * slope) / w), 5), tilt=round(-degrees(atan2(slope, 1)), 3)
        )


def _seam_candidate(edges, strong_edges):
    """Vote for a long, nearly vertical fold close to the middle of a spread."""
    h, w = edges.shape
    left = int(0.44 * w)
    lines = cv.HoughLinesP(
        edges[:, left : int(0.56 * w)],
        1,
        np.pi / 1800,
        threshold=max(20, h // 12),
        minLineLength=h * 0.20,
        maxLineGap=h * 0.08,
    )
    candidates = []
    if lines is not None:
        for x, y, u, v in lines.reshape(-1, 4).astype(float):
            if abs(v - y) < h * 0.20 or abs(u - x) > 0.06 * abs(v - y):
                continue
            slope = (u - x) / (v - y)
            center = (x + left + (h / 2 - y) * slope) / w
            # A frame or illustration can be longer than a broken binding line.
            strength = abs(v - y) / h - 10 * abs(0.5 - center)
            if strength > 0.24:
                candidates.append((strength, center, slope))
    # Aligned paragraph starts can produce a stronger line than the fold.
    # Look for clear margins on both sides, excluding the crease itself.
    rows = np.arange(h)
    inset = max(2, round(w * 0.0035))
    offsets = np.arange(inset, max(inset + 1, round(w * 0.013)))
    outer = np.arange(round(w * 0.015), round(w * 0.027))

    def clear_sides(path, band, limit):
        return all(
            (strong_edges[rows[:, None], path[:, None] + side * band] > 0).mean() <= limit for side in (-1, 1)
        )

    for strength, center, slope in sorted(candidates, reverse=True):
        path = np.rint(w * center + (rows - h / 2) * slope).astype(int)
        # Binding damage may flank a nearly full-height central crease.
        # Require clear paper farther out on both sides in that case.
        if not clear_sides(path, offsets, 0.065) and not (
            strength > 0.85 and abs(center - 0.5) < 0.01 and outer.size and clear_sides(path, outer, 0.04)
        ):
            continue
        return strength, dict(at=round(float(center), 5), tilt=round(-degrees(atan2(slope, 1)), 3))
    return 0.0, None


def _seam(gray, edges):
    """Prefer a long central crease over a short segment or an offset printed frame."""
    score, seam = _seam_candidate(edges, edges)
    if score < 0.6:
        faint_score, faint = _seam_candidate(cv.Canny(gray, 20, 60), edges)
        if faint_score > score + (0.15 if seam else 0):
            return faint
    return seam


def _warm(rgb):
    hue, sat, value = cv.split(cv.cvtColor(rgb, cv.COLOR_RGB2HSV))
    return ((hue < 19) | (hue > 171)) & (sat > 48) & (sat < 220) & (value > 55) & (value < 251)


def _nail_rim(rgb, paper):
    """Include pale pink arcs on blown-out paper while requiring stronger color on aged stock."""
    red, green, blue = cv.split(rgb.astype("float32"))
    sr, sg, sb = paper
    excess = 9 if min(paper) > 245 else 12
    pink = (red - blue > sr - sb + excess) | ((red - green > sr - sg + excess) & (blue - green > sb - sg + 2))
    return pink & (blue < sb - 18) & (green < sg - 6)


def _red_pattern(rgb, warm):
    """Find sparse red print distributed across the sheet, as on patterned endpapers."""
    red, green, blue = cv.split(rgb.astype("int16"))
    ink = warm & (red - green >= 100) & (red - blue >= 100) & (abs(green - blue) <= 60)
    if not 0.015 <= ink.mean() <= 0.18:
        return None
    coverage = cv.resize(ink.astype("float32"), (6, 6), interpolation=cv.INTER_AREA)
    if np.count_nonzero((coverage >= 0.015) & (coverage <= 0.18)) < 30:
        return None
    return ink


def _repeated_border(rgb, x, y, b, d, span):
    """Look for three additional nonoverlapping motifs along the same margin."""
    h, w = rgb.shape[:2]
    if min(x, w - x - b) > span:
        rgb = cv.transpose(rgb)
        x, y, b, d = y, x, d, b
        h, w = w, h
    if b > w * 0.10 or d > h * 0.15 or min(b, d) < 3 * span:
        return False
    motif = rgb[y : y + d, x : x + b]
    gray = _gray(motif)
    if (gray < 100).mean() < 0.2 or (gray > 185).mean() < 0.2:
        return False
    strip = rgb[:, max(0, x - 3 * span) : x + b + 3 * span]
    scores = cv.matchTemplate(strip, motif, cv.TM_CCOEFF_NORMED).max(axis=1)
    scores[max(0, y - d + 1) : y + d] = 0
    for _ in range(3):
        pos = int(scores.argmax())
        if scores[pos] < 0.75:
            return False
        scores[max(0, pos - d + 1) : pos + d] = 0
    return True


def _bright_nail(rgb, warm, bounds, span, contrast):
    """Look for a pink highlight on cool stock despite weak luminance contrast."""
    if contrast < 20:
        return False
    x, y, b, d = bounds
    h, w = warm.shape
    region = rgb[y : y + d, x : x + b]
    redness = region[:, :, 0].astype("int16") - region[:, :, 1]
    if contrast >= 28 and np.percentile(redness, 25) <= -35:
        return True
    # A corner filled by the nail needs a larger sample of the surrounding paper.
    if min(x, w - x - b) > span or min(y, h - y - d) > span:
        return False
    nearby = rgb[max(0, y - 2 * d) : y + 3 * d, max(0, x - 2 * b) : x + 3 * b]
    background = np.median(nearby[:, :, 0].astype("int16") - nearby[:, :, 1])
    return background <= -45 and np.median(redness[warm[y : y + d, x : x + b]]) >= 20


def _pale_arc(rgb, x, y, b, d):
    """Find a low-saturation nail by its curved rim against nearby pale paper."""
    h, w = rgb.shape[:2]
    if x not in (0, w - b) or not (0.04 * h < d < 0.18 * h and 0.12 * d < b < 0.55 * d):
        return 0
    strip = (rgb if x == 0 else rgb[:, ::-1])[y : y + d, : 2 * b]
    if strip.shape[1] < 2 * b:
        return 0
    paper = np.median(strip[:, b:], axis=(0, 1))
    if min(paper) < 165:
        return 0
    delta = strip[:, :b].astype("float32") - paper
    pink = (delta[:, :, 0] - delta[:, :, 1] > 14) & (delta.mean(axis=2) < -25)
    if pink.mean() < 0.12 or pink[:, :3].mean() < 0.35:
        return 0
    # The rim curves inward, then back toward the same edge.
    depth = np.argmin(delta.mean(axis=2), axis=1)
    first, middle, last = np.split(depth, [d // 6, d * 5 // 6])
    if np.median(middle) < max(np.median(first), np.median(last)) + 0.18 * b:
        return 0
    return int(pink.sum())


def _sepia_nails(rgb, kernel):
    """Separate compact pink nails when the whole sheet looks warm."""
    red, green, blue = cv.split(rgb.astype("int16"))
    pink = (red - green > 56) & (blue - green > -12)
    highlights = (blue > green) & (red >= 150) & (green > 120)
    core = cv.morphologyEx((pink | highlights).astype("uint8"), cv.MORPH_CLOSE, kernel)
    core = cv.morphologyEx(core, cv.MORPH_OPEN, kernel)
    h, w = core.shape
    for x, y, b, d, area in cv.connectedComponentsWithStats(core)[2][1:].tolist():
        if x not in (0, w - b) or not (0.03 * h < d < 0.18 * h and 0.12 * d < b < 0.95 * d):
            continue
        if area < 0.4 * b * d or b * 2 > w:
            continue
        # A pink nail and brown paper can have nearly identical luminance.
        # Require a shift from yellow toward pink over the whole candidate.
        side = slice(b, 2 * b) if x == 0 else slice(x - b, x)
        patch = np.s_[y : y + d, x : x + b]
        paper = np.s_[y : y + d, side]
        yellow = np.median(green[paper] - blue[paper])
        if yellow >= 18 and pink[patch].mean() >= 0.06:
            shift = yellow - np.median(green[patch] - blue[patch])
            yield (x, y, b, d, area), shift


def _glossy_side_nails(rgb, kernel):
    """Find a pink reflection when the darker rim has merged with the scanner bed."""
    h, w = rgb.shape[:2]
    span = len(kernel)
    for left, side in ((True, rgb), (False, rgb[:, ::-1])):
        strip = side[:, : w // 5]
        red, green, blue = cv.split(strip.astype("int16"))
        redness = red - green
        gray = _gray(strip)
        rim = (gray < 220) & (redness > 12)
        regions = cv.morphologyEx(rim.astype("uint8"), cv.MORPH_CLOSE, kernel)
        # Ignore the straight bed strip for component extraction only. A
        # nearly white center can split the pink reflection into tiny flecks.
        cut = 2 * span
        regions[:, :cut] = 0
        for x, y, b, d, area in cv.connectedComponentsWithStats(regions)[2][1:].tolist():
            width = x + b
            if x != cut or not (0.03 * h < d < 0.16 * h and 0.12 * d < width < 0.6 * d):
                continue
            if 2 * width > strip.shape[1] or area < 0.06 * b * d:
                continue
            patch = np.s_[y : y + d, :width]
            if (blue[patch] - green[patch] > 8).mean() < 0.02:
                continue
            paper = gray[y : y + d, width : 2 * width]
            center = gray[y + d // 3 : y + 2 * d // 3, :span]
            if np.median(paper) < 245 or np.median(center) < 240:
                continue
            arc = rim[patch]
            rows = arc.any(axis=1)
            if rows.mean() < 0.9:
                continue
            depth = width - np.argmax(arc[rows, ::-1], axis=1)
            first, middle, last = np.split(depth, [len(depth) // 6, 5 * len(depth) // 6])
            if np.median(middle) > max(np.median(first), np.median(last)) + 0.2 * depth.max():
                yield (0 if left else w - width, y, width, d), (area, int(arc.sum()))


def _finger_candidates(rgb):
    """Suggest warm, compact shapes touching the scan edge. Never approve a repair."""
    h, w = rgb.shape[:2]
    warm = _warm(rgb)
    span = max(3, round(min(h, w) * 0.006))
    rim = _nail_rim(rgb, (255, 255, 255))
    gray = _gray(rgb)
    candidates = {}
    kernel = np.ones((span, span), "uint8")
    blobs = cv.morphologyEx((warm | rim).astype("uint8"), cv.MORPH_CLOSE, kernel)
    _, labels, stats, _ = cv.connectedComponentsWithStats(blobs)
    regions = stats[1:].tolist()
    sepia = {}
    # A stained margin can merge with the nail rim even when only a short
    # section is stained. Look for compact cores where the warm area is too
    # diluted to pass the normal foreground check.
    warm_counts = np.bincount(labels[warm], minlength=len(stats))
    merged = {
        label
        for label, (x, y, b, d, area) in enumerate(regions, 1)
        if min(x, y, w - x - b, h - y - d) <= span
        and (
            b > 0.25 * w
            or d > 0.27 * h
            or (0 < warm_counts[label] < 0.12 * area and not _pale_arc(rgb, x, y, b, d))
        )
    }
    if merged:
        cores = cv.morphologyEx(warm.astype("uint8"), cv.MORPH_CLOSE, kernel)
        _, core_labels, core_stats, _ = cv.connectedComponentsWithStats(cores)
        # A crescent can have its centroid in the white highlight outside
        # the component. Use the actual rim pixels to find its parent.
        selected = np.zeros(len(stats), dtype=bool)
        selected[list(merged)] = True
        overlap = np.bincount(core_labels[selected[labels]], minlength=len(core_stats))
        for label, region in enumerate(core_stats[1:].tolist(), 1):
            if 2 * overlap[label] >= region[4]:
                regions.append(region)
        if any(area > 0.15 * h * w for _, _, _, _, area in core_stats[1:].tolist()):
            sepia = dict(_sepia_nails(rgb, kernel))
            regions.extend(sepia)
    for x, y, b, d, area in regions:
        if min(x, y, w - x - b, h - y - d) > span or b > 0.25 * w or d > 0.27 * h:
            continue
        if min(b, d) < 0.009 * min(h, w) or not 0.12 < b / d < 8 or area < 0.21 * b * d:
            continue
        # Yellowing and stains can have the same hue as a finger. Compare with
        # the adjacent page and require a clearly darker interior.
        foreground = gray[y : y + d, x : x + b][warm[y : y + d, x : x + b]]
        patch = gray[max(0, y - d) : y + 2 * d, max(0, x - b) : x + 2 * b]
        count = foreground.size
        if count < 0.12 * area:
            count = _pale_arc(rgb, x, y, b, d)
            if not count:
                continue
        else:
            contrast = np.percentile(patch, 75) - np.median(foreground)
            pink_shift = sepia.get((x, y, b, d, area), 0)
            if (
                contrast < 36
                and pink_shift < 40
                and not _bright_nail(rgb, warm, (x, y, b, d), span, contrast)
            ):
                continue
            if count < 0.15 * area and contrast < 60:
                continue
        candidates[x, y, b, d] = area, count
    if merged:
        for bounds, score in _glossy_side_nails(rgb, kernel):
            x, y, b, d = bounds
            if not any(i <= x + b / 2 < i + u and j <= y + d / 2 < j + v for i, j, u, v in candidates):
                candidates[bounds] = score
    pattern = _red_pattern(rgb, warm) if candidates else None
    findings = {}
    pad = 3 * span
    for (x, y, b, d), (_, count) in sorted(candidates.items(), key=lambda item: -item[1][0]):
        # Keep a separate list so repeated decoration cannot crowd out a smaller obstruction.
        kind = "possible_finger"
        if (pattern is not None and 3 * pattern[y : y + d, x : x + b].sum() >= 2 * count) or _repeated_border(
            rgb, x, y, b, d, span
        ):
            kind = "possible_edge_art"
        boxes = findings.setdefault(kind, [])
        if len(boxes) < 4:
            box = [max(0, x - pad) / w, max(0, y - pad) / h, min(w, x + b + pad) / w, min(h, y + d + pad) / h]
            boxes.append([round(v, 5) for v in box])
    return findings


def _bottom_folio(rgb, span):
    """Check for a small group of digits cut short by the bottom of the scan."""
    h, w = rgb.shape[:2]
    strip = _gray(rgb[-span:])
    paper = np.percentile(strip, 80)
    if paper < 145:
        return []
    ink = (strip < paper * 0.62).astype("uint8")
    _, _, stats, _ = cv.connectedComponentsWithStats(ink)
    boxes = []
    for x, y, width, height, area in sorted(stats[1:].tolist()):
        if span - y - height > max(1, h * 0.0015) or y < height // 2:
            continue
        if not max(4, h * 0.002) <= height <= h * 0.023 or not 0.12 <= width / height <= 2:
            continue
        if area < width * height * 0.1:
            continue
        left, right = max(0, x - span), min(w, x + width + span)
        # A folio is isolated. Exclude a dense final line or a continuous frame.
        if ink[y - height // 2 : y, left:right].any():
            continue
        occupied = ink[y:, left:right].any(axis=0)
        if occupied.sum() > 0.6 * span or occupied[0] or occupied[-1]:
            continue
        if not boxes or boxes[-1][2] * w < x:
            boxes.append([round(left / w, 5), round(1 - span / h, 5), round(right / w, 5), 1.0])
    return boxes


def _edge_trails(rgb):
    """Find groups of nearly constant ink streaks ending at a scan boundary."""
    h, w = rgb.shape[:2]
    span = max(10, round(min(w, h) * 0.012))
    hints = {}
    for i, side in enumerate(("bottom", "left", "top", "right")):
        strip = _gray(np.rot90(rgb, i)[-span:])
        dark = (strip.max(axis=0) < 170) & (np.ptp(strip, axis=0) < 42)
        starts = np.flatnonzero(dark & ~np.r_[False, dark[:-1]])
        if len(starts) < 7:
            continue
        length = len(dark)
        # A faded gap in a stamp can separate two parts of one streaked band.
        for group in np.split(starts, np.flatnonzero(np.diff(starts) > 1.5 * span) + 1):
            if len(group) < 7 or group[-1] - group[0] < 2 * span:
                continue
            a, b = max(0, int(group[0]) - span), min(length, int(group[-1]) + span)
            if (strip[:, a:b].min(axis=0) > 205).mean() < 0.15:
                continue
            if i in (2, 3):
                a, b = length - b, length - a
            hints.setdefault(side, []).append([round(a / length, 5), round(b / length, 5)])
    return hints


def _tight_footers(rgb):
    """Find small isolated ink close to an outer edge, even if a digit is already gone."""
    h, w = rgb.shape[:2]
    top = round(0.86 * h)
    span = min(round(0.045 * h), w // 5)
    if span < 12:
        return []
    boxes = _bottom_folio(rgb, span)
    for right in (False, True):
        x0 = w - span if right else 0
        gray = _gray(rgb[top:, x0 : x0 + span])
        paper = np.percentile(gray, 75)
        if paper < 145:
            continue
        ink = (gray < paper * 0.62).astype("uint8")
        _, _, stats, _ = cv.connectedComponentsWithStats(ink)
        for x, y, width, height, area in stats[1:].tolist():
            # Inspect the full neighborhood so a long border cannot turn
            # into an isolated digit at the crop boundary.
            if top + y < 0.90 * h or top + y + height > 0.995 * h:
                continue
            inset = span - x - width if right else x
            if inset > 0.004 * h or not max(4, 0.005 * h) <= height <= 0.024 * h:
                continue
            if not 0.12 <= width / height <= 1.3 or area < 0.12 * width * height:
                continue
            # A clipped digit can be shorter than its intact neighbor.
            a, b = max(0, y - 2 * height), min(len(ink), y + 3 * height)
            slack = height // 2
            if ink[a : max(a, y - slack)].any() or ink[y + height + slack : b].any():
                continue
            boxes.append([round(v, 5) for v in (x0 / w, (top + a) / h, (x0 + span) / w, (top + b) / h)])
            break
    return boxes


def _tight_lines(gray):
    """Find a line of similar-sized marks that runs into a vertical scan edge."""
    h, w = gray.shape
    span = min(w // 4, round(0.16 * h))
    boxes = []
    for right in (False, True):
        strip = (gray[:, ::-1] if right else gray)[:, :span]
        paper = np.percentile(strip, 90)
        if paper < 145:
            continue
        _, _, stats, _ = cv.connectedComponentsWithStats((strip < paper * 0.59).astype("uint8"))
        marks = [
            (x, y, width, height)
            for x, y, width, height, area in stats[1:].tolist()
            if max(5, h * 0.003) <= height <= h * 0.03
            and 0.12 <= width / height <= 2.6
            and area >= width * height * 0.12
        ]
        marks.sort()
        end = 0
        for x, y, width, height in sorted(marks, key=lambda mark: mark[1]):
            if y < end or x > min(w * 0.004, height * 0.35):
                continue
            # Require several separate neighbors along the same baseline.
            stop, count = x + width, 0
            for u, v, length, size in marks:
                if u > stop + height:
                    break
                # Kerning can make separate outlines overlap horizontally.
                if u < stop - 0.15 * height or abs(v + size - (y + height)) > height * 0.3:
                    continue
                if not 0.7 <= size / height <= 1.4:
                    continue
                stop = u + length
                count += 1
                if count == 3:
                    break
            if count >= 3:
                end = y + height
                left = w - span if right else 0
                box = (left / w, max(0, y - height) / h, (left + span) / w, min(h, end + height) / h)
                boxes.append([round(v, 5) for v in box])
    return boxes


def _fading_line_ends(gray):
    """Find repeated weak line ends inside a scanned page, before the physical edge."""
    h, w = gray.shape
    hints = []
    if h < 450 or w < 300:
        return hints
    # Work inwards to outwards on each side. Skip the outermost binding strip.
    step = max(3, round(h * 0.004))
    start = int(w * 0.77)
    for right in (False, True):
        area = (gray if right else gray[:, ::-1])[:, start : int(w * 0.975)]
        rows = np.flatnonzero((area < 155).sum(axis=1) >= step)
        if not len(rows):
            continue
        weak = []
        for line in np.split(rows, np.flatnonzero(np.diff(rows) > max(2, step // 2)) + 1):
            if not step <= len(line) <= 6 * step:
                continue
            strip = area[line[0] : line[-1] + 1]
            end = int(np.flatnonzero((strip < 178).any(axis=0))[-1]) + 1
            if end < 6 * step or end + step > area.shape[1]:
                continue
            tip = strip[:, end - step : end]
            body = strip[:, max(0, end - 10 * step) : end - step]
            base = np.percentile(body, 5)
            # Dialogue can start with an indented dash on many lines. A
            # thin, solid horizontal stroke has very few dark pixels even
            # when the ink is intact. Keep weak or fragmented tips for review.
            dash = strip[:, end - 2 * step : end]
            if (
                tip.min() < 110
                and (dash < 178).any(axis=1).sum() <= max(2, len(strip) // 4)
                and (dash < 178).mean(axis=1).max() >= 0.9
            ):
                continue
            ink = np.percentile(tip, 5)
            if base < 120 and (tip < 178).sum() >= max(3, step // 2) and ink > base + 27:
                weak.append((end, int(line[0]), int(line[-1]), ink))
        if len(weak) < 6:
            continue
        center = np.median([item[0] for item in weak])
        # A curved gutter can shift the ends of successive lines. Thin
        # streaks extending past the type also vary in length.
        aligned = [(a, b, ink) for end, a, b, ink in weak if abs(end - center) <= 2 * step]
        if len(aligned) < 6 or aligned[-1][1] - aligned[0][0] < h / 5:
            continue
        # Thin serifs and end-of-line punctuation can be lighter than
        # nearly black body type while the entire group still prints dark.
        if all(ink < 96 for _, _, ink in aligned):
            continue
        x = (start + center) / w
        if not right:
            x = 1 - x
        box = (x - 3 * step / w, aligned[0][0] / h, x + 3 * step / w, (aligned[-1][1] + 1) / h)
        hints.append([round(float(v), 5) for v in box])
    return hints


def analyze(rgb):
    """Report hypotheses. A wide page can be an illustration or a two-column article."""
    if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3 or min(rgb.shape[:2]) < 32:
        raise ValueError("Expected uint8 RGB image at least 32 pixels on each side")
    h, w = rgb.shape[:2]
    scale = min(1.0, 1800 / max(w, h))
    small = cv.resize(rgb, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA) if scale < 1 else rgb
    gray = _gray(small)
    angle, score, runs = _baselines(gray)
    tiles = [
        np.percentile(tile, 90)
        for row in np.array_split(gray, 6)
        for tile in np.array_split(row, 6, axis=1)
        if tile.size
    ]
    low, high = np.percentile(gray, (2, 95))
    borders = [gray[0], gray[:, -1], gray[-1], gray[:, 0]]
    edges = cv.Canny(gray, 45, 130)
    dark = gray < high * 0.7
    boundary = max(1, min(gray.shape) // 200)
    edge_ink = max(
        float(side.mean())
        for side in (dark[:boundary], dark[-boundary:], dark[:, :boundary], dark[:, -boundary:])
    )
    hints = {}
    trails = _edge_trails(rgb)
    if trails:
        hints["check_edge_streaks"] = trails
    footers = _tight_footers(rgb)
    if footers:
        hints["check_footer_edge"] = footers
    lines_at_edge = _tight_lines(gray)
    if lines_at_edge:
        hints["check_text_edge"] = lines_at_edge
    fading = _fading_line_ends(gray)
    if fading:
        hints["check_fading_ends"] = fading
    hints.update(_finger_candidates(small))
    # Downsampling can erase a narrow but continuous scanner-bed stripe.
    backdrop, jumps = _edge_findings(rgb)
    if backdrop:
        hints["possible_backdrop"] = backdrop
    if jumps:
        hints["backdrop_jumps"] = jumps
    if angle is not None and abs(angle) >= 0.18 and score >= 0.6:
        hints["deskew"] = angle
    if w > h * 1.08:
        width = gray.shape[1]
        profile = np.mean(gray < high * 0.68, axis=0)
        left = int(width * 0.42)
        mid = profile[left : int(0.58 * width)]
        window = max(1, width // 100)
        smooth = np.convolve(mid, np.ones(window) / window, "valid")
        # Prefer the nearest-to-centre gap on a flat valley.
        score_by_column = smooth + 0.002 * np.abs(np.linspace(-1, 1, len(smooth)))
        gutter = left + int(np.argmin(score_by_column)) + window // 2
        hints["possible_spread"] = round(gutter / width, 4)
        seam = _seam(gray, edges)
        staples = _staples(rgb)
        if seam and (not staples or abs(seam["at"] - staples["at"]) < 0.015):
            hints["fold"] = seam
        if staples:
            hints["staples"] = staples
    if max(tiles) - min(tiles) > 30:
        hints["uneven_light"] = True
    if high < 150 or high - low < 55:
        hints["check_exposure_or_blank"] = True
    if any((edge < 45).mean() > 0.5 for edge in borders):
        hints["dark_edge"] = True
    return dict(
        width=w,
        height=h,
        paper=_paper(small),
        angle=angle,
        confidence=score,
        lines=runs,
        ink_fraction=round(float(dark.mean()), 5),
        edge_fraction=round(float((edges > 0).mean()), 5),
        boundary_ink=round(edge_ink, 5),
        contrast=round(float(high - low), 2),
        illumination_range=round(float(max(tiles) - min(tiles)), 2),
        findings=hints,
    )


def _box(values, w, h):
    a, b, c, d = _points(values, 4)
    x, y, right, bottom = round(a * w), round(b * h), round(c * w), round(d * h)
    if right <= x or bottom <= y:
        raise ValueError("Empty region")
    return x, y, right, bottom


_BODY_TYPE = ("light_type", "patchy_type", "aged_type")


def _body_blocks(blocks, w, h):
    if not all(isinstance(item, dict) and item.get("background") in _BODY_TYPE for item in blocks):
        return False
    if len(blocks) == 1:
        return True
    if len(blocks) != 2 or w <= h * 1.08:
        return False
    left, right = sorted(_box(item.get("box"), w, h) for item in blocks)
    return left[2] <= 0.49 * w and right[0] >= 0.51 * w


def faded_layer(image, spec):
    """Return a single opacity mask and the ink tone for all reviewed blocks."""
    blocks = spec if isinstance(spec, list) else [spec]
    if not 1 <= len(blocks) <= 16:
        raise ValueError("Choose 1 to 16 faint text blocks")
    h, w = image.shape[:2]
    mask = np.zeros((h, w), "uint8")
    area = 0
    body = _body_blocks(blocks, w, h)
    colors = set()
    for block in blocks:
        if not isinstance(block, dict) or set(block) - {"box", "strength", "background"}:
            raise ValueError("Expected faded with box, strength and optional background")
        x, y, r, b = _box(block.get("box"), w, h)
        area += (r - x) * (b - y)
        if area > w * h * (0.8 if body else 0.15) or min(r - x, b - y) < 16:
            raise ValueError("Choose small blocks of faint text")
        strength = _real(block.get("strength"), 0, 2)
        background = block.get("background", "paper")
        colors.add(255 if background == "reverse_type" else 0)
        if len(colors) > 1:
            raise ValueError("Review white lettering separately from dark lettering")
        alpha = _stroke_alpha(image[y:b, x:r], strength, background)
        np.maximum(mask[y:b, x:r], alpha, out=mask[y:b, x:r])
    return mask, colors.pop()


def faded_mask(image, spec):
    return faded_layer(image, spec)[0]


def _reverse_type_alpha(patch, strength):
    """Brighten only existing light strokes in a dark printed label."""
    gray = _gray(patch)
    if max(gray.shape) > 512 or min(gray.shape) < 24 or np.percentile(gray, 98) < 165:
        raise ValueError("Isolate light type in a dark label, 24 to 512 pixels per side")
    base = cv.medianBlur(gray, 17).astype("float32")
    low, high = np.percentile(base, (5, 95))
    if high > 95 or high - low > 42:
        raise ValueError("White lettering needs a consistent dark background")
    rise = gray - base
    bright = (rise > 60).astype("float32")
    if not 0.02 <= bright.mean() <= 0.32:
        raise ValueError("Select white text with surrounding dark space")
    # Keep isolated flecks and the darkest parts of missing strokes unchanged.
    nearby = cv.boxFilter(bright, -1, (9, 9), normalize=False)
    support = np.clip((nearby - 3) / 6, 0, 1)
    # Give more weight to midtones than to the edges of intact white type.
    peak = cv.dilate(gray, np.ones((5, 5), "uint8"))
    gain = np.clip((265.0 - peak) / 95, 0.22, 1)
    signal = np.maximum(0, rise - 20)
    return support * np.minimum(0.58, gain * strength * signal / 95)


def _pastel_alpha(patch, strength):
    """Use absorption in the strongest ink channel on pale, nearly neutral stock."""
    data = patch.astype("float32")
    base = np.percentile(data, 85, axis=(0, 1)).astype("float32")
    if base.min() < 165 or np.ptp(base) > 24 or np.any(np.percentile(data, 98, axis=(0, 1)) > base + 14):
        raise ValueError("Pastel text needs a light, uniform, nearly neutral background")
    absorption = base - data
    color = np.ptp(absorption, axis=2)
    if np.mean(color > 12) < 0.02 or np.mean(absorption.max(axis=2) < 10) < 0.35:
        raise ValueError("Isolate light colored lettering with enough blank paper")
    # Chroma may be subsampled. Require a local intensity edge or a real fall
    # in brightness as well, so color bleeding into white gaps stays faint.
    gray = _gray(patch).astype("float32")
    local = cv.blur(gray, (7, 7)) - gray
    detail = np.maximum(0, local - 1.5)
    drop = np.maximum(0, absorption.max(axis=2) - 8)
    support = np.minimum(drop, np.maximum(0, absorption.mean(axis=2) - 4) + 2 * detail)
    weight = np.clip((color - 4) / 10, 0, 1)
    return np.minimum(0.65, strength * weight * support / 100)


def _textured_alpha(patch, strength):
    """Lift dark stroke contrast on scuffed stock without filling lost ink."""
    gray = _gray(patch)
    if max(gray.shape) > 1536 or min(gray.shape) < 24:
        raise ValueError("Isolate text on textured paper within 24 to 1536 pixels per side")
    paper = cv.medianBlur(gray, 17).astype("float32")
    low, high = np.percentile(paper, (5, 95))
    if low < 115 or high - low > 45:
        raise ValueError("Textured lettering needs a reasonably consistent paper tone")
    drop = paper - gray
    ink = drop > 35
    if not 0.02 <= ink.mean() <= 0.35:
        raise ValueError("Include dark lettering with some exposed paper")
    # Grain often looks like isolated dark points. Require neighboring
    # evidence, but only alter pixels distinctly darker than their own paper.
    strong = (drop > 50).astype("float32")
    neighbors = cv.boxFilter(strong, -1, (7, 7), normalize=False)
    support = np.clip((neighbors - 4) / 7, 0, 1)
    # Reduce the influence of isolated scuffs away from a row of type.
    row = cv.blur(strong.mean(axis=1, keepdims=True), (1, 7))
    support *= np.clip((row - 0.02) / 0.055, 0, 1)
    signal = np.maximum(drop - 13, 0)
    return support * np.minimum(0.55, strength * signal / 110)


def _patchy_type_alpha(drop, ink, strength, *, window=(61, 61)):
    """Scale the gain by nearby stroke contrast on unevenly faded white copies."""
    # Estimate typical ink darkness over several letters. Normalizing by the
    # amount of ink keeps spaces between words from increasing the gain.
    density = cv.blur(ink.astype("float32"), window)
    energy = cv.blur(np.where(ink, drop**2, 0), window)
    darkness = np.sqrt(energy / np.maximum(density, 0.001))
    if np.mean((darkness < 85) & (density > 0.06)) < 0.05:
        raise ValueError("Expected patches of weak text on white paper")
    gain = np.clip((132 - darkness) / 67, 0, 1)
    support = cv.blur((drop > 16).astype("float32"), (5, 5))
    signal = np.maximum(drop - 9, 0) * np.clip((support - 0.08) / 0.28, 0, 1)
    # In a washout even the strongest strokes can fade to pale gray. Accept
    # weaker traces only where clustered contrast supports a stroke and
    # nearby letters still provide enough ink to measure its strength.
    weak = np.clip((88 - darkness) / 29, 0, 1) * np.clip((density - 0.002) / 0.012, 0, 1)
    cluster = cv.blur(np.maximum(drop, 0), (3, 3))
    # Where even the darkest traces are faint, use a steeper curve only
    # within the measured text band of an isolated line.
    faint = np.clip((62 - darkness) / 16, 0, 1) if window[1] < 61 else 0
    trace = np.maximum(drop - 3 + faint, 0) * np.clip((cluster - 3 + faint) / (5 - 2 * faint), 0, 1)
    signal += weak * np.maximum(0, (2.45 + 2.5 * faint) * trace - signal)
    return np.minimum(0.65, strength * gain * -np.expm1(-signal / 44))


def _aged_type_alpha(drop, ink, strength):
    """Lift weak, clustered strokes without boosting flat stains or bleed-through."""
    density = cv.blur(ink.astype("float32"), (61, 61))
    energy = cv.blur(np.where(ink, drop**2, 0), (61, 61))
    darkness = np.sqrt(energy / np.maximum(density, 0.001))
    if np.mean((darkness < 108) & (density > 0.08)) < 0.16:
        raise ValueError("Expected widespread fading in the selected type")
    gain = np.clip((142 - darkness) / 62, 0, 1)
    support = cv.blur(ink.astype("float32"), (5, 5))
    # Faded segments may lie between dark serifs in otherwise sound type.
    # Concentrate the boost on those midtones without thickening the serifs.
    signal = np.maximum(0, drop - 13) * np.clip((support - 0.07) / 0.21, 0, 1)
    midtones = np.clip((154 - drop) / 100, 0, 1)
    return np.minimum(0.52, strength * gain * midtones * -np.expm1(-signal / 36))


def _light_type_alpha(patch, strength, background):
    """Increase weak body type on even, pale stock without lightening the paper."""
    gray = _gray(patch)
    if min(gray.shape) < 256 or max(gray.shape) > 4096 or strength > 1:
        raise ValueError("Isolate light body type within 256–4096 pixels per side, strength up to 1")
    paper = cv.medianBlur(gray, 21).astype("float32")
    low, high = np.percentile(paper, (5, 95))
    # A narrow window can sample mostly ink inside dense rows. Estimate
    # across more of the line spacing, keeping the same paper and ink limits.
    if background == "aged_type" and high - low > 38:
        paper = cv.medianBlur(gray, 31).astype("float32")
        low, high = np.percentile(paper, (5, 95))
    drop = paper - gray
    ink = drop > 32
    if low < 170 or high - low > 38 or not 0.035 <= ink.mean() <= 0.2:
        raise ValueError("Expected faint type on consistent light paper")
    # Require alternating text and paper rows. Avoid boosting isolated points.
    rows = ink.mean(axis=1)
    if np.count_nonzero(np.diff((rows > 0.06).astype("int8")) == 1) < 6:
        raise ValueError("Expected multiple rows of body type")
    if background == "aged_type":
        return _aged_type_alpha(drop, ink, strength)
    if background == "patchy_type":
        if np.median(paper) < 240:
            raise ValueError("Patchy type needs nearly white paper")
        return _patchy_type_alpha(drop, ink, strength)
    if np.percentile(drop, 99) > 135:
        raise ValueError("Expected faint type on consistent light paper")
    support = cv.boxFilter(ink.astype("float32"), -1, (5, 5), normalize=False)
    signal = np.maximum(0, drop - 12) * np.clip((support - 1) / 5, 0, 1)
    return np.minimum(0.52, strength * signal / 125)


def _light_line_alpha(patch, strength):
    """Enhance a single washed-out line with clear white space above and below."""
    h, w = patch.shape[:2]
    if not 32 <= h <= 256 or not 3 * h <= w <= 4096 or strength > 1:
        raise ValueError("Isolate one horizontal line of faint type with strength up to 1")
    gray = _gray(patch)
    paper = cv.medianBlur(gray, 21).astype("float32")
    drop = paper - gray
    if np.percentile(paper, 5) < 248 or not 32 <= np.percentile(drop, 99) <= 115:
        raise ValueError("Expected a washed-out line on white stock")
    rows = (drop > 12).mean(axis=1)
    band = np.flatnonzero(rows > 0.075)
    if len(band) < 6 or band[0] < h / 8 or band[-1] >= 7 * h / 8 or np.diff(band).max() > 3:
        raise ValueError("Expected one line with blank space on both sides")
    # Keep the blank margins out of the local ink estimate for a single line.
    alpha = _patchy_type_alpha(drop, drop > 32, strength, window=(61, len(band) | 1))
    distance = np.maximum(band[0] - np.arange(h), np.arange(h) - band[-1])
    return alpha * np.clip(2 - 4 * distance[:, None] / len(band), 0, 1)


def _glare_alpha(patch, strength):
    """Recover low-contrast stroke traces in a washed-out band on white paper."""
    gray = _gray(patch).astype("float32")
    dark, middle, high = np.percentile(gray, (5, 50, 90))
    if max(gray.shape) > 512 or middle < 245 or high < 250:
        raise ValueError("Isolate glare on white paper, up to 512 px per side")
    # Estimate the paper across narrow ink strokes. Do not darken gaps or a
    # flat cast. Reduce gain near intact type and isolated speckle.
    paper = cv.morphologyEx(gray, cv.MORPH_CLOSE, np.ones((9, 9), "uint8"))
    signal = np.maximum(0, paper - gray - 3)
    if dark > 150:
        # A single washed-out table entry may have no dark companion text.
        # Require clustered marks across several rows on nearly white paper.
        ink = signal > 12
        if (
            max(gray.shape) > 96
            or middle < 252
            or not 0.02 <= ink.mean() <= 0.24
            or np.count_nonzero(ink.sum(axis=1) >= 3) < 8
            or np.percentile(signal, 99) < 32
        ):
            raise ValueError("Isolate a faint glyph up to 96 px per side or include intact dark text")
        support = np.clip((cv.blur(signal, (3, 3)) - 2) / 5, 0, 1)
        return support * np.minimum(0.65, -np.expm1(-strength * signal / 44))
    nearby = cv.blur(cv.dilate(signal, np.ones((5, 5), "uint8")), (5, 5))
    # Suppress ringing outside dark letters, including inside counters.
    strong = cv.dilate(signal, np.ones((17, 17), "uint8"))
    support = np.clip((cv.blur(signal, (3, 3)) - 1.5) / 4, 0, 1)
    gain = np.clip((152 - cv.blur(strong, (7, 7))) / 90, 0, 1)
    return support * gain * -np.expm1(-strength * signal / (16 + 0.28 * nearby))


def _stroke_alpha(patch, strength, background):
    h, w = patch.shape[:2]
    if background in ("paper", "newsprint", "worn"):
        gray = _gray(patch).astype("float32")
        paper = np.percentile(gray, 80)
        if paper < 145 or np.percentile(gray, 50) < paper - 15 or np.percentile(gray, 98) > paper + 12:
            raise ValueError("Faint text needs an even paper background")
        drop = np.maximum(paper - gray - 7, 0)
        if background == "newsprint":
            # Diffuse show-through has low local contrast even on visibly yellow paper.
            # Fade in on sharp existing strokes, leaving low-contrast marks untouched.
            local = cv.blur(gray, (7, 7)) - gray
            drop *= np.clip((local - 15) / 25, 0, 1)
        if background == "worn":
            # Restrict the steeper curve to a small area with intact dark type
            # for comparison. Leave paper noise and gaps in strokes untouched.
            if max(h, w) > 512 or np.percentile(gray, 5) > paper * 0.6:
                raise ValueError("Isolate worn letters with some dark type in a box up to 512 px")
            # Ease off near surviving dark strokes to avoid bold patches in
            # otherwise fine type. A blank pixel still has zero signal.
            local_min = cv.erode(gray, np.ones((5, 5), "uint8"))
            faded = np.clip((cv.blur(local_min, (3, 3)) / paper - 0.18) / 0.52, 0, 1)
            signal = np.maximum(paper - gray - 16, 0)
            alpha = -np.expm1(-strength * signal * (0.10 + 0.90 * faded) / 80)
        else:
            alpha = strength * drop * gray / paper**2
    elif background in _BODY_TYPE:
        alpha = _light_type_alpha(patch, strength, background)
    elif background == "light_line":
        alpha = _light_line_alpha(patch, strength)
    elif background == "glare":
        alpha = _glare_alpha(patch, strength)
    elif background == "textured":
        alpha = _textured_alpha(patch, strength)
    elif background == "reverse_type":
        alpha = _reverse_type_alpha(patch, strength)
    elif background == "pastel":
        alpha = _pastel_alpha(patch, strength)
    elif background == "color":
        # A saturated color can have almost no signal in its weakest channel.
        # Require a drop in both brighter channels to avoid boosting single-channel noise.
        levels = np.median(patch, axis=(0, 1))
        channels = np.argsort(levels)[-2:]
        base = levels[channels]
        data = patch[:, :, channels].astype("float32")
        spread = np.percentile(data, [25, 75], axis=(0, 1))
        if base.min() < 65 or np.ptp(levels) < 40 or np.max(spread[1] - spread[0]) > 24:
            raise ValueError("Expected a uniform colored text panel")
        drop = (base - data).min(axis=2)
        noise = max(8, 0.75 * np.max(spread[1] - spread[0]))
        alpha = np.clip(strength * (drop - noise) / base.mean(), 0, 0.55)
    else:
        raise ValueError(
            "Expected paper, newsprint, worn, light_type, patchy_type, aged_type, light_line, glare, textured, "
            "reverse_type, pastel or color"
        )
    yy, xx = np.ogrid[:h, :w]
    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    weight = np.clip(edge / (0.06 * min(w, h)), 0, 1)
    return np.rint(255 * weight * alpha).astype("uint8")


def _tone(image, recipe):
    lab = cv.cvtColor(image, cv.COLOR_RGB2LAB)
    lum = lab[:, :, 0].astype("float32")
    h, w = lum.shape
    # Estimate slow paper changes independently of text. Keep chroma and dark strokes.
    size = max(3, min(h, w) // 25)
    field = cv.morphologyEx(lum, cv.MORPH_CLOSE, cv.getStructuringElement(cv.MORPH_RECT, (size, size)))
    field = cv.GaussianBlur(field, (0, 0), size / 2)
    if "lighting" in recipe:
        delta = np.clip(np.median(field) - field, -32, 32)
        lum += delta * _real(recipe["lighting"], 0, 1) * (lum / np.maximum(field, 1)).clip(0, 1)
    if "contrast" in recipe:
        lum += (lum - field) * _real(recipe["contrast"], -0.25, 0.35)
    lab[:, :, 0] = np.clip(lum, 0, 255).astype("uint8")
    return cv.cvtColor(lab, cv.COLOR_LAB2RGB)


def _edge_strip(core, edges, pad):
    """Keep thin page edges that enter the box and run into the nail."""
    keep = np.zeros_like(core)
    width = min(pad, max(2, min(core.shape) // 5))
    for turn, touches in enumerate(edges):
        if not touches:
            continue
        edge = np.rot90(core, turn)
        strip = np.rot90(keep, turn)
        for rows, protected in ((edge, strip), (edge[::-1], strip[::-1])):
            if rows[:pad, :width].any():
                wider = np.flatnonzero(rows[:, width:].any(axis=1))
                if wider.size:
                    protected[: wider[0], :width] = True
    return keep


def _finger_weights(core, gray, level, edges, pad, pink):
    """Keep connected shadows and enclosed highlights within the reviewed margin."""
    keep = _edge_strip(core, edges, pad)
    core &= ~keep
    if cv.connectedComponents(core.astype("uint8"))[0] != 2:
        raise ValueError("Expected one obstruction distinct from the page edge")
    distance_to_rim = cv.distanceTransform((~core).astype("uint8"), cv.DIST_L2, 5)
    # A pale arc can lose its color as it reaches the edge of a bright page.
    # Only follow it farther where it curves back toward that edge.
    limit = np.full(core.shape, 2 * pad, dtype="float32")
    for turn, touches in enumerate(edges):
        if touches and level > 240:
            np.rot90(limit, turn)[:, : 2 * pad] = 4 * pad
    shadow = (gray < level - 18) & (distance_to_rim <= limit) & ~keep
    _, components = cv.connectedComponents((shadow | core).astype("uint8"))
    silhouette = components == components[core][0]
    if np.any(silhouette & (distance_to_rim > pad) & (gray < level - 100)):
        raise ValueError("Dark detail extends beyond the nail rim")
    contour = silhouette.astype("uint8")
    for turn, touches in enumerate(edges):
        if touches:
            edge = np.rot90(contour, turn)
            contact = np.flatnonzero(edge[:, :pad].any(axis=1))
            if contact.size:
                edge[contact[0] : contact[-1] + 1, 0] = 1
                edge[contact[[0, -1]], :pad] = 1
    outlines = cv.findContours(contour, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]
    cv.drawContours(contour, outlines, -1, 1, cv.FILLED)
    distance = cv.distanceTransform((contour == 0).astype("uint8"), cv.DIST_L2, 5)
    weight = np.clip(2 - distance / pad, 0, 1)
    weight[keep] = 0
    detail = (gray < level - 60) & ~silhouette & ~keep
    # A glossy nail can contain a few disconnected, pale pink flecks.
    # Require the entire group to lie well inside the enclosed highlight.
    inside = detail & (contour != 0)
    if 0 < inside.sum() <= pad and np.all(pink[inside] & (gray[inside] >= 175)):
        clearance = cv.distanceTransform(contour, cv.DIST_L2, 5)
        if np.all(clearance[inside] > pad):
            detail &= ~inside
    if np.any(detail & (weight > 0)):
        # A nearby separate mark may only intersect the soft outer blend.
        # Protect its edges too. Never trim into the full-strength patch.
        margin = max(2, pad // 3)
        if np.any(detail & (distance <= pad + margin)):
            raise ValueError("Possible dark detail inside or beside the obstruction")
        clearance = cv.distanceTransform((~detail).astype("uint8"), cv.DIST_L2, 5)
        taper = np.maximum(0, clearance - margin) / np.maximum(1, distance - pad + clearance - margin)
        weight = np.minimum(weight, taper)
    for turn, touches in enumerate(edges):
        if not touches and np.rot90(weight, turn)[:, 0].any():
            raise ValueError("Include more clear paper around the finger")
    return weight


def _reflective_arc(core, gray, level, redness, dark_warm, left):
    """Require a continuous, bowed rim with two contacts on near-white paper."""
    if level < 245 or dark_warm < max(0.015 * core.size, 0.12 * core.sum()):
        return False
    if np.count_nonzero(core & (redness > 12) & (gray < level - 35)) < 0.45 * core.sum():
        return False
    # A glossy upper or lower rim may lose its hue but still be dark.
    strip = gray if left else gray[:, ::-1]
    rim = strip < level - 35
    rows = np.flatnonzero(rim.any(axis=1))
    if len(rows) < 0.55 * len(strip) or np.any(np.diff(rows) > 1):
        return False
    depth = strip.shape[1] - np.argmax(rim[rows, ::-1], axis=1)
    if not 0.15 < depth.max() / len(rows) < 0.6:
        return False
    first, middle, last = np.split(depth, [len(rows) // 6, 5 * len(rows) // 6])
    return (
        rim[rows[:5], :3].any()
        and rim[rows[-5:], :3].any()
        and np.median(middle) > max(np.median(first), np.median(last)) + 0.2 * depth.max()
    )


def finger_patch(image, spec):
    """Cover only a confirmed margin obstruction with reviewed paper from the same scan."""
    if not isinstance(spec, dict) or set(spec) not in ({"box", "paper"}, {"box", "paper", "protect"}):
        raise ValueError("Expected finger with box, paper origin and optional protected box")
    h, w = image.shape[:2]
    x, y, r, b = _box(spec["box"], w, h)
    if not (
        (x == 0 and r <= 0.12 * w)
        or (r == w and x >= 0.88 * w)
        or (y == 0 and b <= 0.1 * h)
        or (b == h and y >= 0.9 * h)
    ):
        raise ValueError("A finger repair must touch the outer margin")
    u, v = _points(spec["paper"], 2)
    u, v = round(u * w), round(v * h)
    dx, dy = r - x, b - y
    if (
        min(dx, dy) < 12
        or dx > 0.28 * w
        or dy > 0.28 * h
        or u + dx > w
        or v + dy > h
        or not (u >= r or v >= b or u + dx <= x or v + dy <= y)
    ):
        raise ValueError("Choose small, disjoint target and same-size blank paper regions")
    source = image[v : v + dy, u : u + dx]
    target = image[y:b, x:r]
    sample = _gray(source)
    level = np.median(sample)
    if level < 150 or sample.std() > 14 or np.any(sample < level - 60):
        raise ValueError("Paper sample contains marks or uneven shading")
    # Keep one edge-connected silhouette. Reject other ink and require a
    # margin of clear paper between the silhouette and all interior edges.
    gray = _gray(target)
    warm = _warm(target) & (gray < level - 30)
    # A reflective nail may split one finger into several dark crescents.
    # Include adjoining pale skin only when supported by a stronger warm core.
    sample_color = np.median(source, axis=(0, 1))
    fringe = _nail_rim(target, sample_color)
    # A reflecting nail can be brighter than the sheet on aged stock.
    # Look for a pink highlight relative to the reviewed paper. It must
    # still join the same edge-connected warm obstruction below.
    red, green, blue = cv.split((target - sample_color).astype("float32"))
    fringe |= (red - green > 7) & (blue - green > 10)
    mask = cv.morphologyEx((warm | fringe).astype("uint8"), cv.MORPH_CLOSE, np.ones((5, 5), "uint8"))
    n, labels, stats, _ = cv.connectedComponentsWithStats(mask)
    if n < 2 or stats[1:, 4].max() < 0.035 * dx * dy:
        raise ValueError("No substantial warm obstruction")
    core = labels == (1 + np.argmax(stats[1:, 4]))
    dark_warm = np.count_nonzero(core & warm)
    if dark_warm < max(0.015 * dx * dy, 0.15 * core.sum()):
        # On cool stock a bright nail may dominate the warm, darker rim.
        # Require a substantial highlight AND independent skin evidence.
        bright = (
            sample_color[1] - sample_color[0] > 35
            and dark_warm >= max(0.006 * dx * dy, 0.025 * core.sum())
            and np.count_nonzero(core & _warm(target)) >= 0.06 * core.sum()
            and np.count_nonzero(core & (red - green > 50) & (gray > level + 20)) >= 0.2 * core.sum()
        )
        if not bright:
            if (x != 0 and r != w) or not _reflective_arc(core, gray, level, red - green, dark_warm, x == 0):
                raise ValueError("Insufficient finger evidence")
            # Follow only the same connected pink rim through a short
            # desaturated reflection. Keep the usual dark-detail checks.
            rim = (gray < level - 35) & (red - green >= 5) & (blue - green >= 2)
            span = 2 * min(6, max(2, round(0.0035 * min(h, w)))) + 1
            joined = cv.morphologyEx(
                (core | rim).astype("uint8"), cv.MORPH_CLOSE, np.ones((span, span), "uint8")
            )
            _, parts = cv.connectedComponents(joined)
            core = parts == parts[core][0]
    if not (
        (x == 0 and core[:, :3].any())
        or (r == w and core[:, -3:].any())
        or (y == 0 and core[:3].any())
        or (b == h and core[-3:].any())
    ):
        raise ValueError("Obstruction does not meet the edge")
    pad = max(5, round(0.006 * min(w, h)))
    edges = (x == 0, y == 0, r == w, b == h)
    pink = (red - green > 5) & (blue - green > 5)
    weight = _finger_weights(core, gray, level, edges, pad, pink)
    if "protect" in spec:
        # A fine mark can touch the shadow. Clip the finished mask only,
        # without exempting any pixels from the checks on the obstruction.
        left, top, right, bottom = _box(spec["protect"], w, h)
        if not (x <= left < right <= r and y <= top < bottom <= b):
            raise ValueError("Keep the protected rectangle inside the finger box")
        protected = np.zeros_like(core)
        protected[top - y : bottom - y, left - x : right - x] = True
        if not np.any(protected & (weight > 0) & (gray < level - 60)):
            raise ValueError("Choose a visible mark touching the proposed correction")
        distance = cv.distanceTransform((~protected).astype("uint8"), cv.DIST_L2, 5)
        weight *= np.clip(distance / max(2, pad // 3), 0, 1)
    clear = target[weight == 0]
    delta = np.median(clear, axis=0) - sample_color
    if np.max(abs(delta)) > 20:
        raise ValueError("Possible ink, shadow or unrelated marks near finger")
    paper = np.clip(source.astype("float32") + delta, 0, 255)
    patch = np.rint(target + (paper - target) * weight[:, :, None]).astype("uint8")
    return (x, y, r, b), patch, weight > 0


def _margin(image, region):
    """Only for a visually verified blank margin. Never fill a text or picture region."""
    h, w = image.shape[:2]
    x, y, r, b = _box(region, w, h)
    if not (r <= 0.12 * w or x >= 0.88 * w or b <= 0.1 * h or y >= 0.9 * h):
        raise ValueError("Margin repair must fit entirely in the outer margin")
    mask = np.zeros((h, w), dtype="uint8")
    mask[y:b, x:r] = 255
    ring = cv.dilate(mask, np.ones((11, 11), "uint8")) > mask
    sample = image[ring]
    if not sample.size or np.percentile(sample, 95, axis=0).max() < 90 or sample.std(axis=0).max() > 12:
        raise ValueError("Margin touches uneven paper or ink")
    image = image.copy()
    image[y:b, x:r] = np.median(sample, axis=0)
    return image


def _geometry(image, recipe, *, canvas=None):
    """Join perspective, slope and baseline curvature into one inverse resampling map."""
    h, w = image.shape[:2]
    angle = _real(recipe.get("deskew", 0), -8, 8)
    matrix = np.eye(3)
    if "perspective" in recipe:
        src = np.array(_points(recipe["perspective"], 8), "float32").reshape(4, 2)
        if not cv.isContourConvex(src) or cv.contourArea(src, oriented=True) < 0.68:
            raise ValueError("Expected clockwise page corners from upper left")
        frame = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], "float32")
        matrix = cv.getPerspectiveTransform(src * np.array([w - 1, h - 1], "float32"), frame)
    rotate = cv.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    a, b = np.abs(rotate[0, :2])
    width, height = int(np.ceil(w * a + h * b)), int(np.ceil(h * a + w * b))
    rotate[:, 2] += ((width - w) / 2, (height - h) / 2)
    matrix = np.vstack([rotate, [0, 0, 1]]) @ matrix
    paper = canvas or _paper(image[::4, ::4])
    if "dewarp" not in recipe:
        return cv.warpPerspective(image, matrix, (width, height), flags=cv.INTER_CUBIC, borderValue=paper)
    # Five measured vertical baseline offsets at equally spaced x positions.
    values = recipe["dewarp"]
    if not isinstance(values, list) or len(values) != 5:
        raise ValueError("Expected five baseline offsets")
    knots = [_real(v, -0.045, 0.045) * height for v in values]
    offsets = np.interp(np.arange(width), np.linspace(0, width - 1, 5), knots).astype("float32")
    pad = int(np.ceil(max(map(abs, knots))))
    result = np.empty((height + 2 * pad, width, 3), dtype="uint8")
    inv = np.linalg.inv(matrix)
    for start in range(0, len(result), 256):
        block = result[start : start + 256]
        coords = np.empty((len(block), width, 2), "float32")
        coords[:, :, 0] = np.arange(width)
        coords[:, :, 1] = np.arange(start - pad, start - pad + len(block))[:, None] + offsets
        block[:] = cv.remap(
            image, cv.perspectiveTransform(coords, inv), None, cv.INTER_CUBIC, borderValue=paper
        )
    return result


def _crop_bounds(values, w, h):
    x, y, r, b = _box(values, w, h)
    if r - x < 0.65 * w or b - y < 0.65 * h:
        raise ValueError("Excessive crop")
    return x, y, r, b


def correct(rgb, recipe):
    """Return one or two RGB images. Coordinates are fractions after clockwise rotation."""
    if not isinstance(recipe, dict) or set(recipe) - MATURITY.keys():
        raise ValueError("Unknown repair, see scan-restoration recipes")
    turn = recipe.get("rotate", 0)
    if type(turn) is not int or turn not in (0, 90, 180, 270):
        raise ValueError("Rotation must be 0, 90, 180 or 270")
    image = np.ascontiguousarray(np.rot90(rgb, -turn // 90))
    h, w = image.shape[:2]
    if "finger" in recipe:
        (x, y, r, b), patch, _ = finger_patch(image, recipe["finger"])
        image = image.copy()
        image[y:b, x:r] = patch
    mask = backdrop_mask(image, recipe["backdrop"]) if "backdrop" in recipe else None
    if "faded" in recipe:
        alpha, color = faded_layer(image, recipe["faded"])
        weight = alpha[:, :, None].astype("uint16")
        image = ((image * (255 - weight) + color * weight + 127) // 255).astype("uint8")
    if mask is not None:
        image = image.copy()
        image[mask != 0] = 255
    if "split" in recipe:
        if set(recipe) - {"split", "rotate", "backdrop", "faded", "finger"}:
            raise ValueError("Use separate left and right recipes on a spread")
        split = recipe["split"]
        if not isinstance(split, dict) or set(split) - {"at", "left", "right", "order", "tilt"}:
            raise ValueError("Expected split with at, left, right and order")
        fraction = _real(split.get("at"), 0.25, 0.75)
        tilt = _real(split.get("tilt", 0), -4, 4)
        if tilt:
            image = _geometry(image, {"deskew": tilt}, canvas=(255, 255, 255))
        mid = round(image.shape[1] / 2 + (fraction - 0.5) * w * np.cos(np.deg2rad(tilt)))
        pages = []
        for side, part in (("left", image[:, :mid]), ("right", image[:, mid:])):
            spec = split.get(side, {})
            if not isinstance(spec, dict) or "split" in spec:
                raise ValueError("Nested spreads are unsupported")
            pages.extend(correct(part, spec))
        order = split.get("order", "ltr")
        if order not in ("ltr", "rtl"):
            raise ValueError("Expected ltr or rtl")
        return pages if order == "ltr" else pages[::-1]
    if "margin" in recipe:
        image = _margin(image, recipe["margin"])
    if "crop" in recipe:
        x, y, r, b = _crop_bounds(recipe["crop"], w, h)
        image = image[y:b, x:r]
    if "despeckle" in recipe:
        if recipe["despeckle"] is not True:
            raise ValueError("despeckle accepts true only")
        smooth = cv.medianBlur(image, 3)
        delta = cv.absdiff(image, smooth).max(axis=2)
        image = np.where(((delta > 10) & (delta < 35))[:, :, None], smooth, image)
    if {"lighting", "contrast"} & recipe.keys():
        image = _tone(image, recipe)
    if {"perspective", "deskew", "dewarp"} & recipe.keys():
        image = _geometry(image, recipe)
    return [np.ascontiguousarray(image)]


def assess(before, after, recipe):
    """Conservative screening, never a substitute for review of a new method."""
    warnings = []
    if "center_sheet" in recipe:
        warnings.append("verify both matching folios, four missing sides, gutter edges and donor paper")
    for page in after:
        if len(after) == 1 and page["edge_fraction"] < before["edge_fraction"] * 0.8:
            warnings.append("fine detail loss or changed scale")
        if page["boundary_ink"] > before["boundary_ink"] + 0.025:
            warnings.append("check content touching page boundaries")
        if "deskew" in recipe and (page["confidence"] < 0.75 or abs(page["angle"] or 0) > 0.25):
            warnings.append("weak or tilted output baselines")
        if page["contrast"] < before["contrast"] * 0.8:
            warnings.append("contrast loss or different content")
        if max(abs(x - y) for x, y in zip(before["paper"], page["paper"])) > 15:
            warnings.append("paper color shift")
        if "deskew" in recipe and (
            page["angle"] is None or before["angle"] is None or abs(page["angle"]) >= abs(before["angle"])
        ):
            warnings.append("no measured skew improvement")
    if set(recipe) & {"crop", "split", "margin", "backdrop", "perspective", "despeckle", "dewarp"}:
        warnings.append("verify boundaries, small marks and illustrations")
    if "backdrop" in recipe and not recipe.get("rotate"):
        for side in before["findings"].get("backdrop_jumps", {}):
            if side in recipe["backdrop"]:
                warnings.append(f"check sudden changes in {side} mask depth against the original")
    if "faded" in recipe:
        warnings.append("check faint strokes, speckle and paper within the selected block")
    if "finger" in recipe:
        warnings.append("verify blank margin, donor paper, shadow and adjacent printed marks")
    return warnings


def automatic(measurements):
    """Only promoted methods with an explicit unattended policy may change pixels."""
    if (
        MATURITY["deskew"] == "automatic"
        and measurements["confidence"] >= 0.95
        and set(measurements["findings"]) == {"deskew"}
        and abs(measurements["angle"]) <= 3
    ):
        return {"deskew": measurements["angle"]}
    return {}
