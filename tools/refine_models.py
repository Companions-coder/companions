"""Prepare the desktop cast from the supplied, attributed source sculpts."""

import argparse
from io import BytesIO
from math import cos, sin, tau
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

import build_models as build
import spider_motion as motion
from spider_preview import render_samples


MILES = "spider-man-across-the-spider-verse-miles.zip"
MIGUEL = "spiderman-2099-spiderman-across-the-spider-verse.zip"
MILES_CREDIT = (
    "Adapted from spiderverse miles by victoregwuatu731, licensed CC BY 4.0 "
    "(https://sketchfab.com/3d-models/spiderverse-miles-d5b3db27579b431d939737b85ab185c5). "
    "Adapted rig, props and animations. https://creativecommons.org/licenses/by/4.0/"
)
MIGUEL_CREDIT = (
    "Adapted from Spiderman 2099 Spiderman Across The Spider Verse by CVRxEarth, licensed Creative Commons Attribution "
    "(https://sketchfab.com/3d-models/spiderman-2099-spiderman-across-the-spider-verse-ebf113dae46f406388204bc283a40206). "
    "Adapted costume, rig, props and animations."
)
LIMBS = (
    ("UpperArm", "arm_stretch", "Arm"), ("Forearm", "forearm_stretch", "ForeArm"),
    ("Hand", "hand", "Hand"), ("Thigh", "thigh_stretch", "UpLeg"),
    ("Shin", "leg_stretch", "Leg"), ("Foot", "foot", "Foot"),
)
NEXT = {
    f"{joint}.{side}": f"{child}.{side}" for side in ("L", "R")
    for joint, child in (("UpperArm", "Forearm"), ("Forearm", "Hand"), ("Thigh", "Shin"), ("Shin", "Foot"))
}
ARM = ((.156, .011, 1.255), (.260, .000, 1.018), (.294, -.018, .787))
LEG = ((.084, .004, .918), (.103, -.011, .497), (.116, .010, .112))
SPINE = Vector((0, .020, 1.153))
HEAD = Vector((0, .008, 1.402))
DESK = Vector((0, 0, .17))


