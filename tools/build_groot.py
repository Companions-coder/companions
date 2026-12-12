"""Baby Groot. Run Blender in a fresh background process, add -- --animate for NLA."""
import sys
from pathlib import Path
import random
from math import sin, cos, tau, pi, sqrt, exp, asin, atan2, floor
from collections import defaultdict

import bpy
from mathutils import Vector as V
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
OUT = ROOT/"build"/"groot"/"models"
OUT.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 24
group = bpy.data.collections.new("Baby Groot")
scene.collection.children.link(group)
rand = random.Random(925)
u = rand.uniform
wood, twig, leaf, glass, mouth, light = range(6)
mats = []
ZERO = (0,0,0)
O = {}
rest = {}
data = defaultdict(lambda: ([],[],[],[],[]))


def clamp(x):
    return min(1,max(0,x))


def smooth(x):
    x = clamp(x)
    return x*x*(3-2*x)


def rgb(hexcode):
    return tuple(((v/255+.055)/1.055)**2.4 for v in bytes.fromhex(hexcode))


def tint(color, strength):
    return tuple(a*strength for a in color)


def mix(a,b,t):
    return tuple(x+(y-x)*t for x,y in zip(a,b))


def bark_maps():
    # The grain drifts at three scales. Periodic samples keep the seam invisible
    # when the UVs follow a twisting root around a joint.
    rng = np.random.default_rng(423)
    size = 1024
    y,x = np.mgrid[:size,:size]/size
    def noise(w,h,dx=0):
        a = rng.uniform(-1,1,(h,w))
        xx = ((x+dx)%1)*w
        yy = y*h
        j,i = yy.astype(int),xx.astype(int)%w
        s,t = xx%1,yy%1
        s,t = s*s*(3-2*s),t*t*(3-2*t)
        def row(k):
            return a[k,i]*(1-s)+a[k,(i+1)%w]*s
        return row(j)*(1-t)+row((j+1)%h)*t
    warp = noise(8,3)*.011+noise(29,6)*.003+noise(80,25)*.0008
    a,b,c,d,e,f = [noise(w,h,warp) for w,h in ((17,3),(47,6),(106,8),(199,16),(330,28),(448,86))]
    crack = np.clip((-b-c*.45-d*.25-.52)*1.65,0,1)**1.35
    dust = noise(500,500)
    height = .42*a+.36*b+.31*c+.24*d+.18*e+.12*f+.09*dust-.88*crack
    l = np.clip(.814+.078*a+.094*b+.175*c+.225*d+.201*e+.119*f+.105*dust-.286*crack,.21,1)
    def image(name,arr,normal=False):
        im = bpy.data.images.new(name,size,size,alpha=False)
        if normal:
            im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set(np.dstack((*arr,np.ones_like(x))).astype(np.float32).ravel())
        im.filepath_raw = str(OUT/(name+'.png'))
        im.file_format='PNG'
        im.save()
        im.pack()
        return im
    albedo = image("Heartwood",(l,l**1.09,l**1.17))
    slope = [(np.roll(height,1,k)-np.roll(height,-1,k))*.86 for k in [1,0]]
    inv = 1/np.sqrt(1+slope[0]**2+slope[1]**2)
    normal = image("Fibres",[(v*inv+1)/2 for v in [*slope,1]])
    return albedo,normal


def materials():
    albedo,normal = bark_maps()
    for i,(name,rough) in enumerate([("Honey ash",.77),("Tendrils",.68),("Sap",.54),
                                      ("Umber • eye",.17),("Shadow",.93),("Dew",.22)]):
        mat = bpy.data.materials.new(name)
        graph=mat.node_tree
        bs=graph.nodes.get("Principled BSDF")
        bs.inputs["Roughness"].default_value=rough
        attr=graph.nodes.new("ShaderNodeVertexColor")
        attr.layer_name="Tint"
        attr.location=(-740,400)
        color=attr.outputs[0]
        if i==wood:
            tex=graph.nodes.new("ShaderNodeTexImage")
            tex.image=albedo
            tex.location=(-780,50)
            mult=graph.nodes.new("ShaderNodeMixRGB")
            mult.blend_type="MULTIPLY"
            mult.inputs[0].default_value=1
            mult.location=(-340,360)
            graph.links.new(tex.outputs[0],mult.inputs[1])
            graph.links.new(color,mult.inputs[2])
            color=mult.outputs[0]
            bump=graph.nodes.new("ShaderNodeTexImage")
            bump.image=normal
            bump.location=(-780,-280)
            n=graph.nodes.new("ShaderNodeNormalMap")
            n.inputs[0].default_value=1.28
            n.location=(-340,-220)
            graph.links.new(bump.outputs[0],n.inputs["Color"])
            graph.links.new(n.outputs[0],bs.inputs["Normal"])
        if i==light:
            bs.inputs["Emission Color"].default_value=(1,.94,.83,1)
            bs.inputs["Emission Strength"].default_value=.83
        if i==glass:
            bs.inputs["IOR"].default_value=1.39
        graph.links.new(color,bs.inputs["Base Color"])
        mats.append(mat)


def joint(name,parent=None,location=ZERO):
    obj=bpy.data.objects.new(name,None)
    group.objects.link(obj)
    O[name]=obj
    rest[name]=V(location)
    if parent:
        obj.parent=O[parent]
    obj.location=rest[name]-rest.get(parent,V())
    obj.empty_display_type='PLAIN_AXES'
    obj.empty_display_size=.028


def grid(part,mat,rows,flip=False):
    verts,uv,colors,faces,indices=data[part]
    start=len(verts)
    n=len(rows[0])
    for i,row in enumerate(rows):
        for j,(p,tex,col) in enumerate(row):
            verts.append(V(p)-rest[part])
            uv.append(tex)
            colors.append((*col,1))
            if i and j:
                k=start+n*i+j
                face=(k-n-1,k-n,k,k-1)
                faces.append(face[::-1] if flip else face)
                indices.append(mat)


