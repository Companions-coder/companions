"""Deterministic UV paint for the little compactor. All maps are generated locally."""
import bpy
import numpy as np

# Each patch is sampled in the local plane of a part. Charcoal, tool steel,
# faded construction paint, rubber and dirty alloy share an embedded atlas.
YELLOW, DOOR, SILVER, IRON, SOOT, TIRE, BRASS, BONE, RED, WHITE, SHADE, AMBER, BLUE, MUD, CREAM, GREEN = range(16)
PALETTE = [
    "f8ae31","ffc240","b4afa1","756c61","302c29","4b4035","aa6c32","e5dfcc",
    "c72c24","f4efdb","19181b","e57925","29333a","615447","d6c5ad","538230"
]
TILE = 512

def maps():
    size = TILE * 4
    atlas = np.empty((size,size,4),np.float32)
    atlas[:,:,3] = 1.
    y,x = np.mgrid[0:1:complex(TILE),0:1:complex(TILE)].astype('f')
    rng = np.random.default_rng(723)
    def noise(u,v=None):
        v = v or u
        px=x*u; py=y*v
        i,j=px.astype(int),py.astype(int)
        a,b=px-i,py-j
        a=a*a*(3-2*a); b=b*b*(3-2*b)
        m=rng.standard_normal((v+2,u+2))
        return ((1-b)*((1-a)*m[j,i]+a*m[j,i+1]) + b*((1-a)*m[j+1,i]+a*m[j+1,i+1])).astype('f')
    def blend(a,b,t):
        return a+(np.asarray(b)-a)*np.clip(t,0,1)[...,None]
    for k,hexcode in enumerate(PALETTE):
        paint=np.array(list(bytes.fromhex(hexcode)),np.float32)/255
        dust = noise(8)*.4+noise(30)*.34+noise(100)*.25+noise(256)*.19
        grain=rng.standard_normal(x.shape).astype('f')
        streak=noise(120,5)*.65+noise(220,10)*.35
        edge=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))
        border=np.exp(-edge*31)
        metal = k in [SILVER, IRON, BRASS, CREAM, MUD]
        enamel = k in [DOOR,YELLOW,AMBER]
        chips=border*.77+dust*.31+grain*.055
        value = .98+.085*dust+.031*grain+.028*streak - border*.13
        if metal: value += noise(3,255)*.028
        if k==DOOR:
            # Worn patch, old circular paint scar and drips seen on the front hatch.
            mark=np.hypot((x-.335)*1.42,y-.45)
            arc=np.exp(-((mark-.136+.019*dust)/.041)**2) * np.clip((y-.36)*6,0,1)
            chips+=.78*arc+.52*np.exp(-y*12)+.14*np.maximum(streak,0)*np.exp(-y*5)
            value-=.32*arc+.15*np.exp(-y*12)
            for cx in (.132,.486,.81):
                value-=.13*np.exp(-abs(x-cx)*185)*np.exp((y-1)*6)
        if k in (TIRE,MUD):
            value+=.24*dust+.064*grain+.08*streak
            chips+=.23*grain+.2*dust
        if enamel: value += .05*y
        base=paint*value[...,None]
        oxidized=np.array([.40,.198,.11] if enamel else [.275,.213,.166])*(.89+.22*dust+.13*grain)[...,None]
        base=blend(base,oxidized,(chips-.394)*2.25)
        base=blend(base,np.array([.222,.177,.15]),(chips-.80)*3.7)
        base=blend(base,np.array([.81,.756,.67]),(chips-1.04)*5)
        # Directional scuffs catch the light on the path of moving parts.
        for _ in range(18):
            px,py=rng.random(2)
            rate=rng.uniform(-.8,.8)
            d=abs(y-py-rate*(x-px))
            scar=np.exp(-d*780)*np.exp(-((x-px)/rng.uniform(.015,.092))**2)
            base+=scar[...,None]*rng.uniform(-.32,.34)
        a=k//4*TILE; b=k%4*TILE
        atlas[a:a+TILE,b:b+TILE,:3]=np.clip(base,0,1)
    tex=bpy.data.images.new("Enamel, oxidation and brushed steel",width=size,height=size,alpha=False)
    tex.colorspace_settings.name='sRGB'
    tex.pixels.foreach_set(atlas.ravel())
    tex.update()
    tex.pack()
    result=[]
    for title,rough,metal in [('Workbench patina',.57,.27),('Gunmetal',.38,.63),('Rubber pads',.82,.04)]:
        material=bpy.data.materials.new(title)
        material.use_nodes=True
        tree=material.node_tree
        shader=tree.nodes.get('Principled BSDF')
        shader.inputs['Metallic'].default_value=metal
        shader.inputs['Roughness'].default_value=rough
        paint=tree.nodes.new('ShaderNodeTexImage')
        paint.location=(-380,240)
        paint.image=tex
        tree.links.new(paint.outputs['Color'],shader.inputs['Base Color'])
        result.append(material)
    return result
