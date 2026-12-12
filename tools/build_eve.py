"""Build the reference robot in a fresh Blender process, then optionally author its clips."""

from math import cos, sin, sqrt, tau
from pathlib import Path
import sys

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "models" / "eve"
PREVIEWS = ROOT / "build" / "eve"
SOURCE = OUTPUT / "authoring" / "EVE.blend"

# Front is -Y in Blender and +Z in the exported GLB. The head is one unit wide.
HEAD = [
    (-.376, 0, 0, .016), (-.366, .160, .154, .015),
    (-.332, .295, .252, .018), (-.275, .407, .322, .016),
    (-.185, .475, .368, .015), (-.085, .500, .399, .018),
    (.025, .488, .412, .022), (.137, .445, .394, .026),
    (.238, .375, .349, .032), (.331, .270, .266, .037),
    (.392, .148, .158, .039), (.414, 0, 0, .040),
]
BODY = [
    (0, 0, 0, -.026), (.016, .100, .100, -.024), (.049, .180, .161, -.020),
    (.120, .264, .219, -.012), (.224, .332, .266, 0), (.360, .384, .304, .011),
    (.535, .425, .331, .018), (.711, .454, .344, .020), (.870, .470, .345, .018),
    (.989, .472, .338, .014), (1.022, .469, .333, .014), (1.034, .455, .319, .014),
]
ARM = [
    (-.719, 0, 0, -.029), (-.700, .034, .020, -.030), (-.636, .061, .037, -.028),
    (-.530, .079, .051, -.019), (-.403, .091, .061, -.008),
    (-.258, .100, .068, .002), (-.126, .095, .067, .013),
    (-.020, .071, .051, .020), (.036, .040, .031, .019), (.054, 0, 0, .017),
]


def srgb(byte):
    value = byte / 255
    return value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4


def color(hex_color):
    return (*(srgb(int(hex_color[i:i + 2], 16)) for i in (0, 2, 4)), 1)


