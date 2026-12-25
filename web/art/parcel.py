"""The landing picture: a torn parcel on a power line over a city at night. Everything is made here, no outside models.

  python web/art/label.py <output folder>
  blender -b -P web/art/parcel.py -- <output folder> [percent] [samples]

Writes city.png (background) and parcel.png (parcel and cables, see-through), so the page can move them apart."""
import math
import random
import sys

import bpy
from mathutils import Vector, noise

args = sys.argv[sys.argv.index("--") + 1:]
OUT, PERCENT, SAMPLES = args[0], int(args[1]) if len(args) > 1 else 100, int(args[2]) if len(args) > 2 else 200
random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
Z = 34  # height of the parcel above the street


def link(o, m=None, smooth=False):
    S.collection.objects.link(o)
    if m: o.data.materials.append(m)
    if smooth: o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    return o


def mesh(name, v, f, m=None, smooth=False):
    d = bpy.data.meshes.new(name); d.from_pydata(v, [], f); d.update(); return link(bpy.data.objects.new(name, d), m, smooth)


class Nodes:
    def __init__(s, tree): s.t = tree
    def add(s, kind, *inputs, **props):
        n = s.t.nodes.new("ShaderNode" + kind)
        for k, v in props.items(): setattr(n, k, v)
        for i, v in enumerate(inputs): s.put(n, i, v)
        return n
    def put(s, n, i, v):
        if v is None: return
        if isinstance(v, bpy.types.Node): v = v.outputs[0]
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, n.inputs[i])
        else: n.inputs[i].default_value = v
    def math(s, op, *a): return s.add("Math", *a, operation=op).outputs[0]
    def ramp(s, x, *stops):
        n = s.add("ValToRGB", x); e = n.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for q, (p, c) in zip(e, stops): q.position, q.color = p, (*c, 1) if len(c) == 3 else c
        return n.outputs[0]


def material(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; n = Nodes(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]; return m, n, b


def simple(name, color, metal=0., rough=.5):
    m, n, b = material(name); b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough; return m


def board():
    """Used cardboard: fibres, faint ribs from the inside, water stains, rubbed edges, soot at the bottom."""
    m, n, b = material("board"); g = n.add("TexCoord").outputs["Object"]; x = n.add("SeparateXYZ", g)
    fibre = n.add("TexNoise", n.add("Mapping", g, None, None, (5, 5, 70))); fibre.inputs["Detail"].default_value = 9
    stain = n.add("TexNoise", g); stain.inputs["Scale"].default_value = 1.25; stain.inputs["Detail"].default_value = 11; stain.inputs["Roughness"].default_value = .62
    ribs = n.math("SINE", n.math("MULTIPLY", n.math("ADD", x.outputs[0], x.outputs[1]), 62.))
    base = n.ramp(fibre.outputs[0], (.3, (.36, .25, .15)), (.7, (.60, .45, .29))); wet = n.ramp(stain.outputs[0], (.44, (1,) * 3), (.52, (.86,) * 3), (.55, (.62,) * 3), (.58, (.78,) * 3))
    c = n.add("MixRGB", 1., base, wet); c.blend_type = "MULTIPLY"; soot = n.ramp(x.outputs[2], (0, (.38,) * 3), (.32, (1,) * 3)); c2 = n.add("MixRGB", 1., c, soot); c2.blend_type = "MULTIPLY"
    worn = n.math("MULTIPLY", n.ramp(n.add("NewGeometry").outputs["Pointiness"], (.515, (0,) * 3), (.56, (1,) * 3)), .6); n.put(b, "Base Color", n.add("MixRGB", worn, c2, (.72, .57, .40, 1)))
    n.put(b, "Roughness", n.ramp(stain.outputs[0], (.44, (.85,) * 3), (.54, (.42,) * 3)))
    bump = n.add("Bump"); bump.inputs["Strength"].default_value = .35; bump.inputs["Distance"].default_value = .012; n.put(bump, "Height", n.math("ADD", n.math("MULTIPLY", ribs, .35), fibre.outputs[0])); n.put(b, "Normal", bump); return m


def rib():
    """The raw edge of torn cardboard."""
    m, n, b = material("rib"); x = n.add("SeparateXYZ", n.add("TexCoord").outputs["Object"]); w = n.math("SINE", n.math("MULTIPLY", n.math("ADD", n.math("ADD", x.outputs[0], x.outputs[1]), x.outputs[2]), 95.)); n.put(b, "Base Color", n.ramp(w, (.2, (.16, .08, .035)), (.7, (.62, .42, .24)))); b.inputs["Roughness"].default_value = .95; return m


def picture(name, file, rough):
    m, n, b = material(name); t = n.add("TexImage"); t.image = bpy.data.images.load(file); t.extension = "CLIP"; m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"]); m.node_tree.links.new(t.outputs[1], b.inputs["Alpha"]); b.inputs["Roughness"].default_value = rough; return m


def lathe(profile, seg=160):
    v, f = [], []
    for r, z in profile: v += [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z) for i in range(seg)]
    for j in range(len(profile) - 1): f += [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i) for i in range(seg)]
    return v, f


