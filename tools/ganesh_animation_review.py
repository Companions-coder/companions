"""Generate an editable NLA review scene from the desktop GLB in background Blender."""
from pathlib import Path
from math import pi, radians
import bpy
from mathutils import Vector, Euler

base = Path(__file__).resolve().parents[1]
source = base / 'models' / 'bal-ganesh'
out = source / 'authoring'
out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
scene.render.use_stamp_filename = False
assert bpy.ops.import_scene.gltf(filepath=str(source / 'bal-ganesh.glb')) == {'FINISHED'}
order = ['idle', 'walking', 'look_around', 'bow', 'dance', 'sit_down', 'sitting',
         'sleep_enter', 'sleep', 'wake', 'stand_up']
assert set(order) == {a.name for a in bpy.data.actions}
skeleton = next(o for o in scene.objects if o.type == 'ARMATURE')
for joint in ('KneeL', 'KneeR', 'ShoulderR', 'ElbowR', 'ElbowL'):
    assert joint in skeleton.data.bones
for obj in scene.objects:
    if obj.type == 'MESH' and obj.vertex_groups:
        for v in obj.data.vertices:
            assert abs(sum(g.weight for g in v.groups) - 1) < .0001, (obj.name, v.index)
    if obj.type == 'MESH' and obj.data.shape_keys:
        for shape in list(obj.data.shape_keys.key_blocks)[1:]:
            shape.slider_min = -1

# Retain the imported multi-slot actions. Give each binding its own playback
# track so the head, hands, cloth and eye morphs always change actions together.
bindings = []
for owner in list(scene.objects) + list(bpy.data.shape_keys):
    data = owner.animation_data
    if not data or not data.nla_tracks:
        continue
    original = {tr.name: tr.strips[0] for tr in data.nla_tracks}
    data.action = None
    track = data.nla_tracks.new()
    track.name = "Desktop sequence"
    bindings.append((track, original))
frame = 1
starts = {}
for name in order:
    action = bpy.data.actions[name]
    duration = round(action.frame_range[1] - action.frame_range[0])
    starts[name] = frame
    scene.timeline_markers.new(name.replace('_', ' ').title(), frame=frame)
    for track, original in bindings:
        if name not in original:
            continue
        previous = original[name]
        strip = track.strips.new(name, frame, action)
        strip.action_slot = previous.action_slot
        # A new strip for a shape-key slot can default to a one-frame
        # action. Extending that strip alone loops the first sample.
        strip.action_frame_start = previous.action_frame_start
        strip.action_frame_end = previous.action_frame_end
        strip.repeat = 1
        strip.scale = duration / (previous.action_frame_end - previous.action_frame_start)
        assert abs(strip.frame_end - frame - duration) < .001, (name, strip.frame_end)
        strip.extrapolation = 'NOTHING'
    frame += duration
scene.frame_start, scene.frame_end = 1, frame - 1

studio = bpy.data.collections.new("Portrait lighting")
scene.collection.children.link(studio)
target = Vector((0,0,.987))
for label, location, energy, size, tint in [
    ('Window', (-3.6,-3.5,4.3), 475, 2.6, (1,.965,.935)),
    ('Soft bounce', (2.8,-2.7,2.45), 130, 3.4, (.88,.92,1)),
    ('Gold edge', (1.9,2.7,3.4), 270, 2.3, (1,.85,.71)),
    ('Low fill', (-1.55,-1.4,.38), 25, 1.3, (1,.91,.83))]:
    light = bpy.data.lights.new(label, 'AREA')
    light.energy, light.shape, light.size, light.color = energy, 'DISK', size, tint
    obj = bpy.data.objects.new(label, light)
    studio.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (target - obj.location).to_track_quat('-Z', 'Y').to_euler()
camera = bpy.data.cameras.new('Full figure')
camera.type, camera.ortho_scale = 'ORTHO', 2.2
view = bpy.data.objects.new('Full figure', camera)
studio.objects.link(view)
scene.camera = view
view.location = (0, -7, 1.17)
view.rotation_euler = (target - view.location).to_track_quat('-Z', 'Y').to_euler()
scene.world = bpy.data.worlds.new("Soft daylight")
scene.world.color = (.32,.34,.4)
scene.render.engine = 'CYCLES'
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 880
scene.render.resolution_percentage = 100
scene.render.image_settings.color_mode = 'RGBA'
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.view_settings.view_transform = 'Khronos PBR Neutral'
scene.render.filepath = '//Portrait.png'
scene.frame_set(1)
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active = skeleton
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        space = area.spaces.active
        space.overlay.show_overlays = False
        space.shading.type = 'MATERIAL'
        space.shading.use_scene_world = True
        space.shading.use_scene_lights = True
        space.region_3d.view_perspective = 'ORTHO'
        space.region_3d.view_rotation = Euler((pi/2,0,0)).to_quaternion()
        space.region_3d.view_location = target
        space.region_3d.view_distance = 3.02
assert len(bindings) > 10
print('Bindings', len(bindings), 'markers', starts)
bpy.context.preferences.filepaths.save_version = 0
project = out / 'Bal Ganesh - Motion.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(project), compress=True)
bpy.ops.wm.open_mainfile(filepath=str(project), load_ui=False)
scene = bpy.context.scene
def joint_location(frame, name):
    scene.frame_set(frame)
    arm = next(o for o in scene.objects if o.type == 'ARMATURE')
    return arm.matrix_world @ arm.pose.bones[name].head
assert joint_location(1,'Waist').z - joint_location(starts['sitting']+5,'Waist').z > .35
assert (joint_location(starts['walking'],'KneeL') - joint_location(starts['walking']+14,'KneeL')).length > .08
blink = [obj.data.shape_keys for obj in scene.objects if obj.type == 'MESH' and 'Blink' in obj.name]
assert blink
for name, offset, closed in [('idle', 0, False), ('idle', 58, True), ('bow', 33, True),
                              ('sleep', 24, True), ('wake', 35, False)]:
    scene.frame_set(starts[name] + offset)
    assert all((key.key_blocks[1].value > .8) == closed for key in blink), (name, offset)
scene.frame_set(1)
scene.render.filepath = str(out / 'Portrait.png')
bpy.ops.render.render(write_still=True)
print("Verified", project, scene.frame_end)
