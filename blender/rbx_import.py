"""Blender side: build a posable R6 avatar from assets/avatars/<name>/avatar.json.

Roblox space (x right, y up, -z forward, studs) -> Blender (x, -z, y). 1 stud = 1 unit.
The avatar faces Blender +Y.

Returned rig: dict with 'root' (empty at the feet) and 'joints' {part name: empty}.
Rotate a joint empty to pose that limb (R6 parts are rigid, exactly like in Roblox).
"""
import json
import os

import bpy
from mathutils import Vector


def conv(p):
    return Vector((p[0], -p[2], p[1]))


def lin(c):
    """sRGB 0..1 -> linear, for colours typed in as hex."""
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c[:3])


def _image(path):
    img = bpy.data.images.load(path, check_existing=True)
    return img


def _principled(name, roughness=0.6):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = roughness
    return mat, nt, bsdf


def _tex_node(nt, path, interpolation="Linear"):
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = _image(path)
    node.interpolation = interpolation
    node.extension = "EXTEND"
    return node


def solid_material(name, color, roughness=0.62):
    """Plain matte/principled colour material for untextured template or accessory meshes."""
    mat, nt, bsdf = _principled(name, roughness)
    c = lin(color)
    bsdf.inputs["Base Color"].default_value = (c[0], c[1], c[2], 1.0)
    return mat


def body_material(name, tex_path):
    mat, nt, bsdf = _principled(name, 0.62)
    tex = _tex_node(nt, tex_path)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def head_material(name, face_path, color):
    """Skin colour with the face decal alpha-blended on top (how Roblox draws faces)."""
    mat, nt, bsdf = _principled(name, 0.62)
    color = lin(color)
    tex = _tex_node(nt, face_path, "Cubic")
    tex.extension = "CLIP"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    # Mix node (RGBA mode): inputs 0=Factor, 6=A colour, 7=B colour; outputs 2=colour result
    mix.inputs[6].default_value = (color[0], color[1], color[2], 1)
    nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(tex.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return mat


def accessory_material(name, tex_path, tint, alpha=False):
    mat, nt, bsdf = _principled(name, 0.7)
    tint = lin(tint)
    if tex_path:
        tex = _tex_node(nt, tex_path)
        if tuple(round(t, 3) for t in tint) != (1, 1, 1):
            mul = nt.nodes.new("ShaderNodeMix")
            mul.data_type = "RGBA"
            mul.blend_type = "MULTIPLY"
            mul.inputs[0].default_value = 1
            mul.inputs[7].default_value = (tint[0], tint[1], tint[2], 1)
            nt.links.new(tex.outputs["Color"], mul.inputs[6])
            nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha and "Alpha" in bsdf.inputs:
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    else:
        bsdf.inputs["Base Color"].default_value = (tint[0], tint[1], tint[2], 1)
    return mat


def make_mesh(name, g, material, collection):
    me = bpy.data.meshes.new(name)
    me.from_pydata([conv(v) for v in g["verts"]], [], g["faces"])
    uv = me.uv_layers.new(name="UVMap")
    uvs = g["uvs"]
    for loop in me.loops:
        u, v = uvs[loop.vertex_index]
        uv.data[loop.index].uv = (u, 1.0 - v)
    for p in me.polygons:
        p.use_smooth = True
    me.validate()
    me.update()
    if len(me.vertices) == len(g.get("normals", [])):
        try:
            me.normals_split_custom_set_from_vertices([conv(n).normalized() for n in g["normals"]])
        except Exception as e:  # keep going with auto normals
            print("custom normals skipped for", name, e)
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    collection.objects.link(ob)
    return ob


def _empty(name, collection, size=0.3):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    collection.objects.link(e)
    return e


def _part_order(parts_dict):
    """Topological order (parents before children) so multi-level R15 hierarchies build cleanly."""
    order, seen = [], set()

    def visit(pname):
        if pname in seen:
            return
        par = parts_dict[pname].get("parent")
        if par is not None and par in parts_dict:
            visit(par)
        seen.add(pname)
        order.append(pname)

    for k in parts_dict:
        visit(k)
    return order


def import_avatar(avatar_dir, name=None):
    data = json.load(open(os.path.join(avatar_dir, "avatar.json"), encoding="utf-8-sig"))
    name = name or data["name"]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)

    root = _empty(name + "_root", col, 1.0)          # at the feet
    parts, joints = {}, {}
    body_mats = {}

    def body_mat_for(tex):
        if tex not in body_mats:          # R6: one atlas (body.png); R15: one texture per limb/sheet
            stem = os.path.splitext(os.path.basename(tex))[0]
            body_mats[tex] = body_material("%s_%s" % (name, stem), os.path.join(avatar_dir, tex))
        return body_mats[tex]

    # Build parents before children (works for both 1-level R6 and 3-4-level R15 chains)
    for pname in _part_order(data["parts"]):
        p = data["parts"][pname]
        tex = p.get("texture")
        if pname == "Head" and tex:
            mat = head_material(name + "_head", os.path.join(avatar_dir, tex), p.get("color", [0.7, 0.7, 0.7]))
        elif tex:
            mat = body_mat_for(tex)
        else:
            mat = solid_material("%s_%s" % (name, pname), p.get("color", [0.7, 0.7, 0.7]))
        joint = _empty("%s_%s_joint" % (name, pname), col)
        ob = make_mesh("%s_%s" % (name, pname), p, mat, col)
        if p["parent"] is None:
            joint.parent = root
            joint.location = conv(p["pivot"]) + Vector((0, 0, 3.0))   # torso/root origin sits relative to soles at z=-3
            ob.parent = joint
            ob.location = conv(p["center"]) - conv(p["pivot"])
        else:
            par_center = conv(data["parts"][p["parent"]]["center"])
            joint.parent = parts[p["parent"]]
            joint.location = conv(p["pivot"]) - par_center
            ob.parent = joint
            ob.location = conv(p["center"]) - conv(p["pivot"])
        parts[pname], joints[pname] = ob, joint

    for a in data.get("accessories", []):
        tex = os.path.join(avatar_dir, a["texture"]) if a.get("texture") else None
        mat = accessory_material("%s_acc_%s" % (name, a.get("id", a["name"])), tex,
                                 a.get("tint", [1.0, 1.0, 1.0]), alpha=bool(a.get("alpha", False)))
        ob = make_mesh("%s_%s" % (name, a["name"]), a, mat, col)
        ob.parent = parts.get(a.get("part"), root)
        if a.get("offset"):
            ob.location = conv(a["offset"])

    root_part = data.get("root_part") or next(
        (k for k, v in data["parts"].items() if v.get("parent") is None), "Torso"
    )
    return dict(root=root, joints=joints, parts=parts, collection=col, height=data.get("height", 1.0),
                type=data.get("rig", "R6"), root_part=root_part, data=data)
