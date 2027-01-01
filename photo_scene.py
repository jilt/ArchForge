"""Rebuilds the photo's camera and space for Arch Forge, from MoGe run on the full photo.

Three nodes, used in this order:
  Photo Scene       reads the camera (field of view, tilt) and the scene depth from MoGe.
  Place Building    gives the Pixal3D mesh its real size and position, so it covers the building in the photo.
  Scene Background  turns the panorama into geometry: a ground plane and a finite dome, or a depth-displaced shell.

World space is in metres: +Y up, the ground at y = 0, the origin under the building's centre. The photo looks along
-Z, which is also where the panorama's centre lies. MoGe's metres are an estimate; only their ratios matter here.
"""
import copy
import io
import json
import logging
import math
import struct

import numpy as np

SCENE_TYPE = "ARCHFORGE_SCENE"
MASK_SOLID = 0.8  # the threshold ComfyUI's Crop Image to Mask uses for its bounding box
CV_TO_GL = np.array([1.0, -1.0, -1.0], dtype=np.float32)  # MoGe: y down, z forward. Here: y up, z backward.


# -------------------------------------------------------------------- camera

def tilt_matrix(pitch_deg):
    """Camera axes to level world axes. Negative pitch looks down."""
    c, s = math.cos(math.radians(pitch_deg)), math.sin(math.radians(pitch_deg))
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def look_matrix(direction):
    """Rotation whose -Z axis is `direction`, turned as little as possible from the photo camera."""
    back = -np.asarray(direction, dtype=np.float64)
    back /= np.linalg.norm(back)
    right = np.cross([0.0, 1.0, 0.0], back)
    right /= np.linalg.norm(right)
    return np.stack([right, np.cross(back, right), back], axis=1)


def crop_window(mask, pad_factor):
    """Centre and side of the square Crop Image to Mask cuts out, in pixels of the full photo."""
    rows, columns = np.nonzero(mask > MASK_SOLID)
    if rows.size == 0:
        raise ValueError("The subject mask is empty, so the building cannot be measured. Check Remove Background.")
    left, right, top, bottom = columns.min(), columns.max() + 1, rows.min(), rows.max() + 1
    return (left + right) * 0.5, (top + bottom) * 0.5, max(right - left, bottom - top) * pad_factor


