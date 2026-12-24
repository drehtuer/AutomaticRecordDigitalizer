"""Poses, forward kinematics and the motion planner of the cycle.

A pose is a dict with keys x, y, z (Z-carriage centre in machine mm), phi (wrist angle, degrees,
right-hand rotation about +X; 0 = arm hanging, cup facing -Y; +90 = cup down; -90 = cup up; 180 = arm up),
a (tonearm azimuth, degrees), l (cue lift 0/1), c (carousel angle, degrees).

The planner produces keyframe lists exactly like the concept model's: retreat, raise, ordered
horizontal moves, lower, approach, with special plans for the station and the tonearm steps.
"""

from math import cos, radians, sin

from . import params as P
from .parts.carousel import RADII, pick_record_centre
from .parts.deck import finger_lift_point, platter_top_z

TRAVEL = P.TRAVEL_Z


def cup_offset(phi_deg):
    """Cup centre relative to the wrist pivot for wrist angle phi."""
    p = radians(phi_deg)
    c, L = P.CUP_OFF, P.ARM_L
    return (0.0, -c * cos(p) + L * sin(p), -c * sin(p) - L * cos(p))


def fork_offset(phi_deg):
    p = radians(phi_deg)
    return (0.0, -P.FORK_L * sin(p), P.FORK_L * cos(p))


def carriage_for_cup(tx, ty, tz, phi):
    ox, oy, oz = cup_offset(phi)
    return {"x": tx - ox - P.WRIST_X, "y": ty - oy, "z": tz - oz, "phi": phi}


def carriage_for_fork(fx, fy, fz):
    ox, oy, oz = fork_offset(180.0)
    return {"x": fx - ox - P.WRIST_X, "y": fy - oy, "z": fz - oz, "phi": 180.0}


def fork_on(arm_state):
    """Carriage pose with the fork's crossbar 7 mm above the finger lift, arm lifted."""
    fx, fy, fz = finger_lift_point(P.ARM_ANGLE[arm_state], lift=1.0)
    return carriage_for_fork(fx, fy, fz + 7.0)


# ---------------------------------------------------------------- targets
def pick_cup(r=P.RECORD_12_R):
    """Cup centre against the face of the record in slot 0: the same X and Y for every size, a height
    that follows the record's radius, because every size stands with its centre at CAR_REC_R."""
    px, py, pz = pick_record_centre(r)
    return (px, py + P.RECORD_T / 2 + P.CUP_H / 2, pz)


PICK_CUP = pick_cup()
PLATTER_REC_Z = platter_top_z() + 3.0 + P.RECORD_T / 2  # released 3 mm above the mat
PLACE_CUP = (P.DECK_SPINDLE_X, P.DECK_SPINDLE_Y, PLATTER_REC_Z + P.RECORD_T / 2 + P.CUP_H / 2)
RING_TOP = P.ST_Z + P.ST_RING_TUBE + P.ST_PAD  # the record rests on the O-ring, not the print
STATION_CUP = (
    P.ST_X,
    P.ST_Y,
    RING_TOP - P.CUP_H / 2,
)  # cup up; the held record's underside sits CUP_H/2 above the cup point, so it meets the ring top exactly when set down
RING_REC_Z = RING_TOP + P.RECORD_T / 2
REGRIP_CUP = (P.ST_X, P.ST_Y, RING_REC_Z + P.RECORD_T / 2 + P.CUP_H / 2)
PARK = {"x": 200.0, "y": -220.0, "z": TRAVEL, "phi": 180.0}


def visible(held, slot, platter, ring):
    return {"held": held, "slot": slot, "platter": platter, "ring": ring}


