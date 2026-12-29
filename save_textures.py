"""Saves the textures stored inside a GLB or glTF model as separate PNG files."""
import base64
import io
import json
import logging
import os
import re
import struct
import tempfile
from urllib.parse import unquote

from PIL import Image

import folder_paths

from .model_source import MODEL_3D_TYPES, MODEL_EXTENSIONS, find_model_path, save_model_3d

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def read_gltf(path):
    """The glTF document, and the binary chunk of a GLB (None for a .gltf file)."""
    with open(path, "rb") as file:
        data = file.read()
    if data[:4] != b"glTF":
        return json.loads(data.decode("utf-8-sig")), None
    document, binary, at = None, None, 12
    while at + 8 <= len(data):
        length, kind = struct.unpack_from("<II", data, at)
        chunk = data[at + 8:at + 8 + length]
        if kind == 0x4E4F534A:
            document = json.loads(chunk)
        elif kind == 0x004E4942 and binary is None:
            binary = chunk
        at += 8 + length
    if document is None:
        raise ValueError("This GLB file is damaged: it has no model description.")
    return document, binary


def _read_uri(uri, folder):
    if uri.startswith("data:"):
        return base64.b64decode(uri.split(",", 1)[1])
    path = os.path.join(folder, unquote(uri))
    if not os.path.isfile(path):
        raise ValueError(f"The model keeps a texture in another file, which was not found: {uri}. "
                         "Use glb_path with the original file, or a GLB.")
    with open(path, "rb") as file:
        return file.read()


def _image_bytes(document, binary, index, folder):
    image = document["images"][index]
    if "uri" in image:
        return _read_uri(image["uri"], folder)
    view = document["bufferViews"][image["bufferView"]]
    buffer = document["buffers"][view["buffer"]]
    data = _read_uri(buffer["uri"], folder) if "uri" in buffer else binary
    start = view.get("byteOffset", 0)
    return data[start:start + view["byteLength"]]


def _texture_slots(node):
    """Every texture a material uses, including those of glTF extensions, as (slot name, texture index)."""
    for key, value in node.items():
        if not isinstance(value, dict):
            continue
        if key.endswith("Texture") and "index" in value:
            yield re.sub(r"(?<!^)(?=[A-Z])", "_", key[:-len("Texture")]).lower(), value["index"]
        else:
            yield from _texture_slots(value)


def _image_index(texture):
    """WebP and other formats can be listed in an extension; that one is the original."""
    for extension in (texture.get("extensions") or {}).values():
        if "source" in extension:
            return extension["source"]
    return texture.get("source")


def _label(slots):
    if "metallic_roughness" in slots and "occlusion" in slots:
        slots = ["occlusion_roughness_metallic"] + [s for s in slots if s not in ("metallic_roughness", "occlusion")]
    return "_".join(slots)


def extract_textures(path):
    """The model's textures as [(name, PNG bytes)]. An image used more than once is listed once."""
    document, binary = read_gltf(path)
    materials = document.get("materials", [])
    users = {}
    for number, material in enumerate(materials):
        for slot, texture in _texture_slots(material):
            index = _image_index(document["textures"][texture])
            if index is not None:
                slots = users.setdefault(index, (number, []))[1]
                if slot not in slots:
                    slots.append(slot)

    found, taken = [], set()
    for index, (number, slots) in users.items():
        name = _label(slots)
        if len(materials) > 1:
            title = re.sub(r"[^\w-]+", "-", materials[number].get("name") or "").strip("-")[:40]
            name = f"{title or f'material{number + 1}'}_{name}"
        if name.lower() in taken:
            name = f"{name}_{index + 1}"
        taken.add(name.lower())

        data = _image_bytes(document, binary, index, os.path.dirname(path))
        if not data.startswith(PNG_SIGNATURE):
            try:
                converted = io.BytesIO()
                with Image.open(io.BytesIO(data)) as image:
                    image.save(converted, format="PNG", compress_level=4)
                data = converted.getvalue()
            except OSError:  # KTX2, for example
                logging.warning(f"[Arch Forge] Save Textures: skipped {name}, its image format cannot be read.")
                continue
        found.append((name, data))
    return found


class ArchForgeSaveTextures:
    """Save the textures inside a GLB as separate PNG files."""

    CATEGORY = "ArchForge/3D"
    FUNCTION = "save"
    RETURN_TYPES = ()
    OUTPUT_NODE = True

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "filename_prefix": ("STRING", {"default": "ArchForge/textures/model",
                                               "tooltip": "Folder and name inside ComfyUI's output folder."}),
            },
            "optional": {
                "model_3d": (MODEL_3D_TYPES, {"tooltip": "From Mesh to File3D. Used before glb_path."}),
                "glb_path": ("STRING", {"default": "", "tooltip": "Or a GLB/glTF file: a full path, or one relative "
                                                                  "to the output, input or temp folder."}),
            },
        }

    def save(self, filename_prefix, model_3d=None, glb_path=""):
        if model_3d is not None:
            with tempfile.TemporaryDirectory(prefix="archforge_") as folder:
                textures = extract_textures(save_model_3d(model_3d, os.path.join(folder, "model")))
        else:
            path = find_model_path(glb_path)
            if path is None:
                raise ValueError(f"Model not found: {glb_path}" if (glb_path or "").strip() else
                                 "Connect model_3d or enter glb_path.")
            if not path.lower().endswith(MODEL_EXTENSIONS):
                raise ValueError(f"Arch Forge Save Textures reads .glb and .gltf files, got: {path}")
            textures = extract_textures(path)
        if not textures:
            raise ValueError("This model has no textures that can be saved. Connect it after 'Apply Texture to Mesh'.")

        folder, filename, counter, subfolder, _ = folder_paths.get_save_image_path(
            filename_prefix, folder_paths.get_output_directory())
        saved = []
        for name, data in textures:
            file = f"{filename}_{counter:05}_{name}.png"
            with open(os.path.join(folder, file), "wb") as out:
                out.write(data)
            saved.append({"filename": file, "subfolder": subfolder, "type": "output"})
        logging.info(f"[Arch Forge] Saved {len(saved)} texture(s) to {folder}")
        return {"ui": {"images": saved}}


NODE_CLASS_MAPPINGS = {"ArchForgeSaveTextures": ArchForgeSaveTextures}
NODE_DISPLAY_NAME_MAPPINGS = {"ArchForgeSaveTextures": "Arch Forge Save Textures (PNG)"}
