#!/usr/bin/env python3
"""Build the profile hero gif: name, JH monogram, then the roles.

The animation follows the same idea as gulkoa/GulkoA: one dark frame,
a serif name, a stroke monogram that draws on over a dot grid, then
the line resolves back out into type. Run from the repo:

    python3 assets/build_hero.py --stills
    python3 assets/build_hero.py
"""

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "hero.gif"

W, H = 960, 540
SCALE = 3
BG = (12, 16, 28)
INK = (245, 246, 248)
MINT = (54, 232, 168)
DOT = (76, 88, 108)
FONT_PATH = "/System/Library/Fonts/Supplemental/Hoefler Text.ttc"
FONT_INDEX = 0

NAME = "Joseph Hudak"
TITLES = (
    "Software Engineer",
    "On-chain Developer",
    "Full-Stack · Mobile",
)
NAME_SIZE = 78
TITLE_MAX_W = 820
STROKE = 23

# Timeline, seconds. The loop joins on the full name.
NAME_HOLD = 1.85
NAME_FADE = 0.50
DRAW = 1.55
LOGO_HOLD = 1.70
FADE = 0.42
GAP = 0.12
SWAP = 0.40
TITLE_GAP = 0.16
TITLE_HOLD = 1.45
LAST_HOLD = 1.55


def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def smooth(t):
    t = clamp01(t)
    return t * t * (3 - 2 * t)


def span(t, a, b):
    if b <= a:
        return 0.0
    return clamp01((t - a) / (b - a))


def clip_path(pts, progress):
    if progress >= 1:
        return list(pts)
    if progress <= 0 or len(pts) < 2:
        return []
    segs = []
    total = 0.0
    for i in range(1, len(pts)):
        dx = pts[i][0] - pts[i - 1][0]
        dy = pts[i][1] - pts[i - 1][1]
        d = math.hypot(dx, dy)
        segs.append(d)
        total += d
    if total <= 0:
        return []
    target = total * progress
    out = [pts[0]]
    acc = 0.0
    for i, d in enumerate(segs):
        if acc + d >= target - 1e-6:
            if d < 1e-6:
                out.append(pts[i + 1])
                return out
            u = (target - acc) / d
            out.append(
                (
                    pts[i][0] + (pts[i + 1][0] - pts[i][0]) * u,
                    pts[i][1] + (pts[i + 1][1] - pts[i][1]) * u,
                )
            )
            return out
        acc += d
        out.append(pts[i + 1])
    return list(pts)


def arc(cx, cy, radius, a0, a1, n=56):
    return [
        (
            cx + radius * math.cos(a0 + (a1 - a0) * i / n),
            cy + radius * math.sin(a0 + (a1 - a0) * i / n),
        )
        for i in range(n + 1)
    ]


def build_paths():
    """JH in local space. A quarter-circle hook, then an H. Centered later."""
    top, bot = 0.0, 372.0
    jx = 0.0
    radius = 86.0
    hl, hr = 104.0, 210.0
    hook = arc(jx - radius, bot - radius, radius, 0, math.pi / 2)
    j_path = [(jx, top), (jx, bot - radius)] + hook[1:]
    bar_y = top + 0.46 * (bot - top)
    paths = {
        "j": j_path,
        "hl": [(hl, top), (hl, bot)],
        "bar": [(hl, bar_y), (hr, bar_y)],
        "hr": [(hr, top), (hr, bot)],
    }
    pts = [p for path in paths.values() for p in path]
    pad = STROKE / 2
    minx = min(p[0] for p in pts) - pad
    maxx = max(p[0] for p in pts) + pad
    miny = min(p[1] for p in pts) - pad
    maxy = max(p[1] for p in pts) + pad
    dx = W / 2 - (minx + maxx) / 2
    dy = H / 2 - (miny + maxy) / 2
    return {k: [(x + dx, y + dy) for x, y in v] for k, v in paths.items()}


