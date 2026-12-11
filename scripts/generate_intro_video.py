"""Generate a 1920x1080 Full HD WebM (VP8) intro splash video for EduPay Billing.

Matches the dark-navy digital tech grid, floating 3D-shaded graduation cap,
curled white & blue fee receipt, and glowing cyan orbital light trails.
"""

from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "frontend" / "assets"
OUTPUT_WEBM = ASSETS_DIR / "edupay-intro-1080p.webm"
OUTPUT_POSTER = ASSETS_DIR / "edupay-intro-poster.jpg"

WIDTH, HEIGHT = 1920, 1080
FPS = 30
DURATION_SEC = 4.0
TOTAL_FRAMES = int(FPS * DURATION_SEC)


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_sine(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return -(math.cos(math.pi * t) - 1.0) / 2.0


def load_font(size: int, bold: bool = False):
    candidates = (
        ["C:/Windows/Fonts/seguisb.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf"]
    )
    for p in candidates:
        try:
            return ImageFont.truetype(p, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


def build_base_background() -> np.ndarray:
    """Create the deep navy radial gradient + 3D perspective digital tech grid."""
    y_idx, x_idx = np.mgrid[0:HEIGHT, 0:WIDTH].astype(np.float32)
    cx, cy = WIDTH * 0.5, HEIGHT * 0.43
    dx = (x_idx - cx) / (WIDTH * 0.6)
    dy = (y_idx - cy) / (HEIGHT * 0.65)
    dist = np.sqrt(dx * dx + dy * dy)
    radial = np.clip(1.0 - dist, 0.0, 1.0) ** 1.7

    # Deep navy base (#020814 -> #08244b center glow)
    r = 2.0 + radial * 14.0
    g = 9.0 + radial * 46.0
    b = 24.0 + radial * 96.0
    bg = np.stack([b, g, r], axis=-1)  # BGR float32

    # Perspective cyber-grid floor below horizon
    horizon = int(HEIGHT * 0.48)
    grid_layer = np.zeros_like(bg)
    rng = np.random.default_rng(42)

    # Vertical perspective rays
    vanish_x, vanish_y = WIDTH * 0.5, HEIGHT * 0.36
    for i in range(-18, 19):
        bx = WIDTH * 0.5 + i * 195
        cv2.line(
            grid_layer,
            (int(vanish_x), int(vanish_y)),
            (int(bx), HEIGHT),
            (90, 48, 18),
            1,
            cv2.LINE_AA,
        )

    # Horizontal perspective depth lines
    for k in range(1, 22):
        p = (k / 21.0) ** 2.1
        yy = int(horizon + p * (HEIGHT - horizon))
        alpha_scale = 0.25 + 0.75 * p
        cv2.line(
            grid_layer,
            (0, yy),
            (WIDTH, yy),
            (int(95 * alpha_scale), int(55 * alpha_scale), int(20 * alpha_scale)),
            1,
            cv2.LINE_AA,
        )

    # Subtle glowing tech circuit blocks on floor
    for _ in range(55):
        px = int(rng.integers(80, WIDTH - 80))
        py = int(rng.integers(horizon + 30, HEIGHT - 30))
        w = int(rng.integers(30, 140))
        h = int(rng.integers(10, 44))
        cv2.rectangle(grid_layer, (px, py), (px + w, py + h), (48, 28, 10), -1)
        if rng.random() > 0.55:
            cv2.rectangle(grid_layer, (px, py), (px + w, py + h), (130, 82, 24), 1, cv2.LINE_AA)

    # Mask grid fade smoothly near horizon & edges
    mask = np.clip((y_idx - horizon + 90) / 260.0, 0.0, 1.0) * np.clip(1.0 - np.abs(x_idx - cx) / (WIDTH * 0.68), 0.15, 1.0)
    bg = np.clip(bg + grid_layer * mask[..., None] * 0.65, 0, 255)

    # Ambient light streaks / circuit traces
    for _ in range(28):
        x1 = int(rng.integers(100, WIDTH - 100))
        y1 = int(rng.integers(horizon + 40, HEIGHT - 40))
        length = int(rng.integers(80, 260))
        col = (210, 150, 45) if rng.random() > 0.4 else (245, 200, 90)
        cv2.line(bg, (x1, y1), (x1 + length, y1), col, 1, cv2.LINE_AA)

    return bg.astype(np.uint8)


def draw_graduation_cap(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float, alpha: float, tassel_swing: float) -> None:
    """Draw a crisp 3D-shaded blue & white graduation cap using supersampled Pillow vector polygons."""
    a = int(max(0, min(255, alpha * 255)))
    if a <= 0:
        return
    s = scale

    # Cap cylindrical base (white + ice-blue shading)
    base_pts_left = [
        (cx - 58 * s, cy + 16 * s),
        (cx, cy + 36 * s),
        (cx, cy + 74 * s),
        (cx - 58 * s, cy + 52 * s),
    ]
    base_pts_right = [
        (cx, cy + 36 * s),
        (cx + 58 * s, cy + 16 * s),
        (cx + 58 * s, cy + 52 * s),
        (cx, cy + 74 * s),
    ]
    draw.polygon(base_pts_left, fill=(241, 245, 249, a))
    draw.polygon(base_pts_right, fill=(191, 219, 254, a))
    # Rounded bottom curve highlight
    draw.ellipse([cx - 58 * s, cy + 44 * s, cx + 58 * s, cy + 78 * s], fill=(219, 234, 254, a))
    draw.polygon(base_pts_left, fill=(248, 250, 252, a))
    draw.polygon(base_pts_right, fill=(203, 224, 252, a))

    # Mortarboard diamond shadow underside
    under = [
        (cx, cy - 52 * s),
        (cx + 124 * s, cy + 4 * s),
        (cx, cy + 52 * s),
        (cx - 124 * s, cy + 4 * s),
    ]
    draw.polygon(under, fill=(29, 78, 216, a))

    # Mortarboard top diamond
    top = [
        (cx, cy - 58 * s),
        (cx + 124 * s, cy - 3 * s),
        (cx, cy + 45 * s),
        (cx - 124 * s, cy - 3 * s),
    ]
    draw.polygon(top, fill=(59, 130, 246, a), outline=(147, 197, 253, a))

    # Left bright facet highlight on mortarboard
    facet = [
        (cx, cy - 58 * s),
        (cx, cy + 45 * s),
        (cx - 124 * s, cy - 3 * s),
    ]
    draw.polygon(facet, fill=(96, 165, 250, int(a * 0.45)))

    # Center button & tassel cord
    draw.ellipse([cx - 8 * s, cy - 11 * s, cx + 8 * s, cy + 1 * s], fill=(191, 219, 254, a))
    cord_end_x = cx + 86 * s + tassel_swing * 8 * s
    cord_end_y = cy + 62 * s
    draw.line([(cx + 4 * s, cy - 5 * s), (cx + 82 * s, cy + 12 * s), (cord_end_x, cord_end_y)], fill=(125, 211, 252, a), width=max(2, int(5 * s)))
    # Tassel fringe
    draw.polygon(
        [
            (cord_end_x - 3 * s, cord_end_y),
            (cord_end_x + 3 * s, cord_end_y),
            (cord_end_x + 11 * s, cord_end_y + 26 * s),
            (cord_end_x - 11 * s, cord_end_y + 26 * s),
        ],
        fill=(56, 189, 248, a),
    )


def draw_receipt_icon(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float, alpha: float) -> None:
    """Draw a crisp 3D-curled white & blue fee receipt below the cap."""
    a = int(max(0, min(255, alpha * 255)))
    if a <= 0:
        return
    s = scale

    left = cx - 78 * s
    right = cx + 62 * s
    top = cy - 92 * s
    bottom = cy + 92 * s

    # Top-right curled flap behind paper
    curl_back = [
        (right - 14 * s, top),
        (right + 28 * s, top + 4 * s),
        (right + 28 * s, top + 46 * s),
        (right - 14 * s, top + 46 * s),
    ]
    draw.rounded_rectangle(
        [right - 18 * s, top, right + 28 * s, top + 54 * s],
        radius=int(18 * s),
        fill=(147, 197, 253, a),
    )
    draw.rounded_rectangle(
        [right - 12 * s, top + 4 * s, right + 22 * s, top + 48 * s],
        radius=int(14 * s),
        fill=(96, 165, 250, a),
    )

    # Main receipt body with serrated bottom edge
    pts = [
        (left, top + 16 * s),
        (left, bottom),
    ]
    teeth = 6
    step = (right - left) / teeth
    for i in range(teeth):
        x_mid = left + (i + 0.5) * step
        x_end = left + (i + 1.0) * step
        pts.append((x_mid, bottom - 15 * s))
        pts.append((x_end, bottom))
    pts.extend([
        (right, top + 14 * s),
        (right - 12 * s, top),
        (left + 14 * s, top),
    ])
    draw.polygon(pts, fill=(248, 250, 252, a))
    # Subtle left shading
    draw.rectangle([left, top + 16 * s, left + 14 * s, bottom - 12 * s], fill=(226, 232, 240, int(a * 0.6)))

    # Blue invoice header bar + itemized lines
    bar_w = max(2, int(11 * s))
    draw.rounded_rectangle([left + 20 * s, top + 30 * s, left + 82 * s, top + 42 * s], radius=int(6 * s), fill=(37, 99, 235, a))
    row_ys = [62, 86, 110, 134]
    row_widths = [54, 42, 58, 36]
    for ry, rw in zip(row_ys, row_widths):
        y0 = top + ry * s
        draw.rounded_rectangle([left + 20 * s, y0, left + (20 + rw) * s, y0 + bar_w], radius=int(5 * s), fill=(59, 130, 246, a))
        # Right amount tick
        draw.rounded_rectangle([right - 34 * s, y0, right - 18 * s, y0 + bar_w], radius=int(5 * s), fill=(29, 78, 216, a))


def draw_orbital_swish(
    canvas_bgr: np.ndarray,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    tilt_deg: float,
    phase: float,
    progress: float,
    front_only: bool,
) -> None:
    """Render glowing 3D cyan/white orbital light trails wrapping around the icons."""
    if progress <= 0.01:
        return

    glow = np.zeros_like(canvas_bgr, dtype=np.float32)
    core = np.zeros_like(canvas_bgr, dtype=np.float32)

    tilt = math.radians(tilt_deg)
    cos_t, sin_t = math.cos(tilt), math.sin(tilt)

    arc_span = math.pi * 1.15 * min(1.0, progress)
    steps = 90
    head_angle = phase

    prev_pt = None
    for i in range(steps + 1):
        u = i / steps
        ang = head_angle - (1.0 - u) * arc_span
        lx = rx * math.cos(ang)
        ly = ry * math.sin(ang)
        # Depth indicator: sin(ang) > 0 is in front of the center emblem
        in_front = math.sin(ang) >= 0
        x = cx + lx * cos_t - ly * sin_t
        y = cy + lx * sin_t + ly * cos_t
        pt = (int(x), int(y))

        if prev_pt is not None and in_front == front_only:
            intensity = (u ** 1.6)
            thickness_glow = max(2, int(14 * intensity))
            thickness_core = max(1, int(4 * intensity))
            cv2.line(glow, prev_pt, pt, (255 * intensity, 165 * intensity, 35 * intensity), thickness_glow, cv2.LINE_AA)
            cv2.line(core, prev_pt, pt, (255 * intensity, 240 * intensity, 200 * intensity), thickness_core, cv2.LINE_AA)
        prev_pt = pt

    # Bright comet head spark if on matching depth side
    lx_h = rx * math.cos(head_angle)
    ly_h = ry * math.sin(head_angle)
    if (math.sin(head_angle) >= 0) == front_only:
        hx = int(cx + lx_h * cos_t - ly_h * sin_t)
        hy = int(cy + lx_h * sin_t + ly_h * cos_t)
        cv2.circle(glow, (hx, hy), 16, (255, 200, 70), -1, cv2.LINE_AA)
        cv2.circle(core, (hx, hy), 6, (255, 255, 255), -1, cv2.LINE_AA)

    blurred_small = cv2.GaussianBlur(cv2.resize(glow, (WIDTH // 2, HEIGHT // 2)), (0, 0), sigmaX=7, sigmaY=7)
    blurred_glow = cv2.resize(blurred_small, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR)
    combined = np.clip(canvas_bgr.astype(np.float32) + blurred_glow * 0.95 + core * 0.95, 0, 255)
    canvas_bgr[:] = combined.astype(np.uint8)


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    base_bg = build_base_background()

    # Precompute radial center glow once (avoids expensive 1080p sigma=95 blur every frame)
    glow_small = np.zeros((HEIGHT // 4, WIDTH // 4, 3), dtype=np.float32)
    cv2.circle(glow_small, (WIDTH // 8, int(HEIGHT * 0.45 / 4)), 72, (130, 65, 18), -1)
    glow_small = cv2.GaussianBlur(glow_small, (0, 0), sigmaX=24, sigmaY=24)
    precomputed_glow = cv2.resize(glow_small, (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR)

    rng = np.random.default_rng(7)
    particles = [
        (
            float(rng.uniform(180, WIDTH - 180)),
            float(rng.uniform(120, HEIGHT - 160)),
            float(rng.uniform(1.5, 4.0)),
            float(rng.uniform(0.3, 1.0)),
            float(rng.uniform(0, 6.28)),
        )
        for _ in range(48)
    ]

    font_brand = load_font(76, bold=True)
    font_sub = load_font(28, bold=False)

    fourcc = cv2.VideoWriter_fourcc(*"VP80")
    writer = cv2.VideoWriter(str(OUTPUT_WEBM), fourcc, FPS, (WIDTH, HEIGHT))
    if not writer.isOpened():
        raise RuntimeError("Failed to open VP80 WebM VideoWriter.")

    cx, cy_cap, cy_rcpt = WIDTH * 0.5, HEIGHT * 0.34, HEIGHT * 0.55

    for f_idx in range(TOTAL_FRAMES):
        t = f_idx / FPS
        frame = base_bg.copy()

        # Subtle center radial pulse using precomputed glow
        pulse = 0.85 + 0.15 * math.sin(t * 2.2)
        frame = np.clip(frame.astype(np.float32) + precomputed_glow * (0.75 * pulse), 0, 255).astype(np.uint8)

        # Floating dust particles
        for px, py, pr, pspd, pphase in particles:
            dy = -t * 22.0 * pspd
            x_cur = int(px + math.sin(t * 1.4 + pphase) * 14)
            y_cur = int((py + dy) % HEIGHT)
            twinkle = 0.4 + 0.6 * (0.5 + 0.5 * math.sin(t * 3.5 + pphase))
            cv2.circle(frame, (x_cur, y_cur), int(pr), (int(255 * twinkle), int(210 * twinkle), int(90 * twinkle)), -1, cv2.LINE_AA)

        # Animation timings
        icon_enter = ease_out_cubic(t / 1.1)
        trail_prog = ease_out_cubic((t - 0.15) / 1.3)
        bob = math.sin(t * 2.4) * 7.0

        # Fade out cleanly at end (3.45s -> 4.0s)
        fade_out = 1.0 - ease_in_out_sine((t - 3.45) / 0.55) if t > 3.45 else 1.0

        # Back half of orbital trails
        phase_top = 0.6 + t * 2.5
        phase_bot = 3.8 + t * 2.3
        draw_orbital_swish(frame, cx + 10, cy_cap + 24 + bob, 190, 56, -12, phase_top, trail_prog, front_only=False)
        draw_orbital_swish(frame, cx, cy_rcpt + 22 + bob * 0.8, 225, 68, -16, phase_bot, trail_prog, front_only=False)

        # Supersampled 2x icon + typography overlay via Pillow RGBA
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)

        cap_y = cy_cap - (1.0 - icon_enter) * 55.0 + bob
        rcpt_y = cy_rcpt + (1.0 - icon_enter) * 65.0 + bob * 0.8
        draw_graduation_cap(odraw, cx, cap_y, scale=1.22 * (0.85 + 0.15 * icon_enter), alpha=icon_enter, tassel_swing=math.sin(t * 3.2))
        draw_receipt_icon(odraw, cx, rcpt_y, scale=1.16 * (0.85 + 0.15 * icon_enter), alpha=icon_enter)

        # Brand title fade-in (1.0s -> 1.9s)
        text_alpha = ease_out_cubic((t - 0.95) / 0.85)
        if text_alpha > 0.01:
            ta = int(text_alpha * 255)
            slide_y = (1.0 - text_alpha) * 22.0
            title_y = int(HEIGHT * 0.74 + slide_y)
            sub_y = int(HEIGHT * 0.825 + slide_y)

            title_txt = "EduPay Billing"
            bbox = odraw.textbbox((0, 0), title_txt, font=font_brand)
            tw = bbox[2] - bbox[0]
            odraw.text(((WIDTH - tw) / 2, title_y), title_txt, font=font_brand, fill=(255, 255, 255, ta))

            sub_txt = "SCHOOL FEES & BILLING MANAGEMENT SYSTEM"
            sbbox = odraw.textbbox((0, 0), sub_txt, font=font_sub)
            sw = sbbox[2] - sbbox[0]
            odraw.text(((WIDTH - sw) / 2, sub_y), sub_txt, font=font_sub, fill=(125, 211, 252, int(ta * 0.92)))

        # Composite RGBA overlay onto BGR frame
        ov_np = np.array(overlay)
        ov_alpha = (ov_np[:, :, 3:4].astype(np.float32)) / 255.0
        ov_bgr = ov_np[:, :, 2::-1].astype(np.float32)
        frame = np.clip(frame.astype(np.float32) * (1.0 - ov_alpha) + ov_bgr * ov_alpha, 0, 255).astype(np.uint8)

        # Front half of orbital trails (passes in front of icons!)
        draw_orbital_swish(frame, cx + 10, cy_cap + 24 + bob, 190, 56, -12, phase_top, trail_prog, front_only=True)
        draw_orbital_swish(frame, cx, cy_rcpt + 22 + bob * 0.8, 225, 68, -16, phase_bot, trail_prog, front_only=True)

        if fade_out < 0.999:
            frame = np.clip(frame.astype(np.float32) * fade_out, 0, 255).astype(np.uint8)

        writer.write(frame)

        # Save poster image at peak hero clarity (~2.4s)
        if f_idx == int(FPS * 2.4):
            cv2.imwrite(str(OUTPUT_POSTER), frame, [cv2.IMWRITE_JPEG_QUALITY, 94])

    writer.release()
    size_mb = OUTPUT_WEBM.stat().st_size / (1024 * 1024)
    print(f"Generated 1080p video: {OUTPUT_WEBM} ({size_mb:.2f} MB) and poster: {OUTPUT_POSTER}")


if __name__ == "__main__":
    main()
