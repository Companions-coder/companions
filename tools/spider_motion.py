"""Animation clips for the shared Z-up companion rig."""

from math import cos, degrees, radians, sin, sqrt, tau

from mathutils import Euler, Matrix, Vector

FPS = 24
PROPS = ("Laptop", "Browser", "Notes", "Web", "Hammock")
PROP_SCALE = 125
SPINE = Vector((0, 0, 0.77))
SEAT_OFFSET = Vector((0, 0, -0.24))
DESK_LIFT = 0
HAND_FRAMES = {}
LAPTOP_HINGE = Vector((0, -.405, .482))
BROWSER_PIVOT = Vector((0, -.316, .55))
ARM_REST = (
    (0.183, 0.001, 1.023),
    (0.286, -0.004, 0.813),
    (0.354, -0.022, 0.623),
)
LEG_REST = (
    (0.085, 0, 0.661),
    (0.112, -0.010, 0.356),
    (0.125, 0.003, 0.109),
)


def pose(rotations=None, offset=(0, 0, 0), props=()):
    return (rotations or {}, offset, props)


def seated(head=15, arms=-29, elbows=-60):
    values = {"Spine": (6, 0, 0), "Head": (head, 0, 0)}
    for side, sign in (("L", -1), ("R", 1)):
        values.update(
            {
                f"Thigh.{side}": (-79 + sign * 4, sign * 11, 0),
                f"Shin.{side}": (76 - sign * 8, 0, 0),
                f"Foot.{side}": (3 + sign * 3, 0, sign * 5),
                f"UpperArm.{side}": (arms, sign * 24, 0),
                f"Forearm.{side}": (elbows, -sign * 5, 0),
                f"Hand.{side}": (3, 0, sign * 4),
            }
        )
    return values


def hanging(sway, glance):
    offset = Vector((sway / 145, .01, 1.92))
    rotations = {
        "Root": (0, 180 + sway, 0),
        "Spine": (-7, 0, 0),
        "Head": (6, -sway * .55, glance),
        "UpperArm.L": (-46, -22, -9),
        "UpperArm.R": (-56, 28, 12),
        "Forearm.L": (-66, 0, 0),
        "Forearm.R": (-54, 0, 0),
        "Fingers.L": (-31, 0, 0),
        "Fingers.R": (-39, 0, 0),
    }
    parent = quaternion(rotations["Root"])
    for side, sign in (("L", -1), ("R", 1)):
        hip, knee, ankle = mirror_limb(LEG_REST, sign)
        target = (.047 - sign * .035, sign * .035, 1.474 + sign * .024)
        upper, lower = reach(hip, knee, ankle, offset + parent @ hip,
                             parent, target, (-sign * .5, -.16, .06))
        rotations[f"Thigh.{side}"] = euler_degrees(upper)
        rotations[f"Shin.{side}"] = euler_degrees(lower)
        basis = parent @ upper @ lower
        toe = Vector((sign * .42, -1, .36))
        rotations[f"Foot.{side}"] = euler_degrees(
            Vector((0, -.076, -.037)).rotation_difference(basis.inverted() @ toe)
        )
    return pose(rotations, offset, ("Web",))


def lounging(look, breath):
    return pose(
        {
            "Root": (0, 81, 8),
            "Head": (4 + breath * 2, -16 + look, -7 + look * .35),
            "Spine": (0, -14 + breath * 2, 0),
            "UpperArm.L": (-42 + breath * 5, -28, -10),
            "UpperArm.R": (27, -38, 0),
            "Forearm.L": (-75, 3, 0),
            "Forearm.R": (-24, 12, 0),
            "Thigh.L": (-25, -31, 0),
            "Thigh.R": (-9, -16, 0),
            "Shin.L": (28, 30, 0),
            "Shin.R": (12, 9, 0),
            "Foot.L": (-6 + breath * 7, 0, 0),
            "Foot.R": (8 - breath * 6, 0, 0),
        },
        (-0.63, 0.07, 0.23),
        ("Hammock",),
    )


