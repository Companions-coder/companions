"""Model, rig, and export the Spider-Man desktop cast with Blender 4.5."""

import argparse
import json
from math import cos, pi, sin, sqrt, tau
from pathlib import Path

import bpy
from mathutils import Vector

from spider_motion import ARM_REST, BROWSER_PIVOT, FPS, LAPTOP_HINGE, LEG_REST, PROP_SCALE, SPINE, build_actions, clips

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models" / "spider-man"

CAST = {
    "classic": {
        "name": "Classic", "body": "234C8E", "suit": "D82C46", "trim": "B51F35",
        "line": "29172C", "eye_rim": "21182C", "eye": "F1F5FD", "badge": "231522",
    },
    "miles": {
        "name": "Miles Morales", "body": "171821", "suit": "272935", "trim": "EF3554",
        "line": "7E233B", "eye_rim": "EF3554", "eye": "F3F4F9", "badge": "EF3554",
    },
    "gwen": {
        "name": "Spider-Gwen", "body": "28273A", "suit": "F0EBF3", "trim": "6FDCD3",
        "line": "AA3673", "eye_rim": "CB3F87", "eye": "FFF9FE", "badge": "28273A",
    },
    "noir": {
        "name": "Noir", "body": "1D2028", "suit": "30343E", "trim": "4D5260",
        "line": "181A23", "eye_rim": "626C80", "eye": "D2E3EB", "badge": "919AAB",
    },
    "2099": {
        "name": "2099", "body": "191F55", "suit": "24367B", "trim": "E53255",
        "line": "7F1945", "eye_rim": "F14260", "eye": "F9CEDB", "badge": "EE3758",
    },
}

TORSO = [
    (0.59, 0.086, 0.074), (0.64, 0.144, 0.099), (0.72, 0.154, 0.106),
    (0.81, 0.159, 0.103), (0.9, 0.181, 0.111), (0.985, 0.206, 0.123),
    (1.045, 0.202, 0.109), (1.083, 0.170, 0.089), (1.125, 0.085, 0.068),
    (1.15, 0.062, 0.054),
]
HEAD = (0.0, -0.012, 1.366)
HEAD_SIZE = (0.229, 0.201, 0.267)
BONES = [
    ("Root", (0, 0, 0), None),
    ("Pelvis", (0, 0, 0.64), "Root"),
    ("Spine", SPINE, "Pelvis"),
    ("Head", (0, 0, 1.12), "Spine"),
    ("Laptop", LAPTOP_HINGE, None),
    ("LaptopLid", LAPTOP_HINGE, "Laptop"),
    ("Browser", BROWSER_PIVOT, None),
    ("Notes", (0, -0.294, 0.465), None),
    ("Web", (0, 0, 1.53), None),
    ("Hammock", (0, 0, 0.16), None),
]
for side, sign in (("L", -1), ("R", 1)):
    shoulder, elbow, wrist = [(sign * x, y, z) for x, y, z in ARM_REST]
    hip, knee, ankle = [(sign * x, y, z) for x, y, z in LEG_REST]
    BONES.extend(
        [
            (f"UpperArm.{side}", shoulder, "Spine"),
            (f"Forearm.{side}", elbow, f"UpperArm.{side}"),
            (f"Hand.{side}", wrist, f"Forearm.{side}"),
            (f"Thigh.{side}", hip, "Pelvis"),
            (f"Shin.{side}", knee, f"Thigh.{side}"),
            (f"Foot.{side}", ankle, f"Shin.{side}"),
        ]
    )
JOINTS = {name: Vector(point) for name, point, parent in BONES}
PROP_PARENTS = {
    "Laptop": "Laptop", "LaptopLid": "Laptop", "Browser": "Browser",
    "Notes": "Notes", "Web": "Web", "Hammock": "Hammock",
}


def srgb_channel(byte):
    value = byte / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def material(name, hex_color, roughness=0.4, metal=0.0):
    color = tuple(srgb_channel(int(hex_color[index:index + 2], 16)) for index in (0, 2, 4)) + (1.0,)
    result = bpy.data.materials.new(name)
    result.diffuse_color = color
    result.use_nodes = True
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metal
    return result