def curve(points, n=24):
    """Smooth line through the points."""
    p = [Vector(q) for q in points]; p = [p[0] * 2 - p[1], *p, p[-1] * 2 - p[-2]]; out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        out += [.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for t in (k / n for k in range(n))]
    return out + [p[-2]]


def tube(name, path, radius, m, seg=28, squash=1., cap=True):
    """radius may be a number or a function of 0..1 along the path."""
    v, f, up = [], [], Vector((0, 1, 0)); N = len(path)
    for i, p in enumerate(path):
        t = (path[min(i + 1, N - 1)] - path[max(i - 1, 0)]).normalized(); a = (up - t * up.dot(t)).normalized(); up = a; b = t.cross(a); r = radius(i / (N - 1)) if callable(radius) else radius
        v += [p + a * math.cos(w) * r * squash + b * math.sin(w) * r for w in (2 * math.pi * k / seg for k in range(seg))]
    for i in range(N - 1): f += [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for k in range(seg)]
    if cap: f += [tuple(reversed(range(seg))), tuple(range((N - 1) * seg, N * seg))]
    return mesh(name, v, f, m, True)


# ---- the parcel, standing on z=0, about 3 metres wide -------------------------------------------------
cardboard, rim, black, brass = board(), rib(), simple("ink", (.012, .010, .014), 0, .4), simple("ring", (.62, .36, .12), 1, .3)
BX, BY, BZ, STEP = 1.5, 1.05, 2.4, .025
HOLE = Vector((-.78, 0, 1.72))
def hole_radius(a): return .50 + .16 * noise.noise(Vector((math.cos(a) * 1.7, math.sin(a) * 1.7, 3))) + .07 * noise.noise(Vector((math.cos(a) * 9, math.sin(a) * 9, 8)))
def crush(p):
    """Rounds the edges, bows the walls, pushes one corner in and leaves the folds that come with it."""
    q = Vector((max(-BX + .05, min(BX - .05, p.x)), max(-BY + .05, min(BY - .05, p.y)), max(.05, min(BZ - .05, p.z)))); d = p - q
    if d.length: p = q + d.normalized() * .05
    p = p + Vector((0, -.05 * math.cos(p.x / BX * 1.5) * math.sin(p.z / BZ * 3.1), .05 * math.cos(p.x / BX * 1.5) * math.cos(p.y / BY * 1.5) * (p.z / BZ - .6)))
    for corner, r, push in (((BX, -BY, BZ), .95, Vector((-.36, .30, -.46))), ((-BX, -BY, .0), .5, Vector((.12, .10, .10))), ((BX * .4, -BY, .0), .45, Vector((0, .10, .05)))):
        w = math.exp(-((p - Vector(corner)).length / r) ** 2.4 * 1.5); q = p - Vector(corner); fold = noise.noise(Vector((q.x * 2.2 + q.z * 1.5, q.y * 2.2, q.z * .8))); p = p + push * w * (1 + .55 * fold)
    for a, c, amount in (((.55, -BY, 1.55), (1.45, -BY, .75), .045), ((-1.4, -BY, .75), (-.3, -BY, .28), .03)):  # creases across the front
        a, c = Vector(a), Vector(c); t = max(0, min(1, (p - a).dot(c - a) / (c - a).length_squared)); p = p + Vector((0, amount * math.exp(-((p - a - (c - a) * t).length / .06) ** 2), 0))
    return p + Vector((noise.noise(p * 1.4), noise.noise(p * 1.4 + Vector((7, 0, 0))), noise.noise(p * 1.4 + Vector((0, 9, 0))))) * .03