def legs(rotations, offset, targets):
    parent = quaternion(rotations.get("Root", (0, 0, 0)))
    for (side, sign), target in zip((("L", -1), ("R", 1)), targets):
        hip, knee, ankle = mirror_limb(LEG_REST, sign)
        thigh, shin = reach(hip, knee, ankle, offset + parent @ hip,
                            parent, target, (sign * .24, -1, 0))
        basis = parent @ thigh @ shin
        flat_foot = Vector((0, -.076, -.037))
        toe = Vector((sign * .014, -.076, -.037))
        rotations[f"Thigh.{side}"] = euler_degrees(thigh)
        rotations[f"Shin.{side}"] = euler_degrees(shin)
        rotations[f"Foot.{side}"] = euler_degrees(flat_foot.rotation_difference(basis.inverted() @ toe))


def perched(look, breath):
    offset = Vector((0, -.015, -.46))
    rotations = {"Spine": (21 + breath * 3, 0, -3), "Head": (-15, -3, look),
                 "Fingers.L": (-20, 0, 0), "Fingers.R": (-16, 0, 0)}
    height = LEG_REST[-1][2]
    legs(rotations, offset, ((-.218, -.16, height), (.183, .027, height)))
    place_arm(rotations, "L", (-.226, -.263, .41), (0, -.2, -1), offset=offset, lift=0)
    place_arm(rotations, "R", (.222, -.17, .425), (0, -.38, -1), offset=offset, lift=0)
    return pose(rotations, offset)


def walking(phase):
    stride = sin(phase)
    offset = Vector((stride * .019, 0, -.053 + abs(stride) * .023))
    rotations = {"Spine": (8, stride * 4, stride * 7), "Head": (-6, -stride * 2, -stride * 5)}
    targets = []
    for side, sign in (("L", -1), ("R", 1)):
        step = cos(phase) * sign
        lift = max(0, sign * stride) * .104
        targets.append((LEG_REST[-1][0] * sign, .228 * step, LEG_REST[-1][2] + lift))
        rotations[f"UpperArm.{side}"] = (-21 * step, sign * 6, 0)
        rotations[f"Forearm.{side}"] = (-16 + 8 * step, 0, 0)
    legs(rotations, offset, targets)
    return pose(rotations, offset)


def swinging(tilt, rise):
    return pose(
        {
            "Root": (0, tilt, -13),
            "Head": (2, -tilt * 0.4, 0),
            "UpperArm.L": (-24, -15, 0),
            "UpperArm.R": (-18, -148, 0),
            "Forearm.L": (-37, 0, 0),
            "Forearm.R": (-24, 0, 0),
            "Thigh.L": (-39, -8, 0),
            "Thigh.R": (-56, 7, 0),
            "Shin.L": (35, 0, 0),
            "Shin.R": (51, 0, 0),
            "Web": (0, tilt * 0.32, 0),
        },
        (tilt / 180, 0, rise),
    )


def quaternion(angles):
    return Euler(tuple(radians(value) for value in angles)).to_quaternion()


def euler_degrees(rotation):
    return tuple(degrees(value) for value in rotation.to_euler("XYZ"))


def mirror_limb(joints, sign):
    return [Vector((sign * x, y, z)) for x, y, z in joints]


def reach(first, middle, last, origin, parent, target, pole):
    """Solve a two-joint reach without scaling either limb."""
    rest_upper, rest_lower = middle - first, last - middle
    aim = Vector(target) - origin
    axis = aim.normalized()
    distance = min(aim.length, rest_upper.length + rest_lower.length - 0.001)
    pole = Vector(pole)
    bend = (pole - axis * pole.dot(axis)).normalized()
    adjacent = (rest_upper.length_squared - rest_lower.length_squared + distance ** 2) / (2 * distance)
    upper = axis * adjacent + bend * sqrt(max(0, rest_upper.length_squared - adjacent ** 2))
    lower = axis * distance - upper
    first_rotation = rest_upper.rotation_difference(parent.inverted() @ upper)
    second_rotation = rest_lower.rotation_difference((parent @ first_rotation).inverted() @ lower)
    return first_rotation, second_rotation


