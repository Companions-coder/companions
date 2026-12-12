"""Run Blender in background mode with -P tools/build_models.py -- --output models/spider-man."""
import argparse
import json
import sys
from math import cos, pi, sin, sqrt, tau
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spider_suits
from spider_motion import ARM_REST, BROWSER_PIVOT, FPS, LAPTOP_HINGE, LEG_REST, PROP_SCALE, SPINE, build_actions, clips

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models" / "spider-man"
CAST = {"classic": "Classic", "miles": "Miles Morales", "gwen": "Spider-Gwen"}

BONES = [
    ("Root", (0, 0, 0), None),
    ("Pelvis", (0, 0, .505), "Root"),
    ("Spine", SPINE, "Pelvis"),
    ("Head", (0, -.045, 1.408), "Spine"),
    ("Lenses", (0, -.045, 1.408), "Head"),
    ("Eyelids", (0, -.045, 1.408), "Head"),
    ("Laptop", LAPTOP_HINGE, None),
    ("LaptopLid", LAPTOP_HINGE, "Laptop"),
    ("Browser", BROWSER_PIVOT, None),
    ("Notes", (0, -0.294, 0.465), None),
    ("NotePage", (0, -.294128, .465192), "Notes"),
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
            *[(part+"."+side, (wrist[0]-sign*shift, wrist[1], wrist[2]-.09), "Hand."+side)
              for part,shift in (("Index",-.034),("Fingers",.009),("Pinky",.052))],
            *[(part+"Tip."+side, (wrist[0]-sign*shift, wrist[1]-.004, wrist[2]-.137), part+"."+side)
              for part,shift in (("Index",-.034),("Fingers",.009),("Pinky",.052))],
            ("Thumb."+side, (wrist[0]+sign*.036, wrist[1]-.021, wrist[2]-.043), "Hand."+side),
            (f"Thigh.{side}", hip, "Pelvis"),
            (f"Shin.{side}", knee, f"Thigh.{side}"),
            (f"Foot.{side}", ankle, f"Shin.{side}"),
        ]
    )
JOINTS = {name: Vector(point) for name, point, parent in BONES}
PROP_PARENTS = {
    "Laptop": "Laptop", "LaptopLid": "Laptop", "Browser": "Browser",
    "NotePage": "Notes", "Notes": "Notes", "Web": "Web", "Hammock": "Hammock",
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


def mesh(name, vertices, faces, finish, bone=None, smooth=True):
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
    return obj


def ring_faces(count, width, capped=True):
    faces = [
        (base + index, base + (index + 1) % width, base + width + (index + 1) % width, base + width + index)
        for base in range(0, (count - 1) * width, width) for index in range(width)
    ]
    if capped:
        faces.extend([tuple(reversed(range(width))), tuple(range((count - 1) * width, count * width))])
    return faces


def lathe(name, profile, finish, bone=None, x=0, y=0, count=48):
    points = [(x + rx * cos(i * tau / count), y + ry * sin(i * tau / count), z)
              for z, rx, ry in profile for i in range(count)]
    return mesh(name, points, ring_faces(len(profile), count), finish, bone)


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
    # Leave a strip between opposite bevels on thin screens and keys.
    mod.width = min(bevel, .39 * min(size))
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
    block("Turning page", (.069, -.303, .487), (.137, .17, .003), .001, paper, "NotePage")
    for column in range(4):
        block("Handwritten note line", (.066, -.335 + .022 * column, .49), (.095, .006, .003),
              .001, shell, "NotePage")
    tube("Notebook center crease", [(0.025, -.369, .486), (0.025, -.298, .49),
                                      (0.025, -.226, .486)], .002, amber, "Notes", sides=7)
    points = [(0.053, .005, 1.465), (.045, .005, 1.55), (.008, .005, 1.69),
              (-.007, .005, 1.83), (0, .005, 2.19)]
    tube("Hanging web strand", sample_line(points, 6), .0036, fiber, "Web", sides=10)
    def hammock_point(x, strand):
        sag = 1 - x * x
        return (x * .892, strand * .227 * sag + .02, .281 - .129 * sag + abs(strand) * .018)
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


def build_character(variant, animate):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    spider_suits.build(sys.modules[__name__], variant)
    if animate:
        props()
    rig = armature(CAST[variant])
    parts = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    model = bpy.context.object
    model.name = CAST[variant] + " suit"
    spider_suits.shade_suit(model, variant)
    model.parent = rig
    model.modifiers.new("Companion rig", "ARMATURE").object = rig
    actions = build_actions(bpy, rig, variant) if animate else {}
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
    result = bpy.ops.export_scene.gltf(
        filepath=str(out), use_selection=True, export_format="GLB",
        export_copyright=credit,
        export_animation_mode="ACTIONS", export_merge_animation="NONE", export_anim_slide_to_zero=True,
        export_animations=True, export_morph=False, export_yup=True,
        export_texcoords=textured, export_vertex_color="ACTIVE",
    )
    if result != {"FINISHED"}:
        raise RuntimeError(f"Cannot export {out}")


def manifest():
    signatures = {"classic": "Web shooter", "miles": "Side kick", "gwen": "Ballet spin"}
    tricks = {"classic": "Spider landing", "miles": "Backflip", "gwen": "Split leap"}
    menu = {"wave": "Wave", "signature": "Signature move", "trick": "Acrobatics"}
    oneshot = {"land", "sit_down", "stand_up", "hang_enter", "hang_exit", "sleep_enter", "wake", "dance", "swinging", "redirected", "redirected_free",
               "stopped", "stopped_laptop", "finished", "settled", *menu}
    motions = {name: {"loop": name not in oneshot} for name in clips()}
    for name, label in menu.items():
        motions[name]["label"] = label
    for name in ("hang_enter", "hang_exit", "sleep_enter", "sleep", "wake", "signature", "trick", "swinging", "hanging"):
        motions[name]["airborne"] = True
    motions["sit_down"].update(transition=True, seated=True)
    motions["sitting"]["seated"] = True
    motions["stand_up"]["transition"] = True
    motions["hang_enter"]["next"] = "hanging"
    motions["sleep_enter"]["next"] = "sleep"
    return {"category": "Spider-Man", "defaultModel": "classic", "walkSpeed": 50.04,
            "models": [{"id": slug, "name": name, "file": slug+".glb", "signature": signatures[slug], "trick": tricks[slug]}
                       for slug, name in CAST.items()], "animations": motions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=MODELS)
    parser.add_argument("--static", action="store_true")
    parser.add_argument("variants", nargs="*")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if not bpy.app.background:
        raise RuntimeError("Use a separate background session.")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for variant in args.variants or CAST:
        model, rig, actions = build_character(variant, not args.static)
        export_character(variant, model, rig, output)
        if actions:
            folder = output / "authoring"
            folder.mkdir(exist_ok=True)
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.wm.save_as_mainfile(filepath=str(folder / (CAST[variant] + ".blend")), compress=True)
    if not args.static and not args.variants:
        (output / "manifest.json").write_text(json.dumps(manifest(), indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
