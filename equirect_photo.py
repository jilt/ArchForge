"""Places a perspective photo on the front of a 2:1 equirectangular panorama for Arch Forge.

The surroundings in the photo are kept. Its subject (the optional mask) and everything outside the
photo are marked for inpainting, so the 360° model continues the photo's own background.
"""
import math

import torch
import torch.nn.functional as F


def _project(width, height, yaw_deg, pitch_deg, fov_deg, photo_w, photo_h, device):
    """Return (px, py, valid) for every panorama pixel: the photo pixel it shows, and whether it shows one.

    Convention matches the 360° slicer: +Z is the front (yaw 0), +X is right (yaw 90), +Y is up.
    Equirectangular column W/2 is the front and row H/2 is the horizon.
    """
    lon = (torch.arange(width, device=device, dtype=torch.float32) + 0.5) / width * (2.0 * math.pi) - math.pi
    lat = math.pi / 2.0 - (torch.arange(height, device=device, dtype=torch.float32) + 0.5) / height * math.pi
    lon = lon.view(1, width) - math.radians(yaw_deg)
    lat = lat.view(height, 1)
    cos_lat = torch.cos(lat)
    dx = torch.sin(lon) * cos_lat
    dy = torch.sin(lat).expand(height, width)
    dz = torch.cos(lon) * cos_lat

    # Into the photo camera's frame. Positive pitch looks up, negative looks down.
    pitch = math.radians(pitch_deg)
    dy, dz = dy * math.cos(pitch) - dz * math.sin(pitch), dy * math.sin(pitch) + dz * math.cos(pitch)

    focal = (photo_w * 0.5) / math.tan(math.radians(fov_deg) * 0.5)
    in_front = dz > 1e-4
    safe_z = torch.where(in_front, dz, torch.ones_like(dz))
    px = photo_w * 0.5 + focal * dx / safe_z
    py = photo_h * 0.5 - focal * dy / safe_z
    valid = in_front & (px >= 0) & (px <= photo_w) & (py >= 0) & (py <= photo_h)
    return px, py, valid


def _sample(source_nchw, px, py, photo_w, photo_h):
    """Bilinear sample of a [B, C, H, W] tensor at photo pixel coordinates."""
    grid_x = px / photo_w * 2.0 - 1.0
    grid_y = py / photo_h * 2.0 - 1.0
    grid = torch.stack([grid_x, grid_y], dim=-1).unsqueeze(0).expand(source_nchw.shape[0], -1, -1, -1)
    return F.grid_sample(source_nchw, grid, mode="bilinear", padding_mode="border", align_corners=False)


class ArchForgePhotoToEquirect:
    CATEGORY = "ArchForge/360"
    FUNCTION = "place"
    RETURN_TYPES = ("IMAGE", "MASK")
    RETURN_NAMES = ("equirect_image", "inpaint_mask")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "width": ("INT", {"default": 2048, "min": 256, "max": 8192, "step": 16,
                                  "tooltip": "Panorama width. Use 2:1 with the height."}),
                "height": ("INT", {"default": 1024, "min": 128, "max": 4096, "step": 16}),
                "fov_deg": ("FLOAT", {"default": 60.0, "min": 10.0, "max": 120.0, "step": 1.0,
                                      "tooltip": "Horizontal field of view of the photo's camera. 60 to start."}),
                "yaw_deg": ("FLOAT", {"default": 0.0, "min": -180.0, "max": 180.0, "step": 1.0,
                                      "tooltip": "Direction the photo faces. 0 puts it at the front of the panorama."}),
                "mask_grow_px": ("INT", {"default": 24, "min": 0, "max": 256, "step": 1,
                                         "tooltip": "How far the repainted area reaches into the kept photo, around the "
                                                    "subject and along the photo's edges, in panorama pixels."}),
                "pitch_deg": ("FLOAT", {"default": 0.0, "min": -89.0, "max": 89.0, "step": 1.0,
                                        "tooltip": "Tilt of the photo's camera. -20 means it looks down 20 degrees. "
                                                   "It puts the photo's horizon on the panorama's horizon."}),
            },
            "optional": {
                "subject_mask": ("MASK", {"tooltip": "Subject mask of the photo, from Remove Background. Its area is repainted."}),
            },
        }

    def place(self, image, width, height, fov_deg, yaw_deg, mask_grow_px, pitch_deg=0.0,
              subject_mask=None):
        if width != height * 2:
            raise ValueError("The panorama must be 2:1 (width = 2 x height).")
        device = image.device
        batch, photo_h, photo_w = image.shape[0], image.shape[1], image.shape[2]
        photo = image[..., :3].movedim(-1, 1).float()

        px, py, valid = _project(width, height, yaw_deg, pitch_deg, fov_deg, photo_w, photo_h, device)

        if subject_mask is None:
            subject = torch.zeros(batch, 1, photo_h, photo_w, device=device)
        else:
            subject = subject_mask.float().to(device)
            if subject.dim() == 2:
                subject = subject.unsqueeze(0)
            subject = subject.unsqueeze(1)
            if subject.shape[-2:] != (photo_h, photo_w):
                subject = F.interpolate(subject, size=(photo_h, photo_w), mode="bilinear", align_corners=False)
            if subject.shape[0] != batch:
                subject = subject.expand(batch, -1, -1, -1)

        warped_photo = _sample(photo, px, py, photo_w, photo_h)
        warped_subject = _sample(subject, px, py, photo_w, photo_h)[:, 0]

        # Fill with grey only where nothing is kept, then repaint slightly further in. The VAE then never mixes
        # that grey into the photo pixels that stay.
        fill = ~valid.unsqueeze(0) | (warped_subject > 0.5)
        canvas = torch.where(fill.unsqueeze(1), torch.full_like(warped_photo, 0.5), warped_photo)
        repaint = fill.float().unsqueeze(1)
        if mask_grow_px > 0:
            repaint = F.max_pool2d(repaint, kernel_size=2 * mask_grow_px + 1, stride=1, padding=mask_grow_px)
        inpaint_mask = repaint[:, 0]
        return (canvas.movedim(1, -1).clamp(0.0, 1.0), inpaint_mask)


NODE_CLASS_MAPPINGS = {
    "ArchForgePhotoToEquirect": ArchForgePhotoToEquirect,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ArchForgePhotoToEquirect": "Arch Forge Photo to 360° Panorama",
}
