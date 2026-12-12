"""Generate the continuous cheek, forehead and trunk surface for the Blender portrait."""
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes

OUT = Path(__file__).resolve().parents[1] / "build" / "bal" / "portrait"
OUT.mkdir(parents=True, exist_ok=True)
step = .0043
origin = np.array([-.41, -.66, .89])
xs, ys, zs = [np.arange(lo, hi, step, dtype=np.float32) for lo, hi in zip(origin, [.45, .488, 2.12])]
# Coordinates use Blender's -Y front. Sculpt both sides of the face together,
# with a separate curved centre line for the asymmetric tip of the trunk.
x = xs[:, None] - .017
d = -ys[None, :]
u = np.abs(x)
field = np.zeros((len(xs), len(ys), len(zs)), np.float32)
path = np.array([
    [1.635, .000, .190, .091], [1.555, .000, .236, .100],
    [1.481, .002, .285, .105], [1.385, .002, .334, .095],
    [1.257,-.003, .365, .081], [1.153,-.017, .392, .066],
    [1.083,-.050, .436, .052], [1.050,-.092, .488, .043],
    [1.053,-.117, .534, .044], [1.061,-.122, .551, .048],
])
curve = CubicSpline(np.arange(len(path)), path, bc_type="natural")(np.linspace(0, len(path)-1, 156))

def merge(a, b, softness):
    h = np.maximum(softness - np.abs(a-b), 0.)
    return np.minimum(a, b) - .25 * h*h / softness

def g(delta, width):
    return np.exp(-np.square(delta/width))

for i, h in enumerate(zs):
    def volume(cx, depth, z, rx, ry, rz):
        return (np.sqrt(((u-cx)/rx)**2 + ((d-depth)/ry)**2 + ((h-z)/rz)**2)-1)*min(rx, ry, rz)
    skull = volume(0, -.062, 1.671, .384, .379, .396)
    jaw = volume(0, .030, 1.466, .335, .272, .195)
    cheeks = volume(.190, .119, 1.441, .163, .166, .147)
    base = merge(merge(skull, jaw, .082), cheeks, .063)
    # Shallow sockets, smiling dimples beside the tusks and a rounded chin.
    base += g(d-.27,.16)*(.010*g(u-.173,.108)*g(h-1.571,.088) +
             .018*g(u-.156,.027)*g(h-1.382-.55*(u-.16),.022) -
             .006*g(u-.225,.105)*g(h-1.457,.062))
    trunks = np.full_like(base, 1)
    for z, cx, cy, r in curve[np.abs(curve[:,0]-h)<.18]:
        i0,i1 = xs.searchsorted([cx+.017-r-.110, cx+.017+r+.110])
        j0,j1 = ys.searchsorted([-cy-r-.110, -cy+r+.110])
        slab = trunks[i0:i1, j0:j1]
        val = ((x[i0:i1]-cx)**2+(d[:,j0:j1]-cy)**2+(h-z)**2)**.5-r
        np.minimum(slab, val, out=slab)
    field[:,:,i] = merge(base, trunks, .077)

verts, faces, _, _ = marching_cubes(gaussian_filter(field, .90), level=0, spacing=(step,)*3, allow_degenerate=False)
verts += origin
np.savez(OUT/"sculpt.npz", vertices=verts, faces=faces)
print(len(verts), "vertices", len(faces), "triangles", verts.min(0), verts.max(0))
