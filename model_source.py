"""Shared 3D model input handling for the Arch Forge viewer and video renderer."""
import os

import folder_paths

# Accepts the outputs of ComfyUI's Mesh to File3D / Load 3D nodes.
MODEL_3D_TYPES = "FILE_3D_GLB,FILE_3D_GLTF,FILE_3D"
MODEL_EXTENSIONS = (".glb", ".gltf")


def find_model_path(glb_path):
    """Resolve an absolute path, or one relative to ComfyUI's output, input or temp folder. None if not found."""
    text = (glb_path or "").strip().strip('"')
    if not text:
        return None
    if os.path.isabs(text):
        return text if os.path.isfile(text) else None
    for base in (folder_paths.get_output_directory(), folder_paths.get_input_directory(),
                 folder_paths.get_temp_directory()):
        candidate = os.path.join(base, text)
        if os.path.isfile(candidate):
            return candidate
    return None


def check_background(background_3d, path):
    """The background geometry only lines up with a camera path made in the same scene."""
    if background_3d is not None and (path or {}).get("space") != "scene":
        raise ValueError("background_3d needs a camera path from the same scene: connect the scene output of Place "
                         "Building to Camera Path, and camera_path to this node.")


def save_model_3d(model_3d, dest_without_ext):
    """Write a ComfyUI File3D to disk as a .glb/.gltf and return the path."""
    ext = "." + (getattr(model_3d, "format", "") or "glb").lower().lstrip(".")
    if ext not in MODEL_EXTENSIONS:
        raise ValueError(f"Arch Forge 3D nodes read GLB/glTF, got '{ext}'. Convert the model to GLB first.")
    return model_3d.save_to(dest_without_ext + ext)
