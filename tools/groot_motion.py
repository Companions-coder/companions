"""Baby Groot's performance rig. Z up, -Y toward the viewer, 24 fps."""
from math import sin, cos, tau, pi, sqrt, radians
import bpy
import numpy as np
from mathutils import Vector as V, Euler, Quaternion

clips={"idle":144,"walking":22,"wave":76,"curious":72,"gift":94,
       "dance":126,"freeze_dance":117,"leaf_dance":108,"curtsy":108,
       "serenade":124,"hug":102,"tantrum":202,"lounge":166,
       "sit_down":24,"sitting":96,"stand_up":24,
       "sleep_enter":74,"sleep":120,"wake":76}
SIDES=(("L",1),("R",-1))


def ease(t):
    x=max(0,min(1,t))
    return x*x*(3-2*x)


def window(t,a,b,c,d):
    return ease((t-a)/(b-a))*(1-ease((t-c)/(d-c)))


def rot(x=0,y=0,z=0):
    return Euler(tuple(map(radians,(x,y,z))),'XYZ').to_quaternion()


def between(a,b,t):
    return a+(b-a)*t


def arc(t,keys):
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if t<=b:
            return between(x,y,ease((t-a)/(b-a)))
    return keys[-1][1]


def turn_to(v,d):
    return v.rotation_difference(V(d))


class Rig:
    def __init__(self,objects,rest,mesh):
        self.objects=objects
        self.rest=rest
        self.fists={}
        for k,_ in SIDES:
            hand="Hand"+k
            fist=next(o for o in objects[hand].children if o.type=="MESH")
            self.fists[hand]=np.asarray([v.co[:] for v in fist.data.shape_keys.key_blocks["Fist"].data],
                                       dtype=np.float32)
        self.lengths=[self.link(a+"L",b+"L").length for a,b in [("Thigh","Knee"),("Knee","Foot")]]
        self.surfaces={part:np.asarray(verts,dtype=np.float32) for part,(verts,*_) in mesh.items()
                       if not part.startswith(("Bloom","Canopy","Gift","Smile","Blink","Brow"))}
        self.soles={k:mesh["Foot"+k][0] for k,_ in SIDES}

    def link(self,a,b):
        return self.rest[b]-self.rest[a]

    def contact(self,pose):
        # Only used when the elbows, belly or knees take over from the soles.
        # Recompute after posing, so the hands can rotate without sinking.
        transforms={}
        low=1
        for name,obj in self.objects.items():
            if name=="Root":
                transforms[name]=(V(),Quaternion())
                continue
            parent=obj.parent.name
            pos,orientation=transforms[parent]
            dp=pose.center if name=="Hips" else self.link(parent,name)
            c=pos+orientation@dp
            q=orientation@pose.q.get(name,Quaternion())
            transforms[name]=c,q
            if name in self.surfaces:
                points=self.surfaces[name]
                if name in self.fists:
                    weight=pose.fx.get("Fist"+name[-1],0)
                    points=points*(1-weight)+self.fists[name]*weight
                z=np.asarray(q.to_matrix()[2],dtype=np.float32)
                low=min(low,c.z+float((points@z).min()))
        pose.center.z-=low


