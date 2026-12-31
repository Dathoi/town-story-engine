"""Blender 4.2 Armature-based R15 loader with rigid part + accessory skinning and IK posing.

Builds a real Blender Armature (`<name>_rig`) matching every part's exact pivot and parent
from `assets/avatars/<name>/avatar.json`, skins all 15 R15 parts and all 3D accessories rigidly
via vertex groups + ARMATURE modifier, and exposes clean FK, IK, BVH, and face-swap methods.

Blender space: X right, Y forward (-Z_rbx), Z up (+Y_rbx). Character stands with soles at Z = 0.
"""
import json
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if os.path.join(ROOT, "blender") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "blender"))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import ik as r15_ik  # noqa: E402
import rbx_import  # noqa: E402

# Maps Roblox space (x, y, z) -> Blender space (x, -z, y)
M_CONV = Matrix(((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0))).to_3x3()
M_CONV_T = M_CONV.transposed()


def _skin_object_to_bone(ob, arm_obj, bone_name):
    vg = ob.vertex_groups.get(bone_name) or ob.vertex_groups.new(name=bone_name)
    v_indices = list(range(len(ob.data.vertices)))
    if v_indices:
        vg.add(v_indices, 1.0, "REPLACE")
    mod = ob.modifiers.get("Armature") or ob.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True


class R15Rig:
    """Posable Blender 4.2 Armature wrapper for any 15-part R15 avatar."""

    def __init__(self, name, avatar_dir, arm_obj, parts, accessories, spec, collection, data):
        self.name = name
        self.avatar_dir = avatar_dir
        self.armature = arm_obj
        self.parts = parts
        self.accessories = accessories
        self.spec = spec
        self.collection = collection
        self.data = data
        self.root_part = spec["joints"][0]["name"]
        self._rest_3x3 = {
            b.name: b.matrix_local.to_3x3().copy()
            for b in arm_obj.data.bones
        }
        self._rest_root_piv = Vector(
            rbx_import.conv(data["parts"][self.root_part]["pivot"])
        ) + Vector((0.0, 0.0, spec["ground_shift_y"]))
        self.blindfold_objects = [
            ob for ob in accessories
            if "blindfold" in ob.name.lower() or "knot" in ob.name.lower() or "tail" in ob.name.lower()
        ]

    def _rbx_mat3_to_bone_quat(self, bone_name, R_rbx_3x3):
        rest = self._rest_3x3[bone_name]
        dR_arm = M_CONV @ R_rbx_3x3 @ M_CONV_T
        R_basis = rest.transposed() @ dR_arm @ rest
        return R_basis.to_quaternion()

    def set_pose_deg(self, rots_deg, root_pos=(0.0, 0.0, 0.0), frame=None):
        """Pose bones from Roblox-space `[rx, ry, rz]` degree angles (CFrame.Angles order Rx*Ry*Rz)."""
        quats = {}
        for jname, ang in (rots_deg or {}).items():
            if jname not in self._rest_3x3:
                continue
            m_tup = r15_ik.angles_deg_to_mat3(ang)
            R_rbx = Matrix((
                (m_tup[0], m_tup[1], m_tup[2]),
                (m_tup[3], m_tup[4], m_tup[5]),
                (m_tup[6], m_tup[7], m_tup[8]),
            ))
            quats[jname] = R_rbx.to_quaternion()  # (w, x, y, z)
        self.set_pose_quat(quats, root_pos=root_pos, frame=frame)

    def set_pose_quat(self, quats_wxyz, root_pos=(0.0, 0.0, 0.0), frame=None):
        """Pose bones from Roblox-space local `(w, x, y, z)` quaternions + root offset in studs."""
        pb_root = self.armature.pose.bones[self.root_part]
        rest_root = self._rest_3x3[self.root_part]
        off_arm = rbx_import.conv(root_pos)
        pb_root.location = rest_root.transposed() @ off_arm
        if frame is not None:
            pb_root.keyframe_insert("location", frame=frame)

        for j in self.spec["joints"]:
            bname = j["name"]
            pb = self.armature.pose.bones[bname]
            pb.rotation_mode = "QUATERNION"
            if bname in quats_wxyz:
                q = Quaternion(quats_wxyz[bname])
                R_rbx = q.to_matrix()
                pb.rotation_quaternion = self._rbx_mat3_to_bone_quat(bname, R_rbx)
            else:
                pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            if frame is not None:
                pb.keyframe_insert("rotation_quaternion", frame=frame)

    def set_ik_targets(self, targets_rbx, body_rots=None, root_pos=(0.0, 0.0, 0.0),
                       auto_ground=True, frame=None):
        """Solve 2-bone IK + flat foot lock in Roblox space and apply to the Blender Armature."""
        rots, grounded_root, errors = r15_ik.solve_ik_pose(
            self.spec, targets_rbx, base_rots=body_rots, root_pos=root_pos, auto_ground=auto_ground
        )
        self.set_pose_deg(rots, root_pos=grounded_root, frame=frame)
        return rots, grounded_root, errors

    def swap_face(self, tex_filename, hide_blindfold=None):
        """Swap Head face decal image (e.g. 'face.png' <-> 'face_unmasked.png') and toggle blindfold."""
        head_ob = self.parts.get("Head")
        if head_ob and head_ob.data.materials:
            mat = head_ob.data.materials[0]
            tex_path = os.path.join(self.avatar_dir, tex_filename)
            if os.path.exists(tex_path):
                img = bpy.data.images.load(tex_path, check_existing=True)
                for node in mat.node_tree.nodes:
                    if node.type == "TEX_IMAGE":
                        node.image = img
        if hide_blindfold is not None:
            for ob in self.blindfold_objects:
                ob.hide_render = bool(hide_blindfold)
                ob.hide_viewport = bool(hide_blindfold)

    def set_world_transform(self, loc_rbx=(0.0, 0.0, 0.0), yaw_deg=0.0):
        """Move and rotate the entire character root on stage (Roblox x,y,z -> Blender)."""
        import math
        self.armature.location = rbx_import.conv(loc_rbx)
        self.armature.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))


