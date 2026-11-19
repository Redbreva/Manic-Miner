"""Generate 3D Phong-shaded, full-height (32x32), photorealistic Collectible Item sprites for C01, C04, C07, C09, C10, C11, C12, C13, C14, C15."""

from __future__ import annotations

import math
import os
import numpy as np
from PIL import Image


def _make_canvas(seed: int = 808) -> tuple[
    int,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    tuple[float, float, float],
    tuple[float, float, float],
    np.ndarray,
]:
    S = 256
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)

    lx, ly, lz = -0.38, -0.46, 0.80
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / ln, ly / ln, lz / ln

    hx, hy, hz = lx, ly, lz + 1.0
    hn = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / hn, hy / hn, hz / hn

    zbuf = np.full((S, S), -1e9, dtype=np.float32)
    rgb = np.zeros((S, S, 3), dtype=np.float32)
    alpha = np.zeros((S, S), dtype=np.float32)

    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, 1.0, (S, S)).astype(np.float32)
    return S, xx, yy, zbuf, rgb, alpha, (lx, ly, lz), (hx, hy, hz), noise


def _shade_and_write(
    my: np.ndarray,
    mx: np.ndarray,
    nx_v: np.ndarray,
    ny_v: np.ndarray,
    nz_v: np.ndarray,
    z_v: np.ndarray,
    edge_dist: np.ndarray,
    zbuf: np.ndarray,
    rgb: np.ndarray,
    alpha: np.ndarray,
    light: tuple[float, float, float],
    half_v: tuple[float, float, float],
    noise: np.ndarray,
    base_col: tuple[float, float, float],
    spec_strength: float = 0.55,
    shininess: float = 32.0,
    tex_amp: float = 0.02,
    bevel_dark: float = 0.52,
) -> None:
    vis = z_v >= zbuf[my, mx]
    if not np.any(vis):
        return
    my, mx = my[vis], mx[vis]
    nx_v, ny_v, nz_v = nx_v[vis], ny_v[vis], nz_v[vis]
    z_v = z_v[vis]
    edge_dist = edge_dist[vis]

    lx, ly, lz = light
    hx, hy, hz = half_v
    ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
    ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)

    spec = (ndoth ** shininess) * spec_strength
    rim = ((1.0 - nz_v) ** 2.4) * 0.20
    bevel = np.clip((0.13 - edge_dist) / 0.13, 0.0, 1.0)

    shade = (0.30 + 0.70 * ndotl + rim + noise[my, mx] * tex_amp) * (1.0 - bevel_dark * bevel)
    spec = spec * (1.0 - bevel)

    for c in range(3):
        rgb[my, mx, c] = np.clip(base_col[c] * shade + 255.0 * spec, 0.0, 255.0)
    zbuf[my, mx] = z_v
    edge_a = np.clip(edge_dist * 24.0, 0.0, 1.0)
    alpha[my, mx] = np.maximum(alpha[my, mx], edge_a)


def _draw_ellipsoid(
    xx: np.ndarray,
    yy: np.ndarray,
    zbuf: np.ndarray,
    rgb: np.ndarray,
    alpha: np.ndarray,
    light: tuple[float, float, float],
    half_v: tuple[float, float, float],
    noise: np.ndarray,
    cx: float,
    cy: float,
    cz: float,
    rx: float,
    ry: float,
    rz: float,
    base_col: tuple[float, float, float],
    spec_strength: float = 0.55,
    shininess: float = 32.0,
    tex_amp: float = 0.02,
    tilt_rad: float = 0.0,
    bevel_dark: float = 0.52,
) -> None:
    dx0 = xx - cx
    dy0 = yy - cy
    if abs(tilt_rad) > 1e-4:
        ca, sa = math.cos(tilt_rad), math.sin(tilt_rad)
        dx = (dx0 * ca + dy0 * sa) / rx
        dy = (-dx0 * sa + dy0 * ca) / ry
    else:
        dx = dx0 / rx
        dy = dy0 / ry
    r2 = dx * dx + dy * dy
    mask = r2 <= 1.0
    if not np.any(mask):
        return
    my, mx = np.where(mask)
    r2_v = r2[my, mx]
    nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
    nx_v, ny_v = dx[my, mx], dy[my, mx]
    if abs(tilt_rad) > 1e-4:
        ca, sa = math.cos(tilt_rad), math.sin(tilt_rad)
        nx_r = nx_v * ca - ny_v * sa
        ny_r = nx_v * sa + ny_v * ca
        nx_v, ny_v = nx_r, ny_r
    z_v = cz + rz * nz_v
    edge_dist = 1.0 - np.sqrt(r2_v)
    _shade_and_write(
        my, mx, nx_v, ny_v, nz_v, z_v, edge_dist,
        zbuf, rgb, alpha, light, half_v, noise,
        base_col, spec_strength, shininess, tex_amp, bevel_dark,
    )


def _draw_capsule(
    xx: np.ndarray,
    yy: np.ndarray,
    zbuf: np.ndarray,
    rgb: np.ndarray,
    alpha: np.ndarray,
    light: tuple[float, float, float],
    half_v: tuple[float, float, float],
    noise: np.ndarray,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    cz: float,
    r0: float,
    r1: float,
    rz: float,
    base_col: tuple[float, float, float],
    spec_strength: float = 0.55,
    shininess: float = 32.0,
    tex_amp: float = 0.02,
    bevel_dark: float = 0.52,
) -> None:
    vx, vy = x1 - x0, y1 - y0
    seg_len2 = max(1e-4, vx * vx + vy * vy)
    t = np.clip(((xx - x0) * vx + (yy - y0) * vy) / seg_len2, 0.0, 1.0)
    px = x0 + t * vx
    py = y0 + t * vy
    rad = r0 + t * (r1 - r0)
    dx = (xx - px) / rad
    dy = (yy - py) / rad
    r2 = dx * dx + dy * dy
    mask = r2 <= 1.0
    if not np.any(mask):
        return
    my, mx = np.where(mask)
    r2_v = r2[my, mx]
    nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
    nx_v, ny_v = dx[my, mx], dy[my, mx]
    z_v = cz + rz * nz_v
    edge_dist = 1.0 - np.sqrt(r2_v)
    _shade_and_write(
        my, mx, nx_v, ny_v, nz_v, z_v, edge_dist,
        zbuf, rgb, alpha, light, half_v, noise,
        base_col, spec_strength, shininess, tex_amp, bevel_dark,
    )


