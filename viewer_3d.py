"""Interactive Three.js 3D Viewer node for Arch Forge (360° slices, equirect, and GLB)."""
import json
import os
import shutil
import uuid

import numpy as np
from PIL import Image
import folder_paths

from .camera_path import parse_camera_path
from .model_source import MODEL_3D_TYPES, check_background, find_model_path, save_model_3d


def _save_temp_png(tensor_hwc, prefix: str) -> str:
    arr = (tensor_hwc.detach().cpu().numpy().clip(0.0, 1.0) * 255.0).astype(np.uint8)
    filename = f"{prefix}_{uuid.uuid4().hex[:8]}.png"
    out_path = os.path.join(folder_paths.get_temp_directory(), filename)
    Image.fromarray(arr).save(out_path, compress_level=1)
    return filename


class ArchForge3DViewer:
    """Interactive Three.js 3D viewport inside ComfyUI for 360° sliced views, equirect panoramas, and GLB meshes."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "views": ("IMAGE",),
                "camera_json": ("STRING", {"forceInput": True}),
                "equirect_image": ("IMAGE",),
                "glb_path": ("STRING", {"default": "", "multiline": False}),
                "model_3d": (MODEL_3D_TYPES,),
                "camera_path": ("STRING", {"forceInput": True}),
                "background_3d": (MODEL_3D_TYPES, {"tooltip": "From Scene Background. Shown in place of the flat sky."}),
            },
        }

    RETURN_TYPES = ()
    FUNCTION = "preview"
    OUTPUT_NODE = True
    CATEGORY = "ArchForge/360"

    def preview(self, views=None, camera_json="", equirect_image=None, glb_path="", model_3d=None,
                camera_path="", background_3d=None):
        payload = {
            "views": [],
            "camera_meta": None,
            "equirect": None,
            "glb": None,
            "background": None,
            "camera_path": parse_camera_path(camera_path) if camera_path else None,
        }

        check_background(background_3d, payload["camera_path"])
        if background_3d is not None:
            base = os.path.join(folder_paths.get_temp_directory(), f"af3d_background_{uuid.uuid4().hex[:8]}")
            payload["background"] = os.path.basename(save_model_3d(background_3d, base))

        if views is not None:
            for idx in range(views.shape[0]):
                fname = _save_temp_png(views[idx, :, :, :3], f"af3d_view_{idx}")
                payload["views"].append(fname)

        if camera_json:
            try:
                payload["camera_meta"] = json.loads(camera_json)
            except Exception:
                payload["camera_meta"] = None

        if equirect_image is not None and equirect_image.shape[0] > 0:
            payload["equirect"] = _save_temp_png(equirect_image[0, :, :, :3], "af3d_equirect")

        glb_path = find_model_path(glb_path)
        if model_3d is not None:
            base = os.path.join(folder_paths.get_temp_directory(), f"af3d_mesh_{uuid.uuid4().hex[:8]}")
            payload["glb"] = os.path.basename(save_model_3d(model_3d, base))
        elif glb_path:
            ext = os.path.splitext(glb_path)[1].lower() or ".glb"
            fname = f"af3d_mesh_{uuid.uuid4().hex[:8]}{ext}"
            dst = os.path.join(folder_paths.get_temp_directory(), fname)
            shutil.copy2(glb_path, dst)
            payload["glb"] = fname

        return {"ui": {"archforge_3d": [payload]}}


NODE_CLASS_MAPPINGS = {
    "ArchForge3DViewer": ArchForge3DViewer,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ArchForge3DViewer": "Arch Forge 3D Viewer (360° / GLB)",
}
