"""Desktop actions for the two soft characters and the independent dome/drive rig."""
from math import radians, sin, cos, tau

import bpy
from mathutils import Euler


def pose(frame, **values):
    return frame + 1, values


def soft_clips(small):
    seated = dict(sit=1, lean=(-6, 0, 0), head=(4, -4, 0), arms=(3, 3), swing=(-12, -12))
    charging = seated | dict(dock=1, blink=.8, head=(7, 4, 0))
    asleep = dict(sit=1, dock=1, lean=(-10, -7, 0), head=(19, 15, -5), blink=1,
                  swing=(-42, -42), reach=(-27, 27), inflate=.86)
    walk = []
    frames = 20 if small else 26
    for step in range(frames + 1):
        t = step / frames
        shift = sin(tau*t)
        swing = cos(tau*t)
        walk.append(pose(step, gait=t, sway=(.036 if small else .027)*shift,
                         rise=.018 * shift**2, lean=(3, 2*shift, -3*swing),
                         head=(-2, -2*shift-4, 3*swing),
                         swing=(13*swing, -13*swing), arms=(2, 2)))
    return {
        "idle": [pose(0), pose(29, rise=.019, head=(-2, -3, 3), arms=(2, 2)),
                 pose(49, rise=.009), pose(52, blink=1), pose(55),
                 pose(79, head=(1, 2, -2), rise=-.009), pose(108)],
        "walking": walk,
        "sitting": [pose(0, **seated), pose(32, **(seated | dict(head=(1, 1, 3), rise=.014))),
                    pose(52, **seated), pose(55, **(seated | dict(blink=1))),
                    pose(58, **seated), pose(84, **seated)],
        "wave": [pose(0), pose(7, arms=(1, 6), bend=(0, .32)),
                 pose(18, arms=(1, 5), bend=(0, 1), wrist=(0, 11), head=(2, -17, -3)),
                 pose(26, arms=(1, -4), bend=(0, .98), wrist=(0, -14), head=(1, -20, -4)),
                 pose(34, arms=(1, 6), bend=(0, 1), wrist=(0, 12), head=(1, -17, -4)),
                 pose(42, arms=(1, -4), bend=(0, .98), wrist=(0, -12), head=(0, -16, -4)),
                 pose(49, arms=(1, 3), bend=(0, 1), wrist=(0, 6), head=(0, -12, -3)),
                 pose(64)],
        "curious": [pose(0), pose(15, head=(4, 16, 8), lean=(3, 6, 0), arms=(4, 6)),
                    pose(33, head=(1, 13, 5), lean=(1, 6, 0), arms=(3, 5)), pose(51)],
        "look_around": [pose(0), pose(14, head=(-2, -5, -42), lean=(0, 0, -6)),
                        pose(28, head=(0, -2, -38), lean=(0, 0, -6)),
                        pose(46, head=(-1, -8, 43), lean=(0, 0, 5)),
                        pose(60, head=(0, -5, 36), lean=(0, 0, 5)), pose(76)],
        "nod": [pose(0), pose(7, head=(-9, -5, 0)), pose(14, head=(20, -5, 0), blink=1, rise=-.018),
                pose(23, head=(-7, -5, 0)), pose(31, head=(17, -5, 0), rise=-.014), pose(43)],
        "shake": [pose(0), pose(9, head=(1, -5, -31)), pose(18, head=(2, -7, 29)),
                  pose(27, head=(0, -4, -26)), pose(36, head=(2, -6, 20)), pose(46)],
        "happy": [pose(0), pose(8, rise=-.025, swing=(-9, -9), blink=1),
                  pose(21, rise=.02, arms=(2, 2), bend=(.95, .95), head=(-6, -6, 0)),
                  pose(36, rise=.01, bend=(.91, .91), head=(-3, 1, 0)), pose(53)],
        "dance": [pose(0),
                  pose(13, lift=1, sway=-.051, lean=(0, -5, 5), head=(-3, 6, -4),
                       bend=(.94, .08), swing=(-3, -9)),
                  pose(24, rise=-.024, blink=1, swing=(-17, -17)),
                  pose(37, lift=-1, sway=.051, lean=(0, 5, -5), head=(-4, -14, 4),
                       bend=(.08, .94), swing=(-9, -3)),
                  pose(48, rise=-.025, swing=(-16, -16)),
                  pose(60, bend=(.96, .96), head=(-7, -6, 0), rise=.015),
                  pose(69, bend=(.92, .92), head=(6, -6, 0), blink=1), pose(85)],
        "sleep_enter": [pose(0), pose(11, head=(8, -16, 0), lean=(4, -6, 0), blink=.65),
                        pose(20, head=(2, 5, 0), lean=(1, 5, 0), dock=.18),
                        pose(34, **charging), pose(53, **asleep)],
        "sleep": [pose(0, **asleep), pose(46, **(asleep | dict(inflate=.88, light=.23))),
                  pose(92, **asleep)],
        "wake": [pose(0, **asleep), pose(13, **charging),
                 pose(25, **(seated | dict(dock=1, head=(-4, -6, 0)))),
                 pose(38, bend=(.63, .63), head=(-7, -5, 0), rise=.018), pose(50)],
        **hero_signatures(small),
    }