def place_arm(rotations, side, target, hand_direction, offset=None, lift=None):
    sign = -1 if side == "L" else 1
    shoulder, elbow, wrist = mirror_limb(ARM_REST, sign)
    spine = quaternion(rotations["Spine"])
    origin = SPINE + (SEAT_OFFSET if offset is None else offset) + spine @ (shoulder - SPINE)
    target = Vector(target) + Vector((0, 0, DESK_LIFT if lift is None else lift))
    upper_rotation, forearm_rotation = reach(
        shoulder, elbow, wrist, origin, spine, target,
        (sign * .3, .06, -.4)
    )
    hand_basis = spine @ upper_rotation @ forearm_rotation
    destination = hand_basis.inverted() @ Vector(hand_direction)
    if side in HAND_FRAMES:
        rest_axis, rest_normal, _ = HAND_FRAMES[side]
        direction = destination.normalized()
        up = hand_basis.inverted() @ Vector((0, 0, 1))
        up = (up - direction * direction.dot(up)).normalized()
        if rest_normal.dot(up) < 0:
            up.negate()
        local_rest = Matrix((rest_axis, rest_normal.cross(rest_axis), rest_normal)).transposed()
        local_goal = Matrix((direction, up.cross(direction), up)).transposed()
        hand_rotation = (local_goal @ local_rest.transposed()).to_quaternion()
    else:
        hand_rotation = (wrist - elbow).rotation_difference(destination)
    for joint, rotation in (
        ("UpperArm", upper_rotation), ("Forearm", forearm_rotation), ("Hand", hand_rotation),
    ):
        rotations[f"{joint}.{side}"] = euler_degrees(rotation)


def working(prop, phase=0, head=18, *, taps=(0, 0), page=0, reach_page=None):
    rotations = seated(head=head)
    rotations["Spine"] = (8 + phase * 3, phase * 2, phase * 4)
    rotations["Head"] = (head, -phase * 3, phase * 7)
    browser_rotation = (37, 4 + phase * 4, -5 + phase * 2)
    for (side, sign), tap in zip((("L", -1), ("R", 1)), taps):
        direction = (0, -1, -.26)
        if prop == "Browser":
            if sign < 0:
                touch = (-.158, -.278, .542)
                direction = (.55, -.73, -.08)
            else:
                touch = (.066 + phase * .064, -.334 - phase * .048, .572 + tap * .045)
                direction = (-.18, -.79, -.38)
            point = BROWSER_PIVOT + quaternion(browser_rotation) @ (Vector(touch) - BROWSER_PIVOT)
            target = point if sign < 0 else point - Vector(direction).normalized() * (.052 + tap * .014)
        elif prop == "Notes":
            if sign < 0:
                target = (-.135, -.228 - phase * .031, .523)
            else:
                angle = radians(page if reach_page is None else reach_page)
                target = (.039 + cos(angle) * .091, -.223, .526 + sin(angle) * .12 + tap * .044)
        else:
            finger_length = HAND_FRAMES[side][2] if side in HAND_FRAMES else .074
            direction = (sign * .045, -1, -.16)
            target = (sign * (.094 + tap * .012), -.334 + finger_length + phase * .018,
                      .536 + finger_length * .14 - tap * .028)
        place_arm(rotations, side, target, direction)
        rotations[f"Fingers.{side}"] = (-12 + tap * 23, 0, 0)
    if prop == "Browser":
        rotations["Head"] = (head + phase * 3, -4, phase * 11)
        rotations["Browser"] = browser_rotation
    elif prop == "Notes":
        rotations["Head"] = (head + phase * 7, 4, -phase * 17)
        rotations["NotePage"] = (0, -page, 0)
    return pose(rotations, SEAT_OFFSET, (prop,))


