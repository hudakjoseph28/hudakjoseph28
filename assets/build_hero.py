#!/usr/bin/env python3
"""Build the animated profile hero used by README.md.

The loop moves from Joey's name into a cell-built JH monogram, through his
roles, and back to the name. The monogram is intentionally one continuous
idea: the stem of the J is also the left stem of the H.

Run from the repository root:

    python3 assets/build_hero.py --stills
    python3 assets/build_hero.py
"""

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "hero.gif"

W, H = 960, 540
SCALE = 3
FPS = 24

BG_TOP = (10, 15, 27)
BG_BOTTOM = (5, 8, 16)
INK_TOP = (255, 255, 255)
INK_BOTTOM = (224, 231, 240)
MUTED = (134, 148, 168)
GRID = (74, 91, 116)
MINT = (79, 242, 190)
CYAN = (76, 196, 255)

FONT_PATH = "/System/Library/Fonts/Avenir Next.ttc"
NAME_INDEX = 2  # Demi Bold
TITLE_INDEX = 5  # Medium

NAME = "Joseph Hudak"
TITLES = (
    "Software Engineer",
    "On-chain Developer",
    "Full-Stack · Mobile",
)
NAME_SIZE = 72
TITLE_SIZE = 58
TITLE_MAX_W = 820

# One loop joins on the full name, so there is no visible seam.
NAME_HOLD = 1.70
NAME_OUT = 0.48
BUILD = 1.78
LOGO_HOLD = 1.55
LOGO_OUT = 0.48
GAP = 0.12
TITLE_IN = 0.46
TITLE_HOLD = 1.38
TITLE_OUT = 0.40
TITLE_GAP = 0.10
NAME_IN = 0.48
FINAL_HOLD = 1.20

# The cell grid and monogram are deliberately aligned. The shared x position
# is both the J stem and the H's left stem.
GRID_STEP = 18
GRID_X = 12
GRID_Y = 9
CELL_SIZE = 11.2
SHARED_X = 426.0
RIGHT_X = 588.0
TOP_Y = 135.0
BAR_Y = 261.0
HOOK_Y = 333.0
BOTTOM_Y = 387.0
HOOK_LEFT = 354.0
MARK_RADIUS = 20.0


def clamp01(value):
    return 0.0 if value < 0 else 1.0 if value > 1 else value


def smooth(value):
    value = clamp01(value)
    return value * value * (3 - 2 * value)


def smoother(value):
    value = clamp01(value)
    return value * value * value * (value * (value * 6 - 15) + 10)


def span(value, start, end):
    if end <= start:
        return 0.0
    return clamp01((value - start) / (end - start))


def mix(a, b, amount):
    amount = clamp01(amount)
    return tuple(int(a[i] * (1 - amount) + b[i] * amount + 0.5) for i in range(3))


def stable_noise(x, y):
    """Small deterministic value in the range 0..1."""
    value = math.sin(x * 12.9898 + y * 78.233) * 43758.5453
    return value - math.floor(value)


def quadratic(p0, p1, p2, count=36):
    points = []
    for i in range(count + 1):
        t = i / count
        u = 1 - t
        points.append(
            (
                u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1],
            )
        )
    return points


def monogram_paths():
    stem = [(SHARED_X, TOP_Y), (SHARED_X, HOOK_Y)]
    hook = quadratic(
        (SHARED_X, HOOK_Y),
        (SHARED_X, BOTTOM_Y),
        (HOOK_LEFT, BOTTOM_Y),
    )
    return {
        "shared": stem + hook[1:],
        "bar": [(SHARED_X, BAR_Y), (RIGHT_X, BAR_Y)],
        "right": [(RIGHT_X, TOP_Y), (RIGHT_X, BOTTOM_Y)],
    }


PATHS = monogram_paths()


