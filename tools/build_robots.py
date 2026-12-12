"""Build the two soft robots and BB-8 in a clean, background Blender session.

blender -b --factory-startup -P tools/build_robots.py -- --views --animate
"""
from math import cos, sin, sqrt, tau, radians, pi
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_eve import ROOT, material, object_in, setup_studio

NAMES = {"small-hero": "Small Hero", "big-hero": "Big Hero", "bb-8": "BB-8"}


class Surface:
    """Collect adjacent panels of the same moving part into one editable mesh."""

    def __init__(self):
        self.vertices = []
        self.faces = []
        self.slots = []
        self.indices = []

    def grid(self, mat, point, columns, rows, closed=False):
        if mat not in self.slots:
            self.slots.append(mat)
        slot = self.slots.index(mat)
        previous = None
        for j in range(rows + 1):
            ring = []
            for i in range(columns if closed else columns + 1):
                ring.append(len(self.vertices))
                self.vertices.append(tuple(point(i / columns, j / rows)))
            if closed:
                ring.append(ring[0])
            if previous:
                for i in range(columns):
                    self.faces.append((previous[i], previous[i + 1], ring[i + 1], ring[i]))
                    self.indices.append(slot)
            previous = ring

    def solid(self, mat, point, segments=48, rows=24):
        """A rotational surface with single pole vertices and smooth normals."""
        if mat not in self.slots:
            self.slots.append(mat)
        slot = self.slots.index(mat)
        previous = None
        for j in range(rows + 1):
            count = 1 if j in (0, rows) else segments
            ring = []
            for i in range(count):
                ring.append(len(self.vertices))
                self.vertices.append(tuple(point(i / segments, j / rows)))
            if count == 1:
                ring *= segments
            if previous:
                for i in range(segments):
                    k = (i + 1) % segments
                    self.faces.append(tuple(dict.fromkeys((previous[i], previous[k], ring[k], ring[i]))))
                    self.indices.append(slot)
            previous = ring

    def ellipsoid(self, mat, center, radii, segments=32, rows=16, axes=None):
        def point(u, v):
            a, b = u * tau, pi * (v - .5)
            x, y, z = radii[0] * cos(b) * cos(a), radii[1] * cos(b) * sin(a), radii[2] * sin(b)
            if axes:
                return Vector(center) + axes[0] * x + axes[1] * y + axes[2] * z
            return center[0] + x, center[1] + y, center[2] + z
        self.solid(mat, point, segments, rows)

    def finish(self, group, name, parent, location=(0, 0, 0)):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for mat in self.slots:
            mesh.materials.append(mat)
        for polygon, slot in zip(mesh.polygons, self.indices):
            polygon.material_index = slot
            polygon.use_smooth = True
        mesh.update()
        return object_in(group, name, mesh, parent, location)


def spline(knots, t):
    # The knots describe a meridian from the lower pole to the upper pole.
    x = min(1, max(0, t)) * (len(knots) - 1)
    i = min(int(x), len(knots) - 2)
    f = x - i
    a, b = knots[max(0, i - 1)], knots[i]
    c, d = knots[i + 1], knots[min(len(knots) - 1, i + 2)]
    result = []
    for p, q, r, s in zip(a, b, c, d):
        result.append(q + .5 * f * (r - p + f * (2*p - 5*q + 4*r - s + f * (3*(q-r) + s-p))))
    return result


def soft_form(surface, mat, knots, origin, side=1, segments=48):
    """Sweep oval cross sections, keeping the shoulder/hip pivot in local space."""
    def point(u, v, offset=0):
        z, x, y, width, depth = spline(knots, v)
        a = tau * u
        return (side * x - origin[0] + (width + offset) * cos(a),
                y - origin[1] + (depth + offset) * sin(a), z - origin[2])

    surface.solid(mat, point, segments, (len(knots) - 1) * 4)
    return point


def seam(surface, mat, point, v, width=.0015):
    surface.grid(mat, lambda u, t: point(u, v + (t - .5) * width, .001), 80, 1, True)


def oval_patch(surface, mat, point, u, v, width, height, offset=.002):
    def patch(a, b):
        r = 1 - b
        return point(u + width * cos(a * tau) * r, v + height * sin(a * tau) * r, offset)
    surface.solid(mat, lambda a, b: patch(a, b * 2 - 1) if b >= .5 else
                  point(u + width * cos(a * tau) * b * 2, v + height * sin(a * tau) * b * 2, -.006),
                  40, 14)