def find_tilt(points, normals, outside, inside):
    """Tilt of the camera from the ground and the building's walls. Returns (pitch_deg, note), or None.

    The camera is assumed not to roll. At the right tilt most of the surroundings share one height, and the walls are
    upright. Either can mislead alone: a building that fills the photo leaves only a strip of ground.
    """
    step = max(1, max(outside.shape) // 256)
    points = points[::step, ::step]
    finite = np.isfinite(points).all(axis=-1)
    outside, inside = outside[::step, ::step] & finite, inside[::step, ::step] & finite
    around, building = points[outside], points[inside]
    facing = normals[::step, ::step] if normals is not None else None
    around_facing = facing[outside] if facing is not None else None
    wall_facing = facing[inside] if facing is not None and len(building) >= 200 else None
    tolerance = 0.02 * float(np.median(-around[:, 2])) if len(around) >= 200 else None

    def ground(pitch, width):
        """Share of the surroundings that lie at one height below the camera."""
        if tolerance is None:
            return 0.0
        up = tilt_matrix(pitch)[1]
        height = around @ up
        keep = height < 0.0  # the ground is below the camera
        if around_facing is not None:
            keep &= around_facing @ up > 0.9
        height = height[keep]
        if height.size == 0:
            return 0.0
        bins = np.floor((height - height.min()) / width).astype(np.int64)
        counts = np.bincount(np.minimum(bins, 100000))
        # Two neighbouring bins, so a ground that falls on a bin edge is not split.
        best = (counts[:-1] + counts[1:]).max() if counts.size > 1 else counts[0]
        return float(best) / len(around)

    def walls(pitch, width=0.1):
        """Share of the building that stands upright."""
        if wall_facing is None:
            return 0.0
        return float((np.abs(wall_facing @ tilt_matrix(pitch)[1]) < width).mean())

    tilts = np.arange(-80.0, 30.5, 1.0)
    if len(building) >= 200:
        # The building stands on the ground, so its base cannot be above the camera.
        tilts = np.array([p for p in tilts if np.quantile(building @ tilt_matrix(p)[1], 0.02) < 0.0])
        if tilts.size == 0:
            return None
    upright = np.array([walls(p) for p in tilts])
    coarse = float(tilts[np.argmax(upright + [ground(p, tolerance) for p in tilts])])
    fine = np.arange(coarse - 2.0, coarse + 2.01, 0.1)
    if ground(coarse, tolerance) >= 0.08:
        scores = np.array([ground(p, tolerance * 0.5) for p in fine])
        source = "ground"
    elif walls(coarse) - float(np.median(upright)) >= 0.15:  # side walls look upright at every tilt
        scores = np.array([walls(p, 0.05) for p in fine])
        source = "walls"
    else:
        return None
    # Several tilts can score the same; take the middle of the best ones.
    pitch = float(fine[scores >= scores.max() * 0.98].mean())
    if source == "ground":
        return pitch, f"from the ground, {ground(pitch, tolerance):.0%} of the surroundings"
    return pitch, f"from the walls, {walls(pitch):.0%} of the building"


def build_scene(points, normals, intrinsics, mask, pad_factor, ground, pitch_deg):
    """All arrays belong to the full photo. points and normals are in MoGe's axes."""
    height, width = points.shape[:2]
    points = points.astype(np.float32) * CV_TO_GL
    points[~np.isfinite(points).all(axis=-1)] = np.nan
    normals = normals.astype(np.float32) * CV_TO_GL if normals is not None else None
    focal = float(intrinsics[0, 0]) * width  # pixels are square, so one focal length serves both axes
    photo_fov = 2.0 * math.degrees(math.atan(0.5 * width / focal))

    centre_x, centre_y, side = crop_window(mask, pad_factor)
    axis = np.array([(centre_x - width * 0.5) / focal, -(centre_y - height * 0.5) / focal, -1.0])
    # Pixal3D assumes the crop is a photo of its own, aimed at the building. Seen from there, the focal length is
    # longer by the angle between that aim and the photo's own centre.
    crop_focal = focal * float(np.linalg.norm(axis))
    crop_fov = 2.0 * math.degrees(math.atan(0.5 * side / crop_focal))

    note = "set by hand"
    if ground == "auto":
        found = find_tilt(points, normals, mask < 0.05, mask > MASK_SOLID)
        if found is None:
            note = "no clear ground or walls in the photo, so pitch_deg is used"
            logging.warning("[Arch Forge] Photo Scene: %s.", note)
        else:
            pitch_deg, note = found
    return {
        "width": width, "height": height, "focal": focal, "photo_fov": photo_fov, "crop_fov": crop_fov,
        "crop_axis": axis, "pitch_deg": float(pitch_deg), "pitch_note": note, "points": points,
        "mask": mask.astype(np.float32), "placed": False,
    }


# ------------------------------------------------------------------ building

def fit_building(vertices, scene):
    """Return (rotation, scale, offset, facts) that take Pixal3D vertices to world metres."""
    # Pixal3D's camera sits on +Z and sees the unit cube's middle fill the crop.
    distance = 0.5 / math.tan(math.radians(scene["crop_fov"]) * 0.5)
    to_camera = look_matrix(scene["crop_axis"])
    seen = (vertices - [0.0, 0.0, distance]) @ to_camera.T
    depth = -seen[:, 2]
    if depth.min() <= 1e-3:
        raise ValueError("The mesh reaches behind the photo's camera. Connect the unrotated Pixal3D mesh.")

    # Compare the mesh's visible side with MoGe's depth inside the mask, cell by cell.
    width, height, focal = scene["width"], scene["height"], scene["focal"]
    px = width * 0.5 + focal * seen[:, 0] / depth
    py = height * 0.5 - focal * seen[:, 1] / depth
    inside = (px >= 0) & (px < width) & (py >= 0) & (py < height)
    cell = max(width, height) / 160.0
    index = np.flatnonzero(inside)
    index = index[np.argsort(depth[index], kind="stable")]  # nearest first, so unique() keeps the visible one
    cells = (py[index] // cell).astype(np.int64) * 100000 + (px[index] // cell).astype(np.int64)
    front = index[np.unique(cells, return_index=True)[1]]
    column, row = px[front].astype(np.int64), py[front].astype(np.int64)
    measured = -scene["points"][row, column, 2]
    good = np.isfinite(measured) & (scene["mask"][row, column] > MASK_SOLID)
    if good.sum() < 20:
        raise ValueError("MoGe has no depth on the building. Run MoGe on the same full photo the mask was made from, "
                         "and connect the Pixal3D mesh without rotating it.")
    ratios = measured[good] / depth[front][good]
    scale = float(np.median(ratios))
    spread = float(np.median(np.abs(ratios - scale)) / scale)

    rotation = tilt_matrix(scene["pitch_deg"]) @ to_camera
    camera = np.array([0.0, 0.0, distance])
    placed = (vertices - camera) @ rotation.T * scale  # metres from the photo camera, level
    low, high = placed.min(axis=0), placed.max(axis=0)
    # A few stray vertices must not decide where the building touches the ground.
    ground = float(np.quantile(placed[:, 1], 0.002))
    offset = -np.array([(low[0] + high[0]) * 0.5, ground, (low[2] + high[2]) * 0.5])
    tall = high[1] - low[1]
    if offset[1] < -0.15 * tall:
        raise ValueError(f"The camera is below the building's base, so there is no ground to stand it on. The tilt used "
                         f"was {scene['pitch_deg']:.1f} degrees. Set ground to manual on Photo Scene and correct "
                         f"pitch_deg; a camera that looks down has a negative number.")
    if offset[1] < 0.02 * tall:
        # A photo from street level: small errors in the mesh or the tilt can put its base just above the camera.
        logging.warning("[Arch Forge] Place Building: the camera was %.1f m above the building's base; raised to "
                        "%.1f m.", offset[1], 0.02 * tall)
        offset[1] = 0.02 * tall
    facts = {
        "camera": offset,  # the photo camera, in world metres
        "size": high - low, "low": low + offset, "high": high + offset, "depth_spread": spread, "placed": True,
    }
    return rotation, scale, offset - (camera @ rotation.T) * scale, facts


# ---------------------------------------------------------------- background

def equirect_directions(rows, columns):
    """Unit directions of a (rows+1) x (columns+1) grid that includes both poles and closes the seam."""
    lon = np.linspace(-math.pi, math.pi, columns + 1)[None, :]
    lat = np.linspace(math.pi / 2, -math.pi / 2, rows + 1)[:, None]
    return np.stack(np.broadcast_arrays(np.sin(lon) * np.cos(lat), np.sin(lat), -np.cos(lon) * np.cos(lat)), axis=-1)


def _sample_equirect(image, rows, columns):
    """Median of the pixels around every grid point; the median keeps depth edges from smearing."""
    height, width = image.shape
    y = np.linspace(0.0, height, rows + 1)[:, None]
    x = np.linspace(0.0, width, columns + 1)[None, :]
    reach_y, reach_x = height / rows / 3.0, width / columns / 3.0
    samples = []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            row = np.clip(np.floor(y + dy * reach_y), 0, height - 1).astype(np.int64)
            column = np.floor(x + dx * reach_x).astype(np.int64) % width
            samples.append(image[row, column])
    return np.median(np.stack(samples), axis=0)


def panorama_scale(distance, scene):
    """MoGe's panorama depth has no unit. Match it to the photo's depth where both see the same surroundings."""
    height, width = distance.shape
    lon = (np.arange(width) + 0.5) / width * 2.0 * math.pi - math.pi
    lat = math.pi / 2 - (np.arange(height) + 0.5) / height * math.pi
    lon, lat = np.meshgrid(lon, lat)
    world = np.stack([np.sin(lon) * np.cos(lat), np.sin(lat), -np.cos(lon) * np.cos(lat)], axis=-1)
    seen = world @ tilt_matrix(scene["pitch_deg"])  # the inverse rotation, written for row vectors
    ahead = seen[..., 2] < -1e-3
    safe = np.where(ahead, -seen[..., 2], 1.0)
    px = scene["width"] * 0.5 + scene["focal"] * seen[..., 0] / safe
    py = scene["height"] * 0.5 - scene["focal"] * seen[..., 1] / safe
    inside = ahead & (px >= 0) & (px < scene["width"]) & (py >= 0) & (py < scene["height"])
    column, row = px[inside].astype(np.int64), py[inside].astype(np.int64)
    measured = np.linalg.norm(scene["points"][row, column], axis=-1)
    other = distance[inside]
    good = np.isfinite(measured) & np.isfinite(other) & (other > 0) & (scene["mask"][row, column] < 0.05)
    if good.sum() >= 200:
        return float(np.median(measured[good] / other[good])), "the photo's depth"
    # A photo without visible surroundings: use the ground instead.
    below = (world[..., 1] < -0.2) & (world[..., 1] > -0.8) & np.isfinite(distance) & (distance > 0)
    if not below.any():
        raise ValueError("The panorama's depth is empty. Leave panorama_geometry unconnected to use the dome.")
    return float(np.median(scene["camera"][1] / -world[..., 1][below] / distance[below])), "the ground"


def background_shell(scene, distance, known, clear_radius, dome_radius, rows=256, columns=512):
    """Vertices, triangles and texture coordinates of the surroundings, in world metres.

    Every vertex keeps its direction from the photo camera and only its distance changes, so from that camera the
    background looks exactly like the panorama, and from anywhere else it shows parallax.
    """
    camera = scene["camera"]
    reach = float(np.linalg.norm(camera))
    clear, dome = clear_radius * reach, dome_radius * reach
    directions = equirect_directions(rows, columns)
    down = -directions[..., 1]
    with np.errstate(divide="ignore"):
        ground = np.where(down > 1e-6, camera[1] / np.maximum(down, 1e-6), np.inf)

    far = np.full(down.shape, dome)
    if distance is not None:
        sampled = _sample_equirect(distance, rows, columns)
        sky = _sample_equirect(known.astype(np.float32), rows, columns) < 0.5
        far = np.where(sky | ~np.isfinite(sampled), dome, np.minimum(sampled, dome))
        # Keep the space the camera flies through free: push nearer things out to a cylinder round the building.
        flat = directions[..., [0, 2]]
        a = (flat ** 2).sum(axis=-1)
        b = flat @ camera[[0, 2]]
        c = float((camera[[0, 2]] ** 2).sum()) - clear ** 2
        leave = (-b + np.sqrt(np.maximum(b * b - a * c, 0.0))) / np.maximum(a, 1e-9)
        far = np.minimum(np.maximum(far, leave), dome)
        # Flatten what is almost ground, so noise in the depth does not turn into bumps.
        far = np.where(far > ground * 0.9, np.maximum(far, ground), far)
    radius = np.minimum(far, ground)
    radius[:, -1] = radius[:, 0]
    radius[0], radius[-1] = radius[0].mean(), radius[-1].mean()

    vertices = camera + directions * radius[..., None]
    u, v = np.meshgrid(np.linspace(0.0, 1.0, columns + 1), np.linspace(0.0, 1.0, rows + 1))
    corner = (np.arange(rows)[:, None] * (columns + 1) + np.arange(columns)[None, :]).ravel()
    below, right, diagonal = corner + columns + 1, corner + 1, corner + columns + 2
    # Wound to face inwards.
    triangles = np.concatenate([np.stack([corner, below, right], 1), np.stack([right, below, diagonal], 1)])
    return (vertices.reshape(-1, 3).astype(np.float32), triangles.astype(np.uint32),
            np.stack([u, v], axis=-1).reshape(-1, 2).astype(np.float32))


def unlit_glb(vertices, triangles, uvs, texture):
    """A minimal binary glTF: one textured mesh that ignores lights. texture is an RGB uint8 array."""
    from PIL import Image

    picture = io.BytesIO()
    image = Image.fromarray(texture)
    if image.width > 8192:  # the texture limit every desktop GPU supports
        image = image.resize((8192, 4096), Image.Resampling.LANCZOS)
    image.save(picture, format="JPEG", quality=95, subsampling=0)
    parts = [vertices.tobytes(), uvs.tobytes(), triangles.tobytes(), picture.getvalue()]
    views, blob = [], b""
    for part, target in zip(parts, (34962, 34962, 34963, None)):
        view = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(part)}
        if target:
            view["target"] = target
        views.append(view)
        blob += part + b"\0" * (-len(part) % 4)
    document = {
        "asset": {"version": "2.0", "generator": "Arch Forge"},
        "extensionsUsed": ["KHR_materials_unlit"],
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "background"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "indices": 2, "material": 0}]}],
        "materials": [{"doubleSided": True, "extensions": {"KHR_materials_unlit": {}},
                       "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0}}],
        "textures": [{"source": 0, "sampler": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 33071}],
        "images": [{"bufferView": 3, "mimeType": "image/jpeg"}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(vertices), "type": "VEC3",
             "min": vertices.min(axis=0).tolist(), "max": vertices.max(axis=0).tolist()},
            {"bufferView": 1, "componentType": 5126, "count": len(uvs), "type": "VEC2"},
            {"bufferView": 2, "componentType": 5125, "count": int(triangles.size), "type": "SCALAR"},
        ],
        "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
    }
    text = json.dumps(document, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    return (struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob))
            + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + blob)


