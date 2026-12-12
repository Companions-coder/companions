"""Animation clips for the shared Z-up companion rig."""

from math import cos, degrees, pi, radians, sin, sqrt, tau

from mathutils import Euler, Vector

FPS = 24
PROPS = ("Laptop", "Browser", "Notes", "Web", "Hammock")
PROP_SCALE = 125
SPINE = Vector((0, 0, .631))
SEAT_OFFSET = Vector((0, 0, -.17))
DESK_LIFT = 0
FINGER_LENGTH = .176
LAPTOP_HINGE = Vector((0, -.405, .482))
BROWSER_PIVOT = Vector((0, -.316, .55))
ARM_REST = ((.187, .006, .912), (.261, -.004, .698), (.297, -.035, .512))
LEG_REST = ((.092, 0, .508), (.122, -.011, .293), (.131, 0, .099))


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


def hanging(sway, glance, variant="classic"):
    offset = Vector((sway / 145, .01, 1.96))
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
    if variant == "miles":
        rotations.update({"UpperArm.L": (-11, 10, 5), "Forearm.L": (-21,0,0),
                          "UpperArm.R": (-52, 15, 6), "Forearm.R": (-74,0,0),
                          "Head": (3,-sway,glance*1.4)})
    elif variant == "gwen":
        rotations.update({"UpperArm.L": (-28, -14, -12), "Forearm.L": (-75,0,4),
                          "UpperArm.R": (-28, 14, 12), "Forearm.R": (-75,0,-4),
                          "Head": (-2,4-sway*.6,glance)})
    parent = quaternion(rotations["Root"])
    for side, sign in (("L", -1), ("R", 1)):
        hip, knee, ankle = mirror_limb(LEG_REST, sign)
        target = (.047 - sign * .035, sign * .035, 1.722 + sign * .039)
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
    values, offset, props = web_rest("classic", breath)
    values["Head"] = (6, -11, 16+look)
    values["UpperArm.L"] = (-10, 0, 12)
    values["Forearm.L"] = (-42, 0, 0)
    values["Hand.L"] = (15, 0, 0)
    return pose(values, offset, ("Hammock","Sleep"))


def legs(rotations, offset, targets):
    parent = quaternion(rotations.get("Root", (0, 0, 0)))
    for (side, sign), target in zip((("L", -1), ("R", 1)), targets):
        hip, knee, ankle = mirror_limb(LEG_REST, sign)
        thigh, shin = reach(hip, knee, ankle, offset + parent @ hip,
                            parent, target, (sign * .24, -1, 0))
        basis = parent @ thigh @ shin
        rotations[f"Thigh.{side}"] = euler_degrees(thigh)
        rotations[f"Shin.{side}"] = euler_degrees(shin)
        rotations[f"Foot.{side}"] = euler_degrees(basis.inverted() @ quaternion((0, 0, sign*7)))


def perched(look, breath):
    offset = Vector((0, -.015, -.234))
    rotations = {"Spine": (21 + breath * 3, 0, -3), "Head": (-15, -3, look),
                 "Fingers.L": (-20, 0, 0), "Fingers.R": (-16, 0, 0)}
    height = LEG_REST[-1][2]
    legs(rotations, offset, ((-.218, -.16, height), (.196, -.046, height)))
    place_arm(rotations, "L", (-.226, -.263, .41), (0, -.2, -1), offset=offset, lift=0)
    place_arm(rotations, "R", (.222, -.17, .425), (0, -.38, -1), offset=offset, lift=0)
    return pose(rotations, offset)