PATHS = build_paths()
# Draw order and where each stroke sits inside the 0..1 draw.
REVEAL = (
    ("j", 0.00, 0.46),
    ("hl", 0.34, 0.64),
    ("bar", 0.52, 0.74),
    ("hr", 0.64, 1.00),
)


def clock():
    """Absolute phase boundaries."""
    t = 0.0
    marks = {"name_hold_end": t + NAME_HOLD}
    t = marks["name_hold_end"]
    marks["name_gone"] = t + NAME_FADE
    t = marks["name_gone"]
    marks["draw_end"] = t + DRAW
    t = marks["draw_end"]
    marks["logo_hold_end"] = t + LOGO_HOLD
    t = marks["logo_hold_end"] + FADE + GAP
    marks["logo_fade_end"] = marks["logo_hold_end"] + FADE
    # Each title fades in on an empty frame, holds, then fades out
    # before the next one starts. Words never sit on top of each other.
    title_times = []
    for i, _ in enumerate(TITLES):
        fade_in_start = t
        fade_in_end = t + SWAP
        hold_for = LAST_HOLD if i == len(TITLES) - 1 else TITLE_HOLD
        fade_out_start = fade_in_end + hold_for
        fade_out_end = fade_out_start + SWAP
        title_times.append((fade_in_start, fade_in_end, fade_out_start, fade_out_end))
        t = fade_out_end
        if i < len(TITLES) - 1:
            t += TITLE_GAP
    marks["titles"] = title_times
    marks["name_in"] = title_times[-1][3] + TITLE_GAP
    marks["name_back"] = marks["name_in"] + SWAP
    marks["end"] = marks["name_back"]
    return marks


MARKS = clock()


def name_alpha(t):
    if t <= MARKS["name_hold_end"]:
        return 1.0
    if t < MARKS["name_gone"]:
        return 1.0 - smooth(span(t, MARKS["name_hold_end"], MARKS["name_gone"]))
    if t < MARKS["name_in"]:
        return 0.0
    if t < MARKS["name_back"]:
        return smooth(span(t, MARKS["name_in"], MARKS["name_back"]))
    return 1.0


def draw_progress(t):
    return smooth(span(t, MARKS["name_gone"] - 0.08, MARKS["draw_end"]))


def logo_alpha(t):
    if t < MARKS["name_gone"] - 0.08:
        return 0.0
    if t <= MARKS["logo_hold_end"]:
        return 1.0
    return 1.0 - smooth(span(t, MARKS["logo_hold_end"], MARKS["logo_fade_end"]))


def grid_alpha(t):
    appear = smooth(span(t, MARKS["name_gone"] + 0.35, MARKS["draw_end"]))
    return appear * logo_alpha(t)


def title_alphas(t):
    out = []
    for fade_in_start, fade_in_end, fade_out_start, fade_out_end in MARKS["titles"]:
        if t < fade_in_start or t >= fade_out_end:
            alpha = 0.0
        elif t < fade_in_end:
            alpha = smooth(span(t, fade_in_start, fade_in_end))
        elif t < fade_out_start:
            alpha = 1.0
        else:
            alpha = 1.0 - smooth(span(t, fade_out_start, fade_out_end))
        out.append(alpha)
    return out