# --------------------------------------------------------------------- nodes

def _array(tensor):
    return tensor.detach().cpu().float().numpy()


class ArchForgePhotoScene:
    """Read the photo's camera from MoGe: field of view and tilt for the photo, the panorama, Pixal3D and the video."""

    CATEGORY = "ArchForge/3D"
    FUNCTION = "read"
    RETURN_TYPES = (SCENE_TYPE, "FLOAT", "FLOAT", "FLOAT", "STRING")
    RETURN_NAMES = ("scene", "photo_fov", "pixal3d_fov", "pitch_deg", "info")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "moge_geometry": ("MOGE_GEOMETRY", {"tooltip": "Run MoGe Inference on the full photo, not the crop."}),
                "subject_mask": ("MASK", {"tooltip": "The building, from Remove Background on the same photo."}),
                "pad_factor": ("FLOAT", {"default": 1.1, "min": 1.0, "max": 2.0, "step": 0.01,
                                         "tooltip": "Use the same number as on Crop Image to Mask."}),
                "ground": (["auto", "manual"], {"default": "auto",
                                                "tooltip": "auto reads the camera's tilt from the ground and the walls. "
                                                           "manual uses pitch_deg."}),
                "pitch_deg": ("FLOAT", {"default": -20.0, "min": -80.0, "max": 30.0, "step": 0.5,
                                        "tooltip": "Tilt of the photo's camera; -20 looks down 20 degrees. Also used "
                                                   "when auto finds no ground or walls."}),
            },
        }

    def read(self, moge_geometry, subject_mask, pad_factor, ground, pitch_deg):
        if "intrinsics" not in moge_geometry or "points" not in moge_geometry:
            raise ValueError("Photo Scene needs Run MoGe Inference on the photo, not the panorama version.")
        points = _array(moge_geometry["points"][0])
        normals = _array(moge_geometry["normal"][0]) if "normal" in moge_geometry else None
        mask = _array(subject_mask if subject_mask.dim() == 2 else subject_mask[0])
        if mask.shape != points.shape[:2]:
            raise ValueError(f"The mask is {mask.shape[1]}x{mask.shape[0]} and MoGe's photo is {points.shape[1]}x"
                             f"{points.shape[0]}. Make both from the same full photo.")
        scene = build_scene(points, normals, _array(moge_geometry["intrinsics"][0]), mask, pad_factor, ground,
                            pitch_deg)
        info = (f"Photo field of view {scene['photo_fov']:.1f}°, building crop {scene['crop_fov']:.1f}°, "
                f"camera tilt {scene['pitch_deg']:.1f}° ({scene['pitch_note']}).")
        logging.info("[Arch Forge] %s", info)
        return (scene, scene["photo_fov"], scene["crop_fov"], scene["pitch_deg"], info)