index, V, F = {}, [], []
def vertex(p):
    k = tuple(round(c, 4) for c in p)
    if k not in index:
        q = Vector(p); d = q - HOLE; a = math.atan2(d.z, d.x); x = math.hypot(d.x, d.z)
        if abs(q.y + BY) < 1e-4 and abs(x - hole_radius(a)) < STEP * 1.05: q.x, q.z = HOLE.x + math.cos(a) * hole_radius(a), HOLE.z + math.sin(a) * hole_radius(a)  # a clean tear, not grid steps
        index[k] = len(V); V.append(crush(q))
    return index[k]
def wall_grid(o, u, v, skip=None):
    nu, nv = round(u.length / STEP), round(v.length / STEP)
    for i in range(nu):
        for j in range(nv):
            if skip and skip(o + u * ((i + .5) / nu) + v * ((j + .5) / nv)): continue
            F.append(tuple(vertex(o + u * (a / nu) + v * (b / nv)) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))))
def torn(p): d = p - HOLE; return math.hypot(d.x, d.z) < hole_radius(math.atan2(d.z, d.x))
X, Y, ZZ = Vector((2 * BX, 0, 0)), Vector((0, 2 * BY, 0)), Vector((0, 0, BZ))
wall_grid(Vector((-BX, -BY, 0)), X, ZZ, torn); wall_grid(Vector((BX, -BY, 0)), Y, ZZ); wall_grid(Vector((BX, BY, 0)), -X, ZZ); wall_grid(Vector((-BX, BY, 0)), -Y, ZZ); wall_grid(Vector((-BX, -BY, BZ)), X, Y); wall_grid(Vector((-BX, BY, 0)), X, -Y)
def thick(o, t=.045):
    o.data.materials.append(rim); m = o.modifiers.new("thick", "SOLIDIFY"); m.thickness = t; m.offset = -1; m.material_offset_rim = 1; return o
parts = [thick(mesh("box", V, F, cardboard, True))]
# Torn pieces that curl out of the hole.
for a, wide, long, turn in ((.5, .30, .46, 2.5), (1.75, .26, .34, 2.2), (2.7, .24, .42, 2.7), (3.75, .30, .50, 2.3), (4.65, .26, .36, 2.8), (5.6, .28, .44, 2.1)):
    r = hole_radius(a) + .035; out = Vector((math.cos(a), 0, math.sin(a))); side = Vector((-math.sin(a), 0, math.cos(a))); p = HOLE + out * r + Vector((0, -BY - .012, 0)); v, f, N, K = [], [], 22, 12
    for i in range(N + 1):
        t = i / N; ang = turn * t ** 1.2; w = wide * (1 - t ** 1.9) + .02
        for j in range(K + 1): e = (j / K - .5) * 2; v.append(p + side * e * w * (1 + .25 * noise.noise(Vector((t * 5, a, e)))) + out * -.05 * abs(e) + Vector((0, -.03 * e * e * t, 0)))
        p = p + (-out * math.cos(ang) + Vector((0, -1, 0)) * math.sin(ang)) * (long / N)
    for i in range(N):
        for j in range(K): f.append((i * (K + 1) + j, i * (K + 1) + j + 1, (i + 1) * (K + 1) + j + 1, (i + 1) * (K + 1) + j))
    parts.append(thick(mesh("flap", v, f, cardboard, True), .03))
# Crumpled packing paper inside.
wrap, n, b = material("wrap"); q = n.add("TexNoise", n.add("TexCoord").outputs["Object"]); q.inputs["Scale"].default_value = 7; q.inputs["Detail"].default_value = 6; n.put(b, "Base Color", n.ramp(q.outputs[0], (.3, (.52, .46, .55)), (.7, (.82, .76, .80)))); b.inputs["Roughness"].default_value = .7
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1); o = bpy.context.object; o.data.materials.append(wrap)
for v in o.data.vertices:
    c = v.co.normalized(); k = 0
    for i in range(4): f_ = 2.1 * 1.9 ** i; k += (1 - 2 * abs(noise.noise(c * f_ + Vector((i * 5., 2, 1))))) * .30 / 1.75 ** i
    v.co = Vector((c.x * .66, c.y * .46, c.z * .58)) * (.62 + k)