def build_arm(group, shoulder, side, suffix, small, white, grey, line):
    # Centreline controls run shoulder to wrist. Cross-sections rotate with
    # the forearm so the elbow stays round throughout an overhead lift.
    guides = [
        [(0, .026, 0), (.052, -.035, 0), (.126, -.131, 0), (.194, -.264, 0),
         (.249, -.403, 0), (.297, -.543, 0), (.332, -.669, 0), (.346, -.765, 0), (.348, -.813, 0)],
        [(0, .026, 0), (.057, -.029, 0), (.152, -.107, 0), (.252, -.21, 8),
         (.346, -.333, 20), (.436, -.432, 36), (.521, -.517, 43), (.578, -.582, 44), (.61, -.615, 44)],
        [(0, .026, 0), (.061, -.024, 0), (.156, -.095, 9), (.266, -.196, 20),
         (.37, -.272, 42), (.489, -.299, 70), (.601, -.3, 88), (.684, -.294, 94), (.73, -.29, 94)],
        [(0, .026, 0), (.063, -.021, 0), (.161, -.088, 11), (.283, -.166, 37),
         (.409, -.197, 75), (.535, -.15, 111), (.62, -.074, 131), (.682, -.003, 136), (.713, .03, 136)],
        [(0, .026, 0), (.064, -.014, 0), (.174, -.075, 18), (.305, -.105, 51),
         (.426, -.067, 101), (.511, .031, 139), (.541, .157, 169), (.541, .245, 180), (.539, .292, 181)],
    ]
    widths = (0, .088, .127, .149, .158, .169, .159, .116, 0)
    depths = (0, .102, .151, .176, .198, .208, .175, .121, 0)
    thickness = .81 if small else 1
    length = .961 if small else 1
    wrists = []
    for index, guide in enumerate(guides):
        # The hands travel forward past the shoulders on their way up.
        # This keeps the fingers in frame without zooming out mid-gesture.
        across = (1, .85, .78, .83, 1)[index]
        forward = (0, .19, .29, .20, 0)[index]
        rings = [(x * length * across, -.064 * i/8 - (index * .039 + forward) * (i/8)**2, z * length,
                  radians(angle), widths[i] * thickness, depths[i] * thickness)
                 for i, (x, z, angle) in enumerate(guide)]
        arm = Surface()

        def arm_at(u, v, offset=0):
            x, y, z, angle, width, depth = spline(rings, 1 - v)
            lateral = (width + offset) * cos(tau * u)
            return (x * side + lateral * cos(angle), y + (depth + offset) * sin(tau * u),
                    z + side * lateral * sin(angle))

        arm.solid(white, arm_at, 48, 48)
        seam(arm, line, arm_at, .54)
        oval_patch(arm, grey, arm_at, 0 if side == 1 else .5, .398, .085, .122)
        wrists.append(arm_at(0, 0))
        if index == 0:
            limb = arm.finish(group, "Arm" + suffix, shoulder)
            limb.shape_key_add(name="Rest")
        else:
            key = limb.shape_key_add(name="Lift" + str(index))
            for vertex, point in zip(key.data, arm.vertices):
                vertex.co = point
            key.value = 0
    wrist = object_in(group, "Wrist" + suffix, None, shoulder, wrists[0])
    wrist["lift_path"] = wrists
    # Baymax waves beside his cheek. Bend the elbow toward the viewer
    # before bringing the forearm up, keeping the inflated wrist round.
    if not small and suffix == "R":
        folded = [
            [(0,0,.026,0),(.06,-.02,-.034,6),(.124,-.05,-.126,10),(.19,-.114,-.24,19),
             (.246,-.195,-.358,43),(.293,-.342,-.445,68),(.332,-.483,-.51,72),
             (.35,-.6,-.545,76),(.35,-.663,-.56,76)],
            [(0,0,.026,0),(.058,-.024,-.03,7),(.131,-.065,-.12,15),(.191,-.12,-.234,28),
             (.244,-.242,-.335,73),(.268,-.392,-.312,116),(.28,-.535,-.224,135),
             (.29,-.62,-.132,146),(.29,-.656,-.081,146)],
            [(0,0,.026,0),(.057,-.026,-.03,7),(.122,-.066,-.13,15),(.18,-.144,-.258,35),
             (.223,-.294,-.332,99),(.24,-.443,-.216,148),(.238,-.508,-.038,168),
             (.233,-.537,.108,171),(.226,-.545,.173,175)],
        ]
        path = [wrists[0]]
        for index, curve in enumerate(folded):
            sections = [(x,y,z,radians(a),widths[i],depths[i]) for i,(x,y,z,a) in enumerate(curve)]
            def wave_at(u, v, offset=0):
                x,y,z,a,w,d = spline(sections, 1-v)
                normal = (d+offset)*sin(tau*u)
                return side*x + (w+offset)*cos(tau*u), y+normal*cos(a), z-normal*sin(a)
            raised = Surface()
            raised.solid(white, wave_at, 48, 48)
            seam(raised, line, wave_at, .54)
            oval_patch(raised, grey, wave_at, .5, .398, .085, .122)
            key = limb.shape_key_add(name="Greeting" + str(index+1))
            for vertex, point in zip(key.data, raised.vertices):
                vertex.co = point
            path.append(wave_at(0,0))
        wrist["greeting_path"] = path
    if not small and suffix == "L":
        # Keep the cheek on a rounded forearm when the chest turns down.
        path = [wrists[0]]
        for i, guide in enumerate([
            [(0,0,.026,0),(.08,-.025,-.055,6),(.18,-.082,-.146,16),
             (.284,-.158,-.231,34),(.395,-.285,-.285,71),(.503,-.42,-.275,90),
             (.57,-.531,-.222,111),(.592,-.62,-.173,120),(.605,-.65,-.14,124)],
            [(0,0,.026,0),(.066,-.039,-.054,14),(.162,-.128,-.126,45),
             (.269,-.246,-.155,71),(.345,-.326,-.084,139),(.315,-.382,.084,185),
             (.203,-.405,.225,220),(.084,-.424,.319,234),(.012,-.435,.358,240)],
        ]):
            rings = [(x,y,z,radians(a),widths[j],depths[j]*.86) for j,(x,y,z,a) in enumerate(guide)]
            folded = Surface()
            folded.solid(white, arm_at, 48, 48)
            seam(folded, line, arm_at, .54)
            oval_patch(folded, grey, arm_at, 0, .398, .085, .122)
            key = limb.shape_key_add(name="Pillow" + str(i+1))
            for vertex, point in zip(key.data, folded.vertices):
                vertex.co = point
            path.append(arm_at(0,0))
        wrist["pillow_path"] = path
    wrist.rotation_mode = "ZYX"
    wrist.scale = (thickness, thickness, thickness * .86)
    for closed in (False, True):
        hand = Surface()
        hand.ellipsoid(white, (0, 0, -.012), (.115, .081, .088))
        for finger in (-1, 0, 1):
            x = finger * .068
            tip = (.161 if closed else .195) - abs(finger) * .014
            curl = .055 if closed else .014
            knots = [(-tip, x*1.18, -curl, 0, 0),
                     (-tip+.013, x*1.17, -curl*.94, .026, .031),
                   (-tip+.039, x*1.13, -curl*.75, .036, .039),
                     (-.073, x, -.006, .038, .042),
                     (-.028, x*.9, 0, .026, .031), (-.016, x*.84, 0, 0, 0)]
            soft_form(hand, white, knots, (0, 0, 0), side, 20)
        thumb = .097 if closed else .154
        soft_form(hand, white, [(-.105, thumb, -.048, 0, 0), (-.09, thumb, -.047, .031, .035),
                                 (-.055, .122, -.035, .042, .041), (-.012, .092, -.019, .039, .038),
                                 (.012, .065, -.011, 0, 0)], (0, 0, 0), side, 20)
        if not closed:
            palm = hand.finish(group, "Palm" + suffix, wrist)
            palm.shape_key_add(name="Open")
        else:
            key = palm.shape_key_add(name="Curl")
            for vertex, point in zip(key.data, hand.vertices):
                vertex.co = point
            key.value = 0


