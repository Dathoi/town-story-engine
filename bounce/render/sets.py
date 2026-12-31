"""Sets, looks, props and effects for the bounce renderer (Blender side).

Looks (LOOKS, chosen per set in SET_LOOK, overridable from bake.json "look" or --look):
    day       Roblox Future daylight: warm sun (2 deg penumbra), blue-violet ambient, bloom 0.3, sat 1.1x,
              pale-cyan distance haze from 60 studs, light DOF on mediums/close-ups.
    night     moonlit baseplate: same strong key (the floor stays lime), dark navy ambient, bloom 0.6,
              sat 1.5x + contrast, dark blue haze, heavy DOF.
    interior  pastel high key: +0.7 EV, soft key, sat 0.85, warm-pink lift, bloom on highlights.
Sets
    baseplate        Roblox 2022 baseplate (lime, inset rounded squares) under a cloud sky, voxel pines,
                     stepped grey/lavender pillars, pastel blocks far away.
    baseplate_night  the Forsaken-slap look: same floor, navy sky with grey 4-point stars, lavender stepped
                     pillars, dark voxel pines, a few neon glows.
    driveway         suburban: brick house with a white garage door, concrete driveway, lawn, mulch + bushes,
                     road with double yellow, houses across the street and far rows, low-poly pines, clouds.
Props: dict(kind="box", pos=(x,y,z_bottom), size=(sx,sy,sz), color="#rrggbb", yaw=deg)
Effects (keyed per frame at build time, see build_effects):
    dust     t, pos, n=7, size=0.55, spread=2.0, dur=0.45
    sparkle  t, pos, size=0.8, hold=3 (frames), n=1, area=0 (studs), every=4.5 (frames between stars)
    impact   t, pos, radius=1.6, n=7, style="burst" (radial strokes facing camera) | "ground" (arcs on floor), frames=2
    flash    handled in tools/post.py (t, color="#ffffff", half=3 frames, peak=1.0)
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# ------------------------------------------------------------------ looks

LOOKS = {
    "day": dict(
        exposure=0.04, sat=1.08, contrast=0.04, lift=(0.0, 0.0, 0.0),
        bloom=0.28, bloom_threshold=0.92, bloom_size=0.5,
        haze=dict(color="#d4ebfa", start=75.0, scale=180.0, max=0.68),
        dof=((18.0, 0.0), (10.0, 0.45), (5.5, 1.1)),           # subtle scenic separation; keeps town crisp
        dof_min=4.5,                                            # f/4.5+ so houses/sakura/wires stay clean
        sky=[(0.0, "#dff2fc"), (0.07, "#a8dcf8"), (0.28, "#4c9ef0"), (0.72, "#2270de")],
        clouds=[(0.52, "#d8e6f6"), (0.74, "#ffffff")],
        sun=dict(energy=3.0, elev=48.0, az=-42.0, color="#fff4df", angle=1.8),
        ambient=dict(color="#98b8f5", strength=0.66),
    ),
    "night": dict(
        # measured on slap f10/f45: floor (88,196,72) = the plain baseplate colour fully lit, sky (3,12,22),
        # pillars (92,87,140), far pines (15,32,39) = sunk into a dark teal haze. The "1.4-1.6x saturation" is
        # saturated albedos against near-black, not a heavy grade: keep the grade mild.
        exposure=0.0, sat=1.12, contrast=0.1, lift=(0.0, 0.0, 0.0),
        bloom=0.6, bloom_threshold=0.9, bloom_size=0.6,
        haze=dict(color="#0f2029", start=30.0, scale=50.0, max=0.85),
        dof=((18.0, 1.5), (10.0, 6.5), (5.5, 10.0)),
        sun=dict(energy=4.5, elev=50.0, az=35.0, color="#eef0ff", angle=2.0),
        ambient=dict(color="#565cb0", strength=0.36),
    ),
    "interior": dict(
        exposure=0.7, sat=0.85, contrast=-0.06, lift=(0.035, 0.012, 0.02),
        bloom=0.4, bloom_threshold=0.85, bloom_size=0.5,
        haze=None,
        dof=((16.0, 0.0), (10.0, 2.0), (5.5, 4.0)),
        sun=dict(energy=1.8, elev=60.0, az=-20.0, color="#fff4ec", angle=6.0),
        ambient=dict(color="#f2e4ec", strength=0.9),
    ),
}
LOOKS["hall"] = dict(          # school interiors: bright even fluorescent key, clean whites, colour from the props
    exposure=0.05, sat=1.05, contrast=0.04, lift=(0.0, 0.0, 0.0),
    bloom=0.35, bloom_threshold=0.92, bloom_size=0.5, haze=None,
    dof=((16.0, 0.0), (10.0, 2.5), (5.5, 5.0)),
    sun=dict(energy=0.0, elev=70.0, az=-30.0, color="#fff6ea", angle=8.0, shadow=False),
    ambient=dict(color="#eef0ff", strength=0.55), lights=1.0)
LOOKS["hall_night"] = dict(    # same rooms after hours: lights off, moonlight through the windows, exit signs
    exposure=0.0, sat=1.1, contrast=0.08, lift=(0.0, 0.0, 0.0),
    bloom=0.6, bloom_threshold=0.85, bloom_size=0.6, haze=None,
    dof=((16.0, 1.5), (10.0, 5.0), (5.5, 8.0)),
    sun=dict(energy=0.0, elev=40.0, az=40.0, color="#9fb4ff", angle=4.0, shadow=False),
    ambient=dict(color="#5a6cc0", strength=0.9), lights=0.4, night=True)
LOOKS["room"] = dict(          # bedroom: warm lamp + window daylight
    exposure=0.3, sat=1.05, contrast=0.04, lift=(0.01, 0.0, 0.0),
    bloom=0.4, bloom_threshold=0.9, bloom_size=0.5, haze=None,
    dof=((16.0, 0.0), (10.0, 3.0), (5.5, 5.5)),
    sun=dict(energy=0.0, elev=40.0, az=-30.0, color="#fff1dc", angle=4.0, shadow=False),
    ambient=dict(color="#f6ecf0", strength=0.6), lights=1.0)
LOOKS["dusk"] = dict(          # sunset: orange-pink sky, low warm sun, long shadows (the maze gates closing)
    exposure=0.05, sat=1.15, contrast=0.06, lift=(0.01, 0.0, 0.0),
    bloom=0.45, bloom_threshold=0.85, bloom_size=0.6,
    haze=dict(color="#f2a37a", start=50.0, scale=140.0, max=0.7),
    dof=((18.0, 0.0), (10.0, 3.0), (5.5, 6.0)),
    sun=dict(energy=3.2, elev=14.0, az=-70.0, color="#ffb070", angle=2.5),
    ambient=dict(color="#b48ad8", strength=0.55),
    sky=[(0.0, "#ffcf8a"), (0.05, "#ff9a62"), (0.2, "#e2607a"), (0.55, "#6a4aa8"), (1.0, "#2d2a6e")],
    clouds=[(0.5, "#d9879a"), (0.75, "#ffd2a8")])
LOOKS["aerial"] = dict(LOOKS["day"], haze=None,
                       dof=((18.0, 0.0), (10.0, 0.0), (5.5, 0.0)))     # high aerials: no haze wash, no blur
SET_LOOK = {"baseplate": "day", "baseplate_night": "night", "driveway": "day", "interior": "interior",
            "school_hall": "hall", "school_hall_night": "hall_night", "cafeteria": "hall", "bedroom": "room",
            "park": "day", "school_front": "day"}


def look_for(set_name, override=None):
    """Look dict for a set; override: a look name or a dict of keys to replace (from bake.json "look")."""
    base = SET_LOOK.get(set_name, "night" if str(set_name).endswith("night") else "day")
    jp = os.path.join(HERE, "setlib", str(set_name) + ".json")          # saved sets declare their look
    if set_name not in SET_LOOK and os.path.exists(jp):
        import json
        base = json.load(open(jp, encoding="utf8")).get("look", base)
    if isinstance(override, str):
        base, override = override, None
    lk = {k: (dict(v) if isinstance(v, dict) else v) for k, v in LOOKS[base].items()}
    lk["name"] = base
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(lk.get(k), dict):
            lk[k].update(v)
        else:
            lk[k] = v
    return lk


# ------------------------------------------------------------------ basics


def hexcol(h, a=1.0):
    if not isinstance(h, str):
        return tuple(h) if len(h) == 4 else (h[0], h[1], h[2], a)
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c]
    return (c[0], c[1], c[2], a)


def mat(name, color, rough=0.6, emit=0.0, spec=0.35):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexcol(color)
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Specular IOR Level"].default_value = spec
    except KeyError:
        pass
    if emit:
        b.inputs["Emission Color"].default_value = hexcol(color)
        b.inputs["Emission Strength"].default_value = emit
    return m


def emit_mat(name, color, strength=1.0, alpha=1.0):
    """Pure emission (effects, glows, stars): no shading, no haze, optional alpha."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = hexcol(color)
    em.inputs["Strength"].default_value = strength
    if alpha < 1.0:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = alpha
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    else:
        nt.links.new(em.outputs[0], out.inputs["Surface"])
    m["no_haze"] = True
    return m


def _link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def box(name, loc, size, material, yaw=0.0, bevel=0.06):
    me = bpy.data.meshes.new(name)
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
         (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me.from_pydata(v, [], f)
    me.materials.append(material)
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.rotation_euler = (0, 0, math.radians(yaw))
    if bevel:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = 2
    return ob


class Batch:
    """Many boxes / prisms merged into one mesh per material (hundreds of set pieces at the cost of a few objects)."""

    def __init__(self, name):
        self.name = name
        self.parts = {}     # material -> (verts, faces)

    def box(self, center, size, material, yaw=0.0):
        cx, cy, cz = center
        sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        vs, fs = self.parts.setdefault(material, ([], []))
        o = len(vs)
        for (x, y, z) in ((-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
                          (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)):
            vs.append((cx + x * c - y * s, cy + x * s + y * c, cz + z))
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            fs.append(tuple(o + i for i in f))

    def cone(self, center, r0, r1, h, material, sides=7, rot=0.0):
        """Frustum (r1=0: cone) standing on center (bottom centre)."""
        cx, cy, cz = center
        vs, fs = self.parts.setdefault(material, ([], []))
        o = len(vs)
        for k in range(sides):
            a = rot + 2 * math.pi * k / sides
            vs.append((cx + r0 * math.cos(a), cy + r0 * math.sin(a), cz))
        top = []
        if r1 > 1e-4:
            for k in range(sides):
                a = rot + 2 * math.pi * k / sides
                vs.append((cx + r1 * math.cos(a), cy + r1 * math.sin(a), cz + h))
            for k in range(sides):
                k2 = (k + 1) % sides
                fs.append((o + k, o + k2, o + sides + k2, o + sides + k))
            fs.append(tuple(o + sides + k for k in range(sides)))
        else:
            vs.append((cx, cy, cz + h))
            for k in range(sides):
                fs.append((o + k, o + (k + 1) % sides, o + sides))
        fs.append(tuple(o + k for k in reversed(range(sides))))

    def build(self, shadows=True):
        obs = []
        for m, (vs, fs) in self.parts.items():
            me = bpy.data.meshes.new(self.name)
            me.from_pydata(vs, [], fs)
            me.materials.append(m)
            me.update()
            ob = _link(bpy.data.objects.new(self.name, me))
            if not shadows:
                ob.visible_shadow = False
            obs.append(ob)
        return obs


def plane(name, x0, y0, x1, y1, z, material):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    me.materials.append(material)
    return _link(bpy.data.objects.new(name, me))


# ------------------------------------------------------------------ baseplate texture

STUD_PITCH = 1.36  # studs between square centres: slap f10 floor rows give pitch/camera-height 0.38 with h 3.6


def _stud_images(px=256):
    """Colour + height for one tile of the Roblox 2022 baseplate: a lime plate with one inset rounded square
    (48 % of the pitch, corner radius 30 % of its half size), a dark-green groove ring around it, the square
    floor a touch lighter. Measured from slap f10/f45: plate (82,184,72), square (90,199,72), groove ~#2e8f2c."""
    import numpy as np
    y, x = np.mgrid[0:px, 0:px].astype(np.float32) / px
    cx, cy = x - 0.5, y - 0.5
    half, rad = 0.235, 0.075
    qx, qy = np.abs(cx) - (half - rad), np.abs(cy) - (half - rad)
    d = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - rad
    plate = np.array(hexcol("#58bb47")[:3], np.float32)
    floor = np.array(hexcol("#5fc44c")[:3], np.float32)
    groove = np.array(hexcol("#17681a")[:3], np.float32)
    inside = np.clip(0.5 - d / 0.006, 0, 1)[..., None]
    col = floor * inside + plate * (1 - inside)
    ring = np.exp(-((d + 0.011) / 0.019) ** 2)[..., None]          # groove just inside the edge
    col = col * (1 - ring) + groove * ring
    halo = (np.exp(-np.maximum(d, 0) / 0.03) * (d > 0))[..., None]  # soft shade on the plate around the edge
    col = col * (1 - 0.12 * halo)
    # height: plate 1, recess 0 with a short rounded wall
    h = np.clip((d + 0.012) / 0.024, 0, 1)
    h = h * h * (3 - 2 * h)
    rgba = np.concatenate([col, np.ones_like(col[..., :1])], -1)
    img = bpy.data.images.new("stud_col", px, px, alpha=False, float_buffer=True)
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    himg = bpy.data.images.new("stud_h", px, px, alpha=False, float_buffer=True)
    hh = np.repeat(h[..., None], 3, -1)
    himg.pixels.foreach_set(np.concatenate([hh, np.ones_like(hh[..., :1])], -1).astype(np.float32).ravel())
    try:
        himg.colorspace_settings.name = "Non-Color"
    except Exception:
        pass
    img.update()
    himg.update()
    return img, himg


def baseplate(size=1600.0, pitch=STUD_PITCH):
    ob = plane("baseplate", -size / 2, -size / 2, size / 2, size / 2, 0, bpy.data.materials.new("baseplate"))
    m = ob.data.materials[0]
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.62
    try:
        b.inputs["Specular IOR Level"].default_value = 0.3
    except KeyError:
        pass
    col, hgt = _stud_images()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / pitch, 1 / pitch, 1)
    mp.inputs["Location"].default_value = (0.5, 0.5, 0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = col
    tx.interpolation = "Smart"
    th = nt.nodes.new("ShaderNodeTexImage")
    th.image = hgt
    th.interpolation = "Smart"
    for t in (tx, th):
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.05
    nt.links.new(th.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    return ob


# ------------------------------------------------------------------ procedural ground materials


def _noise_mat(name, c1, c2, scale=40.0, rough=0.85, speck=None, speck_scale=260.0, bump=0.0, detail=4.0):
    """Two-colour noise material (concrete, asphalt, lawn, mulch); optional dark speckles and bump."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Specular IOR Level"].default_value = 0.25
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale / 100.0
    nz.inputs["Detail"].default_value = detail
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = hexcol(c1)
    ramp.color_ramp.elements[1].position = 0.65
    ramp.color_ramp.elements[1].color = hexcol(c2)
    nt.links.new(nz.outputs["Fac"], ramp.inputs[0])
    col = ramp.outputs[0]
    if speck:
        vz = nt.nodes.new("ShaderNodeTexNoise")
        vz.inputs["Scale"].default_value = speck_scale / 100.0 * 10
        vz.inputs["Detail"].default_value = 2.0
        nt.links.new(tc.outputs["Object"], vz.inputs["Vector"])
        r2 = nt.nodes.new("ShaderNodeValToRGB")
        r2.color_ramp.elements[0].position = 0.3
        r2.color_ramp.elements[0].color = (1, 1, 1, 1)
        r2.color_ramp.elements[1].position = 0.36
        r2.color_ramp.elements[1].color = (0, 0, 0, 1)
        nt.links.new(vz.outputs["Fac"], r2.inputs[0])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(r2.outputs[0], mix.inputs[0])
        nt.links.new(col, mix.inputs[6])
        mix.inputs[7].default_value = hexcol(speck)
        col = mix.outputs[2]
    nt.links.new(col, b.inputs["Base Color"])
    if bump:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.02
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


TEX = os.path.join(ROOT, "assets", "textures")


def tex_mat(name, kind, tile=10.0, tint="#ffffff", tint_mix=0.0, bright=1.0, rough=0.85, normal=0.6,
            rough_range=None, spec=0.25):
    """Image-textured ground (assets/textures/<kind>_col.jpg + _nrm.jpg), with optional procedural PBR roughness."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    try:
        b.inputs["Specular IOR Level"].default_value = spec
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / tile, 1.0 / tile, 1.0 / tile)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    col = nt.nodes.new("ShaderNodeTexImage")
    col.image = bpy.data.images.load(os.path.join(TEX, kind + "_col.jpg"), check_existing=True)
    nt.links.new(mp.outputs["Vector"], col.inputs["Vector"])
    out = col.outputs["Color"]
    if tint_mix > 0:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "COLOR"
        mix.inputs[0].default_value = tint_mix
        nt.links.new(out, mix.inputs[6])
        mix.inputs[7].default_value = hexcol(tint)
        out = mix.outputs[2]
    if abs(bright - 1.0) > 1e-3:
        bc = nt.nodes.new("ShaderNodeBrightContrast")
        bc.inputs["Bright"].default_value = bright - 1.0
        nt.links.new(out, bc.inputs["Color"])
        out = bc.outputs["Color"]
    nt.links.new(out, b.inputs["Base Color"])

    if rough_range is not None:
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(col.outputs["Color"], bw.inputs["Color"])
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 0.35
        nz.inputs["Detail"].default_value = 2.0
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        mix_r = nt.nodes.new("ShaderNodeMix")
        mix_r.data_type = "FLOAT"
        mix_r.inputs[0].default_value = 0.35
        nt.links.new(bw.outputs["Val"], mix_r.inputs[2])
        nt.links.new(nz.outputs["Fac"], mix_r.inputs[3])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.clamp = True
        mr.inputs["From Min"].default_value = 0.15
        mr.inputs["From Max"].default_value = 0.85
        # Darker crevices/grout -> rougher (r_high); smooth sunlit highlights -> lower roughness (r_low)
        mr.inputs["To Min"].default_value = rough_range[1]
        mr.inputs["To Max"].default_value = rough_range[0]
        nt.links.new(mix_r.outputs[0], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])

    np_ = os.path.join(TEX, kind + "_nrm.jpg")
    if normal and os.path.exists(np_):
        nm = nt.nodes.new("ShaderNodeTexImage")
        nm.image = bpy.data.images.load(np_, check_existing=True)
        nm.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], nm.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal
        nt.links.new(nm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], b.inputs["Normal"])
    return m


