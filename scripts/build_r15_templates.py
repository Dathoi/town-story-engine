"""Build sculpted 15-part R15 anime body templates (male, female, child) and turnarounds/lineup.

Generates from one parameterized Blender builder while sharing exact 15 R15 part names,
parents, centers, and joint pivots from assets/templates/r15_base/avatar.json:
  - assets/templates/r15_anime/        (male,   height=1.00) + r15_anime_turnaround.png
  - assets/templates/r15_anime_female/ (female, height=0.95) + r15_anime_female_turnaround.png
  - assets/templates/r15_anime_child/  (child,  height=0.78) + r15_anime_child_turnaround.png
  - r15_trio_lineup.png                (Male, Female, Child side by side at 1.00 / 0.95 / 0.78 scale)

Run via headless Blender 4.2+:
  ~/.local/blender/blender -b --factory-startup -P scripts/build_r15_templates.py
"""
import copy
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_SCRIPTS = os.path.join(ROOT, ".gemini", "skills", "roblox-anime-character", "scripts")
sys.path.insert(0, SKILL_SCRIPTS)

import bpy
import bmesh
import numpy as np
from mathutils import Vector

import common
import kit
import body as base_body
import views as skill_views

BASE_AVATAR = os.path.join(ROOT, "assets", "templates", "r15_base", "avatar.json")
GREY = (178, 178, 178)
GROUND = (236, 236, 236)

SPECS = {
    "male": {
        "name": "r15_anime",
        "dir": os.path.join(ROOT, "assets", "templates", "r15_anime"),
        "turnaround": os.path.join(ROOT, "r15_anime_turnaround.png"),
        "height": 1.0,
        "body_kind": "muscular",
        "sharp": 58,
        "head_scale": (1.0, 1.0, 1.0),
        "chin_soft": 0.0,
        # UpperTorso (z, rx, ry, power)
        "ut_waist_rx": 0.72, "ut_waist_ry": 0.39,
        "ut_mid_rx": 0.80,   "ut_mid_ry": 0.43,
        "ut_rib_rx": 0.89,   "ut_rib_ry": 0.45,
        "ut_chest_rx": 0.99, "ut_chest_ry": 0.46,
        "ut_sh_rx": 0.98,    "ut_sh_ry": 0.45,
        "ut_trap_rx": 0.85,  "ut_neck_rx": 0.42, "ut_neck_ry": 0.34,
        # Torso sculpting
        "pec": 0.095, "abs": 0.048, "bust": 0.0, "back_relief": 0.052,
        # LowerTorso
        "lt_hip_rx": 0.86, "lt_hip_ry": 0.43,
        "lt_waist_rx": 0.74, "lt_waist_ry": 0.40,
        "lt_bot_z": -0.97, "lt_glute": 0.040, "lt_v": 0.026,
        # Arm X placement (right side negative X) & slim radii
        "arm_cx": -1.31, "sh_cap_in": -0.93,
        "ua_rx": 0.34, "ua_ry": 0.35, "delt_rx": 0.35, "delt_ry": 0.35, "arm_muscle": 0.028,
        "la_peak_rx": 0.32, "la_peak_ry": 0.31, "wrist_rx": 0.23, "wrist_ry": 0.22,
        "hand_palm_rx": 0.26, "hand_palm_ry": 0.22, "hand_tip_rx": 0.19, "hand_tip_ry": 0.14,
        # Legs & feet (slightly sleeker/longer look via higher hip contour & slim calves)
        "leg_cx": -0.50,
        "ul_top_z": -0.91, "ul_hip_rx": 0.38, "ul_mid_rx": 0.38, "knee_rx": 0.32, "leg_muscle": 0.028,
        "ll_calf_rx": 0.34, "ll_calf_ry": 0.35, "ll_calf_back": 0.046, "ankle_rx": 0.25,
        "foot_rx": 0.30, "foot_ry": 0.42, "foot_toe": 0.09,
    },
    "female": {
        "name": "r15_anime_female",
        "dir": os.path.join(ROOT, "assets", "templates", "r15_anime_female"),
        "turnaround": os.path.join(ROOT, "r15_anime_female_turnaround.png"),
        "height": 0.95,
        "body_kind": "muscular",
        "sharp": 68,
        "head_scale": (0.98, 0.97, 0.98),
        "chin_soft": 0.04,
        # UpperTorso: narrower sloped shoulders, slim waist, clean stylized anime bust
        "ut_waist_rx": 0.61, "ut_waist_ry": 0.35,
        "ut_mid_rx": 0.68,   "ut_mid_ry": 0.37,
        "ut_rib_rx": 0.77,   "ut_rib_ry": 0.39,
        "ut_chest_rx": 0.85, "ut_chest_ry": 0.41,
        "ut_sh_rx": 0.82,    "ut_sh_ry": 0.39,
        "ut_trap_rx": 0.64,  "ut_neck_rx": 0.37, "ut_neck_ry": 0.31,
        "pec": 0.0, "abs": 0.0, "bust": 0.135, "back_relief": 0.024,
        # LowerTorso: slim waist flowing smoothly into gentle feminine hip curve
        "lt_hip_rx": 0.83, "lt_hip_ry": 0.42,
        "lt_waist_rx": 0.63, "lt_waist_ry": 0.36,
        "lt_bot_z": -0.97, "lt_glute": 0.052, "lt_v": 0.0,
        # Sleeker arms tucked seamlessly into narrower 0.82 torso
        "arm_cx": -1.10, "sh_cap_in": -0.78,
        "ua_rx": 0.27, "ua_ry": 0.28, "delt_rx": 0.28, "delt_ry": 0.28, "arm_muscle": 0.010,
        "la_peak_rx": 0.26, "la_peak_ry": 0.25, "wrist_rx": 0.19, "wrist_ry": 0.18,
        "hand_palm_rx": 0.22, "hand_palm_ry": 0.18, "hand_tip_rx": 0.16, "hand_tip_ry": 0.12,
        # Sleeker sculpted legs & neat feet
        "leg_cx": -0.48,
        "ul_top_z": -0.91, "ul_hip_rx": 0.39, "ul_mid_rx": 0.37, "knee_rx": 0.29, "leg_muscle": 0.016,
        "ll_calf_rx": 0.31, "ll_calf_ry": 0.31, "ll_calf_back": 0.036, "ankle_rx": 0.22,
        "foot_rx": 0.27, "foot_ry": 0.39, "foot_toe": 0.08,
    },
    "child": {
        "name": "r15_anime_child",
        "dir": os.path.join(ROOT, "assets", "templates", "r15_anime_child"),
        "turnaround": os.path.join(ROOT, "r15_anime_child_turnaround.png"),
        "height": 0.78,
        "body_kind": "blocky",
        "sharp": 66,
        "head_scale": (1.12, 1.08, 1.10),
        "chin_soft": 0.02,
        # Soft straighter kid torso with zero chest/ab sculpting
        "ut_waist_rx": 0.72, "ut_waist_ry": 0.40,
        "ut_mid_rx": 0.75,   "ut_mid_ry": 0.41,
        "ut_rib_rx": 0.78,   "ut_rib_ry": 0.42,
        "ut_chest_rx": 0.80, "ut_chest_ry": 0.42,
        "ut_sh_rx": 0.78,    "ut_sh_ry": 0.41,
        "ut_trap_rx": 0.66,  "ut_neck_rx": 0.40, "ut_neck_ry": 0.34,
        "pec": 0.0, "abs": 0.0, "bust": 0.0, "back_relief": 0.0,
        # Smooth soft kid hips
        "lt_hip_rx": 0.77, "lt_hip_ry": 0.42,
        "lt_waist_rx": 0.73, "lt_waist_ry": 0.40,
        "lt_bot_z": -0.99, "lt_glute": 0.015, "lt_v": 0.0,
        # Soft smooth rounded kid limbs tucked neatly into 0.78 torso
        "arm_cx": -1.10, "sh_cap_in": -0.74,
        "ua_rx": 0.31, "ua_ry": 0.31, "delt_rx": 0.32, "delt_ry": 0.31, "arm_muscle": 0.0,
        "la_peak_rx": 0.29, "la_peak_ry": 0.29, "wrist_rx": 0.24, "wrist_ry": 0.23,
        "hand_palm_rx": 0.26, "hand_palm_ry": 0.22, "hand_tip_rx": 0.21, "hand_tip_ry": 0.16,
        # Soft smooth kid legs & compact feet
        "leg_cx": -0.49,
        "ul_top_z": -0.95, "ul_hip_rx": 0.36, "ul_mid_rx": 0.35, "knee_rx": 0.31, "leg_muscle": 0.0,
        "ll_calf_rx": 0.31, "ll_calf_ry": 0.31, "ll_calf_back": 0.012, "ankle_rx": 0.26,
        "foot_rx": 0.31, "foot_ry": 0.40, "foot_toe": 0.06,
    },
}


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def gauss(x, mu, sigma):
    return np.exp(-0.5 * ((x - mu) / sigma) ** 2)


