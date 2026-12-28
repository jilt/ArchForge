"""Adds a glow (emissive) texture to a textured mesh, so neon and lit windows shine in the 3D viewer and the video.

Image-to-3D models such as Pixal3D bake lights as plain colour and have no emissive channel. This node picks the
bright, saturated areas of the base colour instead. It runs on the CPU and loads no model.
"""
import copy

import torch


def _smoothstep(value, centre, softness):
    low = centre - softness
    t = ((value - low) / max(2.0 * softness, 1e-6)).clamp(0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def glow_mask(rgb, brightness_threshold, saturation_threshold, softness, colours):
    """rgb: (..., 3) in 0-1. Returns how strongly each pixel glows, (..., 1) in 0-1."""
    high = rgb.amax(dim=-1, keepdim=True)
    low = rgb.amin(dim=-1, keepdim=True)
    spread = high - low
    mask = _smoothstep(high, brightness_threshold, softness)
    mask = mask * _smoothstep(spread / high.clamp_min(1e-6), saturation_threshold, softness)
    if colours == "warm":
        # Red to yellow means red >= green >= blue. Fade out towards pink and green.
        red, green, blue = rgb[..., 0:1], rgb[..., 1:2], rgb[..., 2:3]
        step = 0.15 * spread.clamp_min(1e-6)
        mask = mask * ((green - blue) / step).clamp(0.0, 1.0) * (1.0 - (green - red) / step).clamp(0.0, 1.0)
    return mask


class ArchForgeEmissiveTexture:
    CATEGORY = "ArchForge/3D"
    FUNCTION = "add_glow"
    RETURN_TYPES = ("MESH", "IMAGE")
    RETURN_NAMES = ("mesh", "emissive_map")

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "mesh": ("MESH", {"tooltip": "A textured mesh, from Apply Texture to Mesh."}),
                "strength": ("FLOAT", {"default": 3.0, "min": 0.0, "max": 20.0, "step": 0.1,
                                       "tooltip": "Brightness of the glow. 0 turns it off. Bloom needs more than 1."}),
                "brightness_threshold": ("FLOAT", {"default": 0.55, "min": 0.0, "max": 1.0, "step": 0.01,
                                                   "tooltip": "Raise it if surfaces glow that should not."}),
                "saturation_threshold": ("FLOAT", {"default": 0.4, "min": 0.0, "max": 1.0, "step": 0.01,
                                                   "tooltip": "Keeps white and grey surfaces from glowing."}),
                "softness": ("FLOAT", {"default": 0.1, "min": 0.0, "max": 0.5, "step": 0.01}),
                "colours": (["all", "warm"], {"default": "all",
                                              "tooltip": "warm: only red to yellow, such as lit windows."}),
            },
        }

    def add_glow(self, mesh, strength, brightness_threshold, saturation_threshold, softness, colours):
        texture = getattr(mesh, "texture", None)
        if texture is None:
            raise ValueError("Arch Forge Emissive Texture needs a textured mesh. Connect the output of "
                             "'Apply Texture to Mesh'.")
        if not hasattr(mesh, "emissive"):
            raise RuntimeError("This ComfyUI version cannot store emissive textures. Update ComfyUI.")
        base = texture[..., :3].detach().float().cpu().clamp(0.0, 1.0)
        if strength <= 0.0:
            return (mesh, torch.zeros_like(base))
        emissive = base * glow_mask(base, brightness_threshold, saturation_threshold, softness, colours)

        out = copy.copy(mesh)
        out.emissive = emissive
        out.material = {**(getattr(mesh, "material", None) or {}),
                        "emissive_factor": [1.0, 1.0, 1.0], "emissive_strength": float(strength)}
        return (out, emissive)


NODE_CLASS_MAPPINGS = {"ArchForgeEmissiveTexture": ArchForgeEmissiveTexture}
NODE_DISPLAY_NAME_MAPPINGS = {"ArchForgeEmissiveTexture": "Arch Forge Emissive Texture (Glow)"}
