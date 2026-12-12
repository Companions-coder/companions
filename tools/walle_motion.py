"""WALL·E mechanical poses. Units are Blender units, degrees and 30 fps frames."""
from math import radians, tau
import bpy


def poses():
    # Arm pairs are viewer left/right. Pitch is positive down, roll clockwise.
    neutral={}
    folded=dict(neck=42,post=-22,retract=.115,pitch=0,tilt=0,eyes=-10,arm=(1,1),
                spread=(0,0),reach=.724,wrist=(42,42),turn=63,twist=0,jaw=1)
    parked=dict(neck=42,post=-5,retract=.258,pitch=-3,tilt=0,yaw=0,eyes=2,
                arm=(-7.5,-7.5),spread=(0,0),reach=.661,wrist=(103.5,103.5),turn=0,
                twist=0,jaw=2,stow=1)
    asleep=dict(parked,lids=1)
    drowsy=dict(neck=23,post=-8,pitch=10,eyes=7,yaw=0,tilt=0,arm=(-3,-3),
                spread=(0,0),reach=.79,wrist=(70,70),turn=8,twist=0,jaw=0,lids=.36)
    sit=dict(neck=9,post=-34,pitch=-6,eyes=9,arm=(10,10),reach=.797,turn=34,twist=8)
    hello=dict(arm=(9,-29),spread=(3,14),wrist=(22,-38),tilt=9,yaw=13,
               turn=17,twist=-3,eyes=2,jaw=-32)
    hold=dict(arm=(2,2),spread=(-3,-3),reach=1.067,turn=61,twist=7,wrist=(0,0),
              pitch=26,neck=7,post=9,yaw=4,tilt=-5,eyes=5,jaw=-8,boot_y=-.913)
    lift=dict(hold,arm=(-2,-2),pitch=15,neck=2,post=5,yaw=7,tilt=12,eyes=-1,
              boot_z=1.15,sprout=-7)
    down=dict(hold,arm=(14,14),pitch=32,neck=10,post=12,wrist=(28,28),
              hatch=90,boot_y=-.865,boot_z=.61)
    open_door=dict(down,arm=(11,11),pitch=34,turn=36,boot_y=-.17,boot_z=.535)
    press=dict(down,reach=1.025,arm=(12,12),turn=52,wrist=(25,25),boot_y=.206,boot_z=.535,
               bale_y=-.835,bale_z=.672)
    carry=dict(press,arm=(2,2),reach=1.1,turn=61,wrist=(2,2),bale_y=-.912,bale_z=1.08,
               tilt=6,pitch=19,hatch=0,neck=2,post=4)
    close=dict(open_door,boot_y=.206,bale_y=-.16)
    load=dict(close,bale_y=-.836,arm=(10,10),pitch=26)
    lifted=dict(tilt=9,eyes=-4,pitch=13,post=12,arm=(12,11),
                spread=(12,12),wrist=(34,36),turn=7,jaw=-32,rock=-3,bank=3)
    settle=dict(tilt=-2,eyes=9,pitch=8,arm=(1,1),neck=8,post=4,rise=-.035)
    return {
        "idle":[(0,neutral),(34,dict(neck=3,post=4,pitch=1,tilt=-5,yaw=-4,arm=(10,1))),
                (66,dict(neck=-2,post=1,pitch=-2,tilt=0,yaw=-8,eyes=1,jaw=-13)),
                (96,dict(tilt=5,pitch=1,yaw=7,eyes=7,arm=(11,-4))),
                (132,dict(tilt=3,pitch=2,yaw=6)),(162,neutral)],
        "walking":[(i,dict(neck=3*a,post=2*a,pitch=2*a,tilt=4*a,eyes=5,
                           arm=(5+3*a,5-3*a),wrist=(17,17),spread=(2,2),turn=18,twist=9,
                           rise=.009*a,rock=.65*a,yaw=yaw))
                   for i,a,yaw in [(0,0,0),(12,1,0),(24,0,-6),(36,-1,-5),(48,0,0),
                                   (60,1,4),(72,0,6),(84,-1,1),(96,0,0)]],
        "sitting":[(0,sit),(38,dict(sit,post=-31,tilt=6,yaw=11,eyes=2)),
                   (74,dict(sit,neck=12,tilt=1,yaw=5,pitch=3)),(112,sit)],
        "wave":[(0,neutral),(9,dict(pitch=7,tilt=-2,arm=(7,10),jaw=-5)),
                (23,hello),(32,dict(hello,tilt=4,spread=(3,5),turn=36,wrist=(22,-56),jaw=-5)),
                (41,dict(hello,yaw=4,tilt=-8,spread=(3,16),turn=0,wrist=(22,-31),jaw=-37)),
                (50,dict(hello,spread=(3,5),turn=34,wrist=(22,-56),jaw=-5)),
                (60,dict(hello,yaw=2,turn=7,tilt=-6)),(83,neutral)],
        "focus":[(0,neutral),(12,dict(tilt=1,pitch=3,yaw=-9,eyes=0)),
                 (27,dict(yaw=-32,pitch=11,neck=9,post=16,tilt=14,eyes=10,focus=6)),
                 (43,dict(yaw=-30,pitch=10,neck=10,post=18,tilt=17,eyes=3,focus=8)),
                 (54,dict(yaw=8,tilt=-11,neck=-3,post=-12,pitch=-6,eyes=-3,arm=(-3,-6))),
                 (70,dict(yaw=15,tilt=-14,neck=5,post=7,pitch=4,eyes=11,focus=5)),(91,neutral)],
        "tuck":[(0,neutral),(9,dict(tilt=0,eyes=-6,pitch=-9,arm=(-6,-6))),
                (25,folded),(38,folded),(53,dict(folded,post=-17,retract=.032,yaw=-16,tilt=8,eyes=-4)),
                (66,dict(folded,post=-17,retract=.03,yaw=-12,tilt=9,eyes=-4)),(79,folded),
                (98,dict(tilt=-4,neck=-5,post=1,pitch=-6,eyes=3)),(112,neutral)],
        "seedling":[(0,neutral),(10,dict(pitch=18,neck=5,post=8,eyes=8,arm=(11,11),turn=33)),
                    (23,open_door),(36,down),(52,dict(hold,boot_z=1.053,sprout=7,hatch=89)),
                    (68,lift),(84,dict(lift,pitch=18,tilt=14,sprout=3)),
                    (104,dict(lift,yaw=1,tilt=-10,pitch=12,sprout=-1)),
                    (118,dict(hold,boot_z=1.044,hatch=89)),(135,down),
                    (148,open_door),(161,neutral)],
        "compact":[(0,neutral),(13,dict(close,hatch=0)),(26,close),(38,load),
                   (44,press),(57,dict(carry,hatch=90)),(69,carry),
                   (83,dict(carry,yaw=-9,tilt=-11,neck=5,eyes=1)),
                   (95,dict(carry,hatch=90)),(110,press),(117,load),(128,close),
                   (140,dict(close,hatch=0,rise=-.029,tilt=1)),(147,dict(pitch=4,tilt=2)),
                   (154,dict(rock=2,pitch=8,tilt=-2,rise=-.028,arm=(6,2))),(169,neutral)],
        "picked_up":[(0,lifted),(15,dict(lifted,bank=-3,tilt=-6,yaw=-7,arm=(8,12))),
                     (31,dict(lifted,bank=2,tilt=4,yaw=7)),(48,lifted)],
        "land":[(0,lifted),(5,settle),(12,dict(arm=(1,2),post=-5,tilt=4)),(24,neutral)],
        "jump":[(0,neutral),(10,settle),
                (15,dict(pitch=-9,tilt=1,arm=(-17,-17),rise=.023)),
                (21,dict(pitch=0,tilt=-6,arm=(-24,-24),spread=(13,13),lift=.105)),
                (27,dict(pitch=7,arm=(-8,-8))),(31,settle),
                (37,dict(tilt=-5,post=-4,eyes=1)),(49,neutral)],
        "dance":[(0,neutral)]+[(12*i,dict(rock=2*s,bank=4*s,yaw=17*s,tilt=-11*s,
                    eyes=3+s*5,arm=(-7-17*s,-7+17*s),spread=(10,10),wrist=(-9*s,9*s),
                    post=s*7,neck=3,pitch=1+5*s,turn=9,twist=30,jaw=-30+11*s))
                    for i,s in enumerate((1,.15,-1,-.15,1,-1,1,.1,-1),1)]+[
                    (121,dict(arm=(-24,-24),spread=(13,13),turn=8,tilt=1,eyes=-5,pitch=-8)),
                    (140,neutral)],
        "sleep_enter":[(0,neutral),(10,dict(pitch=10,tilt=3,eyes=8,arm=(9,8),lids=.25)),
                       (20,drowsy),(37,dict(parked,lids=.18)),(44,dict(parked,lids=.31)),
                       (52,asleep)],
        "sleep":[(0,asleep),(48,dict(asleep,pitch=-1,tilt=.7,retract=.252)),(96,asleep)],
        "wake":[(0,asleep),(8,parked),(14,dict(parked,lids=.72)),(19,parked),
                (34,dict(drowsy,pitch=-6,lids=0)),(44,dict(eyes=-5,tilt=0,pitch=-12,
                    arm=(-12,-12),jaw=-26,neck=-5)),(56,neutral)]
    }