def _finalize_32(rgb: np.ndarray, alpha: np.ndarray, crop_box: tuple[int, int, int, int] = (6, 6, 250, 250)) -> Image.Image:
    S = rgb.shape[0]
    rgba = np.zeros((S, S, 4), dtype=np.uint8)
    rgba[..., 0:3] = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha * 255.0, 0.0, 255.0).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA")
    return img.crop(crop_box).resize((32, 32), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------------------
# 1. C01: Realistic 3D Tennis Racquet (The Cold Room)
# ---------------------------------------------------------------------------
def render_tennis_racquet() -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, light, half_v, noise = _make_canvas(801)
    ang = math.radians(45.0)
    ca, sa = math.cos(ang), math.sin(ang)

    # Oval head centered at (92, 92), tilted 45 deg so head fills top-left (8, 8)
    h_cx, h_cy = 92.0, 92.0
    dx0, dy0 = xx - h_cx, yy - h_cy
    u = dx0 * ca + dy0 * sa     # Along handle axis
    v = -dx0 * sa + dy0 * ca    # Across head width

    rx_head, ry_head = 78.0, 62.0
    r_norm = np.sqrt((u / rx_head) ** 2 + (v / ry_head) ** 2 + 1e-6)

    # 1A. Woven Nylon Tennis Strings inside the oval hoop (r_norm < 0.86)
    inside = r_norm <= 0.87
    # Grid of diagonal strings (spaced every 16px in u and v)
    str_u = np.abs(((u + 120.0) % 15.5) - 7.75)
    str_v = np.abs(((v + 120.0) % 15.5) - 7.75)
    d_str = np.minimum(str_u, str_v) / 3.4
    str_mask = inside & (d_str <= 1.0)
    if np.any(str_mask):
        my, mx = np.where(str_mask)
        ds_v = d_str[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - ds_v * ds_v))
        nx_v = np.zeros_like(nz_v)
        ny_v = -0.25 * (1.0 - nz_v)
        z_v = 4.0 + 4.0 * nz_v
        _shade_and_write(
            my, mx, nx_v, ny_v, nz_v, z_v, 1.0 - ds_v * 0.6,
            zbuf, rgb, alpha, light, half_v, noise,
            (236.0, 244.0, 250.0), 0.55, 28.0, 0.01, bevel_dark=0.25,
        )
        # Classic red stencil "W" / center cross accent on the strings
        stencil = (np.abs(u[my, mx]) < 26.0) & (np.abs(v[my, mx]) < 22.0) & (np.abs(np.abs(u[my, mx]) - np.abs(v[my, mx])) < 9.0)
        if np.any(stencil):
            sm_y, sm_x = my[stencil], mx[stencil]
            rgb[sm_y, sm_x, 0] = 230.0
            rgb[sm_y, sm_x, 1] = 42.0
            rgb[sm_y, sm_x, 2] = 48.0

    # 1B. Open Y-Throat struts connecting head hoop to shaft
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        h_cx + ca * 56.0 - sa * 30.0, h_cy + sa * 56.0 + ca * 30.0,
        h_cx + ca * 102.0, h_cy + sa * 102.0,
        14.0, 8.5, 8.0, 12.0, (195.0, 38.0, 46.0), 0.78, 38.0,
    )
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        h_cx + ca * 56.0 + sa * 30.0, h_cy + sa * 56.0 - ca * 30.0,
        h_cx + ca * 102.0, h_cy + sa * 102.0,
        14.0, 8.5, 8.0, 12.0, (195.0, 38.0, 46.0), 0.78, 38.0,
    )
    # Throat bridge bar
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        h_cx + ca * 64.0 - sa * 24.0, h_cy + sa * 64.0 + ca * 24.0,
        h_cx + ca * 64.0 + sa * 24.0, h_cy + sa * 64.0 - ca * 24.0,
        13.0, 6.5, 6.5, 10.0, (52.0, 60.0, 74.0), 0.70, 32.0,
    )

    # 1C. Elliptical Torus Racquet Frame Hoop (Metallic Crimson & Silver Graphite)
    d_tube = (r_norm - 0.88) / 0.12
    hoop_mask = np.abs(d_tube) <= 1.0
    if np.any(hoop_mask):
        my, mx = np.where(hoop_mask)
        dt_v = d_tube[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - dt_v * dt_v))
        grad_x = (u[my, mx] * ca / (rx_head * rx_head)) - (v[my, mx] * sa / (ry_head * ry_head))
        grad_y = (u[my, mx] * sa / (rx_head * rx_head)) + (v[my, mx] * ca / (ry_head * ry_head))
        gn = np.sqrt(grad_x * grad_x + grad_y * grad_y + 1e-6)
        nx_v = (grad_x / gn) * dt_v
        ny_v = (grad_y / gn) * dt_v
        z_v = 18.0 + 16.0 * nz_v
        # Two-tone pro racquet frame: metallic crimson with silver-white 3 & 9 o'clock accents
        is_silver = np.abs(u[my, mx]) < 24.0
        base_r = np.where(is_silver, 228.0, 215.0)
        base_g = np.where(is_silver, 234.0, 42.0)
        base_b = np.where(is_silver, 244.0, 48.0)
        _shade_and_write(
            my, mx, nx_v, ny_v, nz_v, z_v, 1.0 - np.abs(dt_v),
            zbuf, rgb, alpha, light, half_v, noise,
            (1.0, 1.0, 1.0), 0.85, 42.0, 0.015, bevel_dark=0.55,
        )
        # Apply per-pixel two-tone color
        lx, ly, lz = light
        hx, hy, hz = half_v
        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** 42.0) * 0.85
        bevel = np.clip((0.13 - (1.0 - np.abs(dt_v))) / 0.13, 0.0, 1.0)
        shade = (0.32 + 0.68 * ndotl) * (1.0 - 0.55 * bevel)
        rgb[my, mx, 0] = np.clip(base_r * shade + 255.0 * spec * (1.0 - bevel), 0.0, 255.0)
        rgb[my, mx, 1] = np.clip(base_g * shade + 255.0 * spec * (1.0 - bevel), 0.0, 255.0)
        rgb[my, mx, 2] = np.clip(base_b * shade + 255.0 * spec * (1.0 - bevel), 0.0, 255.0)

    # 1D. Graphite Shaft & Ribbed Tan Leather Grip Handle reaching bottom-right (244, 244)
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        h_cx + ca * 98.0, h_cy + sa * 98.0,
        h_cx + ca * 142.0, h_cy + sa * 142.0,
        16.0, 8.5, 9.5, 13.0, (54.0, 62.0, 76.0), 0.80, 36.0,
    )
    # Wrapped leather grip handle with spiral overgrip ribs
    g_x0, g_y0 = h_cx + ca * 138.0, h_cy + sa * 138.0
    g_x1, g_y1 = h_cx + ca * 204.0, h_cy + sa * 204.0
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        g_x0, g_y0, g_x1, g_y1,
        19.0, 12.0, 14.0, 16.0, (198.0, 132.0, 68.0), 0.45, 22.0, 0.04,
    )
    # Flared butt-cap at the bottom-right tip (244, 244)
    _draw_ellipsoid(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        g_x1 + ca * 4.0, g_y1 + sa * 4.0, 21.0,
        15.5, 11.0, 16.0, (42.0, 48.0, 58.0), 0.70, 32.0, tilt_rad=ang + math.pi / 2.0,
    )
    return _finalize_32(rgb, alpha, (6, 6, 250, 250))


