"""Equirectangular 360° to perspective / cubemap slicer node for Arch Forge."""
import json
import math
import torch
import torch.nn.functional as F


def _rotation_matrix(yaw_deg: float, pitch_deg: float, device, dtype):
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    # Camera space: +Z forward, +X right, +Y up
    # World space: +Z front (yaw=0), +X right (yaw=90), +Y up (pitch=+90)
    r_pitch = torch.tensor(
        [[1.0, 0.0, 0.0], [0.0, cp, sp], [0.0, -sp, cp]],
        device=device,
        dtype=dtype,
    )
    r_yaw = torch.tensor(
        [[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]],
        device=device,
        dtype=dtype,
    )
    return r_yaw @ r_pitch


def _sample_perspective(equirect_nchw, yaw_deg: float, pitch_deg: float, fov_deg: float, size: int):
    device = equirect_nchw.device
    dtype = equirect_nchw.dtype

    f = 0.5 * size / math.tan(math.radians(fov_deg) * 0.5)
    coords = torch.arange(size, device=device, dtype=dtype) + 0.5 - 0.5 * size
    grid_y, grid_x = torch.meshgrid(-coords, coords, indexing="ij")  # +Y up, +X right
    grid_z = torch.full_like(grid_x, f)

    dirs = torch.stack([grid_x, grid_y, grid_z], dim=-1)
    dirs = dirs / torch.linalg.norm(dirs, dim=-1, keepdim=True).clamp_min(1e-8)

    rot = _rotation_matrix(yaw_deg, pitch_deg, device, dtype)
    world = dirs @ rot.T

    lon = torch.atan2(world[..., 0], world[..., 2])  # [-pi, pi]
    lat = torch.asin(world[..., 1].clamp(-1.0, 1.0))  # [-pi/2, pi/2]

    u = lon / math.pi  # [-1, 1]
    v = -lat / (0.5 * math.pi)  # [-1, 1], top = -1

    # Horizontal wrap padding of 1 px on each side avoids border seam in bilinear sampling
    padded = torch.cat([equirect_nchw[..., -1:], equirect_nchw, equirect_nchw[..., :1]], dim=-1)
    w_orig = equirect_nchw.shape[-1]
    u_padded = u * (w_orig / (w_orig + 2.0))

    grid = torch.stack([u_padded, v], dim=-1).unsqueeze(0)
    sampled = F.grid_sample(padded, grid, mode="bilinear", padding_mode="border", align_corners=False)
    return sampled


class ArchForgeEquirectSlicer:
    """Slice a 2:1 equirectangular 360° image into distortion-free perspective views."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "preset": (["cubemap_6", "ring_4", "ring_6", "ring_8"], {"default": "cubemap_6"}),
                "face_size": ("INT", {"default": 1024, "min": 256, "max": 2048, "step": 64}),
                "fov_deg": ("FLOAT", {"default": 90.0, "min": 30.0, "max": 120.0, "step": 1.0}),
                "pitch_deg": ("FLOAT", {"default": 0.0, "min": -45.0, "max": 45.0, "step": 1.0}),
                "yaw_offset_deg": ("FLOAT", {"default": 0.0, "min": -180.0, "max": 180.0, "step": 1.0}),
            }
        }

    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("views", "camera_json")
    FUNCTION = "slice"
    CATEGORY = "ArchForge/360"

    def slice(self, image, preset, face_size, fov_deg, pitch_deg, yaw_offset_deg):
        # Use first image in batch as the source panorama
        src = image[0:1, :, :, :3].permute(0, 3, 1, 2).contiguous().float()
        size = int(face_size)

        if preset == "cubemap_6":
            specs = [
                ("front", yaw_offset_deg + 0.0, 0.0, 90.0),
                ("right", yaw_offset_deg + 90.0, 0.0, 90.0),
                ("back", yaw_offset_deg + 180.0, 0.0, 90.0),
                ("left", yaw_offset_deg - 90.0, 0.0, 90.0),
                ("up", yaw_offset_deg + 0.0, 90.0, 90.0),
                ("down", yaw_offset_deg + 0.0, -90.0, 90.0),
            ]
        else:
            count = int(preset.split("_")[1])
            step = 360.0 / count
            specs = [
                (f"view_{i}", yaw_offset_deg + i * step, float(pitch_deg), float(fov_deg))
                for i in range(count)
            ]

        views = []
        meta = []
        for name, yaw, pitch, fov in specs:
            v = _sample_perspective(src, yaw, pitch, fov, size)
            views.append(v[0].permute(1, 2, 0))
            meta.append(
                {
                    "name": name,
                    "yaw_deg": ((yaw + 180.0) % 360.0) - 180.0,
                    "pitch_deg": pitch,
                    "fov_deg": fov,
                    "width": size,
                    "height": size,
                }
            )

        out_batch = torch.stack(views, dim=0).clamp(0.0, 1.0)
        return (out_batch, json.dumps({"preset": preset, "views": meta}, indent=2))


NODE_CLASS_MAPPINGS = {
    "ArchForgeEquirectSlicer": ArchForgeEquirectSlicer,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ArchForgeEquirectSlicer": "Arch Forge Equirectangular Slicer (360°)",
}