def charging_dock(group, root):
    red = material("Charging case", "c5232e", .38, coat=.12)[0]
    trim = material("Rubber bed", "41383b", .6)[0]
    glow, shader = material("Charging indicator", "aeffbf", .28)
    shader.inputs["Emission Color"].default_value = (.12, 1, .34, 1)
    shader.inputs["Emission Strength"].default_value = 1.3
    dock = Surface()

    def pad(mat, center, radii):
        def rounded(n):
            return abs(n)**.38 * (-1 if n < 0 else 1)

        def surface(u, v):
            a, b = u*tau, pi*(v-.5)
            coords = (cos(a)*cos(b), sin(a)*cos(b), sin(b))
            return tuple(c+r*rounded(n) for c, r, n in zip(center, radii, coords))
        dock.solid(mat, surface, 48, 16)

    pad(red, (0, -.043, .069), (.62, .518, .069))
    pad(trim, (0, -.04, .124), (.557, .46, .035))
    for side in (-1, 1):
        pad(red, (side*.568, -.02, .14), (.049, .355, .066))
    pad(trim, (0, -.56, .073), (.107, .007, .034))
    base = dock.finish(group, "ChargingDock", root)
    base.scale = (.001,)*3
    led = Surface()
    led.ellipsoid(glow, (0, 0, 0), (.078, .008, .015))
    led.finish(group, "ChargeLight", base, (0, -.566, .073))
    return object_in(group, "Cushion", None, root)


