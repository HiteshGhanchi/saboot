"""The landing picture: a dented kettle on a power line over a city at night. Everything is made here, no outside models.

  blender -b -P web/art/kettle.py -- <output folder> [percent] [samples]

Writes city.png (background) and kettle.png (kettle and cables, see-through), so the page can move them apart."""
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
Z = 34  # height of the kettle above the street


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


def steel():
    """Used kitchen steel: brushed rings, water stains, fine scratches, soot at the bottom."""
    m, n, b = material("steel"); g = n.add("TexCoord").outputs["Object"]; x = n.add("SeparateXYZ", g)
    brushed = n.add("TexNoise", n.add("Mapping", g, None, None, (1.5, 1.5, 90))); brushed.inputs["Detail"].default_value = 4
    stains = n.add("TexNoise", g); stains.inputs["Scale"].default_value = 2.3; stains.inputs["Detail"].default_value = 9; stains.inputs["Roughness"].default_value = .68
    scratch = n.add("TexVoronoi", n.add("Mapping", g, None, (.5, .9, .3), (3, 26, 5)), feature="DISTANCE_TO_EDGE"); line = n.math("LESS_THAN", scratch.outputs[0], .012)
    soot = n.math("MULTIPLY", n.math("SMOOTH_MIN", 1., n.math("MAXIMUM", 0., n.math("MULTIPLY", n.math("SUBTRACT", .55, x.outputs[2]), 1.5)), .1), n.ramp(stains.outputs[0], (.3, (.4,) * 3), (.65, (1,) * 3)))
    col = n.add("MixRGB", soot, (.56, .55, .58, 1), (.05, .035, .04, 1)); n.put(b, "Base Color", col)
    b.inputs["Metallic"].default_value = 1
    r = n.math("ADD", n.math("ADD", n.math("MULTIPLY", n.ramp(stains.outputs[0], (.42, (0,) * 3), (.68, (1,) * 3)), .2), .2), n.math("ADD", n.math("MULTIPLY", line, .12), n.math("MULTIPLY", soot, .3))); n.put(b, "Roughness", r)
    bump = n.add("Bump"); bump.inputs["Strength"].default_value = .1; bump.inputs["Distance"].default_value = .02; n.put(bump, "Height", n.math("SUBTRACT", brushed.outputs[0], n.math("MULTIPLY", line, .5))); n.put(b, "Normal", bump); return m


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


# ---- the kettle, standing on z=0, about 3 metres wide -------------------------------------------------
metal, black, brass = steel(), simple("bakelite", (.012, .010, .014), 0, .32), simple("brass", (.62, .36, .12), 1, .3)
body = [(0, .0), (1.2, 0), (1.36, .02), (1.47, .09), (1.53, .2), (1.55, .32), (1.53, .34), (1.545, .37), (1.55, .5), (1.52, .78), (1.44, 1.08), (1.29, 1.38), (1.08, 1.62), (.9, 1.76), (.84, 1.80), (.83, 1.84), (.86, 1.87), (.80, 1.90)]
prof = [(q.x, q.z) for q in curve([(r, 0, z) for r, z in body], 6)]
v, f = lathe([(max(r, 0), z) for r, z in prof])
dents = [((-.78, -1.18, .92), .62, .34), ((-.2, -1.45, .62), .34, .13), ((1.05, -.95, 1.2), .3, .1)]
def dent(p):
    p = Vector(p)
    for c, r, d in dents:
        k = (p - Vector(c)).length / r
        if k < 1.5: p -= Vector((p.x, p.y, 0)).normalized() * d * math.exp(-k ** 4 * 1.4) * (1 + .35 * noise.noise(p * 4))
    return p + Vector((noise.noise(p * 1.1), noise.noise(p * 1.1 + Vector((9, 0, 0))), 0)) * .018