# ---------------------------------------------------------------------------
# 2. C04: Realistic Isometric 3D Cargo Crate / Tech Cube (Eugene's Lair)
# ---------------------------------------------------------------------------
def render_3d_box() -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, light, half_v, noise = _make_canvas(804)
    cx, cy = 128.0, 128.0
    # Isometric hexagon vertices with radius R = 118 (spans y = 10..246, x = 25..231!)
    R = 118.0
    dx = xx - cx
    dy = yy - cy

    # Convert to isometric face coordinates:
    # Center vertex of the 3 visible cube faces is at (cx, cy + 4)
    vy = yy - (cy + 2.0)
    vx = xx - cx

    # Top diamond face: |vx| / (R * cos30) + |vy + R*0.5| / (R * 0.5) <= 1
    w_iso = R * 0.866025
    h_iso = R * 0.50

    # Parametric coordinates for each of the 3 isometric rhombuses:
    # Top face: center (0, -h_iso), u = vx / w_iso + (vy + h_iso) / h_iso, v = -vx / w_iso + (vy + h_iso) / h_iso
    u_top = 0.5 * (vx / w_iso + (vy + h_iso) / h_iso)
    v_top = 0.5 * (-vx / w_iso + (vy + h_iso) / h_iso)
    in_top = (np.abs(u_top) <= 0.5) & (np.abs(v_top) <= 0.5)

    # Left face: spans vx in [-w_iso, 0], vy from vx*(h_iso/w_iso) to vx*(h_iso/w_iso) + R
    u_left = (vx + w_iso) / w_iso  # 0 at left outer edge, 1 at center vertical ridge
    v_left = (vy - vx * (h_iso / w_iso)) / R  # 0 at top-left ridge, 1 at bottom-left edge
    in_left = (u_left >= 0.0) & (u_left <= 1.0) & (v_left >= 0.0) & (v_left <= 1.0) & (~in_top)

    # Right face: spans vx in [0, w_iso], vy from -vx*(h_iso/w_iso) to -vx*(h_iso/w_iso) + R
    u_right = vx / w_iso  # 0 at center vertical ridge, 1 at right outer edge
    v_right = (vy + vx * (h_iso / w_iso)) / R  # 0 at top-right ridge, 1 at bottom-right edge
    in_right = (u_right >= 0.0) & (u_right <= 1.0) & (v_right >= 0.0) & (v_right <= 1.0) & (~in_top) & (~in_left)

    wood_grain = np.sin(xx * 0.45 + yy * 0.25) * 8.0 + noise * 5.0

    def paint_face(
        mask: np.ndarray,
        u_c: np.ndarray,
        v_c: np.ndarray,
        face_shade: float,
        spec_add: float,
    ) -> None:
        if not np.any(mask):
            return
        my, mx = np.where(mask)
        uv_u = u_c[my, mx]
        uv_v = v_c[my, mx]
        # Distance from the 4 edges of the rhombus (0 at edge, 0.5 at center)
        edge_d = np.minimum(np.minimum(uv_u, 1.0 - uv_u), np.minimum(uv_v, 1.0 - uv_v))
        is_frame = edge_d < 0.18
        is_brace = np.abs(uv_u - uv_v) < 0.10
        is_bolt = (
            ((np.abs(uv_u - 0.10) < 0.045) | (np.abs(uv_u - 0.90) < 0.045))
            & ((np.abs(uv_v - 0.10) < 0.045) | (np.abs(uv_v - 0.90) < 0.045))
        )
        # Bevel darkening right at the seam (edge_d < 0.035)
        seam = np.clip((0.04 - edge_d) / 0.04, 0.0, 1.0)
        # Inner recess shadow inside the frame (edge_d around 0.18)
        recess = np.clip(1.0 - np.abs(edge_d - 0.18) / 0.03, 0.0, 1.0) * 0.32

        # Base material colours: warm varnished oak planks + burnished brass/gold edge reinforcement + glowing cyan core
        dist_center = np.sqrt((uv_u - 0.5) ** 2 + (uv_v - 0.5) ** 2)
        is_core = dist_center < 0.15

        r_col = np.where(is_frame | is_brace, 232.0, 178.0 + wood_grain[my, mx])
        g_col = np.where(is_frame | is_brace, 182.0, 112.0 + wood_grain[my, mx] * 0.7)
        b_col = np.where(is_frame | is_brace, 68.0, 52.0 + wood_grain[my, mx] * 0.4)

        # Steel corner rivets
        r_col = np.where(is_bolt, 235.0, r_col)
        g_col = np.where(is_bolt, 242.0, g_col)
        b_col = np.where(is_bolt, 255.0, b_col)

        # Glowing cyan power core medallion in center of each face
        r_col = np.where(is_core, 70.0, r_col)
        g_col = np.where(is_core, 238.0, g_col)
        b_col = np.where(is_core, 255.0, b_col)

        sh = (face_shade - recess) * (1.0 - 0.65 * seam)
        sh = np.where(is_core, 1.15, sh)
        sp = spec_add * np.where(is_frame | is_bolt | is_core, 1.0, 0.25) * (1.0 - seam)

        rgb[my, mx, 0] = np.clip(r_col * sh + 255.0 * sp, 0.0, 255.0)
        rgb[my, mx, 1] = np.clip(g_col * sh + 255.0 * sp, 0.0, 255.0)
        rgb[my, mx, 2] = np.clip(b_col * sh + 255.0 * sp, 0.0, 255.0)
        alpha[my, mx] = np.clip(edge_d * 45.0 + 0.4, 0.0, 1.0)

    paint_face(in_top, u_top + 0.5, v_top + 0.5, face_shade=1.06, spec_add=0.28)
    paint_face(in_left, u_left, v_left, face_shade=0.82, spec_add=0.14)
    paint_face(in_right, u_right, v_right, face_shade=0.56, spec_add=0.06)

    return _finalize_32(rgb, alpha, (8, 8, 248, 248))


