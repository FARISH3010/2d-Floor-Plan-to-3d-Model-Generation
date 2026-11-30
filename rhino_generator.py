# -*- coding: utf-8 -*-
import sys
import os
import json

# Ensure script directory is in sys.path so Rhino can find apply_texture module
try:
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
except Exception:
    SCRIPT_DIR = os.getcwd()

if SCRIPT_DIR and SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import rhinoscriptsyntax as rs

def resolve_file_path(filename):
    if os.path.isabs(filename) and os.path.exists(filename):
        return filename

    candidates = []
    if SCRIPT_DIR:
        candidates.append(os.path.join(SCRIPT_DIR, filename))
        candidates.append(os.path.join(os.path.dirname(SCRIPT_DIR), filename))
        candidates.append(os.path.join(os.path.dirname(os.path.dirname(SCRIPT_DIR)), filename))

    try:
        if getattr(sys, "executable", None):
            exe_dir = os.path.dirname(sys.executable)
            candidates.append(os.path.join(exe_dir, filename))
    except Exception:
        pass

    candidates.append(os.path.join(os.getcwd(), filename))
    candidates.append(os.path.abspath(filename))

    for p in candidates:
        if p and os.path.exists(p):
            return p
    return candidates[0] if candidates else os.path.abspath(filename)

# Default architectural heights (can be overridden by texture_config.json)
DEFAULT_WALL_HEIGHT = 250.0
DEFAULT_DOOR_HEIGHT = 200.0
DEFAULT_WINDOW_SILL_HEIGHT = 90.0
DEFAULT_WINDOW_HEIGHT = 120.0

TEXTURE_CONFIG_PATH = resolve_file_path("texture_config.json")

def load_json(filepath):
    with open(filepath, 'r') as file:
        return json.load(file)

def load_config():
    """Reads texture_config.json for dynamic user settings."""
    cfg = {}
    if os.path.exists(TEXTURE_CONFIG_PATH):
        try:
            with open(TEXTURE_CONFIG_PATH, "r") as f:
                cfg = json.load(f)
        except Exception as e:
            print("DEBUG: Could not read texture_config.json: {}".format(e))
            
    wall_h = float(cfg.get("wall_height", DEFAULT_WALL_HEIGHT))
    door_h = float(cfg.get("door_height", DEFAULT_DOOR_HEIGHT))
    win_sill = float(cfg.get("window_sill_height", DEFAULT_WINDOW_SILL_HEIGHT))
    win_h = float(cfg.get("window_height", DEFAULT_WINDOW_HEIGHT))
    selected_tex = cfg.get("selected_texture")
    wall_color = cfg.get("wall_color", [150, 150, 150])
    
    return wall_h, door_h, win_sill, win_h, selected_tex, wall_color, cfg

