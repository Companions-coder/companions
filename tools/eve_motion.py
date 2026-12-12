"""Keyframe EVE's rigid joints and eye shapes, then export the desktop GLB."""

from math import radians

import bpy


def pose(seconds, **channels):
    return round(seconds * 30) + 1, channels


SLEEP = dict(height=.036, head=(0, 0, 0), lift=-.097, fold=1, lamp=1,
             left=(0, 9, 0), right=(0, -9, 0), eyes="Sleep")


CLIPS = {
    "idle": [pose(0), pose(.9, height=.164, head=(1, 0, 3)),
             pose(1.54, height=.147, head=(1, 0, 2)), pose(1.64, height=.143, eyes="Blink"),
             pose(1.77, height=.137), pose(2.58, height=.108, head=(-1, 0, -2)), pose(3.55)],
    "glide": [pose(0, height=.221, body=(11, 0, 0), head=(-7, 0, 0), lift=.025,
                   left=(25, -12, 0), right=(25, 12, 0)),
              pose(1.22, height=.298, body=(14, 0, 0), head=(-10, 0, 0), lift=.025,
                   left=(32, -15, 0), right=(32, 15, 0)),
              pose(2.44, height=.221, body=(11, 0, 0), head=(-7, 0, 0), lift=.025,
                   left=(25, -12, 0), right=(25, 12, 0))],
    "sitting": [pose(0, height=.154, left=(0, -4, 0), right=(0, 4, 0), eyes="Happy"),
                pose(1.31, height=.23, head=(3, 0, 0), left=(4, -5, 0), right=(4, 5, 0), eyes="Happy"),
                pose(2.62, height=.154, left=(0, -4, 0), right=(0, 4, 0), eyes="Happy")],
    "scan": [pose(0), pose(.45, height=.235, head=(14, 0, -37), lift=.036, eyes="Thinking"),
             pose(1.43, height=.177, head=(17, 0, 34), lift=.041, eyes="Thinking"),
             pose(1.89, height=.153, head=(14, 0, 0), lift=.041, eyes="Curious"),
             pose(2.28, height=.269, head=(-5, 0, 0), left=(-19, -41, 0),
                  right=(-19, 41, 0), eyes="Excited"), pose(2.92)],
    "space_twirl": [pose(0), pose(.38, height=.22, body=(4, 7, 18), head=(-4, -5, 12),
                                   left=(12, -68, 0), right=(12, 68, 0), eyes="Happy"),
                    pose(.97, height=.302, body=(8, 0, 167), head=(-6, -4, 15),
                         left=(8, -69, 0), right=(8, 69, 0), eyes="Happy"),
                    pose(1.63, height=.245, body=(5, -6, 332), head=(-4, 8, 12),
                         left=(14, -57, 0), right=(14, 57, 0), eyes="Happy"),
                    pose(2.17, height=.135, body=(0, 0, 360))],
    "look_around": [pose(0), pose(.48, head=(2, -2, -38), lift=.024, eyes="Curious"),
                    pose(.96, head=(3, -3, -35), lift=.021, eyes="Curious"),
                    pose(1.55, head=(4, 4, 36), lift=.02, eyes="Curious"),
                    pose(1.99, head=(3, 3, 32), lift=.019, eyes="Curious"), pose(2.48)],
    "curious": [pose(0), pose(.51, height=.168, body=(0, -6, 0), head=(-3, 22, -9),
                            lift=.09, left=(4, -15, 0), right=(11, 23, 0), eyes="Curious"),
                pose(1.33, height=.153, body=(0, -4, 0), head=(0, 21, -6), lift=.082, eyes="Curious"),
                pose(1.91)],
    "thinking": [pose(0), pose(.58, body=(2, -5, 0), head=(9, 17, -14), lift=.082,
                              left=(-108, -21, 6), right=(3, 11, 0), eyes="Thinking"),
                 pose(1.45, height=.11, body=(2, -4, 0), head=(5, 15, -10), lift=.069,
                      left=(-112, -24, 7), right=(3, 11, 0), eyes="Thinking"), pose(2.14)],
    "happy": [pose(0), pose(.33, height=.183, body=(4, 0, 0), head=(7, 0, 0), lift=.019,
                           left=(-22, -118, 0), right=(-22, 118, 0), eyes="Happy"),
              pose(.81, height=.165, body=(2, 0, 0), head=(4, 0, 0), lift=.01,
                   left=(-20, -113, 0), right=(-20, 113, 0), eyes="Happy"), pose(1.43)],
    "excited": [pose(0), pose(.29, height=.200, body=(3, -8, 0), head=(5, 6, 0), lift=.019,
                             left=(-21, -136, 0), right=(-21, 102, 0), eyes="Excited"),
                pose(.62, height=.132, head=(4, -7, 0), lift=.035,
                     left=(-13, -102, 0), right=(-25, 133, 0), eyes="Excited"),
                pose(.91, height=.188, head=(6, 5, 0), lift=.027,
                     left=(-22, -132, 0), right=(-20, 121, 0), eyes="Excited"), pose(1.47)],
    "wave": [pose(0), pose(.37, height=.161, head=(3, -9, 7), lift=.04,
                           left=(-16, -144, 4), eyes="Happy"),
             pose(.56, height=.155, head=(4, -9, 7), lift=.04, left=(-22, -112, 2), eyes="Happy"),
             pose(.75, height=.161, head=(3, -8, 7), lift=.04, left=(-16, -143, 4), eyes="Happy"),
             pose(.95, height=.155, head=(3, -7, 5), lift=.04, left=(-22, -111, 2), eyes="Happy"),
             pose(1.15, head=(2, -5, 3), lift=.024, left=(-16, -139, 4), eyes="Happy"), pose(1.68)],
    "nod": [pose(0), pose(.25, head=(10, 0, 0), lift=.045),
            pose(.54, height=.115, head=(-17, 0, 0), lift=.065, eyes="Blink"),
            pose(.85, head=(9, 0, 0), lift=.037), pose(1.14, head=(-12, 0, 0), lift=.046), pose(1.45)],
    "shake": [pose(0), pose(.30, head=(-4, 2, -27), lift=.035, eyes="Blink"),
              pose(.59, head=(-4, -2, 25), lift=.031, eyes="Blink"),
              pose(.87, head=(-3, 1, -21), lift=.027, eyes="Blink"),
              pose(1.13, head=(-2, 0, 15), lift=.015), pose(1.48)],
    "sleep_enter": [pose(0), pose(.36, height=.178, head=(7, 0, 0), eyes="Curious"),
                    pose(.70, height=.123, head=(-6, 0, 0), eyes="Blink", fold=.27,
                         left=(0,1,0), right=(0,-1,0)), pose(1.5, **SLEEP)],
    "sleep": [pose(0, **SLEEP),
              pose(.98, **(SLEEP | dict(height=.052, lamp=.84))),
              pose(2.18, **SLEEP)],
    "wake": [pose(0, **SLEEP), pose(.38, **(SLEEP | dict(lamp=0, height=.071))),
             pose(.8, height=.149, head=(8, 0, 0), lift=.046, eyes="Blink",
                  left=(1,-30,0), right=(1,30,0)),
             pose(1.11, height=.171, head=(3, -5, 0), eyes="Curious"), pose(1.53)],
    "shy": [pose(0), pose(.51, height=.106, body=(4, -4, -7), head=(-9, 14, 12), lift=.07,
                          left=(-125, -22, 8), right=(7, 13, 0), eyes="Shy"),
            pose(1.18, height=.096, body=(3, -4, -7), head=(-11, 15, 9), lift=.078,
                 left=(-121, -19, 9), right=(6, 12, 0), eyes="Shy"), pose(1.90)],
    "dance": [pose(0),
              pose(.36, height=.174, body=(3, 8, -11), head=(0, -7, 12), lift=.039,
                   left=(-14, -103, -8), right=(-16, 30, 4), eyes="Happy"),
              pose(.73, height=.112, body=(-4, 0, 0), head=(-3, 1, 0), lift=.024,
                   left=(-11, -49, 0), right=(-11, 49, 0), eyes="Happy"),
              pose(1.08, height=.178, body=(3, -8, 11), head=(1, 9, -12), lift=.043,
                   left=(-19, -31, -4), right=(-13, 103, 8), eyes="Happy"),
              pose(1.46, height=.122, body=(-3, 0, 0), head=(-2, 0, 0), lift=.012,
                   left=(0, -48, 0), right=(0, 48, 0), eyes="Happy"),
              pose(1.83, height=.192, body=(6, 0, 0), head=(6, 0, 0), lift=.039,
                   left=(-15, -118, 0), right=(-15, 118, 0), eyes="Excited"), pose(2.42)],
}