def big_wave():
    def greet(t, amount, bank, wrist):
        return pose(t, greet=(0, amount), lean=(0, bank, 0), head=(-1, -22*amount, -3*amount),
                    arms=(-6*amount, wrist*.24*amount), wrist=(0, wrist), sway=.026*amount)
    return [pose(0), greet(8,.39,-4,0), greet(18,1,-14,16),
            greet(26,1,-15,-12), greet(34,1,-14,19), greet(42,1,-15,-9),
            greet(50,1,-13,15), greet(60,.48,-7,4), pose(70)]


def belly_clips():
    # Kneel, brace, then settle onto the vinyl belly. The near arm drapes
    # alongside the torso, the far hand comes forward under the cheek.
    rest = dict(prone=1, heading=-59, lean=(90,0,0), blink=1,
                head=(-14,-4,69), swing=(0,-29), arms=(0,6), pillow=(1,0), legs=90,
                belly=.454, hip_back=.285, squash=.74, cheek=.213)
    brace = dict(prone=.68, heading=-55, lean=(56,0,0), head=(-20,1,23),
                 swing=(-19,-39), arms=(4,0), pillow=(.48,0), legs=83, belly=.562,
                 hip_back=.201, squash=.92, blink=.4)
    kneel = dict(prone=.32, heading=-31, lean=(19,0,0), head=(8,0,6),
                 swing=(-30,-25), arms=(5,3), pillow=(.18,0), legs=62, belly=.598,
                 hip_back=.088, blink=.15)
    return {
        "sleep_enter":[pose(0), pose(8, head=(11,-4,0), blink=.8, heading=-9),
                       pose(19, **kneel), pose(32, **brace),
                       pose(47, **(rest | dict(lean=(85,0,0), belly=.481, blink=.88,
                                               swing=(0,-30), cheek=.175))), pose(60, **rest)],
        "sleep":[pose(0, **rest),
                 pose(46, **(rest | dict(squash=.762, belly=.467, cheek=.222,
                                         head=(-12,-3,69), swing=(0,-28)))),
                 pose(102, **rest)],
        "wake":[pose(0, **rest), pose(10, **(rest | dict(blink=.08, head=(-19,-3,60), cheek=.142))),
                pose(20, **(rest | dict(lean=(83,0,0), blink=0, cheek=.085, belly=.491,
                                        swing=(0,-30), head=(-23,0,40)))),
                pose(32, **(brace | dict(blink=0))), pose(44, **kneel),
                pose(55, heading=-9, head=(-11,-8,0), arms=(9,9)), pose(64)]
    }


def hero_signatures(small):
    if small:
        return {
            "peek": [pose(0), pose(12, head=(9, 0, 0), swing=(-48, -48), reach=(-28, 28)),
                     pose(24, swing=(-103, -103), reach=(-31, 31), blink=1, head=(8, -7, 0)),
                     pose(39, swing=(-101, -92), reach=(-30, 35), head=(2, 2, -7)),
                     pose(54, swing=(-80, -75), reach=(-27, 26), head=(-2, 8, -4)), pose(70)],
            "wobble": [pose(0), pose(17, lean=(5, 11, -5), head=(7, 4, 6), blink=.7, arms=(2, 27)),
                       pose(28, lean=(2, -9, 6), head=(6, -16, 1), blink=1, arms=(23, 3)),
                       pose(45, lean=(9, 4, -2), head=(12, 0, 0), blink=1, rise=-.049),
                       pose(56, lean=(-3, -2, 0), head=(-8, -8, 0), arms=(11, 11)), pose(74)],
        }
    return {
        "wave": big_wave(),
        **belly_clips(),
        "fist_bump": [pose(0), pose(15, swing=(2, -59), reach=(0, 19), head=(1, -9, -9)),
                      pose(26, swing=(1, -88), reach=(0, 28), lean=(6, 0, 4), curl=(1, 1)),
                      pose(36, swing=(0, -85), reach=(0, 23), lean=(3, 0, 0)),
                      pose(49, swing=(0, -39), bend=(0, .91), wrist=(0, -12), head=(-4, -15, -5)),
                      pose(68)],
        "hug": [pose(0), pose(17, swing=(-48, -48), arms=(14, 14), reach=(8, -8), curl=(0, 0)),
                pose(35, swing=(-72, -72), reach=(-30, 30), lean=(7, 0, 0), head=(5, 2, 0)),
                pose(50, swing=(-70, -70), reach=(-31, 31), blink=1, head=(7, 3, 0)),
                pose(65, swing=(-47, -47), reach=(-13, 13), head=(0, -4, 0)), pose(82)],
    }


