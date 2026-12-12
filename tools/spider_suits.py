"""Rounded 3D suit patterns for the three tiny desktop companions.

All distances use the shared rig's Blender units. The front of a mask is -Y.
Panels and piping follow the same surfaces as the underlying fabric.
"""
from math import cos, exp, sin, pi, tau, sqrt
from mathutils import Vector


def fabric(b, variant):
    colors = {
        "classic": ("174dc5", "ed1931", "13101d", "1c1826", "101524", "e9faff"),
        "miles":   ("202239", "262841", "fb183a", "e1213c", "fc2941", "e7fbff"),
        "gwen":    ("3b276c", "fcfcff", "b92c8c", "f86cce", "11d9e6", "fffaff"),
    }
    palette = dict(zip(("body", "mask", "rim", "web", "mark", "lens"), colors[variant]))
    palette.update(red="ec1631", trim="0c1022", lining="482870", cuff="822578",
                   shoe="19cfdb", hem="eff3ff", glint="ffffff")
    result = {}
    for name, color in palette.items():
        mat = b.material(name.title(), color, .199 if name in ("rim", "lens", "glint") else .485)
        shader = mat.node_tree.nodes.get("Principled BSDF")
        if name in ("lens", "glint"):
            shader.inputs["Emission Color"].default_value = mat.diffuse_color
            shader.inputs["Emission Strength"].default_value = .215 if name == "lens" else 1.5
            shader.inputs["Coat Weight"].default_value = .35
        if name in ("body", "mask", "red", "lining", "cuff"):
            shader.inputs["Sheen Weight"].default_value = .11
            shader.inputs["Sheen Tint"].default_value = mat.diffuse_color
        if name == "rim":
            shader.inputs["Coat Weight"].default_value = .38
        if name == "web":
            shader.inputs["Specular IOR Level"].default_value = .15
        result[name] = mat
    return result


def surface(b, name, fn, cols, rows, finish, bone, closed=False, reverse=False):
    stride = cols if closed else cols + 1
    points = [fn(i/cols, j/rows) for j in range(rows+1) for i in range(stride)]
    faces = []
    for j in range(rows):
        for i in range(cols):
            a, c = j*stride+i, j*stride+(i+1)%stride
            f = (a, c, c+stride, a+stride)
            faces.append(f[::-1] if reverse else f)
    return b.mesh(name, points, faces, finish, bone)


def spline(rows, phase):
    p = min(1, max(0, phase)) * (len(rows)-1)
    index = min(len(rows)-2, int(p))
    t = p-index
    a, b, c, d = [rows[max(0, min(len(rows)-1, index+i))] for i in (-1, 0, 1, 2)]
    return tuple(q + .5*t*(r-p + t*(2*p-5*q+4*r-s + t*(3*(q-r)+s-p)))
                 for p, q, r, s in zip(a,b,c,d))


