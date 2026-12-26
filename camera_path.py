"""Camera path node for Arch Forge: one path drives both the Three.js viewer and the video renderer.

Paths live in the normalized model space both of them use: the model is centred on the origin and scaled so its
longest side is 2 units, +Y up. Every frame is baked, so preview and video cannot drift apart.
"""
import json
import math

PATH_VERSION = 1
MAX_FRAMES = 3600
FIT_RADIUS = 1.25  # framing radius of a model whose longest side is 2

RESOLUTIONS = {
    "1280x720 (16:9)": (1280, 720),
    "1920x1080 (16:9)": (1920, 1080),
    "2560x1440 (16:9)": (2560, 1440),
    "3840x2160 (16:9)": (3840, 2160),
    "1080x1080 (1:1)": (1080, 1080),
    "1080x1350 (4:5)": (1080, 1350),
    "1080x1920 (9:16)": (1080, 1920),
}
MOVES = ["orbit", "arc", "dolly_in", "crane_up", "hero_reveal", "flythrough"]


def _lerp(a, b, t):
    return a + (b - a) * t


def _smooth(t):
    return t * t * (3.0 - 2.0 * t)


def _orbit_position(azimuth_deg, elevation_deg, distance, target_y):
    # Azimuth 0 looks at the model's front (+Z); below 89 degrees the camera never aligns with the up axis.
    az = math.radians(azimuth_deg)
    el = math.radians(max(-85.0, min(85.0, elevation_deg)))
    return (
        distance * math.cos(el) * math.sin(az),
        target_y + distance * math.sin(el),
        distance * math.cos(el) * math.cos(az),
    )


def build_camera_path(move, width, height, seconds, fps, fov_deg, distance, elevation_deg, start_azimuth_deg,
                      sweep_deg, look_at_height, reverse=False):
    if move not in MOVES:
        raise ValueError(f"Unknown camera move: {move}")
    count = max(2, int(round(seconds * fps)))
    if count > MAX_FRAMES:
        raise ValueError(f"Camera path has {count} frames; the limit is {MAX_FRAMES}. Lower seconds or fps.")

    # Fit the model to the narrower field of view so portrait formats are framed too.
    v_half = math.radians(fov_deg) * 0.5
    h_half = math.atan(math.tan(v_half) * width / height)
    dist = FIT_RADIUS / math.sin(min(v_half, h_half)) * distance

    # A full-turn orbit leaves out the duplicate last frame, so the clip loops without a hitch.
    loop = move == "orbit" and abs(sweep_deg) > 0 and abs(sweep_deg) % 360 < 1e-6
    frames = []
    for i in range(count):
        t = i / count if loop else i / (count - 1)
        s = _smooth(t)
        target = (0.0, look_at_height, 0.0)
        if move == "orbit":
            pos = _orbit_position(start_azimuth_deg + sweep_deg * t, elevation_deg, dist, look_at_height)
        elif move == "arc":
            sweep = max(-180.0, min(180.0, sweep_deg))
            pos = _orbit_position(start_azimuth_deg + sweep * (s - 0.5), elevation_deg, dist, look_at_height)
        elif move == "dolly_in":
            pos = _orbit_position(start_azimuth_deg, elevation_deg, dist * _lerp(1.6, 0.85, s), look_at_height)
        elif move == "crane_up":
            pos = _orbit_position(start_azimuth_deg, _lerp(3.0, elevation_deg + 25.0, s), dist, look_at_height)
        elif move == "hero_reveal":
            sweep = max(-180.0, min(180.0, sweep_deg))
            pos = _orbit_position(
                start_azimuth_deg - sweep * (1.0 - s),
                _lerp(min(80.0, elevation_deg + 30.0), elevation_deg, s),
                dist * _lerp(1.7, 1.0, s),
                look_at_height,
            )
        else:  # flythrough: straight through the model at look_at_height
            az = math.radians(start_azimuth_deg)
            along = _lerp(1.6, -0.9, s)
            pos = (math.sin(az) * along, look_at_height, math.cos(az) * along)
            target = (pos[0] - math.sin(az), look_at_height, pos[2] - math.cos(az))
        frames.append([round(v, 5) for v in (*pos, *target)])

    if reverse:
        frames.reverse()
    return {
        "version": PATH_VERSION,
        "move": move,
        "width": int(width),
        "height": int(height),
        "fps": int(fps),
        "fov_deg": float(fov_deg),
        "loop": loop,
        "frames": frames,
    }