def soft_robot(group, small):
    white = material("Soft vinyl", "fff9ef" if small else "fafbff", .49, coat=.065)[0]
    grey = material("Flexible side panel", "dfdcd8" if small else "dcdee4", .58)[0]
    line = material("Bonded seam", "c8c6c1" if small else "d3d2d8", .57)[0]
    black, shader = material("Carbon eyes", "080709", .36)
    shader.inputs["Specular IOR Level"].default_value = .13
    root = object_in(group, "Root", None)
    support = charging_dock(group, root) if small else root
    torso_origin = (0, 0, .76)
    torso = Surface()
    if small:
        profile = [
            (.235, 0, -.013, 0, 0), (.262, 0, -.019, .20, .177),
            (.338, 0, -.019, .354, .295), (.487, 0, -.012, .452, .375),
            (.657, 0, -.010, .472, .398), (.840, 0, 0, .437, .354),
            (1.04, 0, .014, .391, .311), (1.23, 0, .017, .340, .267),
            (1.364, 0, .014, .273, .211), (1.414, 0, 0, .169, .15), (1.428, 0, 0, 0, 0)]
        head_center = (.069, -.066, 1.627)
        head_radii = (.431, .303, .286)
        hip_z = .35
    else:
        profile = [
            (.335, 0, -.019, 0, 0), (.385, 0, -.027, .192, .212),
            (.49, 0, -.028, .341, .386), (.64, 0, -.043, .431, .508),
            (.853, 0, -.046, .473, .564), (1.035, 0, -.027, .449, .520),
            (1.24, 0, .005, .385, .414), (1.43, 0, .025, .344, .333),
            (1.559, 0, .023, .276, .255), (1.659, 0, .016, .163, .162),
            (1.694, 0, .005, 0, 0)]
        head_center = (.012, -.053, 1.783)
        head_radii = (.183, .178, .12)
        hip_z = .532
    body_at = soft_form(torso, white, profile, torso_origin, segments=80)
    seam(torso, line, body_at, .489 if small else .551)
    for u in (0, .5):
        oval_patch(torso, grey, body_at, u, .60, .048, .15)
    port_v = .657 if small else .734
    oval_patch(torso, line, body_at, .819, port_v, .024, .031)
    oval_patch(torso, white, body_at, .819, port_v, .021, .027, .0035)
    torso.grid(line, lambda u, v: body_at(.80 + .037 * u, port_v + .003 * sin(tau*u) + .0016*v, .005),
               16, 1)
    body = object_in(group, "Body", None, support, torso_origin)
    torso.finish(group, "Inflatable torso", body)

    head = object_in(group, "Head", None, body, Vector(head_center) - Vector(torso_origin))
    head.rotation_euler.y = radians(11 if small else 7)
    face = Surface()
    width, depth, height = head_radii

    def shape(u, v):
        a, b = tau * u, (v - .5) * pi
        radius = cos(b) * (1 + .13 * sin(b)**2)
        return width * radius * cos(a), depth * radius * sin(a), height * sin(b)

    face.solid(white, shape, 64, 32)
    eye_start = len(face.vertices)
    eye_x, eye_z = width * (.422 if small else .437), height * (.038 if small else .09)
    eye_y = -depth * sqrt(1 - (eye_x / width)**2 - (eye_z / height)**2)
    for side in (-1, 1):
        radius = width * (.14 if small else .12)
        normal = Vector((side * eye_x / width**2, eye_y / depth**2, eye_z / height**2)).normalized()
        across = Vector((-normal.y, normal.x, 0)).normalized()
        axes = (across, normal.cross(across), normal)
        face.ellipsoid(black, (side * eye_x, eye_y, eye_z), (radius, radius, .012 if small else .006),
                       axes=axes)

    def connector(u, v):
        x = eye_x * (2*u - 1)
        z = eye_z + width * (.018 if small else .029) * (v - .5)
        r = (1 - (z / height)**2) * (1 + .13 * (z / height)**2)**2
        return x, -depth * sqrt(r - (x/width)**2) - .0015, z

    eye_end = len(face.vertices)
    face.grid(black, connector, 32, 1)
    face_mesh = face.finish(group, "Face", head)
    face_mesh.shape_key_add(name="Rest")
    blink = face_mesh.shape_key_add(name="Blink")
    # Collapse just the two dark lenses into the curved line at eyelid height.
    for vertex in list(blink.data)[eye_start:eye_end]:
        old_z = vertex.co.z
        vertex.co.z = eye_z + .104 * (old_z - eye_z)
        vertex.co.y += depth * .42 * (vertex.co.z**2 - old_z**2) / height**2
    blink.value = 0
    for side, suffix in ((1, "L"), (-1, "R")):
        shoulder = (.277 * side, .022, 1.292 if small else 1.48)
        pivot = object_in(group, "Shoulder" + suffix, None, body, Vector(shoulder) - Vector(torso_origin))
        build_arm(group, pivot, side, suffix, small, white, grey, line)

        leg = Surface()
        x = .19 if small else .187
        origin = (side*x, 0, hip_z)
        knots = [(0, x, -.032, 0, 0), (.012, x, -.032, .093, .119),
                 (.05, x, -.027, .152, .17), (hip_z*.34, x, -.007, .178, .19),
                 (hip_z*.73, x, .008, .19, .195), (hip_z*1.04, x, .016, .173, .162),
                 (hip_z*1.19, x, .01, .109, .11), (hip_z*1.24, x, 0, 0, 0)]
        leg_at = soft_form(leg, white, knots, origin, side)
        seam(leg, grey, leg_at, .307, .005)
        oval_patch(leg, grey, leg_at, 0 if side == 1 else .5, .533, .105, .151)
        pivot = object_in(group, "Hip" + suffix, None, support, origin)
        leg.finish(group, "Foot" + suffix, pivot)


