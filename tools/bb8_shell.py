"""Spherical hard-surface panels and rotating dome for the rolling companion."""
from math import cos, sin, radians, tau, sqrt

from mathutils import Vector


BALL = .626
DOME = .364


def basis(normal):
    tangent = Vector((0, 0, 1)).cross(normal).normalized()
    return tangent, normal.cross(tangent), normal


def annulus(mesh, mat, axes, inner, outer, height, start=0, end=360, rows=2, count=None):
    """Conform a panel to the ball. Radii are angular distances from its centre."""
    x, y, normal = axes
    def point(u, v):
        a = radians(start + u * (end - start))
        r = radians(outer + (inner - outer) * v)
        tangent = x * cos(a) + y * sin(a)
        return (normal * cos(r) + tangent * sin(r)) * (BALL + height)
    segments = count or max(3, round((end - start) / 6))
    mesh.grid(mat, point, segments, rows, end - start == 360)


def radial_band(mesh, mat, center, axes, profile, count=48):
    x, y, axis = axes
    def point(u, v):
        r, z = profile[round(v * (len(profile) - 1))]
        return center + axis * z + (x * cos(u * tau) + y * sin(u * tau)) * r
    mesh.grid(mat, point, count, len(profile) - 1, True)


def hull(mesh, colors):
    white, orange, steel, dark, black, red, blue = colors
    mesh.ellipsoid(white, (0, 0, 0), (BALL, BALL, BALL), 112, 64)
    left = Vector((-.37, -.76, .54)).normalized()
    right = Vector((.87, -.27, .4))
    right = (right - right.dot(left) * left).normalized()
    bottom = right.cross(left)
    # Opposite ports share a common axis. The three mechanisms repeat on the far side.
    for i, normal in enumerate((left, right, bottom, -left, -right, -bottom)):
        x, y, axis = basis(normal)
        # Align the orange locking tabs independently of the hull seam network.
        angle = radians((-62, -25, 76, 37, -10, 57)[i])
        axes = (x * cos(angle) + y * sin(angle), y * cos(angle) - x * sin(angle), axis)
        def panel(mat, inner, outer, height, start=0, end=360, rows=2):
            annulus(mesh, mat, axes, inner, outer, height, start, end, rows)

        panel(dark, 25.3, 37.0, .0017, rows=4)
        panel(orange, 25.8, 36.6, .003, rows=4)
        panel(dark, 32.55, 32.83, .0042, 4, 183)
        for a in (4, 183):
            panel(dark, 32.65, 36.65, .0042, a, a + .74)
        for a in (241, 246, 251):
            panel(dark, 28, 34, .0043, a, a + 1.65)
        for a in range(0, 360, 90):
            panel(dark, 17.8, 26, .0023, a-9, a+9, 3)
            panel(orange, 18.3, 26.4, .0036, a-8, a+8, 3)
            tilt = radians(a)
            tangent = axes[0] * cos(tilt) + axes[1] * sin(tilt)
            screw = axis * cos(.36) + tangent * sin(.36)
            annulus(mesh, dark, basis(screw), .82, 1.7, .0049, count=14)
            annulus(mesh, orange, basis(screw), .98, 1.35, .0056, count=14)
        if i % 3 == 0:
            for a in (100, 280):
                panel(dark, 7.7, 24, .0025, a, a+70, 5)
                panel(steel, 8.4, 23.3, .0037, a+1, a+69, 5)
            for a in (10, 190):
                panel(dark, 8, 22, .0022, a, a+70, 4)
                panel(steel, 8.7, 21.5, .0037, a+2, a+68, 4)
            for j in range(-1, 2):
                def vent(u, v):
                    sx, sy = (u-.5) * .55, (j + (v-.5)*.76) * .088
                    return (axis * sqrt(1-sx*sx-sy*sy) + axes[0]*sx + axes[1]*sy) * (BALL+.007)
                mesh.grid(dark, vent, 14, 2)
            panel(blue, 11, 14.3, .005, 43, 49)
            panel(red, 11, 14.3, .005, 52, 58)
        elif i % 3 == 1:
            panel(dark, .25, 15.9, .0026, rows=6)
            panel(steel, .2, 15.2, .004, rows=6)
            panel(white, .2, 9.1, .0055, rows=3)
            for a in (11, 191):
                panel(dark, 15.2, 23.6, .0027, a, a+68, 4)
                panel(steel, 15.8, 23, .0042, a+2, a+66, 4)
        else:
            panel(dark, 10.2, 10.65, .0025)
            panel(dark, .15, 23.7, .003, 102, 258, 7)
            panel(steel, .32, 23.1, .004, 104, 256, 7)
            panel(blue, 14.1, 16.3, .005, 225, 235)
            for a in (-79, 11):
                panel(dark, 15.1, 23.7, .0026, a, a+68, 4)
                panel(steel, 15.7, 23.2, .0038, a+1, a+66, 4)
            for a in (18, 26):
                panel(dark, 12, 14.4, .004, a, a+5)
        for other in (left, right, bottom):
            if abs(other.dot(axis)) > .9:
                continue
            for sign in (-1, 1):
                toward = sign * other
                cross = axis.cross(toward)
                def joint(u, v):
                    a = radians(36.8 + u * 8.25)
                    return ((axis * cos(a) + toward * sin(a)) * (BALL+.001)
                            + cross * (.0029 * (v-.5)))
                mesh.grid(dark, joint, 6, 1)
        for a in (35, 128, 217, 315):
            direction = x * cos(radians(a)) + y * sin(radians(a))
            screw = axis * cos(.77) + direction * sin(.77)
            annulus(mesh, steel, basis(screw), 1.45, 1.92, .0014, count=18)
            annulus(mesh, steel, basis(screw), .14, .71, .0014, count=12)