def superellipse_ring(cx, cy, z, rx, ry, power=2.8, n=28, start_angle=math.pi / 2, deform_fn=None):
    th = start_angle + np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
    c = np.cos(th)
    s = np.sin(th)
    ux = np.sign(c) * (np.abs(c) ** (2.0 / power))
    uy = np.sign(s) * (np.abs(s) ** (2.0 / power))
    x = cx + rx * ux
    y = cy + ry * uy
    zz = np.full(n, float(z))
    if deform_fn is not None:
        x, y, zz = deform_fn(x, y, zz, ux, uy, th)
    return np.stack([x, y, zz], axis=1)


def loft_rings(rings, name="side", cap_top=True, cap_bot=True, top_dome=0.0, bot_dome=0.0,
               top_joint=0, bot_joint=0):
    R = np.stack(rings, axis=0)
    n_rows = len(R)
    if top_joint > 0 and bot_joint > 0:
        b0 = bot_joint + 1
        t0 = n_rows - top_joint - 1
        parts = [
            kit.strip(R[:b0], True, "joint"),
            kit.strip(R[b0 - 1:t0 + 1], True, name),
            kit.strip(R[t0:], True, "joint"),
        ]
    elif top_joint > 0:
        t0 = n_rows - top_joint - 1
        parts = [kit.strip(R[:t0 + 1], True, name), kit.strip(R[t0:], True, "joint")]
    elif bot_joint > 0:
        b0 = bot_joint + 1
        parts = [kit.strip(R[:b0], True, "joint"), kit.strip(R[b0 - 1:], True, name)]
    else:
        parts = [kit.strip(R, True, name)]
    s = parts[0]
    for p in parts[1:]:
        s = s + p
    if cap_top:
        s = s + kit.cap(R[-1], 1, "end" if top_joint else "top", dome=top_dome)
    if cap_bot:
        s = s + kit.cap(R[0], -1, "end" if bot_joint else "under", dome=bot_dome)
    return kit.tidy(s)


def make_head(sp):
    """Smooth Roblox anime head preserving front face UV patch; scales cleanly around Neck (0, 0, 1.049)."""
    h = base_body.head()
    sx, sy, sz = sp["head_scale"]
    chin_soft = sp["chin_soft"]
    if (sx, sy, sz) == (1.0, 1.0, 1.0) and chin_soft == 0.0:
        return h

    def xform(V):
        # Soft jawline taper on lower half if requested (keeps front eyes plane clean)
        if chin_soft > 0.0:
            t = smoothstep(1.38, 0.94, V[:, 2])
            V[:, 0] *= (1.0 - chin_soft * t)
            V[:, 1] *= (1.0 - 0.5 * chin_soft * t)
        # Scale around Neck joint (0, 0, 1.049) so Head stays seated cleanly on UpperTorso
        V[:, 0] *= sx
        V[:, 1] *= sy
        V[:, 2] = 1.049 + (V[:, 2] - 1.049) * sz
        return V

    return h.moved(xform)