def poses(r=P.RECORD_12_R):
    """The fourteen poses of the cycle for a record of radius r. Only the pick and the return depend on
    the size; the platter and the ring rest take every record at its centre."""
    pc = pick_cup(r)
    return [
        {
            "id": "pick",
            "name": "Pick from carousel",
            "car": lambda: carriage_for_cup(*pc, 0.0),
            "approach": (0, 8, 0),
            "before": visible(False, True, False, False),
            "after": visible(True, False, False, False),
            "spin": False,
        },
        {
            "id": "place",
            "name": "Place side A",
            "car": lambda: carriage_for_cup(*PLACE_CUP, 90.0),
            "before": visible(True, False, False, False),
            "spin": False,
        },
        {
            "id": "liftarm",
            "name": "Lift arm, engage fork",
            "car": lambda: fork_on("rest"),
            "approach": (0, 0, 40),
            "before": visible(False, False, True, False),
            "arm": ("rest", 1),
            "spin": False,
            "plan": "liftarm",
        },
        {
            "id": "toleadin",
            "name": "Carry arm to lead-in",
            "car": lambda: fork_on("leadin"),
            "before": visible(False, False, True, False),
            "arm": ("leadin", 1),
            "spin": False,
            "plan": "direct",
        },
        {
            "id": "drop",
            "name": "Lower needle, start",
            "car": lambda: {**fork_on("leadin"), "z": fork_on("leadin")["z"] + 80},
            "before": visible(False, False, True, False),
            "arm": ("leadin", 0),
            "spin": True,
            "plan": "drop",
        },
        {
            "id": "runout",
            "name": "Run-out: stop, lift, find arm",
            "car": lambda: fork_on("runout"),
            "approach": (0, 0, 40),
            "before": visible(False, False, True, False),
            "arm": ("runout", 1),
            "spin": False,
            "plan": "runout",
        },
        {
            "id": "torest",
            "name": "Carry arm to rest, lower",
            "car": lambda: {**fork_on("rest"), "z": fork_on("rest")["z"] + 80},
            "before": visible(False, False, True, False),
            "arm": ("rest", 0),
            "spin": False,
            "plan": "torest",
        },
        {
            "id": "lift",
            "name": "Lift record off the platter",
            "car": lambda: carriage_for_cup(*PLACE_CUP, 90.0),
            "before": visible(False, False, True, False),
            "after": visible(True, False, False, False),
            "spin": False,
        },
        {
            "id": "station",
            "name": "Carry to station, B up",
            "car": lambda: carriage_for_cup(*STATION_CUP, -90.0),
            "before": visible(True, False, False, False),
            "spin": False,
            "plan": "station",
        },
        {
            "id": "release",
            "name": "Release & withdraw",
            "car": lambda: carriage_for_cup(P.ST_X, P.ST_Y, P.ST_Z - 60.0, -90.0),
            "before": visible(False, False, False, True),
            "spin": False,
            "plan": "direct",
        },
        {
            "id": "regrip",
            "name": "Re-grip from above",
            "car": lambda: carriage_for_cup(*REGRIP_CUP, 90.0),
            "approach": (0, 0, 30),
            "before": visible(False, False, False, True),
            "after": visible(True, False, False, False),
            "spin": False,
            "plan": "regrip",
        },
        {
            "id": "placeB",
            "name": "Place side B",
            "car": lambda: carriage_for_cup(*PLACE_CUP, 90.0),
            "before": visible(True, False, False, False),
            "spin": False,
        },
        {
            "id": "return",
            "name": "Return to its slot",
            "car": lambda: carriage_for_cup(*pc, 0.0),
            "before": visible(True, False, False, False),
            "after": visible(False, True, False, False),
            "retreat": (0, 8, 0),
            "spin": False,
        },
        {
            "id": "index",
            "name": "Index carousel",
            "car": lambda: {"x": 200.0, "y": 30.0, "z": TRAVEL, "phi": 0.0},
            "carousel": 360.0 / P.CAR_SLOTS,
            "before": visible(False, True, False, False),
            "spin": False,
        },
    ]


POSES = poses()

HOME = {
    "x": 200.0,
    "y": 30.0,
    "z": TRAVEL,
    "phi": 0.0,
    "a": P.ARM_ANGLE["rest"],
    "l": 0.0,
    "c": 0.0,
}


def _push(keys, state, **changes):
    state = {**state, **changes}
    keys.append(state)
    return state