def dome(mesh, colors, aerials, optic):
    white, orange, steel, dark, black, red, blue = colors
    pole = Vector((0, 0, 1))
    vertical = (Vector((1, 0, 0)), Vector((0, 1, 0)), pole)
    center = Vector((0, 0, .708))
    radial_band(mesh, steel, center, vertical, [(.001, -.097), (.285, -.097),
                (.35, -.061), (.363, -.047), (.364, -.04), (.364, -.005)], 80)
    radial_band(mesh, dark, center, vertical, [(.363, -.058), (.366, -.048),
                (.367, -.041), (.367, -.036)], 80)
    radial_band(mesh, dark, center, vertical, [(.365, -.012), (.365, 0)], 80)

    def band(mat, low, high, lift, start=0, end=360, rows=2):
        def point(u, v):
            a = radians(start + u * (end - start))
            b = radians(low + v * (high - low))
            radius = (DOME + lift) * cos(b)
            return radius * sin(a), -radius * cos(a), center.z + (DOME + lift) * sin(b)
        mesh.grid(mat, point, max(3, round((end-start)/4)), rows, end-start == 360)

    band(white, -.7, 89.97, 0, rows=32)
    band(dark, 53, 72, .0014, rows=5)
    for angle in range(-15, 345, 30):
        band(steel, 53.8, 71.5, .0026, angle+.5, angle+29.5, 4)
    band(white, 71.8, 89.95, .002, rows=5)
    for angle in range(0, 360, 90):
        band(dark, 42.8, 48.1, .0015, angle+17, angle+73)
        band(orange, 43.4, 47.6, .0028, angle+18, angle+72)
    for angle in range(0, 360, 90):
        for start, length in ((19, 4), (27, 13), (44, 3), (50, 17), (71, 4)):
            band(orange, .4, 9, .002, angle+start, angle+start+length)
    for h in (2.5, 5.6):
        band(blue, h, h+1.45, .0035, -36, -30)
    for a in (-22, 7, 43, 142, 206):
        band(steel, 0, 18, .0015, a, a+.56, 6)
    band(steel, 13.3, 13.8, .0018, -38, 12)
    band(steel, 29.3, 29.8, .0018, 14, 35)
    for az, elev, size in ((0, 29, .092), (29, 17, .058), (-3, 7, .024)):
        a, b = radians(az), radians(elev)
        normal = Vector((sin(a)*cos(b), -cos(a)*cos(b), sin(b)))
        axes = basis(normal)
        lens_center = center + normal * DOME
        radial_band(mesh, dark, lens_center, axes, [(size*1.13, -size*.24),
                    (size*1.13, 0), (size*1.04, size*.07), (size*.7, size*.07)])
        rim = white if az == 0 else steel
        radial_band(mesh, rim, lens_center, axes, [(size*1.09, -.003), (size*1.07, size*.07),
                    (size*.985, size*.095), (size*.95, size*.083)])
        mesh.ellipsoid(black, lens_center, (size*.97, size*.97, size*.56), 48, 20, axes=axes)
        if az == 0:
            led_center = lens_center - axes[0]*.021 - axes[1]*.028 + normal*.047
            optic.ellipsoid(red, (0, 0, 0), (.008, .008, .006), 16, 8, axes)
        if az == 29:
            radial_band(mesh, steel, lens_center, axes, [(size*.72, .017), (size*.70, .026),
                        (size*.615, .027), (size*.61, .024)])
    for x, length in ((-.053, .118), (.041, .264)):
        base = Vector((x, .034, 0))
        radial_band(aerials, steel, base, vertical, [(.011, 0), (.01, .027), (.005, .035),
                    (.004, length)], 14)
        radial_band(aerials, dark, base, vertical, [(.005, length-.023), (.005, length),
                    (.002, length+.003)], 14)
    return led_center


