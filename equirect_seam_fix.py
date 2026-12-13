"""360° Equirectangular seam-fix and circular VAE decode nodes for Arch Forge."""
import torch


class ArchForgeCircularVAEDecode:
    """Decode a 2:1 equirectangular latent with horizontal circular wrap padding to remove VAE border seams."""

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

    def decode(self, samples, vae, pad_latent_cols=16):
        lat = samples["samples"]
        w_lat = lat.shape[-1]
        pad = min(int(pad_latent_cols), w_lat // 2)

        if pad > 0:
            padded = torch.cat([lat[..., -pad:], lat, lat[..., :pad]], dim=-1)
        else:
            padded = lat

        decoded = vae.decode(padded)
        if pad > 0:
            scale = decoded.shape[2] // padded.shape[-1]
            crop = pad * scale
            decoded = decoded[:, :, crop:-crop, :]

        return (decoded,)


class ArchForgeEquirectSeamFix:
    """Fix or prepare the horizontal wrap seam of a 2:1 equirectangular 360° image."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "mode": (["feather_blend", "roll_50_for_inpaint", "unroll_50"], {"default": "feather_blend"}),
                "seam_width_px": ("INT", {"default": 32, "min": 2, "max": 256, "step": 2}),
            }
        }

    RETURN_TYPES = ("IMAGE", "MASK")
    RETURN_NAMES = ("image", "seam_mask")
    FUNCTION = "process"
    CATEGORY = "ArchForge/360"

    def process(self, image, mode="feather_blend", seam_width_px=32):
        b, h, w, c = image.shape
        half = w // 2
        sw = max(1, min(int(seam_width_px), w // 4))

        if mode == "roll_50_for_inpaint":
            rolled = torch.roll(image, shifts=half, dims=2)
            mask = torch.zeros((b, h, w), dtype=image.dtype, device=image.device)
            mask[:, :, half - sw : half + sw] = 1.0
            return (rolled, mask)

        if mode == "unroll_50":
            unrolled = torch.roll(image, shifts=-half, dims=2)
            mask = torch.zeros((b, h, w), dtype=image.dtype, device=image.device)
            return (unrolled, mask)

        # feather_blend: both edges meet at exact 50/50 midpoint and ramp smoothly to 100% native inward
        out = image.clone()
        left_strip = image[:, :, :sw, :]
        right_strip = image[:, :, -sw:, :]
        alpha_left = torch.linspace(0.5, 1.0, steps=sw, device=image.device, dtype=image.dtype).view(1, 1, sw, 1)
        alpha_right = torch.linspace(1.0, 0.5, steps=sw, device=image.device, dtype=image.dtype).view(1, 1, sw, 1)

        out[:, :, :sw, :] = left_strip * alpha_left + torch.flip(right_strip, dims=[2]) * (1.0 - alpha_left)
        out[:, :, -sw:, :] = right_strip * alpha_right + torch.flip(left_strip, dims=[2]) * (1.0 - alpha_right)

        mask = torch.zeros((b, h, w), dtype=image.dtype, device=image.device)
        return (out, mask)


NODE_CLASS_MAPPINGS = {
    "ArchForgeCircularVAEDecode": ArchForgeCircularVAEDecode,
    "ArchForgeEquirectSeamFix": ArchForgeEquirectSeamFix,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ArchForgeCircularVAEDecode": "Arch Forge Circular VAE Decode (360°)",
    "ArchForgeEquirectSeamFix": "Arch Forge Equirectangular Seam Fix (360°)",
}