def nearest_on_polyline(point, points):
    lengths = []
    total = 0.0
    for i in range(1, len(points)):
        length = math.dist(points[i - 1], points[i])
        lengths.append(length)
        total += length

    best_distance = float("inf")
    best_progress = 0.0
    walked = 0.0
    px, py = point
    for i, length in enumerate(lengths):
        ax, ay = points[i]
        bx, by = points[i + 1]
        if length < 1e-6:
            continue
        dx, dy = bx - ax, by - ay
        local = clamp01(((px - ax) * dx + (py - ay) * dy) / (length * length))
        qx, qy = ax + dx * local, ay + dy * local
        distance = math.hypot(px - qx, py - qy)
        if distance < best_distance:
            best_distance = distance
            best_progress = (walked + length * local) / total
        walked += length
    return best_distance, best_progress


def target_cells():
    cells = []
    min_x, max_x = HOOK_LEFT - MARK_RADIUS, RIGHT_X + MARK_RADIUS
    min_y, max_y = TOP_Y - MARK_RADIUS, BOTTOM_Y + MARK_RADIUS
    x = GRID_X
    while x <= W:
        y = GRID_Y
        if min_x <= x <= max_x:
            while y <= H:
                if min_y <= y <= max_y:
                    shared_d, shared_u = nearest_on_polyline((x, y), PATHS["shared"])
                    bar_d, bar_u = nearest_on_polyline((x, y), PATHS["bar"])
                    right_d, _right_u = nearest_on_polyline((x, y), PATHS["right"])
                    candidates = []
                    if shared_d <= MARK_RADIUS:
                        candidates.append(0.03 + 0.52 * shared_u)
                    if bar_d <= MARK_RADIUS:
                        candidates.append(0.40 + 0.27 * bar_u)
                    if right_d <= MARK_RADIUS:
                        reach = abs(y - BAR_Y) / max(BAR_Y - TOP_Y, BOTTOM_Y - BAR_Y)
                        # The second H stem starts only after the crossbar
                        # reaches it, then grows upward and downward.
                        candidates.append(0.69 + 0.30 * reach)
                    if candidates:
                        jitter = (stable_noise(x, y) - 0.5) * 0.045
                        cells.append((x, y, clamp01(min(candidates) + jitter)))
                y += GRID_STEP
        x += GRID_STEP
    return tuple(cells)


CELLS = target_cells()


def clock():
    marks = {}
    marks["name_hold_end"] = NAME_HOLD
    marks["name_gone"] = marks["name_hold_end"] + NAME_OUT
    marks["build_start"] = marks["name_hold_end"] + NAME_OUT * 0.34
    marks["build_end"] = marks["build_start"] + BUILD
    marks["logo_hold_end"] = marks["build_end"] + LOGO_HOLD
    marks["logo_gone"] = marks["logo_hold_end"] + LOGO_OUT

    time = marks["logo_gone"] + GAP
    titles = []
    for index, _title in enumerate(TITLES):
        fade_in_start = time
        fade_in_end = fade_in_start + TITLE_IN
        fade_out_start = fade_in_end + TITLE_HOLD
        fade_out_end = fade_out_start + TITLE_OUT
        titles.append((fade_in_start, fade_in_end, fade_out_start, fade_out_end))
        time = fade_out_end
        if index < len(TITLES) - 1:
            time += TITLE_GAP
    marks["titles"] = titles
    marks["name_in"] = time + GAP
    marks["name_back"] = marks["name_in"] + NAME_IN
    marks["end"] = marks["name_back"] + FINAL_HOLD
    return marks


MARKS = clock()


def base_background():
    canvas = Image.new("RGB", (W, H), BG_BOTTOM)
    draw = ImageDraw.Draw(canvas)
    for y in range(H):
        vertical = y / max(1, H - 1)
        color = mix(BG_TOP, BG_BOTTOM, vertical)
        draw.line((0, y, W, y), fill=color)
    # Keep the background tonal rather than radial. It survives GIF palette
    # compression cleanly without visible contour bands.
    return canvas.convert("RGBA")


BACKGROUND = base_background()