def mesh(name, vertices, faces, finish, bone=None, skin=None, smooth=True):
    if bone in PROP_PARENTS:
        pivot = JOINTS[PROP_PARENTS[bone]]
        vertices = [pivot + (Vector(point) - pivot) / PROP_SCALE for point in vertices]
    geometry = bpy.data.meshes.new(name)
    geometry.from_pydata(vertices, [], faces)
    geometry.update()
    obj = bpy.data.objects.new(name, geometry)
    bpy.context.collection.objects.link(obj)
    geometry.materials.append(finish)
    for face in geometry.polygons:
        face.use_smooth = smooth
    if bone:
        obj.vertex_groups.new(name=bone).add(list(range(len(vertices))), 1, "REPLACE")
    if skin:
        groups = {joint: obj.vertex_groups.new(name=joint) for joint in skin}
        for index, point in enumerate(vertices):
            for joint, weight in ((joint, fn(point)) for joint, fn in skin.items()):
                if weight > 0:
                    groups[joint].add([index], weight, "REPLACE")
    return obj


def ring_faces(count, width, capped=True):
    faces = [
        (base + index, base + (index + 1) % width, base + width + (index + 1) % width, base + width + index)
        for base in range(0, (count - 1) * width, width) for index in range(width)
    ]
    if capped:
        faces.extend([tuple(reversed(range(width))), tuple(range((count - 1) * width, count * width))])
    return faces


def lathe(name, profile, finish, bone=None, skin=None, x=0, y=0, count=48):
    points = [(x + rx * cos(i * tau / count), y + ry * sin(i * tau / count), z)
              for z, rx, ry in profile for i in range(count)]
    return mesh(name, points, ring_faces(len(profile), count), finish, bone, skin)


def ellipsoid(name, center, size, finish, bone, taper=0, rings=23, sides=36):
    x, y, z = center
    sx, sy, sz = size
    profile = []
    for index in range(rings + 1):
        t = -cos(index * pi / rings)
        fullness = sqrt(max(0.0000001, 1 - t * t))
        profile.append((z + sz * t, sx * fullness * (1 + taper * t), sy * fullness))
    return lathe(name, profile, finish, bone=bone, x=x, y=y, count=sides)


def tube(name, points, radii, finish, bone, sides=10, capped=True):
    points = [Vector(point) for point in points]
    vertices = []
    for index, point in enumerate(points):
        span = points[min(index + 1, len(points) - 1)] - points[max(index - 1, 0)]
        tangent = span.normalized()
        across = tangent.cross(Vector((0, 1, 0)))
        if across.length < 0.01:
            across = tangent.cross(Vector((0, 0, 1)))
        across.normalize()
        up = tangent.cross(across)
        radius = radii[index] if isinstance(radii, (list, tuple)) else radii
        rx, ry = radius if isinstance(radius, (list, tuple)) else (radius, radius)
        for ring in range(sides):
            angle = ring * tau / sides
            vertices.append(point + across * (rx * cos(angle)) + up * (ry * sin(angle)))
    return mesh(name, vertices, ring_faces(len(points), sides, capped), finish, bone)


def segment(name, a, b, profile, finish, bone, sides=24):
    a, b = Vector(a), Vector(b)
    points = [a.lerp(b, t) for t, radius in profile]
    return tube(name, points, [radius for t, radius in profile], finish, bone, sides)


def block(name, center, size, bevel, finish, bone, tilt=0):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mod = obj.modifiers.new("Rounded corners", "BEVEL")
    mod.width = bevel
    mod.segments = 3
    bpy.ops.object.modifier_apply(modifier=mod.name)
    sine, cosine = sin(tilt), cos(tilt)
    for vert in obj.data.vertices:
        x, y, z = vert.co
        vert.co = Vector((x, y * cosine - z * sine, y * sine + z * cosine)) + Vector(center)
        if bone in PROP_PARENTS:
            pivot = JOINTS[PROP_PARENTS[bone]]
            vert.co = pivot + (vert.co - pivot) / PROP_SCALE
    obj.data.materials.append(finish)
    obj.vertex_groups.new(name=bone).add(list(range(len(obj.data.vertices))), 1, "REPLACE")
    return obj


def sample_line(points, subdivisions=5, closed=False):
    """Interpolate the small hand-drawn suit outlines without hard corners."""
    size = len(points)
    spans = size if closed else size - 1
    out = []
    def get(index):
        return Vector(points[index % size if closed else max(0, min(size - 1, index))])
    for index in range(spans):
        a, b, c, d = (get(index + offset) for offset in (-1, 0, 1, 2))
        for step in range(subdivisions):
            t = step / subdivisions
            out.append(0.5 * (2 * b + (-a + c) * t
                              + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (-a + 3 * b - 3 * c + d) * t * t * t))
    if not closed:
        out.append(Vector(points[-1]))
    return out


