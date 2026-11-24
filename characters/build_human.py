"""Build one character from characters/<id>/recipe.json: MPFB body, medieval garments, retargeted
CMU animations, and a GLB for the game.

    scripts/make_character.py <id>        # the normal entry point (sets up Blender and MPFB)

Inside Blender: blender --background --factory-startup --python characters/build_human.py -- <recipe.json>
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector, noise  # noqa: E402

import garments  # noqa: E402
import mpfb_body  # noqa: E402
import retarget  # noqa: E402

SPEED = 1.75  # m/s, game/scripts/player.gd

BONES = ["Root", "pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head", "clavicle_l", "upperarm_l",
         "lowerarm_l", "hand_l", "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r", "thigh_l", "calf_l", "foot_l",
         "ball_l", "thigh_r", "calf_r", "foot_r", "ball_r"]


def log(*a):
    print("[build_human]", *a, flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    recipe_path = Path(argv[0]).resolve()
    options = {a.lstrip("-"): True for a in argv[1:] if a.startswith("--")}
    return recipe_path, options


# ---------------------------------------------------------------- materials

def _shader(mat):
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    return bsdf


def _vertex_colour(mat, bsdf):
    """Base colour = the vertex colour 'Col'. The glTF exporter writes COLOR_0 for a material whose node
    tree does this. It keeps real values for the first material in the mesh that uses the colour and
    writes 1.0 for the others, so the cloth is material slot 0 and is the only user."""
    nt = mat.node_tree
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Col"
    nt.links.new(col.outputs["Color"], bsdf.inputs["Base Color"])


def image_material(name, image, roughness):
    mat = bpy.data.materials.new(name)
    bsdf = _shader(mat)
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
    return mat


def cloth_material(name, roughness=0.88):
    mat = bpy.data.materials.new(name)
    bsdf = _shader(mat)
    _vertex_colour(mat, bsdf)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    mat.use_backface_culling = False
    return mat


def scaled_image(path, size, tint=(1.0, 1.0, 1.0), out_dir=None, name=None, splats=(), splat_colour=(0.6, 0.6, 0.6)):
    """Load an image, scale it to size x size, multiply by tint, paint the splats (u, v, amount) in
    splat_colour, save as JPEG, return the Blender image."""
    import numpy as np
    img = bpy.data.images.load(str(path), check_existing=False)
    img.scale(size, size)
    px = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    px[:, 0] *= tint[0]
    px[:, 1] *= tint[1]
    px[:, 2] *= tint[2]
    if splats:
        px = px.reshape(size, size, 4)
        mask = np.zeros((size, size), dtype=np.float32)
        r = max(2, size // 160)
        ys, xs = np.mgrid[-r:r + 1, -r:r + 1]
        kernel = np.exp(-(xs * xs + ys * ys) / (0.5 * r * r)).astype(np.float32)
        for u, v, k in splats:
            x, y = int(u * (size - 1)), int(v * (size - 1))
            y0, y1, x0, x1 = max(0, y - r), min(size, y + r + 1), max(0, x - r), min(size, x + r + 1)
            patch = kernel[y0 - (y - r):y1 - (y - r), x0 - (x - r):x1 - (x - r)] * k
            mask[y0:y1, x0:x1] = np.maximum(mask[y0:y1, x0:x1], patch)
        for c in range(3):
            px[:, :, c] = px[:, :, c] * (1.0 - mask) + splat_colour[c] * mask
        px = px.reshape(-1, 4)
    img.pixels.foreach_set(px.ravel())
    out = Path(out_dir) / f"{name or Path(path).stem}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(out)
    img.file_format = "JPEG"
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 88
    img.save()
    img.name = name or Path(path).stem
    return img


# ---------------------------------------------------------------- vertex colours

def paint(obj, fn):
    """Set the colour attribute 'Col' of obj: fn(vertex position) -> (r, g, b)."""
    mesh = obj.data
    attr = mesh.color_attributes.get("Col") or mesh.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    data = []
    for v in mesh.vertices:
        r, g, b = fn(v.co)
        data.extend((r, g, b, 1.0))
    attr.data.foreach_set("color", data)
    mesh.color_attributes.active_color = attr


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def linear(c):
    """Recipe colours are sRGB, like Godot's Color constants; vertex colours are linear."""
    return tuple(max(0.0, x) ** 2.2 for x in c)