def make_upper_torso(sp):
    profile = [
        (-0.72, sp["ut_waist_rx"] * 0.72, sp["ut_waist_ry"] * 0.72, 2.3),
        (-0.67, sp["ut_waist_rx"] * 0.91, sp["ut_waist_ry"] * 0.90, 2.5),
        (-0.60, sp["ut_waist_rx"],        sp["ut_waist_ry"],        2.7),
        (-0.44, sp["ut_waist_rx"] * 1.03, sp["ut_waist_ry"] * 1.02, 2.8),
        (-0.22, sp["ut_mid_rx"],          sp["ut_mid_ry"],          2.8),
        (0.00,  sp["ut_rib_rx"],          sp["ut_rib_ry"],          2.9),
        (0.20,  sp["ut_rib_rx"] * 1.05,   sp["ut_rib_ry"] * 1.03,   2.9),
        (0.40,  sp["ut_chest_rx"] * 0.97, sp["ut_chest_ry"],        2.9),
        (0.60,  sp["ut_chest_rx"],        sp["ut_chest_ry"],        2.9),
        (0.79,  sp["ut_sh_rx"],           sp["ut_sh_ry"],           2.8),
        (0.92,  sp["ut_trap_rx"],         sp["ut_sh_ry"] * 0.92,    2.6),
        (1.01,  sp["ut_trap_rx"] * 0.78,  sp["ut_neck_ry"] * 1.08,  2.4),
        (1.055, sp["ut_neck_rx"],         sp["ut_neck_ry"],         2.2),
        (1.11,  sp["ut_neck_rx"] * 0.78,  sp["ut_neck_ry"] * 0.85,  2.0),
    ]

    pec_amp = sp["pec"]
    abs_amp = sp["abs"]
    bust_amp = sp["bust"]
    back_amp = sp["back_relief"]
    sh_rx = sp["ut_sh_rx"]

    def deform(x, y, z, ux, uy, th):
        zval = float(z[0])
        if zval < -0.60 or zval > 1.03:
            return x, y, z
        front = np.clip(-uy, 0.0, 1.0)
        back = np.clip(uy, 0.0, 1.0)
        ax = np.abs(x)
        dy = np.zeros_like(y)
        dx = np.zeros_like(x)

        # Male sculpted pecs & 6-pack abs
        if pec_amp > 0.0:
            pec_z = smoothstep(0.16, 0.28, zval) * (1.0 - smoothstep(0.70, 0.88, zval))
            pec_x = smoothstep(0.03, 0.16, ax) * (1.0 - smoothstep(sh_rx * 0.80, sh_rx * 0.99, ax))
            cleft = gauss(x, 0.0, 0.065)
            under_pec = gauss(zval, 0.20, 0.034) * smoothstep(0.08, 0.22, ax) * (1.0 - smoothstep(sh_rx * 0.76, sh_rx * 0.94, ax))
            pec_relief = front * pec_z * pec_x * pec_amp - front * pec_z * cleft * (0.36 * pec_amp) - front * under_pec * (0.24 * pec_amp)
            clav_z = gauss(zval, 0.86, 0.045)
            clav_x = smoothstep(0.14, 0.30, ax) * (1.0 - smoothstep(sh_rx * 0.75, sh_rx * 0.94, ax))
            stern_dip = front * gauss(zval, 0.91, 0.055) * gauss(x, 0.0, 0.13) * 0.028
            dy += -pec_relief - front * clav_z * clav_x * 0.020 + stern_dip

        if abs_amp > 0.0:
            # 4 upper/mid ab blocks on UpperTorso (continuing seamlessly onto LowerTorso)
            ab_z = smoothstep(-0.56, -0.45, zval) * (1.0 - smoothstep(0.06, 0.17, zval))
            ab_x = 1.0 - smoothstep(0.24, 0.40, ax)
            linea_alba = gauss(x, 0.0, 0.038)
            ab_div = 0.52 * (gauss(zval, -0.02, 0.024) + gauss(zval, -0.24, 0.024) + gauss(zval, -0.46, 0.024))
            ab_relief = front * ab_z * ab_x * abs_amp * (1.0 - 0.55 * linea_alba - ab_div)
            oblique_cut = front * smoothstep(-0.56, -0.34, zval) * (1.0 - smoothstep(-0.04, 0.18, zval)) * gauss(ax, 0.50, 0.10) * (0.45 * abs_amp)
            dy += -ab_relief + oblique_cut

        # Female stylized natural anime bust curve
        if bust_amp > 0.0:
            # Fullest gently around z=0.44, smoothly blending up to collarbone (0.80) and down to ribcage (0.16)
            bust_z = np.exp(-0.5 * ((zval - 0.44) / 0.16) ** 2) * smoothstep(0.14, 0.28, zval) * (1.0 - smoothstep(0.68, 0.86, zval))
            # Twin soft mounds peaking around |x| = 0.34, staying cleanly inside torso width
            bust_x = gauss(ax, 0.34, 0.23) * (1.0 - smoothstep(sh_rx * 0.72, sh_rx * 0.94, ax))
            valley = gauss(x, 0.0, 0.095)
            stern_dip = front * gauss(zval, 0.88, 0.055) * gauss(x, 0.0, 0.12) * 0.018
            dy += -front * bust_z * (bust_x * bust_amp - valley * (0.16 * bust_amp)) + stern_dip

        # Back contours (traps, lats/scapula, subtle spine)
        if back_amp > 0.0:
            trap_z = smoothstep(0.55, 0.84, zval) * (1.0 - smoothstep(0.98, 1.05, zval))
            trap_x = 1.0 - smoothstep(0.24, 0.56, ax)
            trap_relief = back * trap_z * trap_x * back_amp

            lat_z = smoothstep(-0.18, 0.25, zval) * (1.0 - smoothstep(0.64, 0.86, zval))
            lat_x = smoothstep(0.16, 0.38, ax) * (1.0 - smoothstep(sh_rx * 0.80, sh_rx * 0.99, ax))
            lat_relief = back * lat_z * lat_x * (0.95 * back_amp)

            spine_z = smoothstep(-0.55, -0.30, zval) * (1.0 - smoothstep(0.75, 0.98, zval))
            spine_furrow = back * spine_z * gauss(x, 0.0, 0.085) * (0.62 * back_amp)

            dy += trap_relief + lat_relief - spine_furrow
            dx += np.sign(x) * lat_z * lat_x * back * (0.28 * back_amp)

        return x + dx, y + dy, z

    rings = [superellipse_ring(0.0, 0.0, z, rx, ry, p, n=36, deform_fn=deform)
             for z, rx, ry, p in profile]
    return loft_rings(rings, name="UpperTorso", top_dome=0.02, bot_dome=0.02, top_joint=1, bot_joint=2)


