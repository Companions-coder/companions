"""Build a new, editable Blender portrait for Bal Ganesh and the desktop rig.

Run python tools/ganesh_sculpt.py, then blender -b --factory-startup
--disable-autoexec -P tools/ganesh_portrait.py. No interactive scene is used.
"""
from pathlib import Path
from math import pi, tau, sin, cos, sqrt
import sys
import bpy
import bmesh
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ganesh_geometry as b
from ganesh_geometry import (mesh, oval, surface, pigment, tube, spline, rings, points,
                        gauss, ramp, mix, rgb, tint, peach, gold, bright, cream)

out = b.ROOT / "build" / "bal" / "portrait"
b.scene.name = "Bal Ganesh • portrait study"
data = np.load(out/"sculpt.npz")
b.G = b.face
head = mesh("Face and trunk", data["vertices"], data["faces"], peach)
bpy.context.view_layer.update()
x,y,z = points(head).T
u = abs(x-.017)
light = ramp(-y,.02,.18)
pigment(head, "EFA880", [
    ("FBD4AB", gauss(z-1.78,.16)*light*.26),
    ("C47657", gauss(u-.167,.11)*gauss(z-1.60,.078)*light*.32),
    ("FFCD9F", gauss(u-.170,.082)*gauss(z-1.558,.056)*light*.48),
    ("EF5258", gauss(u-.252,.094)*gauss(z-1.450,.069)*light*.74),
    ("B35E46", gauss(u-.151,.030)*gauss(z-1.38-.55*(u-.15),.019)*light*.53),
    ("EA8C72", ramp(-y,.435,.60)*.55),
])
def ear(s):
    b.G = b.face
    # A rolled helix, shallow concha and soft hanging lobe. The fan folds
    # backwards towards its upper rim and curls forward again near the gold hoop.
    line = spline([(.269,1.596),(.337,1.697),(.423,1.736),(.503,1.742),
       (.566,1.714),(.602,1.666),(.611,1.625),(.593,1.584),
       (.565,1.527),(.533,1.484),(.486,1.448),(.445,1.410),
       (.407,1.349),(.349,1.327),(.299,1.367),(.262,1.460)],6,True)
    sections = spline([(.003,.018),(.34,.016),(.55,-.006),(.70,-.049),
        (.79,-.081),(.855,-.099),(.921,-.094),(.974,-.074),(1,-.044),
        (.986,-.012),(.88,.033),(.68,.077),(.37,.101),(.003,.105)],3)
    coords, shade, blush = [],[],[]
    for j,(r,v) in enumerate(sections):
        for px,pz in line:
            a = .447+(px-.447)*r
            h = 1.532+(pz-1.532)*r
            fold = gauss(a-.359,.074)*gauss(h-1.52+.72*(a-.365),.033)
            lobe = gauss(h-1.358,.092)*gauss(a-.372,.088)
            depth = .54*(a-.401)+.19*(h-1.55)+.86*v - .031*fold - .032*lobe + .046*gauss(a-.313,.060)
            coords.append((.017+s*a,depth,h))
            shade.append((1-ramp(r,.32,.86))*(.98 if j<21 else .18)+.16*fold)
            blush.append((1-ramp(r,.72,.98))*.59 + .3*lobe)
    o = mesh("Fluted ear "+str(s), coords, rings(len(sections),len(line)), peach)
    pigment(o, "F5AB80",[("F87769",np.array(blush)),("D05E45",np.array(shade)*.63)])
    cx,cy,h = .017+s*.352,-.132,1.327
    b.hoop("Gold sleeper",lambda a:(cx+.032*cos(a),cy+.022*cos(a)*s+.032*sin(a),h+.042*sin(a)),.0053,gold)
    for k in range(-2,3):
        oval("Seed gold",(cx+k*.012,cy-.029+k*s*.009,h-.041+.004*k*k),(.0078,)*3,bright,16)
    oval("Hanging gold drop",(cx,cy-.029,h-.056),(.0075,.008,.012),gold,16)
    tube("Temple curl",[(.017+s*a,d,h,r,w) for a,d,h,r,w in [
        (.304,-.071,1.869,.035,.035),(.325,-.120,1.818,.047,.045),
        (.341,-.130,1.752,.045,.032),(.34,-.125,1.678,.035,.019),
        (.329,-.129,1.610,.017,.014),(.332,-.144,1.581,.010,.010),
        (.347,-.159,1.570,.006,.006),(.360,-.165,1.581,.0006,.0006)]],b.lock,6,22)
    tube("Ivory tusk",[(.017+s*a,d,h,r) for a,d,h,r in [
        (.139,-.203,1.393,.018),(.148,-.262,1.372,.0185),
        (.152,-.292,1.351,.014),(.162,-.310,1.337,.008),
        (.173,-.318,1.334,.0015)]],cream,7,24)