o.location = (-.66, -.50, 1.66); parts.append(o)
# Tape, label and printed signs follow the dented surface.
def sticker(name, m, x0, x1, z0, z1, lift, angle=0., curl=0.):
    v, f, uv, N, K = [], [], [], 60, 40; cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    for i in range(N + 1):
        for j in range(K + 1):
            a, c = i / N, j / K; dx, dz = x0 + (x1 - x0) * a - cx, z0 + (z1 - z0) * c - cz; p = crush(Vector((cx + dx * math.cos(angle) - dz * math.sin(angle), -BY, cz + dx * math.sin(angle) + dz * math.cos(angle)))); k = max(0, a + c - 1.62) * curl
            v.append(p + Vector((-k * .25, -lift - k, k * .1))); uv.append((a, c))
    for i in range(N):
        for j in range(K): f.append((i * (K + 1) + j, (i + 1) * (K + 1) + j, (i + 1) * (K + 1) + j + 1, i * (K + 1) + j + 1))
    o = mesh(name, v, f, m, True); layer = o.data.uv_layers.new()
    for l in o.data.loops: layer.data[l.index].uv = uv[l.vertex_index]
    parts.append(o); return o
sticker("label", picture("label", OUT + "/label.png", .45), -.72, .70, .16, 1.15, .012, math.radians(-3), .42)
sticker("signs", picture("signs", OUT + "/signs.png", .8), .02, 1.0, 1.36, 1.82, .006)
tape, n, b = material("tape"); q = n.add("TexNoise", n.add("TexCoord").outputs["Object"]); q.inputs["Scale"].default_value = 5; q.inputs["Detail"].default_value = 7
n.put(b, "Base Color", n.ramp(q.outputs[0], (.35, (.50, .02, .24)), (.7, (.80, .05, .42)))); b.inputs["Roughness"].default_value = .22; bump = n.add("Bump"); bump.inputs["Strength"].default_value = .25; bump.inputs["Distance"].default_value = .03; n.put(bump, "Height", q.outputs[0]); n.put(b, "Normal", bump)
v, f = [], []; path = [Vector((BX + .0, 0, BZ - .55 + i * .05)) for i in range(11)] + [Vector((BX - i * .05, 0, BZ)) for i in range(1, 61)] + [Vector((-BX, 0, BZ - i * .05)) for i in range(1, 12)]
for i, p in enumerate(path):
    for j in range(9):
        q = crush(p + Vector((0, (j / 8 - .5) * .42, 0))); v.append(q + (Vector((0, 0, .012)) if 10 <= i <= 70 else Vector((.012 if i < 10 else -.012, 0, 0))))
for i in range(len(path) - 1):
    for j in range(8): f.append((i * 9 + j, i * 9 + j + 1, (i + 1) * 9 + j + 1, (i + 1) * 9 + j))
parts.append(mesh("tape", v, f, tape, True))
root = bpy.data.objects.new("parcel", None); S.collection.objects.link(root)
for o in parts: o.parent = root