parts = [mesh("body", [dent(p) for p in v], f, metal, True)]
v, f = lathe([(q.x, q.z) for q in curve([(.835, 0, 1.87), (.81, 0, 1.93), (.62, 0, 2.03), (.33, 0, 2.10), (.12, 0, 2.12), (.09, 0, 2.13)], 6)]); parts.append(mesh("lid", v, f, metal, True))
v, f = lathe([(q.x, q.z) for q in curve([(.07, 0, 2.1), (.075, 0, 2.2), (.13, 0, 2.25), (.2, 0, 2.33), (.2, 0, 2.42), (.12, 0, 2.49), (0.001, 0, 2.5)], 6)], 64); parts.append(mesh("knob", v, f, black, True))
parts.append(tube("spout", curve([(-1.25, 0, .72), (-1.62, 0, .92), (-1.92, 0, 1.25), (-2.12, 0, 1.6), (-2.34, 0, 1.84)], 16), lambda t: .40 - .235 * t ** .75, metal, 64, cap=False))
parts.append(tube("lip", curve([(-2.30, 0, 1.80), (-2.36, 0, 1.87)], 4), lambda t: .178, metal, 64, cap=False))
arch = curve([(-.98, 0, 1.66), (-1.06, 0, 2.2), (-.78, 0, 2.86), (0, 0, 3.14), (.78, 0, 2.86), (1.1, 0, 2.25), (1.22, 0, 1.9)], 18)  # the right end has come off its rivet
parts.append(tube("arm", arch, .055, metal, 20, 2.2)); parts.append(tube("grip", arch[36:73], lambda t: .115 + .03 * math.sin(math.pi * t), black, 32, 1.25))
for x, z in ((-.99, 1.72), (1.0, 1.62)):
    v, f = lathe([(0.001, .09), (.09, .08), (.12, .03), (.13, 0)], 32); o = mesh("rivet", v, f, brass, True); o.location = (x, -.13 if x < 0 else -.05, z); o.rotation_euler = (math.radians(90), 0, 0); parts.append(o)
root = bpy.data.objects.new("kettle", None); S.collection.objects.link(root)
for o in parts: o.parent = root

# A paper tag on a string: the claim, waiting to be checked.
paper, n, b = material("tag"); g = n.add("TexCoord").outputs["Object"]; fib = n.add("TexNoise", g); fib.inputs["Scale"].default_value = 14; fib.inputs["Detail"].default_value = 8
n.put(b, "Base Color", n.ramp(fib.outputs[0], (.3, (.85, .33, .02)), (.7, (1., .53, .07)))); b.inputs["Roughness"].default_value = .8; b.inputs["Emission Color"].default_value = (1, .4, .02, 1); b.inputs["Emission Strength"].default_value = .12
w, h, c = .34, .56, .13; outline = [(-w, -h), (w, -h), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c)]; hole = [(.055 * math.cos(-a), h - .14 + .055 * math.sin(-a)) for a in (k * math.pi / 8 for k in range(16))]
cu = bpy.data.curves.new("tag", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"; cu.extrude = .008; cu.bevel_depth = .004
for pts in (outline, hole):
    s = cu.splines.new("POLY"); s.points.add(len(pts) - 1); s.use_cyclic_u = True
    for q, (a, d) in zip(s.points, pts): q.co = (a, d, 0, 1)
tag = link(bpy.data.objects.new("tag", cu), paper); tag.parent = root; tag.location = (1.62, -.45, .72); tag.rotation_euler = (math.radians(84), math.radians(9), math.radians(16))
def mark(pts, r=.022):
    o = tube("ink", [Vector((*p, .016)) for p in pts], r, black, 10); o.parent = tag; o.scale = (1, 1, .4)
mark([(-.2, .12), (.2, .12)], .012); mark([(-.2, .0), (.2, .0)], .012); mark([(-.2, -.12), (.05, -.12)], .012); mark([(-.13, -.32), (-.03, -.42), (.17, -.22)], .03)
string = simple("string", (.7, .62, .55), 0, .9); o = tube("string", curve([(1.18, -.05, 2.0), (1.30, -.25, 1.72), (1.52, -.42, 1.42), (1.60, -.49, 1.16)], 12), .014, string, 8); o.parent = root
root.location = (2.75, 0, Z + .06); root.rotation_euler = (math.radians(2), math.radians(-5), math.radians(-14))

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
area((-5.5, -5, Z + 4.5), K, (3, 5), 1050, (1., .32, .62)); area((9, 3.5, Z + 4), K, (1.6, 7), 2300, (.42, .3, 1.)); area((3, -7, Z + 7), K, (6, 2), 420, (1., .86, .8)); area((2, -2, Z - 5), K, (6, 3), 420, (1., .36, .1))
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
cam.dof.aperture_fstop = 1.6; S.render.film_transparent = True; S.render.image_settings.color_mode = "RGBA"; S.render.filepath = OUT + "/kettle.png"; bpy.ops.render.render(write_still=True)