def build(key, animate, views):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = NAMES[key]
    group = bpy.data.collections.new(scene.name)
    studio = bpy.data.collections.new("Review lighting")
    scene.collection.children.link(group)
    scene.collection.children.link(studio)
    if key == "bb-8":
        from bb8_shell import build_droid
        build_droid(group, Surface, object_in, material)
    else:
        soft_robot(group, key == "small-hero")
    setup_studio(scene, studio)
    scene.view_settings.exposure = .37
    scene.camera.data.ortho_scale = 2.23
    scene.render.resolution_x = scene.render.resolution_y = 400
    scene.cycles.samples = 16
    folder = ROOT / "models" / key
    source = folder / "authoring"
    source.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = "//" + key + ".png"
    if animate:
        from robot_motion import make_clips
        make_clips(scene, group, key, folder / (key + ".glb"))
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(source / (scene.name + ".blend")))
    if views:
        path = ROOT / "build" / "robots" / key
        path.mkdir(parents=True, exist_ok=True)
        for name, position in [("front", (0, -7, 1.06)), ("angle", (3.7, -6, 2.05)),
                               ("right", (7, 0, 1.07)), ("rear", (0, 7, 1.06)),
                               ("left", (-7, 0, 1.07)), ("top", (0, -.01, 7))]:
            scene.camera.location = position
            scene.camera.rotation_euler = (Vector((0, 0, .98)) - scene.camera.location).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = str(path / (name + ".png"))
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if not bpy.app.background:
        raise RuntimeError("Use a clean background session")
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for key in [name for name in args if name in NAMES] or NAMES:
        build(key, "--animate" in args, "--views" in args)