def folded(ob, coordinates):
    ob.shape_key_add(name="Open")
    key = ob.shape_key_add(name="Closed")
    key.data.foreach_set("co",np.array(coordinates,dtype=np.float32).ravel())

def strip(name, rows, closed, mat, thickness):
    # Closed surface with an inset back and a matching lid morph.
    m,n = len(rows),len(rows[0])
    f = [(i*n+j,i*n+j+1,(i+1)*n+j+1,(i+1)*n+j) for i in range(m-1) for j in range(n-1)]
    k=m*n
    f += [tuple(v+k for v in reversed(face)) for face in f]
    edge = list(range(n))+list(range(2*n-1,k,n))+list(range(k-2,k-n-1,-1))+list(range(k-2*n,0,-n))
    f.extend((a,a+k,c+k,c) for a,c in zip(edge,edge[1:]+edge[:1]))
    def volume(r):
        v=np.array(r).reshape((-1,3))
        return np.vstack((v,v+[0,thickness,0]))
    o=mesh(name,volume(rows),f,mat)
    folded(o,volume(closed))
    return o

def eye(s):
    b.G=b.eyes
    # Both rims meet on the real cheek surface. The upper rim carries the lashes.
    cx=.017+s*.171
    def lid(u):
        x=cx+s*u*.090
        edge=1.530+.0015*u
        curve=sqrt(max(.00015,1-u*u))
        return x,edge+.097*curve,edge-.031*curve,edge-.024*curve
    def skin(x,h):
        return surface(head,x,h)
    def eye_surface(x,h):
        u=(x-cx)/.090
        _,hi,lo,_=lid(u*s)
        # Let the edges of the cornea meet the sculpt continuously.
        return skin(x,h)-.002-.021*max(0,(hi-h)*(h-lo)/.0041)
    line=np.sin(np.linspace(-1.561,1.561,73))
    front,closed=[],[]
    for u in line:
        x,top,lower,seam=lid(u)
        row=[]; blink=[]
        for t in np.linspace(0,1,47):
            h=lower+t*(top-lower)
            row.append((x,eye_surface(x,h),h))
            blink.append((x,skin(x,seam)+.003,seam+(t-.5)*.0007))
        front.append(row); closed.append(blink)
    ob=strip("Eye "+str(s),front,closed,b.iris,.058)
    x,y,z=points(ob).T
    dx=(x-(cx-s*.012))/.059
    dz=(z-1.556)/.063
    r=np.hypot(dx,dz)
    a=np.arctan2(dz,dx)
    band=.13+.75*ramp(-dz,-.16,.88)+.045*np.sin(a*73+6*r)+.036*np.cos(a*45)
    color=mix(rgb("14161B"),rgb("427662"),band)
    color=mix(color,rgb("061316"),ramp(r,.82,1.00))
    color=mix(color,rgb("0C070B"),1-ramp(r,.672,.709))
    white=mix(rgb("FFF2E9"),rgb("A17867"),.42*ramp(abs(x-cx),.045,.096)+.30*ramp(dz,.44,1.11))
    tint(ob,mix(color,white,ramp(r,.97,1.035)))
    for dx,dz,r in [(-.022,.028,.0115),(.017,.012,.004)]:
        px=cx-s*.012+dx
        h=1.556+dz
        ob=oval("Silk reflection",(px,eye_surface(px,h)-.002,h),(r,.006,r*.95),b.glint,20)
        p=points(ob)
        p[:,1]+=.069
        p[:,2]=1.51
        folded(ob,p)
    # The skin itself becomes the closed eyelid. The dark rim and lashes
    # touch it at full closure and never leave a separate cap on the cheek.
    lash=[]; down=[]
    for u in line:
        x,h,_,seam=lid(u)
        width=.001+.0036*sqrt(1-u*u)
        lash.append((x,eye_surface(x,h)-.001,h,width))
        down.append((x,skin(x,seam)-.002,seam))
    ob=tube("Fine kohl",lash,b.lash,1,10)
    p=points(ob).reshape((len(line),10,3))
    p+=np.array(down)[:,None,:]-np.array(lash)[:,None,:3]
    folded(ob,p)
    for u in np.linspace(.04,.985,17):
        x,h,_,seam=lid(u)
        y=eye_surface(x,h)-.003
        length=.006+.012*u
        ob=tube("Tapered eyelash",[(x,y,h,.00145),
            (x+s*length*.48,y-.008,h+.004,.00122),
            (x+s*length,y-.010,h+.009,.00017)],b.lash,2,6)
        p=points(ob)
        p[:,1]+=skin(x,seam)-y-.003
        p[:,2]=seam-(p[:,2]-h)*.50
        folded(ob,p)
    path=[]
    for u,h,r in spline([(.103,1.720,.002),(.115,1.728,.009),
                       (.149,1.737,.012),(.193,1.735,.010),
                       (.234,1.718,.0073),(.266,1.692,.0046),(.277,1.678,.0006)],7):
        x=.017+s*u
        path.append((x,skin(x,h)-.001,h,.0038,r))
    tube("Arched brow",path,b.brow,1,12)