def droid_clips():
    asleep = dict(pitch=19, bank=-46, look=16, park=1)
    return {
        "idle": [pose(0), pose(30, bank=2, look=6), pose(64, pitch=-2, look=-6), pose(102)],
        "walking": [pose(6*i, roll=30*i, pitch=7 + 1.4*sin(i*tau/6),
                         bank=2*cos(i*tau/6), look=4*sin(i*tau/12)) for i in range(13)],
        "sitting": [pose(0, bank=7, look=-7), pose(34, pitch=-3, bank=4, look=3),
                    pose(62, bank=7, look=-7)],
        "wave": [pose(0), pose(10, bank=15, look=-10, pitch=-4),
                 pose(20, bank=-12, look=12), pose(30, bank=13, look=-11),
                 pose(40, bank=-9, look=10), pose(54)],
        "curious": [pose(0), pose(13, pitch=5, bank=19, look=-16),
                    pose(35, pitch=2, bank=15, look=-11), pose(51)],
        "look_around": [pose(0), pose(13, look=-59, bank=-5), pose(25, look=-57, pitch=-6),
                        pose(45, look=64, bank=4), pose(59, look=56), pose(74)],
        "nod": [pose(0), pose(6, pitch=-5), pose(13, pitch=15), pose(21, pitch=-4),
                pose(29, pitch=12), pose(39)],
        "shake": [pose(0), pose(8, look=-37), pose(17, look=35), pose(26, look=-33),
                  pose(34, look=23), pose(44)],
        "happy": [pose(0), pose(8, pitch=10), pose(16, pitch=-10, bank=8, look=30),
                  pose(25, bank=-6, look=-22), pose(31, pitch=-5, bank=5, look=16), pose(43)],
        "dance": [pose(0), pose(10, bank=13, pitch=-4, look=-23, spin=30),
                  pose(20, pitch=7, look=12), pose(30, bank=-13, pitch=-4, look=24, spin=-30),
                  pose(40, pitch=6), pose(48, bank=8, look=90, spin=12), pose(56, look=180),
                  pose(64, bank=-8, look=270, spin=-12), pose(73, look=360)],
        "sleep_enter": [pose(0), pose(10, pitch=6, look=-16), pose(18, pitch=3, bank=-5, park=.66),
                        pose(36, pitch=20, bank=-49, look=18, park=1), pose(45, **asleep)],
        "sleep": [pose(0, **asleep), pose(49, **(asleep | dict(bank=-44, pitch=18))),
                  pose(98, **asleep)],
        "wake": [pose(0, **asleep), pose(9, pitch=17, bank=-35, look=4, park=.6),
                 pose(22, pitch=-6, bank=6, look=11), pose(31, pitch=3, look=-8), pose(42)],
        "approval": [pose(0), pose(9, pitch=9, look=-19), pose(17, bank=-5, signal=.98),
                     pose(27, pitch=-6, bank=7, signal=1), pose(45, pitch=3, bank=4, signal=1),
                     pose(55, pitch=6, look=-9, signal=.05), pose(66)],
        "scout": [pose(0), pose(14, bank=-18, look=-57, spin=-24),
                  pose(29, bank=-14, pitch=-6, look=-35, spin=-14),
                  pose(43, bank=15, pitch=3, look=62, spin=23),
                  pose(53, bank=9, look=42, spin=14), pose(70)],
    }


def rotate(obj, frame, angles):
    obj.rotation_euler = tuple(map(radians, angles))
    obj.keyframe_insert(data_path="rotation_euler", frame=frame)