def make_lower_torso(sp):
    zb = sp["lt_bot_z"]
    profile = [
        (zb - 0.04, sp["lt_hip_rx"] * 0.72, sp["lt_hip_ry"] * 0.74, 2.3),
        (zb + 0.01, sp["lt_hip_rx"] * 0.90, sp["lt_hip_ry"] * 0.94, 2.6),
        (-0.85,     sp["lt_hip_rx"],        sp["lt_hip_ry"],        2.8),
        (-0.73,     (sp["lt_hip_rx"] + sp["lt_waist_rx"]) * 0.50, (sp["lt_hip_ry"] + sp["lt_waist_ry"]) * 0.50, 2.8),
        (-0.61,     sp["lt_waist_rx"],      sp["lt_waist_ry"],      2.7),
        (-0.52,     sp["lt_waist_rx"] * 0.90, sp["lt_waist_ry"] * 0.90, 2.5),
        (-0.42,     sp["lt_waist_rx"] * 0.72, sp["lt_waist_ry"] * 0.72, 2.3),
        (-0.35,     sp["lt_waist_rx"] * 0.48, sp["lt_waist_ry"] * 0.50, 2.1),
    ]

    v_amp = sp["lt_v"]
    glute_amp = sp["lt_glute"]

    def deform(x, y, z, ux, uy, th):
        zval = float(z[0])
        if zval > -0.60:
            return x, y, z
        front = np.clip(-uy, 0.0, 1.0)
        back = np.clip(uy, 0.0, 1.0)
        ax = np.abs(x)
        dy = np.zeros_like(y)

        if zval < zb + 0.04:
            hip_arch = smoothstep(0.18, 0.80, ax) * 0.040 * (1.0 - smoothstep(zb, zb + 0.06, zval))
            z = z + hip_arch

        if v_amp > 0.0:
            v_x = 0.18 + 0.34 * np.clip((zval + 0.95) / 0.33, 0.0, 1.0)
            iliac = front * smoothstep(-0.96, -0.82, zval) * gauss(ax, v_x, 0.10) * v_amp
            lower_ab = front * smoothstep(-0.92, -0.76, zval) * gauss(x, 0.0, 0.20) * (0.85 * v_amp)
            dy += -iliac - lower_ab

        if glute_amp > 0.0:
            glute = back * smoothstep(zb - 0.02, -0.86, zval) * (1.0 - smoothstep(-0.74, -0.62, zval)) * gauss(ax, 0.40, 0.23) * glute_amp
            cleft = back * gauss(x, 0.0, 0.08) * (0.45 * glute_amp)
            dy += glute - cleft

        return x, y + dy, z

    rings = [superellipse_ring(0.0, 0.0, z, rx, ry, p, n=36, deform_fn=deform)
             for z, rx, ry, p in profile]
    return loft_rings(rings, name="LowerTorso", top_dome=0.02, bot_dome=0.02, top_joint=3, bot_joint=1)