def material(name, tint, roughness, *, metal=0, coat=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color(tint)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Coat Weight"].default_value = coat
    shader.inputs["Coat Roughness"].default_value = .19
    return mat, shader


def eye_material():
    mat, shader = material("Blue display · fine scanlines", "001018", .46)
    image = bpy.data.images.new("Blue phosphor scanlines", width=32, height=128, alpha=False)
    image.colorspace_settings.name = "sRGB"
    pixels = []
    for y in range(128):
        brightness = ((.70, 1.0, .92, .69, .52, .57)[y % 6])
        for x in range(32):
            fade = 1 - .28 * ((x - 15.5) / 15.5) ** 4
            pixels.extend((.018, .58 * brightness * fade, .88 * brightness * fade, 1))
    image.pixels.foreach_set(pixels)
    image.pack()
    texture = mat.node_tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    mat.node_tree.links.new(texture.outputs["Color"], shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = 1.18
    return mat


def profile(rows, height):
    for i, (z, *_) in enumerate(rows[:-1]):
        if height <= rows[i + 1][0] + 1e-8:
            break
    left, right = rows[i], rows[i + 1]
    previous, following = rows[max(0, i - 1)], rows[min(len(rows) - 1, i + 2)]
    length = right[0] - z
    t = max(0, min(1, (height - z) / length))
    values = []
    for axis in (1, 2, 3):
        a, b = left[axis], right[axis]
        ma = length * (b - previous[axis]) / (right[0] - previous[0])
        mb = length * (following[axis] - a) / (following[0] - z)
        values.append(a + t * (ma + t * (3 * (b - a) - 2 * ma - mb + t * (2 * (a - b) + ma + mb))))
    return values


def object_in(collection, name, data, parent=None, position=(0, 0, 0)):
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.parent = parent
    obj.location = position
    if data is None:
        obj.empty_display_size = .06
    return obj


def mesh_object(collection, name, vertices, faces, mat, parent):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = object_in(collection, name, mesh, parent)
    mesh.materials.append(mat)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    return obj


def loft(collection, name, rows, mat, parent, *, cap=None, cap_material=None, segments=80):
    vertices, faces = [], []
    heights = [a[0] + (b[0] - a[0]) * step / 5 for a, b in zip(rows, rows[1:]) for step in range(5)]
    heights.append(rows[-1][0])
    rings = [(z, *profile(rows, z)) for z in heights]
    if cap:
        rings.extend(cap)
    inset = len(rings) - len(cap or ())
    indices = []
    for z, width, depth, center in rings:
        start = len(vertices)
        if width < 1e-7:
            vertices.append((0, center, z))
            indices.append([start] * segments)
            continue
        for i in range(segments):
            angle = i * tau / segments
            vertices.append((width * cos(angle), center + depth * sin(angle), z))
        indices.append(list(range(start, start + segments)))
    cap_start = None
    for ring, (lower, upper) in enumerate(zip(indices, indices[1:])):
        if ring == inset:
            cap_start = len(faces)
        for i in range(segments):
            j = (i + 1) % segments
            face = (lower[i], lower[j], upper[j], upper[i])
            faces.append(tuple(dict.fromkeys(face)))
    obj = mesh_object(collection, name, vertices, faces, mat, parent)
    if cap_material:
        obj.data.materials.append(cap_material)
        for polygon in list(obj.data.polygons)[cap_start:]:
            polygon.material_index = 1
    return obj


def front_surface(x, z):
    width, depth, center = profile(HEAD, z)
    return center - depth * sqrt(max(0, 1 - (x / width) ** 2))


def radial_data(map_point, rings, segments):
    points = [(0, 0)]
    faces = []
    for ring in range(1, rings + 1):
        r = ring / rings
        for i in range(segments):
            angle = i * tau / segments
            points.append((r * cos(angle), r * sin(angle)))
            j = (i + 1) % segments
            start = 1 + (ring - 1) * segments
            faces.append((0, start + i, start + j) if ring == 1 else
                         (start - segments + i, start + i, start + j, start - segments + j))
    return [map_point(*point) for point in points], faces, points


def visor(collection, parent, mat):
    def point(u, v):
        x = .402 * u * (1 - .14 * v)
        z = -.069 + .257 * v + .028 * u * u
        return x, front_surface(x, z) - .0035 - .006 * (1 - u * u - v * v), z

    vertices, faces, _ = radial_data(point, 14, 112)
    return mesh_object(collection, "Black glass visor", vertices, faces, mat, parent)


def eye(collection, parent, mat, side):
    def point(u, v, mode="Neutral"):
        centerline, width, height = {
            "Neutral": (.010 * u * side, .108, .071),
            "Happy": (.026 - .069 * u * u, .110, .026),
            "Excited": (.039 - .081 * abs(u) ** 1.37, .100, .022),
            "Thinking": (-.012 * side, .108, .033 + .012 * side),
            "Curious": (.014 * side, .078 + .012 * side, .073 + .006 * side),
            "Blink": (.010 - .028 * u * u, .104, .010),
            "Sleep": (-.018 + .050 * u * u, .096, .014),
            "Shy": (.016 - .065 * u * u + .009 * u * side, .107, .024),
        }[mode]
        x = side * .165 + u * width
        z = -.086 + centerline + v * height
        return x, front_surface(x, z) - .012, z

    vertices, faces, points = radial_data(point, 8, 64)
    obj = mesh_object(collection, "Eye.L" if side == 1 else "Eye.R", vertices, faces, mat, parent)
    uv = obj.data.uv_layers.new(name="Display UV")
    for loop in obj.data.loops:
        u, v = points[loop.vertex_index]
        uv.data[loop.index].uv = ((u + 1) / 2, (v + 1) / 2)
    obj.shape_key_add(name="Neutral")
    for name in ("Happy", "Excited", "Thinking", "Curious", "Blink", "Sleep", "Shy"):
        shape = obj.shape_key_add(name=name)
        for vertex, (u, v) in zip(shape.data, points):
            vertex.co = point(u, v, name)
        shape.value = 0
    return obj


def light(collection, name, position, power, size, tint, *, size_y=None):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.color = power, tint
    data.shape, data.size = ("RECTANGLE" if size_y else "DISK"), size
    if size_y:
        data.size_y = size_y
    obj = object_in(collection, name, data, position=position)
    obj.rotation_euler = (Vector((0, 0, 1.09)) - obj.location).to_track_quat("-Z", "Y").to_euler()


def aim(camera, position):
    camera.location = position
    camera.rotation_euler = (Vector((0, 0, 1.07)) - camera.location).to_track_quat("-Z", "Y").to_euler()


def plant_light(group, body):
    # Conform the standby indicator and its sprout to the shell.
    mat, shader = material("Plant indicator", "049333", .48)
    shader.inputs["Emission Color"].default_value = color("03d851")
    shader.inputs["Emission Strength"].default_value = .68
    points, faces = [], []

    def surface(u, v):
        z = .723 + v*.115
        w, d, y = profile(BODY, z)
        x = u*.115
        return x, y - d*sqrt(1-(x/(w*.947))**2) - .009, z-.723

    def ribbon(center, edge, steps):
        for index in range(steps+1):
            t = index/steps
            i = len(points)
            points.extend((surface(*center(t)), surface(*edge(t))))
            if index:
                faces.append((i-2, i-1, i+1, i))

    def circle(radius):
        return lambda t: (radius*cos(tau*t), radius*sin(tau*t))

    ribbon(circle(.85), circle(1), 64)
    ribbon(lambda t: (-.07, -.59+.69*t), lambda t: (.07, -.59+.69*t), 6)
    for side, height in ((1, .52), (-1, .31)):
        def leaf(width):
            return lambda t: (side*.59*t, -.07 + t*height + width*sin(t*tau/2))

        ribbon(leaf(.185*side), leaf(-.185*side), 16)
    lamp = mesh_object(group, "PlantLight", points, faces, mat, body)
    lamp.location = (0, .06, .723)


def build():
    if not bpy.app.background:
        raise RuntimeError("Run in a separate background Blender process.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "EVE · Desktop Companion"
    character = bpy.data.collections.new("EVE")
    studio = bpy.data.collections.new("Review lighting")
    scene.collection.children.link(character)
    scene.collection.children.link(studio)

    shell, _ = material("Gloss white ceramic", "e6edf7", .255, coat=.37)
    collar, _ = material("Recessed silver collar", "8094ad", .28, metal=.19, coat=.15)
    glass, _ = material("Obsidian visor glass", "030508", .245, coat=.4)
    glow, glow_shader = material("Blue neck light", "105487", .33)
    glow_shader.inputs["Emission Color"].default_value = color("2599f7")
    glow_shader.inputs["Emission Strength"].default_value = 1.6
    display = eye_material()

    rig = object_in(character, "EVE_Root", None)
    body = object_in(character, "Hover", None, rig, (0, 0, .135))
    head = object_in(character, "Head", None, body, (0, 0, 1.446))
    cap = [(1.025, .434, .300, .014), (1.007, .402, .269, .014),
           (.989, .356, .229, .014), (.979, .257, .166, .014),
           (.977, .112, .077, .014), (.977, 0, 0, .014)]
    torso = loft(character, "Tapered body shell", BODY, shell, body, cap=cap, cap_material=collar)
    for vertex in torso.data.vertices:
        vertex.co.x *= .947
    loft(character, "Rounded head shell", HEAD, shell, head)
    visor(character, head, glass)
    for side, label in ((1, "L"), (-1, "R")):
        shoulder = object_in(character, "Shoulder." + label, None, body, (side * .459, .014, .912))
        shoulder.rotation_euler.y = -side * .232
        arm = loft(character, "Paddle arm " + label, ARM, shell, shoulder, segments=48)
        for vertex in arm.data.vertices:
            vertex.co.x += side * .025 * (vertex.co.z / .719) ** 2
        eye(character, head, display, side)
    loft(character, "Recessed blue neck light", [(.980, 0, 0, .020), (.998, .161, .112, .020),
         (1.012, .160, .111, .020), (1.022, 0, 0, .020)], glow, body, segments=48)

    plant_light(character, body)
    setup_studio(scene, studio)
    return scene


def setup_studio(scene, studio):
    camera = object_in(studio, "Reference camera", bpy.data.cameras.new("Reference camera"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.30
    scene.camera = camera
    aim(camera, (2.5, -6, 2.08))
    light(studio, "Broad cool key", (-3.7, -4.6, 5.1), 450, 3.8, (.82, .90, 1), size_y=4.2)
    light(studio, "Vertical softbox", (3.9, -2, 3.2), 280, 2.2, (1, .97, .94), size_y=3.7)
    light(studio, "Top edge", (.3, 3.2, 4.6), 480, 3.2, (.75, .86, 1))
    light(studio, "Front fill", (0, -4.5, .6), 92, 3.3, (.86, .92, 1))
    scene.world = bpy.data.worlds.new("Neutral studio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.055, .065, .086, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = .45
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.use_stamp_filename = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = scene.render.resolution_y = 440
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.frame_end = 120
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.region_3d.view_perspective = "CAMERA"
                space.shading.color_type = "MATERIAL"
                space.overlay.show_overlays = False


def inspect_views(scene):
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    views = {
        "front": (0, -7, 1.19), "three-quarter": (2.5, -6, 2.08),
        "profile": (7, 0, 1.15), "rear": (0, 7, 1.18), "top": (0, -.001, 7),
    }
    for name, position in views.items():
        aim(scene.camera, position)
        scene.render.filepath = str(PREVIEWS / (name + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    scene = build()
    if "--animate" in arguments:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from eve_motion import animate
        animate(scene, OUTPUT)
    scene.render.filepath = "//EVE.png"
    bpy.context.preferences.filepaths.save_version = 0
    SOURCE.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE))
    if "--views" in arguments:
        inspect_views(scene)