def load_r15_rig(avatar_dir, name=None, collection=None):
    """Build a skinned Blender 4.2 Armature R15 rig from `avatar_dir/avatar.json`."""
    avatar_dir = os.path.abspath(avatar_dir)
    data = json.load(open(os.path.join(avatar_dir, "avatar.json"), encoding="utf-8-sig"))
    name = name or data.get("name", os.path.basename(avatar_dir))
    if collection is None:
        collection = bpy.data.collections.new(name + "_col")
        bpy.context.scene.collection.children.link(collection)

    spec = r15_ik.build_rig_spec(data)
    shift = Vector((0.0, 0.0, spec["ground_shift_y"]))

    # 1. Build Armature & Bones
    arm_data = bpy.data.armatures.new(name + "_arm")
    arm_obj = bpy.data.objects.new(name + "_rig", arm_data)
    arm_obj.show_in_front = True
    collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    # Compute child map to give each bone an intuitive tail direction (used for Blender visual clarity)
    children = {}
    for j in spec["joints"]:
        children.setdefault(j["parent"], []).append(j["name"])

    edit_bones = {}
    for j in spec["joints"]:
        pname = j["name"]
        p_data = data["parts"][pname]
        head = rbx_import.conv(p_data["pivot"]) + shift
        # Choose clean tail along limb direction or +Z up
        tail_dir = Vector((0.0, 0.0, 0.35))
        if pname in ("UpperTorso", "LowerTorso", "Head"):
            tail_dir = Vector((0.0, 0.0, 0.45))
        elif "Arm" in pname or "Hand" in pname or "Leg" in pname:
            tail_dir = Vector((0.0, 0.0, -0.4))
        elif "Foot" in pname:
            tail_dir = Vector((0.0, 0.35, 0.0))

        # Prefer pointing straight to primary child pivot when length is non-zero
        ch_list = [c for c in children.get(pname, []) if c in data["parts"]]
        if pname == "LowerTorso" and "UpperTorso" in ch_list:
            ch_piv = rbx_import.conv(data["parts"]["UpperTorso"]["pivot"]) + shift
            if (ch_piv - head).length > 0.05:
                tail_dir = ch_piv - head
        elif pname == "UpperTorso" and "Head" in ch_list:
            ch_piv = rbx_import.conv(data["parts"]["Head"]["pivot"]) + shift
            if (ch_piv - head).length > 0.05:
                tail_dir = ch_piv - head
        elif len(ch_list) == 1:
            ch_piv = rbx_import.conv(data["parts"][ch_list[0]]["pivot"]) + shift
            if (ch_piv - head).length > 0.05:
                tail_dir = ch_piv - head

        eb = arm_data.edit_bones.new(pname)
        eb.head = head
        eb.tail = head + tail_dir
        eb.roll = 0.0
        if j["parent"] and j["parent"] in edit_bones:
            eb.parent = edit_bones[j["parent"]]
            eb.use_connect = False
        edit_bones[pname] = eb

    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"

    # 2. Build 15 body meshes and skin rigidly to matching bone
    parts = {}
    body_mats = {}

    def body_mat_for(tex):
        if tex not in body_mats:
            stem = os.path.splitext(os.path.basename(tex))[0]
            body_mats[tex] = rbx_import.body_material("%s_%s" % (name, stem), os.path.join(avatar_dir, tex))
        return body_mats[tex]

    for j in spec["joints"]:
        pname = j["name"]
        p = data["parts"][pname]
        tex = p.get("texture")
        if pname == "Head" and tex:
            mat = rbx_import.head_material(name + "_head", os.path.join(avatar_dir, tex), p.get("color", [0.7, 0.7, 0.7]))
        elif tex:
            mat = body_mat_for(tex)
        else:
            mat = rbx_import.solid_material("%s_%s" % (name, pname), p.get("color", [0.7, 0.7, 0.7]))
        ob = rbx_import.make_mesh("%s_%s" % (name, pname), p, mat, collection)
        ob.parent = arm_obj
        ob.location = rbx_import.conv(p["center"]) + shift
        _skin_object_to_bone(ob, arm_obj, pname)
        parts[pname] = ob

    # 3. Build all 3D accessories and skin each rigidly to its target R15 bone
    acc_objects = []
    for idx, a in enumerate(data.get("accessories", [])):
        target_part = a.get("part", spec["joints"][0]["name"])
        if target_part not in data["parts"]:
            target_part = spec["joints"][0]["name"]
        tex = os.path.join(avatar_dir, a["texture"]) if a.get("texture") else None
        mat = rbx_import.accessory_material(
            "%s_acc_%s_%d" % (name, a.get("id", a["name"]), idx),
            tex,
            a.get("tint", [1.0, 1.0, 1.0]),
            alpha=bool(a.get("alpha", False)),
        )
        ob = rbx_import.make_mesh("%s_%s" % (name, a["name"]), a, mat, collection)
        ob.parent = arm_obj
        loc = rbx_import.conv(data["parts"][target_part]["center"]) + shift
        if a.get("offset"):
            loc = loc + rbx_import.conv(a["offset"])
        ob.location = loc
        _skin_object_to_bone(ob, arm_obj, target_part)
        acc_objects.append(ob)

    return R15Rig(name, avatar_dir, arm_obj, parts, acc_objects, spec, collection, data)
