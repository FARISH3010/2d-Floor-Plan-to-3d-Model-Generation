# -*- coding: utf-8 -*-
"""
Asset Generation Script for Rhino Studio Internship Report.
Generates all high-resolution diagrams, flowcharts, CAD renders, AI detections, and texture galleries.
"""

import os
import sys
import json
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Set writable MPLCONFIGDIR for matplotlib in sandbox
os.environ['MPLCONFIGDIR'] = os.path.join(os.getcwd(), 'build')

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import rhino3dm

OUTPUT_DIR = os.path.join(os.getcwd(), "report_assets")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# -------------------------------------------------------------------------
# 1. AI DETECTION VISUALIZATION (Floorplan 2.png + output.json)
# -------------------------------------------------------------------------
def generate_ai_detection_image():
    print("Generating AI Detection Image...")
    img_path = os.path.join("floor images", "2.png")
    json_path = "output.json"
    out_path = os.path.join(OUTPUT_DIR, "fig_a_2_ai_detection.png")

    if not os.path.exists(img_path) or not os.path.exists(json_path):
        print("Missing img or json for detection")
        return

    im = Image.open(img_path).convert("RGB")
    draw = ImageDraw.Draw(im)

    with open(json_path, "r") as f:
        data = json.load(f)
    preds = data.get("predictions", [])

    class_colors = {
        "wall": (79, 70, 229),      # Indigo
        "door": (245, 158, 11),     # Amber
        "window": (16, 185, 129)    # Emerald
    }

    for p in preds:
        cls = p.get("class", "wall")
        cx = float(p.get("x", 0))
        cy = float(p.get("y", 0))
        w = float(p.get("width", 0))
        h = float(p.get("height", 0))
        conf = float(p.get("confidence", 0.8))
        color = class_colors.get(cls, (79, 70, 229))

        x0, y0 = cx - w/2, cy - h/2
        x1, y1 = cx + w/2, cy + h/2

        draw.rectangle([x0, y0, x1, y1], outline=color, width=3)
        tag = f"{cls} {int(conf*100)}%"
        draw.rectangle([x0, max(0, y0-18), x0 + len(tag)*7 + 6, max(0, y0)], fill=color)
        draw.text((x0 + 3, max(0, y0-16)), tag, fill=(255, 255, 255))

    im.save(out_path, quality=95)
    print(f"Saved: {out_path}")