def mask(b, variant, pal):
    gwen = variant == "gwen"
    miles = variant == "miles"
    center = Vector((0, -.092 if gwen else -.045, 1.408))
    rx, ry, rz = (.378, .363, .407) if gwen else (.421, .399, .449)

    def project(normal, offset=0):
        x, y, z = normal
        taper = 1 + .084*z - .041*z*z
        return center + Vector((x*(rx*taper+offset), y*(ry*(1+.06*z)+offset), z*(rz+offset)))

    def ball(u, v):
        a, p = u*tau, (v-.5)*(pi-.0002)
        return project((sin(a)*cos(p), -cos(a)*cos(p), sin(p)))

    surface(b, "Mask", ball, 80, 52, pal["mask"], "Head", True)
    if not gwen:
        # The radial web converges just below the inner corners of the eyes.
        def strand(a, r):
            n, k = -cos(r), cos(a)*sin(r)
            return project((sin(a)*sin(r), n*cos(.248)-k*sin(.248), n*sin(.248)+k*cos(.248)), .001)

        for j in range(12):
            degrees = j*tau/12
            b.tube("Mask meridian", [strand(degrees, .061+(pi-.15)*i/64) for i in range(65)],
                   .0037 if miles else .0033, pal["web"], "Head", 6)
        for i, r in enumerate((.083, .304, .619, .995, 1.421, 1.863, 2.268, 2.62, 2.918, 3.055)):
            arc = .006 if i in (0,9) else .045*sqrt(sin(r))
            path = [strand(tau*j/144, r-arc*sin(pi*j/12)**2) for j in range(145)]
            b.tube("Mask scallops", path, .0033, pal["web"], "Head", 6)
    if gwen:
        hood(b, pal, center)

    # Lens coordinates are longitude and height on the mask. The lip is
    # slightly raised all around the convex milk-glass inset.
    outline = [( .104,-.22),(.124,.001),(.264,.224),(.6,.422),(1.031,.48),
               (1.164,.40),(1.157,.129),(1.014,-.153),(.729,-.366),(.4,-.408),(.184,-.35)]
    if miles:
        outline = [(.09,-.19),(.118,.04),(.289,.295),(.605,.45),(.965,.457),
                   (1.127,.326),(1.116,.04),(.955,-.194),(.682,-.372),(.386,-.406),(.151,-.32)]
    if gwen:
        outline = [(.10,-.21),(.155,.041),(.389,.244),(.749,.393),(1.016,.408),
                   (1.118,.249),(1.068,-.061),(.86,-.286),(.60,-.416),(.318,-.411),(.155,-.334)]
    mid = Vector((.554, -.025))
    path = b.sample_line(outline, 6, True)
    for sign in (-1,1):
        def on_face(p, lift):
            a, z = p
            z = z*1.075 + .014
            h = sqrt(1-z*z)
            return project((sign*sin(a)*h, -cos(a)*h, z), lift)

        def lens(rings, mat, name):
            count = len(path)
            points = [on_face(mid.lerp(p, scale), lift) for scale,lift in rings for p in path]
            faces = b.ring_faces(len(rings),count,False)
            if rings[-1][0] < .05:
                faces.append(tuple(range(len(points)-count,len(points))))
            if sign == 1:
                faces = [tuple(reversed(f)) for f in faces]
            b.mesh(name, points, faces, mat, "Lenses")
        inner = .793 if miles else .833
        lens([(1.025,-.003),(1.024,.009),(1,.019),(.935,.026),
              (inner+.032,.025),(inner,.021),(inner-.022,.010)], pal["rim"], "Raised lens frame")
        lens([(inner+.018,.016)] + [(inner*(1-.12*i),.020+.027*(1-(1-.12*i)**2))
                                    for i in range(9)], pal["lens"], "Porcelain lens")
        # A short, curved specular glint on the lacquered frame.
        glint = [on_face(mid.lerp(path[i], .92), .027) for i in range(13, 23)]
        b.tube("Lacquer glint", glint, [.001+.0037*sin(pi*j/9) for j in range(10)],
               pal["glint"], "Lenses", 6)

        # A small softbox highlight follows the curved eye rather than a
        # screen-space marker, even on a full head turn.
        if sign == -1:
            dot = on_face((.623,.167),.039)
            b.ellipsoid("Reflection", dot, (.016,.011,.016),pal["glint"],"Lenses",rings=8,sides=12)

        # Taper both ends and wrap a closed eyelid around the mask.
        def eyelid(u, v, lift, height):
            a = .132+.944*u
            z = -.029-.134*sin(pi*u) + .141*u + height*(v-.5)*sin(u*pi)**.58
            return on_face((a, z), lift)
        for width, depth, color in ((.183, .012, "rim"), (.081, .016, "lens")):
            surface(b, "Sleep lens", lambda u,v: eyelid(.002+u*.996,v,depth,width),
                    36, 4, pal[color], "Eyelids", reverse=sign<0)


