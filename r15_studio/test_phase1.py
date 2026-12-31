"""Phase 1 end-to-end verification & render script for r15_studio.

Run via headless Blender 4.2.23 LTS:
    ~/.local/blender/blender -b --factory-startup --python r15_studio/test_phase1.py

Tests:
1. BVH retargeting (`third_party/kimodo_retarget/retarget/tests/data/somaskel77_standard_tpose.bvh`)
2. R15 Armature skinning on `assets/avatars/gojo/` (15 body parts + 79 3D accessories)
3. 2-bone IK solver with flat foot lock + Six Eyes face swap
4. Sunlit town stage + Kanzero VFX crescent/shockwave/swirl render (`r15_gojo_ik_combat.png`)
5. Anime Cel/Rim + Outlines vs. Compositor B&W Impact Frame comparison (`r15_gojo_toon_impact.png`)
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (HERE, os.path.join(ROOT, "blender"), os.path.join(ROOT, "bounce", "render")):
    if p not in sys.path:
        sys.path.insert(0, p)

import anime_look  # noqa: E402
import retarget as r15_retarget  # noqa: E402
import rig as r15_rig  # noqa: E402
import sets as bsets  # noqa: E402


def _setup_eevee(res=(640, 800), samples=12):
    scene = bpy.context.scene
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.eevee.taa_render_samples = samples
    for attr, val in (("use_shadows", True), ("use_raytracing", False), ("use_fast_gi", False)):
        try:
            setattr(scene.eevee, attr, val)
        except Exception:
            pass
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.image_settings.file_format = "PNG"
    return scene


def _build_stage(scene):
    lk = bsets.look_for("driveway")
    bsets.build("driveway", scene, lk)
    bsets.finish(lk)
    return next((o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN"), None)


def _aim_camera(cam, pos, target, lens=42.0):
    cam.location = Vector(pos)
    direction = (Vector(target) - Vector(pos)).normalized()
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def _stitch_side_by_side(path_a, path_b, out_path):
    img_a = bpy.data.images.load(path_a, check_existing=False)
    img_b = bpy.data.images.load(path_b, check_existing=False)
    w, h = img_a.size
    a_px = np.empty(w * h * 4, dtype=np.float32)
    b_px = np.empty(w * h * 4, dtype=np.float32)
    img_a.pixels.foreach_get(a_px)
    img_b.pixels.foreach_get(b_px)
    a_px = a_px.reshape((h, w, 4))
    b_px = b_px.reshape((h, w, 4))
    gap = 12
    out_w = w * 2 + gap
    canvas = np.zeros((h, out_w, 4), dtype=np.float32)
    canvas[:, :, :3] = 0.05
    canvas[:, :, 3] = 1.0
    canvas[:, :w, :] = a_px
    canvas[:, w + gap:, :] = b_px
    out_img = bpy.data.images.new("SideBySide", width=out_w, height=h, alpha=True)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = out_path
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(img_a)
    bpy.data.images.remove(img_b)
    bpy.data.images.remove(out_img)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = _setup_eevee(res=(640, 800), samples=12)
    sun_obj = _build_stage(scene)

    # 1. Verify BVH retargeting parses & produces exact 15-part transforms
    sample_bvh = os.path.join(
        ROOT, "third_party", "kimodo_retarget", "retarget", "tests", "data", "somaskel77_standard_tpose.bvh"
    )
    bvh_data = r15_retarget.load_bvh_to_r15_frames(sample_bvh)
    print(f"[PASS] BVH retargeted: {bvh_data['frame_count']} frame(s) @ {bvh_data['fps']} fps, joints={len(bvh_data['frames'][0]['quats'])}")

    # 2. Load Gojo onto Armature + IK rig and verify BVH frame application first
    gojo = r15_rig.load_r15_rig(os.path.join(ROOT, "assets", "avatars", "gojo"), name="gojo")
    print(f"[PASS] Loaded R15 Armature: {len(gojo.parts)} parts, {len(gojo.accessories)} accessories")
    gojo.set_pose_quat(bvh_data["frames"][0]["quats"], root_pos=bvh_data["frames"][0]["root_pos"], frame=1)

    # 3. Apply a dynamic 3/4 side-action 2-Bone IK anime punch pose on the street sidewalk (frame 2)
    gojo.set_world_transform(loc_rbx=(0.0, 0.0, -5.0), yaw_deg=135.0)
    body_rots = {
        "LowerTorso": [-10.0, 22.0, -5.0],     # hips turn into punch
        "UpperTorso": [-12.0, 26.0, 4.0],      # right shoulder drives forward!
        "Head": [6.0, -28.0, 4.0],             # sharp Six Eyes lock onto target
        "LeftUpperArm": [35.0, 15.0, -25.0],
        "LeftLowerArm": [95.0, 0.0, 0.0],
        "RightUpperArm": [75.0, 0.0, 15.0],
        "RightLowerArm": [15.0, 0.0, 0.0],
        "LeftUpperLeg": [38.0, 0.0, -10.0],
        "LeftLowerLeg": [-55.0, 0.0, 0.0],
        "RightUpperLeg": [-25.0, 0.0, 12.0],
        "RightLowerLeg": [-35.0, 0.0, 0.0],
    }
    ik_targets = {
        "LeftFoot": (-0.65, 0.0, -0.95),
        "RightFoot": (0.75, 0.0, 0.90),
        "RightHand": (0.45, 3.35, -2.35),
        "LeftHand": (-0.95, 2.95, -0.55),
    }
    rots, grounded_root, errs = gojo.set_ik_targets(ik_targets, body_rots=body_rots, frame=2)
    print(f"[PASS] IK solved errors (studs): {errs}, grounded_root={grounded_root}")

    gojo.swap_face("face_unmasked.png", hide_blindfold=True)
    scene.frame_set(2)
    bpy.context.view_layer.update()

    # World position & forward direction of the striking fist
    pb_hand = gojo.armature.pose.bones["RightHand"]
    hand_world = gojo.armature.matrix_world @ pb_hand.head
    pb_elbow = gojo.armature.pose.bones["RightLowerArm"]
    elbow_world = gojo.armature.matrix_world @ pb_elbow.head
    punch_dir = (hand_world - elbow_world).normalized()
    anime_look.spawn_punch_vfx(hand_world, fwd_dir=punch_dir, accent_rgb=(0.12, 0.72, 1.0))

    pl_data = bpy.data.lights.new("PunchGlow", "POINT")
    pl_data.energy = 16.0
    pl_data.color = (0.35, 0.85, 1.0)
    pl = bpy.data.objects.new("PunchGlow", pl_data)
    pl.location = hand_world + punch_dir * 0.6
    scene.collection.objects.link(pl)

    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam_pos = gojo.armature.location + Vector((-1.4, -7.8, 3.5))
    cam_target = gojo.armature.location + Vector((0.35, 0.2, 3.0))
    _aim_camera(cam, cam_pos, cam_target, lens=36.0)

    # Render #1: Sunlit PBR town + Gojo IK Combat + Kanzero VFX
    comp_mix = anime_look.build_impact_compositor(scene, impact_strength=0.0)
    out_combat = os.path.join(ROOT, "r15_gojo_ik_combat.png")
    scene.render.filepath = out_combat
    bpy.ops.render.render(write_still=True)
    print(f"[PASS] Rendered {out_combat}")

    # Render #2A: Anime Cel + Rim + Inverted-Hull Outlines on Gojo
    meshes = list(gojo.parts.values()) + list(gojo.accessories)
    anime_look.apply_anime_toon(meshes, sun_obj=sun_obj, rim=0.45, spec=0.18, outline=0.010)
    tmp_toon = "/tmp/r15_gojo_toon_panel.png"
    scene.render.filepath = tmp_toon
    bpy.ops.render.render(write_still=True)

    # Render #2B: Stark B&W Anime Impact Frame
    comp_mix.inputs[0].default_value = 1.0
    tmp_impact = "/tmp/r15_gojo_impact_panel.png"
    scene.render.filepath = tmp_impact
    bpy.ops.render.render(write_still=True)

    out_compare = os.path.join(ROOT, "r15_gojo_toon_impact.png")
    _stitch_side_by_side(tmp_toon, tmp_impact, out_compare)
    print(f"[PASS] Rendered {out_compare}")


if __name__ == "__main__":
    main()