def walking(phase, variant):
    # Linear ground travel during contact, with a bent-knee recovery and toe-off.
    sway = sin(phase)
    bounce, reach_back = {"classic": (.031, 24), "miles": (.039, 28), "gwen": (.023, 20)}[variant]
    offset = Vector((-.024*sway, 0, -.051+bounce*sway*sway))
    rotations = {"Spine": (7+cos(2*phase), sway*3.3, -cos(phase)*8),
                 "Head": (-6-cos(2*phase-.62)*.85, -sway*2, cos(phase-.32)*6)}
    targets, rolls = [], []
    for side, sign in (("L", -1), ("R", 1)):
        t = (phase/tau + (0 if sign==1 else .5)) % 1
        swing = max(0, sin(t*tau))
        step = cos(t*tau) if t < .5 else 4*t-3
        lift = swing**1.5 * (.102 + .017*cos(t*tau))
        targets.append((sign*(.114+.017*swing), .160*step, .099+lift))
        rolls.append(23*swing*cos(t*tau)-6*swing)
        arm = cos(t*tau-.19)
        rotations["UpperArm."+side] = (11-reach_back*arm, sign*2, sign*2)
        rotations["Forearm."+side] = (-31-12*cos(t*tau-.41), sign*3, 0)
        rotations["Hand."+side] = (6-5*cos(t*tau-.6), sign*6, -sign*66)
        rotations["Fingers."+side] = (-31-8*arm, 0, 0)
    legs(rotations, offset, targets)
    for side, roll in zip(("L","R"), rolls):
        name = "Foot."+side
        rotations[name] = euler_degrees(quaternion(rotations[name]) @ quaternion((roll,0,0)))
    return pose(rotations, offset)


def dancing(side, lift, sweep):
    offset = Vector((side * .10, 0, -.06 - lift * .025))
    rotations = {
        "Spine": (-4 - lift * 8, side * 12, side * 13),
        "Head": (lift * 8, side * -9, side * -12),
        "UpperArm.L": (-24 - sweep * 43, 30 + lift * 21, side * 9),
        "UpperArm.R": (-24 + sweep * 43, -30 - lift * 21, side * 9),
        "Forearm.L": (-76 + sweep * 23, 0, -10),
        "Forearm.R": (-76 - sweep * 23, 0, 10),
        "Hand.L": (12, 0, -8 - lift * 13),
        "Hand.R": (12, 0, 8 + lift * 13),
    }
    targets = []
    for sign in (-1, 1):
        step = max(0, -sign * side) * lift
        targets.append((sign * (.16 + step * .07), -.02 - step * .10, LEG_REST[-1][2] + step * .085))
    legs(rotations, offset, targets)
    return pose(rotations, offset)


def swinging(tilt, pull, variant="classic"):
    r = {"Root": (0, tilt, 0), "Spine": (-5, 1, -6), "Head": (-9+pull*8, -tilt*.55, 10),
         "UpperArm.L": (17, 30, -5), "Forearm.L": (-26-pull*16, 0, 0),
         "Thigh.L": (-17-pull*15, 17, 0), "Thigh.R": (-43-pull*29, -16, 0),
         "Shin.L": (41+pull*26, 0, 0), "Shin.R": (51+pull*31, 0, 0),
         "Foot.L": (21,0,-8), "Foot.R": (7,0,4),
         "Fingers.R": (-68, 0, 0), "Index.R": (-10-47*pull, -5, 0),
         "Pinky.R": (-8-55*pull, 9, 0)}
    r["Hand.L"] = (5,-7,61)
    if variant == "miles":
        r.update({"Thigh.L": (-8,32,0), "Shin.L": (80*pull,0,0),
                  "UpperArm.L": (11,58,-6), "Fingers.L": (-47,0,0)})
    elif variant == "gwen":
        r.update({"Thigh.L": (11,33,0), "Shin.L": (34+19*pull,0,0),
                  "UpperArm.L": (7,63,-13), "Forearm.L": (-11,3,0),
                  "Hand.L": (8,12,34), "Foot.L": (43,0,0)})
    place_arm(r, "R", (.52, -.19, 1.145+.095*pull), (.23,-.3,1), offset=Vector())
    return pose(r, (-tilt/75, 0, -.014+.042*pull))