def hood(b, pal, center):
    # The front opening flares at the lower corners, narrowing around the chin.
    def rim(a):
        c, s = cos(a), sin(a)
        x = .421*c*(1-.223*s+.186*sin(2*a)**2)
        z = .441*s+.008+.05*abs(c)**4
        y = -.166-.105*s-.076*c*c
        return Vector((x,y,z))

    def shell(a, t):
        start = rim(a)
        v = t*pi/2
        scale = cos(v)**.75
        y = start.y + (.57-start.y)*sin(v)
        return center + Vector((start.x*scale*(1+.13*sin(v)), y,
                                start.z*scale*(1+.105*sin(v))-.18*t*t))

    surface(b, "Silk hood", lambda u,v: shell(u*tau,v*.9998), 76, 31, pal["mask"], "Head", True, True)

    def lining(a,t,lift=0):
        point = rim(a)
        scale = 1-.45*t
        return center+Vector((point.x*scale,point.y+t*.244-lift,point.z*scale))
    surface(b, "Violet lining", lambda u,v: lining(u*tau,v),72,16,pal["lining"],"Head",True)
    surface(b, "Rolled hem",
            lambda u,v: center + rim(u*tau) + .018*Vector((cos(tau*u)*cos(tau*v),
                    sin(tau*v),sin(tau*u)*cos(tau*v))), 120, 16, pal["hem"], "Head", True, True)
    for i in range(22):
        b.tube("Hood thread", [lining(tau*i/22, j/12, .004) for j in range(13)],
               .0029, pal["web"], "Head", 6)
    for i in (.13,.3,.47):
        b.tube("Hood web", [lining(tau*j/176, i+.04*sin(pi*j/8)**2, .005)
                            for j in range(177)],.0026,pal["web"],"Head",6)


def suit(b, variant, pal):
    gwen, classic = variant == "gwen", variant == "classic"
    # Smooth compact chest, slight waist, round hips.
    profile = [(.43,.004,.004),(.442,.096,.087),(.472,.146,.125),
               (.524,.164,.142),(.605,.158,.131),(.69,.165,.139),
               (.796,.203,.156),(.869,.21,.151),(.932,.185,.124),
               (.987,.116,.094),(1.046,.088,.08),(1.082,.008,.008)]

    def chest(a,t,d=0):
        z,x,y = spline(profile,t)
        return Vector(((x+d)*sin(a),-(y+d)*cos(a),z))

    surface(b, "Suit", lambda u,v: chest(tau*u,v), 64, 56, pal["body"], "Spine", True)
    if classic:
        def panel(u,v,lift=.002):
            width = .569 + .295*v**2 + .57*v**6
            return chest((2*u-1)*width, .315+.483*v, lift)

        surface(b, "Scarlet bib", panel, 24,26,pal["mask"], "Spine")
        surface(b, "Waistband", lambda u,v: chest(u*tau,.276+.085*v,.004),
                56,6,pal["mask"],"Spine",True)
        for k in range(7):
            b.tube("Suit rib", [panel(k/6,.052+.948*j/24,.003) for j in range(25)],.0028,pal["web"],"Spine",6)
        for v in (.19,.397,.57,.761,.93):
            b.tube("Suit arc", [panel(j/60,v-.018*sin(pi*j/10)**2,.0035)
                                for j in range(61)],.0025,pal["web"],"Spine",6)
        for i in range(18):
            b.tube("Belt piping", [chest(tau*i/18,.276+j*.085/8,.0045) for j in range(9)],
                   .0026,pal["web"],"Spine",6)
    elif gwen:
        surface(b, "Ghost chevron", lambda u,v: chest(u*tau, .469+.4*v+.135*abs(sin(u*tau))*(1-v),.002),
                72,22,pal["mask"],"Spine",True)
    else:
        for sign in (-1,1):
            path = [chest(sign*(.024+1.61*(j/40)**1.57),.347+.345*j/40,.002) for j in range(41)]
            b.tube("Crimson chevron", path, [.006+.012*(j/40) for j in range(41)],pal["red"],"Spine",8)
            surface(b, "Shoulder flash", lambda u,v: chest(sign*(.655+1.36*u),.647+.119*v-.05*(1-u),.004),
                    18,8,pal["red"],"Spine",False,sign<0)
    for back in (False,True):
        if back and gwen:
            continue
        def silk(x,v,depth):
            return chest((pi if back else 0)+x, (.554 if back else .576)+v, depth)
        color = pal["red"] if back else pal["mark"]
        for mid,sx,sz in ((-.024,.133,.048),(.032,.101,.025)):
            def body(u,v):
                t = (v-.5)*(pi-.001)
                return silk(sx*cos(t)*cos(tau*u),mid+sz*sin(t),.008+.01*cos(t)*sin(tau*u))
            surface(b,"Spider crest",body,20,14,color,"Spine",True,True)
        for s in (1,-1):
            for p in [[(.042,.012),(.161,.068),(.256,.089),(.347,.06)],
                      [(.067,.003),(.227,.04),(.336,.03),(.42,-.008)],
                      [(.081,-.007),(.244,-.019),(.302,-.069),(.351,-.083)],
                      [(.065,-.024),(.162,-.05),(.19,-.092),(.232,-.116)]]:
                path = [silk(s*x,y,.0088) for x,y in b.sample_line(p,4)]
                b.tube("Spider crest",path,[.0087-.007*(i/(len(path)-1))**2
                                            for i in range(len(path))],color,"Spine",7)