def ambient(name,me,verts,faces,colors):
    # Short-range occlusion stays with the plate that casts it. Exclude
    # adjacent moving limbs to avoid baking shadows in the standing pose.
    from mathutils.bvhtree import BVHTree
    if len(verts)<850 or name.startswith(("Blink","Canopy","Bloom")):
        return colors
    tree=BVHTree.FromPolygons(verts,faces)
    radius=.045 if name=="Head" else .068
    rays=[V((cos(i*2.4)*sqrt(1-z*z),sin(i*2.4)*sqrt(1-z*z),z))
          for i in range(30) for z in [(i+.5)/15-1]]
    for i,vert in enumerate(me.vertices):
        n=vert.normal
        origin=vert.co+n*.00065
        shadow=0
        for d in rays:
            dot=n.dot(d)
            if dot<=.03:
                continue
            dist=tree.ray_cast(origin,d,radius)[3]
            if dist is not None:
                shadow+=dot*(1-dist/radius)
        colors[i]=(*tint(colors[i][:3],max(.19,1-shadow*.146)),1.)
    return colors


def refine(part,vertices,uv,colors):
    if part in ("Hips","Neck","Chest") or part.startswith(("Thigh","Knee","Foot","Arm","Elbow")):
        for j,p in enumerate(vertices):
            x,y,z=p+rest[part]
            if part=="Neck":
                flare=exp(-((z-1.185)/.052)**2)
                p.x*=.81+.26*flare
                p.y*=.84+.095*flare
            elif part in ("Hips","Chest"):
                p.x*=.954-.041*exp(-((z-.87)/.096)**2)-.044*exp(-((z-.691)/.079)**2)
                p.y*=.88
            elif part.startswith("Foot"):
                p.x*=.84
                p.y*=.92
            else:
                child={"Thigh":"Knee","Knee":"Foot","Arm":"Elbow","Elbow":"Hand"}[part[:-1]]+part[-1]
                axis=rest[child]-rest[part]
                t=clamp(p.dot(axis)/axis.length_squared)
                # Keep enough bark over each hinge to blend into the next root.
                if part.startswith(("Arm","Elbow")):
                    thickness=.903+.083*exp(-((z-.924)/.049)**2)
                else:
                    thickness=.94+.164*exp(-((z-.361)/.067)**2)+.055*exp(-((z-.191)/.08)**2)
                center=axis*t
                p[:]=center+(p-center)*thickness
            a,b=uv[j]
            uv[j]=(a*1.35,b*.93)
            r,g,b,alpha=colors[j]
            colors[j]=(r*.86,g*.89,b*.96,alpha)
    # Keep the existing face and eye material completely unchanged.


def finalize():
    for name,(verts,uv,colors,faces,indices) in data.items():
        refine(name,verts,uv,colors)
        me=bpy.data.meshes.new(name+" • sculpt")
        me.from_pydata(verts,[],faces)
        used=sorted(set(indices))
        for index in used:
            me.materials.append(mats[index])
        me.polygons.foreach_set("material_index",[used.index(i) for i in indices])
        me.polygons.foreach_set("use_smooth",[True]*len(indices))
        layer=me.uv_layers.new()
        layer.data.foreach_set("uv",np.array(uv,dtype=np.float32)[np.array(faces)].ravel())
        color=me.color_attributes.new(name="Tint",type="BYTE_COLOR",domain="POINT")
        me.update()
        colors=ambient(name,me,verts,faces,colors)
        color.data.foreach_set("color",np.array(colors,dtype=np.float32).ravel())
        me.update()
        obj=bpy.data.objects.new(name+" • surface",me)
        group.objects.link(obj)
        obj.parent=O[name]
        expression(obj,name,verts)


def curve(items,t):
    # Smooth the centerline and its radii together, retaining the endpoints.
    p=clamp(t)*(len(items)-1)
    k=min(len(items)-2,int(p))
    q=p-k
    a,b,c,d=[items[min(len(items)-1,max(0,k+j))] for j in (-1,0,1,2)]
    return b+.5*q*(c-a+q*(2*a-5*b+4*c-d+q*(3*(b-c)+d-a)))


def strand(part,pts,rs,col,mat=wood,n=10,steps=None,grain=0,flat=1,orient=None,twist=0,sole=False):
    points=list(map(V,pts))
    radii=rs if isinstance(rs,(list,tuple)) else [rs,rs]
    steps=steps or (len(pts)-1)*3
    rows=[]
    v,x0,y0=0,u(0,1),u(0,1)
    axis=V(orient) if orient else None
    for i in range(steps+1):
        t=i/steps
        c=curve(points,t)
        f=(curve(points,t+.002)-curve(points,t-.002)).normalized()
        if axis is None:
            axis=f.orthogonal()
        b=f.cross(axis).normalized()
        axis=b.cross(f)
        if i:
            v+=(c-prev).length
        prev=c
        r=max(.00008,curve(radii,t))
        row=[]
        for j in range(n+1):
            a=j*tau/n
            p=a+twist*t
            l=1+grain*(.075*sin(5*a+3*t)+.049*sin(3*a-t)+.026*cos(8*a+5*t))
            point=c+r*l*(axis*cos(p)+b*flat*sin(p))
            if sole and point.z<.009:
                point.z=0
            shade=col(t,a) if callable(col) else col
            if grain:
                shade=tint(shade,(.9+1.1*(l-1))*(.58+.42*sin(t*pi)**.4))
            row.append((point,(x0+j/n*tau*max(radii)*2.92,y0+v*2.4),shade))
        rows.append(row)
    grid(part,mat,rows)


def orb(part,center,dims,col,mat=wood,n=20,h=12):
    rows=[]
    for i in range(h+1):
        a=pi*(i/h-.5)
        row=[]
        for j in range(n+1):
            p=tau*j/n
            point=V(center)+V((dims[0]*sin(p)*cos(a),-dims[1]*cos(p)*cos(a),dims[2]*sin(a)))
            row.append((point,(j/n,.45*i/h),col))
        rows.append(row)
    grid(part,mat,rows)