def generate_3d_geometry(data):
    """Creates walls and safely carves out doors and windows using dynamic parameters."""
    wall_h, door_h, win_sill, win_h, selected_texture, wall_color, cfg = load_config()
    
    predictions = data.get("predictions", [])
    print("DEBUG: Found {} objects in JSON file.".format(len(predictions)))
    print("DEBUG: Heights -> Wall: {}cm, Door: {}cm, WinSill: {}cm, WinHeight: {}cm, Color: {}".format(
        wall_h, door_h, win_sill, win_h, wall_color))
    
    rs.EnableRedraw(False) 
    surviving_walls = []
    
    try:
        wall_ids = []
        cutters_info = [] 
        
        # 1. Generate walls and sort data
        for p in predictions:
            cls = p.get("class")
            cx = p.get("x")
            cy = -p.get("y") # Invert Y-axis for standard architectural top-down view
            w = p.get("width")
            h = p.get("height")
            
            if cls == "wall":
                min_x = cx - (w / 2.0)
                max_x = cx + (w / 2.0)
                min_y = cy - (h / 2.0)
                max_y = cy + (h / 2.0)
                
                corners = [
                    (min_x, min_y, 0.0), (max_x, min_y, 0.0),
                    (max_x, max_y, 0.0), (min_x, max_y, 0.0),
                    (min_x, min_y, wall_h), (max_x, min_y, wall_h),
                    (max_x, max_y, wall_h), (min_x, max_y, wall_h)
                ]
                
                w_id = rs.AddBox(corners)
                if w_id: 
                    wall_ids.append(w_id)
                    
            elif cls in ["door", "window"]:
                cutters_info.append({"cls": cls, "cx": cx, "cy": cy, "w": w, "h": h})

        print("DEBUG: Built {} solid walls. Now carving {} openings...".format(len(wall_ids), len(cutters_info)))

        # 2. Process cutters with the Zero-Deletion Safeguard
        for c_info in cutters_info:
            cls = c_info["cls"]
            cx = c_info["cx"]
            cy = c_info["cy"]
            w = c_info["w"]
            h = c_info["h"]
            
            if cls == "door":
                z_bottom = -1.0 
                z_top = door_h + 1.0 
            else: 
                z_bottom = win_sill - 1.0
                z_top = win_sill + win_h + 1.0
                
            # Directional padding
            if w > h:
                pad_x = 0.1  
                pad_y = 10.0 
            else:
                pad_x = 10.0 
                pad_y = 0.1
                
            min_x = cx - (w / 2.0) - pad_x
            max_x = cx + (w / 2.0) + pad_x
            min_y = cy - (h / 2.0) - pad_y
            max_y = cy + (h / 2.0) + pad_y
            
            corners = [
                (min_x, min_y, z_bottom), (max_x, min_y, z_bottom),
                (max_x, max_y, z_bottom), (min_x, max_y, z_bottom),
                (min_x, min_y, z_top), (max_x, min_y, z_top),
                (max_x, max_y, z_top), (min_x, max_y, z_top)
            ]
            
            cutter_id = rs.AddBox(corners)
            if not cutter_id: 
                continue
            
            next_wall_ids = []
            
            for w_id in wall_ids:
                if not rs.IsObject(w_id): 
                    continue
                
                cutter_copy = rs.CopyObject(cutter_id)
                result_ids = rs.BooleanDifference([w_id], [cutter_copy], delete_input=False)
                
                if not result_ids:
                    next_wall_ids.append(w_id)
                else:
                    next_wall_ids.extend(result_ids)
                    rs.DeleteObject(w_id)
                    
                if rs.IsObject(cutter_copy):
                    rs.DeleteObject(cutter_copy)
                    
            wall_ids = next_wall_ids
            
            if rs.IsObject(cutter_id):
                rs.DeleteObject(cutter_id)
                
        # Setup architectural layers
        if not rs.IsLayer("Floorplan"):
            rs.AddLayer("Floorplan", color=(180, 180, 180))
        if not rs.IsLayer("Floorplan::Base_Solid_Walls"):
            rs.AddLayer("Floorplan::Base_Solid_Walls", color=(120, 120, 120))
            
        for idx, w_id in enumerate(wall_ids):
            if rs.IsObject(w_id):
                rs.ObjectLayer(w_id, "Floorplan::Base_Solid_Walls")
                rs.ObjectName(w_id, "Wall_Solid_{:02d}".format(idx + 1))
                rs.ObjectColor(w_id, tuple(wall_color))
                try:
                    rs.UnlockObject(w_id)
                    rs.ShowObject(w_id)
                    mat_idx = rs.ObjectMaterialIndex(w_id)
                    if mat_idx < 0:
                        mat_idx = rs.AddMaterialToObject(w_id)
                    if mat_idx >= 0:
                        rs.MaterialColor(mat_idx, tuple(wall_color))
                except Exception:
                    pass
                surviving_walls.append(w_id)
                
        print("DEBUG: Done! {} wall fragments survived the carving process.".format(len(surviving_walls)))
        rs.UnselectAllObjects()
        rs.SelectObjects(surviving_walls)
                
    except Exception as e:
        print("CRITICAL ERROR during generation: {}".format(e))
        
    finally:
        rs.EnableRedraw(True)

    # 3. AUTOMATIC TEXTURE APPLICATION
    if surviving_walls and os.path.exists(TEXTURE_CONFIG_PATH):
        try:
            with open(TEXTURE_CONFIG_PATH, "r") as f:
                cfg = json.load(f)
                selected_texture = cfg.get("selected_texture")
            
            if selected_texture:
                print("DEBUG: Automatically applying texture '%s' to generated 3D walls..." % selected_texture)
                import apply_texture
                apply_texture.apply_selected_texture_to_objects(selected_texture, surviving_walls)
        except Exception as tex_err:
            print("ERROR applying automated texture: %s" % tex_err)

def run_generator():
    filepath = resolve_file_path("output.json")
    print("DEBUG: Resolved output.json path -> {}".format(filepath))

    if os.path.exists(filepath):
        json_data = load_json(filepath)
        generate_3d_geometry(json_data)
        try:
            rs.ZoomExtents()
        except Exception as ze_err:
            print("DEBUG: ZoomExtents error: {}".format(ze_err))
    else:
        print("Error: output.json not found at candidate paths.")

# Execute runner unconditionally so Rhino runs it regardless of __name__ value
run_generator()