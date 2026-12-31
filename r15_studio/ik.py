"""Pure-Python 2-bone IK solver & R15 forward kinematics with flat foot locking.

Ported and adapted from MIT-licensed `third_party/openrig_ik/core/{rig.js,ik.js}`
to work both with default R15 dimensions and exact `avatar.json` pivots/centers
(e.g., `assets/avatars/gojo/`, `assets/templates/r15_anime/`).

All coordinates in this module use Roblox R15 space:
    +X = right, +Y = up (0.0 = ground/floor), -Z = forward (facing direction).
Rotations `[rx, ry, rz]` are in degrees matching `CFrame.Angles(x, y, z)` (= Rx * Ry * Rz).
"""
import math

R15_ORDER = [
    "LowerTorso",
    "UpperTorso",
    "Head",
    "LeftUpperArm",
    "LeftLowerArm",
    "LeftHand",
    "RightUpperArm",
    "RightLowerArm",
    "RightHand",
    "LeftUpperLeg",
    "LeftLowerLeg",
    "LeftFoot",
    "RightUpperLeg",
    "RightLowerLeg",
    "RightFoot",
]

# Plausible R15 joint limits in degrees [min, max] for [x, y, z].
# LowerTorso allows full 360+ spins/flips; limbs respect natural anime combat articulation.
R15_LIMITS = {
    "LowerTorso": [(-360.0, 360.0), (-360.0, 360.0), (-360.0, 360.0)],
    "UpperTorso": [(-65.0, 45.0), (-75.0, 75.0), (-40.0, 40.0)],
    "Head": [(-55.0, 55.0), (-85.0, 85.0), (-40.0, 40.0)],
    "LeftUpperArm": [(-75.0, 180.0), (-110.0, 110.0), (-180.0, 75.0)],
    "RightUpperArm": [(-75.0, 180.0), (-110.0, 110.0), (-75.0, 180.0)],
    "LeftLowerArm": [(0.0, 155.0), (-95.0, 95.0), (-15.0, 15.0)],
    "RightLowerArm": [(0.0, 155.0), (-95.0, 95.0), (-15.0, 15.0)],
    "LeftHand": [(-75.0, 75.0), (-50.0, 50.0), (-45.0, 45.0)],
    "RightHand": [(-75.0, 75.0), (-50.0, 50.0), (-45.0, 45.0)],
    "LeftUpperLeg": [(-65.0, 135.0), (-50.0, 50.0), (-75.0, 25.0)],
    "RightUpperLeg": [(-65.0, 135.0), (-50.0, 50.0), (-25.0, 75.0)],
    "LeftLowerLeg": [(-155.0, 0.0), (-15.0, 15.0), (-15.0, 15.0)],
    "RightLowerLeg": [(-155.0, 0.0), (-15.0, 15.0), (-15.0, 15.0)],
    "LeftFoot": [(-55.0, 45.0), (-25.0, 25.0), (-25.0, 25.0)],
    "RightFoot": [(-55.0, 45.0), (-25.0, 25.0), (-25.0, 25.0)],
}

IK_CHAINS = {
    "RightHand": {"joints": ("RightUpperArm", "RightLowerArm"), "end": "RightHand", "foot": False},
    "LeftHand": {"joints": ("LeftUpperArm", "LeftLowerArm"), "end": "LeftHand", "foot": False},
    "RightFoot": {"joints": ("RightUpperLeg", "RightLowerLeg"), "end": "RightFoot", "foot": True},
    "LeftFoot": {"joints": ("LeftUpperLeg", "LeftLowerLeg"), "end": "LeftFoot", "foot": True},
}

_PARAMS = ((0, 0), (0, 1), (0, 2), (1, 0))


def _clamp(v, lo, hi):
    return lo if v < lo else (hi if v > hi else v)


