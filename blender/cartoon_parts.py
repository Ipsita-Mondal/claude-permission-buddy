"""Shared helpers for the buddy's Blender characters (naughty_kid.py, gadget_cat.py,
silent_cat.py). Each character script calls start(), builds Parts, then finish().

Every moving part is its own object whose origin is its joint, and the names are the
contract with web/main.js: Body, Arm_L, Arm_R, Leg_L, Leg_R, Eye_L, Eye_R, Mouth
(_L / _R = left / right side of the screen). Characters are about 2 units tall and
centred on the origin, so the same animation code drives all of them.
Coordinates passed to Part are three.js coords: x right, y up, z toward the viewer.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

PART_NAMES = ["Body", "Eye_L", "Eye_R", "Mouth", "Arm_L", "Arm_R", "Leg_L", "Leg_R"]
MATERIALS = {}


def srgb_to_linear(channel):
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def start(colours):
    """Parses --out/--preview, empties the scene and makes one material per colour."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--preview", help="folder for front, three-quarter and side renders")
    args = parser.parse_args(argv)
    for existing in list(bpy.data.objects):
        bpy.data.objects.remove(existing, do_unlink=True)
    for name, rgb in colours.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*[srgb_to_linear(c) for c in rgb], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.2 if name in ("EyeWhite", "Pupil") else 0.55
        MATERIALS[name] = mat
    return args


def to_blender(x, y, z):
    """Three.js coords (x right, y up, z toward the viewer) -> Blender (z up, -y front)."""
    return Vector((x, -z, y))


def rotation_matrix(rotation):
    """Rotation in degrees about the three.js x, y, z axes, as a Blender 4x4 matrix."""
    return Euler([math.radians(a) for a in (rotation[0], -rotation[2], rotation[1])]).to_matrix().to_4x4()


class Part:
    """One exported object: an origin (joint) plus primitives in coords relative to it."""

    def __init__(self, name, origin):
        self.name = name
        self.origin = origin
        self.bm = bmesh.new()
        self.material_names = []

    def _finish(self, geometry, material_name):
        if material_name not in self.material_names:
            self.material_names.append(material_name)
        index = self.material_names.index(material_name)
        faces = {face for vert in geometry["verts"] for face in vert.link_faces}
        for face in faces:
            face.material_index = index
            face.smooth = True

    def ellipsoid(self, centre, radii, material_name, rotation=(0, 0, 0), segments=32):
        rx, ry, rz = radii
        matrix = (
            Matrix.Translation(to_blender(*centre))
            @ rotation_matrix(rotation)
            @ Matrix.Diagonal(Vector((rx, rz, ry, 1.0)))
        )
        geometry = bmesh.ops.create_uvsphere(
            self.bm, u_segments=segments, v_segments=segments // 2, radius=1.0, matrix=matrix
        )
        self._finish(geometry, material_name)

    def cylinder(self, centre, length, radius, material_name, radius_top=None,
                 rotation=(0, 0, 0), segments=24):
        """Cylinder (or cone, with radius_top=0) along the y axis, then rotated."""
        matrix = Matrix.Translation(to_blender(*centre)) @ rotation_matrix(rotation)
        geometry = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=segments,
            radius1=radius, radius2=radius if radius_top is None else radius_top,
            depth=length, matrix=matrix,
        )
        self._finish(geometry, material_name)

    def tube(self, top, length, radius, material_name, radius_bottom=None):
        """Vertical cylinder hanging down from `top`."""
        centre = Vector(top) - Vector((0, length / 2, 0))
        matrix = Matrix.Translation(to_blender(*centre))
        geometry = bmesh.ops.create_cone(
            self.bm, cap_ends=True, cap_tris=False, segments=24,
            radius1=radius_bottom or radius, radius2=radius, depth=length, matrix=matrix,
        )
        self._finish(geometry, material_name)

    def build(self):
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for material_name in self.material_names:
            mesh.materials.append(MATERIALS[material_name])
        obj = bpy.data.objects.new(self.name, mesh)
        obj.location = to_blender(*self.origin)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def render_previews(preview_folder):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = scene.render.resolution_y = 640
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"   # match three.js' plain sRGB output
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.8, 0.85, 0.9, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
    scene.world = world
    sun_data = bpy.data.lights.new("Key", "SUN")
    sun_data.energy = 3.0
    sun = bpy.data.objects.new("Key", sun_data)
    sun.rotation_euler = Euler((math.radians(50), 0, math.radians(-30)))
    scene.collection.objects.link(sun)
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 2.6
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    target = Vector((0, 0, 0))
    preview_dir = Path(preview_folder).resolve()
    preview_dir.mkdir(parents=True, exist_ok=True)
    for view_name, angle in (("front", 0), ("three_quarter", 35), ("side", 90)):
        radians = math.radians(angle)
        cam.location = Vector((6 * math.sin(radians), -6 * math.cos(radians), 0.4))
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(preview_dir / f"{view_name}.png")
        bpy.ops.render.render(write_still=True)
    for helper in (sun, cam):
        bpy.data.objects.remove(helper, do_unlink=True)


def finish(args):
    """Optional preview renders, then exports the eight parts as one GLB."""
    if args.preview:
        render_previews(args.preview)
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for name in PART_NAMES:
        bpy.data.objects[name].select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(out), export_format="GLB", use_selection=True,
        export_cameras=False, export_lights=False, export_animations=False,
    )
    print(json.dumps({
        "status": "exported", "file": str(out), "bytes": out.stat().st_size,
        "parts": {name: len(bpy.data.objects[name].data.polygons) for name in PART_NAMES},
    }))
