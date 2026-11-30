# Rhino Studio — 2D Floorplan to 3D CAD & Texture Engine

Turn a flat **2D floorplan image** into a **3D architectural model** with custom **3D wall textures**, ready to preview, export as OBJ/STL, or open directly inside **McNeel Rhino 8**.

---

## 1. What Does This Project Do? (The Simple Explanation)

Imagine you have a picture of a house floorplan (a 2D drawing). Normally, turning that into a 3D building in CAD software takes hours of manual tracing.

**Rhino Studio** automates the whole thing in a few clicks:
1. **You upload a 2D floorplan image.**
2. **AI looks at the image** and automatically finds all the **walls, doors, and windows**.
3. **The app builds a 3D model** (with floors, ceilings, and carved-out door/window openings) and shows you a 3D preview.
4. **You pick a 3D wall texture** (from 15 architectural relief styles, like stone, turbulence, waves, etc.) and adjust wall/door/window heights.
5. **You export it** as an `.obj` / `.stl` file **or launch Rhino 8** to generate a fully layered, textured 3D CAD model.

---

## 2. How the Workflow Works

Here is what happens behind the scenes from start to finish:

```text
[2D Floorplan Image]
        │
        ▼
1. AI Detection (Roboflow Serverless API via inference_sdk)
   └─► Finds walls, doors, windows & saves coordinates to output.json
        │
        ▼
2. 3D Geometry Engine (core_engine.py + Trimesh + Shapely)
   └─► Extrudes walls, carves door/window openings, adds floor & ceiling
   └─► Renders 3D preview image (preview_3d.png) & exports OBJ / STL
        │
        ▼
3. Configuration (texture_config.json)
   └─► Saves your chosen texture, wall/door/window heights, & relief scale
        │
        ▼
4. Rhino 8 Automation (rhino_generator.py + apply_texture.py)
   └─► Opens Rhino 8, builds clean architectural layers,
       and applies 3D macro relief displacement to the walls
```

---

## 3. Tools & Technologies Used

| Category | Tool / Library | What It's Used For |
| :--- | :--- | :--- |
| **Language** | Python 3.10+ | Core application logic and scripting |
| **Desktop GUI** | `customtkinter`, `tkinter`, `Pillow` | Modern dark-mode desktop interface & image handling |
| **AI / Computer Vision** | `inference_sdk` (Roboflow API) | Detecting walls, doors, and windows from 2D floorplan images |
| **3D Geometry & Export** | `trimesh`, `shapely`, `numpy`, `scipy` | Building 3D meshes, boolean cutouts, and exporting `.obj` / `.stl` |
| **3D Preview Rendering** | `matplotlib` | Generating the 3D preview image (`preview_3d.png`) |
| **CAD & 3D Texturing** | **McNeel Rhino 8** (`rhinoscriptsyntax`, `Rhino.Geometry`) | Creating layered `.3dm` CAD models and applying 15 procedural 3D wall textures |
| **Environment Config** | `python-dotenv` | Loading the `ROBOFLOW_API_KEY` from `.env` |
| **Packaging** | `PyInstaller` (`rhino_studio.spec`) | Bundling the app into a standalone Windows `.exe` (`RhinoStudio.exe`) |

---

## 4. Requirements (What You Need Before Running)

1. **Windows OS** (required for Rhino 8 automation and the `.exe` build).
2. **Python 3.10+** (if running from source).
3. **Roboflow API Key** — required for AI floorplan detection.
4. **McNeel Rhino 8** *(Optional for preview/OBJ/STL export, Required for `.3dm` generation & 3D wall texturing)* — expected at `C:\Program Files\Rhino 8\System\Rhino.exe`.

---

## 5. How to Run the Project

### Option A: Run from Source (Recommended for Development)

1. **Open PowerShell** in the project folder (`D:\rhino_model`).
2. **Activate the virtual environment** (already included in `venv/`):
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
3. **Set up your API key**:
   - Copy `.env.example` to `.env` (if `.env` doesn't already exist).
   - Open `.env` and add your Roboflow API key:
     ```env
     ROBOFLOW_API_KEY=your_roboflow_api_key_here
     ```
4. **Run the application**:
   ```powershell
   python app.py
   ```

### Option B: Run the Standalone Executable

If the project has already been built with PyInstaller, you can launch the app directly without Python:
- Run `dist\RhinoStudio\RhinoStudio.exe`

*(To rebuild the `.exe` yourself, run: `.\venv\Scripts\pyinstaller.exe rhino_studio.spec`)*

---

## 6. How to Use the App (Quick Walkthrough)

1. **Load a Floorplan**: Click to select a 2D floorplan image (sample images are in `floor images/` and `Test_images/`).
2. **Run AI Detection**: Click the detection button to send the image to Roboflow. It will save the detected walls, doors, and windows to `output.json`.
3. **Adjust Settings**: Set your desired **Wall Height**, **Door Height**, **Window Sill/Height**, and pick one of the **15 Wall Textures**.
4. **Preview or Export**:
   - Generate a **3D Preview** (`preview_3d.png`) right inside the app.
   - Click **Export OBJ/STL** to save a 3D mesh for Blender, 3D printing, or other tools.
   - Click **Generate in Rhino** to automatically launch Rhino 8, build the 3D model, and apply the selected 3D wall relief texture.

---

## 7. Project File Structure

```text
D:\rhino_model\
├── app.py                  # Main desktop GUI application (CustomTkinter)
├── core_engine.py          # 3D mesh builder, preview renderer, OBJ/STL exporter
├── rhino_generator.py      # Script executed inside Rhino 8 to build 3D geometry
├── apply_texture.py        # Script executed inside Rhino 8 to apply 15 3D wall textures
├── rhino_studio.spec       # PyInstaller configuration for building RhinoStudio.exe
├── .env.example            # Template for your Roboflow API key
├── texture_config.json     # Stores active texture, heights, and relief settings
├── output.json             # AI-detected floorplan coordinates (walls, doors, windows)
├── preview_3d.png          # Latest generated 3D preview image
├── textures/               # Texture preview images
├── pbr_maps/               # Generated PBR material maps
├── floor images/           # Sample floorplan images
├── Test_images/            # Additional test floorplans
├── dist/RhinoStudio/       # Packaged standalone Windows executable
└── venv/                   # Python virtual environment
```
