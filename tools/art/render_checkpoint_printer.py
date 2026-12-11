"""Build the checkpoint illustration from coherent Blender geometry.

Run with Blender 4.3:
  blender --background --python tools/art/render_checkpoint_printer.py -- output.png
Dimensions are illustrative, not manufacturing specifications. No third-party assets.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)


def material(name, color, metallic=0, roughness=0.4):
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*color, 1)
    result.use_nodes = True
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return result


frame = material("Anodized graphite", (0.065, 0.10, 0.13), 0.7, 0.29)
slot = material("Recessed extrusion slots", (0.012, 0.021, 0.027), 0.3)
blue = material("Workshop blue powder coat", (0.055, 0.24, 0.36), 0.35)
steel = material("Brushed steel", (0.52, 0.60, 0.65), 0.85, 0.24)
rubber = material("Rubber and belt", (0.014, 0.02, 0.025), 0, 0.65)
brass = material("Brass nozzle", (0.62, 0.38, 0.10), 0.75, 0.28)
amber = material("Amber filament", (0.95, 0.48, 0.075), 0, 0.32)
bed_surface = material("Textured build sheet", (0.24, 0.29, 0.30), 0.65, 0.57)
screen = material("Screen glass", (0.025, 0.075, 0.10), 0.15, 0.22)
screen_ink = material("Screen marks", (0.30, 0.75, 0.87), 0.1)


def box(name, center, size, mat, bevel=0.025):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if bevel:
        modifier = obj.modifiers.new("Machined edges", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
        obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return obj


def cylinder(name, center, radius, depth, mat, axis="Z"):
    rotation = {"Z": (0, 0, 0), "X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0)}
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64, radius=radius, depth=depth, location=center, rotation=rotation[axis]
    )
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    modifier = obj.modifiers.new("Edge bevel", "BEVEL")
    modifier.width = 0.012
    modifier.segments = 3
    obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def tube(name, points, radius, mat):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, position in zip(spline.bezier_points, points):
        point.co = position
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


# The frame, gantry and bed share one Cartesian coordinate system.
box("Electronics base", (0, 0, 0.34), (3.3, 3.0, 0.5), blue, 0.09)
box("Base top", (0, 0, 0.615), (3.18, 2.88, 0.08), frame)
for x in (-1.28, 1.28):
    for y in (-1.15, 1.15):
        cylinder("Rubber foot", (x, y, 0.055), 0.19, 0.18, rubber)
for x in (-1.44, 1.44):
    box("Upright extrusion", (x, 0.70, 2.51), (0.22, 0.26, 3.82), frame)
    box("Upright front T-slot", (x, 0.563, 2.51), (0.055, 0.012, 3.69), slot, 0.003)
    box(
        "Upright outer T-slot",
        (x + math.copysign(0.116, x), 0.70, 2.51),
        (0.012, 0.065, 3.69),
        slot,
        0.003,
    )
    box("Upright foot bracket", (x, 0.52, 0.83), (0.39, 0.55, 0.31), blue)
    cylinder("Z lead screw", (x + math.copysign(-0.21, x), 0.68, 2.47), 0.032, 3.5, steel)
    for z in (0.86, 4.20):
        cylinder("Frame fastener", (x, 0.545, z), 0.048, 0.025, steel, "Y")
box("Top cross member", (0, 0.70, 4.40), (3.10, 0.28, 0.24), frame)
box("Top member slot", (0, 0.551, 4.40), (2.94, 0.012, 0.06), slot, 0.003)

# Y motion supports a horizontal, square build plate.
for x in (-0.78, 0.78):
    cylinder("Y guide rail", (x, -0.02, 0.78), 0.065, 2.55, steel, "Y")
    box("Y bearing block", (x, -0.28, 0.87), (0.29, 0.55, 0.22), frame)
box("Bed carriage", (0, -0.28, 0.99), (2.43, 2.2, 0.10), frame)
for x in (-1.02, 1.02):
    for y in (-1.20, 0.62):
        cylinder("Bed leveling spacer", (x, y, 1.10), 0.07, 0.15, brass)
box("Heated bed", (0, -0.28, 1.21), (2.72, 2.48, 0.12), steel)
box("Build sheet", (0, -0.28, 1.285), (2.68, 2.44, 0.025), bed_surface, 0.008)
box("Build sheet handle", (0, -1.58, 1.27), (0.54, 0.22, 0.045), bed_surface)

# X carriage and hotend; nozzle points vertically towards the plate.
box("X gantry", (0, 0.47, 2.87), (2.86, 0.20, 0.22), frame)
for z in (2.79, 2.96):
    cylinder("X guide rod", (0, 0.30, z), 0.035, 2.7, steel, "X")
box("X belt", (0, 0.18, 2.91), (2.74, 0.028, 0.065), rubber, 0.003)
for x in (-1.42, 1.42):
    box("Gantry end carriage", (x, 0.48, 2.87), (0.34, 0.48, 0.48), blue)
box("Extruder carriage", (0.38, 0.17, 2.86), (0.48, 0.23, 0.48), frame)
box("Print head shroud", (0.38, -0.075, 2.67), (0.59, 0.40, 0.53), blue, 0.06)
cylinder("Cooling fan housing", (0.38, -0.292, 2.70), 0.20, 0.07, rubber, "Y")
cylinder("Fan center", (0.38, -0.337, 2.70), 0.055, 0.025, steel, "Y")
for angle in range(0, 360, 60):
    radians = math.radians(angle)
    tube(
        "Fan guard",
        [
            (0.38, -0.353, 2.70),
            (0.38 + 0.17 * math.cos(radians), -0.353, 2.70 + 0.17 * math.sin(radians)),
        ],
        0.009,
        frame,
    )
box("Heater block", (0.38, -0.04, 2.34), (0.19, 0.17, 0.13), steel)
bpy.ops.mesh.primitive_cone_add(
    vertices=48, radius1=0.018, radius2=0.07, depth=0.10, location=(0.38, -0.04, 2.225)
)
bpy.context.object.data.materials.append(brass)

# A small physical calibration part, not a live task-status visualization.
box("Amber calibration part", (-0.30, -0.38, 1.49), (0.58, 0.58, 0.38), amber, 0.035)
for z in (1.34, 1.39, 1.44, 1.49, 1.54, 1.59, 1.64):
    box("Visible print layer", (-0.30, -0.38, z), (0.583, 0.583, 0.009), amber, 0.02)

# The spool has an axle, flanges and wound filament, all on the X axis.
for x in (-0.40, 0.40):
    box("Spool support", (x, 0.70, 4.72), (0.09, 0.21, 0.50), blue)
cylinder("Spool axle", (0, 0.70, 4.99), 0.065, 1.03, steel, "X")
cylinder("Filament winding", (0, 0.70, 4.99), 0.47, 0.57, amber, "X")
for x in (-0.32, 0.32):
    cylinder("Spool flange", (x, 0.70, 4.99), 0.55, 0.055, frame, "X")
    cylinder("Spool hub inset", (x + math.copysign(0.032, x), 0.70, 4.99), 0.19, 0.025, steel, "X")
    cylinder("Axle end", (x + math.copysign(0.05, x), 0.70, 4.99), 0.07, 0.03, slot, "X")
tube(
    "Filament feed",
    [(0, 0.28, 5.19), (0.25, -0.04, 4.70), (0.37, -0.03, 3.70), (0.38, 0.04, 3.13)],
    0.016,
    amber,
)
tube(
    "Head cable loom",
    [(1.4, 0.75, 2.88), (0.9, 0.9, 3.60), (0.38, 0.13, 3.30), (0.38, 0.1, 3.13)],
    0.045,
    rubber,
)

# Front panel is physically mounted to the base; no floating screen.
box("Front control fascia", (0.78, -1.527, 0.35), (1.35, 0.13, 0.37), frame)
box("LCD", (0.52, -1.60, 0.37), (0.63, 0.018, 0.23), screen, 0.008)
for z, length in ((0.42, 0.40), (0.34, 0.26)):
    box("LCD readout", (0.49, -1.614, z), (length, 0.008, 0.018), screen_ink, 0.002)
cylinder("Control knob", (1.20, -1.64, 0.36), 0.105, 0.12, rubber, "Y")
box("Front identification plate", (-0.84, -1.516, 0.36), (0.52, 0.015, 0.16), steel)


def area(name, position, power, size, color):
    bpy.ops.object.light_add(type="AREA", location=position)
    light = bpy.context.object
    light.name = name
    light.data.energy = power
    light.data.shape = "DISK"
    light.data.size = size
    light.data.color = color
    light.rotation_euler = (
        (Vector((0, 0, 2.5)) - light.location).to_track_quat("-Z", "Y").to_euler()
    )


area("Large softbox", (2, -5, 8), 1000, 5, (1, 0.91, 0.80))
area("Cool fill", (-4, -1, 4), 750, 4, (0.72, 0.86, 1))
area("Rear rim", (3, 4, 6), 1300, 3, (0.85, 0.94, 1))
scene = bpy.context.scene
scene.world.color = (0.35, 0.35, 0.35)
bpy.ops.object.camera_add(location=(8, -12, 8.0))
camera = bpy.context.object
camera.rotation_euler = (Vector((0, 0, 2.65)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.type = "ORTHO"
camera.data.ortho_scale = 6.8
scene.camera = camera
scene.render.engine = "CYCLES"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.resolution_x = 1100
scene.render.resolution_y = 1100
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "AgX"
output = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
output.parent.mkdir(parents=True, exist_ok=True)
scene.render.filepath = str(output)
bpy.ops.wm.save_as_mainfile(filepath=str(output.with_suffix(".blend")))
bpy.ops.render.render(write_still=True)