def default_plan(f, g, retreat=None, approach=None):
    keys, s = [], dict(f)
    keys.append(s)
    a = approach or (0, 0, 0)
    if retreat:
        s = _push(keys, s, x=f["x"] + retreat[0], y=f["y"] + retreat[1], z=f["z"] + retreat[2])
    s = _push(keys, s, z=max(TRAVEL, s["z"], g["z"] + a[2]))
    if g["x"] > f["x"] + 10:  # leaving the carousel: X, then Y, then wrist
        s = _push(keys, s, x=g["x"] + a[0])
        s = _push(keys, s, y=g["y"] + a[1])
        s = _push(keys, s, phi=g["phi"], c=g["c"], a=g["a"], l=g["l"])
    else:  # towards it: wrist, then Y, then X
        s = _push(keys, s, phi=g["phi"], c=g["c"], a=g["a"], l=g["l"])
        s = _push(keys, s, y=g["y"] + a[1])
        s = _push(keys, s, x=g["x"] + a[0])
    s = _push(keys, s, z=g["z"] + a[2])
    s = _push(keys, s, x=g["x"], y=g["y"], z=g["z"], a=g["a"], l=g["l"])
    return keys


def plan(pose, f, prev=None):
    """Keyframes from state f to the target of `pose`."""
    g = {**f, **pose["car"]()}
    g["c"] = f["c"] + pose.get("carousel", 0.0)
    if "arm" in pose:
        g["a"], g["l"] = P.ARM_ANGLE[pose["arm"][0]], float(pose["arm"][1])
    kind = pose.get("plan")
    if kind == "direct":
        return [f, g]
    if kind == "liftarm":
        f2 = {**f, "l": 1.0}
        return [f, f2] + default_plan(f2, g, None, pose.get("approach"))[1:]
    if kind == "drop":
        return [f, {**f, "z": g["z"]}, {**g, "l": 0.0}]
    if kind == "runout":
        f1 = {**f, "a": g["a"], "l": 0.0}
        f2 = {**f1, "l": 1.0}
        return [f, f1, f2] + default_plan(f2, g, None, pose.get("approach"))[1:]
    if kind == "torest":
        on = fork_on("rest")
        k1 = {**f, "x": on["x"], "y": on["y"], "a": P.ARM_ANGLE["rest"], "l": 1.0}
        k2 = {**k1, "z": g["z"]}
        return [f, k1, k2, {**g, "l": 0.0}]
    if kind == "station":
        # raise; swing the record to vertical (it hangs inside the frame); move Y; swing to B-up; X; lower
        keys, s = [f], dict(f)
        s = _push(keys, s, z=TRAVEL)
        s = _push(keys, s, phi=0.0)
        s = _push(keys, s, y=g["y"])
        s = _push(keys, s, phi=g["phi"])
        s = _push(keys, s, x=g["x"])
        s = _push(keys, s, z=g["z"])
        return keys
    if kind == "regrip":
        keys, s = [f], dict(f)
        s = _push(keys, s, y=f["y"] + 185)
        s = _push(keys, s, z=P.TRAVEL_Z_STATION)
        s = _push(keys, s, phi=0.0)
        s = _push(keys, s, y=g["y"])
        s = _push(keys, s, phi=g["phi"])
        s = _push(keys, s, z=g["z"] + 30)
        s = _push(keys, s, z=g["z"])
        return keys
    retreat = prev.get("retreat") if prev else None
    return default_plan(f, g, retreat, pose.get("approach"))


def full_cycle(r=P.RECORD_12_R):
    """List of (pose, keyframes) for one record of radius r."""
    state, prev, out = dict(HOME), None, []
    for pose in poses(r):
        keys = plan(pose, state, prev)
        out.append((pose, keys))
        state, prev = keys[-1], pose
    return out


def interpolate(k0, k1, t):
    return {k: k0[k] + (k1[k] - k0[k]) * t for k in ("x", "y", "z", "phi", "a", "l", "c")}


if __name__ == "__main__":
    import argparse
    import json
    import sys

    ap = argparse.ArgumentParser(
        description="print the cycle's keyframes as JSON, keyed by record size"
    )
    ap.add_argument("--size", choices=sorted(RADII), help="one size only, as a bare list of poses")

    def poses_json(r):
        return [
            {
                "id": p["id"],
                "name": p["name"],
                "keyframes": ks,
                "before": p["before"],
                "after": p.get("after"),
            }
            for p, ks in full_cycle(r)
        ]

    size = ap.parse_args().size
    out = poses_json(RADII[size]) if size else {sz: poses_json(r) for sz, r in RADII.items()}
    json.dump(out, sys.stdout, indent=1)