# ---------------------------------------------------------------------------
# 3. C07 & C11: Realistic 3D Half-Peeled Ripe Banana (Kong Beast Caverns)
# ---------------------------------------------------------------------------
def render_banana() -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, light, half_v, noise = _make_canvas(807)

    # 1. Exposed Creamy-Ivory Banana Fruit Flesh emerging from the top half of the peel (y = 14..148)
    # Slightly curved inner fruit cylinder with soft transverse fruit ridges & rounded conical tip
    for seg_i in range(18):
        t_f = seg_i / 17.0
        # Curves gently from top tip (108, 20) down into the peel waist (138, 138)
        ang_f = math.radians(-62.0 + t_f * 46.0)
        fx = 42.0 + math.cos(ang_f) * 104.0
        fy = 114.0 + math.sin(ang_f) * 108.0
        # Taper towards the rounded top tip of the exposed banana fruit
        r_f = 13.0 + 18.0 * (math.sin((0.15 + t_f * 0.85) * math.pi * 0.65))
        # Subtle creamy-ivory flesh color with faint warm fruit striation
        flesh_col = (252.0, 244.0, 204.0) if (seg_i & 1) == 0 else (246.0, 236.0, 190.0)
        _draw_ellipsoid(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            fx, fy, 18.0, r_f, r_f * 0.92, 24.0,
            flesh_col, 0.28, 16.0, 0.025, bevel_dark=0.38,
        )

    # 2. Three Curled Golden-Yellow Peel Flaps draping outward and downward around the middle waist!
    # Left curled peel flap (curls out to the left from the waist at (120, 126) -> (28, 148) -> tip (16, 178))
    left_flap_pts = [
        (118.0, 130.0, 68.0, 124.0, 22.0, 19.0, 16.0, (248.0, 208.0, 34.0)),
        (68.0, 124.0, 30.0, 146.0, 24.0, 16.0, 12.5, (254.0, 218.0, 42.0)),
        (30.0, 146.0, 18.0, 178.0, 26.0, 12.5, 6.5, (232.0, 182.0, 26.0)),
    ]
    for x0, y0, x1, y1, cz_p, r0, r1, p_col in left_flap_pts:
        _draw_capsule(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            x0, y0, x1, y1, cz_p, r0, r1, 18.0, p_col, 0.48, 26.0, 0.02, bevel_dark=0.48,
        )
    # Pale creamy inner lining visible along the upper curve of the left peel flap
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        108.0, 122.0, 42.0, 132.0, 34.0, 9.5, 6.5, 10.0, (248.0, 238.0, 188.0), 0.25, 14.0, 0.02, bevel_dark=0.30,
    )

    # Right/Back curled peel flap (curls out to the top-right from the waist at (150, 122) -> (214, 96) -> tip (238, 122))
    right_flap_pts = [
        (146.0, 126.0, 198.0, 98.0, 14.0, 18.0, 15.0, (245.0, 204.0, 32.0)),
        (198.0, 98.0, 232.0, 114.0, 16.0, 15.0, 11.0, (252.0, 214.0, 38.0)),
        (232.0, 114.0, 240.0, 142.0, 18.0, 11.0, 6.0, (224.0, 174.0, 24.0)),
    ]
    for x0, y0, x1, y1, cz_p, r0, r1, p_col in right_flap_pts:
        _draw_capsule(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            x0, y0, x1, y1, cz_p, r0, r1, 16.0, p_col, 0.48, 26.0, 0.02, bevel_dark=0.48,
        )
    # Pale creamy inner lining visible on the right peel flap
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        154.0, 118.0, 204.0, 98.0, 24.0, 8.5, 5.5, 8.0, (248.0, 238.0, 188.0), 0.25, 14.0, 0.02, bevel_dark=0.30,
    )

    # 3. Intact Lower Golden-Yellow Banana Peel Jacket encasing the lower half of the banana (y = 122..246)
    arc_cx, arc_cy = -18.0, 206.0
    dx = xx - arc_cx
    dy = yy - arc_cy
    ang_map = np.arctan2(dy, dx)
    r_map = np.sqrt(dx * dx + dy * dy + 1e-6)

    theta_min = math.radians(-26.0)
    theta_max = math.radians(11.0)
    t_spine = np.clip((ang_map - theta_min) / (theta_max - theta_min), 0.0, 1.0)
    spine_ang = theta_min + t_spine * (theta_max - theta_min)
    R_arc = 182.0
    spine_x = arc_cx + np.cos(spine_ang) * R_arc
    spine_y = arc_cy + np.sin(spine_ang) * R_arc

    # Wide at the open waist (t=0 -> r=38), tapering down to the dark blossom nib at the bottom (t=1 -> r=11)
    profile = np.cos(t_spine * math.pi * 0.46) ** 0.75
    rad_map = 10.5 + 31.0 * profile

    dist_to_spine = np.sqrt((xx - spine_x) ** 2 + (yy - spine_y) ** 2 + 1e-6)
    d_norm = dist_to_spine / rad_map
    mask = d_norm <= 1.0
    if np.any(mask):
        my, mx = np.where(mask)
        dn_v = d_norm[my, mx]
        ts_v = t_spine[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - dn_v * dn_v))
        nx_v = (xx[my, mx] - spine_x[my, mx]) / rad_map[my, mx]
        ny_v = (yy[my, mx] - spine_y[my, mx]) / rad_map[my, mx]

        signed_r = (r_map[my, mx] - R_arc) / rad_map[my, mx]
        ridge = np.sin(signed_r * math.pi * 2.5) * 0.15
        nx_v = np.clip(nx_v + ridge, -1.0, 1.0)

        z_v = 28.0 + 34.0 * nz_v
        edge_dist = 1.0 - dn_v

        r_c = np.full_like(ts_v, 254.0)
        g_c = np.full_like(ts_v, 214.0)
        b_c = np.full_like(ts_v, 34.0)

        # Dark brown blossom tip at the very bottom (t > 0.88)
        dark_t = np.clip((ts_v - 0.88) / 0.11, 0.0, 1.0)
        r_c = r_c * (1.0 - dark_t) + 74.0 * dark_t
        g_c = g_c * (1.0 - dark_t) + 50.0 * dark_t
        b_c = b_c * (1.0 - dark_t) + 26.0 * dark_t

        lx, ly, lz = light
        hx, hy, hz = half_v
        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** 26.0) * 0.52
        rim = ((1.0 - nz_v) ** 2.4) * 0.16
        bevel = np.clip((0.13 - edge_dist) / 0.13, 0.0, 1.0)
        shade = (0.32 + 0.68 * ndotl + rim + noise[my, mx] * 0.018) * (1.0 - 0.52 * bevel)
        spec = spec * (1.0 - bevel)

        rgb[my, mx, 0] = np.clip(r_c * shade + 255.0 * spec, 0.0, 255.0)
        rgb[my, mx, 1] = np.clip(g_c * shade + 255.0 * spec, 0.0, 255.0)
        rgb[my, mx, 2] = np.clip(b_c * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        alpha[my, mx] = np.maximum(alpha[my, mx], np.clip(edge_dist * 24.0, 0.0, 1.0))

    # 4. Front Curled Peel Flap (arches forward and down over the front of the waist so you clearly see all 3 peeled petals!)
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        136.0, 132.0, 124.0, 174.0, 58.0, 18.0, 13.0, 16.0, (255.0, 222.0, 48.0), 0.55, 28.0, 0.02, bevel_dark=0.45,
    )
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        124.0, 174.0, 108.0, 198.0, 62.0, 13.0, 6.5, 14.0, (238.0, 190.0, 28.0), 0.50, 26.0, 0.02, bevel_dark=0.45,
    )

    return _finalize_32(rgb, alpha, (8, 8, 248, 248))