class ArchForgePlaceBuilding:
    """Level the Pixal3D mesh and give it the size and distance MoGe measured. Replaces Rotate Mesh."""

    CATEGORY = "ArchForge/3D"
    FUNCTION = "place"
    RETURN_TYPES = ("MESH", SCENE_TYPE, "STRING")
    RETURN_NAMES = ("mesh", "scene", "info")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mesh": ("MESH", {"tooltip": "The Pixal3D mesh, not rotated or scaled."}),
                "scene": (SCENE_TYPE,),
            },
        }

    def place(self, mesh, scene):
        import torch

        if len(mesh.vertices) != 1:
            raise ValueError("Place Building takes one building at a time.")
        vertices = mesh.vertices[0]
        if getattr(mesh, "vertex_counts", None) is not None:
            vertices = vertices[:int(mesh.vertex_counts[0])]
        rotation, scale, offset, facts = fit_building(_array(vertices).astype(np.float64), scene)

        def turn(tensor, move=False):
            matrix = torch.tensor(rotation, device=tensor.device, dtype=tensor.dtype)
            result = tensor.clone()
            result[..., :3] = tensor[..., :3] @ matrix.T  # a tangent's fourth value is its handedness
            if move:
                result = result * scale + torch.tensor(offset, device=tensor.device, dtype=tensor.dtype)
            return result

        def each(value, **options):
            if value is None:
                return None
            return [turn(item, **options) for item in value] if isinstance(value, list) else turn(value, **options)

        placed = copy.copy(mesh)
        placed.vertices = each(mesh.vertices, move=True)
        placed.normals = each(mesh.normals)
        placed.tangents = each(getattr(mesh, "tangents", None))
        size, camera = facts["size"], facts["camera"]
        info = (f"Building {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} m (width, height, depth), "
                f"{math.hypot(camera[0], camera[2]):.1f} m from the camera, which is {camera[1]:.1f} m above the "
                f"ground. Depth agreement: within {facts['depth_spread']:.0%}.")
        logging.info("[Arch Forge] %s", info)
        return (placed, {**scene, **facts}, info)