def head_surface(x, z, layer=0):
    sx, sy, sz = HEAD_SIZE
    t = (z - HEAD[2]) / sz
    radius_x = sx * (1 + 0.055 * t)
    depth = sy * sqrt(max(0.01, 1 - t * t - (x / radius_x) ** 2))
    return (x, HEAD[1] - depth - layer, z)


def torso_profile(z):
    for index, (left, right) in enumerate(zip(TORSO, TORSO[1:])):
        if z <= right[0]:
            previous = TORSO[max(0, index - 1)]
            following = TORSO[min(len(TORSO) - 1, index + 2)]
            length = right[0] - left[0]
            t = max(0, (z - left[0]) / length)
            t2, t3 = t * t, t * t * t
            radii = []
            for axis in (1, 2):
                incoming = length * (right[axis] - previous[axis]) / (right[0] - previous[0])
                outgoing = length * (following[axis] - left[axis]) / (following[0] - left[0])
                radii.append((2 * t3 - 3 * t2 + 1) * left[axis] + (t3 - 2 * t2 + t) * incoming
                             + (-2 * t3 + 3 * t2) * right[axis] + (t3 - t2) * outgoing)
            return tuple(radii)
    return TORSO[-1][1:]


def torso_surface(x, z, layer=0):
    width, depth = torso_profile(z)
    return (x, -depth * sqrt(max(0.007, 1 - (x / width) ** 2)) - layer, z)


def decal(name, outline, surface, elevation, finish, bone, soften=True, back=False, rings=4):
    outline = sample_line(outline, 4, closed=True) if soften else [Vector(point) for point in outline]
    if sum((a.x * b.y - b.x * a.y) for a, b in zip(outline, outline[1:] + outline[:1])) < 0:
        outline.reverse()
    x = sum(point.x for point in outline) / len(outline)
    z = sum(point.y for point in outline) / len(outline)
    center = Vector((x, z))
    vertices = [surface(x, z, elevation + 0.0013)]
    for ring in range(1, rings + 1):
        weight = ring / rings
        for point in outline:
            p = center.lerp(point, weight)
            vertices.append(surface(p.x, p.y, elevation + 0.0013 * (1 - weight)))
    n = len(outline)
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    faces += [tuple(index + 1 for index in reversed(face)) for face in ring_faces(rings, n, capped=False)]
    if back:
        faces = [tuple(reversed(face)) for face in faces]
    return mesh(name, vertices, faces, finish, bone)


def trace(name, points, surface, lift, width, finish, bone, soften=True):
    points = sample_line(points, 4) if soften else points
    sampled = [surface(x, z, lift) for x, z in points]
    return tube(name, sampled, width, finish, bone, sides=7)


def emblem(finish, variant, back=False):
    tall = 1.27 if variant == "2099" or back else 1
    width = 1.38 if variant == "2099" or back else 1
    root = .945 if back else .963
    scale = lambda points, sign=1: [(x * width * sign, root + z * tall) for x, z in points]
    def badge_surface(x, z, layer):
        x, y, z = torso_surface(x, z, layer + (0.003 if variant == "classic" else 0))
        return (x, -y if back else y, z)
    shape = [(0, 0.045), (0.012, 0.023), (0.011, 0.009), (0.024, -0.014),
             (0.015, -0.042), (0, -0.056), (-0.015, -0.042), (-0.024, -0.014),
             (-0.011, 0.009), (-0.012, 0.023)]
    decal("Raised spider badge", scale(shape), badge_surface, 0.008, finish, "Spine",
          soften=variant != "2099", back=back)
    paths = [
        [(0.009, 0.01), (0.037, 0.029), (0.043, 0.062), (0.069, 0.074)],
        [(0.014, 0.001), (0.052, 0.009), (0.066, 0.039), (0.095, 0.051)],
        [(0.017, -0.012), (0.061, -0.014), (0.078, -0.033), (0.082, -0.057)],
        [(0.016, -0.026), (0.045, -0.044), (0.053, -0.071), (0.044, -0.091)],
    ]
    for side in (-1, 1):
        for path in paths:
            trace("Spider emblem leg", scale(path, side), badge_surface, 0.008, 0.0035 * width,
                  finish, "Spine", soften=variant != "2099")


