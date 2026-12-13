"""Equirectangular 360° seam-fix and circular VAE decode nodes for Arch Forge."""
import math
import torch


class ArchForgeCircularVAEDecode:
    """Decode a 2:1 equirectangular latent with horizontal circular wrap padding."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "samples": ("LATENT",),
                "vae": ("VAE",),
                "pad_latent_cols": ("INT", {"default": 16, "min": 0, "max": 64, "step": 2}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "decode"
    CATEGORY = "ArchForge/360"

    def decode(self, samples, vae, pad_latent_cols):
        latent = samples["samples"]
        w_lat = latent.shape[-1]
        pad = min(int(pad_latent_cols), w_lat // 2)

        if pad > 0:
            padded = torch.cat([latent[..., -pad:], latent, latent[..., :pad]], dim=-1)
        else:
            padded = latent

        decoded = vae.decode(padded)
        if decoded.ndim == 5:
            decoded = decoded.reshape(-1, decoded.shape[-3], decoded.shape[-2], decoded.shape[-1])

        if pad > 0:
            scale_x = decoded.shape[2] / padded.shape[-1]
            crop_px = int(round(pad * scale_x))
            if crop_px > 0 and decoded.shape[2] > 2 * crop_px:
                decoded = decoded[:, :, crop_px:-crop_px, :]

        return (decoded.clamp(0.0, 1.0),)


class ArchForgeEquirectSeamFix:
    """Fix or prepare the horizontal wrap seam on 2:1 equirectangular 360° images."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "mode": (["feather_blend", "roll_50_for_inpaint", "unroll_50"], {"default": "feather_blend"}),
                "seam_width_px": ("INT", {"default": 32, "min": 4, "max": 256, "step": 2}),
                "feather_px": ("INT", {"default": 16, "min": 0, "max": 128, "step": 2}),
            }
        }

    RETURN_TYPES = ("IMAGE", "MASK")
    RETURN_NAMES = ("image", "seam_mask")
    FUNCTION = "process"
    CATEGORY = "ArchForge/360"

    def process(self, image, mode, seam_width_px, feather_px):
        b, h, w, c = image.shape
        half_w = w // 2
        empty_mask = torch.zeros((b, h, w), dtype=torch.float32, device=image.device)

        if mode == "unroll_50":
            return (torch.roll(image, shifts=-half_w, dims=2), empty_mask)

        rolled = torch.roll(image, shifts=half_w, dims=2)

        if mode == "roll_50_for_inpaint":
            mask_1d = torch.zeros(w, dtype=torch.float32, device=image.device)
            half_core = max(1, int(seam_width_px) // 2)
            feather = max(0, int(feather_px))
            c0 = max(0, half_w - half_core)
            c1 = min(w, half_w + half_core)
            mask_1d[c0:c1] = 1.0
            if feather > 0:
                l0 = max(0, c0 - feather)
                if c0 > l0:
                    t = torch.linspace(0.0, 1.0, c0 - l0, device=image.device)
                    mask_1d[l0:c0] = 0.5 - 0.5 * torch.cos(t * math.pi)
                r1 = min(w, c1 + feather)
                if r1 > c1:
                    t = torch.linspace(1.0, 0.0, r1 - c1, device=image.device)
                    mask_1d[c1:r1] = 0.5 - 0.5 * torch.cos(t * math.pi)
            mask = mask_1d.view(1, 1, w).expand(b, h, w).contiguous()
            return (rolled, mask)

        # mode == "feather_blend": smooth edge-discontinuity removal across the wrap border
        half_blend = min(max(2, int(seam_width_px) // 2), half_w - 1)
        left_edge = rolled[:, :, half_w - 1 : half_w, :]
        right_edge = rolled[:, :, half_w : half_w + 1, :]
        delta = right_edge - left_edge

        ramp_left = torch.linspace(0.0, 0.5, half_blend, device=image.device, dtype=image.dtype)
        ramp_left = 0.25 - 0.25 * torch.cos(ramp_left * 2.0 * math.pi)
        ramp_right = torch.linspace(0.5, 0.0, half_blend, device=image.device, dtype=image.dtype)
        ramp_right = 0.25 - 0.25 * torch.cos(ramp_right * 2.0 * math.pi)

        out = rolled.clone()
        out[:, :, half_w - half_blend : half_w, :] += delta * ramp_left.view(1, 1, half_blend, 1)
        out[:, :, half_w : half_w + half_blend, :] -= delta * ramp_right.view(1, 1, half_blend, 1)

        unrolled = torch.roll(out, shifts=-half_w, dims=2).clamp(0.0, 1.0)
        return (unrolled, empty_mask)


NODE_CLASS_MAPPINGS = {
    "ArchForgeCircularVAEDecode": ArchForgeCircularVAEDecode,
    "ArchForgeEquirectSeamFix": ArchForgeEquirectSeamFix,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ArchForgeCircularVAEDecode": "Arch Forge Circular VAE Decode (360°)",
    "ArchForgeEquirectSeamFix": "Arch Forge Equirectangular Seam Fix (360°)",
}