def attention(lift):
    rotations = seated(head=2)
    rotations["Head"] = (10 - 14 * lift, -5, -8 * lift)
    place_arm(rotations, "L", (-.126, -.322, .545), (0, -.65, -.5), lift=0)
    place_arm(rotations, "R", (.263 + lift * .076, -.255 + lift * .11, .668 + lift * .356),
              (.1, -.34, .93), lift=0)
    rotations["Fingers.R"] = (-4, 0, 0)
    return pose(rotations, SEAT_OFFSET)


def close_laptop(close):
    rotations = seated(head=8 + 17 * close)
    place_arm(rotations, "L", (-.117, -.24, .538), (0, -1, -.3))
    lid_rotation = (-101 * close, 0, 0)
    direction = Vector((.03, -1, -.26)).normalized()
    rim = LAPTOP_HINGE + quaternion(lid_rotation) @ Vector((.132, -.057, .241))
    finger_length = HAND_FRAMES["R"][2] if "R" in HAND_FRAMES else .074
    place_arm(rotations, "R", rim - direction * finger_length + Vector((0, 0, .012)), direction)
    rotations["Fingers.R"] = (8, 0, 0)
    rotations["LaptopLid"] = lid_rotation
    return pose(rotations, SEAT_OFFSET, ("Laptop",))


def look_up(lift):
    rotations = seated(head=11 - lift * 25)
    rotations["Spine"] = (8 - lift * 10, -lift * 4, -lift * 7)
    rotations["Head"] = (11 - lift * 25, lift * 7, -lift * 22)
    place_arm(rotations, "L", (-.114, -.239, .554), (0, -1, -.25))
    place_arm(rotations, "R", (.139 + lift * .035, -.224 + lift * .061, .554 + lift * .090),
              (.15, -.81, .22))
    return pose(rotations, SEAT_OFFSET, ("Laptop",))


def settle(head, lean, gaze=0):
    rotations = seated(head=head)
    rotations["Spine"] = (lean, 0, gaze * .12)
    rotations["Head"] = (head, gaze * .18, gaze)
    place_arm(rotations, "L", (-.132, -.327, .537), (0, -.8, -.45), lift=0)
    place_arm(rotations, "R", (.125, -.299, .544), (0, -.8, -.45), lift=0)
    return pose(rotations, SEAT_OFFSET)