def position(obj, frame, xyz):
    obj.location = xyz
    obj.keyframe_insert(data_path="location", frame=frame)


def morph(obj, frame, value):
    shape = obj.data.shape_keys.key_blocks[1]
    shape.value = value
    shape.keyframe_insert(data_path="value", frame=frame)


def floor_height(sole, rotation):
    up = rotation.to_matrix()[2]
    return -min(up.dot(vertex.co) for vertex in sole.vertices)


def settle_feet(objects, frames):
    # Rotating from heel to sole follows an arc between sitting and standing.
    # Sample it explicitly so no intermediate pose crosses the floor.
    for label in ("L", "R"):
        hip = objects["Hip" + label]
        sole = objects["Foot" + label].data
        action = hip.animation_data.action
        channels = action.layers[0].strips[0].channelbags[0].fcurves
        angles = sorted((c for c in channels if c.data_path == "rotation_euler"), key=lambda c: c.array_index)
        for frame in range(frames[0][0], frames[-1][0] + 1):
            rotation = Euler(tuple(curve.evaluate(frame) for curve in angles))
            hip.location.z = floor_height(sole, rotation)
            hip.keyframe_insert(data_path="location", index=2, frame=frame)


def lift_hands(objects, frames):
    # Sample the curved reach. The palm follows the actual end ring while
    # the fingers and wrist have their own curl, turn and wave controls.
    for side, label in ((1, "L"), (-1, "R")):
        wrist = objects["Wrist" + label]
        keys = list(objects["Arm" + label].data.shape_keys.key_blocks)[1:]
        index = 0 if side == 1 else 1
        for (start, before), (end, after) in zip(frames, frames[1:]):
            def blend(name, default=0):
                a = before.get(name, (default, default))[index]
                b = after.get(name, (default, default))[index]
                return a + (b - a) * fraction

            for frame in range(start, end + 1):
                fraction = .5 - .5 * cos(tau * .5 * (frame - start) / (end - start))
                amount = blend("bend")
                greeting = blend("greet") if "greeting_path" in wrist else 0
                pillow = blend("pillow") if "pillow_path" in wrist else 0
                group = "Greeting" if greeting else "Pillow" if pillow else "Lift"
                path = wrist[group.lower()+"_path"]
                phase = (greeting or pillow or amount) * (len(path)-1)
                for key in keys:
                    active = key.name.startswith(group)
                    key.value = max(0, 1-abs(phase-int(key.name[-1]))) if active else 0
                    key.keyframe_insert(data_path="value", frame=frame)
                near = min(int(phase), len(path)-2)
                offset = [a + (b-a)*(phase-near) for a, b in zip(path[near], path[near+1])]
                position(wrist, frame, offset)
                turn = max(0, 1 - (greeting or amount) * 1.3)
                curl = blend("curl", .74) * turn
                if "greeting_path" in wrist:
                    size = 1 - .155*greeting
                    wrist.scale = (size, size, (.86 + .16*greeting)*size)
                    wrist.keyframe_insert(data_path="scale", frame=frame)
                if pillow:
                    rotate(wrist, frame, (0, -243*pillow, -75*(1-pillow)))
                elif greeting:
                    # Turn the palm out while the elbow comes up. The shoulder
                    # stays low and the small sideways wave comes from the wrist.
                    rotate(wrist, frame, (-180*greeting, -blend("wrist"), 75+105*greeting))
                else:
                    rotate(wrist, frame, (0, -side * (amount*181 + blend("wrist")), -side*75*turn))
                morph(objects["Palm" + label], frame, curl)