def animate(scene, output):
    character = bpy.data.collections["EVE"]
    hover, head, left, right = (character.objects[name] for name in ("Hover", "Head", "Shoulder.L", "Shoulder.R"))
    eyes = [character.objects[name].data.shape_keys for name in ("Eye.L", "Eye.R")]
    lamp = character.objects["PlantLight"]
    lenses = [character.objects[n] for n in ("Eye.L", "Eye.R")]
    animated = (hover, head, left, right, lamp, *lenses, *eyes)
    neutral_left, neutral_right = tuple(left.rotation_euler), tuple(right.rotation_euler)
    for name, timing in CLIPS.items():
        for frame, channels in timing:
            hover.location.z = channels.get("height", .135)
            head.location.z = 1.446 + channels.get("lift", 0)
            for obj, channel, rotation in ((hover, "body", (0, 0, 0)), (head, "head", (0, 0, 0)),
                                           (left, "left", neutral_left), (right, "right", neutral_right)):
                obj.rotation_euler = tuple(map(radians, channels[channel])) if channel in channels else rotation
                obj.keyframe_insert(data_path="rotation_euler", frame=frame)
            fold = channels.get("fold", 0)
            for side, arm in ((1, left), (-1, right)):
                arm.location.x = side*(.459-.156*fold)
            for lens in lenses:
                lens.location.y = .05*fold
            lamp.location.y = .06*(1-min(1, channels.get("lamp", 0)*2))
            power = max(.01, channels.get("lamp", 0))
            lamp.scale = (power, 1, power)
            lamp.keyframe_insert(data_path="scale", frame=frame)
            for obj in (hover, head, left, right, lamp, *lenses):
                obj.keyframe_insert(data_path="location", frame=frame)
            for eye in eyes:
                for shape in list(eye.key_blocks)[1:]:
                    shape.value = float(shape.name == channels.get("eyes"))
                    shape.keyframe_insert(data_path="value", frame=frame)
        for target in animated:
            data = target.animation_data
            action = data.action
            action.name = f"{name} · {target.name}"
            data.action = None
            track = data.nla_tracks.new()
            track.name = name
            strip = track.strips.new(name, 1, action)
            strip.extrapolation = "NOTHING"
            track.mute = name != "idle"

    scene.frame_end = CLIPS["idle"][-1][0]
    scene.frame_set(1)
    for obj in character.objects:
        obj.select_set(True)
    glb = output / "eve.glb"
    result = bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", use_selection=True,
                                       export_animation_mode="NLA_TRACKS", export_anim_slide_to_zero=True,
                                       export_frame_range=False, export_current_frame=True,
                                       export_optimize_animation_keep_anim_object=True, export_yup=True)
    if result != {"FINISHED"}:
        raise RuntimeError(f"Could not export {glb}: {result}")
    for obj in character.objects:
        obj.select_set(False)
    scene.frame_set(1)