# ---------------------------------------------------------------------------
# 4. C09: Realistic 3D Glossy Red Apple with Stem & Green Leaf (Endorian Forest)
# ---------------------------------------------------------------------------
def render_apple() -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, light, half_v, noise = _make_canvas(809)

    # Sculpted 3D Apple body (cx=128, cy=146): wider at the shoulders with a natural top dimple & tapered base
    cx, cy = 128.0, 146.0
    dx = (xx - cx) / 96.0
    dy0 = (yy - cy) / 92.0
    # Apple contour distortion: indented at top/bottom poles (|dx| small), wider at upper cheeks (dy < 0)
    cheek_widen = 1.0 - 0.10 * dy0
    dx_a = dx / cheek_widen
    dimple = 0.18 * np.exp(-(dx * dx) / 0.14) * np.where(dy0 < 0, 1.0, 0.45)
    dy_a = dy0 + np.where(dy0 < 0, dimple, -dimple * 0.5)

    r2 = dx_a * dx_a + dy_a * dy_a
    mask = r2 <= 1.0
    if np.any(mask):
        my, mx = np.where(mask)
        r2_v = r2[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
        nx_v, ny_v = dx_a[my, mx], dy_a[my, mx]
        # Darken slightly inside the top stem hollow (calyx/stem basin)
        basin = np.exp(-((dx[my, mx]) ** 2) / 0.08 - ((dy0[my, mx] + 0.72) ** 2) / 0.03)
        ny_v = ny_v + basin * 0.55
        n_len = np.sqrt(nx_v * nx_v + ny_v * ny_v + nz_v * nz_v + 1e-6)
        nx_v, ny_v, nz_v = nx_v / n_len, ny_v / n_len, nz_v / n_len

        z_v = 14.0 + 72.0 * nz_v
        edge_dist = 1.0 - np.sqrt(r2_v)

        # Rich Honeycrisp/Red-Delicious colour variation: deep crimson-red with warm golden-red streaks
        streak = (np.sin( np.arctan2(ny_v, nx_v) * 9.0 + noise[my, mx] * 0.6 ) * 0.5 + 0.5) * 0.25
        base_r = 228.0 + streak * 24.0
        base_g = 28.0 + streak * 65.0
        base_b = 34.0 + streak * 12.0

        lx, ly, lz = light
        hx, hy, hz = half_v
        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** 48.0) * 0.85 + (ndoth ** 14.0) * 0.25
        rim = ((1.0 - nz_v) ** 2.5) * 0.22
        bevel = np.clip((0.12 - edge_dist) / 0.12, 0.0, 1.0)
        shade = (0.28 + 0.72 * ndotl + rim) * (1.0 - 0.45 * basin) * (1.0 - 0.55 * bevel)
        spec = spec * (1.0 - basin) * (1.0 - bevel)

        rgb[my, mx, 0] = np.clip(base_r * shade + 255.0 * spec, 0.0, 255.0)
        rgb[my, mx, 1] = np.clip(base_g * shade + 255.0 * spec, 0.0, 255.0)
        rgb[my, mx, 2] = np.clip(base_b * shade + 255.0 * spec, 0.0, 255.0)
        zbuf[my, mx] = z_v
        alpha[my, mx] = np.clip(edge_dist * 24.0, 0.0, 1.0)

    # Curved Woody Stem rising from the top basin (128, 72) up to (142, 12) -> reaches row 0!
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        126.0, 74.0, 140.0, 16.0, 62.0, 8.5, 11.5, 12.0,
        (108.0, 68.0, 36.0), 0.35, 20.0, 0.04,
    )

    # Fresh Emerald-Green Leaf unfurling to the top-left from the stem base
    _draw_ellipsoid(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        88.0, 42.0, 68.0, 44.0, 20.0, 18.0,
        (64.0, 198.0, 58.0), 0.58, 32.0, 0.025, tilt_rad=0.42,
    )
    # Bright leaf central vein highlight
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        124.0, 56.0, 54.0, 28.0, 85.0, 3.8, 2.0, 4.0,
        (165.0, 245.0, 110.0), 0.65, 36.0,
    )
    return _finalize_32(rgb, alpha, (6, 6, 250, 250))