# A paper tag on a string: the claim, waiting to be checked.
paper, n, b = material("tag"); g = n.add("TexCoord").outputs["Object"]; fib = n.add("TexNoise", g); fib.inputs["Scale"].default_value = 14; fib.inputs["Detail"].default_value = 8
n.put(b, "Base Color", n.ramp(fib.outputs[0], (.3, (.85, .33, .02)), (.7, (1., .53, .07)))); b.inputs["Roughness"].default_value = .8; b.inputs["Emission Color"].default_value = (1, .4, .02, 1); b.inputs["Emission Strength"].default_value = .12
w, h, c = .34, .56, .13; outline = [(-w, -h), (w, -h), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c)]; hole = [(.055 * math.cos(-a), h - .14 + .055 * math.sin(-a)) for a in (k * math.pi / 8 for k in range(16))]
cu = bpy.data.curves.new("tag", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"; cu.extrude = .008; cu.bevel_depth = .004
for pts in (outline, hole):
    s = cu.splines.new("POLY"); s.points.add(len(pts) - 1); s.use_cyclic_u = True
    for q, (a, d) in zip(s.points, pts): q.co = (a, d, 0, 1)
tag = link(bpy.data.objects.new("tag", cu), paper); tag.parent = root; tag.location = (1.17, -1.30, .72); tag.rotation_euler = (math.radians(86), math.radians(7), math.radians(6))
def mark(pts, r=.022):
    o = tube("ink", [Vector((*p, .016)) for p in pts], r, black, 10); o.parent = tag; o.scale = (1, 1, .4)
mark([(-.2, .12), (.2, .12)], .012); mark([(-.2, .0), (.2, .0)], .012); mark([(-.2, -.12), (.05, -.12)], .012); mark([(-.13, -.32), (-.03, -.42), (.17, -.22)], .03)
string = simple("string", (.7, .62, .55), 0, .9); o = tube("string", curve([(.62, -.2, 2.42), (.84, -.72, 2.30), (1.0, -1.08, 2.02), (1.10, -1.24, 1.6), (1.13, -1.31, 1.17)], 12), .014, string, 8); o.parent = root
root.location = (2.75, 0, Z + .04); root.scale = (1.12,) * 3; root.rotation_euler = (math.radians(1), math.radians(-4), math.radians(17))

# ---- cables ---------------------------------------------------------------------------------------------
rubber, n, b = material("rubber"); g = n.add("TexCoord").outputs["Object"]; q = n.add("TexNoise", g); q.inputs["Scale"].default_value = 9; q.inputs["Detail"].default_value = 8
b.inputs["Base Color"].default_value = (.014, .011, .018, 1); n.put(b, "Roughness", n.ramp(q.outputs[0], (.35, (.25,) * 3), (.7, (.7,) * 3))); bump = n.add("Bump"); bump.inputs["Strength"].default_value = .3; bump.inputs["Distance"].default_value = .02; n.put(bump, "Height", q.outputs[0]); n.put(b, "Normal", bump)
def cable(a, c, sag, r, y0=0., y1=0., twist=0, dip=None):
    pts = []
    for i in range(161):
        t = i / 160; x = a[0] + (c[0] - a[0]) * t; z = a[1] + (c[1] - a[1]) * t - sag * 4 * t * (1 - t)
        if dip: z -= dip[1] * math.exp(-((x - dip[0]) / dip[2]) ** 2)
        pts.append(Vector((x, y0 + (y1 - y0) * t, z)))
    if not twist: return tube("cable", pts, r, rubber, 16)
    for k in range(3): tube("strand", [p + Vector((0, math.cos(i * twist + k * 2.094), math.sin(i * twist + k * 2.094))) * r * .56 for i, p in enumerate(pts)], r * .54, rubber, 16)
# the main line bends under the weight
def main_line(x): return Z - .17 + .012 * (x - 2.75) ** 2
pts = [Vector((x, 0, main_line(x) + .32 * (1 - math.exp(-((x - 2.75) / 2.4) ** 2)))) for x in (-16 + i * .11 for i in range(300))]
for k in range(3): tube("strand", [p + Vector((0, math.cos(i * .42 + k * 2.094), math.sin(i * .42 + k * 2.094))) * .115 for i, p in enumerate(pts)], .108, rubber, 18)
cable((-16, Z + 3.3), (18, Z + 5.6), 1.6, .045, 2.5, 3.5); cable((-16, Z - 1.3), (18, Z - .2), 1.1, .05, 3.5, 2.5); cable((-16, Z - 1.9), (18, Z - 1.6), .9, .035, 3, 4.2); cable((-16, Z + 5.0), (18, Z + 6.4), 1.3, .03, 6, 5)
front = list(S.collection.objects)

# ---- the city -------------------------------------------------------------------------------------------
wall, n, b = material("wall"); g = n.add("NewGeometry"); p = n.add("SeparateXYZ", g.outputs["Position"]); nn = n.add("SeparateXYZ", g.outputs["Normal"]); rnd = n.add("ObjectInfo").outputs["Random"]
side = n.math("GREATER_THAN", n.math("ABSOLUTE", nn.outputs[0]), .5); u = n.math("ADD", n.math("MULTIPLY", side, p.outputs[1]), n.math("MULTIPLY", n.math("SUBTRACT", 1., side), p.outputs[0])); u = n.math("DIVIDE", u, n.math("ADD", 1.5, n.math("MULTIPLY", rnd, 1.6))); z = n.math("DIVIDE", p.outputs[2], 3.1)
fu, fz = n.math("FRACT", u), n.math("FRACT", z); box = lambda x, a, c: n.math("MULTIPLY", n.math("GREATER_THAN", x, a), n.math("LESS_THAN", x, c))
pane = n.math("MULTIPLY", n.math("MULTIPLY", box(fu, .16, .84), box(fz, .22, .82)), n.math("LESS_THAN", n.math("ABSOLUTE", nn.outputs[2]), .5))
cell = n.add("CombineXYZ", n.math("FLOOR", u), n.math("FLOOR", z), n.math("ADD", n.math("MULTIPLY", rnd, 97.), side)); wn = n.add("TexWhiteNoise", cell); lit = n.math("GREATER_THAN", wn.outputs[0], n.math("ADD", .74, n.math("MULTIPLY", rnd, .2)))
curtain = n.math("ADD", .25, n.math("MULTIPLY", n.math("SUBTRACT", 1., fz), .9)); tone = n.ramp(n.math("FRACT", n.math("MULTIPLY", wn.outputs[0], 53.)), (0, (1., .42, .12)), (.45, (1., .62, .3)), (.62, (1., .12, .42)), (.8, (.5, .22, 1.)), (1, (.35, .55, 1.)))
grime = n.add("TexNoise", g.outputs["Position"]); grime.inputs["Scale"].default_value = .22; grime.inputs["Detail"].default_value = 10; n.put(b, "Base Color", n.ramp(grime.outputs[0], (.3, (.035, .022, .06)), (.7, (.16, .11, .2)))); n.put(b, "Roughness", n.math("SUBTRACT", .85, n.math("MULTIPLY", pane, .7)))
n.put(b, "Emission Color", tone); n.put(b, "Emission Strength", n.math("MULTIPLY", n.math("MULTIPLY", n.math("MULTIPLY", pane, lit), curtain), 2.1))
tank, rail = simple("tank", (.02, .018, .025), 0, .45), simple("rail", (.05, .04, .07), .5, .6)
def block(x, y, w, d, h, z=0, m=wall): return mesh("b", [(x + i * w / 2, y + j * d / 2, z + k * h) for k in (0, 1) for j in (-1, 1) for i in (-1, 1)], [(0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6), (4, 5, 7, 6)], m)
for row in range(26):
    y = 62 + row * 12 + random.uniform(-2, 2); x = -44 - row * 7
    while x < 48 + row * 7:
        w, d = random.uniform(7, 15), random.uniform(8, 12); far = row / 26; h = random.uniform(9, 23) + far * random.uniform(0, 16) + (random.random() < .1 + far * .12) * random.uniform(10, 32) * (.55 if x < 0 else 1)
        if row < 3: h = random.uniform(8, 21)
        if random.random() < .9:
            block(x + w / 2, y, w, d, h); block(x + w / 2, y - d / 2 + .1, w + .3, .25, .9, h, rail); block(x + w / 2, y + d / 2 - .1, w + .3, .25, .9, h, rail)
            if random.random() < .7: block(x + w * random.uniform(.25, .75), y, w * .3, d * .4, 2.6, h)
            for _ in range(random.randint(0, 3)):
                v, f = lathe([(0.01, 1.7), (.35, 1.65), (.8, 1.4), (.85, 1.3), (.85, .1), (.8, 0)], 20); o = mesh("tank", v, f, tank, True); o.location = (x + w * random.uniform(.15, .85), y - d * random.uniform(-.2, .4), h + .5)
            if random.random() < .5:
                q = x + w * random.uniform(.2, .8); tube("mast", [Vector((q, y, h)), Vector((q, y, h + random.uniform(3, 8)))], .07, rail, 6)
        x += w + random.uniform(.6, 4)
road = simple("road", (.02, .015, .03), 0, .25); mesh("ground", [(-400, 0, 0), (400, 0, 0), (400, 600, 0), (-400, 600, 0)], [(0, 1, 2, 3)], road)
glow = {}
for name, col in (("pink", (1., .07, .42)), ("amber", (1., .33, .05)), ("violet", (.34, .12, 1.))):
    m, n, b = material(name); b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = 7; glow[name] = m
for _ in range(26):
    r = random.randint(0, 20); block(random.uniform(-26 - r * 7, 30 + r * 7), 56 + r * 12, random.uniform(.4, .9), .3, random.uniform(2, 7), random.uniform(5, 20), glow[random.choice(["pink", "pink", "amber", "violet"])])
city = [o for o in S.collection.objects if o not in front]

# ---- sky, light, camera ---------------------------------------------------------------------------------
S.world = bpy.data.worlds.new("w"); S.world.use_nodes = True; n = Nodes(S.world.node_tree); bg = S.world.node_tree.nodes["Background"]; d = n.add("TexCoord").outputs["Generated"]; e = n.add("SeparateXYZ", d)
cl = n.add("TexNoise", n.add("Mapping", d, None, None, (2.2, 2.2, 7))); cl.inputs["Detail"].default_value = 10; cl.inputs["Roughness"].default_value = .6; sky = n.ramp(n.math("ADD", e.outputs[2], n.math("MULTIPLY", n.math("SUBTRACT", cl.outputs[0], .5), .28)), (0, (.62, .06, .36)), (.1, (.30, .035, .36)), (.28, (.075, .02, .2)), (.7, (.016, .008, .06)))
n.put(bg, "Color", sky); bg.inputs["Strength"].default_value = .75
def area(loc, target, size, power, col):
    l = bpy.data.lights.new("l", "AREA"); l.shape = "RECTANGLE"; l.size, l.size_y = size; l.energy = power; l.color = col; o = bpy.data.objects.new("l", l); S.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
K = (2.75, 0, Z + 1.4)
area((-5.5, -5, Z + 4.5), K, (3, 5), 950, (1., .36, .66)); area((9, 3.5, Z + 4), K, (1.6, 7), 2300, (.42, .3, 1.)); area((3, -7, Z + 7), K, (6, 2.5), 900, (1., .88, .84)); area((2, -2, Z - 5), K, (6, 3), 420, (1., .36, .1))
cam = bpy.data.cameras.new("c"); cam.lens = 42; cam.sensor_width = 36; cam.clip_end = 900; co = bpy.data.objects.new("c", cam); S.collection.objects.link(co); co.location = (.55, -12.2, Z + 2.5); co.rotation_euler = (Vector((.55, 40, Z - 1.6)) - Vector(co.location)).to_track_quat("-Z", "Y").to_euler(); S.camera = co
cam.dof.use_dof = True; cam.dof.focus_distance = 12; cam.dof.aperture_fstop = .32

S.render.engine = "CYCLES"; S.cycles.samples = SAMPLES; S.cycles.use_denoising = True; S.cycles.max_bounces = 6
pref = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        pref.compute_device_type = kind; pref.get_devices()
        for x in pref.devices: x.use = x.type == kind
        if any(x.use for x in pref.devices): S.cycles.device = "GPU"; break
    except TypeError: pass
S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 2400, 1400, PERCENT; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.render.image_settings.file_format = "PNG"

# background: the city sinks into coloured haze with distance
for o in front: o.hide_render = True
vl = S.view_layers[0]; vl.use_pass_mist = True; S.world.mist_settings.start, S.world.mist_settings.depth, S.world.mist_settings.falloff = 50, 330, "LINEAR"
S.use_nodes = True; T = S.node_tree; T.nodes.clear(); R = T.nodes.new("CompositorNodeRLayers"); C = T.nodes.new("CompositorNodeComposite"); M = T.nodes.new("CompositorNodeMixRGB"); M.inputs[2].default_value = (.15, .022, .17, 1); P = T.nodes.new("CompositorNodeMath"); P.operation = "MULTIPLY"; P.inputs[1].default_value = .55
G = T.nodes.new("CompositorNodeGlare"); G.glare_type = "FOG_GLOW"
T.links.new(R.outputs["Mist"], P.inputs[0]); T.links.new(P.outputs[0], M.inputs[0]); T.links.new(R.outputs["Image"], M.inputs[1]); T.links.new(M.outputs[0], G.inputs[0]); T.links.new(G.outputs[0], C.inputs[0])
S.render.filepath = OUT + "/city.png"; bpy.ops.render.render(write_still=True)
# foreground: the city is hidden from the camera but still reflected in the steel
S.use_nodes = False
for o in front: o.hide_render = False
for o in city: o.visible_camera = False
cam.dof.aperture_fstop = 1.6; S.render.film_transparent = True; S.render.image_settings.color_mode = "RGBA"; S.render.filepath = OUT + "/parcel.png"; bpy.ops.render.render(write_still=True)