def blade(part,base,delta,width,color,forward=(0,-1,0),detail=True):
    p,d=V(base),V(delta)
    normal=V(forward)
    axis=d.cross(normal).normalized()
    normal=axis.cross(d).normalized()
    rows=[]
    mid=[]
    for i in range(7):
        t=i/6
        c=p+t*d+normal*(.41*width*sin(t*pi))
        mid.append(c)
        w=width*sin(t*pi)**.84*(1.19-.4*t)
        rows.append([(c+axis*(k*w)-normal*(abs(k)*.27*w),(0,t),
                      tint(color,(.6+.5*t)*(1-.23*abs(k)))) for k in [-1,0,1]])
    grid(part,leaf,rows)
    if detail:
        strand(part,mid,[width*.063,.0001],tint(color,1.5),twig,5,6)

# Cross sections from chin to crown. The forward bulge underneath each
# eye and the shallower temple are part of the surface, including the profile.
outline = [(1.293,.001,.002,-.031),(1.303,.056,.065,-.029),
           (1.330,.106,.110,-.021),(1.37,.154,.151,-.012),
           (1.418,.189,.18,-.006),(1.475,.212,.197,0),
           (1.535,.221,.208,.005),(1.602,.225,.217,.008),
           (1.682,.235,.225,.012),(1.751,.249,.230,.017),
           (1.82,.26,.228,.019),(1.94,.26,.222,.021),(2.04,.257,.209,.022)]


def section(z):
    for i,(z1,*_) in enumerate(outline[1:]):
        if z<=z1:
            a,b,c,d=[outline[min(len(outline)-1,max(0,i+j))] for j in (-1,0,1,2)]
            h=c[0]-b[0]
            t=clamp((z-b[0])/h)
            def hermite(k):
                m=(c[k]-a[k])*h/(c[0]-a[0])
                n=(d[k]-b[k])*h/(d[0]-b[0])
                return b[k]+smooth(t)*(c[k]-b[k])+t*(1-t)*((1-t)*m-t*n)
            return [hermite(k) for k in (1,2,3)]
    return outline[-1][1:]


def dent(x,z):
    x=abs(x)
    def spot(a,b,w,h):
        return exp(-((x-a)/w)**2-((z-b)/h)**2)
    # Sockets, upper and lower orbits, cheeks, dimples and chin.
    return (.022*spot(.107,1.573,.061,.052)-.010*spot(.108,1.626,.062,.026)
            -.013*spot(.114,1.483,.067,.046)-.007*spot(0,1.435,.067,.05)
            +.005*spot(.051,1.434,.014,.012)-.005*spot(.01,1.4,.038,.014))


def face_y(x,z):
    rx,ry,cy=section(z)
    return cy-ry*sqrt(max(0,1-(x/rx)**2))+dent(x,z)


def crown(a):
    # Torn tips at different heights. Two overlapping layers of splinters
    # carry the broken contour over the back, clear of the eyebrow ridges.
    teeth=[1.955,2.01,1.898,1.952,1.892,1.819,1.892,1.86,1.912,
           1.929,1.865,1.888,1.798,1.845,1.87,1.813,1.866,1.934]
    k=(18*a/tau+.92+.13*sin(5*a)+.17*cos(2*a))%18
    i=int(k)
    t=k-i
    edge=abs(2*t-1)**6
    y=teeth[i]
    top=y-.048*edge-.023*(1-t)**2+.009*sin(31*a)+.004*sin(69*a+1)
    return top,edge,i


def sculpt_head():
    rows=[]
    N=216
    for i in range(99):
        row=[]
        for j in range(N+1):
            angle=tau*(j/N-.5)
            high,flute,index=crown(angle)
            bulge=max(0,min(1,(i-59)/23))
            cap=max(0,(i-84)/14)
            z=1.293+(1.686-1.293)*min(i/60,1)+(high-1.686)*clamp((i-60)/24)
            z+=.008*sin(min(1,cap*4)*pi)-(high-1.792)*smooth(cap*1.6)+.013*sin(cap*18)*cap*(1-cap)
            a=angle+.21*smooth((z-1.59)/.39)+.016*sin(16*z+4*angle)
            flute=flute**(.54+1.33*(1-bulge))
            dist=smooth((z-(1.625+.051*sin(index*16)))/.135)
            r=1+(.019*sin(14*angle+2*z)+.009*sin(22*angle+10*z)-.127*flute)*dist
            r+=(.0041*sin(angle*35+7*z)+.0025*cos(angle*53-13*z)+.0021*cos(angle*17+17*z))
            r*=1-.50*cap**2-.50*cap
            rx,ry,cy=section(z)
            x=rx*r*sin(a)
            y=cy-ry*r*cos(a)+dent(x,z)*smooth(2*cos(a))
            q=((abs(x)-.107)/.059)**2+((z-1.573)/.047)**2
            ao=(1-.76*exp(-q*.54)*smooth(2*cos(a)))*(1-.48*dist*flute)
            green=smooth((z-high+.086+.023*sin(28*a)+.019*cos(135*a+32*z))/.083)*dist
            color=mix(rgb("c9a482"),rgb("7c913b"),green*.94)
            shade=(.973+.065*sin(8*angle+2*z)+.026*sin(85*angle+5*z))*(.63+.37*smooth((z-1.28)/.145))
            row.append(((x,y,z),(4.45*j/N,1.99*(z-1.28)+cap*.56),tint(color,ao*shade*.83)))
        rows.append(row)
    grid("Head",wood,rows)
    # Fine tapered cracks emerge from the deeper splits, rather than
    # continuing through the soft cheek and brow.
    for k in range(18):
        angle=(k-1)*tau/18
        for rep in range(5):
            angle-=((18*angle/tau+.92+.13*sin(5*angle)+.17*cos(2*angle))-k)*tau/18
        top=crown(angle+.001)[0]
        z0=1.59+u(.005,.085) if cos(angle)<.3 else 1.656+u(0,.048)
        points=[]
        for i in range(9):
            t=i/8
            z=z0+(top-z0)*t
            a=angle+.21*smooth((z-1.59)/.39)+.016*sin(16*z+4*angle)+.014*sin(11*t+k)
            rx,ry,cy=section(z)
            r=1.0003-.11*smooth((z-(1.625+.051*sin(k*16)))/.135)
            points.append((rx*r*sin(a),cy-ry*r*cos(a)+dent(rx*r*sin(a),z)*smooth(2*cos(a)),z))
        strand("Head",points,[.0001,.002,.003,.0002],rgb("64402a"),twig,6,12)
    # Rounded stumps fill the hollows on the upper surface.
    for k in range(17):
        a=k*2.4
        r=.041*sqrt(k)
        x,y=r*sin(a),r*cos(a)+.028
        z=1.829+u(.006,.074)-.11*r
        w=u(.058,.083)
        def moss(t,a):
            return mix(rgb("ac855f"),rgb("798e39"),smooth(4*t-2.7))
        strand("Head",[(x,y,1.762),(x+.01,y,1.805),(x+.02,y,z-.008),(x+.022,y,z),(x+.023,y,z+.003)],
               [w*.91,w,w*.88,w*.61,.0001],moss,wood,14,9,1.5)
    for k in range(175):
        a=u(-pi,pi)
        top,edge,_=crown(a)
        z=top-u(.0,.048)
        rx,ry,cy=section(z)
        p=a+.21*smooth((z-1.59)/.39)+.016*sin(16*z+4*a)
        r=.996+.019*sin(14*a+2*z)+.009*sin(22*a+10*z)-.127*edge
        w=u(.0014,.0053)
        orb("Head",(rx*r*sin(p),cy-ry*r*cos(p),z),(w,w,w*1.22),
            tint(rgb("8a9d46"),u(.42,1.2)),twig,5,3)
    stem=[(-.124,-.104,1.837),(-.126,-.108,1.879),(-.136,-.103,1.913),(-.131,-.096,1.949)]
    strand("Head",stem,[.004,.002,.001],rgb("718040"),twig)
    blade("Head",stem[-2],(-.032,-.003,.047),.011,rgb("98b43c"))
    blade("Head",stem[-1],(.038,.003,.041),.016,rgb("89a83c"))
    for sign in (-1,1):
        eye(sign)
    smile()