def make_head_web(finish, narrow=False):
    spokes = 12
    for index in range(spokes):
        angle = (index + 0.5) * tau / spokes
        points = [(HEAD_SIZE[0] * cos(angle) * r, HEAD[2] - 0.018 + HEAD_SIZE[2] * sin(angle) * r)
                  for r in (0.085, 0.22, 0.38, 0.54, 0.70, 0.84, 0.94)]
        trace("Mask web radial", points, head_surface, 0.0014, 0.00125 if narrow else 0.0017, finish, "Head")
    for level in (0.17, 0.34, 0.52, 0.7, 0.86):
        points = []
        for index in range(spokes * 9 + 1):
            angle = (index / 9 + 0.5) * tau / spokes
            radius = level * (1 - 0.07 * sin(index * pi / 9) ** 2)
            points.append((HEAD_SIZE[0] * cos(angle) * radius, HEAD[2] - 0.018 + HEAD_SIZE[2] * sin(angle) * radius))
        trace("Mask web ring", points, head_surface, 0.0014, 0.00125 if narrow else 0.0017, finish, "Head", soften=False)


def make_eyes(variant, palette):
    wide = [(0.022, 0.004), (0.061, 0.020), (0.129, 0.061), (0.187, 0.098),
            (0.195, 0.061), (0.179, 0.007), (0.143, -0.049), (0.092, -0.079),
            (0.044, -0.066), (0.023, -0.034)]
    if variant == "noir":
        wide = [(0.103 + 0.052 * cos(tau * n / 20), 0.013 + 0.046 * sin(tau * n / 20)) for n in range(20)]
    elif variant == "2099":
        wide = [(0.032, -0.05), (0.073, 0.04), (0.132, 0.056), (0.194, 0.125),
                (0.178, 0.034), (0.157, -0.011), (0.107, -0.050), (0.067, -0.072)]
    for side in (-1, 1):
        outline = [(side * x, HEAD[2] + z + (0.015 if variant == "gwen" else 0)) for x, z in wide]
        middle = Vector((side * 0.105, HEAD[2] + (0.021 if variant == "noir" else 0.004)))
        rim = [tuple(Vector(point)) for point in outline]
        lip = [tuple(middle.lerp(Vector(point), 0.75 if variant != "2099" else 0.54)) for point in outline]
        decal("Sculpted lens surround", rim, head_surface, 0.006, palette["eye_rim"], "Head", soften=variant != "2099")
        decal("Inset eye lens", lip, head_surface, 0.011, palette["eye"], "Head", soften=variant != "2099")


def gwen_hood(palette):
    center = Vector((0, 0.034, 1.369))
    width, depth, height = 0.265, 0.250, 0.308
    rim_angle, ring_count, slices = 1.11, 19, 64
    def point(theta, angle, offset):
        apex = 0.025 * max(0, sin(angle)) ** 8 * sin(theta)
        return center + Vector(((width + offset) * sin(theta) * cos(angle),
                                -(depth + offset) * cos(theta) + 0.05 * max(0, -sin(angle)),
                                (height + offset) * sin(theta) * sin(angle) + apex))
    for name, finish, offset in (("Outer hood", palette["suit"], 0), ("Hood lining", palette["pink"], -0.009)):
        points = [point(rim_angle + (pi - 0.001 - rim_angle) * n / ring_count, tau * i / slices, offset)
                  for n in range(ring_count + 1) for i in range(slices)]
        faces = ring_faces(ring_count + 1, slices, capped=False)
        if offset < 0:
            faces = [tuple(reversed(face)) for face in faces]
        mesh(name, points, faces, finish, "Head")
    trim = [point(rim_angle, tau * i / 64, -0.003) for i in range(65)]
    tube("Piped pink hood rim", trim, 0.0069, palette["pink"], "Head", sides=9)
    for sign in (-1, 1):
        for n in range(3):
            angle = (0.25 + n * 0.18) * sign + (pi if sign == -1 else 0)
            lines = [point(rim_angle + t, angle - t * 0.6, -0.0095) for t in (0, 0.035, 0.075, 0.12)]
            tube("Hood lining web stitch", lines, 0.0016, palette["trim"], "Head", sides=6)