def grass_mat(name="grass"):
    return tex_mat(name, "grass", tile=9.0, tint="#7fd13b", tint_mix=0.5, bright=1.28,
                   rough=0.88, normal=0.8, rough_range=(0.85, 0.92), spec=0.18)


def concrete_mat(name="concrete", tint="#c9c5cf"):
    return tex_mat(name, "concrete", tile=12.0, tint=tint, tint_mix=0.25, bright=1.0,
                   rough=0.84, normal=0.5, rough_range=(0.78, 0.88), spec=0.28)


def asphalt_mat(name="asphalt"):
    return tex_mat(name, "asphalt", tile=10.0, tint="#44444c", tint_mix=0.2, bright=1.0,
                   rough=0.73, normal=0.5, rough_range=(0.65, 0.80), spec=0.35)


def _brick_mat(name="brick", c1="#a66a5c", c2="#97604f", mortar="#d4c6c0", scale=1.7):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.85
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    # bricks on vertical faces: use (x + y, z) so walls facing either axis get bricks
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["X"], add.inputs[0])
    nt.links.new(sep.outputs["Y"], add.inputs[1])
    nt.links.new(add.outputs[0], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    nt.links.new(comb.outputs[0], mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = hexcol(c1)
    br.inputs["Color2"].default_value = hexcol(c2)
    br.inputs["Mortar"].default_value = hexcol(mortar)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.035
    br.inputs["Brick Width"].default_value = 1.1
    br.inputs["Row Height"].default_value = 0.42
    br.offset = 0.5
    nt.links.new(mp.outputs["Vector"], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.35
    bp.inputs["Distance"].default_value = 0.03
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


# ------------------------------------------------------------------ sky / lights


def sky(scene, kind, lk):
    """World: the camera sees a painted skybox (gradient + clouds, or navy + 4-point stars); everything else is lit
    by a flat ambient colour (blue-violet: that is what tints the shadows)."""
    w = bpy.data.worlds.new("sky")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nrm = nt.nodes.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    L(tc.outputs["Generated"], nrm.inputs[0])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(nrm.outputs[0], sep.inputs[0])

    def math(op, a, b=None, v=None):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[0]

    def ramp(fac, stops):
        r = nt.nodes.new("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for e, (p, c) in zip(els, stops):
            e.position = p
            e.color = hexcol(c)
        L(fac, r.inputs[0])
        return r.outputs[0]

    def mixc(fac, a, b, blend="MIX"):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        for i, x in ((0, fac), (6, a), (7, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            elif isinstance(x, tuple):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[2]

    z = sep.outputs["Z"]
    # dome projection for clouds / stars: p = xy / (z + 0.12)
    zc = math("ADD", z, 0.12)
    zc = math("MAXIMUM", zc, 0.02)
    px = math("DIVIDE", sep.outputs["X"], zc)
    py = math("DIVIDE", sep.outputs["Y"], zc)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    L(px, comb.inputs["X"])
    L(py, comb.inputs["Y"])
    dome = comb.outputs[0]
    if kind == "night":
        col = ramp(z, [(0.0, "#0f2029"), (0.06, "#08141f"), (0.3, "#040c16"), (1.0, "#02060c")])
        # big sparse grey 4-point stars + a few small dots
        rot = nt.nodes.new("ShaderNodeVectorRotate")
        rot.rotation_type = "Z_AXIS"
        rot.inputs["Angle"].default_value = math_rad(17)
        L(dome, rot.inputs["Vector"])
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.voronoi_dimensions = "2D"
        vor.inputs["Scale"].default_value = 1.5
        vor.inputs["Randomness"].default_value = 0.7
        L(rot.outputs[0], vor.inputs["Vector"])
        d = nt.nodes.new("ShaderNodeVectorMath")
        d.operation = "SUBTRACT"
        L(rot.outputs[0], d.inputs[0])
        L(vor.outputs["Position"], d.inputs[1])
        ds = nt.nodes.new("ShaderNodeSeparateXYZ")
        L(d.outputs[0], ds.inputs[0])
        ax = math("POWER", math("ABSOLUTE", ds.outputs["X"]), 0.5)
        ay = math("POWER", math("ABSOLUTE", ds.outputs["Y"]), 0.5)
        astro = math("ADD", ax, ay)                     # astroid-like: small along the axes -> 4 points
        star = math("SUBTRACT", 1.0, math("DIVIDE", astro, 0.42))
        star = math("MAXIMUM", star, 0.0)
        star = math("POWER", star, 1.6)
        # keep only ~35 % of cells, random brightness
        cs = nt.nodes.new("ShaderNodeSeparateColor")
        L(vor.outputs["Color"], cs.inputs[0])
        keep = math("GREATER_THAN", cs.outputs[0], 0.78)
        star = math("MULTIPLY", star, keep)
        star = math("MULTIPLY", star, math("ADD", 0.45, math("MULTIPLY", cs.outputs[1], 0.5)))
        above = math("GREATER_THAN", z, 0.06)
        star = math("MULTIPLY", star, above)
        col = mixc(star, col, hexcol("#8a90b8"))
        # tiny dots
        vor2 = nt.nodes.new("ShaderNodeTexVoronoi")
        vor2.voronoi_dimensions = "2D"
        vor2.inputs["Scale"].default_value = 14.0
        L(dome, vor2.inputs["Vector"])
        dot = math("LESS_THAN", vor2.outputs["Distance"], 0.035)
        cs2 = nt.nodes.new("ShaderNodeSeparateColor")
        L(vor2.outputs["Color"], cs2.inputs[0])
        dot = math("MULTIPLY", dot, math("GREATER_THAN", cs2.outputs[0], 0.7))
        dot = math("MULTIPLY", dot, math("MULTIPLY", above, 0.0))
        col = mixc(dot, col, hexcol("#9aa0c8"))
    else:
        col = ramp(z, lk.get("sky") or [(0.0, "#cfe9f6"), (0.06, "#a9d6f6"), (0.25, "#5aa6f2"), (0.7, "#2a78e6")])
        # cumulus: fbm noise on the dome, thresholded, with a slightly grey-blue underside
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.noise_dimensions = "3D"
        nz.inputs["Scale"].default_value = 0.9
        nz.inputs["Detail"].default_value = 7.0
        nz.inputs["Roughness"].default_value = 0.58
        L(dome, nz.inputs["Vector"])
        cov = ramp(nz.outputs["Fac"], [(0.48, "#000000"), (0.62, "#ffffff")])
        cs = nt.nodes.new("ShaderNodeSeparateColor")
        L(cov, cs.inputs[0])
        cloud = cs.outputs[0]
        fade = math("MULTIPLY", math("SUBTRACT", z, 0.015), 9.0)
        fade = math("MINIMUM", math("MAXIMUM", fade, 0.0), 1.0)
        cloud = math("MULTIPLY", cloud, fade)
        shade = ramp(nz.outputs["Fac"], lk.get("clouds") or [(0.5, "#c8d6ea"), (0.75, "#ffffff")])
        col = mixc(math("MULTIPLY", cloud, 0.95), col, shade)
    cam_bg = nt.nodes.new("ShaderNodeBackground")
    cam_bg.inputs["Strength"].default_value = 1.0
    L(col, cam_bg.inputs["Color"])
    amb = lk["ambient"]
    light_bg = nt.nodes.new("ShaderNodeBackground")
    light_bg.inputs["Color"].default_value = hexcol(amb["color"])
    light_bg.inputs["Strength"].default_value = amb["strength"]
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    L(lp.outputs["Is Camera Ray"], mix.inputs[0])
    L(light_bg.outputs[0], mix.inputs[1])
    L(cam_bg.outputs[0], mix.inputs[2])
    L(mix.outputs[0], out.inputs["Surface"])
    return w


def math_rad(d):
    return math.radians(d)


def sun(energy=2.75, elev=52, az=-38, color="#fff1dc", angle=2.0, shadow=True):
    """az in camera terms: 0 = behind the default camera (+y side), negative = screen-left (+x)."""
    s = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    s.data.energy = energy
    s.data.angle = math.radians(angle)
    s.data.color = hexcol(color)[:3]
    s.data.use_shadow = shadow
    a, e = math.radians(az), math.radians(elev)
    d = Vector((-math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    s.rotation_mode = "QUATERNION"
    s.rotation_quaternion = d.to_track_quat("Z", "Y")
    try:
        s.data.shadow_maximum_resolution = 0.02
    except Exception:
        pass
    _link(s)
    return s


def point(loc, color, energy=300.0, radius=0.5):
    L = bpy.data.lights.new("glow", "POINT")
    L.energy = energy
    L.color = hexcol(color)[:3]
    L.shadow_soft_size = radius
    ob = _link(bpy.data.objects.new("glow", L))
    ob.location = loc
    return ob


# ------------------------------------------------------------------ haze


def apply_haze(lk):
    """Distance haze baked into every set material (not actors, not effects): mix toward the haze colour by
    view distance, f = max * (1 - exp(-(d - start) / scale)). Cheap, anti-aliased, leaves the skybox alone."""
    hz = lk.get("haze")
    if not hz:
        return
    for m in list(bpy.data.materials):
        if not m.use_nodes or m.get("no_haze") or m.get("hazed"):
            continue
        nt = m.node_tree
        outs = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"]
        if not outs or not outs[0].inputs["Surface"].is_linked:
            continue
        o = outs[0]
        src = o.inputs["Surface"].links[0].from_socket
        cam = nt.nodes.new("ShaderNodeCameraData")
        n1 = nt.nodes.new("ShaderNodeMath")
        n1.operation = "SUBTRACT"
        nt.links.new(cam.outputs["View Distance"], n1.inputs[0])
        n1.inputs[1].default_value = hz["start"]
        n2 = nt.nodes.new("ShaderNodeMath")
        n2.operation = "MULTIPLY"
        nt.links.new(n1.outputs[0], n2.inputs[0])
        n2.inputs[1].default_value = -1.0 / hz["scale"]
        n3 = nt.nodes.new("ShaderNodeMath")
        n3.operation = "MINIMUM"
        nt.links.new(n2.outputs[0], n3.inputs[0])
        n3.inputs[1].default_value = 0.0
        n4 = nt.nodes.new("ShaderNodeMath")
        n4.operation = "EXPONENT"
        nt.links.new(n3.outputs[0], n4.inputs[0])
        n5 = nt.nodes.new("ShaderNodeMath")
        n5.operation = "MULTIPLY_ADD"     # (exp * -max) + max
        nt.links.new(n4.outputs[0], n5.inputs[0])
        n5.inputs[1].default_value = -hz["max"]
        n5.inputs[2].default_value = hz["max"]
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = hexcol(hz["color"])
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(n5.outputs[0], mix.inputs[0])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], o.inputs["Surface"])
        m["hazed"] = True


# ------------------------------------------------------------------ dressing


def voxel_pine(B, x, y, s, leaf, trunk, steps=5, rot=0.0):
    """Blocky stepped pine (slap video): a square trunk and 5 stacked square slabs getting narrower."""
    B.box((x, y, 2.0 * s), (1.6 * s, 1.6 * s, 4.0 * s), trunk, rot)
    w0, hstep = 9.0, 2.2
    for i in range(steps):
        w = w0 * (1 - i / (steps + 0.6))
        B.box((x, y, (3.2 + hstep * (i + 0.5)) * s), (w * s, w * s, hstep * s), leaf, rot)
    B.box((x, y, (3.2 + hstep * steps + 0.8) * s), (1.4 * s, 1.4 * s, 1.6 * s), leaf, rot)


def lowpoly_pine(B, x, y, s, leaf, trunk, rot=0.0):
    """Low-poly suburban pine (groceries video): 3 stacked 7-sided cones on a short trunk."""
    B.cone((x, y, 0), 0.45 * s, 0.38 * s, 2.0 * s, trunk, 6, rot)
    for i, (r, z0, h) in enumerate(((2.9, 1.6, 4.2), (2.3, 3.8, 3.8), (1.6, 5.9, 3.6))):
        B.cone((x, y, z0 * s), r * s, 0.0, h * s, leaf, 7, rot + i * 0.4)


def stepped_wall(B, x0, y, length, base_h, material, depth=4.0, yaw=0.0, rng=None, w=(2.5, 4.5)):
    """Row of tall blocks of varying height side by side (the lavender pillars in the slap video)."""
    rng = rng or random.Random(1)
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    u = 0.0
    while u < length:
        bw = rng.uniform(*w)
        h = base_h * rng.uniform(0.55, 1.25)
        cx, cy = x0 + c * (u + bw / 2), y + s * (u + bw / 2)
        B.box((cx, cy, h / 2), (bw, depth * rng.uniform(0.8, 1.2), h), material, yaw)
        u += bw


def ring(rng, r0, r1, n, fn, a0=0.0, a1=2 * math.pi):
    for i in range(n):
        a = rng.uniform(a0, a1)
        r = rng.uniform(r0, r1)
        fn(math.cos(a) * r, math.sin(a) * r, i)


def _clear(x, y, r=14.0):
    """Keep the acting area (origin) free."""
    return math.hypot(x, y) > r


def _behind_ok(x, y):
    """Near dressing must not stand between the default camera (+y, up to ~40 studs out) and the actors."""
    return _lane_ok(x, y, 16.0, 22.0)


def _lane_ok(x, y, half=9.0, r0=22.0):
    """Outside the action radius and outside a lane toward the default camera (+y, az 0)."""
    if math.hypot(x, y) < r0:
        return False
    return not (y > 0 and abs(x) < half + 0.15 * y)


def _midground(B, rng, night):
    """Small Roblox builds between the action and the tree wall: little block houses with pyramid roofs, crate
    stacks, low walls, lamp posts, a spawn pad."""
    if night:
        wallc = [mat("mg_wall%d" % i, c, 0.7) for i, c in enumerate(("#8e88c4", "#7a76a8", "#a69ee0"))]
        roofc = [mat("mg_roof%d" % i, c, 0.7) for i, c in enumerate(("#5a3a6a", "#3a4a6a"))]
    else:
        wallc = [mat("mg_wall%d" % i, c, 0.7) for i, c in enumerate(("#f5f0e6", "#f2c14e", "#7cc3e8", "#e8a0b4",
                                                                      "#b9b5d9"))]
        roofc = [mat("mg_roof%d" % i, c, 0.7) for i, c in enumerate(("#c4473a", "#3b6fb6", "#6b4630"))]
    crate = mat("mg_crate", "#a8743e" if not night else "#7a5a3e", 0.8)
    stone = mat("mg_stone", "#a3a2a5" if not night else "#6e6c88", 0.75)
    lamp = emit_mat("mg_lamp", "#ffe2a0" if not night else "#ff9ae8", 4.0)
    placed = []

    def spot(r0, r1, pad):
        for _ in range(60):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(r0, r1)
            x, y = math.cos(a) * r, math.sin(a) * r
            if not _lane_ok(x, y):
                continue
            if 0 < x < 50 and -40 < y < -22:
                continue
            if all(math.hypot(x - px, y - py) > pad + pp for px, py, pp in placed):
                placed.append((x, y, pad))
                return x, y
        return None

    for i in range(7):                      # block houses
        p = spot(28, 58, 7)
        if not p:
            continue
        x, y = p
        w, d, h = rng.uniform(7, 11), rng.uniform(7, 10), rng.uniform(5, 7)
        yaw = rng.choice((0, 15, 30, 45, 60, 90))
        B.box((x, y, h / 2), (w, d, h), rng.choice(wallc), yaw)
        B.cone((x, y, h), max(w, d) * 0.78, 0.0, rng.uniform(3, 4.5), rng.choice(roofc), 4,
               math.radians(yaw + 45))
        B.box((x, y, 1.6), (1.8, d + 0.1, 3.2), stone, yaw)          # door strip
    for i in range(8):                      # crate stacks
        p = spot(23, 50, 3)
        if not p:
            continue
        x, y = p
        for k in range(rng.randint(2, 4)):
            B.box((x + rng.uniform(-1.2, 1.2), y + rng.uniform(-1.2, 1.2), 1.0 + 2.0 * (k // 2)), (2, 2, 2), crate,
                  rng.uniform(0, 90))
    for i in range(6):                      # low walls
        p = spot(24, 55, 5)
        if not p:
            continue
        x, y = p
        B.box((x, y, 1.0), (rng.uniform(7, 12), 1.0, 2.0), stone, rng.uniform(0, 180))
    for i in range(8):                      # lamp posts
        p = spot(23, 55, 2)
        if not p:
            continue
        x, y = p
        B.box((x, y, 4.0), (0.45, 0.45, 8.0), stone)
        B.box((x, y, 8.4), (1.0, 1.0, 1.0), lamp)
    p = spot(24, 40, 5)                     # spawn pad
    if p:
        B.box((p[0], p[1], 0.2), (6, 6, 0.4), stone)


def _models():
    sys.path.insert(0, os.path.join(ROOT, "blender"))
    import props as rbx_props   # blender/props.py: converted Roblox models (reused, not modified)
    return rbx_props


# ------------------------------------------------------------------ sets


def _baseplate_set(rng, night):
    bp = baseplate()
    if night:
        bp.data.materials[0]["no_haze"] = True     # slap: the lime floor stays bright to the horizon
    B = Batch("set")
    if night:
        leaf, trunk = mat("leaf", "#2c3e37", 0.85), mat("trunk", "#6a1c24", 0.8)
        pillar, pillar2 = mat("pillar", "#a69ee0", 0.7), mat("pillar2", "#8e88c4", 0.7)
    else:
        leaf, trunk = mat("leaf", "#3f9c3c", 0.8), mat("trunk", "#6b4630", 0.8)
        pillar, pillar2 = mat("pillar", "#b9b5d9", 0.7), mat("pillar2", "#a3a2a5", 0.7)
    # a wall of stepped pillars on screen-left (+x) and behind-left, like the slap arena
    stepped_wall(B, 9.0, -30.0, 34.0, 16.0, pillar, depth=6.0, yaw=0, rng=rng, w=(4.0, 8.0))
    stepped_wall(B, 44.0, -30.0, 40.0, 18.0, pillar2, depth=6.0, yaw=90, rng=rng, w=(4.0, 8.0))
    stepped_wall(B, -40.0, 60.0, 50.0, 18.0, pillar, depth=6.0, yaw=-60, rng=rng, w=(4.0, 8.0))
    stepped_wall(B, -70.0, -50.0, 40.0, 22.0, pillar2, depth=6.0, yaw=20, rng=rng, w=(4.0, 8.0))
    # mid-ground 24-60 studs (clear 22-stud radius around the action, a narrow lane toward the default camera):
    # voxel pines + small Roblox builds, so wides and cameras 30-45 studs out never see bare floor
    for i in range(46):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(26, 60) if i < 30 else rng.uniform(60, 92)
        x, y = math.cos(a) * r, math.sin(a) * r
        if 0 < x < 50 and -40 < y < -6:
            continue            # leave the pillar wall readable (screen-left of the default camera)
        if not _lane_ok(x, y, 11.0):
            continue
        voxel_pine(B, x, y, rng.uniform(1.1, 1.9), leaf, trunk, rot=rng.uniform(-0.3, 0.3))
    _midground(B, rng, night)
    for i in range(90):         # far ring (hazed): fills the horizon everywhere
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(95, 220)
        voxel_pine(B, math.cos(a) * r, math.sin(a) * r, rng.uniform(2.0, 3.6), leaf, trunk)
    if not night:
        cols = ["#f2c14e", "#e86a5c", "#7cc3e8", "#b58be0", "#f5f0e6", "#8fd18b"]
        cm = [mat("bldg%d" % i, c, 0.7) for i, c in enumerate(cols)]
        for i in range(26):
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(140, 260)
            B.box((math.cos(a) * r, math.sin(a) * r, 0), (rng.uniform(12, 26), rng.uniform(12, 26),
                                                          2 * rng.uniform(14, 40)), rng.choice(cm), rng.uniform(0, 90))
    B.build()
    if night:
        # neon glows: a pink gem + magenta lamps that tint the floor (Future-style local lights)
        gem = emit_mat("gem", "#ff4fd8", 6.0)
        for (x, y) in ((-14.0, -16.0), (18.0, 22.0), (-26.0, 10.0)):
            g = box("gem", (x, y, 1.4), (0.9, 0.9, 1.3), gem, yaw=45, bevel=0)
            g.rotation_euler[0] = math.radians(45)
            g.visible_shadow = False
            point((x, y, 1.6), "#ff5ae0", 900.0, 0.3)


class _Proto:
    """Reusable multi-material mesh builder for fast EEVEE instancing."""

    def __init__(self, name):
        self.name = name
        self.parts = {}   # material -> (verts, faces, smooth)

    def _buf(self, m, smooth=False):
        return self.parts.setdefault(m, ([], [], smooth))

    def box(self, center, size, material, yaw=0.0, pitch=0.0, roll=0.0, smooth=False):
        cx, cy, cz = center
        sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
        vs, fs, _ = self._buf(material, smooth)
        o = len(vs)
        eul = Vector((0.0, 0.0, 0.0))
        from mathutils import Euler
        R = Euler((math.radians(roll), math.radians(pitch), math.radians(yaw)), "XYZ").to_matrix()
        for x, y, z in ((-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
                        (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)):
            p = R @ Vector((x, y, z))
            vs.append((cx + p.x, cy + p.y, cz + p.z))
        for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            fs.append(tuple(o + i for i in f))

    def wedge_x(self, cx, cy, z0, w, d, rise, material):
        """Gable triangular prism extruded along Y (depth d), pitched symmetrically across X width w."""
        vs, fs, _ = self._buf(material, False)
        o = len(vs)
        hw, hd = w / 2.0, d / 2.0
        pts = [
            (cx - hw, cy - hd, z0), (cx + hw, cy - hd, z0), (cx, cy - hd, z0 + rise),
            (cx - hw, cy + hd, z0), (cx + hw, cy + hd, z0), (cx, cy + hd, z0 + rise),
        ]
        vs.extend(pts)
        fs.extend([
            (o + 0, o + 1, o + 2),
            (o + 5, o + 4, o + 3),
            (o + 0, o + 3, o + 4, o + 1),
            (o + 1, o + 4, o + 5, o + 2),
            (o + 2, o + 5, o + 3, o + 0),
        ])

    def wedge_y(self, cx, cy, z0, w, d, rise, material):
        """Gable triangular prism extruded along X (width w), pitched symmetrically across Y depth d."""
        vs, fs, _ = self._buf(material, False)
        o = len(vs)
        hw, hd = w / 2.0, d / 2.0
        pts = [
            (cx - hw, cy - hd, z0), (cx - hw, cy + hd, z0), (cx - hw, cy, z0 + rise),
            (cx + hw, cy - hd, z0), (cx + hw, cy + hd, z0), (cx + hw, cy, z0 + rise),
        ]
        vs.extend(pts)
        fs.extend([
            (o + 0, o + 2, o + 1),
            (o + 3, o + 4, o + 5),
            (o + 0, o + 1, o + 4, o + 3),
            (o + 1, o + 2, o + 5, o + 4),
            (o + 2, o + 0, o + 3, o + 5),
        ])

    def cyl(self, p0, p1, r0, r1, material, sides=8, smooth=True, cap=True):
        """Tapered tube between arbitrary 3D points p0 and p1."""
        vs, fs, _ = self._buf(material, smooth)
        a0, a1 = Vector(p0), Vector(p1)
        ax = a1 - a0
        if ax.length < 1e-6:
            return
        zdir = ax.normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(zdir.z) < 0.95 else Vector((1.0, 0.0, 0.0))
        xdir = zdir.cross(up).normalized()
        ydir = zdir.cross(xdir).normalized()
        o = len(vs)
        for pt, r in ((a0, r0), (a1, r1)):
            for k in range(sides):
                ang = 2.0 * math.pi * k / sides
                off = (xdir * math.cos(ang) + ydir * math.sin(ang)) * r
                p = pt + off
                vs.append((p.x, p.y, p.z))
        for k in range(sides):
            k2 = (k + 1) % sides
            fs.append((o + k, o + k2, o + sides + k2, o + sides + k))
        if cap:
            fs.append(tuple(o + k for k in reversed(range(sides))))
            fs.append(tuple(o + sides + k for k in range(sides)))

    def lobe(self, center, radii, material, seed=0, amp=0.14, subdiv=2):
        """Organic softly sculpted foliage lobe using smoothed icosphere."""
        import bmesh
        vs, fs, _ = self._buf(material, True)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
        cx, cy, cz = center
        rx, ry, rz = radii
        o = len(vs)
        for v in bm.verts:
            co = v.co
            wob = 1.0 + amp * (
                math.sin(co.x * 3.1 + seed * 1.7) * math.cos(co.y * 2.7 - seed)
                + 0.5 * math.sin(co.z * 3.9 + seed * 2.3)
            )
            vs.append((cx + co.x * rx * wob, cy + co.y * ry * wob, cz + co.z * rz * wob))
        for f in bm.faces:
            fs.append(tuple(o + v.index for v in f.verts))
        bm.free()

    def build_meshes(self):
        meshes = []
        for idx, (m, (vs, fs, sm)) in enumerate(self.parts.items()):
            me = bpy.data.meshes.new(f"{self.name}_{idx}")
            me.from_pydata(vs, [], fs)
            me.materials.append(m)
            if sm:
                for p in me.polygons:
                    p.use_smooth = True
            me.update()
            meshes.append(me)
        return meshes


def _place_proto(meshes, loc, yaw=0.0, scale=1.0, shadows=True, name="inst"):
    obs = []
    rz = math.radians(yaw)
    for me in meshes:
        ob = _link(bpy.data.objects.new(name, me))
        ob.location = loc
        ob.rotation_euler = (0.0, 0.0, rz)
        ob.scale = (scale, scale, scale)
        if not shadows:
            ob.visible_shadow = False
        obs.append(ob)
    return obs


def _scale_hex(h, mult=1.0):
    h = h.lstrip("#")
    vals = [max(0, min(255, int(round(int(h[i:i + 2], 16) * mult)))) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(vals)


def _pbr_stucco_mat(name, color_hex, rough_min=0.76, rough_max=0.88, bump=0.075):
    """Bright sunlit anime painted stucco: fine plaster micro-noise, roughness 0.76-0.88, subtle corner AO."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    try:
        b.inputs["Specular IOR Level"].default_value = 0.24
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 11.0
    nz.inputs["Detail"].default_value = 4.5
    nz.inputs["Roughness"].default_value = 0.55
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])

    # Tiny +-3% plaster brightness variation so sunlit walls stay bright & clean
    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs[0].default_value = 0.08
    mix_col.inputs[6].default_value = hexcol(color_hex)
    mix_col.inputs[7].default_value = hexcol(_scale_hex(color_hex, 0.91))
    nt.links.new(nz.outputs["Fac"], mix_col.inputs[0])

    # Subtle Ambient Occlusion corner darkening (corners ~84% brightness)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 4
    ao.only_local = True
    ao.inputs["Distance"].default_value = 1.8
    ao_mr = nt.nodes.new("ShaderNodeMapRange")
    ao_mr.clamp = True
    ao_mr.inputs["From Min"].default_value = 0.0
    ao_mr.inputs["From Max"].default_value = 1.0
    ao_mr.inputs["To Min"].default_value = 0.82
    ao_mr.inputs["To Max"].default_value = 1.0
    nt.links.new(ao.outputs["AO"], ao_mr.inputs["Value"])

    ao_tint = nt.nodes.new("ShaderNodeMix")
    ao_tint.data_type = "RGBA"
    ao_tint.blend_type = "MULTIPLY"
    ao_tint.inputs[0].default_value = 1.0
    nt.links.new(mix_col.outputs[2], ao_tint.inputs[6])
    # Cool sunlit corner tint factor
    comb_ao = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(ao_mr.outputs["Result"], comb_ao.inputs["Red"])
    nt.links.new(ao_mr.outputs["Result"], comb_ao.inputs["Green"])
    nt.links.new(ao_mr.outputs["Result"], comb_ao.inputs["Blue"])
    nt.links.new(comb_ao.outputs["Color"], ao_tint.inputs[7])
    nt.links.new(ao_tint.outputs[2], b.inputs["Base Color"])

    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.clamp = True
    rmap.inputs["To Min"].default_value = rough_min
    rmap.inputs["To Max"].default_value = rough_max
    nt.links.new(nz.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], b.inputs["Roughness"])

    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = 0.02
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _pbr_roof_mat(name, color_hex, rough_min=0.50, rough_max=0.62, bump=0.22):
    """Procedural tile/shingle roof with per-tile subtle value shift, satin-matte roughness & stepped bump."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    try:
        b.inputs["Specular IOR Level"].default_value = 0.42
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    nt.links.new(sep.outputs["X"], add.inputs[0])
    nt.links.new(sep.outputs["Y"], add.inputs[1])
    mul_z = nt.nodes.new("ShaderNodeMath")
    mul_z.operation = "MULTIPLY"
    mul_z.inputs[1].default_value = 2.1
    nt.links.new(sep.outputs["Z"], mul_z.inputs[0])
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(add.outputs[0], comb.inputs["X"])
    nt.links.new(mul_z.outputs[0], comb.inputs["Y"])

    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = 0.5
    br.inputs["Scale"].default_value = 1.5
    br.inputs["Mortar Size"].default_value = 0.024
    br.inputs["Mortar Smooth"].default_value = 0.12
    br.inputs["Brick Width"].default_value = 0.92
    br.inputs["Row Height"].default_value = 0.46
    br.inputs["Color1"].default_value = hexcol(color_hex)
    br.inputs["Color2"].default_value = hexcol(_scale_hex(color_hex, 1.12))
    br.inputs["Mortar"].default_value = hexcol(_scale_hex(color_hex, 0.72))
    nt.links.new(comb.outputs[0], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])

    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 7.5
    nz.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.clamp = True
    rmap.inputs["To Min"].default_value = rough_min
    rmap.inputs["To Max"].default_value = rough_max
    nt.links.new(nz.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], b.inputs["Roughness"])

    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = 0.03
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _pbr_stone_mat(name, color_hex, rough_min=0.80, rough_max=0.90, bump=0.12):
    """Matte concrete/stone mineral grain (Noise + Voronoi), roughness 0.80-0.90, gentle bump."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    try:
        b.inputs["Specular IOR Level"].default_value = 0.24
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 4.2
    nz.inputs["Detail"].default_value = 5.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 14.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])

    grain = nt.nodes.new("ShaderNodeMix")
    grain.data_type = "FLOAT"
    grain.inputs[0].default_value = 0.35
    nt.links.new(nz.outputs["Fac"], grain.inputs[2])
    nt.links.new(vor.outputs["Distance"], grain.inputs[3])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs[6].default_value = hexcol(color_hex)
    mix_col.inputs[7].default_value = hexcol(_scale_hex(color_hex, 0.86))
    nt.links.new(grain.outputs[0], mix_col.inputs[0])
    nt.links.new(mix_col.outputs[2], b.inputs["Base Color"])

    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.clamp = True
    rmap.inputs["To Min"].default_value = rough_min
    rmap.inputs["To Max"].default_value = rough_max
    nt.links.new(grain.outputs[0], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], b.inputs["Roughness"])

    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = 0.02
    nt.links.new(grain.outputs[0], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _pbr_wood_mat(name, color_hex, rough_min=0.55, rough_max=0.70, bump=0.12, scale=4.5, band_dir="Z"):
    """Stretched Wave + Noise wood grain, directional bump & satin-to-matte roughness."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    try:
        b.inputs["Specular IOR Level"].default_value = 0.32
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.8, 1.8, 0.35)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = band_dir
    wv.inputs["Scale"].default_value = scale
    wv.inputs["Distortion"].default_value = 4.2
    wv.inputs["Detail"].default_value = 3.0
    nt.links.new(mp.outputs["Vector"], wv.inputs["Vector"])

    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale * 2.5
    nz.inputs["Detail"].default_value = 4.0
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])

    pat = nt.nodes.new("ShaderNodeMix")
    pat.data_type = "FLOAT"
    pat.inputs[0].default_value = 0.35
    nt.links.new(wv.outputs["Fac"], pat.inputs[2])
    nt.links.new(nz.outputs["Fac"], pat.inputs[3])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs[6].default_value = hexcol(color_hex)
    mix_col.inputs[7].default_value = hexcol(_scale_hex(color_hex, 0.80))
    nt.links.new(pat.outputs[0], mix_col.inputs[0])
    nt.links.new(mix_col.outputs[2], b.inputs["Base Color"])

    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.clamp = True
    rmap.inputs["To Min"].default_value = rough_min
    rmap.inputs["To Max"].default_value = rough_max
    nt.links.new(pat.outputs[0], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], b.inputs["Roughness"])

    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    bp.inputs["Distance"].default_value = 0.015
    nt.links.new(pat.outputs[0], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _pbr_glass_mat(name="anime_win_glass", color_hex="#18324e"):
    """Architectural deep sky-tinted dark-blue window glass (IOR 1.45, roughness 0.06-0.10, crisp sky glint)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexcol(color_hex)
    b.inputs["IOR"].default_value = 1.45
    b.inputs["Emission Color"].default_value = hexcol("#285585")
    b.inputs["Emission Strength"].default_value = 0.08
    try:
        b.inputs["Specular IOR Level"].default_value = 0.78
    except KeyError:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.8
    nz.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.clamp = True
    rmap.inputs["To Min"].default_value = 0.06
    rmap.inputs["To Max"].default_value = 0.10
    nt.links.new(nz.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], b.inputs["Roughness"])
    return m


def _pbr_metal_mat(name, color_hex, rough_min=0.28, rough_max=0.42, metallic=0.90):
    """True PBR brushed metal (Metallic 0.85-0.95, micro-roughness 0.28-0.42)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hexcol(color_hex)
    b.inputs["Metallic"].default_value = metallic
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 6.0, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 16.0
    nz.inputs["Detail"].default_value = 3.5
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])

    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.clamp = True
    rmap.inputs["To Min"].default_value = rough_min
    rmap.inputs["To Max"].default_value = rough_max
    nt.links.new(nz.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], b.inputs["Roughness"])

    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.04
    bp.inputs["Distance"].default_value = 0.01
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _pbr_trim_mat(name, color_hex):
    """Crisp satin-matte painted white architectural trim with subtle corner AO."""
    return _pbr_stucco_mat(name, color_hex, rough_min=0.48, rough_max=0.58, bump=0.03)


def _pbr_foliage_mat(name, c_bot, c_top, z0=4.2, z1=8.8, subsurface=0.20, sakura=False):
    """Stylized sunlit anime foliage/sakura PBR: Z gradient, painterly roughness 0.68-0.80, warm SSS."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    try:
        b.inputs["Specular IOR Level"].default_value = 0.22
        b.inputs["Subsurface Weight"].default_value = subsurface
        b.inputs["Subsurface Scale"].default_value = 0.14
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.65, 0.75) if sakura else (0.75, 1.0, 0.40)
    except KeyError:
        pass

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.4
    nz.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])

    # Softly perturb vertical gradient with large organic noise
    z_mr = nt.nodes.new("ShaderNodeMapRange")
    z_mr.clamp = True
    z_mr.inputs["From Min"].default_value = z0
    z_mr.inputs["From Max"].default_value = z1
    nt.links.new(sep.outputs["Z"], z_mr.inputs["Value"])

    g_mix = nt.nodes.new("ShaderNodeMix")
    g_mix.data_type = "FLOAT"
    g_mix.inputs[0].default_value = 0.25
    nt.links.new(z_mr.outputs["Result"], g_mix.inputs[2])
    nt.links.new(nz.outputs["Fac"], g_mix.inputs[3])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs[6].default_value = hexcol(c_bot)
    mix_col.inputs[7].default_value = hexcol(c_top)
    nt.links.new(g_mix.outputs[0], mix_col.inputs[0])
    nt.links.new(mix_col.outputs[2], b.inputs["Base Color"])

    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.clamp = True
    rmap.inputs["To Min"].default_value = 0.68
    rmap.inputs["To Max"].default_value = 0.80
    nt.links.new(nz.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], b.inputs["Roughness"])

    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.06
    bp.inputs["Distance"].default_value = 0.02
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def _anime_house_materials():
    """Shared PBR structural materials + 4 sunlit anime stucco/roof palettes."""
    palettes = [
        ("#f4efe6", "#33415c", "#9ea4ae", "#f8f8f6", "#b67247"),  # ivory + slate-blue
        ("#f7f3ea", "#b85d43", "#a6a29b", "#faf7f0", "#8c5336"),  # pale cream + warm terracotta
        ("#eaecef", "#2c3545", "#8e95a0", "#f5f6f8", "#a6683e"),  # warm gray-white + charcoal-navy
        ("#f3ede2", "#3d5a52", "#9a9b96", "#f7f5ef", "#9c5e3b"),  # warm sand + sage-slate
    ]
    shared = dict(
        glass=_pbr_glass_mat("anime_win_glass", "#18324e"),
        metal=_pbr_metal_mat("anime_metal", "#454c57", rough_min=0.28, rough_max=0.40, metallic=0.90),
        lantern=emit_mat("anime_porch_lantern", "#ffe3a8", strength=3.2),
        stoop=_pbr_stone_mat("anime_stoop", "#cac6ce", rough_min=0.80, rough_max=0.90, bump=0.11),
    )
    sets = []
    for i, (wall, roof, plinth, trim, door) in enumerate(palettes):
        sets.append(dict(
            wall=_pbr_stucco_mat(f"anime_wall_{i}", wall),
            roof=_pbr_roof_mat(f"anime_roof_{i}", roof),
            plinth=_pbr_stone_mat(f"anime_plinth_{i}", plinth),
            trim=_pbr_trim_mat(f"anime_trim_{i}", trim),
            door=_pbr_wood_mat(f"anime_door_{i}", door, rough_min=0.55, rough_max=0.68, bump=0.12),
            **shared,
        ))
    return sets


def _add_recessed_window(P, cx, cy, zc, w, h, yaw_deg, pal):
    """Recessed multi-pane window mounted cleanly outside wall face with glossy blue glass & mullions."""
    c, s = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    def pt(lx, ly, lz):
        return (cx + lx * c - ly * s, cy + lx * s + ly * c, zc + lz)
    # Recessed glossy dark-blue glass sitting cleanly outside wall surface (ly = +0.06)
    P.box(pt(0.0, 0.06, 0.0), (w - 0.50, 0.12, h - 0.50), pal["glass"], yaw=yaw_deg)
    # Outer white casing frame protruding past the glass (ly = 0..+0.34 -> 0.22-stud deep reveal!)
    fw = 0.28
    P.box(pt(-w / 2 + fw / 2, 0.17, 0.0), (fw, 0.34, h), pal["trim"], yaw=yaw_deg)
    P.box(pt(w / 2 - fw / 2, 0.17, 0.0), (fw, 0.34, h), pal["trim"], yaw=yaw_deg)
    P.box(pt(0.0, 0.17, h / 2 - fw / 2), (w, 0.34, fw), pal["trim"], yaw=yaw_deg)
    P.box(pt(0.0, 0.17, -h / 2 + fw / 2), (w, 0.34, fw), pal["trim"], yaw=yaw_deg)
    # Protruding lower sill ledge
    P.box(pt(0.0, 0.24, -h / 2 - 0.06), (w + 0.55, 0.50, 0.26), pal["trim"], yaw=yaw_deg)
    # Crisp vertical + horizontal mullions right in front of the glass (ly = +0.14)
    P.box(pt(0.0, 0.14, 0.0), (0.16, 0.12, h - 0.48), pal["trim"], yaw=yaw_deg)
    if w >= 5.2:
        P.box(pt(-w * 0.24, 0.14, 0.0), (0.14, 0.12, h - 0.48), pal["trim"], yaw=yaw_deg)
        P.box(pt(w * 0.24, 0.14, 0.0), (0.14, 0.12, h - 0.48), pal["trim"], yaw=yaw_deg)
    P.box(pt(0.0, 0.14, 0.12), (w - 0.48, 0.12, 0.14), pal["trim"], yaw=yaw_deg)


def _add_front_entry(P, cx, cy, pal):
    """Recessed warm cedar door (~1.35x Gojo height = 7.0 studs), stoop, awning, and lantern facing +Y."""
    # Concrete porch stoop extending outward (+Y)
    P.box((cx, cy + 1.45, 0.18), (5.4, 2.9, 0.36), pal["stoop"])
    # Cedar door mounted cleanly outside wall face, recessed inside thick white casing
    P.box((cx, cy + 0.08, 3.85), (3.5, 0.16, 7.0), pal["door"])
    P.box((cx - 0.45, cy + 0.16, 4.9), (1.1, 0.10, 1.5), pal["glass"])   # upper door pane
    P.box((cx + 1.30, cy + 0.22, 3.45), (0.18, 0.18, 0.48), pal["metal"])  # handle
    # Crisp outer door trim frame protruding out to cy + 0.38
    P.box((cx - 1.92, cy + 0.19, 3.85), (0.34, 0.38, 7.3), pal["trim"])
    P.box((cx + 1.92, cy + 0.19, 3.85), (0.34, 0.38, 7.3), pal["trim"])
    P.box((cx, cy + 0.19, 7.45), (4.18, 0.38, 0.36), pal["trim"])
    # Overhanging front porch awning (angled rooflet + trim fascia)
    P.box((cx, cy + 1.35, 8.15), (5.4, 2.6, 0.28), pal["roof"], pitch=0.0, roll=-12.0)
    P.box((cx, cy + 2.58, 7.86), (5.48, 0.22, 0.34), pal["trim"])
    for sx in (-2.2, 2.2):
        P.box((cx + sx, cy + 1.25, 7.65), (0.20, 2.2, 0.20), pal["metal"])
    # Warm-tinted porch lantern beside the door
    P.box((cx + 2.45, cy + 0.24, 5.65), (0.42, 0.38, 0.62), pal["metal"])
    P.box((cx + 2.45, cy + 0.28, 5.62), (0.30, 0.30, 0.44), pal["lantern"])


def _add_sloped_roof_x(P, cx, cy, z_eave, w, d, pitch_deg, pal, ridge_tiers=6):
    """Pitched roof (ridge along Y, slopes across X) with overhanging eaves, fascia, ridge cap, and tile ribs."""
    ang = math.radians(pitch_deg)
    rise = (w / 2.0) * math.tan(ang)
    over_x, over_y = 1.15, 1.10
    P.wedge_x(cx, cy, z_eave, w, d, rise, pal["wall"])
    slab_w = (w / 2.0 + over_x) / math.cos(ang)
    slab_d = d + 2.0 * over_y
    for side in (-1.0, 1.0):
        x_mid = cx + side * ((w / 2.0 + over_x) * 0.5)
        z_mid = z_eave + rise - abs(x_mid - cx) * math.tan(ang) + 0.22
        P.box((x_mid, cy, z_mid), (slab_w, slab_d, 0.44), pal["roof"], pitch=side * pitch_deg)
        ex = cx + side * (w / 2.0 + over_x - 0.1)
        ez = z_eave - over_x * math.tan(ang) + 0.16
        P.box((ex, cy, ez), (0.24, slab_d + 0.08, 0.48), pal["trim"])
        for k in range(1, ridge_tiers):
            u = k / ridge_tiers
            tx = cx + side * ((w / 2.0 + over_x * 0.7) * u)
            tz = z_eave + rise - abs(tx - cx) * math.tan(ang) + 0.46
            P.box((tx, cy, tz), (0.36, slab_d - 0.1, 0.14), pal["roof"], pitch=side * pitch_deg)
        rx = cx + side * ((w / 2.0 + over_x * 0.85) * 0.5)
        rz = z_eave + rise - abs(rx - cx) * math.tan(ang) + 0.18
        rlen = (w / 2.0 + over_x * 0.9) / math.cos(ang)
        for fy in (cy - slab_d / 2.0 + 0.06, cy + slab_d / 2.0 - 0.06):
            P.box((rx, fy, rz), (rlen, 0.24, 0.46), pal["trim"], pitch=side * pitch_deg)
    P.box((cx, cy, z_eave + rise + 0.46), (0.72, slab_d + 0.12, 0.34), pal["roof"])


def _add_sloped_roof_y(P, cx, cy, z_eave, w, d, pitch_deg, pal, ridge_tiers=6):
    """Pitched roof (ridge along X, slopes across Y) with overhanging eaves, fascia, ridge cap, and tile ribs."""
    ang = math.radians(pitch_deg)
    rise = (d / 2.0) * math.tan(ang)
    over_x, over_y = 1.10, 1.15
    P.wedge_y(cx, cy, z_eave, w, d, rise, pal["wall"])
    slab_d = (d / 2.0 + over_y) / math.cos(ang)
    slab_w = w + 2.0 * over_x
    for side in (-1.0, 1.0):
        y_mid = cy + side * ((d / 2.0 + over_y) * 0.5)
        z_mid = z_eave + rise - abs(y_mid - cy) * math.tan(ang) + 0.22
        P.box((cx, y_mid, z_mid), (slab_w, slab_d, 0.44), pal["roof"], roll=-side * pitch_deg)
        ey = cy + side * (d / 2.0 + over_y - 0.1)
        ez = z_eave - over_y * math.tan(ang) + 0.16
        P.box((cx, ey, ez), (slab_w + 0.08, 0.24, 0.48), pal["trim"])
        for k in range(1, ridge_tiers):
            u = k / ridge_tiers
            ty = cy + side * ((d / 2.0 + over_y * 0.7) * u)
            tz = z_eave + rise - abs(ty - cy) * math.tan(ang) + 0.46
            P.box((cx, ty, tz), (slab_w - 0.1, 0.36, 0.14), pal["roof"], roll=-side * pitch_deg)
        ry = cy + side * ((d / 2.0 + over_y * 0.85) * 0.5)
        rz = z_eave + rise - abs(ry - cy) * math.tan(ang) + 0.18
        rlen = (d / 2.0 + over_y * 0.9) / math.cos(ang)
        for fx in (cx - slab_w / 2.0 + 0.06, cx + slab_w / 2.0 - 0.06):
            P.box((fx, ry, rz), (0.24, rlen, 0.46), pal["trim"], roll=-side * pitch_deg)
    P.box((cx, cy, z_eave + rise + 0.46), (slab_w + 0.12, 0.72, 0.34), pal["roof"])


def _build_main_anime_house(pal):
    """Main hero anime suburban house at y0=-26 (preserves exact driveway x=-8.5..8.5 & walk x=16)."""
    P = _Proto("anime_main_house")
    y0 = -26.0
    gw, gd, gh = 21.0, 26.0, 11.2
    # 1. Garage block (x=-10.5..10.5, y=-52..-26)
    P.box((0.0, y0 - gd / 2.0, gh / 2.0), (gw, gd, gh), pal["wall"])
    P.box((-10.55, y0 - gd / 2.0, 0.20), (0.28, gd + 0.25, 0.40), pal["plinth"])
    P.box((0.0, y0 - gd - 0.05, 0.20), (gw + 0.35, 0.28, 0.40), pal["plinth"])
    P.box((-9.6, y0 + 0.02, 0.20), (1.9, 0.28, 0.40), pal["plinth"])
    P.box((9.6, y0 + 0.02, 0.20), (1.9, 0.28, 0.40), pal["plinth"])
    _add_sloped_roof_x(P, 0.0, y0 - gd / 2.0, gh, gw, gd, 31.0, pal, ridge_tiers=6)
    # Recessed sectional garage door cleanly in front of wall face (y0 + 0.08..0.28)
    P.box((0.0, y0 + 0.04, 4.50), (16.4, 0.14, 8.9), pal["trim"])
    P.box((-8.4, y0 + 0.18, 4.55), (0.48, 0.38, 9.1), pal["trim"])
    P.box((8.4, y0 + 0.18, 4.55), (0.48, 0.38, 9.1), pal["trim"])
    P.box((0.0, y0 + 0.18, 9.05), (17.28, 0.38, 0.48), pal["trim"])
    for k in range(4):
        P.box((0.0, y0 + 0.10, 1.05 + k * 2.05), (16.0, 0.16, 1.82), pal["wall"])
        P.box((0.0, y0 + 0.18, 1.98 + k * 2.05), (16.0, 0.08, 0.10), pal["metal"])
    for k in range(4):
        P.box((-5.7 + k * 3.8, y0 + 0.12, 7.15), (3.0, 0.14, 0.95), pal["glass"])
        P.box((-5.7 + k * 3.8, y0 + 0.18, 7.15), (0.12, 0.10, 0.95), pal["trim"])

    # 2. Living wing (x=10.5..40.5, y=-51..-29)
    ww, wd, wh = 30.0, 22.0, 10.6
    wy = y0 - 3.0
    wcx, wcy = gw / 2.0 + ww / 2.0, wy - wd / 2.0
    P.box((wcx, wcy, wh / 2.0), (ww, wd, wh), pal["wall"])
    P.box((wcx, wy + 0.06, 0.20), (ww + 0.35, 0.30, 0.40), pal["plinth"])
    P.box((gw / 2.0 + ww + 0.06, wcy, 0.20), (0.30, wd + 0.35, 0.40), pal["plinth"])
    _add_sloped_roof_y(P, wcx, wcy, wh, ww, wd, 27.0, pal, ridge_tiers=5)
    # 2nd-story gable wing over living room
    ux, uy, uw, ud, uh = 28.0, wcy - 0.5, 19.0, 16.0, 6.2
    P.box((ux, uy, wh + uh / 2.0 - 0.4), (uw, ud, uh), pal["wall"])
    _add_sloped_roof_x(P, ux, uy, wh + uh - 0.4, uw, ud, 28.0, pal, ridge_tiers=4)
    _add_recessed_window(P, 24.5, uy + ud / 2.0, wh + 2.7, 4.4, 3.6, 0.0, pal)
    _add_recessed_window(P, 32.0, uy + ud / 2.0, wh + 2.7, 4.4, 3.6, 0.0, pal)

    # Front door (x=16.0, y=wy) + first-floor recessed multi-pane windows + side windows
    _add_front_entry(P, 16.0, wy, pal)
    for wx in (24.5, 34.0):
        _add_recessed_window(P, wx, wy, 5.45, 5.8, 4.4, 0.0, pal)
    for sy in (wcy + 4.5, wcy - 4.5):
        _add_recessed_window(P, gw / 2.0 + ww, sy, 5.45, 4.8, 4.2, -90.0, pal)
    # Vertical rain downspout on front-right corner of living wing
    P.cyl((40.48, wy + 0.16, 10.35), (40.48, wy + 0.16, 0.35), 0.16, 0.16, pal["metal"], sides=8, smooth=True)
    P.cyl((40.48, wy + 0.16, 0.35), (40.75, wy + 0.45, 0.12), 0.16, 0.15, pal["metal"], sides=8, smooth=True)
    for bz in (3.2, 7.6):
        P.box((40.48, wy + 0.08, bz), (0.42, 0.24, 0.18), pal["metal"])

    meshes = P.build_meshes()
    _place_proto(meshes, (0.0, 0.0, 0.0), yaw=0.0, scale=1.0, shadows=True, name="main_anime_house")


def _anime_neighbor_house_proto(idx, pal, style="two_story"):
    """Reusable instanced anime neighbor house facing +Y at local origin (front at y=+d/2)."""
    P = _Proto(f"anime_house_{style}_{idx}")
    if style == "two_story":
        w, d, h1, h2 = 22.0, 17.0, 9.8, 6.4
        P.box((0.0, 0.0, 0.20), (w + 0.36, d + 0.36, 0.40), pal["plinth"])
        P.box((0.0, 0.0, h1 / 2.0), (w, d, h1), pal["wall"])
        P.box((-1.5, -0.5, h1 + h2 / 2.0 - 0.2), (w - 4.5, d - 2.0, h2), pal["wall"])
        _add_sloped_roof_y(P, 0.0, 0.0, h1 - 0.1, w, d, 25.0, pal, ridge_tiers=4)
        _add_sloped_roof_x(P, -1.5, -0.5, h1 + h2 - 0.2, w - 4.5, d - 2.0, 29.0, pal, ridge_tiers=5)
        _add_front_entry(P, -5.2, d / 2.0, pal)
        _add_recessed_window(P, 3.8, d / 2.0, 5.2, 5.6, 4.2, 0.0, pal)
        _add_recessed_window(P, -4.8, (d - 2.0) / 2.0 - 0.5, h1 + 2.8, 4.4, 3.6, 0.0, pal)
        _add_recessed_window(P, 2.2, (d - 2.0) / 2.0 - 0.5, h1 + 2.8, 4.4, 3.6, 0.0, pal)
        for sx in (-w / 2.0, w / 2.0):
            _add_recessed_window(P, sx, 0.0, 5.2, 4.4, 3.8, 90.0 if sx < 0 else -90.0, pal)
        P.cyl((w / 2.0 - 0.05, d / 2.0 + 0.16, h1 - 0.1), (w / 2.0 - 0.05, d / 2.0 + 0.16, 0.35),
              0.15, 0.15, pal["metal"], sides=8, smooth=True)
    else:
        w, d, h = 25.0, 17.5, 10.2
        P.box((0.0, 0.0, 0.20), (w + 0.36, d + 0.36, 0.40), pal["plinth"])
        P.box((0.0, 0.0, h / 2.0), (w, d, h), pal["wall"])
        _add_sloped_roof_y(P, 0.0, 0.0, h, w, d, 27.0, pal, ridge_tiers=6)
        _add_front_entry(P, 0.0, d / 2.0, pal)
        _add_recessed_window(P, -7.2, d / 2.0, 5.3, 5.4, 4.2, 0.0, pal)
        _add_recessed_window(P, 7.2, d / 2.0, 5.3, 5.4, 4.2, 0.0, pal)
        for sx in (-w / 2.0, w / 2.0):
            _add_recessed_window(P, sx, 0.0, 5.3, 4.4, 3.8, 90.0 if sx < 0 else -90.0, pal)
        P.cyl((w / 2.0 - 0.05, d / 2.0 + 0.16, h - 0.1), (w / 2.0 - 0.05, d / 2.0 + 0.16, 0.35),
              0.15, 0.15, pal["metal"], sides=8, smooth=True)
    return P.build_meshes()


def _anime_tree_proto(variant="green_a"):
    """Curved matte brown bark trunk + forked limbs + two-tone PBR sunlit anime canopy with warm SSS."""
    P = _Proto(f"anime_tree_{variant}")
    trunk_m = bpy.data.materials.get("anime_trunk") or _pbr_wood_mat(
        "anime_trunk", "#6b4c39", rough_min=0.78, rough_max=0.86, bump=0.14, scale=5.5
    )
    if variant == "sakura":
        top_m = _pbr_foliage_mat("sakura_top", "#f6a6be", "#ffd6e2", z0=5.6, z1=8.6, subsurface=0.24, sakura=True)
        bot_m = _pbr_foliage_mat("sakura_bot", "#dc7294", "#ee94b0", z0=4.2, z1=6.3, subsurface=0.18, sakura=True)
        lean_x, lean_y = 0.25, -0.10
    elif variant == "green_b":
        top_m = _pbr_foliage_mat("anime_leaf_top_b", "#6cc04b", "#8be05f", z0=5.6, z1=8.6, subsurface=0.22)
        bot_m = _pbr_foliage_mat("anime_leaf_bot_b", "#2e6d36", "#449449", z0=4.2, z1=6.3, subsurface=0.16)
        lean_x, lean_y = -0.22, 0.14
    else:
        top_m = _pbr_foliage_mat("anime_leaf_top", "#64b845", "#84d858", z0=5.6, z1=8.6, subsurface=0.22)
        bot_m = _pbr_foliage_mat("anime_leaf_bot", "#2c6a34", "#418f46", z0=4.2, z1=6.3, subsurface=0.16)
        lean_x, lean_y = 0.18, 0.08

    # Curved multi-segment trunk + 3 upper fork limbs
    P.cyl((0.0, 0.0, 0.0), (lean_x * 0.4, lean_y * 0.4, 1.9), 0.50, 0.40, trunk_m, sides=8, smooth=True)
    P.cyl((lean_x * 0.4, lean_y * 0.4, 1.85), (lean_x, lean_y, 3.85), 0.40, 0.28, trunk_m, sides=8, smooth=True)
    forks = [
        ((lean_x, lean_y, 3.55), (lean_x + 1.25, lean_y + 0.55, 5.55), 0.25, 0.13),
        ((lean_x, lean_y, 3.60), (lean_x - 1.15, lean_y + 0.65, 5.45), 0.24, 0.13),
        ((lean_x, lean_y, 3.70), (lean_x * 0.5, lean_y - 1.15, 5.75), 0.23, 0.12),
    ]
    for p0, p1, r0, r1 in forks:
        P.cyl(p0, p1, r0, r1, trunk_m, sides=7, smooth=True)

    # Rich organic irregular foliage cloud clusters (21 varied lobes -> painterly silhouette!)
    bot_lobes = [
        ((0.1, 0.0, 5.10), (2.15, 2.05, 1.25)),
        ((-1.85, 0.70, 4.95), (1.45, 1.38, 1.05)),
        ((1.90, 0.55, 5.05), (1.50, 1.42, 1.10)),
        ((0.20, -1.75, 5.05), (1.50, 1.40, 1.08)),
        ((-1.35, -1.25, 5.20), (1.35, 1.30, 1.02)),
        ((1.40, -1.15, 5.25), (1.38, 1.32, 1.02)),
        ((-0.10, 1.75, 5.15), (1.45, 1.35, 1.05)),
        ((-2.25, -0.35, 5.40), (1.15, 1.12, 0.92)),
        ((2.20, -0.30, 5.45), (1.18, 1.10, 0.94)),
    ]
    top_lobes = [
        ((0.05, 0.05, 6.75), (2.05, 1.98, 1.32)),
        ((-1.65, 0.50, 6.05), (1.45, 1.38, 1.08)),
        ((1.72, 0.42, 6.15), (1.48, 1.40, 1.10)),
        ((0.20, -1.48, 6.15), (1.45, 1.38, 1.08)),
        ((-0.30, 1.45, 6.20), (1.42, 1.36, 1.05)),
        ((-1.05, -0.95, 6.95), (1.28, 1.24, 0.98)),
        ((1.10, -0.80, 7.05), (1.30, 1.22, 1.00)),
        ((0.75, 0.85, 7.45), (1.25, 1.22, 0.96)),
        ((-0.75, 0.65, 7.55), (1.22, 1.18, 0.95)),
        ((0.15, -0.25, 8.05), (1.18, 1.15, 0.92)),
        ((-0.60, -0.25, 8.15), (0.95, 0.92, 0.80)),
        ((0.68, 0.25, 8.05), (0.95, 0.92, 0.80)),
    ]
    for i, (c, r) in enumerate(bot_lobes):
        P.lobe(c, r, bot_m, seed=i + (20 if variant == "sakura" else 0), amp=0.20, subdiv=2)
    for i, (c, r) in enumerate(top_lobes):
        P.lobe(c, r, top_m, seed=i + 40 + (20 if variant == "sakura" else 0), amp=0.20, subdiv=2)
    return P.build_meshes()


def _anime_bush_proto():
    """Clustered two-tone anime shrub/hedge unit (~2.4 wide x 1.5 tall) with soft PBR SSS."""
    P = _Proto("anime_bush")
    top_m = _pbr_foliage_mat("anime_bush_top", "#65b846", "#83d657", z0=0.55, z1=1.40, subsurface=0.20)
    bot_m = _pbr_foliage_mat("anime_bush_bot", "#2d6b34", "#428f47", z0=0.05, z1=0.85, subsurface=0.15)
    for i, (c, r) in enumerate([
        ((0.0, 0.0, 0.55), (1.15, 0.95, 0.68)),
        ((-0.85, 0.12, 0.48), (0.85, 0.78, 0.56)),
        ((0.88, -0.10, 0.48), (0.85, 0.78, 0.56)),
    ]):
        P.lobe(c, r, bot_m, seed=i + 100, amp=0.16, subdiv=2)
    for i, (c, r) in enumerate([
        ((0.0, 0.05, 0.92), (0.98, 0.84, 0.58)),
        ((-0.68, -0.05, 0.80), (0.72, 0.66, 0.48)),
        ((0.70, 0.08, 0.82), (0.72, 0.66, 0.48)),
    ]):
        P.lobe(c, r, top_m, seed=i + 120, amp=0.16, subdiv=2)
    return P.build_meshes()


def _anime_lamp_proto():
    """Proportional 11.5-stud suburban Japanese streetlamp with PBR metallic post."""
    P = _Proto("anime_lamp")
    post = _pbr_metal_mat("lamp_post", "#323a47", rough_min=0.28, rough_max=0.40, metallic=0.90)
    head = emit_mat("lamp_head", "#fff3cf", strength=1.8)
    shade = _pbr_metal_mat("lamp_shade", "#dce2e8", rough_min=0.28, rough_max=0.38, metallic=0.85)
    P.cyl((0.0, 0.0, 0.0), (0.0, 0.0, 0.75), 0.30, 0.22, post, sides=10, smooth=True)
    P.cyl((0.0, 0.0, 0.75), (0.0, 0.0, 10.6), 0.15, 0.11, post, sides=10, smooth=True)
    P.cyl((0.0, 0.0, 10.55), (0.0, 1.55, 11.15), 0.11, 0.09, post, sides=8, smooth=True)
    P.box((0.0, 1.75, 11.20), (0.78, 1.25, 0.22), shade)
    P.box((0.0, 1.78, 11.06), (0.58, 0.95, 0.12), head)
    return P.build_meshes()


def _anime_pole_proto(height=16.5):
    """Slender Japanese/suburban concrete utility pole with PBR metallic hardware & ceramic insulators."""
    P = _Proto(f"anime_pole_{int(height)}")
    conc = bpy.data.materials.get("pole_conc") or _pbr_stone_mat(
        "pole_conc", "#b8bcc2", rough_min=0.80, rough_max=0.90, bump=0.10
    )
    steel = bpy.data.materials.get("pole_steel") or _pbr_metal_mat(
        "pole_steel", "#3e4550", rough_min=0.30, rough_max=0.42, metallic=0.90
    )
    ins = bpy.data.materials.get("pole_ins") or mat("pole_ins", "#eef3f8", rough=0.18, spec=0.7)
    P.cyl((0.0, 0.0, 0.0), (0.0, 0.0, height), 0.28, 0.16, conc, sides=10, smooth=True)
    P.cyl((0.0, 0.0, height - 4.8), (0.0, 0.0, height - 3.3), 0.38, 0.38, steel, sides=10, smooth=True)
    for zarm in (height - 2.6, height - 1.0):
        P.box((0.0, 0.0, zarm), (0.18, 3.1, 0.20), steel)
        for dy in (-1.35, 0.0, 1.35):
            P.cyl((0.0, dy, zarm + 0.10), (0.0, dy, zarm + 0.32), 0.08, 0.07, ins, sides=6, smooth=True)
    return P.build_meshes()


def _anime_fence_proto(span=4.4):
    """Low knee-to-hip painted wood yard fence span (`span` wide x 1.85 tall) with PBR wood grain."""
    P = _Proto(f"anime_fence_{span:.1f}")
    wood = bpy.data.materials.get("anime_fence_wood") or _pbr_wood_mat(
        "anime_fence_wood", "#f3f1eb", rough_min=0.58, rough_max=0.70, bump=0.08, scale=4.0
    )
    hw = span / 2.0
    for px in (-hw, hw):
        P.box((px, 0.0, 1.00), (0.24, 0.24, 2.00), wood)
        P.box((px, 0.0, 2.04), (0.30, 0.30, 0.10), wood)
    P.box((0.0, 0.0, 1.48), (span, 0.12, 0.16), wood)
    P.box((0.0, 0.0, 0.56), (span, 0.12, 0.16), wood)
    n_slats = max(3, int(round(span / 0.55)) - 1)
    for k in range(1, n_slats + 1):
        px = -hw + span * (k / (n_slats + 1))
        P.box((px, 0.05, 0.96), (0.28, 0.08, 1.68), wood)
    return P.build_meshes()


def _driveway_set(rng):
    """Sunlit anime suburban street. Preserves exact driveway (x -8.5..8.5, y -26..21.5) and sidewalk heights."""
    Bm = Batch("ground")
    lawn = grass_mat("lawn")
    concrete = concrete_mat("concrete", "#c6c1ca")
    asphalt = asphalt_mat("asphalt")
    sidewalk = concrete_mat("sidewalk", "#d5d2d8")
    curb_m = _pbr_stone_mat("curb_conc", "#ccc8d0", rough_min=0.80, rough_max=0.90, bump=0.11)
    mulch = _noise_mat("mulch", "#663928", "#794531", scale=90.0, rough=0.95, bump=0.4)
    yellow = mat("yline", "#f2c434", 0.55)
    white = mat("white", "#f4f5f6", 0.52)

    plane("lawn", -900, -900, 900, 900, 0.0, lawn)
    # Driveway + front entry walk (exact footprint preserved)
    Bm.box((0.0, 0.0, 0.04), (17.0, 54.0, 0.08), concrete)
    Bm.box((16.0, -18.0, 0.04), (3.0, 22.0, 0.08), concrete)
    Bm.box((16.0, 4.0, 0.04), (3.0, 35.0, 0.08), concrete)

    # Sidewalks & beveled concrete curb edges
    Bm.box((0.0, 23.9, 0.06), (900.0, 4.8, 0.12), sidewalk)
    Bm.box((0.0, 26.42, 0.055), (900.0, 0.28, 0.11), curb_m)
    Bm.box((0.0, 26.62, 0.042), (900.0, 0.24, 0.084), curb_m)

    Bm.box((0.0, 50.1, 0.06), (900.0, 4.8, 0.12), sidewalk)
    Bm.box((0.0, 47.58, 0.055), (900.0, 0.28, 0.11), curb_m)
    Bm.box((0.0, 47.38, 0.042), (900.0, 0.24, 0.084), curb_m)

    # Asphalt road + clean white road-edge stripes + double yellow center stripes
    Bm.box((0.0, 37.0, 0.03), (900.0, 21.0, 0.06), asphalt)
    Bm.box((0.0, 36.75, 0.07), (900.0, 0.24, 0.02), yellow)
    Bm.box((0.0, 37.25, 0.07), (900.0, 0.24, 0.02), yellow)
    Bm.box((0.0, 27.10, 0.07), (900.0, 0.28, 0.02), white)
    Bm.box((0.0, 46.90, 0.07), (900.0, 0.28, 0.02), white)

    # Foundation mulch beds
    Bm.box((25.5, -27.5, 0.05), (30.0, 3.0, 0.1), mulch)
    Bm.box((-14.0, -30.0, 0.05), (6.0, 8.0, 0.1), mulch)
    Bm.build()

    # ---- Anime houses (main house + instanced cohesive neighboring houses)
    pals = _anime_house_materials()
    _build_main_anime_house(pals[0])

    neighbor_protos = [
        _anime_neighbor_house_proto(1, pals[1], "two_story"),
        _anime_neighbor_house_proto(2, pals[2], "ranch"),
        _anime_neighbor_house_proto(3, pals[3], "two_story"),
        _anime_neighbor_house_proto(0, pals[0], "ranch"),
    ]

    def house_row(y, yaw, xs, scale=1.0, cheap=False, seed_off=0):
        for i, x in enumerate(xs):
            proto = neighbor_protos[(i + seed_off) % len(neighbor_protos)]
            _place_proto(proto, (x, y, 0.0), yaw=yaw, scale=scale, shadows=not cheap, name="anime_neighbor")

    house_row(-46.0, 0.0, (-75.0, 70.0, -130.0, 125.0), seed_off=0)
    house_row(78.0, 180.0, (-60.0, -10.0, 40.0, 90.0, -110.0, 140.0), seed_off=1)
    house_row(-120.0, 0.0, (-160.0, -100.0, -40.0, 20.0, 80.0, 140.0, 200.0), scale=1.05, cheap=True, seed_off=2)
    house_row(170.0, 180.0, (-170.0, -100.0, -30.0, 40.0, 110.0, 180.0), scale=1.05, cheap=True, seed_off=3)

    # ---- Stylized anime street props: yard fence (cleanly clear of driveway x=-8.5..8.5 & walk x=14.3..17.7!)
    fence_meshes = _anime_fence_proto(4.4)
    fence_short = _anime_fence_proto(4.8)
    for fx in (-37.4, -33.0, -28.6, -24.2, -19.8, -15.4, -11.0):
        _place_proto(fence_meshes, (fx, 20.9, 0.0), yaw=0.0, scale=1.0, shadows=True, name="yard_fence")
    _place_proto(fence_short, (11.5, 20.9, 0.0), yaw=0.0, scale=1.0, shadows=True, name="yard_fence_mid")
    for fx in (20.4, 24.8, 29.2, 33.6, 38.0, 42.4):
        _place_proto(fence_meshes, (fx, 20.9, 0.0), yaw=0.0, scale=1.0, shadows=True, name="yard_fence")

    # Waist-high mailbox near driveway corner (Gojo body ~5.2 -> mailbox top ~3.05)
    Mb = Batch("mailbox")
    mb_post = _pbr_wood_mat("mb_post", "#4a382b", rough_min=0.62, rough_max=0.72, bump=0.12)
    mb_box = _pbr_metal_mat("mb_box", "#36506e", rough_min=0.28, rough_max=0.38, metallic=0.88)
    mb_flag = _pbr_metal_mat("mb_flag", "#d94e41", rough_min=0.30, rough_max=0.40, metallic=0.85)
    Mb.box((9.5, 20.1, 1.25), (0.28, 0.28, 2.50), mb_post)
    Mb.box((9.5, 20.22, 2.75), (0.66, 1.22, 0.64), mb_box)
    Mb.box((9.86, 20.10, 2.95), (0.08, 0.14, 0.42), mb_flag)
    Mb.build()

    lamp_meshes = _anime_lamp_proto()
    for lx in (-40.0, 30.0, 95.0, -105.0):
        _place_proto(lamp_meshes, (lx, 22.0, 0.12), yaw=0.0, scale=1.0, shadows=True, name="anime_lamp")
    for lx in (-70.0, 0.0, 65.0):
        _place_proto(lamp_meshes, (lx, 52.0, 0.12), yaw=180.0, scale=1.0, shadows=True, name="anime_lamp")

    # Curb utility poles + rear-lot alley poles so wires span cleanly across rooftops & sky
    pole_curb = _anime_pole_proto(15.5)
    pole_rear = _anime_pole_proto(21.5)
    poles_near = (-114.0, -76.0, -38.0, 2.0, 40.0, 78.0, 116.0)
    poles_far = (-94.0, -44.0, 6.0, 56.0, 106.0)
    poles_back = (-110.0, -68.0, -26.0, 16.0, 58.0, 100.0)
    for px in poles_near:
        _place_proto(pole_curb, (px, 26.15, 0.12), yaw=0.0, scale=1.0, shadows=True, name="utility_pole")
    for px in poles_far:
        _place_proto(pole_curb, (px, 47.85, 0.12), yaw=180.0, scale=1.0, shadows=True, name="utility_pole")
    for px in poles_back:
        _place_proto(pole_rear, (px, -58.0, 0.0), yaw=0.0, scale=1.0, shadows=True, name="utility_pole_back")

    # Thin sagging overhead dark power lines along all 3 pole lines
    W = _Proto("power_lines")
    wire_m = mat("power_wire", "#22262e", rough=0.6, spec=0.3)

    def string_wire_span(x0, y0, x1, y1, z_end, sag=1.15, nseg=8):
        pts = []
        for s in range(nseg + 1):
            u = s / nseg
            xx = x0 + (x1 - x0) * u
            yy = y0 + (y1 - y0) * u
            zz = z_end - 4.0 * sag * u * (1.0 - u)
            pts.append((xx, yy, zz))
        for p_a, p_b in zip(pts[:-1], pts[1:]):
            W.cyl(p_a, p_b, 0.032, 0.032, wire_m, sides=5, smooth=True, cap=False)

    for px_a, px_b in zip(poles_near[:-1], poles_near[1:]):
        for dy, zz, sag in ((-1.35, 14.78, 1.05), (0.0, 14.78, 0.95), (1.35, 14.78, 1.05),
                            (-1.35, 13.18, 1.25), (1.35, 13.18, 1.25)):
            string_wire_span(px_a, 26.15 + dy, px_b, 26.15 + dy, zz, sag=sag)
    for px_a, px_b in zip(poles_far[:-1], poles_far[1:]):
        for dy, zz, sag in ((-1.35, 14.78, 1.05), (1.35, 14.78, 1.05)):
            string_wire_span(px_a, 47.85 + dy, px_b, 47.85 + dy, zz, sag=sag)
    for px_a, px_b in zip(poles_back[:-1], poles_back[1:]):
        for dy, zz, sag in ((-1.35, 20.78, 1.25), (0.0, 20.78, 1.15), (1.35, 20.78, 1.25),
                            (-1.35, 19.18, 1.45), (1.35, 19.18, 1.45)):
            string_wire_span(px_a, -58.0 + dy, px_b, -58.0 + dy, zz, sag=sag)
    _place_proto(W.build_meshes(), (0.0, 0.0, 0.0), shadows=False, name="power_lines")

    # ---- Anime bushes / foundation hedges + clustered sunlit trees & sakura accents
    bush_meshes = _anime_bush_proto()
    for bx, by, sc, yaw in (
        (20.0, -27.5, 1.05, 12.0), (24.0, -27.5, 0.92, 48.0), (29.0, -27.5, 1.08, -22.0),
        (34.0, -27.5, 0.96, 65.0), (38.0, -27.5, 1.05, 5.0), (-14.0, -29.0, 1.15, 35.0),
        (-13.8, -26.2, 0.95, -18.0), (-11.0, 19.3, 0.85, 22.0), (41.5, 19.3, 0.92, -30.0),
    ):
        _place_proto(bush_meshes, (bx, by, 0.05), yaw=yaw, scale=sc, shadows=True, name="anime_bush")

    tree_green_a = _anime_tree_proto("green_a")
    tree_green_b = _anime_tree_proto("green_b")
    tree_sakura = _anime_tree_proto("sakura")

    # Hero yard & neighborhood trees + 3 tasteful Sakura accents cleanly separated from green trees
    for (x, y, s, kind) in (
        (-28.0, -6.0, 1.10, "sakura"),
        (46.0, -6.0, 1.14, "sakura"),
        (-10.0, 58.0, 1.06, "sakura"),
        (-46.0, -16.0, 1.32, "green_a"),
        (38.0, -12.0, 1.24, "green_b"),
        (-54.0, 13.0, 1.20, "green_b"),
        (48.0, 13.0, 1.28, "green_a"),
        (34.0, 62.0, 1.22, "green_a"),
        (-48.0, 63.0, 1.32, "green_b"),
        (-20.0, -68.0, 1.65, "green_a"),
        (24.0, -70.0, 1.70, "green_b"),
        (60.0, -64.0, 1.55, "green_a"),
        (-60.0, -70.0, 1.65, "green_b"),
    ):
        proto = tree_sakura if kind == "sakura" else (tree_green_b if kind == "green_b" else tree_green_a)
        _place_proto(proto, (x, y, 0.0), yaw=rng.uniform(0.0, 360.0), scale=s, shadows=True, name=f"anime_tree_{kind}")

    for i in range(110):
        a = rng.uniform(0.0, 2.0 * math.pi)
        r = rng.uniform(112.0, 315.0)
        proto = tree_green_a if (i % 2 == 0) else tree_green_b
        _place_proto(proto, (math.cos(a) * r, math.sin(a) * r, 0.0),
                     yaw=rng.uniform(0.0, 360.0), scale=rng.uniform(1.6, 2.7),
                     shadows=False, name="anime_tree_far")


SCHOOL_SETS = ("school_hall", "cafeteria", "bedroom", "park", "school_front")


def build(name, scene, look=None):
    rng = random.Random(7)
    lk = look or look_for(name)
    night = lk["name"] == "night" or bool(lk.get("night"))
    sky(scene, "night" if night else "day", lk)
    s = lk["sun"]
    if s["energy"] > 0:
        sun(s["energy"], s["elev"], s["az"], s["color"], s["angle"], s.get("shadow", True))
    base = name[:-6] if name.endswith("_night") and name != "baseplate_night" else name
    if base == "driveway":
        _driveway_set(rng)
    elif base in SCHOOL_SETS:
        import sets_school
        sets_school.build(base, rng, lk)
    elif os.path.exists(os.path.join(HERE, "setlib", base + ".py")):
        # saved sets: render/setlib/<name>.py with build(rng, lk) (+ <name>.json metadata for core/setinfo.py)
        import importlib.util
        spec = importlib.util.spec_from_file_location("setlib_" + base, os.path.join(HERE, "setlib", base + ".py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.build(rng, lk)
    else:
        _baseplate_set(rng, night)
    return dict(night=night, look=lk)


def finish(lk):
    """Call after the set and the scene props exist (before actors): haze on everything built so far."""
    apply_haze(lk)


# ------------------------------------------------------------------ cutaways (indoor sets)
# A wall group is hidden on every frame the camera is behind it (outside the room), like a sitcom set, so any
# shot angle works indoors. Register: cutaway(objs, point_on_wall, inward_normal).
CUTAWAYS = []


def cutaway(objs, p, n, margin=0.25):
    CUTAWAYS.append(dict(objs=[o for o in objs if o is not None], p=p, n=n, m=margin))


def _all_children(ob):
    out = [ob]
    for c in ob.children:
        out += _all_children(c)
    return out


OCCLUDERS = []


def occluder(objs, pad=0.15):
    """Free-standing props (tables, benches, lamps, bins): hidden on frames where they stand between the camera
    and the shot's subject (segment camera -> target crosses their box), so a prop never blocks the hero."""
    objs = [o for o in objs if o is not None]
    bpy.context.view_layer.update()
    lo, hi = [1e9] * 3, [-1e9] * 3
    for o in objs:
        for oo in _all_children(o):
            if oo.type != "MESH":
                continue
            for c in oo.bound_box:
                w = oo.matrix_world @ Vector(c)
                for i in range(3):
                    lo[i], hi[i] = min(lo[i], w[i] - pad), max(hi[i], w[i] + pad)
    if lo[0] < hi[0]:
        OCCLUDERS.append(dict(objs=objs, lo=lo, hi=hi))


def _seg_hits_box(a, b, lo, hi):
    t0, t1 = 0.0, 1.0
    for i in range(3):
        d = b[i] - a[i]
        if abs(d) < 1e-9:
            if a[i] < lo[i] or a[i] > hi[i]:
                return False
            continue
        u0, u1 = (lo[i] - a[i]) / d, (hi[i] - a[i]) / d
        if u0 > u1:
            u0, u1 = u1, u0
        t0, t1 = max(t0, u0), min(t1, u1)
        if t0 > t1:
            return False
    return True


MOVERS = []      # animated props (turkeys, vehicles): dict(objs, keys [(t, x, y, z)], half=(hx, hy, hz))


def _mover_pos(keys, t):
    if t <= keys[0][0]:
        return keys[0][1:4]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= t <= b[0]:
            u = (t - a[0]) / max(1e-6, b[0] - a[0])
            return tuple(a[i] + (b[i] - a[i]) * u for i in (1, 2, 3))
    return keys[-1][1:4]


def update_movers(t, cam_pos, target):
    if not MOVERS or target is None:
        return
    d = [target[i] - cam_pos[i] for i in range(3)]
    n = max(1e-6, sum(v * v for v in d) ** 0.5)
    end = [target[i] - d[i] / n * 2.4 for i in range(3)]
    for m in MOVERS:
        x, y, z = _mover_pos(m["keys"], t)
        hx, hy, hz = m["half"]
        lo, hi = (x - hx, y - hy, z), (x + hx, y + hy, z + 2 * hz)
        if ((x - target[0]) ** 2 + (y - target[1]) ** 2) ** 0.5 < 3.0:
            m["blocked"] = False                  # it IS the shot's subject: always visible
            continue
        near = sum((cam_pos[i] - (x, y, z + hz)[i]) ** 2 for i in range(3)) ** 0.5 < 5.0
        block = near or _seg_hits_box(cam_pos, end, lo, hi)
        if block:
            for o in m["objs"]:
                o.hide_render = True
        m["blocked"] = block


def occluder_blocks(g, cam_pos, target):
    d = [target[i] - cam_pos[i] for i in range(3)]
    n = max(1e-6, sum(v * v for v in d) ** 0.5)
    end = [target[i] - d[i] / n * 1.2 for i in range(3)]
    return _seg_hits_box(cam_pos, end, g["lo"], g["hi"])


def mover_blocks(m, t, cam_pos, target):
    x, y, z = _mover_pos(m["keys"], t)
    if ((x - target[0]) ** 2 + (y - target[1]) ** 2) ** 0.5 < 3.0:
        return False
    hx, hy, hz = m["half"]
    if sum((cam_pos[i] - (x, y, z + hz)[i]) ** 2 for i in range(3)) ** 0.5 < 5.0:
        return True
    d = [target[i] - cam_pos[i] for i in range(3)]
    n = max(1e-6, sum(v * v for v in d) ** 0.5)
    end = [target[i] - d[i] / n * 2.4 for i in range(3)]
    return _seg_hits_box(cam_pos, end, (x - hx, y - hy, z), (x + hx, y + hy, z + 2 * hz))


SHOT_HIDE = {}   # ("occ"|"mov", index, cut) -> True: precomputed per shot by precompute_shot_hides()


def precompute_shot_hides(frames, fps):
    SHOT_HIDE.clear()
    for i, fr in enumerate(frames):
        cam, cut = fr["cam"], fr.get("cut", 0)
        tg = cam.get("target")
        if tg is None:
            continue
        for gi, g in enumerate(OCCLUDERS):
            if ("occ", gi, cut) not in SHOT_HIDE and occluder_blocks(g, cam["pos"], tg):
                SHOT_HIDE[("occ", gi, cut)] = True
        for mi, m in enumerate(MOVERS):
            if ("mov", mi, cut) not in SHOT_HIDE and mover_blocks(m, i / fps, cam["pos"], tg):
                SHOT_HIDE[("mov", mi, cut)] = True


def apply_shot_hides(cut, t):
    for gi, g in enumerate(OCCLUDERS):
        hide = SHOT_HIDE.get(("occ", gi, cut), False)
        for o in g["objs"]:
            for oo in _all_children(o):
                oo.hide_render = hide
    for mi, m in enumerate(MOVERS):
        vis = True
        for tv, v in (m.get("vis") or []):
            if t + 1e-6 >= tv:
                vis = v
        hide = (not vis) or SHOT_HIDE.get(("mov", mi, cut), False)
        for o in m["objs"]:
            o.hide_render = hide


def update_cutaways(cam_pos, target=None):
    if target is not None and OCCLUDERS and not SHOT_HIDE and False:
        d = [target[i] - cam_pos[i] for i in range(3)]
        n = max(1e-6, sum(v * v for v in d) ** 0.5)
        end = [target[i] - d[i] / n * 1.2 for i in range(3)]       # stop short of the subject itself
        for g in OCCLUDERS:
            hide = _seg_hits_box(cam_pos, end, g["lo"], g["hi"])
            for o in g["objs"]:
                for oo in _all_children(o):
                    oo.hide_render = hide
    for g in CUTAWAYS:
        d = sum((cam_pos[i] - g["p"][i]) * g["n"][i] for i in range(3))
        hide = d < g["m"]
        for o in g["objs"]:
            for oo in _all_children(o):
                oo.hide_render = hide


def _sign(p, fps):
    """Floating sign (plan "signs"): bold text on a dark rounded panel, facing the +y camera side, pops in."""
    import sets_school
    x, y, z = p["pos"]
    sz = p.get("size", 1.0)
    root = bpy.data.objects.new("sign", None)
    bpy.context.scene.collection.objects.link(root)
    txt = str(p["text"])
    w = max(2.0, 0.85 * len(txt) * sz + 1.0)
    pan = box("sign_panel", (0, 0, 0), (w, 0.25, 1.7 * sz), emit_mat("sign_panel", "#111827", 1.0), bevel=0.35)
    pan.parent = root
    rim = box("sign_rim", (0, -0.03, 0), (w + 0.3, 0.2, 1.7 * sz + 0.3), emit_mat("sign_rim", p.get("color", "#facc15"), 1.5),
              bevel=0.4)
    rim.parent = root
    t = sets_school.text(txt, (0, 0.2, -0.45 * sz), 1.15 * sz, "#ffffff", emit=2.5)
    t.parent = root
    root.location = (x, y, z)
    s0 = p.get("show", 0.0)
    for (tt, sc) in ((max(0.0, s0 - 0.01), 0.001), (s0, 0.2), (s0 + 0.12, 1.2), (s0 + 0.22, 1.0)):
        root.scale = (sc, sc, sc)
        root.keyframe_insert("scale", frame=int(round(tt * fps)) + 1)
    return root


def prop(p, fps=24):
    if p.get("kind") == "sign":
        r = _sign(p, fps)
        obs = _all_children(r)
        for o in obs:
            o.hide_render = not p["vis"][0][1]
            o.keyframe_insert("hide_render", frame=0)
            for t, v in p["vis"]:
                o.hide_render = not v
                o.keyframe_insert("hide_render", frame=int(round(t * fps)) + 1)
        return r
    if p.get("kind") in ("model", "bus", "turkey", "lib"):
        x, y, z = p.get("pos", (0, 0, 0))
        if p.get("kind") == "lib":                    # prop library (render/proplib.py, core/propinfo.py)
            import proplib
            r = proplib.build(p["prop"])
            r.location = (x, y, z)
            r.rotation_euler = (0, 0, math.radians(p.get("yaw", 0)))
            sc = p.get("scale", 1.0)
            r.scale = (sc, sc, sc)
        elif p.get("kind") == "bus":
            import sets_school
            r = sets_school.school_bus((x, y, z), p.get("yaw", 0))
        elif p.get("kind") == "turkey":
            import creatures
            if creatures.is_bug(p.get("style", "turkey")):        # cooties bugs (render/creatures.py)
                r = creatures.build(p["style"], (x, y, z), p.get("yaw", 0), p.get("scale", 1.0))
            else:
                import sets_school
                r = sets_school.turkey((x, y, z), p.get("yaw", 0), p.get("scale", 1.0), p.get("style", "turkey"))
        else:
            r = _models().place(p["id"], (x, y, z), yaw=p.get("yaw", 0), scale=p.get("scale", 1.0),
                                shadows=p.get("shadows", True))
        for key in p.get("path", []):         # animated prop: keys (t, x, y, yaw[, z, pitch]), linear between
            t, px, py, pyaw = key[:4]
            pz = key[4] if len(key) > 4 else z
            pitch = key[5] if len(key) > 5 else 0.0
            r.location = (px, py, pz)
            r.rotation_euler = (math.radians(pitch), 0, math.radians(pyaw))
            f = int(round(t * fps)) + 1
            r.keyframe_insert("location", frame=f)
            r.keyframe_insert("rotation_euler", frame=f)
            if len(key) > 6:                  # 7th value: scale (creatures that grow / shrink)
                r.scale = (key[6],) * 3
                r.keyframe_insert("scale", frame=f)
        wings = [o for o in _all_children(r) if o.name.startswith("bugwing")]
        if wings and p.get("path"):           # buzzing wings: flap on every frame of the path
            t_end = p["path"][-1][0]
            rate = p.get("flap", 7.0)
            for i in range(int(t_end * fps) + 2):
                for w in wings:
                    sx = w.get("side", 1)
                    w.rotation_euler = (0, math.radians(-sx * (30 + 25 * math.sin(i / fps * 2 * math.pi * rate))),
                                        math.radians(sx * 10))           # V-shaped, beating around 30 deg up
                    w.keyframe_insert("rotation_euler", frame=i + 1)
        if p.get("kind") == "turkey" and p.get("path"):
            sc = p.get("scale", 1.0) * (p.get("size_mult", 1.0))
            MOVERS.append(dict(objs=_all_children(r), keys=[(k[0], k[1], k[2], k[4] if len(k) > 4 else z)
                                                             for k in p["path"]], half=(1.6 * sc, 1.6 * sc, 1.9 * sc),
                               vis=p.get("vis")))
        if p.get("vis") and p.get("kind") != "turkey":   # timed visibility keys (turkeys: per-frame, see MOVERS)
            obs = _all_children(r)
            for o in obs:
                o.hide_render = not p["vis"][0][1]
                o.keyframe_insert("hide_render", frame=0)
                for t, v in p["vis"]:
                    o.hide_render = not v
                    o.keyframe_insert("hide_render", frame=int(round(t * fps)) + 1)
                pass                           # constant interpolation is set by blender_render's final pass
        return r
    if p.get("kind", "box") == "box":
        sx, sy, sz = p["size"]
        x, y, z = p["pos"]
        return box(p.get("name") or "prop", (x, y, z + sz / 2), (sx, sy, sz), mat("prop", p.get("color", "#a3a2a5")),
                   p.get("yaw", 0), bevel=p.get("bevel", 0.05))


# ------------------------------------------------------------------ effects
# Every effect is keyed on every frame it lives (no interpolation surprises), hidden outside its life.


def _key_life(ob, f0, f1):
    ob.hide_render = True
    ob.keyframe_insert("hide_render", frame=max(0, f0 - 1))
    ob.hide_render = False
    ob.keyframe_insert("hide_render", frame=f0)
    ob.hide_render = True
    ob.keyframe_insert("hide_render", frame=f1 + 1)


def _star_mesh(name, inner=0.16):
    """Flat 4-point star in XY (points at +-1), facing +Z."""
    v = [(0, 0, 0)]
    for k in range(8):
        a = math.pi / 2 * (k / 2)
        r = 1.0 if k % 2 == 0 else inner
        a = math.pi / 4 * k
        v.append((r * math.cos(a), r * math.sin(a), 0))
    f = [(0, 1 + k, 1 + (k + 1) % 8) for k in range(8)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    return me


def _billboard(ob):
    cam = bpy.context.scene.camera
    if cam is None:
        return
    c = ob.constraints.new("TRACK_TO")
    c.target = cam
    c.track_axis = "TRACK_Z"
    c.up_axis = "UP_Y"


def _ease_out(u):
    return 1 - (1 - u) ** 3


def build_effects(data):
    fps = data["fps"]
    rng = random.Random(3)
    puff = mat("puff", "#eeeae6", rough=1.0, emit=0.35, spec=0.1)
    puff["no_haze"] = True
    spark = emit_mat("sparkle", "#ffffff", 9.0)
    arcs = emit_mat("impact", "#ffffff", 2.2, alpha=0.85)
    star_me = None
    k = fps / 30.0            # effect timings are in 30-fps frames
    for e in data.get("effects", []):
        kind = e["kind"]
        f0 = int(round(e["t"] * fps)) + 1
        if kind == "dust":
            n, size = e.get("n", 7), e.get("size", 0.55)
            spread = e.get("spread", 2.0)
            dur = max(4, int(round(e.get("dur", 0.45) * fps)))
            for i in range(n):
                bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
                ob = bpy.context.object
                bpy.ops.object.shade_smooth()
                ob.data.materials.append(puff)
                ob.visible_shadow = False
                a = 2 * math.pi * i / n + rng.uniform(-0.35, 0.35)
                dirv = Vector((math.cos(a), math.sin(a), 0))
                p0 = Vector(e["pos"]) + dirv * 0.45 + Vector((0, 0, 0.25))
                p1 = p0 + dirv * spread * rng.uniform(0.75, 1.15) + Vector((0, 0, rng.uniform(0.35, 0.8)))
                sz = size * rng.uniform(0.75, 1.2)
                _key_life(ob, f0, f0 + dur)
                for f in range(f0, f0 + dur + 1):
                    u = (f - f0) / dur
                    ob.location = p0.lerp(p1, _ease_out(u))
                    grow = min(1.0, 0.45 + u / 0.25 * 0.55)
                    shrink = 1.0 if u < 0.45 else max(0.0, 1 - (u - 0.45) / 0.55) ** 1.5
                    s = sz * grow * shrink
                    ob.scale = (s, s, s * 0.8)
                    ob.keyframe_insert("location", frame=f)
                    ob.keyframe_insert("scale", frame=f)
        elif kind == "sparkle":
            n = e.get("n", 1)
            area = e.get("area", 0.0)
            hold = max(1, int(round(e.get("hold", 3) * k)))
            every = e.get("every", 4.5) * k
            if star_me is None:
                star_me = _star_mesh("star")
                star_me.materials.append(spark)
            for i in range(n):
                fs = f0 + int(round(i * every + (rng.uniform(-1, 1) * k if i else 0)))
                ob = _link(bpy.data.objects.new("sparkle", star_me))
                ob.visible_shadow = False
                _billboard(ob)
                off = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * area if i else Vector()
                ob.location = Vector(e["pos"]) + off
                sz = e.get("size", 0.8) * (rng.uniform(0.6, 1.1) if i else 1.0)
                # pop in at full size, hold, shrink out over 2 frames
                seq = [1.0] * hold + [0.55, 0.22]
                _key_life(ob, fs, fs + len(seq) - 1)
                for j, sc in enumerate(seq):
                    ob.scale = (sz * sc, sz * sc, sz * sc)
                    ob.keyframe_insert("scale", frame=fs + j)
        elif kind == "impact":
            nlines = e.get("n", 7)
            rad = e.get("radius", 1.6)
            frames = max(1, int(round(e.get("frames", 2) * k)))
            style = e.get("style", "burst")
            pos = Vector(e["pos"])
            for i in range(nlines):
                a = 2 * math.pi * (i + rng.uniform(-0.3, 0.3)) / nlines
                span = math.radians(rng.uniform(18, 30))
                me = bpy.data.meshes.new("impact")
                if style == "ground":
                    # thin curved arc lying on the floor
                    seg = 5
                    vs, fs_ = [], []
                    for j in range(seg + 1):
                        t = a - span / 2 + span * j / seg
                        w = 0.07 * math.sin(math.pi * j / seg) + 0.01
                        for rr in (1 - w / 2, 1 + w / 2):
                            vs.append((math.cos(t) * rr, math.sin(t) * rr, 0.0))
                    for j in range(seg):
                        fs_.append((2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2))
                    me.from_pydata(vs, [], fs_)
                else:
                    # radial streak in the camera plane (billboarded group)
                    r0, r1, w = 0.75, 1.35, 0.045
                    c, s = math.cos(a), math.sin(a)
                    vs = [(c * r0, s * r0, 0), (c * r1 - s * w, s * r1 + c * w, 0), (c * r1 + s * w, s * r1 - c * w, 0)]
                    me.from_pydata(vs, [], [(0, 1, 2)])
                me.materials.append(arcs)
                ob = _link(bpy.data.objects.new("impact", me))
                ob.visible_shadow = False
                ob.location = pos + Vector((0, 0, 0.06 if style == "ground" else 0))
                if style != "ground":
                    _billboard(ob)
                _key_life(ob, f0, f0 + frames - 1)
                for j in range(frames):
                    sc = rad * (1.0 + 0.45 * j / max(1, frames - 1))
                    ob.scale = (sc, sc, sc)
                    ob.keyframe_insert("scale", frame=f0 + j)


def update_effects(frame, data, fr):
    pass
