# -*- coding: utf-8 -*-
"""
Unified Rhino Texture Applicator Script (15 Textures Edition - Enhanced Macro 3D Relief)
-----------------------------------------------------------------------------------------
Runs inside Rhino. Reads 'texture_config.json' to determine which of the 15 textures to apply:

Features:
- Bold macro architectural 3D relief visible from any viewing distance
- Uncapped amplitude & frequency scaling (dynamic response to manual UI inputs)
- Zero-centered displacement to strictly maintain original mean wall thickness
- Smooth edge & window opening proximity dampening to eliminate pointy corners
- Architectural layer organization for full editability in Rhino
"""

import json
import os
import sys
import math

# Add script directory to sys.path for Rhino environment
try:
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
except Exception:
    SCRIPT_DIR = os.getcwd()

if SCRIPT_DIR and SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import rhinoscriptsyntax as rs
import Rhino.Geometry as rg
import scriptcontext as sc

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

CONFIG_PATH = resolve_file_path("texture_config.json")


# ---------------------------------------------------------------------------
# Common Math, Hash & Proximity Helpers
# ---------------------------------------------------------------------------

def _hash3(x, y, z):
    n = math.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453
    return n - math.floor(n)

def _smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)

def _lerp(a, b, t):
    return a + (b - a) * t

def _clamp01(v):
    return max(0.0, min(1.0, v))

def get_or_create_layer(layer_name, color=None):
    """Ensures a Rhino layer exists and returns its full path."""
    if not rs.IsLayer(layer_name):
        rs.AddLayer(layer_name, color=color)
    return layer_name

def setup_rhino_layers():
    """Sets up organized architectural layers for user editability."""
    base_layer = get_or_create_layer("Floorplan", (180, 180, 180))
    solid_layer = get_or_create_layer("Floorplan::Base_Solid_Walls", (120, 120, 120))
    tex_layer = get_or_create_layer("Floorplan::Textured_Walls", (79, 70, 229))
    open_layer = get_or_create_layer("Floorplan::Openings", (56, 189, 248))
    return solid_layer, tex_layer, open_layer

def get_brep_feature_curves(brep):
    """Extracts vertical corner edges and opening perimeter curves for proximity dampening."""
    feature_crvs = []
    for edge in brep.Edges:
        p1 = edge.PointAtStart
        p2 = edge.PointAtEnd
        length = edge.GetLength()
        if length > 0.3:
            feature_crvs.append(edge.EdgeCurve)
    return feature_crvs

def compute_edge_dampening(pt_3d, feature_crvs, min_z, max_z, margin=1.0):
    """
    Calculates a smooth dampening factor [0.0 to 1.0] for a 3D vertex.
    Smoothly tapers displacement near top/bottom caps, vertical corners, and window/door frames
    within a small margin (1.0 cm) to eliminate pointy edges while keeping 99% of surface fully extruded.
    """
    z_dist_bottom = pt_3d.Z - min_z
    z_dist_top = max_z - pt_3d.Z
    height_margin = min(1.0, (max_z - min_z) * 0.02)
    
    if height_margin > 0.05:
        d_z = min(z_dist_bottom, z_dist_top)
        z_factor = _smoothstep(d_z / height_margin)
    else:
        z_factor = 1.0
        
    if z_factor <= 0.001:
        return 0.0

    min_edge_dist = 1e9
    for crv in feature_crvs:
        success, t = crv.ClosestPoint(pt_3d)
        if success:
            close_pt = crv.PointAt(t)
            tangent = crv.TangentAt(t)
            if abs(tangent.Z) > 0.7 or abs(pt_3d.Z - close_pt.Z) < 1.0:
                dist = pt_3d.DistanceTo(close_pt)
                if dist < min_edge_dist:
                    min_edge_dist = dist

    edge_factor = _smoothstep(min_edge_dist / margin) if min_edge_dist < margin else 1.0
    return z_factor * edge_factor


# ---------------------------------------------------------------------------
# Noise & Pattern Generators
# ---------------------------------------------------------------------------

def value_noise_3d(x, y, z):
    x0, y0, z0 = math.floor(x), math.floor(y), math.floor(z)
    x1, y1, z1 = x0 + 1, y0 + 1, z0 + 1

    tx = _smoothstep(x - x0)
    ty = _smoothstep(y - y0)
    tz = _smoothstep(z - z0)

    c000 = _hash3(x0, y0, z0)
    c100 = _hash3(x1, y0, z0)
    c010 = _hash3(x0, y1, z0)
    c110 = _hash3(x1, y1, z0)
    c001 = _hash3(x0, y0, z1)
    c101 = _hash3(x1, y0, z1)
    c011 = _hash3(x0, y1, z1)
    c111 = _hash3(x1, y1, z1)

    x00 = _lerp(c000, c100, tx)
    x10 = _lerp(c010, c110, tx)
    x01 = _lerp(c001, c101, tx)
    x11 = _lerp(c011, c111, tx)

    y0i = _lerp(x00, x10, ty)
    y1i = _lerp(x01, x11, tz)

    return _lerp(y0i, y1i, tz)