# ---------------------------------------------------------------------------
# 5. C10 & C12: Realistic 3D Glossy Striped Billiard / Beach Sphere (Ball)
# ---------------------------------------------------------------------------
def render_ball(variant: int = 0) -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, light, half_v, noise = _make_canvas(810 + variant)
    cx, cy, R = 128.0, 128.0, 116.0
    dx = (xx - cx) / R
    dy = (yy - cy) / R
    r2 = dx * dx + dy * dy
    mask = r2 <= 1.0
    if np.any(mask):
        my, mx = np.where(mask)
        r2_v = r2[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
        nx_v, ny_v = dx[my, mx], dy[my, mx]
        edge_dist = 1.0 - np.sqrt(r2_v)

        # Rotate 3D normal to define authentic spherical surface seams / panels!
        # Tilt pole towards (0.35, -0.35, 0.87)
        rx_n = nx_v * 0.86 - ny_v * 0.35 + nz_v * 0.36
        ry_n = nx_v * 0.35 + ny_v * 0.93 + nz_v * 0.10
        rz_n = -nx_v * 0.36 - ny_v * 0.10 + nz_v * 0.93

        if variant == 0:
            # C10: Vibrant 6-panel Beach / Arcade Ball (Red, Gold, Cyan, Magenta, Lime, White panels + white polar cap)
            phi = np.arctan2(ry_n, rx_n)  # -pi..pi
            sector = np.floor((phi + math.pi) / (math.pi / 3.0)).astype(np.int32) % 6
            palette = np.array([
                [242.0, 48.0, 62.0],    # Crimson Red
                [252.0, 208.0, 42.0],   # Sunny Gold
                [38.0, 188.0, 248.0],   # Sky Cyan
                [245.0, 248.0, 255.0],  # Ivory White
                [225.0, 56.0, 208.0],   # Vivid Magenta
                [68.0, 218.0, 84.0],    # Emerald Lime
            ], dtype=np.float32)
            cols = palette[sector]
            # White polar circle cap where rz_n > 0.82
            polar = rz_n > 0.82
            cols[polar] = [248.0, 250.0, 255.0]
            # Subtle panel seam groove
            seam_ang = np.abs(((phi + math.pi) % (math.pi / 3.0)) - (math.pi / 6.0))
            seam = np.clip((0.045 - (math.pi / 6.0 - seam_ang)) / 0.045, 0.0, 1.0) * (rz_n <= 0.82)
        else:
            # C12: High-Gloss Striped Pool / Energy Sphere (Deep Royal Blue & Gold Equatorial Band + White Number Circle)
            band = np.abs(ry_n) < 0.44
            spot = (rx_n * rx_n + ry_n * ry_n) < 0.16
            cols = np.zeros((len(my), 3), dtype=np.float32)
            cols[:] = [240.0, 244.0, 252.0]  # Ivory upper/lower caps
            cols[band] = [248.0, 178.0, 32.0]  # Golden-orange equatorial stripe
            # Deep cobalt-blue inner stripe
            inner_band = np.abs(ry_n) < 0.32
            cols[inner_band] = [28.0, 96.0, 228.0]
            cols[spot & (nz_v > 0)] = [250.0, 252.0, 255.0]
            seam = np.clip((0.03 - np.abs(np.abs(ry_n) - 0.44)) / 0.03, 0.0, 1.0)

        lx, ly, lz = light
        hx, hy, hz = half_v
        ndotl = np.maximum(0.0, nx_v * lx + ny_v * ly + nz_v * lz)
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        spec = (ndoth ** 52.0) * 0.92 + (ndoth ** 16.0) * 0.22
        rim = ((1.0 - nz_v) ** 2.6) * 0.24
        bevel = np.clip((0.12 - edge_dist) / 0.12, 0.0, 1.0)
        shade = (0.30 + 0.70 * ndotl + rim) * (1.0 - 0.35 * seam) * (1.0 - 0.55 * bevel)
        spec = spec * (1.0 - bevel)

        for c in range(3):
            rgb[my, mx, c] = np.clip(cols[:, c] * shade + 255.0 * spec, 0.0, 255.0)
        alpha[my, mx] = np.clip(edge_dist * 24.0, 0.0, 1.0)

    return _finalize_32(rgb, alpha, (8, 8, 248, 248))


# ---------------------------------------------------------------------------
# 6. C13: "No Idea #1" -> Glowing Sci-Fi Plasma Power Core / Reactor Cell (Skylab Landing Bay)
# ---------------------------------------------------------------------------
def render_plasma_core() -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, light, half_v, noise = _make_canvas(813)
    cx, cy = 128.0, 128.0

    # 1. Rear containment fins / coils
    for fin_y in (68.0, 128.0, 188.0):
        _draw_ellipsoid(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            cx, fin_y, 8.0, 96.0, 16.0, 24.0,
            (168.0, 184.0, 208.0), 0.85, 42.0,
        )

    # 2. Translucent / Glowing Cyan-Blue Plasma Chamber (x=54..202, y=42..214)
    dx = (xx - cx) / 72.0
    dy = (yy - cy) / 86.0
    r2 = dx * dx + (dy ** 4)  # Cylindrical capsule profile
    mask = r2 <= 1.0
    if np.any(mask):
        my, mx = np.where(mask)
        r2_v = r2[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - dx[my, mx] ** 2))
        nx_v = dx[my, mx]
        ny_v = dy[my, mx] * 0.35
        z_v = 24.0 + 48.0 * nz_v
        edge_dist = 1.0 - np.sqrt(r2_v)

        # Internal swirling plasma core (white-hot center -> electric cyan -> deep azure)
        core_d = np.sqrt((dx[my, mx] * 1.15) ** 2 + (dy[my, mx] * 0.9) ** 2)
        plasma_wave = np.sin(dy[my, mx] * 10.0 + np.cos(dx[my, mx] * 6.0)) * 0.12
        glow = np.clip(1.15 - core_d + plasma_wave, 0.0, 1.0)

        lx, ly, lz = light
        hx, hy, hz = half_v
        ndoth = np.maximum(0.0, nx_v * hx + ny_v * hy + nz_v * hz)
        glass_spec = (ndoth ** 56.0) * 0.95
        fresnel = ((1.0 - nz_v) ** 2.2) * 0.55
        bevel = np.clip((0.12 - edge_dist) / 0.12, 0.0, 1.0)

        r_p = (30.0 + 225.0 * (glow ** 2.4) + 120.0 * fresnel) * (1.0 - 0.5 * bevel) + 255.0 * glass_spec
        g_p = (165.0 + 90.0 * glow + 180.0 * fresnel) * (1.0 - 0.5 * bevel) + 255.0 * glass_spec
        b_p = (245.0 + 10.0 * glow + 200.0 * fresnel) * (1.0 - 0.5 * bevel) + 255.0 * glass_spec

        rgb[my, mx, 0] = np.clip(r_p, 0.0, 255.0)
        rgb[my, mx, 1] = np.clip(g_p, 0.0, 255.0)
        rgb[my, mx, 2] = np.clip(b_p, 0.0, 255.0)
        zbuf[my, mx] = z_v
        alpha[my, mx] = np.clip(edge_dist * 24.0, 0.0, 1.0)

    # 3. Heavy Gold & Titanium Top and Bottom Containment Caps (reaching y=10 and y=246!)
    for cap_y, dom_y in ((32.0, 18.0), (224.0, 238.0)):
        _draw_ellipsoid(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            cx, cap_y, 38.0, 78.0, 16.0, 36.0,
            (238.0, 188.0, 52.0), 0.92, 46.0,
        )
        _draw_ellipsoid(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            cx, dom_y, 34.0, 48.0, 11.0, 28.0,
            (182.0, 198.0, 218.0), 0.90, 48.0,
        )

    return _finalize_32(rgb, alpha, (8, 8, 248, 248))