def text_layer(text, size):
    canvas = Image.new("RGBA", (W * SCALE, H * SCALE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(FONT_PATH, size * SCALE, index=FONT_INDEX)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = (W * SCALE - tw) / 2 - bbox[0]
    y = (H * SCALE - th) / 2 - bbox[1]
    draw.text((x, y), text, font=font, fill=INK + (255,))
    return canvas.resize((W, H), Image.Resampling.LANCZOS), tw / SCALE


def fit_title_size():
    draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    size = NAME_SIZE
    while size > 36:
        font = ImageFont.truetype(FONT_PATH, size, index=FONT_INDEX)
        widest = 0
        for text in TITLES:
            bbox = draw.textbbox((0, 0), text, font=font)
            widest = max(widest, bbox[2] - bbox[0])
        if widest <= TITLE_MAX_W:
            return size
        size -= 1
    return size


def resample(pts, step):
    if len(pts) < 2:
        return list(pts)
    out = [pts[0]]
    dist_into = 0.0
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        dist = math.hypot(x1 - x0, y1 - y0)
        if dist < 1e-6:
            continue
        ux, uy = (x1 - x0) / dist, (y1 - y0) / dist
        pos = step - dist_into
        while pos <= dist + 1e-6:
            out.append((x0 + ux * pos, y0 + uy * pos))
            pos += step
        dist_into = dist - (pos - step)
        if dist_into < 0:
            dist_into = 0.0
    if math.hypot(out[-1][0] - pts[-1][0], out[-1][1] - pts[-1][1]) > 0.5:
        out.append(pts[-1])
    return out


def stroke_layer(progress):
    """Constant-width round stroke. Stamped circles avoid joint kinks on the hook."""
    canvas = Image.new("RGBA", (W * SCALE, H * SCALE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    sw = STROKE * SCALE
    step = max(1.5, sw / 7.5)
    radius = sw / 2
    color = MINT + (255,)
    for key, a, b in REVEAL:
        local = 1.0 if progress >= 1 else smooth(span(progress, a, b))
        pts = clip_path(PATHS[key], local)
        if not pts:
            continue
        scaled = [(x * SCALE, y * SCALE) for x, y in pts]
        for x, y in resample(scaled, step):
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)
    return canvas.resize((W, H), Image.Resampling.LANCZOS)


def grid_layer():
    canvas = Image.new("RGBA", (W * SCALE, H * SCALE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    spacing = 26 * SCALE
    radius = 1.55 * SCALE
    color = DOT + (255,)
    margin = 18 * SCALE
    y = margin
    row = 0
    while y < H * SCALE - margin:
        x = margin + (spacing / 2 if row % 2 else 0)
        while x < W * SCALE - margin:
            # Soften the corners so the field doesn't feel like a texture tile.
            nx = x / (W * SCALE)
            ny = y / (H * SCALE)
            edge = min(nx, ny, 1 - nx, 1 - ny)
            fade = clamp01(edge / 0.12)
            if fade > 0.04:
                c = DOT + (int(255 * fade),)
                draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=c)
            x += spacing
        y += spacing
        row += 1
    return canvas.resize((W, H), Image.Resampling.LANCZOS)


def blit(base, layer, alpha):
    if alpha <= 0.004:
        return base
    if alpha >= 0.996:
        return Image.alpha_composite(base, layer)
    r, g, b, a = layer.split()
    a = a.point(lambda p, al=alpha: int(p * al))
    return Image.alpha_composite(base, Image.merge("RGBA", (r, g, b, a)))


def compose(layers):
    base = Image.new("RGBA", (W, H), BG + (255,))
    for layer, alpha in layers:
        base = blit(base, layer, alpha)
    return base.convert("RGB")


def prepare():
    global TITLE_SIZE
    TITLE_SIZE = fit_title_size()
    name, name_w = text_layer(NAME, NAME_SIZE)
    titles = []
    for text in TITLES:
        layer, width = text_layer(text, TITLE_SIZE)
        titles.append(layer)
        print(f"title {text!r} {width:.0f}px at {TITLE_SIZE}px")
    print(f"name width {name_w:.0f}px at {NAME_SIZE}px")
    print(f"duration {MARKS['end']:.2f}s")
    full_logo = stroke_layer(1.0)
    # stroke_layer(1) still runs smooth(span) which at progress 1 is 1. Good.
    grid = grid_layer()
    return {
        "name": name,
        "titles": titles,
        "logo": full_logo,
        "grid": grid,
    }


def logo_at(progress, cache):
    if progress >= 0.999:
        return cache["logo"]
    if progress <= 0.001:
        return None
    return stroke_layer(progress)


def frame_at(t, cache, logo_cache):
    layers = [(cache["grid"], grid_alpha(t))]
    progress = draw_progress(t)
    alpha = logo_alpha(t)
    if alpha > 0 and progress > 0:
        key = round(progress, 3)
        if key not in logo_cache:
            logo_cache[key] = logo_at(progress, cache)
        logo = logo_cache[key]
        if logo is not None:
            layers.append((logo, alpha))
    layers.append((cache["name"], name_alpha(t)))
    for layer, alpha in zip(cache["titles"], title_alphas(t)):
        layers.append((layer, alpha))
    return compose(layers)


def sample_frames(cache):
    frames = []
    logo_cache = {1.0: cache["logo"]}
    fps = 24

    def hold(t, ms):
        frames.append((frame_at(t, cache, logo_cache), ms))

    def motion(t0, t1):
        n = max(2, int(round((t1 - t0) * fps)))
        step = (t1 - t0) / n
        for i in range(n):
            frames.append((frame_at(t0 + i * step, cache, logo_cache), int(round(1000 / fps))))

    hold(0.0, int(NAME_HOLD * 1000))
    motion(MARKS["name_hold_end"], MARKS["draw_end"])
    hold(MARKS["draw_end"], int(LOGO_HOLD * 1000))
    # Logo out, through every title, back to the name.
    motion(MARKS["logo_hold_end"], MARKS["end"])
    return frames


def palette_image():
    """Shared ramp so every frame uses the same colors and the background does not flicker."""
    colors = []

    def ramp(a, b, n):
        for i in range(n):
            t = i / (n - 1)
            colors.append(tuple(int(a[k] * (1 - t) + b[k] * t + 0.5) for k in range(3)))

    ramp(BG, INK, 56)
    ramp(BG, MINT, 56)
    ramp(BG, DOT, 24)
    uniq = []
    seen = set()
    for color in colors:
        if color not in seen:
            seen.add(color)
            uniq.append(color)
    flat = []
    for color in uniq[:256]:
        flat.extend(color)
    flat.extend([0] * (768 - len(flat)))
    image = Image.new("P", (1, 1))
    image.putpalette(flat)
    return image


def quantize(frames):
    palette = palette_image()
    return [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in frames]


def write_gif(frames, path):
    rgb = [im for im, _ in frames]
    durations = [ms for _, ms in frames]
    paletted = quantize(rgb)
    paletted[0].save(
        path,
        save_all=True,
        append_images=paletted[1:],
        duration=durations,
        loop=0,
        optimize=True,
        disposal=2,
    )


def write_stills(cache):
    dest = Path("/tmp/hero-stills")
    dest.mkdir(parents=True, exist_ok=True)
    logo_cache = {1.0: cache["logo"]}
    shots = {
        "01_name": 0.4,
        "02_name_fading": MARKS["name_hold_end"] + NAME_FADE * 0.45,
        "03_draw_early": MARKS["name_gone"] + DRAW * 0.22,
        "04_draw_mid": MARKS["name_gone"] + DRAW * 0.55,
        "05_logo": MARKS["draw_end"] + 0.2,
        "06_logo_fading": MARKS["logo_hold_end"] + FADE * 0.55,
        "07_software": MARKS["titles"][0][1] + 0.25,
        "08_onchain": MARKS["titles"][1][1] + 0.25,
        "09_stack": MARKS["titles"][2][1] + 0.25,
        "10_between": MARKS["titles"][0][3] + TITLE_GAP * 0.5,
        "11_back_to_name": MARKS["name_in"] + SWAP * 0.55,
    }
    for name, t in shots.items():
        im = frame_at(t, cache, logo_cache)
        im.save(dest / f"{name}.png")
        print(name, f"t={t:.2f}")
    print(dest)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stills", action="store_true")
    args = parser.parse_args()
    cache = prepare()
    if args.stills:
        write_stills(cache)
        return
    frames = sample_frames(cache)
    print(f"frames {len(frames)}")
    write_gif(frames, OUT)
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