def eye(side):
    x0=side*.106
    z0=1.57
    label="L" if side==1 else "R"
    part="Blink"+label
    joint(part,"Head",(x0,face_y(x0,z0),z0))
    def ring(a,r=1,depth=0):
        x=x0+.0465*r*cos(a)
        z=z0+.034*r*sin(a)*(1+.16*sin(a))-.004*side*r*cos(a)
        # Match the curvature across the temple. Sit slightly proud of the grain.
        return V((x,face_y(x,z)-.004-depth,z))
    for rr,offset,radius,color in [(1.026,.002,.005,"60391e"),(1.15,-.001,.0042,"90623f")]:
        path=[ring(j*tau/48,rr,offset) for j in range(49)]
        strand(part,path,[radius*.77,radius,radius*.73,radius*.51,radius*.77],rgb(color),wood,8,48,1)
    pts=[]
    for i in range(18):
        t=i/17*2-1
        x=x0+side*(t*.055)
        z=z0+.049+.019*(1-t*t)-.007*t
        pts.append((x,face_y(x,z)+.004,z))
    brow="Brow"+label
    joint(brow,"Head",pts[9])
    strand(brow,pts,[.0002,.006,.008,.006,.0003],rgb("825638"),wood,10,21,1)
    rows=[]
    for r in [1.07,1,.94,.87,.81,.76,.72,.69,.62,.56,.49,.46,.42,.31,.19,.07,.001]:
        row=[]
        for j in range(49):
            a=tau*j/48
            p=ring(a,r,.023*(1-r**2))
            col=rgb("160d0c")
            if .46<=r<=.87:
                col=tint(rgb("512c1a"),(.68-.45*sin(a))*(.68+.29*sin(a*31)+.14*cos(a*19))*sin((r-.44)*pi/.46))
            if r<.46:
                col=rgb("080509")
            row.append((p,(0,0),col))
        rows.append(row)
    grid(part,glass,rows)
    for dx,dz,s in [(-.013,.015,.0061),(-.003,.020,.0027),(.025,-.012,.0017)]:
        x,z=x0+dx,z0+dz
        y=face_y(x,z)-.027+.023*((dx/.046)**2+(dz/.036)**2)
        orb(part,(x,y,z),(s,s*.63,s*.91),rgb("fff4da"),light,10,6)


def smile():
    z0=1.424
    joint("Smile","Head",(0,face_y(0,z0),z0))
    rows=[]
    for i in range(7):
        row=[]
        for j in range(33):
            t=j/16-1
            x=t*.053
            z=z0+.009*t*t+.001*t+.0048*(i/3-1)*(1-t*t)**.76
            y=face_y(x,z)-.0026-.001*sin(pi*i/6)
            tone=mix(rgb("170b0a"),rgb("7d3c29"),max(0,1-i/3)*max(0,1-t*t))
            row.append(((x,y,z),(0,0),tone))
        rows.append(row)
    grid("Smile",mouth,rows)




heart=rgb("764c36")
honey=rgb("a77a59")
pale=rgb("bc9370")
root=rgb("966445")
vine=rgb("839147")


def wrap(part,points,radii,turns,angle,radius=.006,leaves=False):
    pts=[]
    for i in range(25):
        t=i/24
        a=angle+tau*turns*t
        r=curve(radii,t)
        c=curve(points,t)
        pts.append(c+V((r*sin(a),-r*cos(a),.009*sin(13*t))))
    strand(part,pts,[.001,radius,radius*.66,.0004],vine,twig,6,26)
    if leaves:
        a=angle+tau*turns*.72
        for i in [17,18]:
            d=(.051*sin(a),-.039*cos(a),.041 if i==17 else -.019)
            blade(part,pts[i],d,.013,rgb("73a538"))