def cloth_colour(base, wear, seed):
    """Wool colour with mud toward the hem and the knees, wet darkening and weave-scale mottling."""
    dirt = wear.get("dirt", 0.3)
    wet = wear.get("wet", 0.15)
    base = linear(base)

    def fn(p):
        n = noise.fractal(Vector((p.x * 9 + seed, p.y * 9, p.z * 9)), 0.5, 2.0, 3)
        mottle = 1.0 + 0.16 * n
        mud = dirt * smoothstep(0.75, 0.15, p.z) * (0.6 + 0.8 * abs(noise.fractal(Vector((p.x * 5, p.y * 5, p.z * 3 + seed)), 0.5, 2.0, 2)))
        k = mottle * (1.0 - wet) * (1.0 - 0.55 * min(1.0, mud))
        mudc = linear((0.20, 0.16, 0.11))
        r, g, b = (base[0] * k, base[1] * k, base[2] * k)
        mix = min(0.5, mud * 0.5)
        return (r * (1 - mix) + mudc[0] * mix, g * (1 - mix) + mudc[1] * mix, b * (1 - mix) + mudc[2] * mix)

    return fn


def beard_amount(p, m, cfg):
    """0..1: how much grey beard covers the skin at p (a point of the head in metres)."""
    top = m.lips_z + cfg.get("up", 0.02)
    chin = m.chin_z - 0.035
    front = p.y < m.head_centre.y - 0.02
    side = abs(p.x) > 0.075 and m.chin_z - 0.02 < p.z < m.eye_z - 0.01 and p.y < m.head_centre.y + 0.07
    if not front and not side:
        return 0.0
    if p.z > top and not side:
        return 0.0
    n = 0.5 + 0.5 * noise.fractal(Vector((p.x * 60, p.y * 60, p.z * 60)), 0.5, 2.0, 2)
    edge = smoothstep(top, top - 0.02, p.z) * smoothstep(chin - 0.02, chin + 0.02, p.z)
    if side:
        edge = max(edge, smoothstep(m.eye_z, m.eye_z - 0.04, p.z) * 0.8)
    return cfg.get("strength", 0.7) * edge * (0.6 + 0.4 * n)


def beard_splats(skin_obj, m, cfg):
    """[(u, v, amount)] for the skin vertices that carry a beard, from the full-resolution head."""
    mesh = skin_obj.data
    uv = mesh.uv_layers.active.data
    splats = []
    for loop in mesh.loops:
        k = beard_amount(mesh.vertices[loop.vertex_index].co, m, cfg)
        if k > 0.02:
            splats.append((uv[loop.index].uv[0], uv[loop.index].uv[1], k))
    return splats


# ---------------------------------------------------------------- mesh helpers

def decimate(obj, ratio):
    if ratio >= 1.0:
        log("  part", obj.name, len(obj.data.polygons), "faces")
        return
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    mod = obj.modifiers.new("decimate", "DECIMATE")
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    log("  part", obj.name, "->", tri_count(obj), "triangles")