def key(obj,frame,path,values):
    setattr(obj,path,values)
    obj.keyframe_insert(data_path=path,frame=frame)


def pose(objects,frame,neck=0,post=0,pitch=-3,tilt=-8,yaw=3,eyes=3,focus=0,
         arm=(12,-2),spread=(4,4),reach=.9,wrist=(23,9),turn=26,twist=21,
         jaw=-24,rise=0,rock=0,bank=0,retract=0,hatch=0,boot_y=-.17,boot_z=.535,sprout=0,bale_y=.131,bale_z=.68,lift=0,
         stow=0,lids=0):
    def rotate(name,x=0,y=0,z=0):
        key(objects[name],frame,"rotation_euler",tuple(map(radians,(x,y,z))))
    def move(name,x,y,z):
        key(objects[name],frame,"location",(x,y,z))
    move("Drive",0,0,lift)
    rotate("Chassis",rock,bank)
    move("Chassis",0,0,.62+rise)
    move("Neck",0,.072,1.258-retract)
    rotate("Neck",neck)
    rotate("Post",post-neck)
    rotate("Head",pitch-post,tilt,yaw)
    for i,(s,label) in enumerate([(-1,'L'),(1,'R')]):
        rotate("Eye"+label,0,s*eyes,-s*focus)
        rotate("Upper"+label,-99*(1-lids))
        rotate("Lower"+label,99*(1-lids))
        move("Glass"+label,0,.027*lids,0)
        move("Arm"+label,s*(.54-.122*stow),.271,1.116)
        rotate("Arm"+label,arm[i],0,s*spread[i])
        move("Reach"+label,-s*.093*stow,-reach,0)
        rotate("Wrist"+label,wrist[i],s*twist,-s*turn)
        rotate("Thumb"+label,jaw)
    rotate("Hatch",hatch)
    move("Planter",0,boot_y,boot_z)
    rotate("Sprout",0,sprout)
    # Keep each prop at full scale throughout its passage through the hatch.
    move("Bale",0,bale_y,bale_z)
    key(objects["Bale"],frame,"scale",(.001 if bale_y>0 else 1.,)*3)
    key(objects["Planter"],frame,"scale",(.001 if boot_y>0 else .96,)*3)