def invert(variant):
    # Turn about the center of the tucked body. Interpolating the standing and
    # inverted root alone would rotate the head outside the overlay.
    keys = [(1,perched(-3,.05))]
    pivot = Vector((0,0,.947))
    for n in range(1,10):
        angle = (1-cos(n*tau/20))*90
        center = pivot-quaternion((0,angle,0)) @ pivot
        keys.append((1+2*n, pose({"Root": (0,angle,0), "Head": (5,0,0),
                  "Spine": (8,0,0), "UpperArm.L": (-29,-12,0), "UpperArm.R": (-38,9,0),
                  "Forearm.L": (-55,0,0), "Forearm.R": (-61,0,0),
                  "Thigh.L": (-66,21,0), "Shin.L": (95,0,0),
                  "Thigh.R": (-58,-20,0), "Shin.R": (91,0,0)}, center)))
    return [*keys,(23,hanging(-4,-3,variant))]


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
    distance = max(abs(rest_upper.length-rest_lower.length)+.001, min(aim.length, rest_upper.length + rest_lower.length - .001))
    pole = Vector(pole)
    bend = (pole - axis * pole.dot(axis)).normalized()
    adjacent = (rest_upper.length_squared - rest_lower.length_squared + distance ** 2) / (2 * distance)
    upper = axis * adjacent + bend * sqrt(max(0, rest_upper.length_squared - adjacent ** 2))
    lower = axis * distance - upper
    first_rotation = rest_upper.rotation_difference(parent.inverted() @ upper)
    second_rotation = rest_lower.rotation_difference((parent @ first_rotation).inverted() @ lower)
    return first_rotation, second_rotation