class Pose:
    def __init__(self,rig,name,frame):
        self.rig=rig
        self.q={"Root":rot(),"Hips":rot()}
        self.center=V((0,0,.627))
        self.fx={}
        self.scale={}
        self.name=name
        self.frame=frame
        self.t=t=frame/clips[name]
        self.p=p=t*tau
        self.envelope=window(t,.015,.215,.785,.985)
        self.seat=1. if name=="sitting" else 0.
        if name in ("sit_down","stand_up"):
            self.seat=ease(t if name=="sit_down" else 1-t)
        self.breath=sin(2*p) if name=="idle" else sin(p) if name in ("sleep","sitting") else 0
        self.steps={k:[.139*s,0,0,0,s*5,.097*s] for k,s in SIDES}
        self.blink=0
        self.squint=0
        self.grin=0
        self.brow=0
        self.prone=0
        self.stand()
        if name in ("wave","dance","leaf_dance","curtsy","serenade","hug","freeze_dance","tantrum"):
            getattr(self,name)()
        if name in ("sleep_enter","sleep","wake","lounge"):
            self.resting()
        self.legs()
        if self.prone:
            self.lower()
        for k,s in SIDES:
            self.q["Brow"+k]=rot(0,-s*self.brow,0)
            self.fx["Blink"+k]=self.blink
            self.fx["Squint"+k]=self.squint*(1-self.blink)
        self.fx["Smile"]=self.grin

    def arm(self,k,a,b,c,w=1):
        for joint,angles in zip(("Arm","Elbow","Hand"),(a,b,c)):
            key=joint+k
            prev=self.q.get(key,rot())
            self.q[key]=prev.slerp(rot(*angles),w)

    def spine(self,chest,neck,head,w=1):
        for key,angles in zip(("Chest","Neck","Head"),(chest,neck,head)):
            self.q[key]=self.q.get(key,rot()).slerp(rot(*angles),w)

    def stand(self):
        t,p,b,g=self.t,self.p,self.breath,self.envelope
        seat=self.seat
        walk=self.name=="walking"
        idle=self.name=="idle"
        sway=sin(p)
        reach=g if self.name=="gift" else 0
        tilt=g if self.name=="curious" else 0
        turn=window(t,.24,.44,.53,.715)*tilt
        nod=window(t,.56,.65,.66,.80)*reach
        h=window(t,.25,.42,.6,.81) if idle else 0
        self.grin=max(reach*.61,tilt*.35,.19*h)
        self.center.x=.012*sway*idle+.011*b*seat-.017*reach
        self.center.y=.094*seat
        self.center.z=between(.627-.011*tilt,.109,seat)
        if walk:
            self.center.x=-.023*sway
            self.center.z=.598-.014*cos(2*p)
        for when in {"idle":[38,107],"wave":[10,59],"curious":[29,52],"gift":[61],
                     "dance":[29,88],"sitting":[57],"sit_down":[10],"hug":[26],
                     "serenade":[23],"curtsy":[18,82],"leaf_dance":[21,60,90],
                     "freeze_dance":[13,58,94]}.get(self.name,[]):
            self.blink=max(self.blink,window(self.frame,when-2,when,when+.2,when+2.8))
        chest=(2.1+b*.96+5*walk+10*reach+8*tilt+14*sin(seat*pi)-4*seat,
               1.4*b+4*h,4*sway*walk+17*reach-6*turn)
        pitch=-3+1.55*b+6*h-10*reach+14*nod-8*tilt+8*turn-5*walk+4*sin(2*p)*walk
        bank=3+.83*b+4*h-6*reach+tilt*18-29*turn+2*sway*walk-5*seat
        yaw=-4+13*h-14*reach-13*tilt+27*turn-4*walk*sway
        self.spine(chest,(pitch*.27,bank*.24,yaw*.26),(pitch*.73,bank*.76,yaw*.74))
        if reach:
            self.scale["Gift"]=window(t,.22,.39,.685,.805)
        for k,s in SIDES:
            a=(t+(0 if s==1 else .5))%1
            forward=.166*((1-4*a) if a<.5 else -cos(tau*(a-.5))) if walk else 0
            up=.084*sin(tau*a)**2 if walk and a>.5 else 0
            theta=10*sin(tau*(a-.5))*sin(2*tau*(a-.5)) if walk and a>.5 else 0
            self.steps[k]=[s*(.139+.05*seat),-forward-.347*seat**2,up,
                           theta-42*seat,s*(5+11*seat),s*(.097+.18*seat)]
            give=reach if s==-1 else 0
            swing=cos(p)*s*walk
            inspect=tilt if s==1 else 0
            self.arm(k,(-2+25*swing-51*give-11*seat-12*inspect,
                        s*(7+b*.85+7*give+3*inspect+9*seat),-s*(2+7*give)),
                     (-4-10*abs(swing)-50*give-22*seat-31*inspect+5*b,
                      -s*(2-12*seat),s*12*give),
                     (-6*give-12*inspect+6*seat,0,s*24*give))
            forearm=self.q["Chest"]@self.q["Arm"+k]@self.q["Elbow"+k]
            if give:
                self.q["Hand"+k]=self.q["Hand"+k].slerp(forearm.inverted()@rot(-116,0,-9),give)
            if seat:
                self.q["Hand"+k]=self.q["Hand"+k].slerp(forearm.inverted()@rot(-35,19*s,-11*s),seat)

    def legs(self):
        # Two-link IK with an independently positioned pole for each knee.
        lengths=self.rig.lengths
        pinned={}
        for k,s in SIDES:
            x,y,up,pitch,turn,pole=self.steps[k]
            qf=rot(pitch,0,turn)
            level=-min((qf@v).z for v in self.rig.soles[k])
            toe=V((x,y,level+up))
            pinned[k]=toe,qf
            hip=self.center+V((s*.106,0,-.004))
            d2=(sum(lengths)-.0005)**2-(toe.x-hip.x)**2-(toe.y-hip.y)**2
            self.center.z=min(self.center.z,toe.z+.004+sqrt(max(0,d2)))
        for k,s in SIDES:
            thigh,knee,foot=["Thigh"+k,"Knee"+k,"Foot"+k]
            hip=self.center+V((s*.106,0,-.004))
            toe,qf=pinned[k]
            delta=toe-hip
            d=delta.length
            axis=delta.normalized()
            pole=V((self.steps[k][-1],-1,.81*self.seat))
            pole=(pole-axis*pole.dot(axis)).normalized()
            proj=(lengths[0]**2-lengths[1]**2+d*d)/(2*d)
            mid=hip+proj*axis+sqrt(max(0,lengths[0]**2-proj*proj))*pole
            qa=turn_to(self.rig.link(thigh,knee),mid-hip)
            qb=turn_to(self.rig.link(knee,foot),toe-mid)
            self.q[thigh]=qa
            self.q[knee]=qa.inverted()@qb
            self.q[foot]=qb.inverted()@qf

    def wave(self):
        t,p,g=self.t,self.p,self.envelope
        self.grin=.98*g
        self.center.x=.021*g
        step=window(t,.01,.184,.81,.97)
        self.steps["R"][0]-=.076*step
        self.steps["L"][0]+=.056*step
        self.steps["L"][1]-=.085*step
        self.spine((1,-2,5),(-1,1,-4),(-1,6,-2),g)
        self.arm("R",(-4,-5,5),(-5,-4,0),(-9,3,-22),g)
        swing=sin(3*p-.78)
        # Lift the elbow first. Then spread the fingers and wave toward us.
        self.arm("L",(-14,-79,-6),(-6,-53+7*swing,1),(0,0,0),g)
        raised=rot(1,-2,5)@rot(-14,-79,-6)@rot(-6,-53+7*swing,1)
        palm=rot(0,11+18*swing,0)@rot(176,0,46)
        self.q["HandL"]=rot().slerp(raised.inverted()@palm,window(t,.048,.24,.79,.949))
        self.fx["SpreadL"]=g
        self.fx["SpreadR"]=.6*g

    def dance(self):
        t,p,g=self.t,self.p,self.envelope
        a=window(t,.09,.235,.349,.48)
        b=window(t,.51,.65,.762,.9)
        lean=a-b
        beat=sin(p*4)
        self.grin=g*(.84+.14*beat)
        self.center.x=-.029*lean
        self.center.z-=g*(.035-.024*beat)
        self.spine((3,25*lean+5*sin(2*p),-8*lean),(-1,-5*lean,4*lean),(-5,-10*lean,6*lean),g)
        for k,s in SIDES:
            kick=a if s==-1 else b
            support=b if s==-1 else a
            self.steps[k]=[s*(.139+.258*kick-.069*support),-.264*kick,.265*kick,
                           -37*kick,s*(5+27*kick),s*(.13+.56*kick)]
            # Shoulder rotation is relative to the banked trunk. The planted
            # side cups its palm while the opposite hand opens above the elbow.
            arm=-s*(48+6*beat)-4*lean
            self.arm(k,(-10,arm,-7*s),(-6,-s*(75+6*cos(4*p)),4*s),
                     (9,-s*(11+7*beat),s*43),g)
            raised=rot(3,25*lean+5*sin(2*p),-8*lean)@rot(-10,arm,-7*s)@rot(-6,-s*(75+6*cos(4*p)),4*s)
            palm=rot(0,s*(12+24*support+4*sin(4*p)),0)@rot(170,0,46*s)
            self.q["Hand"+k]=rot().slerp(raised.inverted()@palm,g)
            self.fx["Spread"+k]=g*.95

    def freeze_dance(self):
        t,p,g=self.t,self.p,self.envelope
        freeze=window(t,.29,.38,.59,.66)
        peek=window(t,.31,.402,.542,.62)
        sway=sin(3*p)*g*(1-freeze)
        self.grin=g*(1-freeze)*.95
        self.center.x=.053*sway
        self.center.z-=.047*g*(1-freeze)*(.5+.5*cos(p*6))
        self.spine((1,16*sway,8*sway),(-4,3*sway,10*peek),(-3,7*sway-8*peek,36*peek),g)
        for k,s in SIDES:
            self.arm(k,(-15+17*s*sway,s*(7-(27+18*s*sway)*(1-freeze)),6*s),
                     (-12-22*(1-freeze),-s*34*(1-freeze),0),(0,8*sway,s*19),g)
            self.fx["Spread"+k]=g*(1-freeze)*.8

    def hug(self):
        t,p,g=self.t,self.p,self.envelope
        reach=window(t,.03,.16,.285,.38)
        cuddle=window(t,.28,.437,.705,.863)
        self.grin=g*(.44+.47*cuddle)
        self.blink=max(self.blink,window(t,.415,.491,.641,.733))
        self.center.z-=.035*cuddle
        self.spine((5+6*reach+4*cuddle,6*sin(2*p),8*reach),(-3,-3,0),
                   (1+9*cuddle,-15*cuddle,-6*reach),g)
        for k,s in SIDES:
            self.arm(k,(-47,-s*31,-s*6),(-25,-s*12,5*s),(-9,4*s,29*s),g)
            if s==-1:
                self.arm(k,(-66,-11,-9),(-54,19,17),(-7,0,6),reach)
            self.arm(k,(-55,s*14,-s*25),(-50,20*s,-s*27),(-9,6*s,-s*29),cuddle)
            self.fx["Spread"+k]=.66*g*(1-cuddle)
            self.fx["Fist"+k]=cuddle*.26

    def outfit(self,long):
        t=self.t
        for part in ("Canopy","BloomCollar","BloomSkirt","BloomGown",
                     "BloomCuffL","BloomCuffR","BloomBootL","BloomBootR","BloomSleeveL","BloomSleeveR"):
            if long and part.startswith(("BloomSkirt","BloomBoot")) or not long and part.startswith(("BloomGown","BloomSleeve")):
                continue
            delay=.055 if part=="Canopy" else .025 if part=="BloomCollar" else 0
            self.scale[part]=window(t,.024+delay,.17+delay,.82-delay,.98-delay)

    def leaf_dance(self):
        self.outfit(False)
        t,p,g=self.t,self.p,self.envelope
        left=window(t,.11,.208,.329,.46)
        right=window(t,.49,.61,.717,.87)
        bank=left-right
        self.center.x=-.079*bank
        self.center.z-=.046*g
        self.grin=g*(.94+.05*sin(4*p))
        self.blink=max(self.blink,window(t,.44,.479,.52,.565))
        self.spine((4,-13*bank,-11*bank),(0,-5*bank,4*bank),(-5,-11*bank,9*bank),g)
        for k,s in SIDES:
            tap=left if s==1 else right
            self.steps[k]=[s*(.139+.05*g-.061*tap),-.072*tap,.078*tap,14*tap,
                           s*(6+32*tap),s*(.14-.72*tap)]
            self.arm(k,(-5,-s*(43+25*s*bank),s*4),(-3,-s*21,8*s),
                     (0,-s*6,46*s),g)
            self.fx["Spread"+k]=g

    def curtsy(self):
        self.outfit(True)
        t,p,g=self.t,self.p,self.envelope
        dip=window(t,.27,.42,.563,.722)
        lean=window(t,.12,.31,.59,.745)
        self.center.z-=.082*dip
        self.center.x=-.043*lean
        self.grin=g*(.31+.21*lean)
        self.spine((4+10*dip,-9*lean,-5*lean),(3,-7*lean,0),
                   (-1,-15*lean+5*sin(p*2),11*lean),g)
        self.blink=max(self.blink,window(t,.62,.65,.67,.72))
        self.hem(dip)

    def serenade(self):
        self.outfit(True)
        t,p,g=self.t,self.p,self.envelope
        song=window(t,.183,.347,.678,.812)
        self.grin=.54*g*(1-song)
        self.fx["Round"]=song*(.87+.13*sin(5*p))
        self.blink=window(t,.244,.326,.69,.759)
        self.brow=-8*song
        self.spine((-2-4*song,6*song,-6),(-3,6*song,3),(-8*song,7+9*sin(p*1.2-1),10),g)
        self.hem(0)

    def hem(self,dip):
        for k,s in SIDES:
            self.arm(k,(-8,-s*(16+2*dip),s*9),(-21,19*s,0),
                     (-18,27*s,24*s),self.envelope)
            self.fx["Spread"+k]=self.envelope*.72
        # Keep the hem just clear of the desktop as the knees flex.
        self.scale["Hem"]=(1+.06*dip,1+.06*dip,.984-.105*dip)

    def tantrum(self):
        # Seconds measured from the 30 fps reference. A final recovery
        # brings him back into the current desktop mode.
        sec=self.frame/24
        wind=window(sec,0,.45,5.87,6.18)
        stamp=window(sec,.58,.89,3.89,4.31)
        protest=window(sec,.584,.875,4.974,5.39)
        wail=window(sec,4.02,4.39,5.61,5.97)
        shake=sin(tau*(sec-.75)*2.37)*stamp
        turn=window(sec,2.22,3.54,6,6.53)
        self.squint=.85*wind
        self.brow=22*wind
        self.blink=max(.71*stamp,window(sec,6,6.22,7.2,7.48))
        yell=protest*(.84+.16*sin(tau*sec*3.24))
        self.fx["Shout"]=yell
        self.fx["Pout"]=wind*(1-yell)
        pitch=arc(sec,[(0,0),(.44,-21),(.84,4),(1.22,14),(2.12,1),
                       (3.04,21),(3.88,8),(4.58,-15),(5.2,-39),(5.92,-39),(6.35,0)])
        self.q["Root"]=rot(z=17*wind+46*turn)
        self.spine((4+8*stamp-10*wail,4*shake,-4*wind),
                   (.25*pitch,2*shake,8*shake),(.75*pitch,6*shake,26*shake-10*turn),wind)
        self.center.z-=stamp*(.047+.024*cos(2*pi*sec*3.1))
        self.center.x=.033*stamp*sin(tau*sec*1.55)
        for k,s in SIDES:
            phase=tau*sec*1.55+s*pi*.5
            lift=max(0,sin(phase))**1.45*stamp
            self.steps[k]=[s*.139,-.071*lift,.138*lift,18*lift,
                           s*(7+11*lift),s*.25]
            toss=protest*(.55+.45*sin(phase-.29))
            self.arm(k,(4-39*toss,-s*(6+18*toss),s*6),
                     (-8-52*toss-18*stamp,7*s,0),(-5,6*s,19*s),wind)
            self.fx["Fist"+k]=wind*.98
        self.prone=window(sec,5.925,6.44,7.01,8.27)


    def resting(self):
        t=self.t
        if self.name=="lounge":
            self.prone=window(t,.035,.345,.681,.98)
            self.grin=.84*self.prone
            self.blink=window(t,.45,.466,.48,.499)
        elif self.name=="sleep_enter":
            self.prone=ease(t/.74)
            self.grin=window(t,.42,.62,.675,.822)*.71
            self.blink=window(t,.37,.41,.45,.496)+ease((t-.682)/.218)
        elif self.name=="wake":
            self.prone=1-ease((t-.255)/.72)
            self.blink=1-ease((t-.05)/.14)+window(t,.287,.313,.33,.361)
            self.fx["Round"]=window(t,.11,.19,.251,.322)
            self.grin=.79*window(t,.45,.68,.764,.939)
        else:
            self.prone=1
            self.blink=1

    def lower(self):
        # Roll forward from a kneel, put the forearms down first, then settle
        # onto the belly. The far palm supports the cheek as the feet swing.
        u=self.prone
        flop=self.name=="tantrum"
        breathe=self.breath
        lead=ease(u/.64)
        settle=ease((u-.28)/.72)
        bend=sin(u*pi)
        wiggle=sin(self.p*3) if self.name=="lounge" else .24*breathe
        yaw=82 if flop else 64
        self.q["Root"]=self.q["Root"].slerp(rot(z=yaw),u)
        self.center.x=-.093*u
        self.center.y=(.345 if flop else .129)*u
        hip=(92 if not flop else 91)*u
        self.q["Hips"]=rot(hip)
        body=(90 if flop else 71+.52*breathe)*u+10*bend
        self.q["Chest"]=rot(body-hip)
        for k,s in SIDES:
            # World pitch of thigh and shin. Keep knees flexed on the way down.
            thigh=between(-26 if not flop else 46,90,settle if not flop else u)
            shin=(90 if flop else 144+s*(21+11*wiggle))*lead+9*bend
            toe=shin+((8+10*s) if not flop else -3)*u
            a=rot((thigh-hip),s*5*settle,0)
            b=rot(shin-hip,s*10*settle,0)
            self.q["Thigh"+k]=self.q["Thigh"+k].slerp(a,lead)
            self.q["Knee"+k]=self.q["Knee"+k].slerp(a.inverted()@b,lead)
            self.q["Foot"+k]=self.q["Foot"+k].slerp(b.inverted()@rot(toe-hip,s*14*u,s*6*u),lead)
        neck=rot(87 if flop else 27,0,-12 if not flop else 0)
        head=rot(82,0,yaw-14) if flop else rot(7+7*self.blink,26+4*self.blink,15-3*wiggle)
        self.q["Neck"]=self.q["Neck"].slerp(rot(90 if flop else 71).inverted()@neck,u)
        self.q["Head"]=self.q["Head"].slerp(neck.inverted()@rot(z=-yaw)@head,u)
        for k,s in SIDES:
            if flop:
                upper=turn_to(self.rig.link("Arm"+k,"Elbow"+k),(.043*s,.222,-.035))
                lower=turn_to(self.rig.link("Elbow"+k,"Hand"+k),(-.016*s,.23,-.04))
                hand=rot(92,0,0)
            elif s==1:
                upper=turn_to(self.rig.link("ArmL","ElbowL"),(-.059,-.079,-.207))
                lower=turn_to(self.rig.link("ElbowL","HandL"),(-.011,-.146,.188))
                hand=rot(z=-yaw)@rot(180,-5,0)
            else:
                upper=turn_to(self.rig.link("ArmR","ElbowR"),(-.084,-.121,-.174))
                lower=turn_to(self.rig.link("ElbowR","HandR"),(.061,-.217,-.021))
                hand=rot(-81,0,16)
            for key,goal in [("Arm",rot(90 if flop else 71).inverted()@upper),
                             ("Elbow",upper.inverted()@lower),("Hand",lower.inverted()@hand)]:
                self.q[key+k]=self.q[key+k].slerp(goal,lead if key=="Arm" else u)
            self.fx["Fist"+k]=(.28 if s==-1 else .48)*u
        self.rig.contact(self)