def glove_hand(b, name, sign, hand, thread):
    wrist = b.JOINTS[name("Hand")]

    def local(x, y, z):
        return wrist + Vector((x*sign, y, -z))

    # The metacarpals widen from the cuff and flatten at the knuckles.
    profile = [(-.023,.019,.018),(-.004,.048,.044),(.031,.065,.046),
               (.073,.071,.043),(.094,.065,.035),(.108,.05,.023),(.115,.015,.004)]
    def palm(u, v, lift=0):
        z, w, d = spline(profile, v)
        return local(.007 + (w+lift)*cos(u*tau), -.002+(d+lift)*sin(u*tau), z)
    surface(b, "Glove palm", palm, 32, 24, hand, name("Hand"), True, reverse=sign>0)
    if thread:
        for t in (.29, .527):
            b.tube("Glove stitch", [palm(i/44,t+.027*sin(tau*i/11),.0006)
                                     for i in range(45)], .0018, thread, name("Hand"), 6)
        for u in (.08, .25, .42, .60, .75, .90):
            b.tube("Glove stitch", [palm(u,.22+.444*i/12,.0006) for i in range(13)],
                   .0016, thread, name("Hand"), 6)
    b.tube("Thumb", [local(*p) for p in [(-.021,-.014,.03),(-.036,-.024,.046),
           (-.055,-.032,.062),(-.072,-.038,.078),(-.081,-.044,.094),
           (-.083,-.048,.106),(-.082,-.05,.111),(-.081,-.05,.114)]],
           [.016,.03,.029,.024,.022,.017,.011,.003], hand, name("Thumb"), 18)
    # Blend the skin across the first crease and the knuckle of each fingertip.
    for digit, x, length, radius in (("Index",-.037,.103,.0197), ("Fingers",-.006,.111,.020),
                                      ("Fingers",.025,.101,.0192), ("Pinky",.055,.079,.0174)):
        centers, radii = [], []
        for t, r in [(-.17,.41),(-.06,.94),(.09,1),(.25,.96),(.36,.92),
                     (.45,.94),(.54,.91),(.69,.87),(.81,.86),(.88,.79),
                     (.94,.66),(.984,.4),(1,.07)]:
            centers.append(local(x+(x-.009)*.29*t, -.002-.014*t*t, .09+t*length))
            radii.append(radius*r)
        obj = b.tube(digit, centers, radii, hand, None, 16)
        groups = [obj.vertex_groups.new(name=name(bone)) for bone in ("Hand", digit, digit+"Tip")]
        for i, p in enumerate(centers):
            z = wrist.z-p.z
            root = min(1,max(0,(.101-z)/.022))
            tip = min(1,max(0,(z-.119)/.033))
            for group, weight in zip(groups, (root,1-root-tip,tip)):
                if weight > 0:
                    group.add(list(range(i*16,i*16+16)),weight,"REPLACE")