def noir_costume(palette):
    lathe("Fedora brim", [(1.535, .159, .150), (1.533, .249, .221), (1.541, .288, .242),
                          (1.550, .292, .243), (1.555, .276, .230), (1.566, .160, .149)],
          palette["trim"], "Head", y=0.015)
    lathe("Fedora crown", [(1.546, .185, .152), (1.580, .176, .151), (1.654, .163, .137),
                           (1.684, .146, .125), (1.694, .110, .102), (1.687, .056, .078)],
          palette["body"], "Head", y=0.019)
    lathe("Fedora band", [(1.553, .188, .158), (1.571, .183, .155), (1.580, .178, .152)],
          palette["line"], "Head", y=0.019)
    for side, sign in (("L", -1), ("R", 1)):
        lapel = [(sign * x, z) for x, z in ((0.046, 1.105), (0.152, 1.055), (0.124, 0.984), (0.146, 0.967), (0.039, 0.812), (0.074, 0.957))]
        decal("Coat lapel", lapel, torso_surface, 0.011, palette["trim"], "Spine", soften=False)
        trace("Lapel piping", lapel[:4], torso_surface, 0.014, 0.0037, palette["suit"], "Spine", soften=False)
        rows = [
            [(sign * 0.045, -0.104, .694), (sign * .139, -.073, .686), (sign * .157, .055, .686), (sign * .104, .114, .686)],
            [(sign * 0.048, -0.115, .53), (sign * .161, -.072, .57), (sign * .173, .065, .56), (sign * .111, .12, .55)],
            [(sign * 0.063, -0.107, .40), (sign * .18, -.066, .417), (sign * .181, .072, .444), (sign * .096, .127, .46)],
        ]
        vertices = [point for row in rows for point in row]
        faces = [(n, n + 4, n + 5, n + 1) for n in (0, 1, 2, 4, 5, 6)]
        blend = lambda point: min(1, max(0, (0.69 - point[2]) / .19))
        mesh("Tailored coat skirt", vertices, faces, palette["suit"],
             skin={"Pelvis": lambda point: 1 - blend(point), f"Thigh.{side}": blend})
        tube("Sewn coat edge", [row[0] for row in rows], .0034, palette["trim"], f"Thigh.{side}", sides=7)
        for z in (.72, .78, .845):
            x, y, z = torso_surface(sign * .062, z, .008)
            ellipsoid("Coat button", (x, y, z), (.009, .004, .009), palette["trim"], "Spine", rings=8, sides=12)
    lathe("Utility belt", [(.674, .151, .106), (.686, .155, .110), (.705, .157, .111), (.714, .154, .108)],
          palette["line"], "Pelvis")
    block("Metal belt buckle", (0, -.115, .694), (.048, .014, .027), .005, palette["eye_rim"], "Pelvis")
    trace("Tailored mask stitch", [(0, 1.169), (0, 1.25), (0, 1.37), (0, 1.52), (0, 1.603)],
          head_surface, .002, .002, palette["trim"], "Head")


def costume(variant, palette):
    def weight(point):
        return max(0, min(1, (point[2] - 0.669) / 0.19))
    levels = {round(0.59 + index * (1.15 - 0.59) / 47, 6) for index in range(48)}
    levels.update(z for z, _, _ in TORSO)
    body_profile = [(z, *torso_profile(z)) for z in sorted(levels)]
    lathe("Skinned suit", body_profile, palette["body"] if variant in ("classic", "gwen") else palette["suit"],
          skin={"Spine": weight, "Pelvis": lambda point: 1 - weight(point)})
    ellipsoid("Neck", (0, 0, 1.139), (.081, .081, .089), palette["suit"], "Spine")
    ellipsoid("Mask", HEAD, HEAD_SIZE, palette["suit"] if variant != "noir" else palette["body"], "Head", taper=0.055)
    if variant in ("classic", "gwen"):
        top = [(0, 1.129), (.058, 1.115), (.148, 1.07), (.191, 1.029), (.155, .981),
               (.113, .957), (.102, .802), (.100, .749), (0, .725), (-.100, .749),
               (-.102, .802), (-.113, .957), (-.155, .981), (-.191, 1.029), (-.148, 1.07), (-.058, 1.115)]
        if variant == "gwen":
            top[6:11] = [(.105, .884), (.07, .865), (0, .849), (-.07, .865), (-.105, .884)]
        decal("Tailored suit panel", top, torso_surface, .006 if variant == "gwen" else .003,
              palette["suit"], "Spine", rings=10)
    if variant == "classic":
        make_head_web(palette["line"])
        for sign in (-1, 1):
            for spread in (0.033, 0.072, 0.11):
                trace("Suit web radial", [(sign * spread * t, z) for t, z in ((.55, .767), (.72, .84), (.91, .926),
                                                                             (1.08, 1.008), (.60, 1.096))],
                      torso_surface, .006, .0015, palette["line"], "Spine")
        for z, width in ((.804, .087), (.867, .096), (.931, .107), (.99, .143), (1.05, .137)):
            trace("Suit web stitch", [(-width, z), (-width * .62, z - .008), (0, z + .002),
                                      (width * .62, z - .008), (width, z)], torso_surface, .006, .0014,
                  palette["line"], "Spine")
    if variant == "miles":
        make_head_web(palette["line"], narrow=True)
        for sign in (-1, 1):
            shoulder = [(sign * x, z) for x, z in ((.042, 1.105), (.139, 1.079), (.196, 1.04), (.153, 1.015), (.099, 1.026))]
            decal("Crimson shoulder slash", shoulder, torso_surface, .004, palette["trim"], "Spine", soften=False)
    if variant == "gwen":
        gwen_hood(palette)
    if variant == "noir":
        noir_costume(palette)
    make_eyes(variant, palette)
    if variant != "noir":
        emblem(palette["badge"], variant)
        emblem(palette["suit" if variant in ("classic", "gwen") else "badge"], variant, back=True)