def mul3(a, b):
    return (
        a[0] * b[0] + a[1] * b[3] + a[2] * b[6],
        a[0] * b[1] + a[1] * b[4] + a[2] * b[7],
        a[0] * b[2] + a[1] * b[5] + a[2] * b[8],
        a[3] * b[0] + a[4] * b[3] + a[5] * b[6],
        a[3] * b[1] + a[4] * b[4] + a[5] * b[7],
        a[3] * b[2] + a[4] * b[5] + a[5] * b[8],
        a[6] * b[0] + a[7] * b[3] + a[8] * b[6],
        a[6] * b[1] + a[7] * b[4] + a[8] * b[7],
        a[6] * b[2] + a[7] * b[5] + a[8] * b[8],
    )


def rot_vec(R, v):
    return (
        R[0] * v[0] + R[1] * v[1] + R[2] * v[2],
        R[3] * v[0] + R[4] * v[1] + R[5] * v[2],
        R[6] * v[0] + R[7] * v[1] + R[8] * v[2],
    )


def angles_deg_to_mat3(rot):
    rx, ry, rz = rot
    cx, sx = math.cos(math.radians(rx)), math.sin(math.radians(rx))
    cy, sy = math.cos(math.radians(ry)), math.sin(math.radians(ry))
    cz, sz = math.cos(math.radians(rz)), math.sin(math.radians(rz))
    mx = (1.0, 0.0, 0.0, 0.0, cx, -sx, 0.0, sx, cx)
    my = (cy, 0.0, sy, 0.0, 1.0, 0.0, -sy, 0.0, cy)
    mz = (cz, -sz, 0.0, sz, cz, 0.0, 0.0, 0.0, 1.0)
    return mul3(mul3(mx, my), mz)


def mat3_to_euler_deg(R):
    d = 180.0 / math.pi
    y = math.asin(max(-1.0, min(1.0, R[2])))
    if abs(R[2]) < 0.9999:
        return [math.atan2(-R[5], R[8]) * d, y * d, math.atan2(-R[1], R[0]) * d]
    return [math.atan2(R[7], R[4]) * d, y * d, 0.0]


def quat_wxyz_to_mat3(q):
    w, x, y, z = q
    return (
        1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
        2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
        2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y),
    )


def build_rig_spec(avatar_data):
    """Extract ordered R15 joints, centers, and sole offset directly from avatar.json."""
    parts = avatar_data["parts"]
    order = []
    seen = set()

    def visit(p):
        if p in seen:
            return
        par = parts[p].get("parent")
        if par and par in parts:
            visit(par)
        seen.add(p)
        order.append(p)

    for k in R15_ORDER:
        if k in parts:
            visit(k)
    for k in parts:
        visit(k)

    # Measure lowest foot Y in avatar rest space (verts are local to part["center"])
    foot_mins = []
    for fname in ("LeftFoot", "RightFoot"):
        if fname in parts:
            fp = parts[fname]
            if fp.get("verts"):
                foot_mins.append(fp["center"][1] + min(v[1] for v in fp["verts"]))
            else:
                foot_mins.append(fp["center"][1] - 0.15)
    ground_shift_y = -min(foot_mins) if foot_mins else 3.0

    # Store each part's pivot & center with +ground_shift_y so soles rest at y=0
    joints = []
    sole_offsets = {}
    for pname in order:
        p = parts[pname]
        par = p.get("parent")
        piv = (p["pivot"][0], p["pivot"][1] + ground_shift_y, p["pivot"][2])
        cen = (p["center"][0], p["center"][1] + ground_shift_y, p["center"][2])
        if par is None:
            rel_piv = piv
        else:
            par_piv = (
                parts[par]["pivot"][0],
                parts[par]["pivot"][1] + ground_shift_y,
                parts[par]["pivot"][2],
            )
            rel_piv = (piv[0] - par_piv[0], piv[1] - par_piv[1], piv[2] - par_piv[2])
        joints.append({
            "name": pname,
            "parent": par,
            "rel_piv": rel_piv,
            "center_off": (cen[0] - piv[0], cen[1] - piv[1], cen[2] - piv[2]),
            "rest_piv": piv,
            "rest_cen": cen,
        })
        if pname in ("LeftFoot", "RightFoot"):
            sole_offsets[pname] = min(v[1] for v in p["verts"]) if p.get("verts") else -0.15

    return {
        "joints": joints,
        "sole_offsets": sole_offsets,
        "ground_shift_y": ground_shift_y,
        "limits": R15_LIMITS,
    }