def roll(objects,duration,track,links,wheels,lap):
    for side in 'LR':
        for i in range(links):
            obj=objects[f"Link{side}{i:02d}"]
            for j in range(duration+1):
                phase=i/links+j/duration
                y,z,a=track(phase)
                key(obj,1+j,"location",(0,y,z))
                key(obj,1+j,"rotation_euler",(a+int(phase+1.e-9)*tau,0,0))
        for i,(_,_,r) in enumerate(wheels):
            obj=objects[f"Roller{side}{i}"]
            turns=round(lap/(tau*r))
            for j in range(0,duration+1,4):
                key(obj,1+j,"rotation_euler",(turns*tau*j/duration,0,0))



def park_tracks(objects,clip,duration,track,links,running_gear):
    # As the idlers rise, roll each link onto its new tangent. The contact
    # patch stays level and the castings, rims and wheels keep their dimensions.
    def ease(t):
        t=max(0,min(1,t))
        return t*t*(3-2*t)
    samples=(0,duration) if clip=="sleep" else range(duration+1)
    for j in samples:
        t=1 if clip=="sleep" else j/duration if clip=="sleep_enter" else 1-j/duration
        fold=ease((t-.25)/.48)
        close=ease((t-.42)/.48)
        path,wheels=running_gear(fold)
        f=j+1
        for s,side in [(-1,'L'),(1,'R')]:
            key(objects["Track"+side],f,"location",(s*(.698-.493*close),0,0))
            key(objects["Bogie"+side],f,"scale",(1,1-.47*fold,1+.29*fold))
            key(objects["Foot"+side],f,"scale",(1,1-.51*fold,1))
            key(objects["Tensioner"+side],f,"location",(-s*.147*fold,.048*fold,.312*fold))
            for i,(y,z,_) in enumerate(wheels):
                key(objects[f"Roller{side}{i}"],f,"location",(0,y,z))
            for i in range(links):
                obj=objects[f"Link{side}{i:02d}"]
                y,z,a=track(i/links,path)
                key(obj,f,"location",(0,y,z))
                key(obj,f,"rotation_euler",(a,0,0))


