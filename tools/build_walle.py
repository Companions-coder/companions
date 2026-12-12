"""Build the editable WALL·E model and desktop asset in a clean Blender process.
blender -b --factory-startup -P tools/build_walle.py -- --animate --views
"""
import sys
from pathlib import Path
from math import pi, sin, cos, atan2, asin, hypot, radians, tau
import bpy
import bmesh
from mathutils import Vector, Euler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_eve import ROOT, object_in, material, color, setup_studio
from walle_finish import (maps, YELLOW, DOOR, SILVER, IRON, SOOT, TIRE, BRASS, BONE,
                          RED, WHITE, SHADE, AMBER, BLUE, MUD, CREAM, GREEN)

OUT = ROOT / "models/wall-e"
ART = OUT / "authoring"
CHECK = ROOT / "build/wall-e"
ZERO = (0,0,0)
LENS,IRIS,GLINT,LED,BULB,BLACK,BERRY,LEAF = range(16,24)
SIDES = [(-1,"L"),(1,"R")]


def finish():
    mats=maps()
    for title,hexcode,rough,metal,glow in [
        ('Optical glass','0b0717',.16,.35,0), ('Lens coating','492833',.25,.52,.09),
        ('Square reflection','fff7ed',.16,.04,1.6), ('Solar meter','e2f993',.4,.2,1.1),
        ('Status light','fa3023',.26,.1,.34), ('Gasket','191417',.59,.08,0),
        ('Rose reflection','d0759c',.28,.32,.46), ('Leaf tip','92d636',.36,.05,.17)]:
        mat,shader=material(title,hexcode,rough,metal=metal)
        if glow:
            shader.inputs["Emission Color"].default_value=color(hexcode)
            shader.inputs["Emission Strength"].default_value=glow
        mats.append(mat)
    return mats


def node(name,parent=None,loc=ZERO,angles=ZERO):
    o=object_in(group,name,None,parent,loc)
    o.rotation_euler=tuple(map(radians,angles))
    return o