def limbs(variant, palette):
    suit, body, trim = (palette[key] for key in ("suit", "body", "trim"))
    svelte = 0.87 if variant == "gwen" else 1
    for side, sign in (("L", -1), ("R", 1)):
        names = [f"{part}.{side}" for part in ("UpperArm", "Forearm", "Hand", "Thigh", "Shin", "Foot")]
        shoulder, elbow, wrist, hip, knee, ankle = (JOINTS[name] for name in names)
        upper_finish = suit if variant in ("noir", "gwen", "2099") else body
        lower_finish = suit if variant in ("classic", "noir", "gwen") else body
        profile = lambda values: [(t, (rx * svelte, ry * svelte)) for t, rx, ry in values]
        segment("Sculpted shoulder and sleeve", shoulder, elbow,
                profile([(-.33, .013, .019), (-.18, .057, .066), (.04, .082, .083), (.22, .086, .074),
                         (.5, .069, .062), (.86, .056, .054), (1.10, .051, .049), (1.19, .021, .024)]),
                upper_finish, names[0])
        if variant == "classic":
            segment("Red shoulder panel", shoulder, elbow,
                    profile([(-.32, .017, .024), (-.18, .059, .068), (.04, .084, .085),
                             (.22, .088, .076), (.37, .078, .070), (.44, .074, .066)]), suit, names[0])
        elif variant == "miles":
            segment("Upper sleeve stripe", shoulder + Vector((sign * .066, -.028, 0)),
                    shoulder.lerp(elbow, .57) + Vector((sign * .064, -.031, 0)),
                    [(0, .008), (.26, .012), (.7, .012), (1, .003)], trim, names[0], sides=12)
        segment("Forearm sleeve", elbow, wrist,
                profile([(-.18, .033, .035), (-.08, .053, .047), (.16, .061, .058), (.40, .055, .052),
                         (.75, .044, .042), (1.03, .038, .038), (1.09, .027, .03)]),
                lower_finish, names[1])
        band_finish = trim if variant in ("miles", "gwen", "2099") else palette["line"]
        length = (wrist - elbow).normalized()
        segment("Wrist cuff", wrist - length * .028, wrist - length * .007,
                profile([(0, .040, .039), (.20, .046, .043), (.76, .044, .042), (1, .038, .036)]), band_finish, names[1])
        hand = wrist + length * .033
        ellipsoid("Glove", hand, (.046 * svelte, .041 * svelte, .049), suit if variant == "classic" else upper_finish, names[2])
        ellipsoid("Glove thumb", hand + Vector((-sign * .033, -.014, .003)), (.019, .024, .027),
                  suit if variant == "classic" else upper_finish, names[2], rings=14, sides=20)
        ellipsoid("Suit knuckle", hand + length * .03, (.039 * svelte, .035 * svelte, .023),
                  suit if variant == "classic" else upper_finish, names[2], rings=14, sides=20)
        if variant == "2099":
            for index in range(3):
                point = elbow.lerp(wrist, .30 + .19 * index)
                base = point + Vector((sign * .045, 0.002, 0))
                tip = point + Vector((sign * (.088 - index * .004), .013, .05))
                segment("2099 wrist fin", base, tip, [(0, (.023, .012)), (.30, (.017, .011)),
                                                       (.75, (.009, .008)), (1, (.001, .001))],
                        trim, names[1], sides=5)
        segment("Thigh", hip, knee,
                profile([(-.12, .075, .082), (0, .087, .088), (.24, .091, .09), (.54, .083, .083),
                         (.85, .065, .063), (1.07, .060, .057), (1.14, .036, .035)]), body, names[3])
        boot = suit if variant == "classic" else body
        segment("Calf and boot shaft", knee, ankle,
                profile([(-.16, .032, .029), (-.07, .056, .053), (.09, .065, .064), (.32, .066, .064),
                         (.53, .062, .060), (.70, .051, .051), (.92, .044, .044), (1.1, .033, .035)]),
                boot, names[4])
        if variant == "classic":
            ellipsoid("Knee connector", (knee.x, knee.y, knee.z + .045), (.061, .057, .063), body, names[3])
            for fraction in (.30, .54, .74):
                start = knee.lerp(ankle, fraction)
                points = [(start.x + .054 * cos(pi + index * pi / 12),
                           start.y + .058 * sin(pi + index * pi / 12), start.z)
                          for index in range(13)]
                tube("Boot web detail", points, .0015, palette["line"], names[4], sides=6)
        shoe_width = (.076 if variant == "miles" else .066) * svelte
        shoe = trim if variant == "gwen" else boot
        sole = trim if variant in ("miles", "gwen", "2099") else palette["line"]
        ellipsoid("Boot upper", (ankle.x, -.051, .078), (shoe_width, .116, .059), shoe, names[5])
        ellipsoid("Sculpted sole", (ankle.x, -.055, .039), (shoe_width + .003, .117, .021), sole, names[5])
        if variant == "miles":
            for z, extent in ((.100, .036), (.088, .042), (.075, .047)):
                trace("Sneaker lace", [(-extent, z), (0, z + .003), (extent, z)],
                      lambda x, z, lift: (ankle.x + x, -.132 - lift, z), .003, .0028, palette["eye"], names[5])
        if variant == "gwen":
            ellipsoid("Ballet toe panel", (ankle.x, -.113, .069), (.052, .058, .033), suit, names[5], rings=14, sides=24)