def braid(part,start,end,r0,r1,sign,turn,bow,leafy=False):
    # Independent load-bearing roots are thickest where they join another branch.
    centers=[]
    for i in range(5):
        t=i/4
        centers.append(start.lerp(end,t)+V((sign*bow*sin(t*pi),.012*sin(t*tau),0)))
    radii=[.83*r0,r0,.51*(r0+r1),r1,.89*r1]
    strand(part,centers,radii,heart,wood,17,13,1,twist=turn)
    orb(part,start,(.86*r0,.82*r0,.89*r0),heart,wood,14,8)
    for k in range(7):
        pts=[]
        rr=[]
        a0=k*tau/7+u(-.26,.26)
        for j in range(9):
            t=j/8
            a=a0+turn*smooth(t)+.18*sin(8*t+3*k)
            r=curve(radii,t)
            f=.74+.15*sin(8*t+k*2)
            pts.append(curve(centers,t)+V((r*f*sin(a),-r*f*cos(a),0)))
            rr.append(r*(.46+.1*cos(t*8+k))*sin(t*pi)**.32+.0015)
        strand(part,pts,rr,rand.choice([honey,root,pale]),wood,10,12,1.24,twist=.53*turn)
        if k%2:
            edge=[]
            for j,p in enumerate(pts):
                a=a0+turn*smooth(j/8)+.45
                edge.append(p+rr[j]*V((sin(a),-cos(a),0)))
            strand(part,edge,[.0001,.006,.004,.0001],pale,wood,6,11,.6)
    if leafy:
        wrap(part,centers,[r*1.34 for r in radii],sign*.52,sign*.32,.005,True)


def plate(part,pts,width,depth,color,normal):
    # Cut one continuous slab across the grain. Each chipped edge has
    # different short splinters and the broad faces overlap like shingles.
    spine=list(map(V,pts))
    n=V(normal)
    direction=(spine[-1]-spine[0]).normalized()
    across=direction.cross(n).normalized()
    seed=u(0,6)
    tip=u(-.23,.32)
    rows=[]
    for j in range(22):
        t=j/21
        row=[]
        for i in range(25):
            a=tau*i/24
            k=sin(a)
            side=1 if cos(a)>0 else -1
            h=abs(cos(a))**.34*side
            chip=.052*sin(17*k+seed)+.027*sin(36*k+2*seed)
            v=t+(.24*k*k+tip*k*.48+chip)*(1-t)**6-(.075*k*k-.085*k+chip)*t**6
            v=clamp(v)
            x=k*width*(.86+.15*sin(v*pi)+.051*sin(10*v+seed+k))
            height=depth*(.48+.52*h+.067*sin(11*k+v*3)+.05*sin(23*k+seed+v))
            height-=.013*k*k
            point=curve(spine,v)+x*across+n*height
            point+=direction*.0024*sin(32*k+seed)
            shade=(.71+.26*h+.09*sin(18*k+seed)+.055*sin(k*31+v))*(1-.27*(1-t)**4)
            if j in (0,21):
                point-=n*.014
                shade*=.63
            row.append((point,(seed+x*4.8,.54*v+seed),tint(color,shade)))
        rows.append(row)
    grid(part,wood,rows)
    for k in (-.63,-.21,.45):
        path=[]
        for i in range(8):
            t=.09+i*.107
            fraction=k+.046*sin(4*t+seed)
            path.append(curve(spine,t)+across*(fraction*width)+n*(depth*.96-.012*k*k))
        strand(part,path,[.0001,.0028,.003,.0001],tint(color,1.03),wood,5,8,.3)


def torso():
    # Deep braided core from pelvis to shoulders, and the short articulated neck.
    orb("Hips",(0,0,.681),(.161,.132,.134),heart)
    orb("Hips",(0,0,.803),(.16,.131,.149),heart)
    orb("Chest",(0,0,.978),(.178,.125,.203),heart)
    orb("Chest",(0,0,1.095),(.217,.117,.112),heart)
    for part,z1,z2,r0,r1 in [("Hips",.584,.921,.12,.134),("Chest",.798,1.158,.129,.147),("Neck",1.142,1.373,.082,.079)]:
        for k in range(10):
            points=[]
            for i in range(6):
                t=i/5
                a=tau*k/10+.62*t+.14*sin(6*t+k)
                r=(r0+(r1-r0)*t)*(.65+.32*sin(t*pi)**.35)
                points.append((r*sin(a),-.79*r*cos(a),z1+t*(z2-z1)))
            w=r0*.36
            strand(part,points,[w*.33,w,w,w*.3],rand.choice([root,heart,honey]),wood,10,11,1)
    for side in [-1,1]:
        n=(0,side,0)
        def patch(part,xzs,w,d,c,y=.124):
            plate(part,[(x,side*(y+dy),z) for x,z,dy in xzs],w,d,c,n)
        patch("Hips",[(-.155,.757,-.079),(-.113,.678,-.03),(-.026,.586,-.043)],.046,.025,honey)
        patch("Hips",[(.111,.785,-.013),(.045,.674,0),(-.008,.564,-.058)],.039,.03,root)
        patch("Hips",[(-.116,.679,-.019),(-.018,.7,.023),(.151,.778,-.042)],.049,.028,pale)
        patch("Hips",[(-.13,.834,-.031),(-.097,.797,-.004),(-.065,.687,.01)],.036,.03,honey)
        patch("Hips",[(-.056,.761,.018),(.042,.808,.013),(.128,.894,-.017)],.058,.031,honey)
        patch("Chest",[(-.163,.944,-.059),(-.09,.891,0),(-.006,.839,.003)],.048,.025,root)
        patch("Chest",[(-.047,.821,.027),(.063,.901,.016),(.155,.994,-.049)],.045,.03,pale)
        patch("Chest",[(-.146,.89,-.035),(-.097,.938,-.003),(-.033,1.034,.022)],.06,.027,honey)
        patch("Chest",[(-.149,1.024,-.023),(-.119,1.093,.016),(-.053,1.173,-.021)],.082,.031,pale)
        patch("Chest",[(.167,.958,-.055),(.099,1.042,.002),(.068,1.136,-.008)],.079,.025,root)
        patch("Chest",[(-.008,.977,.029),(.071,1.068,.036),(.141,1.132,-.013)],.084,.03,honey)
        for s in (-1,1):
            strand("Chest",[(s*.017,.141*side,1.017),(s*.036,.141*side,1.106),
                        (s*.093,.093*side,1.182),(s*.087,.028*side,1.247)],
                   [.005,.018,.022,.001],root,wood,10,14,1)
            strand("Chest",[(s*.21,side*.036,1.11),(s*.167,side*.071,1.16),
                             (s*.105,side*.05,1.197),(s*.086,side*.028,1.235)],
                   [.011,.042,.024,.001],honey,wood,12,12,1)
            strand("Hips",[(s*.105,side*.062,.612),(s*.164,side*.061,.74),
                           (s*.143,side*.058,.849),(s*.123,side*.069,.912)],
                   [.009,.029,.036,.004],root,wood,10,14,1)
    # A forked ridge and smaller lateral roots cover the unseen back.
    for side in (-1,1):
        plate("Chest",[(0,.164,.853),(.025*side,.173,.977),
              (.05*side,.18,1.056),(.135*side,.096,1.154)],.043,.022,honey,(0,1,0))
        strand("Hips",[(.084*side,.094,.641),(.064*side,.156,.69),
               (.013*side,.168,.815),(.026*side,.141,.885)],
               [.001,.016,.024,.002],root,wood,10,12,1)
    for name,path in [("Chest",[(.149,-.011,.931),(.113,-.134,1.003),(.071,-.194,1.062),
                                  (.122,-.158,1.12),(.135,-.065,1.169)]),
                      ("Hips",[(.132,-.071,.641),(.083,-.151,.705),(.072,-.179,.772),
                                 (.036,-.165,.818),(.018,-.126,.842)])]:
        strand(name,path,[.001,.006,.004,.001],vine,twig,6,16)


    strand("Hips",[(-.156,-.033,.76),(-.157,-.10,.701),(-.078,-.157,.665),
                   (-.005,-.139,.633),(.033,-.132,.601)],[.001,.005,.003,.001],vine,twig,6,16)
    blade("Hips",(-.151,-.103,.705),(-.046,-.021,.034),.012,rgb("6e9134"))


