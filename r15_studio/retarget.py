"""BVH motion-capture -> R15 retarget adapter using MIT `third_party/kimodo_retarget`.

Converts SOMA (`somaskel77`) BVH files into per-frame Roblox-space `(root_pos, quats_wxyz)`
dicts that drive `R15Rig.set_pose_quat(...)` in Blender 4.2.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KIMODO_RETARGET = os.path.join(ROOT, "third_party", "kimodo_retarget", "retarget")
if KIMODO_RETARGET not in sys.path:
    sys.path.insert(0, KIMODO_RETARGET)

import bvh as bvh_mod  # noqa: E402
import bvh_to_r15  # noqa: E402


def load_bvh_to_r15_frames(bvh_path, forward_axis="z", scale_studs_per_meter=3.571, target_fps=None):
    """Parse a SOMA BVH file and retarget all frames to R15 local `(w, x, y, z)` quaternions.

    Returns dict `{fps, frame_count, frames: [{"root_pos": (x,y,z), "quats": {part: (w,x,y,z)}}, ...]}`.
    """
    anim = bvh_mod.Bvh.from_file(bvh_path)
    frames, eff_fps = bvh_to_r15.retarget_animation(
        anim, forward_axis=forward_axis, studs_per_meter=scale_studs_per_meter
    )
    if target_fps is not None:
        frames, eff_fps = bvh_to_r15.resample(frames, eff_fps, float(target_fps))

    out = []
    for f in frames:
        root_pos = tuple(f["LowerTorso"][0])
        quats = {
            part: tuple(q_wxyz)
            for part, (_, q_wxyz) in f.items()
            if part != "HumanoidRootPart"
        }
        out.append({"root_pos": root_pos, "quats": quats})
    return {"fps": eff_fps, "frame_count": len(out), "frames": out}