def props():
    ink = material("Prop • midnight", "24283E", .35, .13)
    shell = material("Prop • orchid", "6657AE", .34, .16)
    glass = material("Prop • cool glass", "4F9DB9", .27, .06)
    mint = material("Prop • mint", "86E9C4", .35)
    paper = material("Prop • ivory", "F4E3C7", .61)
    amber = material("Prop • amber", "F1A852", .47)
    fiber = material("Prop • web silk", "C9E8F0", .33)
    block("Laptop base", (0, -.297, .468), (.384, .232, .033), .013, shell, "Laptop")
    block("Laptop keyboard", (0, -.305, .486), (.319, .139, .012), .005, ink, "Laptop")
    for row in range(4):
        for column in range(8):
            block("Laptop key", ((column - 3.5) * .037, -.353 + row * .030, .494),
                  (.030, .022, .006), .0017, mint if row == 3 and column == 6 else glass, "Laptop")
    block("Laptop trackpad", (0, -.213, .487), (.095, .028, .006), .003, glass, "Laptop")
    block("Laptop lid", (0, -.433, .607), (.378, .024, .253), .015, shell, "LaptopLid", tilt=.22)
    block("Laptop screen", (0, -.420, .606), (.334, .007, .209), .008, ink, "LaptopLid", tilt=.22)
    for number, size in enumerate((.134, .184, .103, .201, .158)):
        block("Screen code line", (-.134 + size / 2, -.405 - number * .0045, .660 - number * .021),
              (size, .006, .007), .002, mint if number in (0, 3) else glass, "LaptopLid", tilt=.22)
    block("Laptop lid mark", (0, -.449, .616), (.073, .009, .019), .005, mint, "LaptopLid", tilt=.22)
    block("Browser window", (0, -.332, .555), (.355, .032, .229), .014, ink, "Browser", tilt=.13)
    block("Browser page", (0, -.351, .543), (.316, .015, .163), .008, glass, "Browser", tilt=.13)
    for pos, finish in ((-.117, mint), (-.092, amber), (-.067, paper)):
        ellipsoid("Browser window button", (pos, -.356, .645), (.007, .003, .007),
                  finish, "Browser", rings=7, sides=10)
    for number, size in enumerate((.227, .181, .193, .111)):
        block("Browser result row", (-.125 + size / 2, -.363, .592 - number * .029),
              (size, .007, .007), .0014, paper, "Browser", tilt=.13)
    for index in range(3):
        block("Notes stack binding", (.012 * index, -.302 + .012 * index, .431 + .019 * index),
              (.297, .194, .017), .006, amber if index == 1 else shell, "Notes")
        block("Notes pages", (.012 * index, -.308 + .012 * index, .442 + .019 * index),
              (.282, .179, .011), .004, paper, "Notes")
    for column in range(4):
        block("Handwritten note line", (.015, -.335 + .022 * column, .486), (.155, .006, .003),
              .001, shell, "Notes")
    tube("Notebook center crease", [(0.025, -.369, .486), (0.025, -.298, .49),
                                      (0.025, -.226, .486)], .002, amber, "Notes", sides=7)
    points = [(0.053, .005, 1.465), (.045, .005, 1.55), (.008, .005, 1.69),
              (-.007, .005, 1.83), (0, .005, 2.07)]
    tube("Hanging web strand", sample_line(points, 6), .0036, fiber, "Web", sides=10)
    def hammock_point(x, strand):
        sag = 1 - x * x
        return (x * .82 + .07, strand * .18 * sag + .02, .227 - .071 * sag + abs(strand) * .018)
    for strand in (-1, -.66, -.33, 0, .33, .66, 1):
        cord = [hammock_point(index / 15 - 1, strand) for index in range(31)]
        tube("Silk hammock cord", cord, .0034 if abs(strand) == 1 else .0018, fiber, "Hammock", sides=7)
    for index in range(-8, 9):
        cord = [hammock_point(index / 10, strand) for strand in (-1, -.66, -.33, 0, .33, .66, 1)]
        tube("Silk hammock cross-weave", cord, .0016, fiber, "Hammock", sides=7)


