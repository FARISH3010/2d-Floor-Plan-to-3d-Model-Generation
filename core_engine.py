# -*- coding: utf-8 -*-
"""
Core Engine for 3D Geometry Processing, Preview Rendering, Multi-Format Exporter,
Building Element Generation, PBR Material Shader Generator, and AI Texture Recommendation.
"""

import json
import os
import math
import numpy as np
import trimesh
from PIL import Image
import matplotlib
matplotlib.use('Agg') # Non-interactive background renderer
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from shapely.geometry import Polygon

def load_predictions(json_path):
    if not os.path.exists(json_path):
        return []
    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
            return data.get("predictions", [])
    except Exception as e:
        print(f"Error loading JSON predictions: {e}")
        return []

def build_floorplan_trimesh_scene(predictions, wall_h=250.0, door_h=200.0, win_sill=90.0, win_h=120.0, include_elements=True):
    """
    Builds a complete 3D Trimesh architecture representation:
    - Extruded Solid Walls & Polygon Contour Wall Segments
    - Carved Door & Window Cutters
    - Floor Slabs (-15cm) & Ceiling Plates (+15cm)
    """
    wall_meshes = []
    cutters = []
    extra_elements = []

    min_x, max_x = float('inf'), float('-inf')
    min_y, max_y = float('inf'), float('-inf')

    for p in predictions:
        cls = p.get("class")
        cx = float(p.get("x", 0))
        cy = -float(p.get("y", 0)) # Invert Y for top-down architecture
        w = float(p.get("width", 10))
        h = float(p.get("height", 10))
        pts = p.get("polygon") or p.get("points") # Non-orthogonal polygon contours

        min_x = min(min_x, cx - w/2)
        max_x = max(max_x, cx + w/2)
        min_y = min(min_y, cy - h/2)
        max_y = max(max_y, cy + h/2)

        if cls == "wall":
            if pts and len(pts) >= 3:
                # Angled / non-orthogonal polygon contour wall
                try:
                    poly_2d = [(pt["x"], -pt["y"]) for pt in pts]
                    shapely_poly = Polygon(poly_2d)
                    if shapely_poly.is_valid:
                        mesh_poly = trimesh.creation.extrude_polygon(shapely_poly, height=wall_h)
                        wall_meshes.append(mesh_poly)
                        continue
                except Exception:
                    pass

            # Standard box wall
            box = trimesh.creation.box(extents=[w, h, wall_h])
            box.apply_translation([cx, cy, wall_h / 2.0])
            wall_meshes.append(box)

        elif cls in ["door", "window"]:
            if cls == "door":
                z_bottom = 0.0
                z_top = door_h
            else:
                z_bottom = win_sill
                z_top = win_sill + win_h

            cutter_h = max(1.0, z_top - z_bottom)
            pad_x = 0.5 if w > h else 20.0
            pad_y = 20.0 if w > h else 0.5

            box = trimesh.creation.box(extents=[w + pad_x, h + pad_y, cutter_h])
            box.apply_translation([cx, cy, z_bottom + (cutter_h / 2.0)])
            cutters.append(box)

            # Generate glass panes for windows
            if cls == "window" and include_elements:
                glass = trimesh.creation.box(extents=[w * 0.9, h * 0.15, win_h * 0.9])
                glass.apply_translation([cx, cy, win_sill + (win_h / 2.0)])
                extra_elements.append(glass)

    if not wall_meshes:
        return trimesh.Trimesh()

    unified_walls = trimesh.util.concatenate(wall_meshes)

    # Perform boolean subtraction with cutters
    for cutter in cutters:
        try:
            diff = trimesh.boolean.difference([unified_walls, cutter], engine='scad')
            if diff and not diff.is_empty:
                unified_walls = diff
        except Exception:
            pass

    # Add Floor Slab & Ceiling Plate
    if include_elements and min_x != float('inf'):
        slab_w = (max_x - min_x) + 40.0
        slab_h = (max_y - min_y) + 40.0
        slab_cx = (min_x + max_x) / 2.0
        slab_cy = (min_y + max_y) / 2.0

        # Floor Slab (-15cm)
        floor_slab = trimesh.creation.box(extents=[slab_w, slab_h, 15.0])
        floor_slab.apply_translation([slab_cx, slab_cy, -7.5])
        extra_elements.append(floor_slab)

        # Ceiling Plate (+15cm)
        ceiling_plate = trimesh.creation.box(extents=[slab_w, slab_h, 15.0])
        ceiling_plate.apply_translation([slab_cx, slab_cy, wall_h + 7.5])
        extra_elements.append(ceiling_plate)

    if extra_elements:
        all_parts = [unified_walls] + extra_elements
        return trimesh.util.concatenate(all_parts)

    return unified_walls