def make_right_upper_arm(sp):
    """RightUpperArm with spherical shoulder dome tucked cleanly into UpperTorso and smooth sloped deltoid."""
    cx = sp["arm_cx"]
    sh_in = sp["sh_cap_in"]
    ua_rx, ua_ry = sp["ua_rx"], sp["ua_ry"]
    drx, dry = sp["delt_rx"], sp["delt_ry"]
    m_amp = sp["arm_muscle"]

    # Smooth ellipsoid shoulder cap centered horizontally so inner edge tucks into sh_in and outer slopes evenly
    outer_sh = cx - drx
    c0 = 0.5 * (sh_in + outer_sh)
    rx0 = 0.5 * (sh_in - outer_sh)

    # Top dome rings via smooth sin/cos parameterization from z=0.66 up to z=0.95
    dome = []
    for ang_deg in (0, 22, 42, 60, 76):
        rad = math.radians(ang_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        z_d = 0.68 + 0.27 * sa
        # Shift center subtly inward toward sh_in as we near top so inner shoulder slopes gently into clavicle
        c_d = c0 + 0.08 * sa
        rx_d = max(0.11, rx0 * ca)
        ry_d = max(0.11, dry * ca)
        dome.append((z_d, c_d, rx_d, ry_d, 2.5 - 0.5 * sa))

    profile = [
        (-0.14, cx,    ua_rx * 0.55, ua_ry * 0.55, 2.0),   # bottom elbow dome inside LowerArm
        (-0.07, cx,    ua_rx * 0.80, ua_ry * 0.80, 2.2),
        (0.014, cx,    ua_rx * 0.91, ua_ry * 0.91, 2.5),   # elbow joint level
        (0.16,  cx,    ua_rx * 0.95, ua_ry * 0.96, 2.6),   # distal arm
        (0.36,  cx,    ua_rx,        ua_ry,        2.7),   # mid bicep / tricep
        (0.54,  cx + 0.02, ua_rx * 1.02, ua_ry * 1.01, 2.7),   # deltoid insertion
    ] + dome

    def deform(x, y, z, ux, uy, th):
        zval = float(z[0])
        if zval < 0.02:
            return x, y, z
        front = np.clip(-uy, 0.0, 1.0)
        back = np.clip(uy, 0.0, 1.0)
        outer = np.clip(-ux, 0.0, 1.0)
        # Continuous smooth outer downward slope with zero cutoff step
        sh_slope = outer * smoothstep(0.60, 0.95, zval) * 0.055
        delt = smoothstep(0.46, 0.64, zval) * (1.0 - smoothstep(0.78, 0.94, zval))
        arm_mid = smoothstep(0.08, 0.28, zval) * (1.0 - smoothstep(0.50, 0.68, zval))
        dx = -outer * (delt * (0.010 + 0.35 * m_amp) + arm_mid * (0.3 * m_amp))
        dy = -front * (arm_mid * m_amp + delt * 0.35 * m_amp) + back * (arm_mid * 0.85 * m_amp + delt * 0.35 * m_amp)
        return x + dx, y + dy, z - sh_slope

    rings = [superellipse_ring(ccx, 0.0, z, rx, ry, p, n=28, start_angle=math.pi, deform_fn=deform)
             for z, ccx, rx, ry, p in profile]
    return loft_rings(rings, name="RightUpperArm", top_dome=0.015, bot_dome=0.015, top_joint=0, bot_joint=2)


def make_right_lower_arm(sp):
    cx = sp["arm_cx"]
    pkx, pky = sp["la_peak_rx"], sp["la_peak_ry"]
    wrx, wry = sp["wrist_rx"], sp["wrist_ry"]
    m_amp = sp["arm_muscle"]
    eb = sp["ua_rx"] * 0.86

    profile = [
        (-0.83, cx, wrx * 0.72, wry * 0.72, 2.1),
        (-0.76, cx, wrx,        wry,        2.5),   # slim tapered wrist (-0.756)
        (-0.56, cx, wrx + 0.35 * (pkx - wrx), wry + 0.35 * (pky - wry), 2.6),
        (-0.34, cx, wrx + 0.75 * (pkx - wrx), wry + 0.75 * (pky - wry), 2.7),
        (-0.16, cx, pkx,        pky,        2.7),   # forearm peak
        (-0.02, cx, eb * 1.03,  eb * 1.03,  2.6),   # elbow crease
        (0.07,  cx, eb * 0.96,  eb * 0.96,  2.3),   # top elbow ball inside UpperArm
        (0.14,  cx, eb * 0.80,  eb * 0.80,  2.1),
        (0.18,  cx, eb * 0.52,  eb * 0.52,  2.0),
    ]

    def deform(x, y, z, ux, uy, th):
        zval = float(z[0])
        if zval > 0.0 or zval < -0.76 or m_amp == 0.0:
            return x, y, z
        front = np.clip(-uy, 0.0, 1.0)
        outer = np.clip(-ux, 0.0, 1.0)
        fore = smoothstep(-0.62, -0.32, zval) * (1.0 - smoothstep(-0.12, 0.01, zval))
        return x - outer * fore * (0.65 * m_amp), y - front * fore * (0.55 * m_amp), z

    rings = [superellipse_ring(ccx, 0.0, z, rx, ry, p, n=28, start_angle=math.pi, deform_fn=deform)
             for z, ccx, rx, ry, p in profile]
    return loft_rings(rings, name="RightLowerArm", top_dome=0.015, bot_dome=0.015, top_joint=3, bot_joint=1)


def make_right_hand(sp):
    cx = sp["arm_cx"]
    wrx, wry = sp["wrist_rx"], sp["wrist_ry"]
    prx, pry = sp["hand_palm_rx"], sp["hand_palm_ry"]
    trx, try_ = sp["hand_tip_rx"], sp["hand_tip_ry"]

    profile = [
        (-1.012, cx, trx,        try_,       2.5),  # tapered finger tip
        (-0.96,  cx, 0.5 * (trx + prx), 0.5 * (try_ + pry), 2.7),
        (-0.88,  cx, prx,        pry,        2.8),  # knuckles / palm
        (-0.80,  cx, prx * 0.96, pry * 1.02, 2.7),  # upper palm / thumb base
        (-0.74,  cx, wrx * 0.96, wry * 0.96, 2.5),  # wrist collar matching LowerArm
        (-0.68,  cx, wrx * 0.84, wry * 0.84, 2.2),  # inner wrist dome
        (-0.64,  cx, wrx * 0.58, wry * 0.58, 2.0),
    ]

    def deform(x, y, z, ux, uy, th):
        zval = float(z[0])
        if zval > -0.74:
            return x, y, z
        inner = np.clip(ux, 0.0, 1.0)
        front = np.clip(-uy, 0.0, 1.0)
        back = np.clip(uy, 0.0, 1.0)
        # Clean sculpted thumb contour on inner-front edge + slight palm cup
        thumb = smoothstep(-0.93, -0.84, zval) * (1.0 - smoothstep(-0.78, -0.73, zval)) * inner * (0.45 + 0.55 * front)
        palm_cup = smoothstep(-0.97, -0.87, zval) * (1.0 - smoothstep(-0.78, -0.74, zval)) * (1.0 - inner)
        return x + thumb * 0.044, y - thumb * 0.024 + front * palm_cup * 0.010 + back * palm_cup * 0.008, z

    rings = [superellipse_ring(ccx, 0.0, z, rx, ry, p, n=24, start_angle=math.pi, deform_fn=deform)
             for z, ccx, rx, ry, p in profile]
    return loft_rings(rings, name="RightHand", top_dome=0.015, bot_dome=0.010, top_joint=2, bot_joint=0)


def make_right_upper_leg(sp):
    cx = sp["leg_cx"]
    hrx = sp["ul_hip_rx"]
    mrx = sp["ul_mid_rx"]
    krx = sp["knee_rx"]
    m_amp = sp["leg_muscle"]

    profile = [
        (-2.03, cx,        krx * 0.54, krx * 0.54, 2.0),
        (-1.95, cx,        krx * 0.85, krx * 0.85, 2.3),
        (-1.87, cx,        krx,        krx,        2.6),   # knee joint level
        (-1.70, cx - 0.01, 0.5 * (krx + mrx), 0.5 * (krx + mrx), 2.7),
        (-1.46, cx - 0.01, mrx,        mrx,        2.8),   # mid thigh
        (-1.20, cx - 0.01, hrx,        hrx,        2.8),   # upper thigh
        (sp["ul_top_z"], cx, hrx * 0.98, hrx * 0.97, 2.6), # top thigh inside pelvis curve
        (-0.84, cx,        hrx * 0.82, hrx * 0.81, 2.3),   # inner hip socket dome
        (-0.79, cx,        hrx * 0.52, hrx * 0.52, 2.0),
    ]

    def deform(x, y, z, ux, uy, th):
        zval = float(z[0])
        if zval > sp["ul_top_z"] - 0.02 or zval < -1.87 or m_amp == 0.0:
            return x, y, z
        front = np.clip(-uy, 0.0, 1.0)
        back = np.clip(uy, 0.0, 1.0)
        outer = np.clip(-ux, 0.0, 1.0)
        thigh = smoothstep(-1.84, -1.50, zval) * (1.0 - smoothstep(-1.14, sp["ul_top_z"], zval))
        return x - outer * thigh * (0.48 * m_amp), y - front * thigh * m_amp + back * thigh * (0.7 * m_amp), z

    rings = [superellipse_ring(ccx, 0.0, z, rx, ry, p, n=28, start_angle=math.pi, deform_fn=deform)
             for z, ccx, rx, ry, p in profile]
    return loft_rings(rings, name="RightUpperLeg", top_dome=0.015, bot_dome=0.015, top_joint=2, bot_joint=2)


def make_right_lower_leg(sp):
    cx = sp["leg_cx"]
    crx, cry = sp["ll_calf_rx"], sp["ll_calf_ry"]
    arx = sp["ankle_rx"]
    krx = sp["knee_rx"] * 0.96
    cback = sp["ll_calf_back"]
    m_amp = sp["leg_muscle"]

    profile = [
        (-2.88, cx, arx * 0.68, arx * 0.68, 2.0),
        (-2.80, cx, arx,        arx,        2.4),   # slim ankle (-2.797)
        (-2.58, cx, arx + 0.35 * (crx - arx), arx + 0.35 * (cry - arx), 2.6),
        (-2.34, cx, arx + 0.78 * (crx - arx), arx + 0.78 * (cry - arx), 2.7),
        (-2.12, cx, crx,        cry,        2.7),   # calf peak
        (-1.96, cx, krx * 1.03, krx * 1.03, 2.6),
        (-1.85, cx, krx,        krx,        2.5),   # knee joint level (-1.87)
        (-1.76, cx, krx * 0.90, krx * 0.90, 2.2),
        (-1.70, cx, krx * 0.60, krx * 0.60, 2.0),
    ]

    def deform(x, y, z, ux, uy, th):
        zval = float(z[0])
        if zval > -1.86 or zval < -2.78:
            return x, y, z
        front = np.clip(-uy, 0.0, 1.0)
        back = np.clip(uy, 0.0, 1.0)
        outer = np.clip(-ux, 0.0, 1.0)
        calf = smoothstep(-2.66, -2.30, zval) * (1.0 - smoothstep(-2.04, -1.88, zval))
        knee = gauss(zval, -1.89, 0.06) * front * (0.018 if m_amp > 0 else 0.008)
        return x - outer * calf * (0.35 * cback), y + back * calf * cback - knee, z

    rings = [superellipse_ring(ccx, 0.0, z, rx, ry, p, n=28, start_angle=math.pi, deform_fn=deform)
             for z, ccx, rx, ry, p in profile]
    return loft_rings(rings, name="RightLowerLeg", top_dome=0.015, bot_dome=0.015, top_joint=2, bot_joint=1)


def make_right_foot(sp):
    cx = sp["leg_cx"]
    frx, fry = sp["foot_rx"], sp["foot_ry"]
    arx = sp["ankle_rx"]
    toe_len = sp["foot_toe"]

    profile = [
        (-2.988, cx, -0.05, frx,        fry,        2.8),
        (-2.955, cx, -0.05, frx * 1.06, fry * 1.06, 2.9),
        (-2.875, cx, -0.05, frx * 1.02, fry * 1.01, 2.8),
        (-2.790, cx, 0.00,  arx * 1.03, arx * 1.05, 2.5),
        (-2.720, cx, 0.00,  arx * 0.94, arx * 0.94, 2.2),
        (-2.675, cx, 0.00,  arx * 0.68, arx * 0.68, 2.0),
    ]

    def deform(x, y, z, ux, uy, th):
        zval = float(z[0])
        if zval < -2.84:
            front = np.clip(-uy, 0.0, 1.0)
            toe_ext = toe_len * (1.0 - smoothstep(-2.96, -2.84, zval)) * front
            taper_x = 1.0 - 0.14 * (front ** 2)
            x = cx + (x - cx) * taper_x
            y = y - toe_ext
        return x, y, z

    rings = [superellipse_ring(ccx, cy, z, rx, ry, p, n=28, start_angle=math.pi, deform_fn=deform)
             for z, ccx, cy, rx, ry, p in profile]
    return loft_rings(rings, name="RightFoot", top_dome=0.012, bot_dome=0.0, top_joint=2, bot_joint=0)


def build_all_shapes(sp):
    out = {
        "Head": make_head(sp),
        "UpperTorso": make_upper_torso(sp),
        "LowerTorso": make_lower_torso(sp),
        "RightUpperArm": make_right_upper_arm(sp),
        "RightLowerArm": make_right_lower_arm(sp),
        "RightHand": make_right_hand(sp),
        "RightUpperLeg": make_right_upper_leg(sp),
        "RightLowerLeg": make_right_lower_leg(sp),
        "RightFoot": make_right_foot(sp),
    }
    for k in list(out.keys()):
        if k.startswith("Right"):
            out[k.replace("Right", "Left")] = out[k].mirrored()
    return out


def to_rbx(v):
    return (-float(v[0]), float(v[2]), float(v[1]))


def export_avatar_json(sp):
    base = json.load(open(BASE_AVATAR, encoding="utf-8"))
    parts_order = list(base["parts"].keys())
    depsgraph = bpy.context.evaluated_depsgraph_get()
    parts_out = {}

    for pname in parts_order:
        ob = bpy.data.objects[pname]
        base_part = base["parts"][pname]
        rc = base_part["center"]
        cx, cy, cz = -rc[0], rc[2], rc[1]

        eval_ob = ob.evaluated_get(depsgraph)
        mesh = eval_ob.to_mesh()

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        tri_mesh = bpy.data.meshes.new(pname + "_tri")
        bm.to_mesh(tri_mesh)
        bm.free()
        tri_mesh.update()

        uv_layer = tri_mesh.uv_layers.active
        corner_normals = tri_mesh.corner_normals

        is_head = (pname == "Head")
        front_verts = set()
        if is_head and "strip" in mesh.attributes:
            st = mesh.attributes["strip"].data
            for pi, poly in enumerate(mesh.polygons):
                if st[pi].value == 0:
                    for vi in poly.vertices:
                        front_verts.add(vi)

        verts, normals, uvs, faces = [], [], [], []
        vmap = {}
        sx, _, sz = sp["head_scale"]

        for poly in tri_mesh.polygons:
            is_face_tri = False
            if is_head:
                p_vids = [tri_mesh.loops[li].vertex_index for li in poly.loop_indices]
                if all(vi in front_verts for vi in p_vids) and poly.normal.y < -0.2:
                    is_face_tri = True

            tri_indices = []
            for li in poly.loop_indices:
                loop = tri_mesh.loops[li]
                vi = loop.vertex_index
                co_w = tri_mesh.vertices[vi].co
                rel_common = (co_w.x - cx, co_w.y - cy, co_w.z - cz)
                co_rbx = to_rbx(rel_common)

                n_w = Vector(corner_normals[li].vector) if poly.use_smooth else Vector(poly.normal)
                if n_w.length < 1e-6:
                    n_w = Vector(poly.normal)
                n_w.normalize()
                n_rbx = to_rbx(n_w)

                if is_head:
                    if is_face_tri:
                        # Adjust UVs proportionally for scaled Head while preserving neck anchor
                        fy_rbx = (co_w.z - 1.049) / sz + 1.049 - cz
                        u = max(0.0, min(1.0, 0.5 - (co_rbx[0] / sx) / 1.27))
                        v = max(0.0, min(1.0, 0.5 - fy_rbx / 1.182))
                    else:
                        u, v = -1.0, -1.0
                else:
                    if uv_layer is not None:
                        uv = uv_layer.data[li].uv
                        u, v = float(uv.x), 1.0 - float(uv.y)
                    else:
                        u, v = 0.0, 0.0

                key = (
                    vi,
                    round(n_rbx[0], 4), round(n_rbx[1], 4), round(n_rbx[2], 4),
                    round(u, 5), round(v, 5),
                )
                idx = vmap.get(key)
                if idx is None:
                    idx = len(verts)
                    vmap[key] = idx
                    verts.append([round(co_rbx[0], 5), round(co_rbx[1], 5), round(co_rbx[2], 5)])
                    normals.append([round(n_rbx[0], 5), round(n_rbx[1], 5), round(n_rbx[2], 5)])
                    uvs.append([round(u, 5), round(v, 5)])
                tri_indices.append(idx)
            faces.append(tri_indices)

        bpy.data.meshes.remove(tri_mesh)
        eval_ob.to_mesh_clear()

        parts_out[pname] = {
            "center": list(base_part["center"]),
            "pivot": list(base_part["pivot"]),
            "parent": base_part["parent"],
            "texture": "face.png" if is_head else None,
            "color": [0.698, 0.698, 0.698],
            "verts": verts,
            "normals": normals,
            "uvs": uvs,
            "faces": faces,
        }

    avatar = {
        "name": sp["name"],
        "rig": "R15",
        "root_part": "LowerTorso",
        "height": sp["height"],
        "parts": parts_out,
        "accessories": [],
    }
    av_path = os.path.join(sp["dir"], "avatar.json")
    with open(av_path, "w", encoding="utf-8") as f:
        json.dump(avatar, f, separators=(",", ":"))
    return sum(len(p["faces"]) for p in parts_out.values())


def write_transparent_png(path, w=16, h=16):
    img = bpy.data.images.new("_tmp_face", width=w, height=h, alpha=True)
    img.pixels.foreach_set(np.zeros(w * h * 4, dtype=np.float32))
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def make_turnaround_from_sheet(layout_png, lay, out_png, turnaround_json):
    """Reorder views.py sheet (front, left, back, right) -> (front, back, left, right) on #ECECEC.
    Uses Blender Image pixels + numpy so no Pillow is needed inside Blender Python.
    """
    img = bpy.data.images.load(layout_png, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    # Blender image pixels are bottom-up -> flip vertically to top-down uint8 RGB
    rgba = np.round(px.reshape(h, w, 4)[::-1].clip(0.0, 1.0) * 255).astype(np.uint8)
    rgb = rgba[..., :3]

    diff = np.abs(rgb.astype(np.int16) - np.array(GROUND, dtype=np.int16)).max(axis=2) > 2
    cols = diff.any(axis=0)
    segs, in_s, s0 = [], False, 0
    for x, c in enumerate(cols):
        if c and not in_s:
            in_s, s0 = True, x
        elif not c and in_s:
            in_s = False
            segs.append((s0, x - 1))
    if in_s:
        segs.append((s0, len(cols) - 1))
    assert len(segs) == 4, f"Expected 4 view panels in {layout_png}, got {segs}"

    orig_order = ("front", "left", "back", "right")
    widths = {n: segs[i][1] - segs[i][0] + 1 for i, n in enumerate(orig_order)}
    boxes = {}
    all_rows = np.where(diff.any(axis=1))[0]
    by0 = max(0, int(all_rows[0]) - 40)
    by1 = min(h, int(all_rows[-1]) + 40)
    for i, n in enumerate(orig_order):
        x0, x1 = segs[i]
        pad_l = min(20, x0)
        pad_r = min(20, w - 1 - x1)
        boxes[n] = (x0 - pad_l, by0, x1 + 1 + pad_r, by1, x0)

    gap = (w - sum(widths.values())) // 5
    canvas = np.full((h, w, 3), GROUND, dtype=np.uint8)
    tlay = copy.deepcopy(lay)
    tlay["views"] = {}

    cur_x = gap
    for n in ("front", "back", "left", "right"):
        bx0, ry0, bx1, ry1, orig_x0 = boxes[n]
        pad_l = orig_x0 - bx0
        paste_x = cur_x - pad_l
        canvas[ry0:ry1, paste_x:paste_x + (bx1 - bx0)] = rgb[ry0:ry1, bx0:bx1]
        dx = paste_x - bx0
        tlay["views"][n] = {
            "x": lay["views"][n]["x"] + dx,
            "y": lay["views"][n]["y"],
            "k": lay["views"][n]["k"],
        }
        cur_x += widths[n] + gap

    out_rgba = np.dstack([canvas, np.full((h, w), 255, dtype=np.uint8)])
    common.save_png(out_png, out_rgba)
    common.save_json(turnaround_json, tlay)


def build_template(key):
    sp = SPECS[key]
    os.makedirs(sp["dir"], exist_ok=True)
    kit.empty_file()
    bpy.context.scene["body"] = sp["body_kind"]
    shapes = build_all_shapes(sp)
    lay = base_body.layout_for("R15", sp["body_kind"], (5040, 2160))

    for n in lay["parts"]:
        sharp = 42 if "Foot" in n else sp["sharp"] if n != "Head" else 50
        kit.put(n, None, shapes[n], "skin", GREY, sharp=sharp, where="BODY")

    kit.joints(lay["joints"])
    blend_path = os.path.join(sp["dir"], "body.blend")
    kit.save(blend_path)

    layout_png = os.path.join(sp["dir"], "layout.png")
    layout_json = os.path.join(sp["dir"], "layout.json")
    t_json = os.path.join(sp["dir"], "turnaround_layout.json")
    mesh_data = skill_views.gather()
    pic = skill_views.sheet(mesh_data, lay, "clay", lines=False)
    common.save_png(layout_png, common.over(pic, GROUND))
    common.save_json(layout_json, lay)

    write_transparent_png(os.path.join(sp["dir"], "face.png"))
    tris = export_avatar_json(sp)
    make_turnaround_from_sheet(layout_png, lay, sp["turnaround"], t_json)
    print(f"[{key}] wrote {sp['dir']} ({tris} tris) + {os.path.basename(sp['turnaround'])}")
    return mesh_data, lay


def render_trio_lineup(meshes):
    """Render Male (1.00), Female (0.95), Child (0.78) side by side standing on common floor."""
    W, H = 3600, 2160
    canvas = np.zeros((H, W, 4), dtype=np.uint8)
    k_base = 260.0
    floor_y = H - 220

    placements = [
        ("male",   680),
        ("female", 1800),
        ("child",  2900),
    ]
    for key, px in placements:
        sp = SPECS[key]
        m, lay = meshes[key]
        parts, joints = skill_views.rig_places(m, lay)
        s = skill_views.moved(m, common.stand(parts, joints, lay.get("stand")))
        # Scale mesh around soles (z = -3.0 in common coords) by archetype height!
        sc = sp["height"]
        P = s["P"].copy()
        P[..., 0] *= sc
        P[..., 1] *= sc
        P[..., 2] = -3.0 + (P[..., 2] + 3.0) * sc
        s_scaled = {**s, "P": P}

        # Front view azimuth=0; soles sit at y_img = cy + 3.0 * k_base -> set cy = floor_y - 3.0 * k_base
        cy = floor_y - 3.0 * k_base
        sub_rgba = common.draw(
            s_scaled, 0.0, k_base, W, H, px, cy,
            mode="clay", lines=False, fine=2,
        )
        # Alpha-over composite onto canvas
        a = sub_rgba[..., 3:4].astype(np.float32) / 255.0
        canvas[..., :3] = np.round(canvas[..., :3] * (1.0 - a) + sub_rgba[..., :3] * a).astype(np.uint8)
        canvas[..., 3] = np.maximum(canvas[..., 3], sub_rgba[..., 3])

    out_path = os.path.join(ROOT, "r15_trio_lineup.png")
    common.save_png(out_path, common.over(canvas, GROUND))
    print(f"Wrote {out_path}")


def main():
    meshes = {}
    for key in ("male", "female", "child"):
        meshes[key] = build_template(key)
    render_trio_lineup(meshes)


if __name__ == "__main__":
    main()