def armature(label, bones=None):
    data = bpy.data.armatures.new("Shared humanoid skeleton")
    rig = bpy.data.objects.new(label, data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, location, parent in bones or BONES:
        bone = data.edit_bones.new(name)
        bone.head = location
        bone.tail = Vector(location) + Vector((0, .08, 0))
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def build_character(variant):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for data in (bpy.data.actions, bpy.data.meshes, bpy.data.armatures, bpy.data.materials):
        for item in list(data):
            if not item.users:
                data.remove(item)
    definition = CAST[variant]
    palette = {key: material(key.replace("_", " ").title(), color, .24 if key == "eye" else .47)
               for key, color in definition.items() if key != "name"}
    if variant == "gwen":
        palette["pink"] = material("Pink hood lining", "E8539E", .61)
    costume(variant, palette)
    limbs(variant, palette)
    props()
    rig = armature(definition["name"])
    parts = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    model = bpy.context.object
    model.name = "Character and action props"
    modifier = model.modifiers.new("Shared humanoid rig", "ARMATURE")
    modifier.object = rig
    actions = build_actions(bpy, rig)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_set(1)
    return model, rig, actions


def export_character(variant, model, rig, destination=MODELS, textured=False, credit=""):
    out = destination / f"{variant}.glb"
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    model.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(
        filepath=str(out), use_selection=True, export_format="GLB",
        export_copyright=credit,
        export_animation_mode="ACTIONS", export_merge_animation="NONE", export_anim_slide_to_zero=True,
        export_animations=True, export_morph=False, export_yup=True,
        export_texcoords=textured,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variants", nargs="*", metavar="VARIANT")
    parser.add_argument("--renders", type=Path, help="Write verification renders into this directory")
    parser.add_argument("--actions", action="store_true", help="Render Classic's action clips as stills")
    parser.add_argument("--render-only", action="store_true", help="Skip GLB exports")
    args = parser.parse_args()
    variants = args.variants or list(CAST)
    if unknown := [slug for slug in variants if slug not in CAST]:
        parser.error(f"Unknown variant: {', '.join(unknown)}")
    MODELS.mkdir(parents=True, exist_ok=True)
    if args.renders:
        from spider_preview import render_samples
        args.renders.mkdir(parents=True, exist_ok=True)
    for variant in variants:
        model, rig, actions = build_character(variant)
        if not args.render_only:
            export_character(variant, model, rig)
        if args.renders:
            render_samples(variant, rig, actions, args.renders, args.actions)
    if not args.render_only and all((MODELS / f"{slug}.glb").exists() for slug in CAST):
        one_shots = {"swinging", "redirected", "redirected_free", "stopped", "stopped_laptop", "finished", "settled"}
        manifest = {
            "category": "Spider-Man",
            "defaultModel": "classic",
            "models": [{"id": slug, "name": info["name"], "file": f"{slug}.glb"} for slug, info in CAST.items()],
            "animations": {
                name: {"loop": name not in one_shots}
                for name in clips()
            },
        }
        (MODELS / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