def arm(s,k):
    shoulder=V((s*.186,0,1.114))
    elbow=V((s*.319,-.009,.927))
    wrist=V((s*.401,-.051,.708))
    joint("Arm"+k,"Chest",shoulder)
    joint("Elbow"+k,"Arm"+k,elbow)
    joint("Hand"+k,"Elbow"+k,wrist)
    braid("Arm"+k,shoulder,elbow,.069,.052,s,s*1.58,.009,k=="R")
    braid("Elbow"+k,elbow,wrist,.055,.042,s,-s*.82,.004,k=="L")
    hand="Hand"+k
    orb(hand,wrist,(.035,.033,.035),root,wood,12,9)
    # Relaxed hand with a separated thumb and four slightly curling fingers.
    strand(hand,[wrist,(s*.419,-.073,.665),(s*.431,-.085,.596),(s*.425,-.079,.565)],
           [.033,.053,.062,.006],honey,wood,16,11,.93,.64,(s*.65,.76,0))
    strand(hand,[(s*.403,-.086,.663),(s*.36,-.105,.617),(s*.333,-.135,.565),
                 (s*.33,-.141,.552)], [.026,.023,.016,.001],honey,wood,10,10,.73)
    for i,dz in enumerate([.019,0,.004,.032]):
        a=(i-1.5)*.026
        x=.431+.73*a
        y=-.084+.74*a
        strand(hand,[(s*(x-.013),y+.013,.663),(s*x,y,.599),
                     (s*(x+.001+.12*a),y-.009,.532+dz*.7),
                     (s*(x-.021+.39*a),y-.023,.471+dz),
                     (s*(x-.028+.50*a),y-.028,.46+dz)],
               [.004,.018,.016,.014,.001],tint(honey,1-i*.07),wood,10,14,.76)


    if s==-1:
        strand("ArmR",[(-.246,-.051,1.051),(-.318,-.063,1.031),(-.326,-.079,.992),(-.314,-.097,.986)],
               [.005,.003,.002,.001],vine,twig,6,14)
        blade("ArmR",(-.318,-.063,1.03),(-.032,-.016,.014),.009,rgb("83ac3b"))


def leg(s,k):
    hip=V((s*.106,0,.634))
    knee=V((s*.124,-.022,.367))
    ankle=V((s*.139,0,.145))
    joint("Thigh"+k,"Hips",hip)
    joint("Knee"+k,"Thigh"+k,knee)
    foot="Foot"+k
    joint(foot,"Knee"+k,ankle)
    braid("Thigh"+k,hip,knee,.087,.07,s,-s*1.8,.007,k=="R")
    braid("Knee"+k,knee,ankle,.067,.072,s,1.67,.003,k=="L")
    strand("Thigh"+k,[(s*.072,.014,.448),(s*.086,-.077,.387),
                      (s*.146,-.086,.366),(s*.201,-.014,.407)],
           [.001,.024,.019,.003],honey,wood,10,10,1)
    strand(foot,[ankle+V((0,0,.041)),ankle,(s*.141,-.012,.069),
                 (s*.142,-.018,.007),(s*.142,-.022,0)],
           [.063,.084,.093,.096,.0002],heart,wood,18,14,.8,sole=True)
    for j in range(6):
        a=tau*j/6+.14*s
        d=V((sin(a),-cos(a),0))
        p=V((s*.141,-.019,0))
        q=p+d*.083+V((0,-.013,0))
        w=.054 if j%3==0 else .046
        strand(foot,[ankle+V((.047*sin(a-.47),-.048*cos(a-.47),.045)),
                     ankle+d*.05,p+d*.064+V((0,0,.081)),q+V((0,0,.018)),
                     q+V((0,0,.0)),q+V((0,0,-.01))],
               [.002,.033,w*.78,w,w,.0003],rand.choice([honey,pale,root]),
               wood,12,15,1.22,sole=True)
    wrap(foot,[ankle+V((0,0,.036)),ankle,p+V((0,0,.09)),p+V((0,0,.024))],
         [.067,.093,.105,.116],-.47,.81,.0045)