def text_mask(text, size, font_index, tracking):
    canvas = Image.new("L", (W * SCALE, H * SCALE), 0)
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(FONT_PATH, int(size * SCALE), index=font_index)
    tracking_px = tracking * SCALE
    widths = []
    for character in text:
        box = draw.textbbox((0, 0), character, font=font)
        widths.append((character, box[2] - box[0], box))
    full_box = draw.textbbox((0, 0), text, font=font)
    total_width = sum(width for _character, width, _box in widths)
    total_width += tracking_px * max(0, len(widths) - 1)
    text_height = full_box[3] - full_box[1]
    x = (W * SCALE - total_width) / 2
    y = (H * SCALE - text_height) / 2 - full_box[1]
    for character, width, box in widths:
        draw.text((x - box[0], y), character, font=font, fill=255)
        x += width + tracking_px
    return canvas, total_width / SCALE


def glossy_text_layer(text, size, font_index, tracking=0):
    mask, width = text_mask(text, size, font_index, tracking)
    gradient = Image.new("RGBA", mask.size)
    gradient_draw = ImageDraw.Draw(gradient)
    for y in range(mask.height):
        amount = y / max(1, mask.height - 1)
        color = mix(INK_TOP, INK_BOTTOM, amount)
        gradient_draw.line((0, y, mask.width, y), fill=color + (255,))
    gradient.putalpha(mask)

    shadow_mask = mask.filter(ImageFilter.GaussianBlur(5 * SCALE))
    shadow = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    shadow.putalpha(shadow_mask.point(lambda value: int(value * 0.24)))
    shadow_rgb = Image.new("RGBA", mask.size, (0, 0, 0, 255))
    shadow_rgb.putalpha(shadow.getchannel("A"))
    result = Image.alpha_composite(shadow_rgb, gradient)
    return result.resize((W, H), Image.Resampling.LANCZOS), width


def fit_title_size():
    size = TITLE_SIZE
    while size > 38:
        widest = 0
        for title in TITLES:
            _mask, width = text_mask(title, size, TITLE_INDEX, 0.2)
            widest = max(widest, width)
        if widest <= TITLE_MAX_W:
            return size
        size -= 1
    return size