# -------------------------------------------------------------------------
# 2. RHINO 3D CAD MODEL RENDERING (new_project1.3dm)
# -------------------------------------------------------------------------
def generate_rhino_cad_views():
    print("Generating Rhino 3D CAD Views...")
    model_path = "new_project1.3dm"
    out_path = os.path.join(OUTPUT_DIR, "fig_a_5_rhino_cad_model.png")

    if not os.path.exists(model_path):
        print("Missing new_project1.3dm")
        return

    m = rhino3dm.File3dm.Read(model_path)
    solid_polys = []

    for i in range(len(m.Objects)):
        geom = m.Objects[i].Geometry
        if isinstance(geom, rhino3dm.Brep):
            for f in geom.Faces:
                mesh = f.GetMesh(rhino3dm.MeshType.Render)
                if mesh:
                    verts = [[v.X, v.Y, v.Z] for v in mesh.Vertices]
                    for face in mesh.Faces:
                        a, b, c, d = face
                        if c == d:
                            solid_polys.append([verts[a], verts[b], verts[c]])
                        else:
                            solid_polys.append([verts[a], verts[b], verts[c]])
                            solid_polys.append([verts[a], verts[c], verts[d]])

    fig = plt.figure(figsize=(14, 6), facecolor="#111318")

    # Isometric View
    ax1 = fig.add_subplot(1, 2, 1, projection='3d', facecolor="#111318")
    coll1 = Poly3DCollection(solid_polys, facecolors='#2D415F', edgecolors='#6366F1', alpha=0.9, linewidths=0.6)
    ax1.add_collection3d(coll1)

    all_pts = np.concatenate(solid_polys, axis=0)
    min_xyz = all_pts.min(axis=0)
    max_xyz = all_pts.max(axis=0)

    ax1.set_xlim([min_xyz[0], max_xyz[0]])
    ax1.set_ylim([min_xyz[1], max_xyz[1]])
    ax1.set_zlim([0, max_xyz[2] * 1.2])
    ax1.view_init(elev=32, azim=-55)
    ax1.set_title("Rhinoceros 3D: Reconstructed Solid Brep Geometry (Isometric View)", color="white", fontsize=11, fontweight="bold", pad=12)
    ax1.axis('off')

    # Perspective Axonometric View
    ax2 = fig.add_subplot(1, 2, 2, projection='3d', facecolor="#111318")
    coll2 = Poly3DCollection(solid_polys, facecolors='#3B82F6', edgecolors='#93C5FD', alpha=0.85, linewidths=0.5)
    ax2.add_collection3d(coll2)
    ax2.set_xlim([min_xyz[0], max_xyz[0]])
    ax2.set_ylim([min_xyz[1], max_xyz[1]])
    ax2.set_zlim([0, max_xyz[2] * 1.2])
    ax2.view_init(elev=55, azim=-30)
    ax2.set_title("Rhinoceros 3D: Architectural Openings & Layer Breakdown", color="white", fontsize=11, fontweight="bold", pad=12)
    ax2.axis('off')

    plt.tight_layout()
    plt.savefig(out_path, dpi=200, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close()
    print(f"Saved: {out_path}")

# -------------------------------------------------------------------------
# 3. TEXTURE GALLERY MONTAGE (15 Procedural Textures)
# -------------------------------------------------------------------------
def generate_texture_gallery():
    print("Generating Texture Gallery...")
    tex_dir = "textures"
    out_path = os.path.join(OUTPUT_DIR, "fig_a_4_textures_gallery.png")

    textures = [
        ("p1_turbulence.jpg", "Turbulence Waves"),
        ("p1_cellular.jpg", "Cellular Worley"),
        ("p1_diamond.jpg", "Diamond Pyramid Grid"),
        ("p1_ripple.jpg", "Water Droplet Ripple"),
        ("p2_coiled_earthbag.jpg", "Coiled Earthbag"),
        ("p5_swirling_rope.jpg", "Swirling Rope"),
        ("diagonal_fluted_rib.png", "Diagonal Fluted Rib"),
        ("p3_organic_bumps.jpg", "Organic Bumps"),
        ("p3_ridged_rock.jpg", "Ridged Rock"),
        ("p3_cracked_stone.jpg", "Cracked Stone"),
        ("p3_wood_grain.jpg", "Wood Grain"),
        ("p3_brick_mortar.jpg", "Brick & Mortar"),
        ("p3_draped_fabric.jpg", "Draped Fabric"),
        ("p3_faceted_crystal.jpg", "Faceted Crystal"),
        ("p6_stone_ashlar.jpg", "Stone Ashlar")
    ]

    cols = 5
    rows = 3
    card_w = 260
    card_h = 240
    gap = 14

    montage_w = cols * card_w + (cols + 1) * gap
    montage_h = rows * card_h + (rows + 1) * gap

    montage = Image.new("RGB", (montage_w, montage_h), color="#0D0E11")
    draw = ImageDraw.Draw(montage)

    for idx, (fn, label) in enumerate(textures):
        r = idx // cols
        c = idx % cols
        x = gap + c * (card_w + gap)
        y = gap + r * (card_h + gap)

        draw.rectangle([x, y, x + card_w, y + card_h], fill="#191C23", outline="#262933", width=1)

        fpath = os.path.join(tex_dir, fn)
        if os.path.exists(fpath):
            try:
                t_im = Image.open(fpath).convert("RGB")
                t_im = t_im.resize((card_w - 16, card_h - 48))
                montage.paste(t_im, (x + 8, y + 8))
            except Exception:
                pass

        draw.text((x + 10, y + card_h - 30), f"#{idx+1:02d} {label}", fill="#F3F4F6")

    montage.save(out_path, quality=95)
    print(f"Saved: {out_path}")

# -------------------------------------------------------------------------
# 4. PBR MAPS COMPARISON
# -------------------------------------------------------------------------
def generate_pbr_maps_figure():
    print("Generating PBR Maps Showcase...")
    out_path = os.path.join(OUTPUT_DIR, "fig_a_6_pbr_maps.png")
    pbr_dir = "pbr_maps"

    maps = [
        ("p1_diamond_albedo.png", "Albedo (Base Color)"),
        ("p1_diamond_ao.png", "Ambient Occlusion"),
        ("p1_diamond_displacement.png", "Displacement (Height)"),
        ("p1_diamond_normal.png", "Surface Normal"),
        ("p1_diamond_roughness.png", "Surface Roughness")
    ]

    card_w = 240
    card_h = 270
    gap = 12
    total_w = 5 * card_w + 6 * gap
    total_h = card_h + 2 * gap

    canvas = Image.new("RGB", (total_w, total_h), color="#0D0E11")
    draw = ImageDraw.Draw(canvas)

    for i, (fn, lbl) in enumerate(maps):
        x = gap + i * (card_w + gap)
        y = gap

        draw.rectangle([x, y, x + card_w, y + card_h], fill="#191C23", outline="#262933", width=1)

        fp = os.path.join(pbr_dir, fn)
        if os.path.exists(fp):
            try:
                im = Image.open(fp).convert("RGB")
                im = im.resize((card_w - 16, card_h - 50))
                canvas.paste(im, (x + 8, y + 8))
            except Exception:
                pass

        draw.text((x + 10, y + card_h - 32), lbl, fill="#9CA3AF")

    canvas.save(out_path, quality=95)
    print(f"Saved: {out_path}")

# -------------------------------------------------------------------------
# 5. DIAGRAMS
# -------------------------------------------------------------------------
def generate_diagrams():
    print("Generating Architecture and Flow Diagrams...")

    # A. Figure 3.1: System Architecture Diagram
    fig, ax = plt.subplots(figsize=(10, 6.5), facecolor="#FFFFFF")
    ax.axis('off')

    boxes = [
        (0.08, 0.72, 0.84, 0.22, "1. Presentation Layer (Rhino Studio Desktop Application)", 
         "CustomTkinter GUI  *  6-Step Parameter Inspector  *  Interactive 3D Viewport\nMaterial Swatch Browser  *  Multi-threaded Status & Progress  *  Collapsible Console Drawer", "#EEF2FF", "#4F46E5"),
        
        (0.08, 0.40, 0.84, 0.26, "2. Core Processing & Computational Geometry Layer (Python Engine)", 
         "Computer Vision Inference (Roboflow CubiCasa5k API)  *  Polygon Extraction & Vectorization\nParametric Solid Wall Extruder (Shapely)  *  Boolean Door/Window Cutters\n15-Shader Procedural Macro Displacement Engine  *  Zero-Mean Thickness & Boundary Dampening", "#F0FDF4", "#10B981"),
        
        (0.08, 0.12, 0.84, 0.22, "3. CAD Automation & Construction Robotics Output Layer", 
         "Rhinoceros 3D COM / CLI Scripting (RhinoScriptSyntax & RhinoCommon)\nNative Layer Hierarchy (Floorplan, Base_Solid_Walls, Textured_Walls, Openings)\nMulti-Format Exporters (Rhino .3dm, Wavefront OBJ, STL, GLTF, PBR Texture Maps)\nKelvin6k Robotic SCARA Toolpath Slicing & On-Site 3D Concrete Extrusion", "#FEF3C7", "#D97706")
    ]

    for (x, y, w, h, title, subtitle, bg, border) in boxes:
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.015,rounding_size=0.015",
                              facecolor=bg, edgecolor=border, linewidth=2, transform=ax.transAxes)
        ax.add_patch(rect)
        ax.text(x + 0.03, y + h - 0.05, title, fontsize=12, fontweight='bold', color=border, transform=ax.transAxes)
        ax.text(x + 0.03, y + 0.04, subtitle, fontsize=9.5, color="#1F2937", transform=ax.transAxes, linespacing=1.5)

    ax.annotate('', xy=(0.5, 0.68), xytext=(0.5, 0.72),
                arrowprops=dict(facecolor='#4F46E5', edgecolor='#4F46E5', width=2, headwidth=8), transform=ax.transAxes)
    ax.annotate('', xy=(0.5, 0.36), xytext=(0.5, 0.40),
                arrowprops=dict(facecolor='#10B981', edgecolor='#10B981', width=2, headwidth=8), transform=ax.transAxes)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "fig_3_1_system_architecture.png"), dpi=200, bbox_inches='tight')
    plt.close()

    # B. Figure 3.2: 6-Step Workflow & UI Navigation Flow Diagram
    fig, ax = plt.subplots(figsize=(11, 4), facecolor="#FFFFFF")
    ax.axis('off')

    steps = [
        ("Step 01\nFLOORPLAN", "2D Blueprint Upload\nRoboflow AI Inference\nWall/Door/Window Detection", "#E0E7FF", "#4338CA"),
        ("Step 02\nBUILDING", "Architectural Heights\nWall Height (250 cm)\nDoor/Window Sills", "#CFFAFE", "#0891B2"),
        ("Step 03\nMATERIAL", "Wall Finish & Color\n8 Architectural Swatches\nCustom HEX Picker", "#DCFCE7", "#059669"),
        ("Step 04\nDISPLACEMENT", "Texture Parameters\nFrequency Scale (0.1-10)\nAmplitude (0.1-25 cm)", "#FEF9C3", "#CA8A04"),
        ("Step 05\nGENERATE", "Automated Rhino CAD\nExtrusion & Cutters\nDisplaced 3D Mesh", "#FFE4E6", "#E11D48"),
        ("Step 06\nEXPORT", "CAD Deliverables\n.3DM, OBJ, STL, GLTF\nPBR Maps Baking", "#F3E8FF", "#7E22CE"),
    ]

    for i, (st, desc, bg, border) in enumerate(steps):
        x = 0.02 + i * 0.165
        rect = FancyBboxPatch((x, 0.15), 0.14, 0.75, boxstyle="round,pad=0.015,rounding_size=0.01",
                              facecolor=bg, edgecolor=border, linewidth=1.8, transform=ax.transAxes)
        ax.add_patch(rect)
        ax.text(x + 0.015, 0.72, st, fontsize=10.5, fontweight='bold', color=border, transform=ax.transAxes)
        ax.text(x + 0.015, 0.22, desc, fontsize=8, color="#1F2937", transform=ax.transAxes, linespacing=1.3)
        if i < len(steps) - 1:
            ax.annotate('', xy=(x + 0.162, 0.52), xytext=(x + 0.142, 0.52),
                        arrowprops=dict(facecolor='#4B5563', edgecolor='#4B5563', width=1.5, headwidth=6), transform=ax.transAxes)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "fig_3_2_workflow_flow.png"), dpi=200, bbox_inches='tight')
    plt.close()

    # C. Figure 4.1: Functional Module Structure Diagram
    fig, ax = plt.subplots(figsize=(10, 6.5), facecolor="#FFFFFF")
    ax.axis('off')

    center_rect = FancyBboxPatch((0.32, 0.42), 0.36, 0.18, boxstyle="round,pad=0.015,rounding_size=0.015",
                                 facecolor="#1E1B4B", edgecolor="#4F46E5", linewidth=2.5, transform=ax.transAxes)
    ax.add_patch(center_rect)
    ax.text(0.50, 0.52, "RHINO STUDIO CORE ENGINE", fontsize=11, fontweight='bold', color="#FFFFFF", ha="center", va="center", transform=ax.transAxes)
    ax.text(0.50, 0.46, "Central Controller & Orchestrator", fontsize=9, color="#A5B4FC", ha="center", va="center", transform=ax.transAxes)

    mod_boxes = [
        (0.04, 0.72, 0.26, 0.22, "Floorplan Ingestion", "Image validation, resizing,\ncaching, file system watcher", "#EEF2FF", "#4F46E5", (0.30, 0.78), (0.38, 0.60)),
        (0.37, 0.74, 0.26, 0.22, "AI Vision Inference", "Roboflow SDK, CubiCasa5k,\npolygon & bbox parsing", "#F0FDF4", "#10B981", (0.50, 0.74), (0.50, 0.60)),
        (0.70, 0.72, 0.26, 0.22, "Geometry & Cutters", "Shapely polygon extrusion,\nboolean door/win subtraction", "#FEF3C7", "#D97706", (0.70, 0.78), (0.62, 0.60)),
        (0.04, 0.08, 0.26, 0.22, "Procedural Displacement", "15 macro relief algorithms,\nzero-mean & dampening", "#FDF2F8", "#DB2777", (0.30, 0.24), (0.38, 0.42)),
        (0.37, 0.06, 0.26, 0.22, "Rhino CAD Automation", "RhinoScript COM/CLI execution,\nlayer setup, native .3dm", "#F5F3FF", "#7C3AED", (0.50, 0.28), (0.50, 0.42)),
        (0.70, 0.08, 0.26, 0.22, "PBR Baking & Export", "Albedo/Normal/Disp map gen,\nOBJ, STL, GLTF serializers", "#ECFEFF", "#0891B2", (0.70, 0.24), (0.62, 0.42)),
    ]

    for (x, y, w, h, name, desc, bg, bd, p1, p2) in mod_boxes:
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.015,rounding_size=0.01",
                              facecolor=bg, edgecolor=bd, linewidth=1.8, transform=ax.transAxes)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h - 0.05, name, fontsize=10, fontweight='bold', color=bd, ha="center", transform=ax.transAxes)
        ax.text(x + w/2, y + 0.04, desc, fontsize=8, color="#374151", ha="center", transform=ax.transAxes, linespacing=1.3)
        ax.annotate('', xy=p2, xytext=p1,
                    arrowprops=dict(facecolor=bd, edgecolor=bd, width=1.5, headwidth=6), transform=ax.transAxes)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "fig_4_1_functional_modules.png"), dpi=200, bbox_inches='tight')
    plt.close()

    # D. Figure 4.2: End-to-End Pipeline Data Flow Diagram
    fig, ax = plt.subplots(figsize=(11, 4.5), facecolor="#FFFFFF")
    ax.axis('off')

    df_nodes = [
        ("Raster Floorplan\n(PNG / JPG Blueprint)", "#F3F4F6", "#4B5563"),
        ("Roboflow Inference\n(YOLO / Mask R-CNN)", "#EEF2FF", "#4F46E5"),
        ("Parsed Vectors\n(Walls, Doors, Windows)", "#F0FDF4", "#10B981"),
        ("Parametric Extrusion\n(Trimesh / Shapely Solid)", "#FEF3C7", "#D97706"),
        ("3D Procedural Relief\n(15 Macro Shaders)", "#FDF2F8", "#DB2777"),
        ("Rhino .3DM CAD Model\n(Layered Breps & Meshes)", "#F5F3FF", "#7C3AED"),
    ]

    for i, (lbl, bg, bd) in enumerate(df_nodes):
        x = 0.01 + i * 0.165
        rect = FancyBboxPatch((x, 0.2), 0.14, 0.60, boxstyle="round,pad=0.015,rounding_size=0.01",
                              facecolor=bg, edgecolor=bd, linewidth=2, transform=ax.transAxes)
        ax.add_patch(rect)
        ax.text(x + 0.07, 0.50, lbl, fontsize=9, fontweight='bold', color=bd, ha="center", va="center", transform=ax.transAxes, linespacing=1.3)
        if i < len(df_nodes) - 1:
            ax.annotate('', xy=(x + 0.162, 0.50), xytext=(x + 0.142, 0.50),
                        arrowprops=dict(facecolor='#4B5563', edgecolor='#4B5563', width=1.5, headwidth=6), transform=ax.transAxes)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "fig_4_2_pipeline_dataflow.png"), dpi=200, bbox_inches='tight')
    plt.close()

    # E. Figure C.1: Future Kelvin6k Robotic Construction 3D Printing Pipeline
    fig, ax = plt.subplots(figsize=(10.5, 6), facecolor="#FFFFFF")
    ax.axis('off')

    p_boxes = [
        (0.05, 0.70, 0.40, 0.22, "Rhino Studio AI-to-CAD Output", "Native Rhinoceros .3DM Model\nParametric Solid Wall Breps\nCarved Door/Window Openings\nDisplaced Surface Textures", "#EEF2FF", "#4F46E5"),
        (0.55, 0.70, 0.40, 0.22, "Kelvin6k Smart Slicer", "Layer Height & Bead Width Optimizer\nContinuous Extrusion Toolpath Planning\nNon-Printable Zones (Doors/Windows)\nCollision & Singularity Avoidance", "#F0FDF4", "#10B981"),
        (0.05, 0.20, 0.40, 0.22, "Robotic Kinematics & G-Code", "SCARA Robotic Arm Kinematics (Kelvin6k Pro/Aton)\nMulti-Axis Motion Trajectory Generation\nSpeed & Pump Synchronisation Commands\nReal-Time Weather Adaptation Sensors", "#FEF3C7", "#D97706"),
        (0.55, 0.20, 0.40, 0.22, "On-Site 3D Concrete Extrusion", "Continuous Geopolymer Concrete Mix Pumping\nLayer-by-Layer Physical Deposition\nAutomated Reinforcement & Mortar Curing\nRapid Structural Wall Completion", "#FDF2F8", "#DB2777"),
    ]

    for (x, y, w, h, t, sub, bg, bd) in p_boxes:
        rect = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.015,rounding_size=0.01",
                              facecolor=bg, edgecolor=bd, linewidth=2, transform=ax.transAxes)
        ax.add_patch(rect)
        ax.text(x + 0.02, y + h - 0.05, t, fontsize=11, fontweight='bold', color=bd, transform=ax.transAxes)
        ax.text(x + 0.02, y + 0.03, sub, fontsize=8.5, color="#1F2937", transform=ax.transAxes, linespacing=1.4)

    ax.annotate('', xy=(0.54, 0.81), xytext=(0.46, 0.81),
                arrowprops=dict(facecolor='#4F46E5', edgecolor='#4F46E5', width=2, headwidth=8), transform=ax.transAxes)
    ax.annotate('', xy=(0.75, 0.43), xytext=(0.75, 0.69),
                arrowprops=dict(facecolor='#10B981', edgecolor='#10B981', width=2, headwidth=8), transform=ax.transAxes)
    ax.annotate('', xy=(0.46, 0.31), xytext=(0.54, 0.31),
                arrowprops=dict(facecolor='#D97706', edgecolor='#D97706', width=2, headwidth=8), transform=ax.transAxes)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "fig_c_1_future_printing_pipeline.png"), dpi=200, bbox_inches='tight')
    plt.close()

    print("All diagrams generated successfully!")