def animate(scene,objects,shapes,rest,mesh,options):
    rig=Rig(objects,rest,mesh)
    targets=list(dict.fromkeys([*objects.values(),*(key.id_data for key in shapes.values())]))
    # The glTF exporter can leave a shape-key mesh offset in the scene.
    # Restore both the pivots and their surfaces for the editable timeline.
    bases={obj:obj.matrix_basis.copy() for obj in scene.objects}
    for name,frames in clips.items():
        print("Animating",name,flush=True)
        for frame in range(frames+1):
            pose=Pose(rig,name,frame)
            def key(obj,path,value):
                setattr(obj,path,value)
                obj.keyframe_insert(data_path=path,frame=frame+1)
            for label,q in pose.q.items():
                obj=objects[label]
                obj.rotation_mode='QUATERNION'
                if obj.rotation_quaternion.dot(q)<0:
                    q.negate()
                key(obj,"rotation_quaternion",q)
            key(objects["Hips"],"location",pose.center)
            for label,shape in shapes.items():
                key(shape,"value",pose.fx.get(label,0))
            for label,obj in objects.items():
                if label.startswith(("Bloom","Canopy","Gift")):
                    size=max(.00001,pose.scale.get(label,0))
                    factor=pose.scale.get("Hem",(1,1,1)) if label=="BloomGown" else (1,1,1)
                    key(obj,"scale",tuple(size*x for x in factor))

        for target in targets:
            track(target,name)
    scene.frame_end=clips["idle"]+1
    scene.frame_set(1)
    result=bpy.ops.export_scene.gltf(**options,export_animation_mode="NLA_TRACKS",
        export_anim_slide_to_zero=True,export_frame_range=False,export_current_frame=True,
        export_optimize_animation_keep_anim_object=True,export_yup=True)
    if result!={"FINISHED"}:
        raise RuntimeError(result)
    start=1
    for name,frames in clips.items():
        scene.timeline_markers.new(name,frame=start)
        for target in targets:
            if not target.animation_data:
                continue
            channel=target.animation_data.nla_tracks[name]
            channel.strips[0].frame_start_ui=start
            channel.mute=False
        start+=frames+1
    scene.frame_end=start-1
    for obj,matrix in bases.items():
        obj.matrix_basis=matrix
    scene.frame_set(1)
    for obj in bases:
        if obj.type=="MESH" and obj.parent:
            assert obj.location.length<.00001, obj.name


def track(target,name):
    if not target.animation_data:
        return
    data=target.animation_data
    action=data.action
    action.name=name+" / "+target.name
    data.action=None
    channel=data.nla_tracks.new()
    channel.name=name
    strip=channel.strips.new(name,1,action)
    strip.extrapolation="NOTHING"
    channel.mute=name!="idle"