def solve_fk(spec, rots=None, root_pos=(0.0, 0.0, 0.0)):
    """Compute world transform `(pivot_pos, center_pos, R)` for every R15 part."""
    rots = rots or {}
    world = {}
    I = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
    for j in spec["joints"]:
        pname = j["name"]
        par = j["parent"]
        r_spec = rots.get(pname)
        if r_spec is None:
            R_loc = I
        elif len(r_spec) == 4:
            R_loc = quat_wxyz_to_mat3(r_spec)
        else:
            R_loc = angles_deg_to_mat3(r_spec)
        if par is None:
            rx, ry, rz = j["rel_piv"]
            piv = (rx + root_pos[0], ry + root_pos[1], rz + root_pos[2])
            R = R_loc
        else:
            par_w = world[par]
            p_piv, p_R = par_w["pivot"], par_w["R"]
            off = rot_vec(p_R, j["rel_piv"])
            piv = (p_piv[0] + off[0], p_piv[1] + off[1], p_piv[2] + off[2])
            R = mul3(p_R, R_loc)
        c_off = rot_vec(R, j["center_off"])
        cen = (piv[0] + c_off[0], piv[1] + c_off[1], piv[2] + c_off[2])
        world[pname] = {"pivot": piv, "center": cen, "R": R}
    return world


def _solve_linear(A, b):
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r == c:
                continue
            f = M[r][c] / M[c][c]
            for k in range(c, n + 1):
                M[r][k] -= f * M[c][k]
    return [M[i][n] / M[i][i] for i in range(n)]