def generate_pbr_maps(selected_texture, output_dir, res=512):
    """
    Generates 5 Photorealistic PBR Texture Maps (Albedo, Normal, Roughness, AO, Displacement)
    with tangent-space procedural normal gradients.
    """
    os.makedirs(output_dir, exist_ok=True)
    x = np.linspace(0, 10, res)
    y = np.linspace(0, 10, res)
    X, Y = np.meshgrid(x, y)

    # Procedural Heightfield Noise
    if "brick" in selected_texture or "p3_brick" in selected_texture:
        # Brick & Mortar pattern
        brick_w, brick_h = 0.8, 0.35
        row = np.floor(Y / brick_h)
        col = np.floor((X + (row % 2) * (brick_w / 2)) / brick_w)
        u_mod = (X + (row % 2) * (brick_w / 2)) % brick_w
        v_mod = Y % brick_h

        mortar_thickness = 0.04
        is_mortar = (u_mod < mortar_thickness) | (v_mod < mortar_thickness)
        height = np.where(is_mortar, 0.1, 0.85 + 0.15 * np.sin(X * 20 + Y * 20))
        albedo_color = np.where(is_mortar[..., None], [80, 80, 80], [180, 70, 50])
        roughness = np.where(is_mortar, 0.9, 0.5)

    elif "rock" in selected_texture or "stone" in selected_texture:
        # Ridged Rock / Stone
        height = np.abs(np.sin(X * 3.0 + np.cos(Y * 3.0))) * 0.8 + 0.2 * np.random.rand(res, res)
        albedo_color = (height[..., None] * np.array([120, 120, 125])).astype(np.uint8)
        roughness = 0.8 - height * 0.3

    elif "wood" in selected_texture:
        # Wood Grain
        r = np.sqrt((X - 5)**2 + (Y - 5)**2)
        height = 0.5 + 0.5 * np.sin(r * 12 + np.sin(X * 8))
        albedo_color = (height[..., None] * np.array([160, 110, 60])).astype(np.uint8)
        roughness = 0.3 + height * 0.4

    else:
        # Wave / Turbulence Default
        height = 0.5 + 0.5 * np.sin(X * 4 + Y * 2) * np.cos(X * 2 - Y * 4)
        albedo_color = (height[..., None] * np.array([200, 200, 210])).astype(np.uint8)
        roughness = 0.4 + height * 0.2

    # 1. Height / Displacement Map
    disp_img = Image.fromarray((height * 255).astype(np.uint8))
    disp_img.save(os.path.join(output_dir, f"{selected_texture}_displacement.png"))

    # 2. Albedo / Diffuse Map
    albedo_img = Image.fromarray(albedo_color.astype(np.uint8))
    albedo_img.save(os.path.join(output_dir, f"{selected_texture}_albedo.png"))

    # 3. Roughness Map
    rough_img = Image.fromarray((np.clip(roughness, 0, 1) * 255).astype(np.uint8))
    rough_img.save(os.path.join(output_dir, f"{selected_texture}_roughness.png"))

    # 4. Tangent-Space Normal Map (from height gradients: dH/dx, dH/dy)
    dKdx, dKdy = np.gradient(height)
    strength = 8.0
    Nx = -dKdx * strength
    Ny = -dKdy * strength
    Nz = np.ones_like(height)
    norm = np.sqrt(Nx**2 + Ny**2 + Nz**2)
    Nx, Ny, Nz = Nx / norm, Ny / norm, Nz / norm

    normal_rgb = np.stack([
        ((Nx + 1.0) * 0.5 * 255),
        ((Ny + 1.0) * 0.5 * 255),
        (Nz * 255)
    ], axis=-1).astype(np.uint8)
    normal_img = Image.fromarray(normal_rgb)
    normal_img.save(os.path.join(output_dir, f"{selected_texture}_normal.png"))

    # 5. Ambient Occlusion (AO) Map
    ao = np.clip(1.0 - (dKdx**2 + dKdy**2) * 5.0, 0.2, 1.0)
    ao_img = Image.fromarray((ao * 255).astype(np.uint8))
    ao_img.save(os.path.join(output_dir, f"{selected_texture}_ao.png"))

    return True