def animate_soft(objects, small, frame, values):
    sit = values.get("sit", 0)
    drop = (.124 if small else .267) * sit
    amount = values.get("prone", 0)
    if small:
        dock = values.get("dock", 0)
        position(objects["Cushion"], frame, (0, 0, .15*dock))
        objects["ChargingDock"].scale = (max(dock, .001),)*3
        objects["ChargeLight"].scale = (values.get("light", 1), 1, 1)
        objects["Body"].scale = (1, 1, values.get("inflate", 1))
        for part in ("ChargingDock", "ChargeLight", "Body"):
            objects[part].keyframe_insert(data_path="scale", frame=frame)
    else:
        rotate(objects["Root"], frame, (0,0,values.get("heading",0)))
        position(objects["Root"], frame, (.113*amount,0,0))
        position(objects["Head"], frame, (.012+.047*amount, -.053-values.get("cheek",0), 1.023))
        objects["Body"].scale = (1,values.get("squash",1),1)
        objects["Body"].keyframe_insert(data_path="scale", frame=frame)
    height = values.get("belly", .76 - drop + values.get("rise", 0))
    position(objects["Body"], frame, (values.get("sway", 0), 0, height))
    rotate(objects["Body"], frame, values.get("lean", (0, 0, 0)))
    x, y, z = values.get("head", (0, 0, 0))
    rotate(objects["Head"], frame, (x, y + (11 if small else 7), z))
    morph(objects["Face"], frame, values.get("blink", 0))
    for i, side in enumerate((1, -1)):
        label = "L" if side == 1 else "R"
        shoulder = objects["Shoulder" + label]
        rotate(shoulder, frame, (values.get("swing", (0, 0))[i],
                                 -side * values.get("arms", (0, 0))[i], values.get("reach", (0, 0))[i]))
        hip = objects["Hip" + label]
        angle = values.get("legs", -78*sit)
        forward = .06 * sit - values.get("hip_back",0)
        lift = max(0, values.get("lift", 0) * side) * .082
        if "gait" in values:
            phase = (values["gait"] + i * .5) % 1
            stride = .184 if small else .238
            if phase < .5:
                forward = stride * (1 - 4 * phase)
            else:
                forward = -stride * cos(tau * (phase - .5))
                lift = (.078 if small else .092) * sin(tau * phase)**2
            angle = -10 * forward / stride
            forward += (.35 if small else .532) * sin(radians(angle))
        rotate(hip, frame, (angle, -side * 5 * sit, 0))
        # Anchor the contact patch to the floor as the broad rounded boot rocks.
        sole = objects["Foot" + label].data
        contact = floor_height(sole, hip.rotation_euler)
        position(hip, frame, (hip.location.x, -forward, contact + lift))


def make_clips(scene, group, key, glb):
    objects = group.objects
    droid = key == "bb-8"
    small = key == "small-hero"
    clips = droid_clips() if droid else soft_clips(small)
    for name, frames in clips.items():
        for frame, values in frames:
            if droid:
                rotate(objects["Roll"], frame, (values.get("roll", 0), 0, values.get("spin", 0)))
                rotate(objects["Mount"], frame, (values.get("pitch", 0), values.get("bank", 0), 0))
                rotate(objects["Head"], frame, (0, 0, values.get("look", 0)))
                park = values.get("park", 0)
                position(objects["Aerials"], frame, (0, 0, 1.061-.232*park))
                objects["OpticLight"].scale = (1-park,)*3
                objects["OpticLight"].keyframe_insert(data_path="scale", frame=frame)
                signal = objects["Signal"]
                signal.scale = (values.get("signal", 0),) * 3
                signal.keyframe_insert(data_path="scale", frame=frame)
            else:
                animate_soft(objects, small, frame, values)
        if not droid:
            lift_hands(objects, frames)
            if name in ("sleep_enter", "wake"):
                settle_feet(objects, frames)
        targets = [obj for obj in objects if obj.animation_data]
        targets.extend(obj.data.shape_keys for obj in objects if obj.type == "MESH" and obj.data.shape_keys)
        for target in targets:
            data = target.animation_data
            action = data.action
            action.name = f"{name} · {target.name}"
            if droid and name == "walking" and target.name == "Roll":
                for layer in action.layers:
                    for strip in layer.strips:
                        for bag in strip.channelbags:
                            for curve in bag.fcurves:
                                for point in curve.keyframe_points:
                                    point.interpolation = "LINEAR"
            data.action = None
            track = data.nla_tracks.new()
            track.name = name
            strip = track.strips.new(name, 1, action)
            strip.extrapolation = "NOTHING"
            track.mute = name != "idle"
    scene.frame_end = clips["idle"][-1][0]
    scene.frame_set(1)
    for obj in objects:
        obj.select_set(True)
    result = bpy.ops.export_scene.gltf(
        filepath=str(glb), export_format="GLB", use_selection=True,
        export_animation_mode="NLA_TRACKS", export_anim_slide_to_zero=True,
        export_frame_range=False, export_current_frame=True,
        export_optimize_animation_keep_anim_object=True, export_yup=True)
    if result != {"FINISHED"}:
        raise RuntimeError(f"Failed to export {glb}")
    for obj in objects:
        obj.select_set(False)
    scene.frame_set(1)