# ---------------------------------------------------------------------------
# 7. C14: Realistic 3D Bulging Burlap Money Bag with Gold Coins & "$" (The Bank)
# ---------------------------------------------------------------------------
def render_money_bag() -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, light, half_v, noise = _make_canvas(814)
    cx = 128.0

    # Woven burlap sack texture
    burlap_tex = (
        np.sin(xx * 1.35) * 0.45
        + np.sin(yy * 1.35) * 0.45
        + noise * 0.40
    )

    # 1. Ruffled Top Crown / Tied Neck of the Sack (y = 12..68) + Gleaming Gold Coins peeking out!
    for frill_x, frill_y, frill_rx, tilt in (
        (100.0, 34.0, 26.0, -0.35),
        (156.0, 34.0, 26.0, 0.35),
        (128.0, 28.0, 30.0, 0.0),
    ):
        _draw_ellipsoid(
            xx, yy, zbuf, rgb, alpha, light, half_v, burlap_tex,
            frill_x, frill_y, 16.0, frill_rx, 20.0, 22.0,
            (196.0, 152.0, 92.0), 0.22, 14.0, 0.055, tilt_rad=tilt,
        )

    # Gleaming Gold Coins spilling out of the top opening of the sack (y = 18..42)
    for coin_x, coin_y, coin_z in ((112.0, 24.0, 28.0), (144.0, 26.0, 26.0), (128.0, 20.0, 32.0)):
        _draw_ellipsoid(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            coin_x, coin_y, coin_z, 16.0, 10.0, 12.0,
            (255.0, 210.0, 48.0), 0.95, 52.0, 0.01,
        )

    # 2. Plump, Heavy Pear-Shaped Burlap Sack Body (y = 58..246, x = 26..230)
    b_cy = 158.0
    dy = (yy - b_cy) / 88.0
    # Pear-shaped width profile: narrow at neck (dy = -1 -> w=38), wide & heavy at bottom belly (dy = +0.35 -> w=102)
    w_profile = 68.0 + 36.0 * np.sin((dy + 0.55) * 1.35)
    dx = (xx - cx) / np.maximum(24.0, w_profile)
    # Flatten bottom slightly so the heavy sack sits solidly on row 31
    dy_mod = np.where(dy > 0.5, dy + (dy - 0.5) * 0.35, dy)
    r2 = dx * dx + dy_mod * dy_mod
    mask = (r2 <= 1.0) & (yy >= 56.0)
    if np.any(mask):
        my, mx = np.where(mask)
        r2_v = r2[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - r2_v))
        nx_v, ny_v = dx[my, mx], dy_mod[my, mx]
        # Gather-folds radiating down from the tied rope neck (128, 64)
        ang_neck = np.arctan2(yy[my, mx] - 64.0, xx[my, mx] - cx)
        fold = np.sin(ang_neck * 12.0) * np.exp(-((yy[my, mx] - 74.0) / 48.0) ** 2) * 0.22
        nx_v = np.clip(nx_v + fold, -1.0, 1.0)

        z_v = 20.0 + 68.0 * nz_v
        edge_dist = 1.0 - np.sqrt(r2_v)
        _shade_and_write(
            my, mx, nx_v, ny_v, nz_v, z_v, edge_dist,
            zbuf, rgb, alpha, light, half_v, burlap_tex,
            (204.0, 158.0, 96.0), 0.24, 14.0, 0.06, bevel_dark=0.55,
        )

    # 3. Crimson & Gold Drawstring Cord tied tightly around the neck (y = 60..70)
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        92.0, 64.0, 164.0, 64.0, 64.0, 9.5, 9.5, 16.0,
        (215.0, 38.0, 46.0), 0.55, 28.0, 0.03,
    )
    # Hanging rope tassel ends
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        148.0, 66.0, 174.0, 96.0, 72.0, 6.5, 5.0, 10.0,
        (238.0, 188.0, 52.0), 0.65, 32.0,
    )

    # 4. Embossed Metallic Gold "$" Emblem on the front of the Money Bag
    # Vertical bar of "$"
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        cx, 104.0, cx, 214.0, 92.0, 6.5, 6.5, 8.0,
        (252.0, 204.0, 42.0), 0.90, 44.0,
    )
    # S-curves of "$" constructed from sculpted gold capsules
    s_pts = [
        (152.0, 124.0, 128.0, 114.0),
        (128.0, 114.0, 102.0, 126.0),
        (102.0, 126.0, 104.0, 148.0),
        (104.0, 148.0, 152.0, 166.0),
        (152.0, 166.0, 154.0, 190.0),
        (154.0, 190.0, 128.0, 202.0),
        (128.0, 202.0, 102.0, 190.0),
    ]
    for x0, y0, x1, y1 in s_pts:
        _draw_capsule(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            x0, y0, x1, y1, 94.0, 8.5, 8.5, 10.0,
            (255.0, 212.0, 48.0), 0.92, 46.0,
        )

    return _finalize_32(rgb, alpha, (8, 8, 248, 248))