def connecting_roots():
    # Nest the lower ends inside the adjoining braid so the roots still
    # overlap when the knee bends. Run the collar grain up into the neck.
    for s,k in ((-1,"R"),(1,"L")):
        strand("Knee"+k,[(s*.168,-.035,.417),(s*.145,-.086,.365),
                          (s*.088,-.063,.306),(s*.074,-.03,.259),(s*.12,-.052,.199)],
               [.004,.026,.022,.021,.002],honey,wood,11,19,1.05,.73)
        strand("Knee"+k,[(s*.093,-.075,.403),(s*.155,-.08,.361),
                          (s*.196,-.021,.323),(s*.184,.027,.272)],
               [.002,.023,.024,.002],root,wood,10,15,.9)
        strand("Chest",[(s*.007,-.144,1.035),(s*.032,-.129,1.113),
                         (s*.071,-.083,1.183),(s*.078,-.044,1.244),
                         (s*.036,-.029,1.279)],
               [.002,.019,.021,.009,.001],honey,wood,10,18,1)
        strand("Chest",[(s*.206,.021,1.102),(s*.145,-.042,1.159),
                         (s*.087,-.03,1.198),(s*.068,.022,1.254)],
               [.006,.036,.026,.001],root,wood,11,17,1)
    strand("Neck",[(-.081,-.031,1.157),(-.052,-.077,1.19),
                   (.01,-.081,1.228),(.046,-.068,1.268),(.071,-.01,1.329)],
           [.002,.018,.019,.013,.002],pale,wood,9,18,1)
    strand("Neck",[(.085,.002,1.17),(.061,-.051,1.211),
                   (-.014,-.078,1.255),(-.052,-.044,1.314)],
           [.002,.02,.016,.001],honey,wood,10,17,1)


shapes = {}