def build_droid(group, surface, object_in, material):
    white = material("Porcelain shell", "f6f6f5", .32, coat=.16)[0]
    orange = material("Orange panel enamel", "eb7819", .35, metal=.07, coat=.18)[0]
    steel = material("Brushed alloy", "8d949d", .38, metal=.39)[0]
    dark = material("Panel joints", "333438", .47, metal=.18)[0]
    black = material("Optical glass", "08080c", .18, coat=.46)[0]
    red, led = material("Status LED", "ff1111", .35)
    led.inputs["Emission Color"].default_value = (1, .003, .002, 1)
    led.inputs["Emission Strength"].default_value = 1.6
    blue = material("Blue display", "33b3df", .3)[0]
    colors = (white, orange, steel, dark, black, red, blue)
    root = object_in(group, "Root", None, position=(0, 0, BALL + .006))
    ball = object_in(group, "Roll", None, root)
    sphere = surface()
    hull(sphere, colors)
    sphere.finish(group, "Spherical drive", ball)
    mount = object_in(group, "Mount", None, root)
    head = object_in(group, "Head", None, mount)
    cap = surface()
    aerials, optic = surface(), surface()
    lamp_center = dome(cap, colors, aerials, optic)
    aerials.finish(group, "Aerials", head, (0, 0, 1.061))
    optic.finish(group, "OpticLight", head, lamp_center)
    cap.finish(group, "Sensor dome", head)
    # A telescoping signal light for the droid's affirmative gesture.
    lamp = surface()
    light, shader = material("Amber signal", "ffb230", .23)
    shader.inputs["Emission Color"].default_value = (1, .34, .017, 1)
    shader.inputs["Emission Strength"].default_value = 3
    lamp.ellipsoid(steel, (-.217, 0, 0), (.246, .023, .024))
    lamp.ellipsoid(dark, (-.393, 0, 0), (.061, .052, .055))
    lamp.ellipsoid(steel, (-.39, 0, .064), (.034, .034, .079))
    lamp.ellipsoid(light, (-.39, 0, .173), (.047, .045, .08))
    # Scale the mesh directly. A collapsed parent has no inverse during glTF export.
    signal = lamp.finish(group, "Signal", root, (-.475, -.331, .078))
    signal.scale = (0, 0, 0)