# ---------------------------------------------------------------------------
# 8. C15: "No Idea #2" -> Royal Crowned Goblet / Golden Chalice with Ruby & Emerald Gems (The Sixteenth Cavern)
# ---------------------------------------------------------------------------
def render_royal_chalice() -> Image.Image:
    S, xx, yy, zbuf, rgb, alpha, light, half_v, noise = _make_canvas(815)
    cx = 128.0
    gold_hi = (252.0, 206.0, 54.0)
    gold_mid = (228.0, 174.0, 42.0)

    # 1. Ornate Splayed Pedestal Base at the bottom (y = 210..246)
    _draw_ellipsoid(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        cx, 234.0, 24.0, 82.0, 13.0, 32.0, gold_hi, 0.95, 48.0,
    )
    _draw_ellipsoid(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        cx, 220.0, 22.0, 56.0, 12.0, 26.0, gold_mid, 0.90, 44.0,
    )

    # 2. Turned Baluster Stem & Knop (y = 140..220)
    _draw_capsule(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        cx, 136.0, cx, 222.0, 20.0, 16.0, 22.0, 24.0, gold_mid, 0.92, 46.0,
    )
    # Central decorative knop ring on stem with a cabochon Emerald gem
    _draw_ellipsoid(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        cx, 178.0, 28.0, 34.0, 14.0, 28.0, gold_hi, 0.95, 50.0,
    )
    _draw_ellipsoid(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        cx, 178.0, 56.0, 11.0, 9.0, 10.0, (28.0, 225.0, 92.0), 1.0, 64.0,
    )

    # 3.Twin Ornate Scroll Handles on left and right of the goblet bowl
    for sign in (-1.0, 1.0):
        _draw_capsule(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            cx + sign * 68.0, 44.0, cx + sign * 104.0, 78.0, 14.0, 9.0, 8.5, 14.0, gold_hi, 0.92, 44.0,
        )
        _draw_capsule(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            cx + sign * 104.0, 78.0, cx + sign * 52.0, 132.0, 14.0, 8.5, 8.0, 14.0, gold_mid, 0.90, 42.0,
        )

    # 4. Deep Sculpted Golden Goblet Bowl (y = 26..148)
    dx = (xx - cx) / 78.0
    dy = (yy - 72.0) / 74.0
    # Bell-shaped chalice cup profile
    bowl_w = np.clip(1.0 - 0.32 * np.maximum(0.0, dy), 0.35, 1.1)
    dx_b = dx / bowl_w
    r2 = dx_b * dx_b + dy * dy
    mask = (r2 <= 1.0) & (yy >= 28.0)
    if np.any(mask):
        my, mx = np.where(mask)
        r2_v = r2[my, mx]
        nz_v = np.sqrt(np.maximum(0.0, 1.0 - dx_b[my, mx] ** 2))
        nx_v = dx_b[my, mx]
        ny_v = dy[my, mx] * 0.55
        # Vertical gadrooned fluting ribs along the lower half of the golden cup
        flute = np.sin(dx_b[my, mx] * math.pi * 5.0) * np.clip((dy[my, mx] - 0.05) * 2.5, 0.0, 1.0) * 0.18
        nx_v = np.clip(nx_v + flute, -1.0, 1.0)

        z_v = 26.0 + 54.0 * nz_v
        edge_dist = 1.0 - np.sqrt(r2_v)
        _shade_and_write(
            my, mx, nx_v, ny_v, nz_v, z_v, edge_dist,
            zbuf, rgb, alpha, light, half_v, noise,
            gold_hi, 0.96, 50.0, 0.015, bevel_dark=0.55,
        )

    # 5. Thick Moulded Lip Rim & Glowing Ruby Wine Interior at top of Chalice (y = 12..36)
    _draw_ellipsoid(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        cx, 26.0, 32.0, 82.0, 14.0, 34.0, gold_hi, 0.98, 54.0,
    )
    _draw_ellipsoid(
        xx, yy, zbuf, rgb, alpha, light, half_v, noise,
        cx, 25.0, 64.0, 66.0, 8.0, 8.0, (185.0, 18.0, 48.0), 0.90, 58.0,
    )

    # 6. Three Royal Jewelled Settings across the upper chest of the Goblet Bowl
    for gem_x, gem_y, gem_r, gem_col in (
        (cx - 42.0, 68.0, 11.0, (36.0, 165.0, 255.0)),   # Sapphire left
        (cx, 68.0, 15.0, (242.0, 24.0, 68.0)),            # Large Crimson Ruby center
        (cx + 42.0, 68.0, 11.0, (36.0, 165.0, 255.0)),   # Sapphire right
    ):
        _draw_ellipsoid(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            gem_x, gem_y, 78.0, gem_r + 3.5, gem_r + 3.5, 8.0, gold_hi, 0.95, 48.0,
        )
        _draw_ellipsoid(
            xx, yy, zbuf, rgb, alpha, light, half_v, noise,
            gem_x, gem_y, 84.0, gem_r, gem_r, 10.0, gem_col, 1.0, 64.0,
        )

    return _finalize_32(rgb, alpha, (8, 8, 248, 248))


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.dirname(here) if os.path.basename(here) == "Generate" else here
    hi_dir = os.path.join(base_dir, "assets", "sprites_hires")
    preview_dir = os.path.join(base_dir, "Preview")
    os.makedirs(hi_dir, exist_ok=True)
    os.makedirs(preview_dir, exist_ok=True)

    racquet = render_tennis_racquet()
    box_3d = render_3d_box()
    banana = render_banana()
    apple = render_apple()
    ball_c10 = render_ball(variant=0)
    ball_c12 = render_ball(variant=1)
    plasma_c13 = render_plasma_core()
    money_bag = render_money_bag()
    chalice_c15 = render_royal_chalice()

    targets: list[tuple[int, str, Image.Image]] = [
        (1, "Tennis Racquet", racquet),
        (4, "3D Cargo Box", box_3d),
        (7, "Ripe Banana", banana),
        (9, "Red Apple", apple),
        (10, "6-Panel Arcade Ball", ball_c10),
        (11, "Ripe Banana", banana),
        (12, "Striped Pool Sphere", ball_c12),
        (13, "Sci-Fi Plasma Core", plasma_c13),
        (14, "Bag of Money", money_bag),
        (15, "Royal Jeweled Chalice", chalice_c15),
    ]

    for c_idx, label, img in targets:
        out_path = os.path.join(hi_dir, f"C{c_idx:02d}-ITEM.png")
        img.save(out_path)
        print(f"Saved C{c_idx:02d}-ITEM.png [{label:22s}] (size={img.size}, bbox={img.getbbox()})")

    # Build a 4x magnified preview strip of all 10 newly generated items
    strip = Image.new("RGBA", (len(targets) * 112, 128), (18, 22, 36, 255))
    for i, (_c_idx, _label, img) in enumerate(targets):
        up = img.resize((96, 96), Image.Resampling.NEAREST)
        strip.paste(up, (i * 112 + 8, 16), up)
    preview_path = os.path.join(preview_dir, "items_preview.png")
    strip.save(preview_path)
    print(f"Saved items preview strip: {preview_path}")


if __name__ == "__main__":
    main()