def joint_weights(b, obj, upstream, downstream, width):
    # The same joint field deforms the cloth, piping and raised panels.
    # Treating each stripe as a rigid object makes it peel off a flexed elbow.
    joint = .607 if downstream == "Pelvis" else b.JOINTS[downstream].z
    a, c = [obj.vertex_groups.get(key) or obj.vertex_groups.new(name=key)
            for key in (upstream, downstream)]
    for vertex in obj.data.vertices:
        t = max(0, min(1, .5+(joint-vertex.co.z)/(2*width)))
        if t == 0 and len(vertex.groups) and vertex.groups[0].group == a.index:
            continue
        if t == 1 and len(vertex.groups) and vertex.groups[0].group == c.index:
            continue
        weight = t*t*(3-2*t)
        a.add([vertex.index], 1-weight, "REPLACE")
        c.add([vertex.index], weight, "REPLACE")


def limbs(b, variant, pal):
    classic, gwen = variant == "classic", variant == "gwen"
    web = pal["web"] if variant != "miles" else pal["trim"]
    for sign, side in ((-1,"L"),(1,"R")):
        def name(part):
            return part+"."+side

        def limb(a,bone,profile,fabric,thread=False):
            start,end = b.JOINTS[name(a)],b.JOINTS[name(bone)]
            # Horizontally aligned rings share position and skin weights at
            # the hinge, including when the arm twists around its long axis.
            width = Vector((-1,0,0))
            forward = Vector((0,1,0))
            def point(u,v,lift=0):
                f,r = spline(profile,v)
                return start.lerp(end,f)+(width*cos(u*tau)+forward*sin(u*tau))*(r+lift)
            surface(b,a,point,32,28,fabric,name(a),True)
            if thread:
                for i in range(7):
                    b.tube("Web piping",[point(i/7,.012+.75*j/18,.0004) for j in range(19)],
                           .0021,web,name(a),5)
                for v in (.095,.31,.517,.716):
                    b.tube("Web piping",[point(i/56,v-.03*sin(pi*i/8)**2,.0004)
                                         for i in range(57)],.0022,web,name(a),5)
            return point

        first_arm = len(b.bpy.context.scene.objects)
        sleeve = limb("UpperArm","Forearm",
                      [(-.32,.003),(-.246,.053),(-.102,.078),(.086,.085),(.36,.082),
                       (.66,.071),(.86,.068),(1,.072)], pal["mask" if gwen else "body"])
        if not gwen:
            surface(b,"Shoulder stripe",lambda u,v:sleeve(u*.36+.32+(.5 if sign<0 else 0),.12+v*.58,.0018),
                    18,16,pal["red"],name("UpperArm"))
        else:
            surface(b,"Lilac sleeve",lambda u,v:sleeve(u*.39+.30+(.5 if sign>0 else 0),.22+v*.49,.0018),
                    18,16,pal["cuff"],name("UpperArm"))
        glove = limb("Forearm","Hand",[(0,.072),(.112,.074),(.267,.079),(.471,.077),
                     (.70,.065),(.948,.054),(1.12,.04),(1.22,.002)],
                     pal["red" if not gwen else "mask"],not gwen)
        if gwen:
            surface(b,"Cuff",lambda u,v:glove(u,.187+v*.365,.002),32,12,pal["cuff"],name("Forearm"),True)
            for i in range(6):
                b.tube("Gauntlet embroidery", [glove(i/6,.19+.36*j/12,.003) for j in range(13)],
                       .003,pal["web"],name("Forearm"),6)
            for v in (.255,.39,.506):
                b.tube("Gauntlet embroidery",[glove(i/48,v-.038*sin(i*pi/8)**2,.003)
                                             for i in range(49)], .0029,pal["web"],name("Forearm"),6)
        for obj in list(b.bpy.context.scene.objects)[first_arm:]:
            joint_weights(b, obj, name("UpperArm"), name("Forearm"), .093)
        glove_hand(b, name, -sign, pal["mask" if gwen else "red"], None if gwen else web)
        first_leg = len(b.bpy.context.scene.objects)
        limb("Thigh","Shin",[(-.36,.001),(-.234,.073),(-.05,.095),(.234,.105),(.486,.099),
                             (.724,.088),(.91,.083),(1,.084)],pal["body"])
        calf = limb("Shin","Foot",[(0,.084),(.11,.085),(.237,.088),(.408,.088),
                    (.624,.081),(.835,.071),(1.11,.057),(1.25,.001)],
                    pal["body" if gwen else "red"],not gwen)
        ankle = b.JOINTS[name("Foot")]
        if gwen:
            surface(b,"Dancer band",lambda u,v:calf(u,.406+v*.068,.003),32,5,pal["shoe"],name("Shin"),True)

        for obj in list(b.bpy.context.scene.objects)[first_leg:]:
            joint_weights(b, obj, name("Thigh"), name("Shin"), .103)

        def boot(u,v,d=0):
            z,y,w,l = spline([(.006,-.052,.006,.011),(.013,-.058,.089,.144),
                       (.031,-.06,.103,.166),(.074,-.059,.105,.158),
                       (.119,-.034,.091,.12),(.154,-.003,.066,.068),(.173,0,.005,.005)],v)
            return Vector((ankle.x+(w+d)*cos(u*tau), y+(l+d)*sin(u*tau),z))
        surface(b,"Rounded boot",boot,40,36,pal["body" if gwen else "red"],name("Foot"),True)
        b.ellipsoid("Toe cushion", (ankle.x,-.055,.031), (.08,.127,.028),
                    pal["shoe" if gwen else "trim"],name("Foot"),rings=8,sides=24)
        sole = pal["shoe" if gwen else "trim"]
        surface(b,"Sole",lambda u,v:boot(u,v*(.441 if gwen else .294),.0018),40,12,sole,name("Foot"),True)
        if not gwen:
            for k in range(7):
                b.tube("Boot piping", [boot(k/7,.291+j*.446/16,.001) for j in range(17)], .00255,web,name("Foot"),6)
            for mid in (.432,.596):
                b.tube("Boot piping", [boot(j/56,mid-.035*sin(pi*j/8)**2,.001) for j in range(57)],
                       .00255,web,name("Foot"),6)


