"""Render a studio inspection of the cast and the Classic action vocabulary."""

import os

import bpy
from mathutils import Vector


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def light(name, position, energy, color, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = position
    point_at(obj, (0, 0, .81))


def studio():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.cycles.samples = 18
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.render.threads_mode = "FIXED"
    scene.render.threads = min(12, os.cpu_count() or 8)
    scene.render.resolution_x = 520
    scene.render.resolution_y = 520
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (.40, .48, .65, 1)
    background.inputs["Strength"].default_value = .30
    light("Warm key", (-3, -4, 4.6), 330, (1.0, .85, .77), 3.4)
    light("Face fill", (2.2, -2.8, 2.1), 115, (.78, .87, 1.0), 2.6)
    light("Cool rim", (1.5, 2.8, 3.0), 295, (.68, .78, 1.0), 2.1)
    camera = bpy.data.objects.new("Studio camera", bpy.data.cameras.new("Studio camera"))
    bpy.context.collection.objects.link(camera)
    camera.data.type = "ORTHO"
    scene.camera = camera
    return scene, camera


def shot(scene, camera, rig, action, frame, path, position, target, size):
    rig.animation_data.action = action
    if hasattr(action, "slots") and action.slots:
        rig.animation_data.action_slot = action.slots[0]
    scene.frame_set(frame)
    camera.location = position
    point_at(camera, target)
    camera.data.ortho_scale = size
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def render_samples(variant, rig, actions, directory, with_actions):
    scene, camera = studio()
    shot(scene, camera, rig, actions["idle"], 1, directory / f"{variant}.png",
         (1.57, -6.1, 2.0), (0, 0, .861), 1.91)
    if not with_actions or variant != "classic":
        return
    poses = {
        "hanging": (25, (1.1, -5.7, 1.64), (0, 0, 1.20), 2.15),
        "lounging": (25, (1.2, -6, 2.2), (.07, 0, .58), 1.91),
        "typing": (7, (3.85, -5, 3.3), (0, -.15, .74), 1.65),
        "browsing": (14, (2.2, -5.6, 2.3), (0, -.15, .74), 1.65),
        "researching": (36, (2.1, -5.5, 2.4), (0, -.15, .74), 1.65),
        "needs_input": (14, (1.9, -5.5, 2.2), (0, -.08, .75), 1.68),
    }
    for name, (frame, position, target, size) in poses.items():
        shot(scene, camera, rig, actions[name], frame, directory / f"action-{name}.png",
             position, target, size)