def solve_chain(spec, chain_name, target_pos, base_rots, root_pos=(0.0, 0.0, 0.0), flat_foot=True):
    """Damped least-squares 2-bone IK solver for an R15 hand or foot target (world Roblox space).

    Returns `(updated_rots_dict, error_studs)`.
    """
    chain = IK_CHAINS[chain_name]
    end_name = chain["end"]
    if chain["foot"]:
        # Target specifies the sole center; convert to foot part center
        sole_dy = abs(spec["sole_offsets"].get(end_name, -0.15))
        want = (target_pos[0], target_pos[1] + sole_dy, target_pos[2])
    else:
        want = tuple(target_pos)

    rots = {k: list(v) if isinstance(v, (list, tuple)) else v for k, v in (base_rots or {}).items()}
    state = [list(rots.get(j, [0.0, 0.0, 0.0]))[:3] for j in chain["joints"]]

    def eval_err(st):
        trial = dict(rots)
        trial[chain["joints"][0]] = st[0]
        trial[chain["joints"][1]] = st[1]
        p = solve_fk(spec, trial, root_pos)[end_name]["center"]
        e = (want[0] - p[0], want[1] - p[1], want[2] - p[2])
        return e, math.sqrt(e[0] * e[0] + e[1] * e[1] + e[2] * e[2]), p

    def clamp_param(st, ji, ai, val):
        lo, hi = spec["limits"][chain["joints"][ji]][ai]
        st[ji][ai] = _clamp(val, lo, hi)

    e, en, _ = eval_err(state)
    lam = 30.0
    for _ in range(80):
        if en <= 0.005:
            break
        _, _, p0 = eval_err(state)
        J = []
        for ji, ai in _PARAMS:
            st_eps = [list(state[0]), list(state[1])]
            v0 = st_eps[ji][ai]
            clamp_param(st_eps, ji, ai, v0 + 0.5)
            if st_eps[ji][ai] == v0:
                clamp_param(st_eps, ji, ai, v0 - 0.5)
            dh = st_eps[ji][ai] - v0
            if dh == 0.0:
                J.append((0.0, 0.0, 0.0))
            else:
                _, _, p1 = eval_err(st_eps)
                J.append(((p1[0] - p0[0]) / dh, (p1[1] - p0[1]) / dh, (p1[2] - p0[2]) / dh))

        A = [
            [sum(J[a][k] * J[b][k] for k in range(3)) + (lam * 1e-4 if a == b else 0.0) for b in range(4)]
            for a in range(4)
        ]
        g = [sum(J[a][k] * e[k] for k in range(3)) for a in range(4)]
        delta = _solve_linear(A, g)
        if delta is None:
            break

        nxt = [list(state[0]), list(state[1])]
        for idx, (ji, ai) in enumerate(_PARAMS):
            step = _clamp(delta[idx], -25.0, 25.0)
            clamp_param(nxt, ji, ai, nxt[ji][ai] + step)
        ne, nen, _ = eval_err(nxt)
        if nen < en:
            state, e, en = nxt, ne, nen
            lam = max(1.0, lam / 2.0)
        else:
            lam *= 4.0
        if lam > 1e6:
            break

    out = dict(rots)
    out[chain["joints"][0]] = [round(v, 3) for v in state[0]]
    out[chain["joints"][1]] = [round(v, 3) for v in state[1]]

    if chain["foot"] and flat_foot:
        world = solve_fk(spec, out, root_pos)
        shin_R = world[chain["joints"][1]]["R"]
        fwd = rot_vec(world["LowerTorso"]["R"], (0.0, 0.0, -1.0))
        yaw_deg = math.degrees(math.atan2(-fwd[0], -fwd[2]))
        shin_RT = (
            shin_R[0], shin_R[3], shin_R[6],
            shin_R[1], shin_R[4], shin_R[7],
            shin_R[2], shin_R[5], shin_R[8],
        )
        local_R = mul3(shin_RT, angles_deg_to_mat3((0.0, yaw_deg, 0.0)))
        fe = mat3_to_euler_deg(local_R)
        lim = spec["limits"][end_name]
        out[end_name] = [round(_clamp(fe[i], lim[i][0], lim[i][1]), 2) for i in range(3)]

    return out, en


def solve_ik_pose(spec, targets, base_rots=None, root_pos=(0.0, 0.0, 0.0), auto_ground=True):
    """Solve all requested IK targets (`RightHand`, `LeftHand`, `RightFoot`, `LeftFoot`)
    and optionally ground the lowest foot to y=0.

    Returns `(rots_dict, final_root_pos, errors_dict)`.
    """
    rots = {k: list(v) if isinstance(v, (list, tuple)) else v for k, v in (base_rots or {}).items()}
    errors = {}
    for target_name in ("LeftFoot", "RightFoot", "LeftHand", "RightHand"):
        if target_name in targets and targets[target_name] is not None:
            rots, err = solve_chain(spec, target_name, targets[target_name], rots, root_pos=root_pos)
            errors[target_name] = round(err, 4)

    final_root = list(root_pos)
    if auto_ground:
        world = solve_fk(spec, rots, tuple(final_root))
        min_sole_y = min(
            world[f]["center"][1] + spec["sole_offsets"].get(f, -0.15)
            for f in ("LeftFoot", "RightFoot")
            if f in world
        )
        final_root[1] -= min_sole_y
        # Re-solve grounded foot targets once if feet were planted at y=0
        for f in ("LeftFoot", "RightFoot"):
            if f in targets and targets[f] is not None:
                rots, err = solve_chain(spec, f, targets[f], rots, root_pos=tuple(final_root))
                errors[f] = round(err, 4)

    return rots, tuple(round(v, 4) for v in final_root), errors