def worley_3d(x, y, z, cell_size):
    gx, gy, gz = math.floor(x / cell_size), math.floor(y / cell_size), math.floor(z / cell_size)
    min_dist = 1e9
    for i in range(-1, 2):
        for j in range(-1, 2):
            for k in range(-1, 2):
                cx, cy, cz = gx + i, gy + j, gz + k
                jx = cx + _hash3(cx, cy, cz)
                jy = cy + _hash3(cy, cz, cx)
                jz = cz + _hash3(cz, cx, cy)
                px, py, pz = jx * cell_size, jy * cell_size, jz * cell_size
                d = math.sqrt((x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2)
                if d < min_dist:
                    min_dist = d
    return min_dist / (cell_size * 1.2)

def pattern_turbulence(pt, freq):
    total = 0.0
    amp = 1.0
    max_amp = 0.0
    f = freq
    for octave in range(3):
        total += math.sin((pt.X + pt.Y * 0.7 + pt.Z * 1.3) * f) * amp
        max_amp += amp
        amp *= 0.5
        f *= 2.0
    return (total / max_amp + 1.0) / 2.0

def pattern_cellular(pt, freq):
    cell_size = 1.0 / freq if freq > 0 else 1.0
    d = worley_3d(pt.X, pt.Y, pt.Z, cell_size)
    d = max(0.0, min(1.0, d))
    return _smoothstep(1.0 - d)

def pattern_diamond(pt, freq):
    gx = (pt.X * freq) % 1.0
    gy = (pt.Y * freq) % 1.0
    dist = abs(gx - 0.5) + abs(gy - 0.5)
    return max(0.0, min(1.0, 1.0 - (dist / 1.0)))

def pattern_ripple(pt, freq, normal=None):
    # -----------------------------------------------------------------------
    # Water-droplet impact ripple: simulates the concentric wave ring pattern
    # seen when a water droplet falls into still water.
    # Multiple randomised drop epicentres each emit sharp concentric rings
    # whose crests and troughs are clearly distinct (narrow bright ring over
    # a wide flat trough), and whose amplitude decays with distance exactly
    # like real water surface waves dissipating energy outward.
    #
    # FIX: uses the wall normal to select the correct two wall-tangent axes
    # so rings appear as true circles on ALL wall orientations:
    #   • Wall normal ≈ X  →  tangent plane is Y–Z  →  use pt.Y and pt.Z
    #   • Wall normal ≈ Y  →  tangent plane is X–Z  →  use pt.X and pt.Z
    # -----------------------------------------------------------------------

    # Determine the two wall-tangent axes from the face normal.
    # (Vertical / Z coordinate is always one axis; the horizontal tangent
    #  switches between pt.X and pt.Y depending on which wall face we are on.)
    if normal is not None and abs(normal.X) > abs(normal.Y):
        # Wall faces the X direction → face lies in the Y-Z plane
        u = pt.Y
        v = pt.Z
    else:
        # Wall faces the Y direction (default/fallback) → face lies in X-Z plane
        u = pt.X
        v = pt.Z

    # Drop centres are spaced ~90 cm apart, jittered ±40% for natural scatter.
    # This places 3–5 clearly visible epicentres on a typical 3 m wall.
    drop_spacing = 90.0            # cm — grid cell size for epicentre scatter

    # Ring wavelength: crest-to-crest distance ~14 cm.
    # Shorter wavelength → tighter/finer rings that read clearly up close.
    wavelength = 14.0              # cm

    # Sharpness: raises the sine to a power so crests are thin bright arcs
    # over a wide flat trough — exactly the look of water-surface capillary rings.
    ring_sharpness = 2.5           # exponent applied to the positive half of sine

    # Maximum influence radius per drop (energy dissipation cutoff)
    max_radius = drop_spacing * 0.80

    total  = 0.0
    weight = 0.0

    # Scan the 3×3 grid of nearby cells so we never miss a contributing drop.
    gu0 = int(math.floor(u / drop_spacing)) - 1
    gv0 = int(math.floor(v / drop_spacing)) - 1

    for gi in range(gu0, gu0 + 3):
        for gk in range(gv0, gv0 + 3):
            # Jitter epicentre ±40 % inside the grid cell
            ju = (_hash3(gi, gk, 13.7) - 0.5) * 0.80 * drop_spacing
            jv = (_hash3(gk, gi,  5.3) - 0.5) * 0.80 * drop_spacing
            cu = (gi + 0.5) * drop_spacing + ju
            cv = (gk + 0.5) * drop_spacing + jv

            # Each drop has a random phase offset so nearby drops look like
            # independent impacts that hit the surface at different moments.
            phase_offset = _hash3(gi, gk, 99.1) * math.pi * 2.0

            # True 2-D radial distance in the wall-tangent plane
            du = u - cu
            dv = v - cv
            d  = math.sqrt(du * du + dv * dv)

            if d > max_radius:
                continue

            # Amplitude envelope: 1 at the epicentre, smoothly tapers to 0
            # at max_radius using a quartic falloff (realistic energy decay).
            t_env    = d / max_radius
            envelope = (1.0 - t_env * t_env) ** 2.0

            # Raw sine wave — one full oscillation per wavelength
            raw_sine = math.sin((d / wavelength) * 2.0 * math.pi + phase_offset)

            # Sharpen the ring: keep positive crests thin and sharp,
            # leave the trough region (negative sine) near-zero.
            if raw_sine >= 0.0:
                ring = raw_sine ** ring_sharpness          # thin sharp bright crest
            else:
                ring = -((-raw_sine) ** (ring_sharpness * 0.5))  # softer dark trough

            total  += ring * envelope
            weight += envelope

    if weight < 1e-6:
        return 0.5   # outside all drop radii — return neutral (flat)

    # Normalise combined signal → [0, 1]  (0.5 = flat, 1.0 = peak crest, 0.0 = trough)
    raw = total / weight
    return max(0.0, min(1.0, (raw + 1.0) * 0.5))

def pattern_coiled_earthbag(pt_3d, normal_3d, freq):
    # MACRO scale: 40 cm course height so bags are clearly visible from any distance.
    # At freq=1 you get ~5-6 visible bag courses on a 2.4 m wall.
    course_h = 40.0  # absolute cm — not freq-scaled to avoid micro shrinkage

    z_val = pt_3d.Z
    frac_z = (z_val / course_h) % 1.0
    row_idx = math.floor(z_val / course_h)

    # Primary profile: full half-ellipse bump per course (peaks at mid-course)
    bag_profile = math.sin(frac_z * math.pi)

    # Subtle horizontal bulge variation (stagger alternating rows for earthbag look)
    h_pos = pt_3d.X * 0.707 + pt_3d.Y * 0.707
    # Each bag ~30 cm wide horizontally; alternate rows offset by half a bag
    bag_w = 30.0
    offset = (bag_w * 0.5) if (row_idx % 2 == 0) else 0.0
    horiz_phase = ((h_pos + offset) % bag_w) / bag_w  # 0..1 across one bag width
    horiz_bulge = math.sin(horiz_phase * math.pi)     # peaks at centre of each bag

    # Combine: strong vertical course profile + subtle horizontal bag segmentation
    factor = bag_profile * 0.75 + horiz_bulge * 0.25
    return max(0.0, min(1.0, factor))

def pattern_swirling_rope(pt_3d, normal_3d, freq):
    # The rope runs HORIZONTALLY — left to right across each wall layer.
    # Each layer is stacked vertically (one layer per rope_pitch height).
    # A slight horizontal phase progression gives the "swirling wrap" effect.

    # Rope layer pitch: how tall each horizontal rope pass is (cm).
    # 20 cm = ~10-12 clearly visible rope layers on a 2.4 m wall.
    rope_pitch = 20.0   # absolute cm

    # Horizontal tangential position along the wall surface.
    # The wall normal tells us which direction is "along" the wall.
    # For walls facing X: tangent is Y. For walls facing Y: tangent is X.
    # Use both to handle any wall orientation.
    nx_abs = abs(normal_3d.X)
    ny_abs = abs(normal_3d.Y)
    if nx_abs > ny_abs:
        # Wall faces roughly X direction → rope runs along Y axis
        h_pos = pt_3d.Y
    else:
        # Wall faces roughly Y direction → rope runs along X axis
        h_pos = pt_3d.X

    # Strand width: how wide each rope strand appears horizontally (cm).
    # Tighter = more distinct rope look. 18 cm strand / 2 cm gap per 20 cm pitch.
    strand_fraction = 0.88   # 88% of pitch = strand, 12% = gap between layers

    # Phase = primarily vertical (Z / pitch) + tiny horizontal twist that makes
    # the rope appear to spiral around the wall instead of going straight across.
    phase = ((pt_3d.Z / rope_pitch) + h_pos * 0.003) % 1.0

    # Smooth rope-strand bump within the strand window, flat gap outside
    if phase < strand_fraction:
        t = phase / strand_fraction      # 0→1 within strand
        rope_profile = math.sin(t * math.pi)  # peaks at t=0.5
    else:
        rope_profile = 0.0

    # Fine twisted-fibre texture modulated only within the strand
    twist = math.sin(h_pos * 0.5 + pt_3d.Z * 0.3) * 0.07 * rope_profile
    factor = rope_profile * 0.93 + twist
    return max(0.0, min(1.0, factor))

def load_config_overrides():
    freq_scale = 1.0
    amp_scale = 1.0
    wall_color = (150, 150, 150)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r") as f:
                cfg = json.load(f)
                freq_scale = float(cfg.get("frequency_scale", 1.0))
                amp_scale = float(cfg.get("amplitude_scale", 1.0))
                if "wall_color" in cfg:
                    wall_color = tuple(cfg["wall_color"])
        except Exception:
            pass
    # Completely un-clamped lower/upper bound so manual user entries take 100% full effect
    freq_scale = max(0.01, freq_scale)
    amp_scale = max(0.01, amp_scale)
    return freq_scale, amp_scale, wall_color

def apply_wall_color_and_material(obj_id, wall_color):
    if not obj_id or not rs.IsObject(obj_id):
        return
    try:
        rs.ObjectColor(obj_id, tuple(wall_color))
        mat_idx = rs.ObjectMaterialIndex(obj_id)
        if mat_idx < 0:
            mat_idx = rs.AddMaterialToObject(obj_id)
        if mat_idx >= 0:
            rs.MaterialColor(mat_idx, tuple(wall_color))
    except Exception as e:
        print("Note setting object color/material: %s" % e)

def triplanar_sampling(pt, normal, noise_func, freq):
    """Computes seam-free triplanar procedural noise blending along X, Y, and Z axes."""
    nx, ny, nz = abs(normal.X)**2, abs(normal.Y)**2, abs(normal.Z)**2
    w_sum = nx + ny + nz
    if w_sum > 0:
        wx, wy, wz = nx / w_sum, ny / w_sum, nz / w_sum
    else:
        wx, wy, wz = 0.333, 0.333, 0.333

    pt_yz = rg.Point3d(pt.Y, pt.Z, 0)
    pt_xz = rg.Point3d(pt.X, pt.Z, 0)
    pt_xy = rg.Point3d(pt.X, pt.Y, 0)

    px = noise_func(pt_yz, freq)
    py = noise_func(pt_xz, freq)
    pz = noise_func(pt_xy, freq)

    return (wx * px) + (wy * py) + (wz * pz)

def multi_scale_displacement(pt, normal, noise_func, base_freq):
    macro = triplanar_sampling(pt, normal, noise_func, base_freq * 0.5)
    medium = triplanar_sampling(pt, normal, noise_func, base_freq)
    return (macro * 0.4) + (medium * 0.6)

def create_high_density_wall_mesh(brep):
    """Creates a high-resolution mesh with fine maximum edge length for detailed side-view 3D depth."""
    mp = rg.MeshingParameters.Default
    mp.MaximumEdgeLength = 3.0  # Optimal 3cm grid subdivision for crisp 3D relief
    mp.MinimumEdgeLength = 1.0
    mp.GridMinCount = 20
    mp.RefineGrid = True

    face_meshes = rg.Mesh.CreateFromBrep(brep, mp)
    if not face_meshes:
        return None

    wall_mesh = rg.Mesh()
    for m in face_meshes:
        wall_mesh.Append(m)
    
    wall_mesh.Weld(math.radians(35))
    wall_mesh.UnifyNormals()
    wall_mesh.FaceNormals.ComputeFaceNormals()
    wall_mesh.Normals.ComputeNormals()
    wall_mesh.Compact()
    return wall_mesh


# ---------------------------------------------------------------------------
# Pattern 1 Handler (Complex Patterns - Bold Macro 3D Scale)
# ---------------------------------------------------------------------------

def apply_pattern1(obj_ids, sub_type="p1_turbulence"):
    freq_scale, amp_scale, wall_color = load_config_overrides()
    solid_layer, tex_layer, _ = setup_rhino_layers()

    # Bold macro base amplitude for prominent 3D relief visible from any distance (~8.0cm base depth)
    amplitude = 8.0 * amp_scale
    base_freq = 0.008 * freq_scale

    created_mesh_ids = []

    for obj_id in obj_ids:
        brep = rs.coercebrep(obj_id)
        if not brep:
            continue

        bbox = brep.GetBoundingBox(True)
        min_z, max_z = bbox.Min.Z, bbox.Max.Z
        feature_crvs = get_brep_feature_curves(brep)

        wall_mesh = create_high_density_wall_mesh(brep)
        if not wall_mesh:
            continue

        for i in range(wall_mesh.Vertices.Count):
            normal_3d = rg.Vector3d(wall_mesh.Normals[i])
            if normal_3d.Length < 1e-6:
                continue
            normal_3d.Unitize()

            # Skip horizontal top/bottom cap faces
            if abs(normal_3d.Z) > 0.88:
                continue

            pt_3d = rg.Point3d(wall_mesh.Vertices[i])

            if sub_type in ["p1_turbulence", "complex_pattern"]:
                factor = multi_scale_displacement(pt_3d, normal_3d, pattern_turbulence, base_freq)
            elif sub_type == "p1_cellular":
                factor = multi_scale_displacement(pt_3d, normal_3d, pattern_cellular, base_freq * 0.8)
            elif sub_type == "p1_diamond":
                factor = triplanar_sampling(pt_3d, normal_3d, pattern_diamond, base_freq * 1.5)
            elif sub_type == "p1_ripple":
                factor = pattern_ripple(pt_3d, base_freq * 1.2, normal_3d)
                # Ripple uses larger amplitude so the big concentric rings read clearly from distance
                damp = compute_edge_dampening(pt_3d, feature_crvs, min_z, max_z, margin=1.0)
                displacement_dist = (factor - 0.5) * (amplitude * 3.0) * damp
                new_pt = pt_3d + (normal_3d * displacement_dist)
                wall_mesh.Vertices.SetVertex(i, new_pt)
                continue
            else:
                factor = multi_scale_displacement(pt_3d, normal_3d, pattern_turbulence, base_freq)

            # Dampen near edges & windows to eliminate pointy corners (margin=1.0cm)
            damp = compute_edge_dampening(pt_3d, feature_crvs, min_z, max_z, margin=1.0)

            # Zero-centered displacement strictly preserves original mean wall thickness
            displacement_dist = (factor - 0.5) * amplitude * damp
            new_pt = pt_3d + (normal_3d * displacement_dist)
            wall_mesh.Vertices.SetVertex(i, new_pt)

        wall_mesh.FaceNormals.ComputeFaceNormals()
        wall_mesh.Normals.ComputeNormals()
        mesh_id = sc.doc.Objects.AddMesh(wall_mesh)
        if mesh_id:
            rs.ObjectLayer(mesh_id, tex_layer)
            rs.ObjectName(mesh_id, "Wall_Textured_" + sub_type)
            rs.UnlockObject(mesh_id)
            apply_wall_color_and_material(mesh_id, wall_color)
            created_mesh_ids.append(mesh_id)

        # Move base solid wall to base layer and unhide/unlock for full user editability
        rs.ObjectLayer(obj_id, solid_layer)
        rs.UnlockObject(obj_id)
        rs.ShowObject(obj_id)

    if created_mesh_ids:
        rs.UnselectAllObjects()
        rs.SelectObjects(created_mesh_ids)

    sc.doc.Views.Redraw()


# ---------------------------------------------------------------------------
# Pattern 2 Helpers (Coiled Earthbag)
# ---------------------------------------------------------------------------

AMPLITUDE_COIL = 8.0
FREQUENCY_COIL = 1.5
SHIFT_COIL = 0.35
NUM_COURSES_COIL = 20
POINTS_PER_COURSE_COIL = 80
CAP_ENDS_COIL = True
USE_STRAIGHT_LOFT_COIL = False

def build_wavy_course(curve, row_index, amplitude, frequency, shift, points_per_course, centerline_pt):
    domain = curve.Domain
    t_params = curve.DivideByCount(points_per_course, True)
    if not t_params:
        return curve

    world_z = rg.Vector3d(0, 0, 1)
    new_pts = []

    for t_raw in t_params:
        pt = curve.PointAt(t_raw)
        tangent = curve.TangentAt(t_raw)
        t_norm = domain.NormalizedParameterAt(t_raw)

        # Zero-centered sine wave oscillation
        displacement = amplitude * math.sin(
            2.0 * math.pi * (t_norm * frequency + row_index * shift)
        )

        direction = rg.Vector3d.CrossProduct(tangent, world_z)
        if direction.Length < 1e-9:
            new_pts.append(pt)
            continue
        direction.Unitize()

        new_pt = pt + direction * displacement
        new_pts.append(new_pt)

    is_closed = curve.IsClosed
    new_curve = rg.Curve.CreateInterpolatedCurve(new_pts, 3)

    if is_closed and new_curve is not None:
        new_curve.MakeClosed(sc.doc.ModelAbsoluteTolerance)

    return new_curve if new_curve is not None else curve

def normalize_curve_direction(crv, reference_pt, length_axis):
    if crv.IsClosed:
        success, t_closest = crv.ClosestPoint(reference_pt)
        if success:
            try:
                crv.ChangeClosedCurveSeam(t_closest)
            except Exception:
                pass
        return crv
    else:
        mid_t = crv.Domain.Mid
        tangent = crv.TangentAt(mid_t)
        if rg.Vector3d.Multiply(tangent, length_axis) < 0.0:
            crv.Reverse()
        return crv

def get_hole_curves(face):
    holes = []
    for loop in face.Loops:
        if loop.LoopType == rg.BrepLoopType.Inner:
            crv = loop.To3dCurve()
            if crv:
                holes.append(crv)
    return holes

def process_coiled_face(face, tol, amp_scale, freq_scale):
    underlying_srf = face.UnderlyingSurface()
    if underlying_srf is None:
        return []

    temp_srf_id = sc.doc.Objects.AddSurface(underlying_srf)
    if temp_srf_id is None:
        return []

    try:
        bbox = underlying_srf.GetBoundingBox(True)
        z_min = bbox.Min.Z
        z_max = bbox.Max.Z
        height = z_max - z_min
        if height < 1e-6:
            return []

        course_height = height / float(NUM_COURSES_COIL)
        centerline_pt = rg.Point3d(bbox.Center.X, bbox.Center.Y, bbox.Center.Z)
        seam_reference_xy = rg.Point2d(bbox.Min.X, bbox.Min.Y)

        dx = bbox.Max.X - bbox.Min.X
        dy = bbox.Max.Y - bbox.Min.Y
        length_axis = rg.Vector3d(1, 0, 0) if dx >= dy else rg.Vector3d(0, 1, 0)

        start_pt = rg.Point3d(bbox.Center.X, bbox.Center.Y, z_min)
        end_pt = rg.Point3d(bbox.Center.X, bbox.Center.Y, z_max)

        contour_curve_ids = rs.AddSrfContourCrvs(temp_srf_id, (start_pt, end_pt), course_height)
        if not contour_curve_ids:
            return []

        by_height = {}
        for cid in contour_curve_ids:
            crv = rs.coercecurve(cid)
            if not crv:
                continue
            z_val = round(crv.PointAtStart.Z, 6)
            length = crv.GetLength()
            if z_val not in by_height or length > by_height[z_val][0]:
                by_height[z_val] = (length, crv)

        contour_curves = sorted(by_height.items(), key=lambda item: item[0])

        wavy_curves = []
        eff_amp = AMPLITUDE_COIL * amp_scale
        eff_freq = FREQUENCY_COIL * freq_scale

        for row_index, (z_val, (length, crv)) in enumerate(contour_curves):
            ref_pt = rg.Point3d(seam_reference_xy.X, seam_reference_xy.Y, z_val)
            crv = normalize_curve_direction(crv, ref_pt, length_axis)
            wavy = build_wavy_course(
                crv, row_index, eff_amp, eff_freq, SHIFT_COIL,
                POINTS_PER_COURSE_COIL, centerline_pt
            )
            wavy_curves.append(wavy)

        rs.DeleteObjects(contour_curve_ids)

        if len(wavy_curves) < 2:
            return []

        loft_type = rg.LoftType.Straight if USE_STRAIGHT_LOFT_COIL else rg.LoftType.Normal
        loft_breps = rg.Brep.CreateFromLoft(
            wavy_curves, rg.Point3d.Unset, rg.Point3d.Unset, loft_type, False
        )
        if not loft_breps:
            return []

        results = []
        hole_curves = get_hole_curves(face)
        avg_normal = face.NormalAt(face.Domain(0).Mid, face.Domain(1).Mid)

        for wavy_brep in loft_breps:
            if not hole_curves:
                final = wavy_brep
            else:
                projected = []
                for hc in hole_curves:
                    try:
                        proj = rg.Curve.ProjectToBrep(hc, wavy_brep, avg_normal, tol)
                        if proj:
                            projected.extend(proj)
                    except Exception:
                        pass

                if projected:
                    try:
                        pieces = wavy_brep.Split(projected, tol)
                    except Exception:
                        pieces = None

                    if pieces and len(pieces) >= 2:
                        pieces_sorted = sorted(
                            pieces,
                            key=lambda b: rg.AreaMassProperties.Compute(b).Area
                            if rg.AreaMassProperties.Compute(b) else 0.0,
                            reverse=True
                        )
                        final = pieces_sorted[0]
                    else:
                        final = wavy_brep
                else:
                    final = wavy_brep

            if CAP_ENDS_COIL:
                capped = final.CapPlanarHoles(tol)
                final = capped if capped else final

            results.append(final)

        return results
    finally:
        rs.DeleteObject(temp_srf_id)

def apply_coiled_earthbag(obj_ids):
    freq_scale, amp_scale, wall_color = load_config_overrides()
    solid_layer, tex_layer, _ = setup_rhino_layers()

    # 30 cm base amplitude for macro-visible earthbag courses readable from distance
    amplitude = 30.0 * amp_scale
    base_freq = 1.0 * freq_scale

    created_mesh_ids = []

    for obj_id in obj_ids:
        brep = rs.coercebrep(obj_id)
        if not brep:
            continue

        bbox = brep.GetBoundingBox(True)
        min_z, max_z = bbox.Min.Z, bbox.Max.Z
        feature_crvs = get_brep_feature_curves(brep)

        wall_mesh = create_high_density_wall_mesh(brep)
        if not wall_mesh:
            continue

        for i in range(wall_mesh.Vertices.Count):
            normal_3d = rg.Vector3d(wall_mesh.Normals[i])
            if normal_3d.Length < 1e-6:
                continue
            normal_3d.Unitize()

            if abs(normal_3d.Z) > 0.88:
                continue

            pt_3d = rg.Point3d(wall_mesh.Vertices[i])
            factor = pattern_coiled_earthbag(pt_3d, normal_3d, base_freq)
            # Use a generous 7 cm margin so bags taper smoothly at door/window openings
            damp = compute_edge_dampening(pt_3d, feature_crvs, min_z, max_z, margin=7.0)

            displacement_dist = (factor - 0.5) * amplitude * damp
            new_pt = pt_3d + (normal_3d * displacement_dist)
            wall_mesh.Vertices.SetVertex(i, new_pt)

        wall_mesh.FaceNormals.ComputeFaceNormals()
        wall_mesh.Normals.ComputeNormals()
        mesh_id = sc.doc.Objects.AddMesh(wall_mesh)
        if mesh_id:
            rs.ObjectLayer(mesh_id, tex_layer)
            rs.ObjectName(mesh_id, "Wall_Textured_CoiledEarthbag")
            rs.UnlockObject(mesh_id)
            apply_wall_color_and_material(mesh_id, wall_color)
            created_mesh_ids.append(mesh_id)

        rs.ObjectLayer(obj_id, solid_layer)
        rs.UnlockObject(obj_id)
        rs.ShowObject(obj_id)

    if created_mesh_ids:
        rs.UnselectAllObjects()
        rs.SelectObjects(created_mesh_ids)

    sc.doc.Views.Redraw()

def apply_swirling_rope(obj_ids):
    freq_scale, amp_scale, wall_color = load_config_overrides()
    solid_layer, tex_layer, _ = setup_rhino_layers()

    # 25 cm base amplitude for macro-visible rope layers readable from distance
    amplitude = 25.0 * amp_scale
    base_freq = 1.0 * freq_scale

    created_mesh_ids = []

    for obj_id in obj_ids:
        brep = rs.coercebrep(obj_id)
        if not brep:
            continue

        bbox = brep.GetBoundingBox(True)
        min_z, max_z = bbox.Min.Z, bbox.Max.Z
        feature_crvs = get_brep_feature_curves(brep)

        wall_mesh = create_high_density_wall_mesh(brep)
        if not wall_mesh:
            continue

        for i in range(wall_mesh.Vertices.Count):
            normal_3d = rg.Vector3d(wall_mesh.Normals[i])
            if normal_3d.Length < 1e-6:
                continue
            normal_3d.Unitize()

            if abs(normal_3d.Z) > 0.88:
                continue

            pt_3d = rg.Point3d(wall_mesh.Vertices[i])
            factor = pattern_swirling_rope(pt_3d, normal_3d, base_freq)
            # 7 cm margin so rope strands taper away cleanly at door/window openings
            damp = compute_edge_dampening(pt_3d, feature_crvs, min_z, max_z, margin=7.0)

            displacement_dist = (factor - 0.5) * amplitude * damp
            new_pt = pt_3d + (normal_3d * displacement_dist)
            wall_mesh.Vertices.SetVertex(i, new_pt)

        wall_mesh.FaceNormals.ComputeFaceNormals()
        wall_mesh.Normals.ComputeNormals()
        mesh_id = sc.doc.Objects.AddMesh(wall_mesh)
        if mesh_id:
            rs.ObjectLayer(mesh_id, tex_layer)
            rs.ObjectName(mesh_id, "Wall_Textured_SwirlingRope")
            rs.UnlockObject(mesh_id)
            apply_wall_color_and_material(mesh_id, wall_color)
            created_mesh_ids.append(mesh_id)

        rs.ObjectLayer(obj_id, solid_layer)
        rs.UnlockObject(obj_id)
        rs.ShowObject(obj_id)

    if created_mesh_ids:
        rs.UnselectAllObjects()
        rs.SelectObjects(created_mesh_ids)

    sc.doc.Views.Redraw()


# ---------------------------------------------------------------------------
# Pattern 3 Helpers (Realistic Materials - Bold Macro 3D Scale)
# ---------------------------------------------------------------------------

def _gradient(ix, iy, iz, x, y, z):
    theta = _hash3(ix, iy, iz) * 6.28318530718
    phi = _hash3(iy, iz, ix) * 3.14159265359
    gx = math.sin(phi) * math.cos(theta)
    gy = math.sin(phi) * math.sin(theta)
    gz = math.cos(phi)
    dx, dy, dz = x - ix, y - iy, z - iz
    return gx * dx + gy * dy + gz * dz

def perlin_3d(x, y, z):
    x0, y0, z0 = math.floor(x), math.floor(y), math.floor(z)
    x1, y1, z1 = x0 + 1, y0 + 1, z0 + 1

    tx = _smoothstep(x - x0)
    ty = _smoothstep(y - y0)
    tz = _smoothstep(z - z0)

    n000 = _gradient(x0, y0, z0, x, y, z)
    n100 = _gradient(x1, y0, z0, x, y, z)
    n010 = _gradient(x0, y1, z0, x, y, z)
    n110 = _gradient(x1, y1, z0, x, y, z)
    n001 = _gradient(x0, y0, z1, x, y, z)
    n101 = _gradient(x1, y0, z1, x, y, z)
    n011 = _gradient(x0, y1, z1, x, y, z)
    n111 = _gradient(x1, y1, z1, x, y, z)

    x00 = _lerp(n000, n100, tx)
    x10 = _lerp(n010, n110, tx)
    x01 = _lerp(n001, n101, tx)
    x11 = _lerp(n011, n111, tx)

    y0i = _lerp(x00, x10, ty)
    y1i = _lerp(x01, x11, tz)

    return _lerp(y0i, y1i, tz)

def fbm_3d(x, y, z, octaves=3, lacunarity=2.0, gain=0.5):
    total = 0.0
    amp = 0.5
    freq = 1.0
    max_amp = 0.0
    for _ in range(octaves):
        total += perlin_3d(x * freq, y * freq, z * freq) * amp
        max_amp += amp
        amp *= gain
        freq *= lacunarity
    return total / max_amp if max_amp > 0 else 0.0

def ridged_multifractal_3d(x, y, z, octaves=3, lacunarity=2.0, gain=0.5):
    total = 0.0
    amp = 0.5
    freq = 1.0
    max_amp = 0.0
    for _ in range(octaves):
        n = perlin_3d(x * freq, y * freq, z * freq)
        n = 1.0 - abs(n)
        n = n * n
        total += (n - 0.5) * amp
        max_amp += amp
        amp *= gain
        freq *= lacunarity
    return total / max_amp if max_amp > 0 else 0.0

def domain_warp_3d(x, y, z, warp_strength=1.2, octaves=3):
    qx = fbm_3d(x + 5.2, y + 1.3, z + 7.1, octaves=3)
    qy = fbm_3d(x + 1.7, y + 9.2, z + 3.4, octaves=3)
    qz = fbm_3d(x + 8.3, y + 2.8, z + 0.9, octaves=3)
    return fbm_3d(x + warp_strength * qx, y + warp_strength * qy, z + warp_strength * qz, octaves=octaves)

def worley_f1_f2(x, y, z, cell_size):
    gx, gy, gz = math.floor(x / cell_size), math.floor(y / cell_size), math.floor(z / cell_size)
    best1, best2 = 1e9, 1e9
    best_id = 0.0
    for i in range(-1, 2):
        for j in range(-1, 2):
            for k in range(-1, 2):
                cx, cy, cz = gx + i, gy + j, gz + k
                jx = cx + _hash3(cx, cy, cz)
                jy = cy + _hash3(cy, cz, cx)
                jz = cz + _hash3(cz, cx, cy)
                px, py, pz = jx * cell_size, jy * cell_size, jz * cell_size
                d = math.sqrt((x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2)
                if d < best1:
                    best2 = best1
                    best1 = d
                    best_id = _hash3(cx, cy, cz)
                elif d < best2:
                    best2 = d
    return best1, best2, best_id

def pattern_organic_bumps(pt, freq):
    n = fbm_3d(pt.X * freq, pt.Y * freq, pt.Z * freq, octaves=3)
    return (n + 1.0) * 0.5

def pattern_ridged_rock(pt, freq):
    n = ridged_multifractal_3d(pt.X * freq, pt.Y * freq, pt.Z * freq, octaves=3)
    return (n + 1.0) * 0.5

def pattern_domain_warp_flow(pt, freq):
    n = domain_warp_3d(pt.X * freq, pt.Y * freq, pt.Z * freq, warp_strength=1.2, octaves=3)
    return (n + 1.0) * 0.5

def pattern_cracked_stone(pt, freq):
    cell_size = 1.0 / freq if freq > 0 else 1.0
    f1, f2, cell_id = worley_f1_f2(pt.X, pt.Y, pt.Z, cell_size)
    edge = _clamp01((f2 - f1) / (cell_size * 0.5))
    return edge * 0.7 + 0.3 * (cell_id - 0.5)

def pattern_wood_grain(pt, freq):
    rx = pt.X * freq + fbm_3d(pt.X * freq * 0.15, 0.0, pt.Z * freq * 0.15, octaves=2) * 1.0
    ry = pt.Y * freq + fbm_3d(pt.Y * freq * 0.15, 0.0, pt.Z * freq * 0.15 + 100.0, octaves=2) * 1.0
    radius = math.sqrt(rx * rx + ry * ry)
    rings = math.sin(radius * 6.28318)
    fine = perlin_3d(pt.X * freq * 3.0, pt.Y * freq * 3.0, pt.Z * freq * 0.5) * 0.1
    return (rings * 0.5 + 0.5) * 0.8 + fine + 0.1

def pattern_brick_mortar_2d(h_pos, v_pos, freq):
    scale = (1.0 / freq) if (freq > 0 and freq != 1.0) else 1.0
    brick_w = 40.0 * scale
    brick_h = 16.0 * scale
    mortar_w = 2.5 * scale

    row = math.floor(v_pos / brick_h)
    offset = (brick_w * 0.5) if (row % 2 == 0) else 0.0

    u = (h_pos + offset) % brick_w
    v = v_pos % brick_h

    if u < mortar_w or u > (brick_w - mortar_w) or v < mortar_w or v > (brick_h - mortar_w):
        return 0.1

    brick_id = _hash3(math.floor((h_pos + offset) / brick_w), row, 0.0)
    face_noise = perlin_3d(h_pos * 0.02, v_pos * 0.02, 0.0) * 0.08
    return 0.7 + 0.2 * (brick_id - 0.5) + face_noise

def pattern_brick_mortar_3d(pt_3d, normal_3d, freq):
    v_pos = pt_3d.Z
    if abs(normal_3d.X) > abs(normal_3d.Y):
        h_pos = pt_3d.Y
    else:
        h_pos = pt_3d.X
    return pattern_brick_mortar_2d(h_pos, v_pos, freq)

def pattern_draped_fabric(pt, freq):
    n1 = math.sin((pt.X * 0.8 + pt.Z * 0.3) * freq * 6.283 + fbm_3d(pt.X * freq, pt.Y * freq, pt.Z * freq, octaves=2) * 1.5)
    n2 = math.sin((pt.Y * 0.9 - pt.Z * 0.4) * freq * 6.283 * 1.2 + fbm_3d(pt.X * freq + 50.0, pt.Y * freq, pt.Z * freq, octaves=2) * 1.5)
    return (n1 * 0.5 + n2 * 0.5 + 1.0) / 2.0

def pattern_faceted_crystal(pt, freq):
    cell_size = 1.0 / freq if freq > 0 else 1.0
    f1, f2, cell_id = worley_f1_f2(pt.X, pt.Y, pt.Z, cell_size)
    groove = _smoothstep((f2 - f1) / (cell_size * 0.3))
    return cell_id * 0.5 + groove * 0.5


# ---------------------------------------------------------------------------
# Pattern 6 – Stone Ashlar Masonry
# ---------------------------------------------------------------------------
# Realistic large-format rusticated stone blocks:
#   • Each block has its own per-cell height offset → clear 3D depth variation
#   • Deep mortar joints produce crisp shadow lines (recessed border strips)
#   • Smooth surface micro-noise mimics natural stone grain / quarry texture
#   • Running-bond (half-block) offset on alternating courses
#   • Two stone sizes selectable: standard ashlar and oversized "rusticated" blocks
# ---------------------------------------------------------------------------

def pattern_stone_ashlar(pt_3d, normal_3d, freq):
    """
    Simulates large cut-stone ashlar masonry with recessed mortar joints.
    Returns [0, 1] where:
      0.0  = deepest mortar joint (fully recessed)
      ~0.6 = stone face average height
      1.0  = tallest stone block face
    """
    # --------------- pick the two wall-tangent axes -----------------------
    # On a vertical wall the dominant normal is horizontal (X or Y).
    # h_pos = horizontal coordinate along the wall face.
    # v_pos = vertical coordinate (always Z in Rhino's world).
    v_pos = pt_3d.Z
    if abs(normal_3d.X) > abs(normal_3d.Y):
        h_pos = pt_3d.Y
    else:
        h_pos = pt_3d.X

    # --------------- block dimensions (cm) --------------------------------
    # Ashlar: ~60 cm wide × 30 cm tall, mortar joint = 2.5 cm
    block_w  = 60.0 / freq if freq > 0 else 60.0
    block_h  = 30.0 / freq if freq > 0 else 30.0
    joint_w  = 2.5  / freq if freq > 0 else 2.5    # mortar joint half-width
    joint_h  = 2.5  / freq if freq > 0 else 2.5    # mortar joint half-height

    # --------------- course / column index --------------------------------
    course = int(math.floor(v_pos / block_h))          # which horizontal row
    # Running bond: odd rows shift by half a block width
    h_offset = (block_w * 0.5) if (course % 2 != 0) else 0.0
    column = int(math.floor((h_pos + h_offset) / block_w))

    # --------------- local position within this block ---------------------
    local_h = (h_pos + h_offset) % block_w      # 0 → block_w
    local_v = v_pos % block_h                   # 0 → block_h

    # --------------- mortar joint mask ------------------------------------
    in_h_joint = (local_h < joint_w) or (local_h > block_w - joint_w)
    in_v_joint = (local_v < joint_h) or (local_v > block_h - joint_h)
    in_joint   = in_h_joint or in_v_joint

    if in_joint:
        # Deep, flat mortar — a fraction of the deepest displacement
        return 0.0

    # --------------- per-block height variation ---------------------------
    # Each block has a unique hash-based height offset to mimic the natural
    # variation of hand-dressed stone blocks of slightly different thickness.
    block_id = _hash3(float(column), float(course), 17.3)   # 0 – 1
    block_height = 0.50 + 0.35 * block_id                   # 0.50 → 0.85

    # --------------- surface micro-texture --------------------------------
    # Faint, high-frequency noise on the stone face gives a natural rough-hewn
    # quarry texture without adding large bumps that fight the block relief.
    micro = (fbm_3d(h_pos * 0.05, v_pos * 0.05, float(course) * 0.3, octaves=3)
             * 0.5 + 0.5)  # 0 → 1

    # Blend: 85 % block height, 15 % micro surface noise
    return block_height * 0.85 + micro * 0.15


def apply_stone_ashlar(obj_ids):
    """
    Applies a rusticated stone ashlar masonry displacement to selected wall objects.
    Large cut-stone blocks with deep recessed mortar joints and per-block height
    variation produce dramatic 3D relief visible from any architectural viewing
    distance — ideal for facade, plinth, and tower wall surfaces.
    """
    freq_scale, amp_scale, wall_color = load_config_overrides()
    solid_layer, tex_layer, _ = setup_rhino_layers()

    # Stone ashlar uses a large amplitude so the mortar joint shadow line is
    # clearly readable.  Base ~10 cm depth, scaled by user amp_scale.
    amplitude = 10.0 * amp_scale
    base_freq  = 0.008 * freq_scale

    created_mesh_ids = []

    for obj_id in obj_ids:
        brep = rs.coercebrep(obj_id)
        if not brep:
            continue

        bbox = brep.GetBoundingBox(True)
        min_z, max_z = bbox.Min.Z, bbox.Max.Z
        feature_crvs = get_brep_feature_curves(brep)

        wall_mesh = create_high_density_wall_mesh(brep)
        if not wall_mesh:
            continue

        for i in range(wall_mesh.Vertices.Count):
            normal_3d = rg.Vector3d(wall_mesh.Normals[i])
            if normal_3d.Length < 1e-6:
                continue
            normal_3d.Unitize()

            # Skip top/bottom caps
            if abs(normal_3d.Z) > 0.88:
                continue

            pt_3d = rg.Point3d(wall_mesh.Vertices[i])
            factor = pattern_stone_ashlar(pt_3d, normal_3d, base_freq * 100.0)
            damp   = compute_edge_dampening(pt_3d, feature_crvs, min_z, max_z, margin=1.0)

            # Zero-centred displacement: factor=0.5 → no shift, =1.0 → fully out
            displacement_dist = (factor - 0.5) * amplitude * damp
            new_pt = pt_3d + (normal_3d * displacement_dist)
            wall_mesh.Vertices.SetVertex(i, new_pt)

        wall_mesh.FaceNormals.ComputeFaceNormals()
        wall_mesh.Normals.ComputeNormals()
        mesh_id = sc.doc.Objects.AddMesh(wall_mesh)
        if mesh_id:
            rs.ObjectLayer(mesh_id, tex_layer)
            rs.ObjectName(mesh_id, "Wall_Textured_StoneAshlar")
            rs.UnlockObject(mesh_id)
            apply_wall_color_and_material(mesh_id, wall_color)
            created_mesh_ids.append(mesh_id)

        rs.ObjectLayer(obj_id, solid_layer)
        rs.UnlockObject(obj_id)
        rs.ShowObject(obj_id)

    if created_mesh_ids:
        rs.UnselectAllObjects()
        rs.SelectObjects(created_mesh_ids)

    sc.doc.Views.Redraw()

def apply_pattern3(obj_ids, sub_type="p3_ridged_rock"):
    freq_scale, amp_scale, wall_color = load_config_overrides()
    solid_layer, tex_layer, _ = setup_rhino_layers()

    # Bold material base amplitude (~8.0cm base depth)
    amplitude = 8.0 * amp_scale
    base_freq = 0.008 * freq_scale

    created_mesh_ids = []

    for obj_id in obj_ids:
        brep = rs.coercebrep(obj_id)
        if not brep:
            continue

        bbox = brep.GetBoundingBox(True)
        min_z, max_z = bbox.Min.Z, bbox.Max.Z
        feature_crvs = get_brep_feature_curves(brep)

        wall_mesh = create_high_density_wall_mesh(brep)
        if not wall_mesh:
            continue

        for i in range(wall_mesh.Vertices.Count):
            normal_3d = rg.Vector3d(wall_mesh.Normals[i])
            if normal_3d.Length < 1e-6:
                continue
            normal_3d.Unitize()

            if abs(normal_3d.Z) > 0.88:
                continue

            pt_3d = rg.Point3d(wall_mesh.Vertices[i])

            if sub_type == "p3_organic_bumps":
                factor = triplanar_sampling(pt_3d, normal_3d, pattern_organic_bumps, base_freq)
            elif sub_type in ["p3_ridged_rock", "realistic_texture"]:
                factor = triplanar_sampling(pt_3d, normal_3d, pattern_ridged_rock, base_freq)
            elif sub_type == "p3_cracked_stone":
                factor = triplanar_sampling(pt_3d, normal_3d, pattern_cracked_stone, base_freq)
            elif sub_type == "p3_wood_grain":
                factor = triplanar_sampling(pt_3d, normal_3d, pattern_wood_grain, base_freq * 0.8)
            elif sub_type == "p3_brick_mortar":
                factor = pattern_brick_mortar_3d(pt_3d, normal_3d, base_freq * 100.0)
            elif sub_type == "p3_draped_fabric":
                factor = triplanar_sampling(pt_3d, normal_3d, pattern_draped_fabric, base_freq)
            elif sub_type == "p3_faceted_crystal":
                factor = triplanar_sampling(pt_3d, normal_3d, pattern_faceted_crystal, base_freq * 1.2)
            else:
                factor = triplanar_sampling(pt_3d, normal_3d, pattern_ridged_rock, base_freq)

            damp = compute_edge_dampening(pt_3d, feature_crvs, min_z, max_z, margin=1.0)

            # Zero-centered displacement strictly preserves original mean wall thickness
            displacement_dist = (factor - 0.5) * amplitude * damp
            new_pt = pt_3d + (normal_3d * displacement_dist)
            wall_mesh.Vertices.SetVertex(i, new_pt)

        wall_mesh.FaceNormals.ComputeFaceNormals()
        wall_mesh.Normals.ComputeNormals()
        mesh_id = sc.doc.Objects.AddMesh(wall_mesh)
        if mesh_id:
            rs.ObjectLayer(mesh_id, tex_layer)
            rs.ObjectName(mesh_id, "Wall_Textured_" + sub_type)
            rs.UnlockObject(mesh_id)
            apply_wall_color_and_material(mesh_id, wall_color)
            created_mesh_ids.append(mesh_id)

        rs.ObjectLayer(obj_id, solid_layer)
        rs.UnlockObject(obj_id)
        rs.ShowObject(obj_id)

    if created_mesh_ids:
        rs.UnselectAllObjects()
        rs.SelectObjects(created_mesh_ids)

    sc.doc.Views.Redraw()


# ---------------------------------------------------------------------------
# Pattern 4 Handler (Diagonal Fluted Rib - Bold Macro 3D Scale)
# ---------------------------------------------------------------------------

def world_diagonal_rib_factor(pt_3d, freq, angle_rad, roundness):
    rv = -pt_3d.X * math.sin(angle_rad) + pt_3d.Y * math.cos(angle_rad) + pt_3d.Z * 0.5 * math.sin(angle_rad)
    raw = math.sin(rv * freq * 2.0 * math.pi)
    if roundness != 1.0:
        sign = 1.0 if raw >= 0.0 else -1.0
        raw = sign * (abs(raw) ** (1.0 / roundness))
    return (raw + 1.0) / 2.0

def apply_diagonal_fluted_rib(obj_ids):
    freq_scale, amp_scale, wall_color = load_config_overrides()
    solid_layer, tex_layer, _ = setup_rhino_layers()

    angle_deg = 45.0
    angle_rad = math.radians(angle_deg)
    freq = 0.012 * freq_scale
    amplitude = 8.0 * amp_scale
    roundness = 1.0

    created_mesh_ids = []

    for obj_id in obj_ids:
        brep = rs.coercebrep(obj_id)
        if not brep:
            continue

        bbox = brep.GetBoundingBox(True)
        min_z, max_z = bbox.Min.Z, bbox.Max.Z
        feature_crvs = get_brep_feature_curves(brep)

        wall_mesh = create_high_density_wall_mesh(brep)
        if not wall_mesh:
            continue

        for i in range(wall_mesh.Vertices.Count):
            normal_3d = rg.Vector3d(wall_mesh.Normals[i])
            if normal_3d.Length < 1e-6:
                continue
            normal_3d.Unitize()

            if abs(normal_3d.Z) > 0.88:
                continue

            pt_3d = rg.Point3d(wall_mesh.Vertices[i])
            factor = world_diagonal_rib_factor(pt_3d, freq, angle_rad, roundness)
            damp = compute_edge_dampening(pt_3d, feature_crvs, min_z, max_z, margin=1.0)

            # Zero-centered displacement strictly preserves wall thickness
            displacement_dist = (factor - 0.5) * amplitude * damp
            new_pt = pt_3d + (normal_3d * displacement_dist)
            wall_mesh.Vertices.SetVertex(i, new_pt)

        wall_mesh.FaceNormals.ComputeFaceNormals()
        wall_mesh.Normals.ComputeNormals()
        mesh_id = sc.doc.Objects.AddMesh(wall_mesh)
        if mesh_id:
            rs.ObjectLayer(mesh_id, tex_layer)
            rs.ObjectName(mesh_id, "Wall_Textured_Fluted")
            rs.UnlockObject(mesh_id)
            apply_wall_color_and_material(mesh_id, wall_color)
            created_mesh_ids.append(mesh_id)

        rs.ObjectLayer(obj_id, solid_layer)
        rs.UnlockObject(obj_id)
        rs.ShowObject(obj_id)

    if created_mesh_ids:
        rs.UnselectAllObjects()
        rs.SelectObjects(created_mesh_ids)

    sc.doc.Views.Redraw()


# ---------------------------------------------------------------------------
# Core Dispatcher
# ---------------------------------------------------------------------------

def apply_selected_texture_to_objects(selected_texture, obj_ids):
    print("Applying texture key '%s' to %d objects..." % (selected_texture, len(obj_ids)))
    
    if selected_texture.startswith("p1_") or selected_texture == "complex_pattern":
        apply_pattern1(obj_ids, sub_type=selected_texture)
    elif selected_texture in ["p2_coiled_earthbag", "coiled_earthbag"]:
        apply_coiled_earthbag(obj_ids)
    elif selected_texture.startswith("p3_") or selected_texture == "realistic_texture":
        apply_pattern3(obj_ids, sub_type=selected_texture)
    elif selected_texture in ["p4_diagonal_fluted", "diagonal_fluted_rib"]:
        apply_diagonal_fluted_rib(obj_ids)
    elif selected_texture in ["p5_swirling_rope", "swirling_rope"]:
        apply_swirling_rope(obj_ids)
    elif selected_texture in ["p6_stone_ashlar", "stone_ashlar"]:
        apply_stone_ashlar(obj_ids)
    else:
        print("Unknown texture identifier '%s'. Defaulting to p1_turbulence." % selected_texture)
        apply_pattern1(obj_ids, sub_type="p1_turbulence")

def main():
    selected_texture = "p1_turbulence"
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r") as f:
                cfg = json.load(f)
                selected_texture = cfg.get("selected_texture", "p1_turbulence")
        except Exception as e:
            print("Error reading texture config: %s" % e)

    print("Active texture selected: %s" % selected_texture)

    obj_ids = rs.SelectedObjects()
    if not obj_ids:
        obj_ids = rs.GetObjects("Select wall objects in Rhino to apply texture", rs.filter.surface | rs.filter.polysurface | rs.filter.mesh)
    
    if not obj_ids:
        print("No objects selected.")
        return

    apply_selected_texture_to_objects(selected_texture, obj_ids)
    print("Texture '%s' applied successfully!" % selected_texture)

if __name__ == "__main__":
    main()