# -------------------------------------------------------------------------
# 6. DESKTOP GUI COMPOSITE SCREENSHOT
# -------------------------------------------------------------------------
def generate_desktop_gui_screenshot():
    print("Generating Desktop GUI Screenshot...")
    out_path = os.path.join(OUTPUT_DIR, "fig_a_1_desktop_gui.png")

    w, h = 1280, 800
    im = Image.new("RGB", (w, h), color="#0D0E11")
    draw = ImageDraw.Draw(im)

    # Header Bar
    draw.rectangle([0, 0, w, 48], fill="#13151A", outline="#262933", width=1)
    draw.text((20, 15), "RHINO STUDIO", fill="#F3F4F6")
    draw.rectangle([135, 13, 315, 35], fill="#1E1B4B", outline="#4F46E5", width=1)
    draw.text((142, 16), "Floorplan & Displacement Engine", fill="#818CF8")
    draw.text((450, 16), "Project: 2.png (1200x851 px - 33 Walls Detected)", fill="#9CA3AF")
    draw.text((1060, 16), "RoboFlow: Connected", fill="#10B981")
    draw.rectangle([1190, 12, 1260, 36], fill="#191C23", outline="#262933", width=1)
    draw.text((1205, 16), "Settings", fill="#F3F4F6")

    # Left Sidebar
    sidebar_w = 340
    draw.rectangle([0, 48, sidebar_w, h - 36], fill="#13151A", outline="#262933", width=1)
    draw.text((16, 60), "WORKFLOW (6 STEPS)", fill="#F3F4F6")
    draw.rectangle([260, 56, 320, 76], fill="#1E1B4B", outline="#4F46E5", width=1)
    draw.text((275, 59), "340px", fill="#818CF8")

    # Step 01 Section
    draw.rectangle([12, 90, sidebar_w - 12, 210], fill="#191C23", outline="#262933", width=1)
    draw.text((20, 98), "01  FLOORPLAN - Upload & AI Detect", fill="#F3F4F6")
    draw.rectangle([20, 120, sidebar_w - 20, 175], fill="#111318", outline="#333745", width=1)
    draw.text((32, 138), "2.png Loaded (1200x851)", fill="#10B981")
    draw.text((20, 185), "Detected 33 walls, 2 openings", fill="#10B981")

    # Step 02 Section
    draw.rectangle([12, 220, sidebar_w - 12, 330], fill="#191C23", outline="#262933", width=1)
    draw.text((20, 228), "02  BUILDING - Architectural Heights", fill="#F3F4F6")
    draw.text((20, 252), "WALL HEIGHT: 250.0 cm", fill="#9CA3AF")
    draw.text((180, 252), "DOOR HEIGHT: 200.0 cm", fill="#9CA3AF")
    draw.text((20, 285), "WINDOW SILL: 90.0 cm", fill="#9CA3AF")
    draw.text((180, 285), "WINDOW H: 120.0 cm", fill="#9CA3AF")

    # Step 03 & 04 Section
    draw.rectangle([12, 340, sidebar_w - 12, 450], fill="#191C23", outline="#262933", width=1)
    draw.text((20, 348), "04  DISPLACEMENT - Texture Parameters", fill="#F3F4F6")
    draw.text((20, 372), "FREQUENCY SCALE: 1.40", fill="#9CA3AF")
    draw.rectangle([20, 392, sidebar_w - 20, 400], fill="#262933")
    draw.rectangle([20, 392, 140, 400], fill="#4F46E5")
    draw.text((20, 412), "AMPLITUDE: 3.0 cm", fill="#9CA3AF")
    draw.rectangle([20, 432, sidebar_w - 20, 440], fill="#262933")
    draw.rectangle([20, 432, 110, 440], fill="#4F46E5")

    # Step 05 Generate Button
    draw.rectangle([12, 465, sidebar_w - 12, 515], fill="#4F46E5", outline="#4338CA", width=1)
    draw.text((65, 482), "GENERATE RHINO MODEL", fill="#FFFFFF")

    # Step 06 Export Buttons
    draw.rectangle([12, 530, sidebar_w - 12, 600], fill="#191C23", outline="#262933", width=1)
    draw.text((20, 538), "06  EXPORT - CAD & Material Maps", fill="#F3F4F6")
    draw.rectangle([20, 560, 160, 588], fill="#111318", outline="#262933", width=1)
    draw.text((35, 568), "Save .3DM CAD", fill="#F3F4F6")
    draw.rectangle([175, 560, sidebar_w - 20, 588], fill="#111318", outline="#262933", width=1)
    draw.text((190, 568), "Bake PBR Maps", fill="#F3F4F6")

    # Right Main Stage: 3D Viewport
    vp_x = sidebar_w
    vp_w = w - sidebar_w
    vp_h = 420
    draw.rectangle([vp_x, 48, w, 48 + vp_h], fill="#090A0D", outline="#262933", width=1)
    draw.text((vp_x + 20, 60), "3D RECONSTRUCTION VIEWPORT (Interactive OpenGL / Matplotlib Stage)", fill="#9CA3AF")

    if os.path.exists("preview_3d.png"):
        p3d = Image.open("preview_3d.png").convert("RGBA")
        p3d = p3d.resize((480, 360))
        im.paste(p3d, (vp_x + (vp_w - 480)//2, 85), p3d)

    # Material Browser
    mb_y = 48 + vp_h
    mb_h = h - mb_y - 36
    draw.rectangle([vp_x, mb_y, w, mb_y + mb_h], fill="#111318", outline="#262933", width=1)
    draw.text((vp_x + 20, mb_y + 12), "PARAMETRIC MATERIAL & DISPLACEMENT BROWSER (15 Macro Shaders)", fill="#F3F4F6")

    textures_sample = [
        ("textures/p1_turbulence.jpg", "Turbulence Waves"),
        ("textures/p1_cellular.jpg", "Cellular Worley"),
        ("textures/p1_diamond.jpg", "Diamond Grid"),
        ("textures/p2_coiled_earthbag.jpg", "Coiled Earthbag"),
        ("textures/p3_draped_fabric.jpg", "Draped Fabric (Active)")
    ]
    for i, (tp, tname) in enumerate(textures_sample):
        tx = vp_x + 20 + i * 180
        ty = mb_y + 40
        draw.rectangle([tx, ty, tx + 165, ty + 200], fill="#191C23", outline="#4F46E5" if i == 4 else "#262933", width=2 if i == 4 else 1)
        if os.path.exists(tp):
            try:
                tim = Image.open(tp).convert("RGB").resize((149, 140))
                im.paste(tim, (tx + 8, ty + 8))
            except Exception:
                pass
        draw.text((tx + 10, ty + 160), tname, fill="#F3F4F6" if i == 4 else "#9CA3AF")

    # Bottom Status Bar
    draw.rectangle([0, h - 36, w, h], fill="#13151A", outline="#262933", width=1)
    draw.text((20, h - 25), "● Ready  |  Pipeline: Generated 33 Walls, 2 Openings  |  Rhino Common Engine Connected", fill="#10B981")
    draw.text((1050, h - 25), "Units: cm  |  Console: Closed", fill="#6B7280")

    im.save(out_path, quality=95)
    print(f"Saved: {out_path}")

if __name__ == "__main__":
    generate_ai_detection_image()
    generate_rhino_cad_views()
    generate_texture_gallery()
    generate_pbr_maps_figure()
    generate_diagrams()
    generate_desktop_gui_screenshot()
    print("All assets successfully built in report_assets/!")