def orient_hand(hand_basis, hand_direction):
    # Fingers point down in the glove's local coordinate frame.
    direction = Vector(hand_direction).normalized()
    return hand_basis.inverted() @ Vector((0, 0, -1)).rotation_difference(direction)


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
    hand_rotation = orient_hand(hand_basis, hand_direction)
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
                touch = (-.208, -.216, .557)
                direction = (.55, -.73, -.08)
            else:
                touch = (.066 + phase * .064, -.334 - phase * .048, .572 + tap * .045)
                direction = (-.18, -.79, -.38)
            point = BROWSER_PIVOT + quaternion(browser_rotation) @ (Vector(touch) - BROWSER_PIVOT)
            target = point if sign < 0 else point - Vector(direction).normalized() * (.161 + tap * .014)
        elif prop == "Notes":
            if sign < 0:
                target = (-.135, -.228 - phase * .031, .523)
            else:
                angle = radians(page if reach_page is None else reach_page)
                target = (.039 + cos(angle) * .091, -.223, .526 + sin(angle) * .12 + tap * .044)
        else:
            finger_length = FINGER_LENGTH
            direction = (sign * .045, -1, -.16)
            target = (sign * (.104 + tap * .012), -.35 + finger_length + phase * .018,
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
    place_arm(rotations, "L", (-.133, -.16, .552), (0, -1, -.3))
    lid_rotation = (-101 * close, 0, 0)
    direction = Vector((.03, -1, -.26)).normalized()
    rim = LAPTOP_HINGE + quaternion(lid_rotation) @ Vector((.132, -.057, .241))
    finger_length = FINGER_LENGTH
    place_arm(rotations, "R", rim - direction * finger_length + Vector((0, 0, .012)), direction)
    rotations["Fingers.R"] = (8, 0, 0)
    rotations["LaptopLid"] = lid_rotation
    return pose(rotations, SEAT_OFFSET, ("Laptop",))


def look_up(lift):
    rotations = seated(head=11 - lift * 25)
    rotations["Spine"] = (8 - lift * 10, -lift * 4, -lift * 7)
    rotations["Head"] = (11 - lift * 25, lift * 7, -lift * 22)
    place_arm(rotations, "L", (-.13, -.155, .554), (0, -1, -.25))
    place_arm(rotations, "R", (.131 + lift * .035, -.168 + lift * .045, .554 + lift * .090),
              (.15, -.81, .22))
    return pose(rotations, SEAT_OFFSET, ("Laptop",))


def settle(head, lean, gaze=0):
    rotations = seated(head=head)
    rotations["Spine"] = (lean, 0, gaze * .12)
    rotations["Head"] = (head, gaze * .18, gaze)
    place_arm(rotations, "L", (-.132, -.327, .537), (0, -.8, -.45), lift=0)
    place_arm(rotations, "R", (.125, -.299, .544), (0, -.8, -.45), lift=0)
    return pose(rotations, SEAT_OFFSET)


def web_rest(variant, breath=0):
    # Shoulders and ankles are solved in the hammock frame. Body roll determines
    # which cheek rests on the web and how the free arm falls under gravity.
    root = Vector((-.932, .014, .647))
    rotations = {
        "Root": (0, 90, 0), "Pelvis": (0, 0, -45),
        "Spine": (10 + breath*1.7, -14, 0), "Head": (4, 5, 27),
    }
    far = ((.082, .112, .899), (-.08, .93, .48), (.82, -.42, -.14))
    near = ((-.243, -.158, .754), (-.7, -.6, -.46), (-.49, .91, -.12))
    ankles = [(-.642, .069, .742), (-.794, -.066, .656)]
    if variant == "miles":
        rotations.update({"Pelvis": (0, 0, -65), "Spine": (4 + breath*2, -10, 0),
                          "Head": (5, -8, 39)})
        root.x += .042
        root.z += .036
        near = ((-.164, -.257, .295), (.22, -.45, -.8), (-.73, 0, -.64))
        ankles = [(-.506, .07, .62), (-.773, -.044, .654)]
    elif variant == "gwen":
        rotations.update({"Pelvis": (0, 0, -20), "Spine": (21 + breath*1.75, -13, 0),
                          "Head": (12, -2, 13)})
        root.x -= .043
        root.z += .082
        far = ((.041, -.01, .62), (.03, .93, -.32), (.76, -.41, .14))
        near = ((.004, -.217, .65), (-1, -.8, -.63), (.95, .06, -.1))
        ankles = [(-.555, .067, .667), (-.685, -.128, .642)]
    base = quaternion(rotations["Root"]) @ quaternion(rotations["Pelvis"])
    torso = base @ quaternion(rotations["Spine"])
    for side, sign, wrist_pose, ankle in zip(("L", "R"), (-1, 1), (far, near), ankles):
        shoulder, elbow, wrist = mirror_limb(ARM_REST, sign)
        target, pole, fingers = wrist_pose
        joint = root + base @ SPINE + torso @ (shoulder - SPINE)
        upper, lower = reach(shoulder, elbow, wrist, joint, torso, target, pole)
        hand = orient_hand(torso @ upper @ lower, fingers)
        hip, knee, foot = mirror_limb(LEG_REST, sign)
        thigh, shin = reach(hip, knee, foot, root + base @ hip, base, ankle, (0, -.18, 1))
        toe = Vector((0, -.076, -.037)).rotation_difference(
            (base @ thigh @ shin).inverted() @ Vector((-.66, -.44, .6)))
        for name, rotation in (("UpperArm", upper), ("Forearm", lower), ("Hand", hand),
                               ("Thigh", thigh), ("Shin", shin), ("Foot", toe)):
            rotations[f"{name}.{side}"] = euler_degrees(rotation)
        rotations[f"Fingers.{side}"] = (-6, 0, 0)
    root.z -= .012*breath
    return pose(rotations, root, ("Hammock", "Sleep", "Closed"))


def web_sleep_clips(variant):
    stand = pose({"Head": (0, 3, -4), "Spine": (0, 1, 0)})
    tuck = pose({"Root": (0, 18, 0), "Pelvis": (0, 0, -19), "Spine": (21, -6, 0),
                 "Head": (9, -4, 0), "Thigh.L": (-57, -7, 0), "Thigh.R": (-55, 8, 0),
                 "Shin.L": (101, 1, 0), "Shin.R": (95, 0, 0),
                 "UpperArm.L": (-30, -29, 0), "UpperArm.R": (-24, 32, 0)},
                (-.21, .022, .096))
    land = pose({"Root": (0, 63, 0), "Pelvis": (0, 0, -47), "Spine": (14, -3, 0),
                 "Head": (20, -6, 0), "Thigh.L": (-63, -17, 0), "Thigh.R": (-47, -18, 0),
                 "Shin.L": (83, 13, 0), "Shin.R": (70, 8, 0),
                 "UpperArm.L": (-46, -36, 0), "UpperArm.R": (-21, 39, 0)},
                (-.606, 0, .469), ("Hammock", "Sleep"))
    cast = {"Spine": (-6, 3, 7), "Head": (-14, -8, 2), "Fingers.R": (-67,0,0),
            "Index.R": (0,-6,0), "Pinky.R": (0,9,0), "Fingers.L": (-67,0,0),
            "Index.L": (0,6,0), "Pinky.L": (0,-9,0)}
    place_arm(cast,"R",(.518,-.221,1.095),(.65,-.19,.89),offset=Vector())
    place_arm(cast,"L",(-.552,-.146,.907),(-.82,-.09,.3),offset=Vector())
    rest = web_rest(variant)
    drowsy = (rest[0], rest[1], ("Hammock", "Sleep"))
    return {
        "sleep_enter": [(1, stand), (7, pose(cast)), (14, pose(cast)), (21, tuck), (32, land), (43, drowsy), (48, rest), (53, rest)],
        "sleep": [(1, rest), (53, web_rest(variant, 1)), (105, rest)],
        "wake": [(1, rest), (6, drowsy), (20, land), (32, tuck), (45, stand)],
    }


def greeting(bank):
    r = {"Head": (-3, -11, 5), "Spine": (0, -5, 0), "UpperArm.L": (7, 9, 0),
         "Forearm.L": (-15, 4, 2), "Fingers.R": (-4, 0, 0)}
    place_arm(r, "R", (.493, -.144, 1.025), (.32, -.06, .94), offset=Vector(), lift=0)
    # The hand waves about the wrist. Local +Y points away from the viewer.
    lower = quaternion(r["Spine"]) @ quaternion(r["UpperArm.R"]) @ quaternion(r["Forearm.R"])
    r["Hand.R"] = euler_degrees(lower.inverted() @ quaternion((-6, 180+bank, 0)))
    r["Hand.L"] = (0, -3, 64)
    r["Index.R"] = (1,7,0)
    r["Pinky.R"] = (2,-9,0)
    return pose(r)


def dangling(phase, variant):
    sway = sin(phase)
    # A little asymmetry keeps the boots from acting like linked pedals.
    swing = sin(phase*2)*(.86+.14*cos(phase))
    offset = Vector((.009*sway, 0, -.17))
    r = {"Spine": (4+2*sway, 2*sway, 3*sway), "Head": (2-4*sway, -5*sway, 10*cos(phase))}
    for side, sign in (("L",-1),("R",1)):
        # The back of the thigh lies along the ledge. Only the shins swing.
        r["Thigh."+side] = (-87, sign*3, sign*7)
        r["Shin."+side] = (81+sign*swing*17+2.25*sin(phase*3+sign*.7), -sign*3, 0)
        r["Foot."+side] = (10-sign*5*sin(phase*2-.36), 0, sign*5)
        if variant == "gwen" or (variant == "classic" and sign == -1):
            point, fingers = (sign*.095, -.19, .463), (-sign*.35,-.84,-.26)
        else:
            point, fingers = (sign*.255, -.037, .386), (sign*.16,-.87,-.43)
        place_arm(r, side, point, fingers, offset)
        r["Fingers."+side] = (-6, 0, 0)
    return pose(r, offset)


def rest_pose(variant, phase):
    breath = sin(phase*2)
    tilt = {"classic": 5, "miles": -6, "gwen": -7}[variant]
    bank = sin(phase)
    bias = {"classic":0, "miles":.025, "gwen":-.017}[variant]
    offset = Vector((bias+.021*bank,0,-.022+.009*breath))
    r = {"Spine": (2-2*breath, -bank*2.6, 4*bank),
         "Head": (-2+1.7*sin(phase*2-.45), tilt*cos(phase), 12*sin(phase-.56))}
    legs(r,offset,((-.135,-.026,.099),(.136,.044,.099)))
    for side, sign in (("L",-1),("R",1)):
        r["UpperArm."+side] = (3+sign*bank*4,sign*(1.2-1.7*breath),sign*3)
        r["Forearm."+side] = (-16+3*sin(phase*2-.43),0,0)
        r["Hand."+side] = (5,sign*4,-sign*(66+5*bank))
        r["Fingers."+side] = (-21+5*sin(phase*2-.51),0,0)
    if variant == "miles":
        r["Forearm.L"] = (-24-4*bank,0,0)
        r["UpperArm.L"] = (8,5,-6)
        r["Spine"] = (1-2*breath,-4-bank*3, -10+3*bank)
    elif variant == "gwen":
        r["Spine"] = (3-breath,2-bank*3,8+2*bank)
        r["UpperArm.R"] = (8,7,0)
        r["Forearm.R"] = (-19+4*breath,0,0)
    return pose(r,offset)


def seat_keys(variant, stand):
    # Shift the hips back, brace on the ledge, then let the knees unfold.
    def lower(drop, bend, lean, palms, gaze):
        r = {"Spine": (lean,0,-2), "Head": (gaze-lean,0,4)}
        offset = Vector((0,.028,-drop))
        for side, sign in (("L",-1),("R",1)):
            r["Thigh."+side] = (-bend,3*sign,5*sign)
            r["Shin."+side] = (bend+12*sin(bend*pi/90),0,0)
            r["Foot."+side] = (5,0,sign*6)
            place_arm(r,side,(sign*.262,-.065,palms),(sign*.12,-.77,-.59),offset)
            r["Fingers."+side] = (-10,0,0)
        return pose(r,offset)
    return [(1,stand), (5,lower(.047,24,16,.485,14)), (10,lower(.13,61,22,.41,18)),
            (15,lower(.19,88,10,.367,9)), (20,dangling(0,variant))]


def acrobatics(variant, stand):
    crouch = perched(3, .62)
    if variant == "miles":
        def flip(t):
            angle = -360*t
            pivot = Vector((0, 0, .915))
            center = pivot - quaternion((angle,0,0)) @ pivot
            center.z += .083*sin(t*tau/2)
            return pose({"Root": (angle,0,0), "Spine": (12, 0, 0), "Head": (14, 0, 0),
                         "UpperArm.R": (-36,-29,0), "Forearm.R": (-57,0,0),
                         "UpperArm.L": (-36,29,0), "Forearm.L": (-57,0,0),
                         "Thigh.L": (-84,16,0), "Thigh.R": (-77,-14,0),
                         "Shin.L": (107,0,0), "Shin.R": (105,0,0)},center)
        return [(1,stand),(11,crouch), *[(15+i*2,flip(i/12)) for i in range(13)],
                (45,pose(crouch[0] | {"Root": (-360,0,0)},crouch[1])),
                (60,pose(stand[0] | {"Root": (-360,0,0)}))]
    if variant == "gwen":
        def leap(t):
            return pose({"Spine": (-11, -5, 9), "Head": (-5,8,16),
                         "UpperArm.L": (4,63,0), "UpperArm.R": (-12,-86,0),
                         "Forearm.L": (-12,0,0), "Forearm.R": (-18,0,0),
                         "Thigh.L": (22,51+24*t,0), "Thigh.R": (-16,-48-22*t,0),
                         "Shin.L": (38-30*t,0,0), "Shin.R": (13-10*t,0,0),
                         "Foot.L": (38,0,0), "Foot.R": (42,0,0)},(0,0,.041+t*.044))
        return [(1,stand),(10,crouch),(18,leap(.26)),(25,leap(1)),(32,leap(.39)),(40,crouch),(55,stand)]
    r = {"Spine": (26,-9,-16), "Head": (-21,7,13)}
    offset = Vector((0,0,-.283))
    legs(r,offset,((-.282,.068,.099),(.222,-.188,.099)))
    place_arm(r,"L",(-.124,-.309,.124),(.07,-.54,-1),offset)
    r.update({"UpperArm.R": (25,-48,-14), "Forearm.R": (-13,0,0),
              "Fingers.L": (-34,0,0)})
    land = pose(r,offset)
    return [(1,stand),(9,crouch),(19,swinging(-8,1)),(24,swinging(4,.72)),
            (30,land),(41,land),(48,crouch),(59,stand)]


def special(variant, stand):
    crouch = perched(7, .2)
    if variant == "classic":
        def sling(bank):
            r = {"Spine": (9, -12, bank), "Head": (-13, 9, -15),
                 "UpperArm.L": (-21, 61, -18), "Forearm.L": (-34, 8, 0),
                 "UpperArm.R": (-54, -36, 4), "Forearm.R": (-23, -2, 0),
                 "Hand.R": (-39, 0, 23), "Fingers.R": (-69, 0, 0),
                 "Index.R": (1, 6, 0), "Pinky.R": (-6, -8, 0),
                 "Thigh.L": (-68, 35, 0), "Shin.L": (97, 2, 0),
                 "Thigh.R": (-29, -34, 0), "Shin.R": (76, -4, 0)}
            place_arm(r, "R", (.403, -.301, .891), (.51, -.33, .87), offset=Vector(), lift=0)
            basis = quaternion(r["Spine"]) @ quaternion(r["UpperArm.R"]) @ quaternion(r["Forearm.R"])
            r["Hand.R"] = euler_degrees(basis.inverted() @ quaternion((-9, 209, -7)))
            return pose(r, (0, 0, .098))
        return [(1,stand), (11,crouch), (21,sling(-9)), (31,sling(-2)),
                (39,crouch), (52,stand)]
    if variant == "miles":
        def kick(angle):
            return pose({"Spine": (3, 21, -7), "Head": (2, -14, -17),
                         "UpperArm.R": (-6, -57, 0), "Forearm.R": (-38, 0, 0),
                         "UpperArm.L": (-44, 66, 5), "Forearm.L": (-42, 0, 0),
                         "Thigh.L": (-32, angle, -12), "Shin.L": (19, 5, 2),
                         "Thigh.R": (-35, -23, 0), "Shin.R": (79, 0, 0)}, (0,0,.127))
        return [(1,stand), (10,crouch), (19,kick(93)), (27,kick(81)), (36,crouch), (48,stand)]
    def pirouette(turn):
        return pose({"Root": (0,0,turn), "Head": (-4, -6, 9), "Spine": (2, 5, 0),
                     "UpperArm.L": (-8, 76, 0), "Forearm.L": (-13, 0, 0),
                     "UpperArm.R": (-17, -75, 0), "Forearm.R": (-14, 3, 0),
                     "Thigh.R": (-57, -29, 0), "Shin.R": (95, 17, 0),
                     "Foot.R": (41, 0, 0), "Foot.L": (18, 0, 0)}, (0,0,.056))
    return [(1,stand), (9,crouch), (17,pirouette(0)), (28,pirouette(160)),
            (40,pirouette(360)), (48, pose(crouch[0] | {"Root": (0,0,360)}, crouch[1])),
            (60, pose(stand[0] | {"Root": (0,0,360)}))]


def clips(variant="classic"):
    idle = [(1+i*6,rest_pose(variant,i*tau/24)) for i in range(25)]
    stand = idle[0][1]
    sit = seat_keys(variant,stand)
    return {
        "idle": idle,
        "land": [(1,perched(-3,.05)), (4,perched(-6,.8)), (12,stand)],
        "trick": acrobatics(variant, stand),
        "wave": [(1, idle[0][1]), (13, greeting(-15)), (21, greeting(17)),
                 (29, greeting(-14)), (37, greeting(17)), (45, greeting(-9)), (58, idle[0][1])],
        "signature": special(variant, idle[0][1]),
        **web_sleep_clips(variant),
        "perched": [(1, perched(-4, 0)), (18, perched(-11, .8)), (47, perched(8, .25)), (76, perched(-4, 0))],
        "hang_enter": invert(variant),
        "hang_exit": [(24-frame, sample) for frame, sample in reversed(invert(variant))],
        "hanging": [(1, hanging(-4, -3, variant)), (21, hanging(2, 12, variant)), (44, hanging(4, -9, variant)), (73, hanging(-4, -3, variant))],
        "lounging": [(1, lounging(-4, 0)), (25, lounging(0, 1)), (52, lounging(7, .3)), (84, lounging(-4, 0))],
        "walking": [(1 + n, walking(n*tau/24, variant)) for n in range(25)],
        "sit_down": sit,
        "stand_up": [(21-frame, sample) for frame, sample in reversed(sit)],
        "sitting": [(1 + 4*n, dangling(n*tau/24, variant)) for n in range(25)],
        "dance": [
            (1, idle[0][1]), (8, dancing(0, 0, 0)), (15, dancing(-1, 1, -1)),
            (22, dancing(-1, 0, -.7)), (29, dancing(1, 1, 1)), (36, dancing(1, 0, .7)),
            (43, dancing(-1, 1, 1)), (50, dancing(-1, 0, .7)), (57, dancing(1, 1, -1)),
            (64, dancing(1, 0, -.7)), (71, dancing(-.6, 1, .6)), (77, dancing(0, 0, 0)),
            (86, idle[0][1]),
        ],
        "swinging": [(1, perched(3,.21)), (4, swinging(6,0,variant)), (7, swinging(17,.08,variant)),
                     (12, swinging(12,.74,variant)), (18, swinging(-1,1,variant)),
                     (23, swinging(-13,.72,variant)), (26, swinging(-8,.5,variant)),
                     (30, perched(-6,.4)), (31, perched(-3,.05))],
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
        neutral = (0, 0, 0)
        if bone.name.startswith(("Fingers.", "Index.", "Pinky.")):
            neutral = rotations.get("Fingers."+bone.name[-1], (-16, 0, 0))
        elif "Tip." in bone.name:
            joint = bone.name.replace("Tip.", ".")
            curl = rotations.get(joint, rotations.get("Fingers."+bone.name[-1], (-16,0,0)))[0]
            neutral = (max(-65, curl*.84),0,0)
        elif bone.name.startswith("Thumb."):
            flex = rotations.get("Fingers."+bone.name[-1], (-16,0,0))[0]
            neutral = (max(-16,flex*.24), (-1 if bone.name.endswith("R") else 1)*(10+flex*.39), 0)
        rotation = Euler(tuple(radians(v) for v in rotations.get(bone.name, neutral)))
        if frame > 1 and bone.name != "Root":
            rotation.make_compatible(bone.rotation_euler)
        bone.rotation_euler = rotation
        bone.location = offset if bone.name == "Root" else (0, 0, 0)
        scale = 1
        if bone.name in PROPS:
            scale = PROP_SCALE if bone.name in shown_props else .001
        if bone.name in ("Lenses", "Eyelids"):
            closed = "Closed" in shown_props
            scale = 1 if closed == (bone.name == "Eyelids") else .77
        bone.scale = (scale, scale, scale)
        bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone.name)
        if bone.name == "Root":
            bone.keyframe_insert(data_path="location", frame=frame, group=bone.name)
        if bone.name == "Hammock":
            if "Sleep" in shown_props:
                bone.location = (-.007, 0, .308 + (offset[2]-.647)*.26)
                bone.scale = (139, 155, 136)
            else:
                bone.location = (0, 0, 0)
            bone.keyframe_insert(data_path="location", frame=frame, group=bone.name)
        if bone.name in PROPS or bone.name in ("Lenses", "Eyelids"):
            bone.keyframe_insert(data_path="scale", frame=frame, group=bone.name)


def ground_contacts(scene, rig, action, end, planted):
    # Between a deep crouch and standing, the bent knee follows an arc.
    # Solve the height of the boot sole at each frame, including toe-off.
    rig.animation_data.action_slot = action.slots[0]
    root = rig.pose.bones["Root"]
    feet = [rig.pose.bones["Foot."+side] for side in ("L","R")]
    outline = [Vector((.089*cos(tau*i/16), -.058+.146*sin(tau*i/16), -.09))
               for i in range(16)]
    outline.append(Vector((0, -.055, -.096)))
    keys = []
    for frame in range(1, end+1):
        scene.frame_set(frame)
        floor = min((foot.matrix @ point).z for foot in feet for point in outline)
        if planted or floor < .048:
            # Ease out the small toe clearance once the boots are airborne.
            margin = min(1, max(0, (.048-floor)/.045))
            correction = .003-floor if planted else max(0, .003-floor)
            if not planted and frame not in (1, end):
                correction += .021*margin
            keys.append((frame, root.location.z + correction))
        else:
            keys.append((frame, root.location.z))
    for frame, height in keys:
        root.location.z = height
        root.keyframe_insert(data_path="location", index=2, frame=frame, group="Root")


def build_actions(bpy, rig, variant='classic'):
    rig.animation_data_create()
    actions = {}
    for name, samples in clips(variant).items():
        action = bpy.data.actions.new(name)
        rig.animation_data.action = action
        for frame, sample in samples:
            apply_pose(rig, frame, sample)
        if name in ("signature", "trick", "sleep_enter", "wake", "walking", "dance"):
            ground_contacts(bpy.context.scene, rig, action, samples[-1][0], name in ("walking","dance"))
        actions[name] = action
        track = rig.animation_data.nla_tracks.new()
        track.name = name
        track.strips.new(name, 1, action)
        track.mute = True
    rig.animation_data.action = actions["idle"]
    rig.animation_data.action_slot = actions["idle"].slots[0]
    return actions
