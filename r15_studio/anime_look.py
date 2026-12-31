"""Blender 4.2 Anime Look, Inverted-Hull Outlines, Impact Frames & Combat VFX.

Adapts MIT-licensed tools from:
- `third_party/stylized_npr/references/external/el4cteo-stylized-npr` (cel shading & outlines)
- `third_party/toon_bridge_npr` (EEVEE Shader-to-RGB stepped toon ramp)
- `third_party/kanzero_vfx/scripts/vfx_blender.py` (`vfx_arc`, `vfx_ring`, `vfx_swirl`, `vfx_shell`)
for Blender 4.2.23 LTS EEVEE Next without touching `bounce/`.
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KANZERO_SCRIPTS = os.path.join(ROOT, "third_party", "kanzero_vfx", "scripts")
if KANZERO_SCRIPTS not in sys.path:
    sys.path.insert(0, KANZERO_SCRIPTS)

import vfx_blender as fx  # noqa: E402


def _lin(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c[:3]) + (1.0,)


def _ensure_toon_group(name="R15_AnimeToon"):
    """Build a Blender 4.2 EEVEE cel-shading ShaderNodeGroup preserving Base Color + Alpha."""
    ng = bpy.data.node_groups.get(name) or bpy.data.node_groups.new(name, "ShaderNodeTree")
    ng.nodes.clear()
    ng.interface.clear()

    inputs = [
        ("Base Color", "Color", (0.8, 0.8, 0.8, 1.0)),
        ("Alpha", "Float", 1.0),
        ("Light Direction", "Vector", (0.4, -0.5, 0.75)),
        ("Shadow Tint", "Color", (0.45, 0.48, 0.72, 1.0)),
        ("Threshold", "Float", 0.08),
        ("Softness", "Float", 0.04),
        ("Rim", "Float", 0.45),
        ("Specular", "Float", 0.25),
    ]
    for nm, kind, default in inputs:
        sock = ng.interface.new_socket(nm, in_out="INPUT", socket_type=f"NodeSocket{kind}")
        sock.default_value = default
    ng.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")

    nodes, links = ng.nodes, ng.links
    gi = nodes.new("NodeGroupInput")
    go = nodes.new("NodeGroupOutput")
    geo = nodes.new("ShaderNodeNewGeometry")

    # Normalize Light Direction & compute N . L
    lnorm = nodes.new("ShaderNodeVectorMath")
    lnorm.operation = "NORMALIZE"
    links.new(gi.outputs["Light Direction"], lnorm.inputs[0])

    ndl = nodes.new("ShaderNodeVectorMath")
    ndl.operation = "DOT_PRODUCT"
    links.new(geo.outputs["Normal"], ndl.inputs[0])
    links.new(lnorm.outputs["Vector"], ndl.inputs[1])

    # Soft cel step
    sub_e = nodes.new("ShaderNodeMath")
    sub_e.operation = "SUBTRACT"
    links.new(gi.outputs["Threshold"], sub_e.inputs[0])
    links.new(gi.outputs["Softness"], sub_e.inputs[1])

    add_e = nodes.new("ShaderNodeMath")
    add_e.operation = "ADD"
    links.new(gi.outputs["Threshold"], add_e.inputs[0])
    links.new(gi.outputs["Softness"], add_e.inputs[1])

    lit = nodes.new("ShaderNodeMapRange")
    lit.interpolation_type = "SMOOTHSTEP"
    lit.clamp = True
    links.new(ndl.outputs["Value"], lit.inputs[0])
    links.new(sub_e.outputs[0], lit.inputs[1])
    links.new(add_e.outputs[0], lit.inputs[2])

    # Shadow color = Base Color * Shadow Tint (cool violet-blue anime shadow)
    shad = nodes.new("ShaderNodeMix")
    shad.data_type = "RGBA"
    shad.blend_type = "MULTIPLY"
    shad.inputs[0].default_value = 1.0
    links.new(gi.outputs["Base Color"], shad.inputs[6])
    links.new(gi.outputs["Shadow Tint"], shad.inputs[7])

    cel_col = nodes.new("ShaderNodeMix")
    cel_col.data_type = "RGBA"
    links.new(lit.outputs[0], cel_col.inputs[0])
    links.new(shad.outputs[2], cel_col.inputs[6])
    links.new(gi.outputs["Base Color"], cel_col.inputs[7])

    # Rim highlight on lit grazing angles
    lw = nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    rim_thresh = nodes.new("ShaderNodeMath")
    rim_thresh.operation = "SUBTRACT"
    rim_thresh.inputs[0].default_value = 1.0
    rim_scale = nodes.new("ShaderNodeMath")
    rim_scale.operation = "MULTIPLY"
    rim_scale.inputs[1].default_value = 0.35
    links.new(gi.outputs["Rim"], rim_scale.inputs[0])
    links.new(rim_scale.outputs[0], rim_thresh.inputs[1])

    rim_step = nodes.new("ShaderNodeMapRange")
    rim_step.interpolation_type = "SMOOTHSTEP"
    rim_step.clamp = True
    links.new(lw.outputs["Facing"], rim_step.inputs[0])
    links.new(rim_thresh.outputs[0], rim_step.inputs[1])
    rim_step.inputs[2].default_value = 1.0

    rim_lit = nodes.new("ShaderNodeMath")
    rim_lit.operation = "MULTIPLY"
    links.new(rim_step.outputs[0], rim_lit.inputs[0])
    links.new(lit.outputs[0], rim_lit.inputs[1])

    rim_amt = nodes.new("ShaderNodeMath")
    rim_amt.operation = "MULTIPLY"
    rim_amt.inputs[1].default_value = 0.45
    links.new(rim_lit.outputs[0], rim_amt.inputs[0])

    with_rim = nodes.new("ShaderNodeMix")
    with_rim.data_type = "RGBA"
    with_rim.blend_type = "SCREEN"
    with_rim.inputs[7].default_value = (1.0, 1.0, 1.0, 1.0)
    links.new(rim_amt.outputs[0], with_rim.inputs[0])
    links.new(cel_col.outputs[2], with_rim.inputs[6])

    # Hard anime specular highlight (hair/metal)
    half_v = nodes.new("ShaderNodeVectorMath")
    half_v.operation = "NORMALIZE"
    add_lv = nodes.new("ShaderNodeVectorMath")
    add_lv.operation = "ADD"
    links.new(lnorm.outputs["Vector"], add_lv.inputs[0])
    links.new(geo.outputs["Incoming"], add_lv.inputs[1])
    links.new(add_lv.outputs["Vector"], half_v.inputs[0])

    ndh = nodes.new("ShaderNodeVectorMath")
    ndh.operation = "DOT_PRODUCT"
    links.new(geo.outputs["Normal"], ndh.inputs[0])
    links.new(half_v.outputs["Vector"], ndh.inputs[1])

    sp_mul = nodes.new("ShaderNodeMath")
    sp_mul.operation = "MULTIPLY"
    sp_mul.inputs[1].default_value = 0.06
    links.new(gi.outputs["Specular"], sp_mul.inputs[0])
    sp_thr = nodes.new("ShaderNodeMath")
    sp_thr.operation = "SUBTRACT"
    sp_thr.inputs[0].default_value = 1.0
    links.new(sp_mul.outputs[0], sp_thr.inputs[1])

    sp_step = nodes.new("ShaderNodeMapRange")
    sp_step.interpolation_type = "SMOOTHSTEP"
    sp_step.clamp = True
    links.new(ndh.outputs["Value"], sp_step.inputs[0])
    links.new(sp_thr.outputs[0], sp_step.inputs[1])
    sp_thr2 = nodes.new("ShaderNodeMath")
    sp_thr2.operation = "ADD"
    sp_thr2.inputs[1].default_value = 0.008
    links.new(sp_thr.outputs[0], sp_thr2.inputs[0])
    links.new(sp_thr2.outputs[0], sp_step.inputs[2])

    sp_lit = nodes.new("ShaderNodeMath")
    sp_lit.operation = "MULTIPLY"
    links.new(sp_step.outputs[0], sp_lit.inputs[0])
    links.new(lit.outputs[0], sp_lit.inputs[1])

    sp_amt = nodes.new("ShaderNodeMath")
    sp_amt.operation = "MULTIPLY"
    sp_amt.inputs[1].default_value = 0.35
    links.new(sp_lit.outputs[0], sp_amt.inputs[0])

    final_col = nodes.new("ShaderNodeMix")
    final_col.data_type = "RGBA"
    final_col.blend_type = "SCREEN"
    final_col.inputs[7].default_value = (1.0, 1.0, 1.0, 1.0)
    links.new(sp_amt.outputs[0], final_col.inputs[0])
    links.new(with_rim.outputs[2], final_col.inputs[6])

    em = nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 0.92
    links.new(final_col.outputs[2], em.inputs["Color"])

    tr = nodes.new("ShaderNodeBsdfTransparent")
    mx = nodes.new("ShaderNodeMixShader")
    links.new(gi.outputs["Alpha"], mx.inputs[0])
    links.new(tr.outputs[0], mx.inputs[1])
    links.new(em.outputs[0], mx.inputs[2])
    links.new(mx.outputs[0], go.inputs[0])
    return ng


def _outline_material(name="R15_AnimeOutline", color=(0.04, 0.035, 0.06)):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    em.inputs["Color"].default_value = _lin(color)
    nt.links.new(geo.outputs["Backfacing"], mx.inputs[0])
    nt.links.new(em.outputs[0], mx.inputs[1])
    nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    mat.use_backface_culling = True
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    return mat


def apply_anime_toon(objects, sun_obj=None, rim=0.40, spec=0.18, shadow_tint=(0.48, 0.50, 0.78),
                     outline=0.010, outline_skip_substr=("face", "head", "hair", "apex", "spike", "lock", "bang", "strand")):
    """Convert selected character meshes to clean EEVEE cel/rim shading + inverted-hull outlines."""
    ng = _ensure_toon_group()
    if sun_obj is None:
        sun_obj = next((o for o in bpy.context.scene.objects if o.type == "LIGHT" and o.data.type == "SUN"), None)
    light_dir = tuple(sun_obj.matrix_world.col[2][:3]) if sun_obj is not None else (0.4, -0.5, 0.75)
    out_mat = _outline_material() if outline > 0 else None

    converted = set()
    for ob in objects:
        if ob.type != "MESH":
            continue
        for mat in ob.data.materials:
            if mat is None or mat.name in converted or mat.name == "R15_AnimeOutline":
                continue
            nt = mat.node_tree
            if nt is None:
                continue
            out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if out is None or bsdf is None:
                continue

            gn = nt.nodes.get("R15_ToonNode") or nt.nodes.new("ShaderNodeGroup")
            gn.name = "R15_ToonNode"
            gn.node_tree = ng
            gn.location = (out.location.x - 220, out.location.y + 180)

            bc = bsdf.inputs["Base Color"]
            if bc.is_linked:
                nt.links.new(bc.links[0].from_socket, gn.inputs["Base Color"])
            else:
                gn.inputs["Base Color"].default_value = bc.default_value

            al = bsdf.inputs.get("Alpha")
            if al is not None:
                if al.is_linked:
                    nt.links.new(al.links[0].from_socket, gn.inputs["Alpha"])
                else:
                    gn.inputs["Alpha"].default_value = al.default_value

            gn.inputs["Shadow Tint"].default_value = (*shadow_tint[:3], 1.0)
            gn.inputs["Rim"].default_value = rim
            gn.inputs["Specular"].default_value = 0.0 if "head" in mat.name.lower() else spec
            gn.inputs["Light Direction"].default_value = light_dir
            nt.links.new(gn.outputs[0], out.inputs["Surface"])
            converted.add(mat.name)

        if out_mat is not None and not any(s in ob.name.lower() for s in outline_skip_substr):
            if out_mat.name not in [m.name for m in ob.data.materials if m]:
                ob.data.materials.append(out_mat)
            out_idx = next(i for i, m in enumerate(ob.data.materials) if m and m.name == out_mat.name)
            mod = ob.modifiers.get("R15_Outline") or ob.modifiers.new("R15_Outline", "SOLIDIFY")
            mod.thickness = outline
            mod.offset = 1.0
            mod.use_flip_normals = True
            mod.material_offset = out_idx
            mod.use_rim = False


def build_impact_compositor(scene, impact_strength=0.0):
    """Build or update a Compositor tree with a keyframeable sakuga B&W Impact Frame node."""
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    comp = nt.nodes.new("CompositorNodeComposite")

    # High-contrast B&W sakuga impact pass
    bw = nt.nodes.new("CompositorNodeRGBToBW")
    ramp = nt.nodes.new("CompositorNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.02, 0.02, 0.04, 1.0)
    e1 = ramp.color_ramp.elements[1]
    e1.position = 0.30
    e1.color = (0.98, 0.99, 1.0, 1.0)

    # High threshold so ONLY strong emissive VFX blooms (never skin/white hair)
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    glare.threshold = 2.4
    glare.size = 6
    glare.mix = -0.45

    mix_impact = nt.nodes.new("CompositorNodeMixRGB")
    mix_impact.name = "ImpactFlashMix"
    mix_impact.blend_type = "MIX"
    mix_impact.inputs[0].default_value = impact_strength

    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], bw.inputs["Image"])
    nt.links.new(bw.outputs["Val"], ramp.inputs["Fac"])
    nt.links.new(glare.outputs["Image"], mix_impact.inputs[1])
    nt.links.new(ramp.outputs["Image"], mix_impact.inputs[2])
    nt.links.new(mix_impact.outputs["Image"], comp.inputs["Image"])
    return mix_impact


def _vfx_glow_material(name, core_rgb, edge_rgb, strength=8.0, fade_v=True):
    """UV-faded glowing EEVEE emission material (zero dark border halos)."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])

    ramp_u = nt.nodes.new("ShaderNodeValToRGB")
    ramp_u.color_ramp.elements[0].position = 0.0
    ramp_u.color_ramp.elements[0].color = (0, 0, 0, 1)
    mid = ramp_u.color_ramp.elements.new(0.5)
    mid.color = (1, 1, 1, 1)
    ramp_u.color_ramp.elements[2].position = 1.0
    ramp_u.color_ramp.elements[2].color = (0, 0, 0, 1)
    nt.links.new(sep.outputs["X"], ramp_u.inputs["Fac"])

    ramp_v = nt.nodes.new("ShaderNodeValToRGB")
    ramp_v.color_ramp.elements[0].position = 0.0
    ramp_v.color_ramp.elements[0].color = (0, 0, 0, 1)
    v_mid = ramp_v.color_ramp.elements.new(0.62)
    v_mid.color = (1, 1, 1, 1)
    ramp_v.color_ramp.elements[2].position = 1.0
    ramp_v.color_ramp.elements[2].color = (0.35, 0.35, 0.35, 1) if fade_v else (1, 1, 1, 1)
    nt.links.new(sep.outputs["Y"], ramp_v.inputs["Fac"])

    alpha_mul = nt.nodes.new("ShaderNodeMath")
    alpha_mul.operation = "MULTIPLY"
    nt.links.new(ramp_u.outputs["Color"], alpha_mul.inputs[0])
    nt.links.new(ramp_v.outputs["Color"], alpha_mul.inputs[1])

    col_mix = nt.nodes.new("ShaderNodeMix")
    col_mix.data_type = "RGBA"
    col_mix.inputs[6].default_value = (*edge_rgb[:3], 1.0)
    col_mix.inputs[7].default_value = (*core_rgb[:3], 1.0)
    nt.links.new(ramp_v.outputs["Color"], col_mix.inputs[0])

    em.inputs["Strength"].default_value = strength
    nt.links.new(col_mix.outputs[2], em.inputs["Color"])
    nt.links.new(alpha_mul.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


def spawn_punch_vfx(pos_blender, fwd_dir=(1.0, -0.3, 0.0), accent_rgb=(0.12, 0.72, 1.0)):
    """Spawn layered Limitless-style anime punch VFX ahead of the fist (clear of the face)."""
    created = []
    pos = Vector(pos_blender)
    fwd = Vector(fwd_dir).normalized()
    yaw_rad = math.atan2(fwd.y, fwd.x) - math.pi / 2.0

    # 1. Crescent punch arcs pushed forward from the fist along punch direction
    arc_origin = pos + fwd * 0.35
    arc_rot = Euler((math.radians(16), math.radians(-18), yaw_rad + math.pi), "XYZ")
    arc_outer = fx.vfx_arc("VFX_PunchArcOuter", radius=1.85, width=0.72, sweep=145, segments=32, taper=True)
    arc_outer.location = arc_origin
    arc_outer.rotation_euler = arc_rot
    arc_outer.data.materials.append(_vfx_glow_material("VFX_ArcOuter", (0.65, 0.94, 1.0), accent_rgb, strength=5.0))
    created.append(arc_outer)

    arc_core = fx.vfx_arc("VFX_PunchArcCore", radius=1.78, width=0.26, sweep=130, segments=32, taper=True)
    arc_core.location = arc_origin
    arc_core.rotation_euler = arc_rot
    arc_core.data.materials.append(_vfx_glow_material("VFX_ArcCore", (1.0, 1.0, 1.0), (0.55, 0.90, 1.0), strength=10.0))
    created.append(arc_core)

    # 2. Ground shockwave ring centered under character/fist
    ring = fx.vfx_ring("VFX_ShockwaveRing", radius=2.35, width=0.42, height=0.22, top_radius=2.85, segments=40)
    ring.location = Vector((pos.x - fwd.x * 0.5, pos.y - fwd.y * 0.5, 0.06))
    ring.data.materials.append(_vfx_glow_material("VFX_RingMat", (0.85, 0.97, 1.0), accent_rgb, strength=4.2, fade_v=False))
    created.append(ring)

    # 3. Tight energy swirl trailing behind the punch forearm
    swirl = fx.vfx_swirl("VFX_EnergySwirl", radius=0.38, height=1.35, width=0.18, turns=1.4, top_radius=0.85, segments=48)
    swirl.location = pos - fwd * 0.8
    swirl.rotation_euler = Euler((math.radians(-85), 0.0, yaw_rad), "XYZ")
    swirl.data.materials.append(_vfx_glow_material("VFX_SwirlMat", (1.0, 1.0, 1.0), accent_rgb, strength=7.5))
    created.append(swirl)

    return created