def shade_suit(model, variant):
    # Bake broad occlusion into the cloth only. The gradients follow the
    # surface in the GLB, while the runtime casts shadows from moving limbs.
    mesh = model.data
    attr = mesh.color_attributes.new(name="Occlusion", type="BYTE_COLOR", domain="POINT")
    mesh.color_attributes.active_color = attr
    names = [group.name.split(".")[0] for group in model.vertex_groups]
    for vertex in mesh.vertices:
        x, y, z = vertex.co
        region = names[max(vertex.groups, key=lambda g:g.weight).group]
        a = 1.0
        if region in ("Spine", "Pelvis"):
            collar = exp(-((z-.973)/.128)**2)
            side = min(1, (abs(x)/.2)**3)
            a = (1-.47*collar)*(1-.25*side)*(1-.25*exp(-((z-.474)/.053)**2))
        elif region in ("UpperArm", "Forearm"):
            a = (1-.24*exp(-((z-.943)/.069)**2))*(1-.29*max(0,1-abs(x)/.26))
        elif region in ("Thigh", "Shin"):
            a = (1-.38*exp(-((z-.503)/.066)**2))*(1-.32*max(0,1-abs(x)/.099))
        elif region == "Head":
            a = 1-.42*exp(-((z-.976)/.15)**2)
            if variant == "gwen" and y<-.22:
                a *= 1-.25*max(0,min(1,(z-1.54)/.23))
        elif region == "Lenses":
            a = .63+.37*min(1,max(0,(z-1.23)/.29))
        elif region == "Foot":
            a = 1-.35*exp(-((z-.027)/.027)**2)
        attr.data[vertex.index].color = (a, a**.89, a**.64, 1)


def build(b, variant):
    pal = fabric(b, variant)
    mask(b, variant, pal)
    first = len(b.bpy.context.scene.objects)
    suit(b, variant, pal)
    for obj in list(b.bpy.context.scene.objects)[first:]:
        joint_weights(b, obj, "Spine", "Pelvis", .125)
    limbs(b, variant, pal)
