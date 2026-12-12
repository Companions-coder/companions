"""Mesh, material and facial detail helpers for the Bal Ganesh portrait."""
import bpy, bmesh
import numpy as np
from pathlib import Path
from mathutils import Vector as V, Matrix, Euler
from math import pi, tau, sin, cos, atan2

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.name="Bal Ganesh  ·  Portrait"
def group(name):
    c=bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c

face=group("01   Face and trunk")
eyes=group("03   Jade eyes and lids")
G=face
def rgb(h):
    return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1.,)
def mat(label,code,rough=.42,metal=0,coat=0,paint=False,spec=.36,glow=0):
    m=bpy.data.materials.new(label)
    m.diffuse_color=rgb(code)
    m.use_nodes=True
    tree=m.node_tree
    bs=tree.nodes.get("Principled BSDF")
    for key,val in [("Base Color",rgb(code)),("Roughness",rough),("Metallic",metal),
                    ("Coat Weight",coat),("Specular IOR Level",spec)]:
        bs.inputs[key].default_value=val
    if paint:
        node=tree.nodes.new('ShaderNodeVertexColor')
        node.layer_name="Tint"
        node.location=(-530,220)
        tree.links.new(node.outputs[0],bs.inputs['Base Color'])
    if glow:
        bs.inputs['Emission Color'].default_value=rgb(code)
        bs.inputs['Emission Strength'].default_value=glow
    return m
def tint(o,colors):
    # An exported primitive can share a colour channel with a different
    # material on the same mesh. Keep the brocade's base multiplier white.
    mixed=len(o.data.materials)>1
    a=o.data.color_attributes.new(name="Tint",domain='CORNER' if mixed else 'POINT',type='FLOAT_COLOR')
    if mixed:
        colors=np.array(colors)[[c.vertex_index for c in o.data.loops]]
        for poly in o.data.polygons:
            if poly.material_index:
                colors[poly.loop_start:poly.loop_start+poly.loop_total]=1
    a.data.foreach_set('color',np.ascontiguousarray(colors,dtype=np.float32).ravel())
    o.data.color_attributes.active_color=a
def points(o):
    p=np.empty(len(o.data.vertices)*3,np.float32)
    o.data.vertices.foreach_get('co',p)
    return p.reshape(-1,3).astype(float)
def update(o,p):
    o.data.vertices.foreach_set('co',np.ascontiguousarray(p,dtype=np.float32).ravel())
    o.data.update()
def gauss(x,w):
    return np.exp(-(x/w)**2)
def ramp(x,a,b):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)
def mix(a,b,q):
    return a+(np.array(b)-a)*np.clip(np.array(q),0,1)[...,None]
def surface(obj,x,z,start=-1.2):
    ok,pt,n,_=obj.ray_cast(V((x,start,z)),V((0,1,0)),distance=2.)
    if not ok: raise ValueError((obj.name,x,z,'surface missed'))
    return pt.y
def mesh(name,verts,faces,m,flat=False):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.materials.append(m)
    bm=bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
    bm.to_mesh(data)
    bm.free()
    for p in data.polygons:p.use_smooth=not flat
    data.update()
    o=bpy.data.objects.new(name,data)
    G.objects.link(o)
    return o
def rings(n,k,loop=False):
    faces=[(j*k+i,j*k+(i+1)%k,((j+1)%n)*k+(i+1)%k,((j+1)%n)*k+i)
           for j in range(n if loop else n-1) for i in range(k)]
    if not loop:
        faces.extend([tuple(range(k-1,-1,-1)),tuple(range((n-1)*k,n*k))])
    return faces
def oval(name,c,r,m,n=26,angles=None):
    rot=angles if isinstance(angles,Matrix) else Euler(angles or (0,0,0)).to_matrix()
    c=V(c)
    q=n//2
    v=[c+rot@V((0,0,-r[2]))]
    for i in range(1,q):
        a=pi*i/q
        for j in range(n):
            b=tau*j/n
            v.append(c+rot@V((r[0]*sin(a)*cos(b),r[1]*sin(a)*sin(b),-r[2]*cos(a))))
    k=len(v)
    v.append(c+rot@V((0,0,r[2])))
    f=[tuple(i+1 for i in face) for face in rings(q-1,n)[:-2]]
    f.extend((0,1+(i+1)%n,1+i) for i in range(n))
    f.extend((k,k-n+i,k-n+(i+1)%n) for i in range(n))
    return mesh(name,v,f,m)
def spline(coords,steps=4,loop=False):
    p=np.array(coords,dtype=float)
    n=len(p)
    res=[]
    for i in range(n if loop else n-1):
        a,b,c,d=(p[t%n if loop else min(max(0,t),n-1)] for t in range(i-1,i+3))
        for j in range(steps):
            t=j/steps
            res.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(-a+3*b-3*c+d))))
    if not loop:res.append(p[-1])
    return np.array(res)