def ambient_grid_layer():
    canvas = Image.new("RGBA", (W * SCALE, H * SCALE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    radius = 1.12 * SCALE
    x = GRID_X
    while x < W:
        y = GRID_Y
        while y < H:
            edge = min(x / W, y / H, 1 - x / W, 1 - y / H)
            edge_alpha = smooth(edge / 0.12)
            center = math.hypot((x - W / 2) / (W * 0.62), (y - H / 2) / (H * 0.82))
            focus = 1 - 0.48 * clamp01(center)
            alpha = int(104 * edge_alpha * focus)
            draw.ellipse(
                (x * SCALE - radius, y * SCALE - radius, x * SCALE + radius, y * SCALE + radius),
                fill=GRID + (alpha,),
            )
            y += GRID_STEP
        x += GRID_STEP
    return canvas.resize((W, H), Image.Resampling.LANCZOS)


def pop_scale(local):
    local = clamp01(local)
    # A quiet overshoot makes each cell feel placed rather than simply faded.
    if local < 0.72:
        return 1.08 * smooth(local / 0.72)
    return 1.08 - 0.08 * smooth((local - 0.72) / 0.28)


def logo_layer(progress, shimmer):
    canvas = Image.new("RGBA", (W * SCALE, H * SCALE), (0, 0, 0, 0))
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    glow_draw = ImageDraw.Draw(glow)

    mark_min_x = HOOK_LEFT - MARK_RADIUS
    mark_max_x = RIGHT_X + MARK_RADIUS
    sweep_x = mark_min_x - 45 + shimmer * (mark_max_x - mark_min_x + 90)

    for x, y, reveal in CELLS:
        local = smooth(span(progress, reveal - 0.075, reveal + 0.055))
        if local <= 0.002:
            continue
        scale = pop_scale(local)
        half = CELL_SIZE * scale * SCALE / 2
        radius = 3.2 * SCALE
        color_mix = (x - mark_min_x) / max(1, mark_max_x - mark_min_x)
        color = mix(MINT, CYAN, color_mix)

        sweep = math.exp(-((x - sweep_x) / 25) ** 2) if 0 < shimmer < 1 else 0.0
        color = mix(color, INK_TOP, sweep * 0.72)
        alpha = int(255 * local)
        box = (
            x * SCALE - half,
            y * SCALE - half,
            x * SCALE + half,
            y * SCALE + half,
        )
        glow_draw.rounded_rectangle(box, radius=radius, fill=color + (int(alpha * 0.72),))
        draw.rounded_rectangle(box, radius=radius, fill=color + (alpha,))

        # A tiny top-edge reflection gives the cells their glass finish.
        inset = 1.7 * SCALE
        highlight_alpha = int(alpha * (0.28 + 0.42 * sweep))
        draw.line(
            (
                box[0] + inset,
                box[1] + 1.2 * SCALE,
                box[2] - inset,
                box[1] + 1.2 * SCALE,
            ),
            fill=INK_TOP + (highlight_alpha,),
            width=max(1, SCALE),
        )

    glow = glow.filter(ImageFilter.GaussianBlur(6.8 * SCALE))
    result = Image.alpha_composite(glow, canvas)
    return result.resize((W, H), Image.Resampling.LANCZOS)


def shifted(layer, dy):
    if abs(dy) < 0.05:
        return layer
    result = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    result.paste(layer, (0, int(round(dy))))
    return result


def blit(base, layer, alpha, dy=0):
    if alpha <= 0.003:
        return base
    if dy:
        layer = shifted(layer, dy)
    if alpha < 0.997:
        red, green, blue, mask = layer.split()
        mask = mask.point(lambda value, amount=alpha: int(value * amount))
        layer = Image.merge("RGBA", (red, green, blue, mask))
    return Image.alpha_composite(base, layer)


def name_state(time):
    if time <= MARKS["name_hold_end"]:
        return 1.0, 0.0
    if time < MARKS["name_gone"]:
        amount = smoother(span(time, MARKS["name_hold_end"], MARKS["name_gone"]))
        return 1 - amount, -8 * amount
    if time < MARKS["name_in"]:
        return 0.0, 9.0
    amount = smoother(span(time, MARKS["name_in"], MARKS["name_back"]))
    return amount, 9 * (1 - amount)


def build_progress(time):
    return smoother(span(time, MARKS["build_start"], MARKS["build_end"]))


def logo_alpha(time):
    if time < MARKS["build_start"]:
        return 0.0
    if time <= MARKS["logo_hold_end"]:
        return 1.0
    return 1 - smoother(span(time, MARKS["logo_hold_end"], MARKS["logo_gone"]))


def grid_alpha(time):
    fade_in = smoother(span(time, MARKS["build_start"] - 0.08, MARKS["build_start"] + 0.56))
    return fade_in * logo_alpha(time) * 0.78


def shimmer_progress(time):
    start = MARKS["build_end"] + 0.18
    end = min(MARKS["logo_hold_end"] - 0.18, start + 0.95)
    if time < start or time > end:
        return -1.0
    return smoother(span(time, start, end))


def title_states(time):
    states = []
    for fade_in_start, fade_in_end, fade_out_start, fade_out_end in MARKS["titles"]:
        if time < fade_in_start or time >= fade_out_end:
            states.append((0.0, 8.0))
        elif time < fade_in_end:
            amount = smoother(span(time, fade_in_start, fade_in_end))
            states.append((amount, 8 * (1 - amount)))
        elif time < fade_out_start:
            states.append((1.0, 0.0))
        else:
            amount = smoother(span(time, fade_out_start, fade_out_end))
            states.append((1 - amount, -7 * amount))
    return states


def prepare():
    title_size = fit_title_size()
    name, name_width = glossy_text_layer(NAME, NAME_SIZE, NAME_INDEX, tracking=0.15)
    titles = []
    for title in TITLES:
        layer, width = glossy_text_layer(title, title_size, TITLE_INDEX, tracking=0.2)
        titles.append(layer)
        print(f"title {title!r} {width:.0f}px at {title_size}px")
    print(f"name width {name_width:.0f}px at {NAME_SIZE}px")
    print(f"monogram cells {len(CELLS)}")
    print(f"duration {MARKS['end']:.2f}s")
    return {
        "name": name,
        "titles": titles,
        "grid": ambient_grid_layer(),
        "logos": {},
    }


def cached_logo(cache, progress, shimmer):
    key = (round(progress, 4), round(shimmer, 4))
    if key not in cache["logos"]:
        cache["logos"][key] = logo_layer(progress, shimmer)
    return cache["logos"][key]


def frame_at(time, cache):
    frame = BACKGROUND.copy()
    frame = blit(frame, cache["grid"], grid_alpha(time))

    progress = build_progress(time)
    logo_opacity = logo_alpha(time)
    if logo_opacity > 0.003:
        shimmer = shimmer_progress(time)
        logo = cached_logo(cache, progress, shimmer)
        frame = blit(frame, logo, logo_opacity)

    name_opacity, name_dy = name_state(time)
    frame = blit(frame, cache["name"], name_opacity, name_dy)
    for layer, (opacity, dy) in zip(cache["titles"], title_states(time)):
        frame = blit(frame, layer, opacity, dy)
    return frame.convert("RGB")


def sample_frames(cache):
    frames = []

    def hold(time, milliseconds):
        frames.append((frame_at(time, cache), milliseconds))

    def motion(start, end):
        count = max(2, int(round((end - start) * FPS)))
        step = (end - start) / count
        for index in range(count):
            frames.append(
                (frame_at(start + index * step, cache), int(round(1000 / FPS)))
            )

    hold(0.0, int(NAME_HOLD * 1000))
    motion(MARKS["name_hold_end"], MARKS["build_end"])
    motion(MARKS["build_end"], MARKS["logo_hold_end"])
    motion(MARKS["logo_hold_end"], MARKS["name_back"])
    hold(MARKS["name_back"], int(FINAL_HOLD * 1000))
    return frames


def palette_image():
    colors = []

    def ramp(start, end, count):
        for index in range(count):
            amount = index / max(1, count - 1)
            colors.append(mix(start, end, amount))

    ramp(BG_BOTTOM, BG_TOP, 32)
    ramp(BG_TOP, INK_TOP, 64)
    ramp(BG_TOP, MUTED, 24)
    ramp(BG_TOP, GRID, 24)
    ramp(BG_TOP, MINT, 52)
    ramp(BG_TOP, CYAN, 52)
    unique = []
    seen = set()
    for color in colors:
        if color not in seen:
            seen.add(color)
            unique.append(color)
    flat = []
    for color in unique[:256]:
        flat.extend(color)
    flat.extend([0] * (768 - len(flat)))
    image = Image.new("P", (1, 1))
    image.putpalette(flat)
    return image


def quantize(frames):
    palette = palette_image()
    return [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]


def write_gif(frames, path):
    images = [image for image, _duration in frames]
    durations = [duration for _image, duration in frames]
    paletted = quantize(images)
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
    destination = Path("/tmp/hero-stills")
    destination.mkdir(parents=True, exist_ok=True)
    shots = {
        "01_name": 0.4,
        "02_name_fading": MARKS["name_hold_end"] + NAME_OUT * 0.55,
        "03_cells_early": MARKS["build_start"] + BUILD * 0.22,
        "04_cells_mid": MARKS["build_start"] + BUILD * 0.58,
        "05_monogram": MARKS["build_end"] + 0.08,
        "06_shimmer": MARKS["build_end"] + 0.62,
        "07_software": MARKS["titles"][0][1] + 0.24,
        "08_onchain": MARKS["titles"][1][1] + 0.24,
        "09_stack": MARKS["titles"][2][1] + 0.24,
        "10_name_return": MARKS["name_in"] + NAME_IN * 0.56,
    }
    for name, time in shots.items():
        image = frame_at(time, cache)
        image.save(destination / f"{name}.png")
        print(name, f"t={time:.2f}")
    print(destination)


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