def animate(scene,group,out,track,links,running_gear,lap):
    clips=poses()
    targets=group.objects
    rest={obj:obj.matrix_basis.copy() for obj in targets}
    for name,frames in clips.items():
        for i,values in frames: pose(targets,i+1,**values)
        if name=="walking":
            roll(targets,frames[-1][0],track,links,running_gear(0)[1],lap)
        elif name in ("sleep_enter","sleep","wake"):
            park_tracks(targets,name,frames[-1][0],track,links,running_gear)
        for obj in targets:
            data=obj.animation_data
            if not data or not data.action: continue
            action=data.action
            action.name=f"{name} • {obj.name}"
            if obj.name.startswith(("Link","Roller")):
                for layer in action.layers:
                    for strip in layer.strips:
                        for bag in strip.channelbags:
                            for curve in bag.fcurves:
                                for point in curve.keyframe_points: point.interpolation="LINEAR"
            data.action=None
            channel=data.nla_tracks.new()
            channel.name=name
            strip=channel.strips.new(name,1,action)
            strip.extrapolation="NOTHING"
            channel.mute=name!="idle"
    # Return unanimated parts of the drive to frame zero for the authoring file.
    for side in 'LR':
        for i in range(links):
            obj=targets[f"Link{side}{i:02d}"]
            y,z,a=track(i/links)
            obj.location=(0,y,z)
            obj.rotation_euler.x=a
    scene.frame_end=clips["idle"][-1][0]+1
    scene.frame_set(1)
    for obj in targets: obj.select_set(True)
    result=bpy.ops.export_scene.gltf(
        filepath=str(out/"wall-e.glb"),export_format="GLB",use_selection=True,
        export_animation_mode="NLA_TRACKS",export_anim_slide_to_zero=True,
        export_frame_range=False,export_current_frame=True,export_image_format='JPEG',
        export_jpeg_quality=92,export_optimize_animation_keep_anim_object=True,export_yup=True)
    if result!={"FINISHED"}: raise RuntimeError(result)
    # Export can leave temporary offsets on nested animated objects. Restore
    # the authored local matrices before arranging the editable timeline.
    for obj,basis in rest.items():
        obj.matrix_basis=basis
    # Lay the same NLA strips out in sequence for playback in the .blend.
    # Leave the running gear stationary off-drive.
    start=1
    for name,frames in clips.items():
        scene.timeline_markers.new(name,frame=start)
        for obj in targets:
            if not obj.animation_data: continue
            tr=obj.animation_data.nla_tracks.get(name)
            if tr:
                strip=tr.strips[0]
                strip.frame_start_ui=start
                assert abs(strip.frame_end-start-frames[-1][0])<.01, (name,obj.name,strip.frame_end)
                if (name=="walking" and obj.name.startswith("Link")) or (
                        name=="sleep_enter" and obj.name.startswith(("Track","Roller","Bogie","Foot","Tensioner"))):
                    strip.extrapolation="HOLD"
                tr.mute=False
        start+=frames[-1][0]+1
    for obj in targets: obj.select_set(False)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                area.spaces.active.shading.type='MATERIAL'
    scene.frame_end=start-1
    scene.frame_set(1)