def expression(obj,name,verts):
    if name in ("HandL","HandR"):
        # The first section is the palm. Close the four tapered fingers
        # around their bases and fold the thumb against them.
        obj.shape_key_add(from_mix=False,name="Rest")
        s=1 if name=="HandL" else -1
        for action in ["Fist","Spread"]:
            key=obj.shape_key_add(from_mix=False,name=action)
            shapes[action+name[-1]]=key
            for i,(p,v) in enumerate(zip(key.data,verts)):
                if i<130+204:
                    continue
                t=clamp((-v.z-.094)/.147)
                if i<130+204+121:
                    p.co=v+V((s*.084,.022,.037))*smooth(t)*int(action=="Fist")
                else:
                    offset=((i-455)//165-1.5)
                    if action=="Spread":
                        p.co=v+V((s*(offset*.017+.024),offset*.016+.014,0))*smooth(t)
                    else:
                        r=.053
                        curl=t*2.62
                        p.co=v+V((-s*.79,-.613,0))*r*(1-cos(curl))
                        p.co.z+=.146*t-r*sin(curl)
        return
    if name not in ("Smile","BlinkR","BlinkL"):
        return
    obj.shape_key_add(from_mix=False,name="Rest")
    key=obj.shape_key_add(from_mix=False,name="Laugh" if name=="Smile" else "Close")
    shapes[name]=key
    for p,vert in zip(key.data,verts):
        x,y,z=vert+rest[name]
        dy=y-face_y(x,z)
        if name=="Smile":
            t=x/.053
            z=1.424+.012*t*t+.001*t-.008*(1-t*t)+(z-1.424-.009*t*t-.001*t)*3.95
            x*=1.15
        else:
            t=(abs(x)-.106)/.048
            z=1.566+.009*t*t-.003*t+(z-1.57)*.068
            dy*=.28
        p.co=V((x,face_y(x,z)+dy-.001,z))-rest[name]


    if name=="Smile":
        for mode in ("Round","Pout","Shout"):
            key=obj.shape_key_add(from_mix=False,name=mode)
            shapes[mode]=key
            for p,vert in zip(key.data,verts):
                x,y,z=vert+rest[name]
                t=x/.053
                thickness=z-1.424-.009*t*t-.001*t
                if mode=="Round":
                    x*=.49
                    z=1.423+thickness*4.25
                else:
                    z=1.433-.021*t*t+thickness*(6.9 if mode=="Shout" else 1.5)
                    x*=1.21 if mode=="Shout" else .96
                p.co=V((x,face_y(x,z)-.004,z))-rest[name]
    else:
        key=obj.shape_key_add(from_mix=False,name="Squint")
        shapes["Squint"+name[-1]]=key
        for p,vert in zip(key.data,verts):
            x,y,z=vert+rest[name]
            t=(abs(x)-.106)/.048
            dy=y-face_y(x,z)
            z=1.568+.011*t+(z-1.57)*.52
            p.co=V((x,face_y(x,z)+dy*.82-.001,z))-rest[name]


def flower(part,c,w):
    for i in range(8):
        a=i*tau/8
        delta=(w*cos(a),-.018,w*sin(a))
        if part=="Gift":
            delta=(w*cos(a),w*sin(a),-.018)
        blade(part,c,delta,w*.325,
              rgb("306fea" if i%2 else "589cf9"),forward=(0,0,-1) if part=="Gift" else (0,-1,0),detail=False)
    orb(part,c,(.011,.012,.011),rgb("ffca52"),leaf,9,6)


def foliage(part,center,radii,count,length):
    orb(part,center,radii,rgb("274515"),leaf,16,12)
    for i in range(count):
        z=(i+.5)*2/count-1
        a=i*2.4+u(-.12,.12)
        d=V((cos(a)*sqrt(1-z*z),sin(a)*sqrt(1-z*z),z))
        p=V(center)+V([v*r for v,r in zip(d,radii)])*u(.95,1.06)
        delta=d*length*.51+V((u(-.8,.8),u(-.8,.8),u(-1.35,.04)))*length
        if part=="Canopy" and p.y<-.113 and abs(p.x)<.175 and p.z+delta.z<1.636:
            delta.z=1.636-p.z
        color=rand.choice(["6c9721","5d891d","96b934","3d781d","4c841f","82b438"])
        # A folded blade with differently lit halves and a fine serrated tip.
        side=d.cross(delta).normalized()*length*u(.32,.62)
        col=tint(rgb(color),u(.45,.94))
        rows=[]
        for t,q in [(0,.06),(.43,1),(.78,.74),(1,0)]:
            v=p+t*delta
            rows.append([(v+side*k*q+d*(1-abs(k))*q*.012,(0,0),
                          tint(col,(.5+.51*t)*(.9-.22*k))) for k in [-1,0,1]])
        grid(part,leaf,rows)


def gown():
    # Bell-shaped hem for the two longer costume performances.
    joint("BloomGown","Hips",(0,0,.856))
    def ring(a,t):
        spread=.191+.43*(1-t)**.56
        r=spread*(1+.05*sin(12*a+.67*t)+.025*sin(7*a+t))
        return V((r*sin(a),-r*.78*cos(a),.094+.79*t+.011*cos(6*a)*(1-t)))
    grid("BloomGown",leaf,[[(ring(tau*j/72,t/10),(0,0),rgb("203e13")) for j in range(73)] for t in range(11)])
    for j in range(3060):
        a=j*2.4+u(-.087,.087)
        t=1-(1-j/3060)**1.26
        p=ring(a,t)
        side=V((cos(a),sin(a),0))
        normal=V((sin(a),-cos(a),.16))
        length=u(.055,.091)
        d=V((0,0,-length))+normal*u(.027,.071)+side*u(-.036,.036)
        color=tint(rgb(rand.choice(["639325","83ad27","415f18","488319","89a92a"])),u(.24,.63))
        grid("BloomGown",leaf,[[(p+d*f+side*(k*length*w)+normal*.014*w*(1-abs(k)),
                          (0,0),tint(color,(.56+.58*f)*(.91+k*.2))) for k in [-1,0,1]]
                          for f,w in [(0,0),(.52,.41),(.78,.32),(1,.03)]])


def wardrobe():
    gown()
    joint("Canopy","Head",(0,.015,1.783))
    foliage("Canopy",(0,.021,1.839),(.323,.299,.25),1390,.049)
    for s in (-1,1):
        foliage("Canopy",(s*.236,.035,1.543),(.091,.177,.27),303,.049)
        flower("Canopy",V((s*.238,-.177,1.668)),.052)
        flower("Canopy",V((s*.266,-.158,1.585)),.039)
    flower("Canopy",V((-.086,-.26,1.952)),.043)
    joint("BloomSkirt","Hips",(0,0,.71))
    foliage("BloomSkirt",(0,.01,.712),(.404,.326,.243),1140,.069)
    joint("BloomCollar","Chest",(0,0,1.018))
    foliage("BloomCollar",(0,-.006,1.029),(.245,.229,.184),427,.06)
    for side in [-1,1]:
        foliage("BloomCollar",(side*.115,-.099,1.082),(.122,.124,.09),108,.051)
    for k in "LR":
        center=rest["Arm"+k].lerp(rest["Elbow"+k],.45)
        joint("BloomSleeve"+k,"Arm"+k,center)
        foliage("BloomSleeve"+k,center,(.102,.102,.129),138,.047)
        for name,parent,z in [("BloomCuff","Hand",-.012),("BloomBoot","Foot",.012)]:
            c=rest[parent+k]+V((0,0,z))
            joint(name+k,parent+k,c)
            w=.096 if parent=="Foot" else .078
            foliage(name+k,c,(w,w,w*.76),86,.047)
    # Root the stem inside the second finger throughout its growth.
    p=V((-.421,-.103,.532))
    joint("Gift","HandR",p)
    strand("Gift",[p,p+V((.006,-.081,-.083)),p+V((.019,-.197,-.114))],
           [.006,.004,.003],vine,twig,7)
    blade("Gift",p+V((.006,-.081,-.083)),(.061,-.015,-.009),.021,rgb("8fba2d"))
    flower("Gift",p+V((.019,-.197,-.114)),.086)
    for name,obj in O.items():
        if name.startswith(("Canopy","Bloom","Gift")):
            obj.scale=(.00001,)*3


def build():
    materials()
    joint("Root")
    joint("Hips","Root",(0,0,.638))
    joint("Chest","Hips",(0,0,.866))
    joint("Neck","Chest",(0,0,1.18))
    joint("Head","Neck",(0,0,1.323))
    sculpt_head()
    torso()
    for s,k in [(-1,"R"),(1,"L")]:
        arm(s,k)
        leg(s,k)
    if "--animate" in sys.argv:
        wardrobe()
    connecting_roots()
    finalize()
    for key in shapes.values():
        key.value=0
    target=str(OUT/"baby-groot.glb")
    options=dict(filepath=target,export_format="GLB",export_vertex_color="ACTIVE",
                 export_normals=True,export_tangents=True,export_image_format="JPEG",export_jpeg_quality=95)
    if "--animate" not in sys.argv:
        bpy.ops.export_scene.gltf(**options,export_animations=False)
        return
    from groot_motion import animate
    animate(scene,O,shapes,rest,data,options)
    from build_eve import setup_studio
    studio=bpy.data.collections.new("Portrait lighting")
    scene.collection.children.link(studio)
    end=scene.frame_end
    setup_studio(scene,studio)
    # Avoid a large rectangular reflection covering one pupil in Cycles.
    for name in ("Vertical softbox","Front fill","Top edge"):
        studio.objects[name].visible_glossy=False
    studio.objects["Broad cool key"].data.size=2.42
    studio.objects["Broad cool key"].data.size_y=2.65
    scene.view_settings.exposure=.42
    scene.render.fps=24
    scene.frame_end=end
    scene.camera.location=(.86,-7,1.57)
    scene.camera.rotation_euler=(V((0,0,1.02))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    scene.camera.data.ortho_scale=2.34
    scene.render.resolution_x=scene.render.resolution_y=1080
    scene.render.filepath="//Baby Groot.png"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                area.spaces.active.shading.type="MATERIAL"
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"Baby Groot.blend"),compress=True)


if __name__=="__main__":
    build()