def render_3d_preview_image(json_path, output_img_path, wall_h=250.0, door_h=200.0, win_sill=90.0, win_h=120.0, wall_color=(150, 150, 150), elev=35, azim=-45, wireframe=False):
    """
    Renders an isometric / custom view 3D preview image of the generated floorplan.
    """
    predictions = load_predictions(json_path)
    if not predictions:
        return False

    fig = plt.figure(figsize=(6.5, 4.8), facecolor='#0D0E11')
    ax = fig.add_subplot(111, projection='3d')
    ax.set_facecolor('#0D0E11')

    if isinstance(wall_color, (list, tuple)) and len(wall_color) == 3:
        wall_hex = '#%02x%02x%02x' % (int(wall_color[0]), int(wall_color[1]), int(wall_color[2]))
    elif isinstance(wall_color, str) and wall_color.startswith("#"):
        wall_hex = wall_color
    else:
        wall_hex = '#4F46E5'

    face_alpha = 0.25 if wireframe else 0.85
    edge_lw = 1.2 if wireframe else 0.5

    walls = [p for p in predictions if p.get("class") == "wall"]
    openings = [p for p in predictions if p.get("class") in ["door", "window"]]

    min_x, max_x = float('inf'), float('-inf')
    min_y, max_y = float('inf'), float('-inf')

    # Draw Walls
    for p in walls:
        cx = float(p.get("x", 0))
        cy = -float(p.get("y", 0))
        w = float(p.get("width", 10))
        h = float(p.get("height", 10))

        min_x = min(min_x, cx - w/2)
        max_x = max(max_x, cx + w/2)
        min_y = min(min_y, cy - h/2)
        max_y = max(max_y, cy + h/2)

        x0, x1 = cx - w/2, cx + w/2
        y0, y1 = cy - h/2, cy + h/2
        z0, z1 = 0, wall_h

        vertices = np.array([
            [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
            [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]
        ])

        faces = [
            [vertices[0], vertices[1], vertices[5], vertices[4]],
            [vertices[7], vertices[6], vertices[2], vertices[3]],
            [vertices[0], vertices[4], vertices[7], vertices[3]],
            [vertices[1], vertices[2], vertices[6], vertices[5]],
            [vertices[4], vertices[5], vertices[6], vertices[7]]
        ]

        poly = Poly3DCollection(faces, facecolors=wall_hex, linewidths=edge_lw, edgecolors='#4B5563' if wireframe else '#1E293B', alpha=face_alpha)
        ax.add_collection3d(poly)

    # Draw Doors & Windows Cutters
    for p in openings:
        cx = float(p.get("x", 0))
        cy = -float(p.get("y", 0))
        w = float(p.get("width", 10))
        h = float(p.get("height", 10))
        cls = p.get("class")

        x0, x1 = cx - w/2, cx + w/2
        y0, y1 = cy - h/2, cy + h/2
        z0 = 0 if cls == "door" else win_sill
        z1 = door_h if cls == "door" else win_sill + win_h
        color = '#EF4444' if cls == "door" else '#38BDF8'

        vertices = np.array([
            [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
            [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]
        ])

        faces = [
            [vertices[0], vertices[1], vertices[5], vertices[4]],
            [vertices[7], vertices[6], vertices[2], vertices[3]],
            [vertices[0], vertices[4], vertices[7], vertices[3]],
            [vertices[1], vertices[2], vertices[6], vertices[5]],
            [vertices[4], vertices[5], vertices[6], vertices[7]]
        ]

        poly = Poly3DCollection(faces, facecolors=color, linewidths=0.5, edgecolors='#FFFFFF', alpha=0.9)
        ax.add_collection3d(poly)

    if min_x != float('inf'):
        margin = max(max_x - min_x, max_y - min_y) * 0.1
        ax.set_xlim(min_x - margin, max_x + margin)
        ax.set_ylim(min_y - margin, max_y + margin)
        ax.set_zlim(0, wall_h * 1.2)

    ax.view_init(elev=elev, azim=azim)
    ax.axis('off')
    plt.tight_layout()
    plt.savefig(output_img_path, dpi=130, bbox_inches='tight', facecolor='#0D0E11')
    plt.close(fig)
    return True

def export_3d_floorplan(json_path, export_path, file_format="obj", wall_h=250.0, door_h=200.0, win_sill=90.0, win_h=120.0):
    """
    Exports the complete 3D floorplan (with slabs & building elements) directly to .OBJ or .STL.
    """
    predictions = load_predictions(json_path)
    if not predictions:
        return False, "No predictions found to export."

    mesh = build_floorplan_trimesh_scene(predictions, wall_h, door_h, win_sill, win_h, include_elements=True)
    if mesh.is_empty:
        return False, "Generated mesh is empty."

    mesh.export(export_path, file_type=file_format.lower())
    return True, f"Successfully exported 3D building model to '{export_path}'"

def recommend_ai_texture(json_path):
    """
    AI preset logic that analyzes floorplan complexity and recommends the best texture key.
    """
    predictions = load_predictions(json_path)
    if not predictions:
        return "p1_turbulence", "Turbulence Waves (Default)"

    wall_count = sum(1 for p in predictions if p.get("class") == "wall")
    door_count = sum(1 for p in predictions if p.get("class") == "door")

    if wall_count > 15:
        return "p2_coiled_earthbag", "Coiled Earthbag (Recommended for complex multi-room layouts)"
    elif door_count > 4:
        return "p3_brick_mortar", "Brick & Mortar (Recommended for standard residential coursing)"
    elif wall_count > 8:
        return "p4_diagonal_fluted", "Diagonal Fluted Rib (Recommended for modern architectural facades)"
    else:
        return "p1_cellular", "Cellular Worley (Recommended for organic open-plan structures)"