def clips():
    idle = [
        (1, pose({"Head": (0, 3, -4), "Spine": (0, 1, 0)})),
        (27, pose({"Head": (2, -3, 4), "Spine": (1, -1, 0)}, (0, 0, 0.012))),
        (54, pose({"Head": (0, 3, -4), "Spine": (0, 1, 0)})),
    ]
    return {
        "idle": idle,
        "perched": [(1, perched(-4, 0)), (18, perched(-11, .8)), (47, perched(8, .25)), (76, perched(-4, 0))],
        "hanging": [(1, hanging(-4, -3)), (21, hanging(2, 12)), (44, hanging(4, -9)), (73, hanging(-4, -3))],
        "lounging": [(1, lounging(-4, 0)), (25, lounging(0, 1)), (52, lounging(7, .3)), (84, lounging(-4, 0))],
        "walking": [(1 + n * 3, walking(n * tau / 8)) for n in range(9)],
        "swinging": [(1, swinging(-18, .11)), (9, swinging(-7, .22)),
                     (21, swinging(14, .28)), (31, swinging(21, .06))],
        "working": [(1, working("Laptop", 0, 15)), (27, working("Laptop", .45, 19)), (58, working("Laptop", 0, 15))],
        "typing": [(frame, working("Laptop", lean, 19 + lean * 7, taps=(left, right)))
                   for frame, lean, left, right in (
                       (1, 0, 0, 0), (4, .23, .9, .05), (7, .42, .16, .84),
                       (10, .76, .78, .25), (13, .64, .21, .88), (16, .2, .68, .02),
                       (20, -.24, .07, .63), (22, -.3, .6, .23), (26, -.4, 0, 0),
                       (34, -.5, 0, 0), (40, 0, 0, 0))],
        "checking": [(1, working("Laptop", -.24, 8)), (17, working("Laptop", -.28, 17)),
                     (28, working("Laptop", .5, 20, taps=(0, .74))),
                     (36, look_up(.50)), (58, working("Laptop", -.24, 8))],
        "browsing": [(frame, working("Browser", scroll, head, taps=(0, lift))) for frame, scroll, head, lift in
                     ((1, -.72, 23, .54), (6, -.73, 23, 0), (11, .94, 17, .14),
                      (18, .74, 14, .68), (34, .61, 21, .68), (39, .61, 21, 0),
                      (44, -.67, 22, .16), (50, -.61, 22, .73), (70, -.72, 23, .54))],
        "researching": [(frame, working("Notes", gaze, 23, page=page, reach_page=reach_page, taps=(0, lift)))
                        for frame, gaze, page, reach_page, lift in
                        ((1, -.6, 0, 0, .5), (19, 1, 0, 0, .32), (28, .76, 0, 0, 0),
                         (35, .5, 50, 50, .04), (44, -.45, 112, 112, 0), (52, -.76, 171, 158, .18),
                         (66, -.4, 176, 40, .8), (67, -.4, 0, 38, .8), (89, -.6, 0, 0, .5))],
        "needs_input": [(1, attention(.84)), (15, attention(1)), (32, attention(.89)), (47, attention(.84))],
        "redirected": [(1, working("Laptop")), (7, look_up(1)), (16, look_up(.76)), (23, working("Laptop"))],
        "redirected_free": [(1, settle(20, 9)), (7, settle(-14, -3, -24)), (15, settle(-5, 2, -18)),
                          (23, settle(5, 4, -5))],
        "stopped": [(1, settle(13, 7)), (8, settle(-13, -4, -20)), (20, settle(1, 5, -12)), (33, settle(4, 3))],
        "stopped_laptop": [(1, working("Laptop")), (5, look_up(1)), (11, close_laptop(0)),
                           (22, close_laptop(1)), (26, close_laptop(1)), (34, settle(3, 3, -9))],
        "finished": [(1, working("Laptop")), (8, close_laptop(0)), (19, close_laptop(1)),
                     (23, close_laptop(1)), (32, settle(-4, 2))],
        "settled": [(1, settle(17, 9)), (10, settle(-5, 2)), (22, settle(6, 4)), (31, settle(2, 3))],
    }


def apply_pose(rig, frame, sample):
    rotations, offset, shown_props = sample
    for bone in rig.pose.bones:
        bone.rotation_mode = "XYZ"
        neutral = (-14, 0, 0) if bone.name.startswith("Fingers.") else (0, 0, 0)
        bone.rotation_euler = tuple(radians(value) for value in rotations.get(bone.name, neutral))
        bone.location = offset if bone.name == "Root" else (0, 0, 0)
        scale = PROP_SCALE if bone.name in shown_props else 1
        bone.scale = (scale, scale, scale)
        bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone.name)
        if bone.name == "Root":
            bone.keyframe_insert(data_path="location", frame=frame, group=bone.name)
        if bone.name in PROPS:
            bone.keyframe_insert(data_path="scale", frame=frame, group=bone.name)


def build_actions(bpy, rig):
    rig.animation_data_create()
    actions = {}
    for name, samples in clips().items():
        action = bpy.data.actions.new(name)
        rig.animation_data.action = action
        for frame, sample in samples:
            apply_pose(rig, frame, sample)
        actions[name] = action
        track = rig.animation_data.nla_tracks.new()
        track.name = name
        track.strips.new(name, 1, action)
        track.mute = True
    rig.animation_data.action = actions["idle"]
    return actions