def copy_member(archive, name, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with archive.open(name) as source, path.open("wb") as destination:
        copyfileobj(source, destination)


def unpack(archives, folder):
    miles = folder / "miles"
    with ZipFile(archives / MILES) as outer, ZipFile(BytesIO(outer.read("source/spiderverse_miles (1).zip"))) as inner:
        for name in ("scene.gltf", "scene.bin", "textures/M_A_S_K_baseColor.png",
                     "textures/S_U_I_T_baseColor.png", "textures/S_U_I_T_specularf0.png"):
            copy_member(inner, name, miles / name)
    miguel = folder / "source-sculpt.blend"
    with ZipFile(archives / MIGUEL) as source:
        copy_member(source, "source/Across the spider verse spiderman 2099.blend", miguel)
    return miles / "scene.gltf", miguel


def import_donor(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.use_scripts_auto_execute = False
    textured = path.suffix == ".gltf"
    if textured:
        bpy.ops.import_scene.gltf(filepath=str(path))
    else:
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    if not bpy.context.scene.world:
        bpy.context.scene.world = bpy.data.worlds.new("Studio world")
    rig = next(obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE")
    rig.animation_data_clear()
    rig.data.pose_position = "REST"
    parts = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and obj.vertex_groups
             and any(mod.type == "ARMATURE" and mod.object == rig for mod in obj.modifiers)]
    bpy.context.view_layer.update()
    return rig, parts, textured


def source_bind(rig, parts, textured):
    def bone(mixamo, other):
        if textured:
            return next(b for b in rig.data.bones if b.name.startswith(other + "_"))
        return rig.data.bones["peter:" + mixamo]

    def world(b):
        return rig.matrix_world @ b.head_local

    forward = Vector()
    for left, mark in (("Left", "l"), ("Right", "r")):
        forward += world(bone(left + "ToeBase", f"toes_01.{mark}")) - world(bone(left + "Foot", f"foot.{mark}"))
    forward.z = 0
    forward.normalize()
    up = Vector((0, 0, 1))
    basis = Matrix((up.cross(forward), -forward, up))
    pelvis = bone("Hips", "root.x")
    origin = basis @ world(pelvis)
    heights = [(part.matrix_world @ v.co).z for part in parts for v in part.data.vertices]
    origin.z = min(heights)
    scale = 1.71 / (max(heights) - origin.z)

    def normalize(point):
        return (basis @ point - origin) * scale

    source = {"Pelvis": pelvis, "Spine": bone("Spine2", "spine_03.x"), "Head": bone("Head", "head.x")}
    for human, mark in (("Left", "l"), ("Right", "r")):
        arm = normalize(world(bone(human + "Arm", f"arm_stretch.{mark}")))
        side = "L" if arm.x < 0 else "R"
        for name, other, mixamo in LIMBS:
            source[f"{name}.{side}"] = bone(human + mixamo, f"{other}.{mark}")
    direct = {node.name: name for name, node in source.items()}
    labels = {}
    for node in rig.data.bones:
        ancestor = node
        while ancestor and ancestor.name not in direct:
            name = ancestor.name.lower()
            if "neck" in name or "head" in name:
                labels[node.name] = "Head"
                break
            if "spine" in name or "shoulder" in name:
                labels[node.name] = "Spine"
                break
            ancestor = ancestor.parent
        else:
            labels[node.name] = direct[ancestor.name] if ancestor else "Pelvis"
        if labels[node.name].startswith("Hand.") and any(
            part in node.name.lower() for part in ("index", "middle", "ring", "pinky", "little")
        ):
            labels[node.name] = labels[node.name].replace("Hand.", "Fingers.")
    points = {name: normalize(world(node)) for name, node in source.items()}
    return points, labels, normalize


def profile(variant):
    width = {"classic": 1.0, "miles": .98, "gwen": .85, "noir": 1.05, "2099": 1.14}[variant]
    arm = [(x * width, y, z) for x, y, z in ARM]
    leg = [(x * width, y, z) for x, y, z in LEG]
    points = {"Pelvis": Vector((0, 0, .919)), "Spine": SPINE, "Head": HEAD}
    for side, sign in (("L", -1), ("R", 1)):
        for (name, _, _), (x, y, z) in zip(LIMBS, arm + leg):
            points[f"{name}.{side}"] = Vector((sign * x, y, z))
    motion.ARM_REST, motion.LEG_REST, motion.SPINE = arm, leg, SPINE
    motion.SEAT_OFFSET = Vector((0, 0, -.332))
    motion.DESK_LIFT = DESK.z
    joints = [(name, points.get(name, Vector(location)) + (DESK if name in ("Laptop", "LaptopLid", "Browser", "Notes") else Vector()),
               parent) for name, location, parent in build.BONES]
    for side in ("L", "R"):
        wrist, elbow = points[f"Hand.{side}"], points[f"Forearm.{side}"]
        knuckles = wrist + (wrist - elbow).normalized() * .043
        joints.append((f"Fingers.{side}", knuckles, f"Hand.{side}"))
    note = build.JOINTS["Notes"]
    crease = note + (Vector((0, -.31, .489)) - note) / motion.PROP_SCALE
    joints.append(("NotePage", crease + DESK, "Notes"))
    return points, joints, width


def transfer(parts, points, old, labels, normalize, width):
    transforms = {}
    for name, origin in old.items():
        child = NEXT.get(name)
        direction = old[child] - origin if child else Vector((0, 0, 1))
        aim = points[child] - points[name] if child else direction
        transforms[name] = (direction.rotation_difference(aim), direction.normalized(), aim.length / direction.length)
    new_parts = []
    chest_scale = (points["Head"].z - points["Pelvis"].z) / (old["Head"].z - old["Pelvis"].z)
    for part in parts:
        output = bpy.data.objects.new("Tailored " + part.name, part.data.copy())
        bpy.context.collection.objects.link(output)
        joints = [*old, "Fingers.L", "Fingers.R"]
        groups = {name: output.vertex_groups.new(name=name) for name in joints}
        for vertex in part.data.vertices:
            weights = {}
            for value in vertex.groups:
                name = labels.get(part.vertex_groups[value.group].name, "Pelvis")
                weights[name] = weights.get(name, 0) + value.weight
            weights = sorted(weights.items(), key=lambda item: -item[1])[:4] or [("Pelvis", 1)]
            total = sum(weight for _, weight in weights) or 1
            original = normalize(part.matrix_world @ vertex.co)
            xyz = Vector()
            for name, weight in weights:
                parent = name.replace("Fingers.", "Hand.")
                angle, direction, ratio = transforms[parent]
                rest = original - old[parent]
                if name == "Spine":
                    chest = points["Pelvis"].z + (original.z - old["Pelvis"].z) * chest_scale
                    moved = Vector((original.x * width, original.y, chest))
                else:
                    stretched = rest + direction * rest.dot(direction) * (ratio - 1)
                    if name == "Head":
                        stretched *= 1.09
                    moved = points[parent] + angle @ stretched
                xyz += moved * (weight / total)
                if weight:
                    groups[name].add([vertex.index], weight / total, "REPLACE")
            output.data.vertices[vertex.index].co = xyz
        output.data.update()
        new_parts.append(output)
    return new_parts


def paint_fabric(obj, variant, palette):
    color = {name: material.diffuse_color[:] for name, material in palette.items()}
    layer = obj.data.color_attributes.new(name="Suit textile", type="FLOAT_COLOR", domain="POINT")
    material = build.material("Woven performance fabric", "FFFFFF", .55)
    nodes = material.node_tree.nodes
    rgb = nodes.new("ShaderNodeVertexColor")
    rgb.layer_name = layer.name
    material.node_tree.links.new(rgb.outputs["Color"], nodes.get("Principled BSDF").inputs["Base Color"])
    obj.data.materials.clear()
    obj.data.materials.append(material)
    for face in obj.data.polygons:
        face.material_index = 0
        face.use_smooth = True
    for vertex in obj.data.vertices:
        x, y, z = vertex.co
        side = abs(x)
        suit = "body"
        if z > 1.43 and variant != "noir":
            suit = "suit"
        elif variant == "classic":
            if z < .42 or side > .207 and z < 1.055 or z > .96 and side < (.10 + .18 * (z - .97)):
                suit = "suit"
        elif variant == "gwen":
            if z > 1.16 or side > .16 and z > .66:
                suit = "suit"
            if z < .13:
                suit = "trim"
        elif variant == "2099":
            if z > .98:
                suit = "suit"
            if side > .25 and .79 < z < .89:
                suit = "trim"
        weave = .973 + .027 * sin(875 * x) * sin(816 * z)
        layer.data[vertex.index].color = tuple(value * weave for value in color[suit][:3]) + (1,)


def finish_costume(mesh, variant, palette):
    data = mesh.data
    data.calc_loop_triangles()
    tree = BVHTree.FromPolygons([v.co for v in data.vertices],
                                [t.vertices[:] for t in data.loop_triangles], all_triangles=True)

    def front(x, z, offset=0):
        point, *_ = tree.ray_cast(Vector((x, -.8, z)), Vector((0, 1, 0)))
        return x, (point.y if point else -.05) - offset, z

    head = [v.co for v in data.vertices if v.co.z > 1.45]
    top = max(v.z for v in head)
    width = max(abs(v.x) for v in head)
    center = (top + 1.46) / 2
    outline = [(.15, -.04), (.26, .16), (.59, .33), (.81, .52), (.82, .27),
               (.67, -.09), (.42, -.27), (.23, -.23)]
    if variant == "2099":
        outline = [(.12, -.22), (.30, .33), (.65, .38), (.84, .58), (.72, .12), (.42, -.26)]
    for sign in (-1, 1):
        rim = [(sign * width * x, center + (top - center) * z) for x, z in outline]
        if variant == "noir":
            rim = [(sign * width * (.43 + .23 * cos(n * tau / 20)),
                    center + (top - center) * (-.02 + .21 * sin(n * tau / 20))) for n in range(20)]
        eye = Vector((sign * width * .48, center + .007))
        lens = [tuple(eye.lerp(Vector(point), .72)) for point in rim]
        build.decal("Rubber lens frame", rim, front, .004, palette["eye_rim"], "Head", soften=variant != "2099")
        build.decal("Reflective eye lens", lens, front, .009, palette["eye"], "Head", soften=variant != "2099")
    if variant == "classic":
        for index in range(12):
            angle = index * tau / 12
            rings = (.20, .38, .56, .75, .88)
            curves = [[(width * r * cos(angle + offset), center + (top - center) * r * sin(angle + offset))
                       for offset in (0, .13, .26, .39, tau / 12)] for r in rings]
            curves += [[(width * r * cos(angle), center + (top - center) * r * sin(angle)) for r in rings]]
            for curve in curves:
                if all(tree.ray_cast(Vector((x, -.8, z)), Vector((0, 1, 0)))[0] for x, z in curve):
                    build.trace("Embossed mask seam", curve, front, .0018, .0011, palette["line"], "Head")
    if variant in ("classic", "2099"):
        z = 1.217
        wings = 1.65 if variant == "2099" else 1
        build.ellipsoid("Spider breastplate", front(0, z, .007), (.011 * wings, .004, .027),
                        palette["badge"], "Spine", rings=10, sides=16)
        for side in (-1, 1):
            for n in range(4):
                coords = [(side * .008, z - .009 * n), (side * .033, z + .015 - n * .016),
                          (side * (.051 + .008 * (n % 2)), z + .04 - n * .032),
                          (side * (.076 + .006 * (n % 2)), z + .054 - n * .036)]
                coords = [(x * wings, level) for x, level in coords]
                build.trace("Raised spider leg", coords, front, .005, .0041 if variant == "2099" else .0019,
                            palette["badge"], "Spine", soften=variant != "2099")
    if variant == "2099":
        for side, sign in (("L", -1), ("R", 1)):
            for n in range(3):
                x = (.303 + .011 * n) * sign
                z = .96 - .055 * n
                build.segment("Scalloped forearm trim", (x, .001, z), (x + .064 * sign, .021, z + .06),
                              [(0, (.02, .013)), (.35, (.015, .009)), (1, (.001, .001))],
                              palette["trim"], f"Forearm.{side}", sides=5)
    before = set(bpy.context.scene.objects)
    if variant == "gwen":
        palette["pink"] = build.material("Satin hood lining", "C94084", .55)
        build.gwen_hood(palette)
    if variant == "noir":
        build.noir_costume(palette)
    for obj in set(bpy.context.scene.objects) - before:
        for vertex in obj.data.vertices:
            if obj.vertex_groups[vertex.groups[0].group].name == "Head":
                if variant == "gwen":
                    vertex.co.x *= .63
                    vertex.co.y *= .67
                    vertex.co.z = center + (vertex.co.z - build.HEAD[2]) * .67 - .008
                else:
                    vertex.co.x *= .73
                    vertex.co.y *= .78
                    vertex.co.z = center + (vertex.co.z - build.HEAD[2]) * .72 - .035
            else:
                vertex.co.x *= .92
                vertex.co.z = 1.19 + (vertex.co.z - .992) * .97


def desk_props():
    before = set(bpy.context.scene.objects)
    build.props()
    for obj in set(bpy.context.scene.objects) - before:
        if any(group.name in ("Browser", "Notes") for group in obj.vertex_groups):
            bpy.data.objects.remove(obj, do_unlink=True)
    shell = build.material("Slate tablet enclosure", "222936", .36, .22)
    screen = build.material("Tablet screen", "CADDEA", .36)
    rail = build.material("Browser chrome", "367C92", .44)
    link = build.material("Browser links", "244C71", .51)
    red = build.material("Browser tab accent", "F09F83", .47)
    paper = build.material("Notebook cotton paper", "F0E0BD", .70)
    cover = build.material("Notebook cloth cover", "604650", .68)
    writing = build.material("Notebook ink and pencil", "42546A", .53)
    brass = build.material("Pencil ferrule", "C7894D", .42, .22)

    def block(name, center, size, radius, material, joint, tilt=0):
        build.block(name, center, size, radius, material, joint, tilt)

    block("Tablet satin housing", (0, -.316, .546), (.338, .159, .030), .013, shell, "Browser", -.14)
    block("Tablet cover glass", (0, -.319, .562), (.315, .137, .008), .009, screen, "Browser", -.14)
    block("Browser toolbar", (0, -.372, .573), (.295, .026, .005), .004, rail, "Browser", -.14)
    block("Active browser tab", (-.106, -.374, .577), (.055, .012, .003), .003, red, "Browser", -.14)
    block("Address field", (.013, -.373, .577), (.159, .009, .003), .003, screen, "Browser", -.14)
    for number, size in enumerate((.16, .132, .166, .107)):
        block("Ink on browser page", (-.135 + size / 2, -.345 + number * .022, .568 - number * .0028),
              (size, .008, .0035), .0011, link, "Browser", -.14)
    block("Browser page thumbnail", (.094, -.307, .569), (.081, .061, .004), .004, rail, "Browser", -.14)
    block("Notebook linen jacket", (0, -.309, .462), (.325, .203, .018), .005, cover, "Notes")
    for sign in (-1, 1):
        block("Notebook paper block", (sign * .079, -.31, .477), (.155, .188, .025), .004, paper, "Notes")
    build.PROP_PARENTS["NotePage"] = "Notes"
    block("Turning notebook leaf", (.077, -.31, .491), (.152, .179, .0037), .0014, paper, "NotePage")
    for row in range(6):
        y = -.371 + row * .024
        block("Notebook notes", (-.080, y, .491), (.094 + .013 * (row % 3), .0031, .0018), .0007, writing, "Notes")
        block("Notebook notes on turning leaf", (.076, y, .494), (.094, .0028, .0018), .0007, writing, "NotePage")
    build.tube("Graphite pencil", [(.106, -.240, .507), (.123, -.287, .507), (.145, -.351, .507)],
               [.006, .005, .005], writing, "Notes", sides=8)
    build.tube("Pencil ferrule", [(.105, -.237, .507), (.109, -.246, .507)], .0067, brass, "Notes", sides=8)

    for obj in set(bpy.context.scene.objects) - before:
        if any(group.name in ("Laptop", "LaptopLid", "Browser", "Notes", "NotePage") for group in obj.vertex_groups):
            for vertex in obj.data.vertices:
                vertex.co += DESK


def measure_hands(parts, points):
    frames = {}
    for side in ("L", "R"):
        samples = []
        for part in parts:
            fingers = part.vertex_groups[f"Fingers.{side}"].index
            for vertex in part.data.vertices:
                if any(group.group == fingers and group.weight >= .5 for group in vertex.groups):
                    samples.append(vertex.co[:])
        if len(samples) < 8:
            continue
        surface = np.asarray(samples)
        wrist = points[f"Hand.{side}"]
        axis = (Vector(surface.mean(axis=0)) - wrist).normalized()
        _, _, principal = np.linalg.svd(surface - surface.mean(axis=0), full_matrices=False)
        normal = Vector(principal[-1])
        normal = (normal - axis * axis.dot(normal)).normalized()
        finger_length = max((Vector(sample) - wrist).dot(axis) for sample in samples)
        frames[side] = axis, normal, finger_length
    return frames


def make(variant, donor):
    old_rig, source, textured = import_donor(donor)
    old, labels, normalize = source_bind(old_rig, source, textured)
    points, joints, width = profile(variant)
    parts = transfer(source, points, old, labels, normalize, width)
    motion.HAND_FRAMES = measure_hands(parts, points)
    for obj in list(bpy.context.scene.objects):
        if obj not in parts:
            bpy.data.objects.remove(obj, do_unlink=True)
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    if not textured:
        palette = {key: build.material(key.replace("_", " ").title(), color, .23 if key == "eye" else .53)
                   for key, color in build.CAST[variant].items() if key != "name"}
        for part in parts:
            paint_fabric(part, variant, palette)
        finish_costume(parts[0], variant, palette)
    desk_props()
    rig = build.armature(build.CAST[variant]["name"], joints)
    parts = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    model = bpy.context.object
    model.name = "Detailed companion and props"
    skin = model.modifiers.new("Companion rig", "ARMATURE")
    skin.object = rig
    actions = motion.build_actions(bpy, rig)
    bpy.context.scene.render.fps = motion.FPS
    bpy.context.scene.frame_set(1)
    return model, rig, actions, textured


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--renders", type=Path)
    parser.add_argument("variants", nargs="*")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.renders:
        args.renders.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="spider-materials-") as work:
        miles, miguel = unpack(args.archives, Path(work))
        for variant in args.variants or build.CAST:
            model, rig, actions, textured = make(variant, miles if variant == "miles" else miguel)
            build.export_character(variant, model, rig, args.output, textured=textured,
                                   credit=MILES_CREDIT if variant == "miles" else MIGUEL_CREDIT)
            if args.renders:
                render_samples(variant, rig, actions, args.renders, variant == "classic")


if __name__ == "__main__":
    main()