def tip():
    b.G=b.face
    x,y,z = -.106,-.579,1.061
    oval("Trunk lip",(x,y,z),(.052,.026,.037),b.smooth,40,(-.28,0,0))
    for s in (-1,1):
        cx=x+.021*s
        oval("Nostril",(cx,y-.022,z+.004),(.010,.005,.013),b.flush,20)
        b.hoop("Nostril rim",lambda a:(cx+.011*cos(a),y-.022-.002*sin(a),z+.004+.013*sin(a)),.0022,b.smooth,32,8)
    # Keep the vermilion on the centreline as the trunk curves.
    for o in b.face.objects:
        if not o.name.startswith('Vermilion'):continue
        p=points(o)
        for i,(a,d,h) in enumerate(p):
            shift=.008+.011*ramp(h,1.495,1.208)
            p[i,0]-=shift
            p[i,1]=d+surface(head,a-shift,h)-surface(head,a,h)
        b.update(o,p)

for side in [-1,1]:
    ear(side)
    eye(side)
b.markings(head)
tip()
bpy.context.view_layer.update()
parts=list(b.face.objects)+list(b.eyes.objects)
issues=[]
for part in parts:
    bm=bmesh.new()
    bm.from_mesh(part.data)
    if not all(e.is_manifold for e in bm.edges) or bm.calc_volume(signed=True)<=0:
        issues.append(part.name)
    bm.free()
    part.select_set(True)
if issues:
    raise ValueError(issues)
print("Manifold portrait parts",len(parts),flush=True)
result=bpy.ops.export_scene.gltf(filepath=str(out/"Portrait.glb"),export_format="GLB",
    use_selection=True,export_vertex_color="MATERIAL",export_animations=False,
    export_yup=True,export_lights=False,export_cameras=False,export_texcoords=False,
    export_morph=True, export_morph_normal=False)
assert result=={"FINISHED"}
bpy.ops.object.select_all(action='DESELECT')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/"Portrait.blend"),compress=True)
