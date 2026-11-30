# rhino_studio.spec
# PyInstaller build spec for Rhino Studio - Floorplan & Displacement Engine
# Build command:  .\venv\Scripts\pyinstaller.exe rhino_studio.spec

block_cipher = None

from PyInstaller.utils.hooks import collect_data_files, collect_all

ctk_datas, ctk_binaries, ctk_hiddenimports = collect_all("customtkinter")
trimesh_datas, trimesh_binaries, trimesh_hiddenimports = collect_all("trimesh")
shapely_datas, shapely_binaries, shapely_hiddenimports = collect_all("shapely")
scipy_datas, scipy_binaries, scipy_hiddenimports = collect_all("scipy")
inference_datas, inference_binaries, inference_hiddenimports = collect_all("inference_sdk")
supervision_datas, supervision_binaries, supervision_hiddenimports = collect_all("supervision")

extra_datas = [
    ("textures",             "textures"),
    ("pbr_maps",             "pbr_maps"),
    ("floor images",         "floor images"),
    ("rhino_generator.py",   "."),
    ("apply_texture.py",     "."),
    ("core_engine.py",       "."),
    (".env",                 "."),
]

a = Analysis(
    ["app.py"],
    pathex=["."],
    binaries=ctk_binaries + trimesh_binaries + shapely_binaries + scipy_binaries + inference_binaries + supervision_binaries,
    datas=ctk_datas + trimesh_datas + shapely_datas + scipy_datas + inference_datas + supervision_datas + extra_datas,
    hiddenimports=[
        "customtkinter",
        "tkinter",
        "PIL",
        "trimesh",
        "shapely",
        "scipy",
        "supervision",
        "inference_sdk",
        "requests",
        "urllib3",
        "certifi",
        "dotenv",
        "numpy",
        "matplotlib",
    ] + ctk_hiddenimports + trimesh_hiddenimports + shapely_hiddenimports + scipy_hiddenimports + inference_hiddenimports + supervision_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pandas", "IPython", "notebook", "pytest"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RhinoStudio",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="RhinoStudio",
)