class Part:
    """Accumulate machined solids in one local mesh per rigid assembly."""
    def __init__(self,parent,name):
        self.parent=parent
        self.name=name
        self.verts=[]; self.faces=[]; self.uv=[]; self.props=[]
        self.ids=[]

    def solid(self,pts,faces,k,c,w=0,rot=ZERO,curved=False):
        bm=bmesh.new()
        vs=[bm.verts.new(p) for p in pts]
        for f in faces: bm.faces.new([vs[i] for i in f])
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        if w:
            bmesh.ops.bevel(bm,geom=list(bm.edges),offset=w,segments=2 if w>.006 else 1,
                            affect='EDGES',profile=.5,clamp_overlap=True)
        bm.normal_update()
        bm.verts.index_update()
        idx=k-13 if k>=16 else 2 if k==TIRE else 1 if k in (SILVER,IRON,BRASS,MUD) else 0
        if self.name=='Tread casting': idx=0
        if idx not in self.ids: self.ids.append(idx)
        slot=self.ids.index(idx)
        m=Euler(tuple(map(radians,rot))).to_matrix()
        base=len(self.verts)
        lo=[min(p[i] for p in pts) for i in range(3)]
        dim=[max(.0001,max(p[i] for p in pts)-lo[i]) for i in range(3)]
        self.verts.extend(m@v.co+Vector(c) for v in bm.verts)
        for f in bm.faces:
            self.faces.append(tuple(v.index+base for v in f.verts))
            self.props.append((slot,curved and len(f.verts)<=4))
            axis=max(range(3),key=lambda i:abs(f.normal[i]))
            a,b=[i for i in range(3) if i!=axis]
            for v in f.verts:
                u=(v.co[a]-lo[a])/dim[a]; t=(v.co[b]-lo[b])/dim[b]
                if max(dim)<.088:
                    u=.26+.5*u; t=.24+.48*t
                self.uv.extend(((k%4+.008+.984*u)*.25, (k%16//4+.008+.984*t)*.25))
        bm.free()

    def prism(self,c,profile,d,k,axis="Y",w=0,rot=ZERO,curved=False):
        n=len(profile)
        pts=[(t,a,b) if axis=="X" else (a,t,b) if axis=="Y" else (a,b,t)
             for t in [-d/2,d/2] for a,b in profile]
        faces=[range(n),range(n,2*n)]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        self.solid(pts,faces,k,c,w,rot,curved)

    def box(self,c,size,k,w=0,rot=ZERO):
        x,y,z=[v/2 for v in size]
        self.prism(c,[(-x,-z),(x,-z),(x,z),(-x,z)],2*y,k,'Y',w,rot)

    def cyl(self,c,r,d,k,axis='Y',n=24,w=0,rot=ZERO):
        self.prism(c,[(r*cos(i*tau/n),r*sin(i*tau/n)) for i in range(n)],d,k,axis,w,rot,n>10)

    def ball(self,c,size,k,n=20,rows=10,rot=ZERO):
        pts=[(0,0,-size[2])]
        for j in range(1,rows):
            a=j*pi/rows-pi/2
            pts.extend((size[0]*cos(a)*cos(i*tau/n),size[1]*cos(a)*sin(i*tau/n),size[2]*sin(a)) for i in range(n))
        pts.append((0,0,size[2]))
        faces=[]
        for i in range(n):
            a=i+1; b=(i+1)%n+1
            faces.extend([(0,a,b),(len(pts)-1,a+n*(rows-2),b+n*(rows-2))])
            for j in range(rows-2):
                faces.append((a,b,b+n,a+n)); a+=n; b+=n
        self.solid(pts,faces,k,c,0,rot,True)

    def rod(self,p,q,r,k,n=12):
        a=Vector(p); b=Vector(q); v=b-a
        self.cyl((a+b)*.5,r,v.length,k,"Z",n,rot=tuple(i*180/pi for i in v.to_track_quat('Z','Y').to_euler()))

    def build(self):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts,[],self.faces)
        for i in self.ids: mesh.materials.append(mats[i])
        for p,(slot,smooth) in zip(mesh.polygons,self.props):
            p.material_index=slot
            p.use_smooth=smooth
        mesh.uv_layers.new(name='Paint').data.foreach_set('uv',self.uv)
        mesh.update()
        return object_in(group,self.name,mesh,self.parent)


def label(b):
    # Stencil and red roundel sit just proud of the worn yellow door.
    y=-.450
    for x in (.03,.069,.108):
        b.box((x,y,.492),(.014,.006,.058),BLACK)
    for x in (.049,.089): b.box((x,y,.469),(.039,.006,.012),BLACK)
    for s in (-1,1):
        b.box((.157+s*.018,y,.492),(.015,.006,.061),BLACK,0,(0,-s*18,0))
    b.box((.157,y,.486),(.034,.006,.011),BLACK)
    for x in (.202,.26):
        b.box((x,y,.492),(.015,.006,.058),BLACK)
        b.box((x+.02,y,.469),(.05,.006,.012),BLACK)
    b.cyl((.306,y,.49),.007,.008,BLACK,n=12)
    b.cyl((.364,y,.491),.049,.008,RED,n=32)
    b.box((.342,y-.005,.491),(.013,.005,.059),WHITE)
    for z in (.468,.491,.514): b.box((.364,y-.005,z),(.054,.005,.012),WHITE)


def chassis(parent):
    b=Part(parent,"Compactor • hull and dashboard")
    b.box((0,0,.766),(.852,.785,.901),SOOT,.033)
    b.box((0,-.01,.659),(.88,.797,.573),YELLOW,.028)
    b.box((0,0,.339),(.823,.715,.092),IRON,.017)
    for i in range(7): b.box(((i-3)*.106,0,.29),(.076,.56,.014),SOOT,.004)
    b.box((0,-.401,.657),(.889,.065,.636),IRON,.015)
    b.box((0,-.433,.664),(.807,.009,.547),BLACK,.003)
    for x in (-.33,.33):
        b.box((x,-.44,.667),(.038,.009,.506),SOOT,.003)
        b.box((x,-.444,.655),(.015,.005,.443),IRON)
    b.box((0,-.443,.386),(.78,.015,.022),IRON)
    hatch=node("Hatch",parent,(0,-.447,.378))
    door=Part(hatch,"Front • hinged panel")
    door.box((0,-.427,.665),(.85,.042,.573),DOOR,.008)
    for x in (-.326,-.051,.264):
        door.box((x,-.449,.827),(.006,.004,.242),BRASS,.001)
        door.box((x+.004,-.449,.83),(.003,.004,.236),YELLOW)
    label(door)
    door.build().location=-hatch.location
    b.box((0,-.4,1.098),(.878,.068,.277),SOOT,.008)
    for s in (-1,1):
        b.box((.431*s,-.402,.664),(.047,.084,.636),MUD,.008)
        b.box((.425*s,-.438,.412),(.061,.038,.142),SILVER,.009)
        for z in (.379,.448,.924):
            b.cyl((.425*s,-.46,z),.012,.012,SOOT,n=8)
        b.box((.326*s,-.424,1.096),(.203,.047,.25),SILVER,.009)
        for z in (1.015,1.171):
            for j in (0,1):
                b.cyl(((.25+j*.151)*s,-.451,z),.008,.008,SOOT,n=8)
        b.box((.325*s,-.45,1.092),(.197,.005,.009),IRON)
        b.box((s*.443,0,.788),(.041,.73,.831),YELLOW,.013)
        for z in (.484,.959):
            b.box((s*.473,0,z),(.033,.764,.059),SOOT,.008)
        b.box((s*.47,.01,.737),(.022,.705,.378),AMBER,.008)
        b.box((s*.485,.014,.752),(.018,.653,.338),YELLOW,.008)
        for y in (-.363,.362):
            b.box((s*.469,y,.736),(.031,.047,.445),IRON,.005)
        b.box((s*.472,0,1.17),(.04,.762,.082),MUD,.005)
    b.box((-.11,-.432,1.099),(.209,.053,.254),IRON,.004)
    b.box((-.107,-.463,1.101),(.193,.011,.236),SILVER,.002)
    for j in range(5):
        for x in (-.153,-.061):
            b.box((x,-.471,1.185-j*.024),(.075,.01,.013),SHADE,.002)
    b.box((-.144,-.472,1.031),(.067,.013,.068),SOOT,.003)
    b.box((-.144,-.483,1.031),(.043,.014,.046),RED,.004)
    b.box((-.147,-.491,1.039),(.025,.004,.015),BULB)
    b.box((.111,-.434,1.098),(.206,.06,.255),IRON,.007)
    b.box((.111,-.466,1.098),(.179,.012,.223),BLACK,.004)
    for j in range(10):
        b.box((.142,-.474,1.018+.0151*j),(.086,.004,.009),LED if j<8 else MUD)
    b.cyl((.066,-.474,1.128),.016,.005,LED,n=12)
    for i in range(8):
        a=i*pi/4
        b.box((.066+.028*sin(a),-.474,1.128+.028*cos(a)),(.005,.004,.012),LED,0,(0,i*45,0))
    for i in range(3):
        b.box((.056+i*.054,-.474,1.185),(.042,.004,.006),BONE)
    # Rolled steel lip and split solar collector, with a central neck well.
    b.box((0,0,1.229),(.932,.875,.043),SOOT,.008)
    for s in [-1,1]:
        b.box((s*.46,0,1.251),(.04,.905,.047),SILVER,.006)
        b.box((0,s*.432,1.251),(.922,.045,.047),IRON,.005)
        for j in [-1,1]:
            b.box((s*.285,j*.204,1.253),(.299,.398,.031),YELLOW,.004)
        b.box((s*.293,.29,1.277),(.21,.022,.028),BRASS,.005)
        b.box((s*.293,-.252,1.273),(.098,.03,.015),MUD,.003)
        b.box((s*.107,-.436,1.275),(.08,.065,.022),SILVER,.005)
    b.box((0,-.26,1.252),(.259,.287,.029),YELLOW,.005)
    b.box((0,.349,1.252),(.259,.115,.029),AMBER,.005)
    b.box((0,.089,1.251),(.243,.39,.006),BLACK)
    b.box((0,-.27,.275),(.51,.137,.074),MUD,.009)
    for s in (-1,1):
        b.box((s*.193,-.33,.266),(.091,.047,.086),IRON,.006)
        b.cyl((s*.193,-.359,.264),.022,.017,SOOT,n=6)
    b.build()


def rear(parent):
    b=Part(parent,"Rear • lift gate and rams")
    b.box((0,.41,.786),(.799,.059,.81),SOOT,.012)
    b.box((0,.452,.747),(.494,.045,.644),BRASS,.014)
    for i in range(-2,3):
        b.box((.092*i,.484,.753),(.088,.037,.585),YELLOW,.006)
    for s in (-1,1):
        b.box((s*.397,.433,.799),(.078,.095,.842),YELLOW,.012)
        b.box((s*.396,.47,.41),(.097,.082,.131),SILVER,.009)
        b.box((s*.397,.465,1.171),(.085,.084,.089),IRON,.009)
        b.cyl((s*.29,.462,.718),.033,.61,SILVER,"Z")
        for z in (.603,.815):
            b.cyl((s*.29,.462,z),.051,.17,AMBER,"Z",16,.005)
            for t in (-1,1): b.cyl((s*.29,.462,z+.072*t),.055,.02,BRASS,'Z',16)
        b.box((s*.303,.491,.963),(.058,.093,.081),MUD,.004)
        b.box((s*.388,.476,.78),(.05,.051,.677),YELLOW,.004)
    b.box((0,.467,.395),(.753,.066,.068),BRASS,.009)
    b.box((0,.501,1.105),(.692,.041,.243),YELLOW,.011,(22,0,0))
    b.cyl((0,.526,1.107),.071,.012,BRASS,n=32,rot=(22,0,0))
    b.cyl((0,.533,1.11),.061,.012,YELLOW,n=32,rot=(22,0,0))
    b.cyl((0,.54,1.113),.035,.012,BRASS,n=6,rot=(22,0,0))
    b.build()



# In the YZ plane, run along the ground towards the rear, up, then forward.
WHEELS=[(-.396,.207,.177),(.303,.286,.256),(-.113,.751,.124)]
LINKS=34


def belt_path(wheels=WHEELS):
    sections=[]
    angles=[]
    for (y,z,r),(yy,zz,rr) in zip(wheels,wheels[1:]+wheels[:1]):
        a=atan2(zz-z,yy-y)-asin((rr-r)/hypot(zz-z,yy-y))
        angles.append(a%tau if a<-.001 else a)
    angles.append(angles[0]+tau)
    for i,(y,z,r) in enumerate(wheels):
        a=angles[i]; b=angles[i+1]
        yy,zz,rr=wheels[(i+1)%3]
        length=(yy-y)*cos(a)+(zz-z)*sin(a)
        sections.append((length,y+r*sin(a),z-r*cos(a),a,0))
        sections.append(((b-a)*rr,yy,zz,a,rr))
    return sections


BELT=belt_path()
LAP=sum(s[0] for s in BELT)


def track(phase,path=BELT):
    distance=(phase%1)*LAP
    for length,y,z,a,r in path:
        if distance<=length+1e-8:
            if r:
                a+=distance/r
                return y+r*sin(a),z-r*cos(a),a
            return y+distance*cos(a),z+distance*sin(a),a
        distance-=length



# The return wheel travels up inside the case as the end wheels draw in.
# Solve for its height with the original belt length, keeping the pitch fixed.
def running_gear(fold):
    wheels=WHEELS.copy()
    if fold:
        wheels[0]=(-.396+.195*fold,.207,.177)
        wheels[1]=(.303-.164*fold,.286,.256)
        low,high=.751,1.24
        for _ in range(24):
            z=(low+high)*.5
            wheels[2]=(-.113+.059*fold,z,.124)
            if sum(p[0] for p in belt_path(wheels))>LAP:
                high=z
            else:
                low=z
    path=belt_path(wheels)
    # Small guide roller rides the inner face of the forward run.
    length,y,z,a,_=path[4]
    r=.116
    guide=(y+.49*length*cos(a)-r*sin(a),z+.49*length*sin(a)+r*cos(a),r)
    return path,wheels+[guide]


def tread_casting(index):
    shoe=Part(None,'Tread casting')
    pitch=LAP/LINKS
    # Thick dark link with inset hinge knuckles. The raised chevrons carry
    # the contact load at -0.030 in the shoe frame.
    shoe.box((0,0,.011),(.387,pitch*.94,.046),TIRE,.005)
    shoe.box((0,0,-.011),(.391,pitch*.91,.014),MUD,.003)
    for side in (-1,1):
        shoe.box((side*.096,0,-.023),(.195,.016,.014),IRON,.002,(0,0,-side*18))
        for x in (.025,.11):
            shoe.box((side*x,-.008,-.021),(.065,.011,.01),MUD,.001,(0,0,side*42))
        shoe.box((side*.172,.004,-.021),(.02,.068,.011),MUD,.002,(0,0,side*14))
        shoe.box((side*.186,0,.012),(.024,.072,.057),MUD,.004)
        shoe.cyl((side*.163,pitch*.5,.012),.019,.061,SOOT,'X',10)
        shoe.cyl((side*.195,pitch*.5,.012),.012,.008,IRON,'X',8)
    # Scattered bare steel along the leading rib. Four castings share meshes.
    for j in range(3):
        x=((index*7+j*11)%27-13)*.012
        shoe.box((x,.031-abs(x)*.325,-.029),(.014+j*.006,.006,.002),
                 SILVER if j==index else MUD,0,(0,0,-18 if x>0 else 18))
    return shoe.build()


def road_wheel(parent,side,label,i,location):
    y,z,pitch=location
    hub=node(f"Roller{label}{i}",parent,(0,y,z))
    b=Part(hub,f"Sprocket {label} {i}")
    r=pitch-.031
    # Raised silver rim, black groove and a shallow dished face. Keep the
    # drive hub large and give the other rollers plain removable centre caps.
    b.cyl(ZERO,r,.325,TIRE,"X",40,.004)
    b.cyl((-.166*side,0,0),r*.9,.014,SOOT,"X",28)
    b.cyl((-.176*side,0,0),r*.77,.012,IRON,"X",28)
    for x,radius,k in [(.158,.994,SOOT),(.165,.944,MUD),(.17,.887,SILVER),
                       (.175,.833,SOOT),(.178,.775,IRON),(.18,.717,SILVER)]:
        b.cyl((side*x,0,0),radius*r,.012,k,'X',40 if i<2 else 28,.0015)
    if i<2:
        for j in range(12):
            a=j*tau/12
            b.box((side*.17,.947*r*cos(a),.947*r*sin(a)),
                  (.02,.085*r,.108*r),MUD,.001,(j*30,0,0))
        for j in range(8):
            a=j*tau/8
            y,z=r*.543*cos(a),r*.543*sin(a)
            b.cyl((side*.187,y,z),.051*r,.006,MUD,'X',10)
            b.cyl((side*.191,y,z),.032*r,.006,IRON,'X',6)
    else:
        b.cyl((side*.186,0,0),.59*r,.009,MUD,'X',24)
    b.cyl((side*.187,0,0),.21*r,.009,IRON,'X',20)
    b.cyl((side*.192,0,0),.167*r,.012,SILVER,'X',8)
    b.build()


def undercarriage(parent):
    castings=[tread_casting(j) for j in range(4)]
    _,rollers=running_gear(0)
    for s,label in SIDES:
        axle=node("Track"+label,parent,(s*.698,0,0))
        frame=Part(axle,"Bogie"+label)
        frame.prism(ZERO,[(-.418,.181),(.335,.168),(.333,.409),(-.107,.828),(-.189,.728)],.228,SOOT,'X',.02)
        frame.cyl((-.16*s,0,.5),.112,.274,MUD,'X',24,.004)
        frame.cyl((.114*s,-.115,.311),.104,.038,TIRE,'X',20,.004)
        frame.build()
        for i,location in enumerate(rollers):
            road_wheel(axle,s,label,i,location)
        # Cast triangular tensioner with a squared foot and open centre.
        bracket=Part(axle,"Tensioner"+label)
        x=s*.17
        bracket.box((x,-.109,.119),(.041,.234,.052),IRON,.005)
        bracket.box((x+s*.019,-.109,.119),(.012,.207,.033),SILVER,.003)
        for j in (-1,1):
            bracket.box((x,-.109+j*.099,.171),(.048,.04,.115),SILVER,.006)
            bracket.box((x,-.109+j*.041,.216),(.04,.037,.186),IRON,.004,(j*28,0,0))
        bracket.cyl((s*.161,-.109,.294),.049,.088,SILVER,'X',16,.003)
        bracket.cyl((s*.205,-.109,.294),.028,.012,SOOT,'X',10)
        bracket.cyl((s*.212,-.109,.294),.016,.009,IRON,'X',6)
        bracket.build()
        foot=Part(axle,"Foot"+label)
        foot.box((0,-.046,.012),(.323,.676,.024),TIRE,.003)
        foot.build()
        for i in range(LINKS):
            casting=castings[i%len(castings)]
            link=casting if s==-1 and i<len(castings) else object_in(group,"Shoe",casting.data)
            link.parent=axle; link.name=f"Link{label}{i:02d}"
            y,z,a=track(i/LINKS)
            link.location=(0,y,z); link.rotation_euler.x=a


def arms(parent):
    for s,label in SIDES:
        shoulder=node("Arm"+label,parent,(s*.54,.271,1.116),((12 if s<0 else -2),0,4*s))
        b=Part(shoulder,"Telescopic sleeve "+label)
        b.cyl(ZERO,.095,.221,YELLOW,"Z",20,.01)
        for z in (-.111,.111):
            b.cyl((0,0,z),.073,.017,MUD,"Z",16)
            b.cyl((0,0,z*1.08),.047,.018,IRON,"Z",8)
        b.box((0,-.315,0),(.154,.566,.173),YELLOW,.013)
        b.box((s*.077,-.319,0),(.012,.519,.147),SOOT,.002)
        for i in range(3):
            y=-.485+.164*i
            b.prism((s*.085,y,0),[(-.081,-.072),(.001,-.072),(.081,.072),(-.001,.072)],.007,BONE,"X",.001)
        b.cyl((0,-.61,0),.075,.062,IRON,n=16,w=.005)
        b.cyl((0,-.643,0),.061,.019,BRASS,n=16)
        b.build()
        piston=node("Reach"+label,shoulder,(0,-.9,0))
        b=Part(piston,"Hydraulic ram "+label)
        b.cyl((0,.202,0),.043,.413,SILVER,n=16,w=.003)
        for i in [.066,.161,.329]:
            b.cyl((0,i,0),.046,.014,MUD,n=16)
        b.cyl(ZERO,.055,.151,SOOT,"X",16,.005)
        b.cyl((s*.08,0,0),.036,.013,SILVER,"X",8)
        b.build()
        wrist=node("Wrist"+label,piston,ZERO,((23 if s<0 else 9),s*21,-s*26))
        b=Part(wrist,"Gripper "+label)
        b.box((0,-.044,0),(.188,.085,.074),IRON,.006)
        for j in (-1,1):
            x=j*.05
            b.cyl((x,-.058,.042),.038,.089,MUD,'X',12)
            b.box((x,-.136,.07),(.093,.168,.057),SILVER,.008,(-10,0,0))
            b.box((x,-.235,.044),(.092,.105,.06),SILVER,.007,(43,0,0))
            b.box((x,-.15,.036),(.078,.091,.014),SOOT,.003,(-10,0,0))
            b.cyl((x,-.088,.092),.01,.007,SOOT,'Z',8)
        b.build()
        thumb=node("Thumb"+label,wrist,(0,-.046,-.041),(-24,0,0))
        b=Part(thumb,"Opposing jaw "+label)
        b.cyl(ZERO,.037,.112,MUD,'X',12)
        b.box((0,-.076,-.018),(.108,.154,.061),IRON,.007)
        b.box((0,-.171,-.001),(.11,.086,.059),SILVER,.006,(-33,0,0))
        b.build()


def lens_covers(eye,label):
    # Two nested metal shutters pivot into the lens barrel. Keep a thin
    # horizontal seam when closed so the binoculars read at desktop scale.
    for sign,title in ((1,"Upper"),(-1,"Lower")):
        lid=node(title+label,eye,(0,-.169,.012),(-sign*99,0,0))
        plate=Part(lid,"Iris "+title+label)
        segments,rows=22,7
        pts=[]; faces=[]
        for radius in (.091,.097):
            for j in range(rows+1):
                v=sign*(.042+j/rows*1.55)
                for i in range(segments+1):
                    a=(i/segments-.5)*3.055
                    bend=.115*cos(a)**2*(1-j/rows)
                    pts.append((radius*sin(a),-radius*cos(a)*cos(v-bend),radius*cos(a)*sin(v-bend)))
        stride=segments+1
        layer=stride*(rows+1)
        for j in range(rows):
            for i in range(segments):
                a=j*stride+i
                for p in (a,a+layer): faces.append((p,p+1,p+1+stride,p+stride))
                if j==0 or j==rows-1:
                    p=a+(stride if j else 0)
                    faces.append((p,p+1,p+1+layer,p+layer))
                if i==0 or i==segments-1:
                    p=a+(1 if i else 0)
                    faces.append((p,p+stride,p+stride+layer,p+layer))
        plate.solid(pts,faces,SOOT,ZERO,curved=True)
        plate.build()


def optics(parent):
    neck=node('Neck',parent,(0,.072,1.258))
    b=Part(neck,"Neck • knuckle")
    b.cyl(ZERO,.094,.215,BRASS,'X',24,.005)
    b.rod((0,0,0),(0,-.146,.167),.074,AMBER,16)
    b.rod((0,.022,.015),(0,-.104,.18),.043,SOOT,16)
    b.cyl((0,-.146,.167),.08,.198,MUD,'X',20,.004)
    for s in (-1,1):
        for y,z in [(0,0),(-.146,.167)]:
            b.cyl((s*.106,y,z),.061,.021,IRON,'X',16)
            b.cyl((s*.12,y,z),.039,.02,SILVER,'X',6)
    b.build()
    post=node("Post",neck,(0,-.146,.167))
    b=Part(post,"Neck • forks")
    for s in (-1,1):
        b.prism((s*.054,0,0),[(-.059,.047),(-.009,.002),(.098,.066),(.137,.309),(.021,.343)],.043,BRASS,"X",.01)
        b.cyl((s*.078,.037,.068),.02,.014,SILVER,"X",8)
        b.rod((s*.055,-.039,.05),(s*.055,.045,.321),.01,AMBER)
    b.rod((0,.051,.028),(0,.136,.304),.028,SOOT)
    b.rod((0,-.024,.072),(0,.024,.334),.03,SILVER)
    b.cyl((0,.063,.303),.067,.203,IRON,"X",20)
    b.build()
    head=node('Head',post,(0,.058,.39),(-3,-8,3))
    b=Part(head,"Binocular bridge")
    b.cyl((0,0,-.047),.085,.315,SOOT,"X",24,.004)
    b.box((0,.027,.001),(.152,.166,.185),IRON,.018)
    b.build()
    profile=[(-.164,.146),(-.151,.186),(-.123,.195),(.132,.144),(.195,.114),
             (.243,.062),(.266,.002),(.267,-.063),(.247,-.132),(.212,-.175),
             (.16,-.205),(.092,-.215),(.027,-.205),(-.045,-.174),(-.104,-.121),
             (-.143,-.047),(-.161,.022)]
    for s,label in SIDES:
        eye=node("Eye"+label,head,(.178*s,-.034,0),(0,s*3,0))
        lens_covers(eye,label)
        b=Part(eye,"Binocular "+label)
        def shell(depth,width,scale,shade,w):
            b.prism((0,depth,0),[(s*x*scale,z*scale) for x,z in profile],width,shade,"Y",w)
        shell(.021,.299,1,IRON,.014)
        shell(-.104,.071,1.02,CREAM,.006)
        shell(-.14,.027,.995,SOOT,.004)
        shell(-.151,.016,.922,BONE,.004)
        shell(.162,.044,.96,MUD,.005)
        b.cyl((s*.034,.176,-.008),.144,.117,BRASS,n=32,w=.006)
        b.cyl((s*.034,.231,-.008),.13,.042,MUD,n=32,w=.005)
        b.cyl((s*.034,.25,-.008),.095,.021,SOOT,n=24,w=.003)
        b.cyl((s*.034,.262,-.008),.077,.015,IRON,n=24)
        b.box((.023*s,.041,.173),(.312,.386,.025),MUD,.005,(0,s*11,0))
        b.box((.023*s,.052,.187),(.219,.245,.017),IRON,.004,(0,s*11,0))
        for j in range(3):
            b.box((s*.018,.086+j*.027,.199),(.124,.009,.006),SOOT,0,(0,s*11,0))
        for x,z in [(-.117,.139),(.164,.067),(.164,-.147),(-.069,-.104)]:
            b.cyl((s*x,-.165,z),.014,.013,MUD,n=10)
            b.cyl((s*x,-.173,z),.008,.006,SOOT,n=6)
        for y,r,d,k in [(-.16,.136,.02,IRON),(-.174,.126,.022,BLACK),(-.186,.115,.014,MUD),
                        (-.193,.109,.017,BLACK),(-.202,.094,.008,IRIS),(-.21,.085,.009,BLACK)]:
            b.cyl((0,y,.012),r,d,k,n=40,w=.002)
        b.build()
        glass=node("Glass"+label,eye)
        b=Part(glass,"Lens "+label)
        b.ball((0,-.205,.012),(.082,.041,.082),LENS,32,16)
        b.ball((0,-.232,.011),(.055,.018,.055),IRIS,28)
        b.ball((-.002,-.24,.012),(.045,.016,.046),LENS,28)
        b.ball((-.032,-.25,.046),(.017,.006,.012),GLINT,12,6,(0,-21,0))
        b.ball((.035,-.242,.06),(.011,.007,.017),BERRY,12,6,(0,-16,0))
        b.ball((.041,-.242,-.02),(.006,.006,.006),GLINT,10,5)
        b.build()


def recycling(parent):
    from random import Random
    rng=Random(4096)
    scrap=node("Bale",parent,(0,.036,.68))
    b=Part(scrap,"Pressed tin • scraps")
    b.box((0,0,0),(.45,.347,.369),MUD,.021)
    for row in range(6):
        for col in range(5):
            x=-.184+col*.092
            z=-.15+row*.061
            k=rng.choice([SILVER,IRON,BONE,AMBER,BLUE,MUD,SOOT,RED])
            b.box((x+rng.uniform(-.011,.011),-.182,z+rng.uniform(-.007,.007)),
                  (.107,rng.uniform(.071,.103),rng.uniform(.059,.083)),k,.006,
                  (rng.uniform(-24,24),rng.uniform(-35,35),rng.uniform(-12,12)))
    for i in range(8):
        b.box((-.2+i*.057,0,.181),(.067,.39,.049),rng.choice([RED,MUD,SILVER,BLUE,IRON]),.005,
              (rng.uniform(-6,6),-8,0))
    for s in (-1,1):
        b.box((s*.134,-.241,0),(.019,.01,.429),IRON,.002)
        b.box((s*.134,-.018,.215),(.019,.46,.013),SILVER,.002)
    b.build()


def keepsake(parent):
    boot=node("Planter",parent,(0,-.886,.94))
    b=Part(boot,"Work boot • old leather")
    b.box((0,0,-.098),(.539,.222,.049),BLACK,.019)
    b.box((.183,0,-.122),(.138,.208,.038),SOOT,.009)
    for i in range(7):
        b.box((-.23+i*.048,0,-.122),(.022,.196,.021),MUD,.003)
    b.ball((-.092,0,-.027),(.187,.113,.082),SOOT)
    b.ball((.084,0,.023),(.157,.113,.148),MUD)
    b.prism((0,0,0),[(-.114,0),(.019,.151),(.001,.26),(.232,.26),(.242,-.079),(-.106,-.079)],.201,SOOT,'Y',.024)
    b.box((.113,0,.253),(.247,.226,.045),MUD,.014)
    b.ball((.119,0,.275),(.112,.089,.015),BLACK)
    for i in range(4):
        x=-.071+i*.032; z=.059+.043*i
        b.cyl((x,-.108,z),.013,.014,BRASS,n=10)
        b.rod((x-.05,-.061,z+.01),(x,-.121,z),.008,CREAM,8)
    b.build()
    plant=node("Sprout",boot,(.112,0,.265))
    b=Part(plant,"New growth")
    points=[(0,0,0),(.012,0,.064),(-.002,0,.101),(-.042,0,.159),(-.049,0,.19),(-.036,0,.217)]
    for a,c in zip(points,points[1:]): b.rod(a,c,.008,LEAF,10)
    b.rod((0,0,.093),(.042,0,.138),.006,LEAF)
    for x,z,w,angle,k in [(.074,.159,.055,-20,LEAF),(-.118,.171,.085,-17,LEAF),(-.003,.24,.059,-47,GREEN)]:
        b.ball((x,0,z),(w,.018,.03),k,16,8,(0,angle,0))
        b.rod((x-.88*w*cos(radians(angle)),-.015,z+.88*w*sin(radians(angle))),
              (x+.7*w*cos(radians(angle)),-.015,z-.7*w*sin(radians(angle))),.003,GREEN,6)
    b.build()
    boot.scale=(.96,)*3
    boot.location=(0,-.17,.535)


def camera(scene,position,scale=2.33):
    scene.camera.location=position
    scene.camera.rotation_euler=(Vector((0,0,1.02))-Vector(position)).to_track_quat('-Z','Y').to_euler()
    scene.camera.data.ortho_scale=scale


def views(scene,full):
    positions={"hero":(-3.55,-7,2.97),"front":(0,-8,1.02),"right":(8,0,1.02)}
    if full:
        positions.update(left=(-8,0,1.02),back=(0,8,1.02),rear=(4,6,4.2),top=(0,-.001,8),underside=(0,-.001,-8))
    scene.render.resolution_x=scene.render.resolution_y=720 if full else 524
    scene.cycles.samples=9 if full else 4
    for name,pos in positions.items():
        if name=='underside':
            from build_eve import light
            light(studio,"Service light",(-2,-1,-4),430,3.7,(1,.92,.81))
        camera(scene,pos,2.56 if name=="rear" else 2.34)
        scene.render.filepath=str(CHECK/(name+".png"))
        bpy.ops.render.render(write_still=True)
        if name=='underside': studio.objects["Service light"].hide_render=True


if __name__=="__main__":
    CHECK.mkdir(exist_ok=True,parents=True)
    ART.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    group=bpy.data.collections.new("WALL·E")
    studio=bpy.data.collections.new("Inspection studio")
    for col in (group,studio): scene.collection.children.link(col)
    setup_studio(scene,studio)
    scene.view_settings.view_transform='Khronos PBR Neutral'
    mats=finish()
    root=node('Drive')
    body=node('Chassis',root,(0,0,.62))
    hull=node('Frame',body,(0,0,-.62))
    chassis(hull)
    rear(hull)
    undercarriage(root)
    arms(hull)
    optics(hull)
    if '--animate' in sys.argv:
        keepsake(hull)
        recycling(hull)
        from walle_motion import animate
        animate(scene,group,OUT,track,LINKS,running_gear,LAP)
    if '--views' in sys.argv or '--check' in sys.argv:
        views(scene,'--views' in sys.argv)
    scene.render.filepath="//WALL-E.png"
    scene.render.resolution_x=scene.render.resolution_y=1080
    scene.cycles.samples=24
    camera(scene,(-3.55,-7,2.97))
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ART/"WALL-E.blend"),compress=True)