def tube(name,ctrl,m,steps=4,sides=10,loop=False,up=(0,1,0)):
    samples=spline(ctrl,steps,loop) if steps>1 else ctrl
    centers=[V(s[:3]) for s in samples]
    n=len(samples)
    verts=[]
    a=V(up)
    for i,p in enumerate(centers):
        tangent=(centers[(i+1)%n if loop else min(i+1,n-1)]-centers[i-1 if loop else max(0,i-1)]).normalized()
        a=a-tangent*a.dot(tangent)
        if a.length<1e-5:a=tangent.orthogonal()
        a.normalize()
        b=tangent.cross(a)
        r=max(.00007,samples[i][3])
        h=r if len(samples[i])==4 else max(.00007,samples[i][4])
        verts.extend(p+a*(r*cos(tau*j/sides))+b*(h*sin(tau*j/sides)) for j in range(sides))
    if loop:
        # Distribute the parallel-transport twist over the entire loop.
        t=(centers[1]-centers[-1]).normalized()
        first=(verts[0]-centers[0]).normalized()
        end=a-t*a.dot(t)
        angle=atan2(t.dot(end.cross(first)),end.dot(first))
        for j,p in enumerate(centers):
            axis=(centers[(j+1)%n]-centers[j-1]).normalized()
            rot=Matrix.Rotation(angle*j/n,3,axis)
            for k in range(sides):
                ix=j*sides+k
                verts[ix]=p+rot@(verts[ix]-p)
    return mesh(name,verts,rings(n,sides,loop),m)
def hoop(name,fn,r,m,n=56,sides=10):
    return tube(name,[(*fn(i*tau/n),r) for i in range(n)],m,1,sides,True)
def relief(name,contour,depth,m,thickness=.0025,steps=4,soft=.00055):
    # Interpolate the perimeter, triangulate it in the drawing plane and
    # subdivide long spans before fitting it to the actual curved surface.
    from mathutils.geometry import tessellate_polygon
    p=spline(contour,steps,True) if steps>1 else contour
    b=bmesh.new()
    vs=[b.verts.new((x,z,0)) for x,z in p]
    plane=[v.co.copy() for v in vs]
    for tri in tessellate_polygon([plane]):
        b.faces.new([vs[j] for j in tri])
    for it in range(4):
        edges=[e for e in b.edges if e.calc_length()>.016]
        if not edges:break
        bmesh.ops.subdivide_edges(b,edges=edges,cuts=1,use_grid_fill=True)
        bmesh.ops.triangulate(b,faces=b.faces[:])
    b.verts.index_update()
    v=[(o.co.x,depth(o.co.x,o.co.y),o.co.y) for o in b.verts]
    n=len(v)
    v.extend([(x,y+thickness,z) for x,y,z in v])
    faces=[tuple(l.index for l in t.verts) for t in b.faces]
    faces.extend([tuple(i+n for i in reversed(f)) for f in faces])
    for e in b.edges:
        if e.is_boundary:
            i,j=[x.index for x in e.verts]
            faces.append((i,j,j+n,i+n))
    b.free()
    ob=mesh(name,v,faces,m,True)
    if soft:
        mod=ob.modifiers.new("Hand polished edge","BEVEL")
        mod.width=soft
        mod.segments=3
        mod.angle_limit=.85
        mod.use_clamp_overlap=False
    return ob

peach=mat("Apricot   ·   complexion","EBA877",.43,paint=True,spec=.41)
p=peach.node_tree.nodes.get('Principled BSDF')
p.inputs['Subsurface Weight'].default_value=.095
p.inputs['Subsurface Scale'].default_value=.046
smooth=mat("Peach   ·   lids","E9A477",.51)
flush=mat("Umber   ·   inside rim","B36748",.61)
cream=mat("Warm carved ivory","FFF4D8",.36,coat=.11)
gold=mat("Marigold   ·   burnished gold","F8C450",.265,.71,.18)
bright=mat("Lemon gold   ·   chasing","FFE085",.295,.56,.12)
tilak=mat("Kumkum   ·   vermilion","931D0C",.58,spec=.14)
brow=mat("Cinnamon   ·   eyebrows","713019",.56)
lash=mat("Dark lashes","30140E",.59,spec=.17)
lock=mat("Auburn   ·   curls","481609",.53,spec=.21)
iris=mat("Malachite   ·   iris","0D493B",.32,paint=True,spec=.08)
glint=mat("Window light   ·   catchlight","FDFFFF",.35,glow=.8)
def pigment(o,base,details=()):
    p=points(o)
    c=np.tile(np.array(rgb(base)),(len(p),1))
    for h,w in details:c=mix(c,rgb(h),w)
    tint(o,c)
def markings(head):
    global G
    G=face
    def follow(x,z):return surface(head,x,z)-.00135
    for s in (-1,1):
        prong=[(.029,1.831),(.039,1.808),(.039,1.779),(.026,1.766),
               (.012,1.775),(.007,1.77),(.019,1.757),(.025,1.741),
               (.049,1.754),(.056,1.780),(.048,1.810),(.033,1.837),(.032,1.844)]
        relief("Tilak   ·   trident",[(.017+s*u,v) for u,v in prong],follow,tilak,.003,4,0)
    relief("Tilak   ·   flame",[(.017,1.848),(.003,1.81),(.017,1.77),(.031,1.81)],follow,tilak,.003,5,0)
    for z,w,h in [(1.740,.017,.028),(1.697,.009,.009)]:
        relief("Tilak   ·   bindu",[(.017+w*cos(i*tau/40),z+h*sin(i*tau/40)) for i in range(40)],follow,tilak,.003,1,0)
    for x,z,w,h in [(.027,1.479,.045,.031),(.029,1.418,.040,.029),(.031,1.357,.035,.026),
                    (.033,1.302,.030,.022),(.032,1.251,.024,.019)]:
        line=[(x+w*t,z-h*(abs(t)**1.45)*.95) for t in np.linspace(-1,1,21)]
        base=[(x+w*t,z-h-h*(abs(t)**1.45)*.95) for t in np.linspace(1,-1,21)]
        relief("Vermilion chevron",line+base,follow,tilak,.003,1,0)