class ArchForgeSceneBackground:
    """Turn the panorama into geometry around the building, so the background moves with the camera."""

    CATEGORY = "ArchForge/3D"
    FUNCTION = "build"
    RETURN_TYPES = ("FILE_3D_GLB", "STRING")
    RETURN_NAMES = ("background_3d", "info")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "panorama": ("IMAGE", {"tooltip": "The finished 2:1 panorama, built around the same photo."}),
                "scene": (SCENE_TYPE, {"tooltip": "From Place Building."}),
                "clear_radius": ("FLOAT", {"default": 1.8, "min": 1.0, "max": 5.0, "step": 0.1,
                                           "tooltip": "Space kept free for the camera, in photo-camera distances. "
                                                      "Nearer objects move out to its edge."}),
                "dome_radius": ("FLOAT", {"default": 8.0, "min": 3.0, "max": 40.0, "step": 0.5,
                                          "tooltip": "Distance of the sky and horizon, in photo-camera distances. "
                                                     "Smaller gives a stronger parallax."}),
            },
            "optional": {
                "panorama_geometry": ("MOGE_GEOMETRY", {"tooltip": "Run MoGe Panorama Inference on the panorama. "
                                                                   "Without it: a flat ground and a dome."}),
            },
        }

    def build(self, panorama, scene, clear_radius, dome_radius, panorama_geometry=None):
        from comfy_api.latest import Types

        if not scene.get("placed"):
            raise ValueError("Connect the scene output of Place Building, not of Photo Scene.")
        height, width = panorama.shape[1:3]
        if width != height * 2:
            raise ValueError("The panorama must be 2:1 (width = 2 x height).")
        if dome_radius <= clear_radius:
            raise ValueError("dome_radius must be larger than clear_radius.")
        distance = known = None
        info = "Flat ground and dome."
        if panorama_geometry is not None:
            if "intrinsics" in panorama_geometry:
                raise ValueError("panorama_geometry needs Run MoGe Panorama Inference, not the photo version.")
            distance = _array(panorama_geometry["depth"][0])
            known = panorama_geometry["mask"][0].detach().cpu().numpy() > 0
            distance = np.where(known, distance, np.nan)
            scale, source = panorama_scale(distance, scene)
            distance = distance * scale
            info = f"Depth-displaced surroundings, scaled to {source}."
        shell = background_shell(scene, distance, known, clear_radius, dome_radius)
        texture = (_array(panorama[0, :, :, :3]).clip(0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
        logging.info("[Arch Forge] %s", info)
        return (Types.File3D(io.BytesIO(unlit_glb(*shell, texture)), "glb"), info)


NODE_CLASS_MAPPINGS = {
    "ArchForgePhotoScene": ArchForgePhotoScene,
    "ArchForgePlaceBuilding": ArchForgePlaceBuilding,
    "ArchForgeSceneBackground": ArchForgeSceneBackground,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "ArchForgePhotoScene": "Arch Forge Photo Scene (MoGe)",
    "ArchForgePlaceBuilding": "Arch Forge Place Building (3D)",
    "ArchForgeSceneBackground": "Arch Forge Scene Background (3D)",
}