def triangulate(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def join(objs):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    return objs[0]


def tri_count(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    return len(mesh.loop_triangles)


# ---------------------------------------------------------------- build

def load_recipe(path):
    return json.loads(Path(path).read_text())


def add_eyes(body, recipe):
    from bl_ext.user_default.mpfb.services import HumanService, LocationService
    root = Path(LocationService.get_user_data("eyes"))
    mhclo = root / "low-poly" / "low-poly.mhclo"
    eyes = HumanService.add_mhclo_asset(str(mhclo), body, asset_type="Eyes", subdiv_levels=0, material_type="MAKESKIN",
                                        set_up_rigging=True, interpolate_weights=True, import_subrig=False,
                                        import_weights=True)
    eyes.name = "eyes"
    return eyes, root / "materials" / f"{recipe.get('eyes', 'brown')}_eye.png"


def skin_texture_path(name):
    from bl_ext.user_default.mpfb.services import LocationService
    folder = Path(LocationService.get_user_data("skins")) / name
    found = sorted(folder.glob("*diffuse*.png"))
    if not found:
        raise FileNotFoundError(f"skin {name}: no diffuse texture in {folder} (run scripts/fetch_character_assets.py)")
    return found[0]


def build(recipe, options):
    out_dir = Path(recipe.get("export", {}).get("dir", ROOT / "game" / "assets" / "characters"))
    work = ROOT / "renders" / "characters" / recipe["id"]
    work.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    log("recipe", recipe["id"])
    body, rig = mpfb_body.make_body(recipe)
    eyes, eye_png = add_eyes(body, recipe)
    mpfb_body.remove_helper_geometry(body)
    m = garments.Measures(body, rig)
    mpfb_body.drop_unused_groups(body, rig, set(BONES))
    spec = recipe.get("garments", {})
    wear = recipe.get("wear", {})
    parts = []

    def add(obj, ratio, kind):
        decimate(obj, ratio)
        parts.append((obj, kind))

    skin_obj = garments.skin(body, rig, m, spec.get("skin", {}))
    skin_ratio = recipe.get("detail", {}).get("skin", 0.14)
    cloth_parts = []
    if "tunic" in spec:
        tunic = garments.tunic(body, rig, m, spec["tunic"])
        skirt_spec = dict(spec["tunic"])
        skirt_spec.update(spec.get("skirt", {}))
        skirt = garments.skirt(body, rig, m, tunic, skirt_spec)
        cloth_parts += [(tunic, recipe.get("detail", {}).get("tunic", 0.4)), (skirt, 1.0)]
    if "hose" in spec:
        hose = garments.hose(body, rig, m, spec["hose"])
        garments.hose_trim(hose, m, m.knee_z + spec.get("tunic", {}).get("hem_above_knee", 0.07),
                           m.ankle_z + spec.get("boots", {}).get("height", 0.26))
        cloth_parts.append((hose, recipe.get("detail", {}).get("hose", 0.35)))
    if "boots" in spec:
        cloth_parts.append((garments.boots(body, rig, m, spec["boots"]), recipe.get("detail", {}).get("boots", 0.22)))
    if "coif" in spec:
        cloth_parts.append((garments.coif(body, rig, m, spec["coif"]), recipe.get("detail", {}).get("coif", 0.4)))
    if "hood" in spec:
        cloth_parts.append((garments.hood(body, rig, m, spec["hood"]), recipe.get("detail", {}).get("hood", 0.3)))
    if "jerkin" in spec:
        cloth_parts.append((garments.jerkin(body, rig, m, spec["jerkin"]), recipe.get("detail", {}).get("jerkin", 0.35)))
    if "belt" in spec:
        cloth_parts.append((garments.belt(body, rig, m, spec["belt"]), recipe.get("detail", {}).get("belt", 0.6)))
    if "satchel" in spec:
        for o in garments.satchel(body, rig, m, spec["satchel"]):
            cloth_parts.append((o, 1.0))
    bpy.data.objects.remove(body)

    # materials
    skin_cfg = recipe.get("skin", {})
    beard = skin_cfg.get("beard")
    splats = beard_splats(skin_obj, m, beard) if beard else ()
    skin_img = scaled_image(skin_texture_path(skin_cfg.get("name", "young_caucasian_male")),
                            skin_cfg.get("size", 1024), tuple(skin_cfg.get("tint", (1, 1, 1))), work, "skin",
                            splats=splats, splat_colour=tuple(beard.get("color", (0.62, 0.60, 0.58))) if beard else (0, 0, 0))
    eye_img = scaled_image(eye_png, 128, (1, 1, 1), work, "eyes")
    skin_mat = image_material("skin", skin_img, 0.62)
    eyes_mat = image_material("eyes", eye_img, 0.18)
    cloth_mat = cloth_material("cloth", recipe.get("cloth_roughness", 0.88))

    decimate(skin_obj, skin_ratio)
    paint(skin_obj, lambda p: (1.0, 1.0, 1.0))
    skin_obj.data.materials.append(skin_mat)
    eyes.data.materials.clear()
    eyes.data.materials.append(eyes_mat)
    paint(eyes, lambda p: (1.0, 1.0, 1.0))
    for mod in list(eyes.modifiers):
        if mod.type != "ARMATURE":
            eyes.modifiers.remove(mod)
    all_objs = []
    seed = 3.0
    for obj, ratio in cloth_parts:
        decimate(obj, ratio)
        kind = obj.get("garment", "tunic")
        colour = obj.get("color", [0.3, 0.3, 0.3])
        paint(obj, cloth_colour(colour, wear if kind not in ("leather",) else dict(wear, dirt=wear.get("dirt", 0.3) * 0.5), seed))
        seed += 1.7
        obj.data.materials.append(cloth_mat)
        all_objs.append(obj)
    all_objs += [skin_obj, eyes]       # cloth first: material slot 0 (see _vertex_colour)
    for o in all_objs:
        for key in ("garment", "color"):
            if key in o:
                del o[key]
    mesh = join(all_objs)
    mesh.name = "mesh"
    mesh.data.name = "mesh"
    for mod in list(mesh.modifiers):
        mesh.modifiers.remove(mod)
    triangulate(mesh)
    mesh.parent = rig
    arm_mod = mesh.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = rig
    mpfb_body.remove_finger_bones(rig)
    # weights: four influences, normalised
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.mode_set(mode="OBJECT")
    for g in list(mesh.vertex_groups):
        if g.name not in BONES:
            mesh.vertex_groups.remove(g)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    for poly in mesh.data.polygons:
        poly.use_smooth = True
    log("triangles", tri_count(mesh), "vertices", len(mesh.data.vertices), "bones", len(rig.data.bones))
    for attr in mesh.data.color_attributes:
        vals = [tuple(d.color) for d in attr.data]
        n = len(vals)
        per_mat = {}
        for poly in mesh.data.polygons:
            for vi in poly.vertices:
                per_mat.setdefault(poly.material_index, []).append(tuple(attr.data[vi].color))
        for mi_, vs in sorted(per_mat.items()):
            log("  material slot", mi_, mesh.data.materials[mi_].name, "mean", [round(sum(v[i] for v in vs) / len(vs), 3) for i in range(3)])
        log("colour attribute", attr.name, attr.domain, attr.data_type, "active" if attr == mesh.data.color_attributes.active_color else "", "mean", [round(sum(v[i] for v in vals) / n, 3) for i in range(3)])
    return mesh, rig, m, out_dir, work


def build_animations(recipe, rig, m):
    info = {}
    cfg = recipe.get("animations", {})
    bvh_dir = ROOT / "characters" / "vendor" / "bvh"
    cache = {}

    def source(name):
        if name not in cache:
            cache[name] = retarget.Source(str(bvh_dir / f"{name}.bvh"))
        return cache[name]

    rt = retarget.Retargeter(rig)
    rt_ref = {}
    for clip, c in cfg.items():
        src = source(c["bvh"])
        if c["bvh"] not in rt_ref:
            rt.reference(src)
            rt_ref[c["bvh"]] = True
        else:
            rt.reference(src)
        if c["type"] == "walk":
            frames, meta = retarget.walk_clip(src, rt, SPEED, fps_out=c.get("fps", 30))
        else:
            a, b = c["range_s"]
            frames, meta = retarget.clip_from_range(src, rt, int(a * src.fps), int(b * src.fps), fps_out=c.get("fps", 30),
                                                    loop_overlap_s=c.get("overlap_s", 0.5), rate=c.get("rate", 1.0))
        frames = retarget.ground_clip(rt, frames, rig)
        meta["source"] = c["bvh"]
        retarget.make_action(rig, rt, clip, frames, fps=meta["fps"])
        if c["type"] == "walk":
            meta.update(retarget.walk_metadata(rt, frames, meta))
        info[clip] = meta
        log("clip", clip, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in meta.items() if k != "contacts"})
    rig.animation_data.action = None
    return info


def export(recipe, mesh, rig, out_dir, info, m):
    out_dir.mkdir(parents=True, exist_ok=True)
    glb = out_dir / f"{recipe['id']}.glb"
    for o in bpy.context.selected_objects:
        o.select_set(False)
    mesh.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(
        filepath=str(glb), export_format="GLB", use_selection=True, export_apply=False,
        export_image_format="JPEG", export_jpeg_quality=85, export_yup=True, export_skins=True,
        export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
        export_optimize_animation_size=True, export_vertex_color="MATERIAL", export_all_vertex_colors=False,
        export_cameras=False, export_lights=False, export_morph=False, export_texcoords=True,
        export_normals=True, export_tangents=False, export_def_bones=False)
    meta = {
        "id": recipe["id"],
        "height_m": m.height,
        "speed_m_s": SPEED,
        "animations": info,
        "triangles": tri_count(mesh),
    }
    (out_dir / f"{recipe['id']}.json").write_text(json.dumps(meta, indent=1, default=lambda o: list(o)))
    log("wrote", glb, glb.stat().st_size // 1024, "KiB")


def main():
    recipe_path, options = parse_args()
    recipe = load_recipe(recipe_path)
    mesh, rig, m, out_dir, work = build(recipe, options)
    info = {} if options.get("no-anim") else build_animations(recipe, rig, m)
    if not options.get("no-export"):
        export(recipe, mesh, rig, out_dir, info, m)
    if options.get("preview"):
        import preview
        preview.preview(rig, str(work / "preview"))


if __name__ == "__main__":
    main()