def parse_camera_path(text):
    """Parse and validate a camera_path string, so a mis-wired input fails here with a readable message."""
    hint = "Connect the camera_path output of 'Arch Forge Camera Path'."
    try:
        path = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"camera_path is not valid JSON. {hint}") from exc
    if not isinstance(path, dict) or path.get("version") != PATH_VERSION:
        raise ValueError(f"camera_path is not an Arch Forge camera path. {hint}")
    try:
        frames = [[float(v) for v in frame] for frame in path["frames"]]
        result = {
            **path,
            "width": int(path["width"]),
            "height": int(path["height"]),
            "fps": int(path["fps"]),
            "fov_deg": float(path["fov_deg"]),
            "frames": frames,
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"camera_path is incomplete or damaged. {hint}") from exc
    if not 1 <= len(frames) <= MAX_FRAMES:
        raise ValueError(f"camera_path must have 1 to {MAX_FRAMES} frames, got {len(frames)}.")
    if any(len(f) != 6 or not all(math.isfinite(v) for v in f) for f in frames):
        raise ValueError("Every camera_path frame needs 6 finite numbers: position xyz, target xyz.")
    if not (16 <= result["width"] <= 4096 and 16 <= result["height"] <= 4096):
        raise ValueError("camera_path width and height must be between 16 and 4096.")
    if result["width"] % 2 or result["height"] % 2:
        raise ValueError("camera_path width and height must be even for H.264 video.")
    if not (1 <= result["fps"] <= 120 and 1.0 <= result["fov_deg"] <= 150.0):
        raise ValueError("camera_path fps must be 1-120 and fov_deg 1-150.")
    return result


class ArchForgeCameraPath:
    """Design a presentation camera move for the 3D viewer and the video renderer."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "move": (MOVES, {"default": "orbit"}),
                "resolution": (list(RESOLUTIONS), {"default": "1920x1080 (16:9)"}),
                "seconds": ("FLOAT", {"default": 8.0, "min": 0.5, "max": 120.0, "step": 0.5}),
                "fps": ("INT", {"default": 24, "min": 12, "max": 60}),
                "fov_deg": ("FLOAT", {"default": 35.0, "min": 10.0, "max": 100.0, "step": 1.0,
                                      "tooltip": "Vertical field of view. 25-40 suits exteriors, 60-75 interiors."}),
                "distance": ("FLOAT", {"default": 1.0, "min": 0.2, "max": 4.0, "step": 0.05,
                                       "tooltip": "1.0 frames the whole model. Not used by flythrough."}),
                "elevation_deg": ("FLOAT", {"default": 18.0, "min": -30.0, "max": 85.0, "step": 1.0}),
                "start_azimuth_deg": ("FLOAT", {"default": 30.0, "min": -180.0, "max": 180.0, "step": 1.0,
                                                "tooltip": "0 faces the model's front."}),
                "sweep_deg": ("FLOAT", {"default": 360.0, "min": -720.0, "max": 720.0, "step": 5.0,
                                        "tooltip": "Rotation for orbit, arc and hero_reveal (the last two stop at "
                                                   "180). An orbit of 360 loops seamlessly."}),
                "look_at_height": ("FLOAT", {"default": 0.0, "min": -1.0, "max": 1.0, "step": 0.05,
                                             "tooltip": "0 is the model's centre. Camera height for flythrough."}),
                "reverse": ("BOOLEAN", {"default": False}),
            }
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("camera_path",)
    FUNCTION = "build"
    CATEGORY = "ArchForge/3D"

    def build(self, move, resolution, seconds, fps, fov_deg, distance, elevation_deg, start_azimuth_deg, sweep_deg,
              look_at_height, reverse):
        width, height = RESOLUTIONS[resolution]
        path = build_camera_path(move, width, height, seconds, fps, fov_deg, distance, elevation_deg,
                                 start_azimuth_deg, sweep_deg, look_at_height, reverse)
        return (json.dumps(path, separators=(",", ":")),)


NODE_CLASS_MAPPINGS = {"ArchForgeCameraPath": ArchForgeCameraPath}
NODE_DISPLAY_NAME_MAPPINGS = {"ArchForgeCameraPath": "Arch Forge Camera Path (3D)"}
