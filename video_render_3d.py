"""GLB to presentation video node for Arch Forge. The rendering itself happens in render_worker.py."""
import collections
import importlib.util
import json
import logging
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading

import numpy as np
from PIL import Image
import torch

import comfy.model_management
import comfy.utils
import folder_paths

from .camera_path import parse_camera_path
from .model_source import MODEL_3D_TYPES, MODEL_EXTENSIONS, check_background, find_model_path, save_model_3d

HERE = os.path.dirname(os.path.abspath(__file__))
WORKER = os.path.join(HERE, "render_worker.py")
PROTOCOL_PREFIX = "@archforge "
QUALITY_CRF = {"presentation (crf 16)": 16, "web (crf 20)": 20, "draft (crf 26)": 26}
BACKGROUNDS = {
    "studio_light": ("#d9d8d5", "#f4f4f2"),
    "studio_dark": ("#16181b", "#34383e"),
    "white": ("#ffffff", "#ffffff"),
}


def _check_dependencies():
    missing = [name for name in ("pygfx", "gltflib", "imageio", "av") if importlib.util.find_spec(name) is None]
    if not missing:
        return
    if sys.version_info < (3, 11):
        raise RuntimeError("Arch Forge 3D Video Render needs Python 3.11 or newer; this ComfyUI runs "
                           f"{sys.version_info.major}.{sys.version_info.minor}.")
    raise RuntimeError(
        f"Arch Forge 3D Video Render needs extra packages ({', '.join(missing)}). Install them, then restart "
        f'ComfyUI:\n"{sys.executable}" -m pip install -r "{os.path.join(HERE, "requirements.txt")}"'
    )


def _save_audio(audio, path):
    """Store ComfyUI audio as mono or stereo float32 for the worker, turned down if it would clip."""
    waveform = audio["waveform"][0].detach().cpu().float().numpy()[:2]
    peak = float(np.abs(waveform).max(initial=0.0))
    np.save(path, waveform / peak if peak > 1.0 else waveform)
    return path


def _video_from_file(path):
    try:
        from comfy_api.latest import InputImpl
        return InputImpl.VideoFromFile(path)
    except ImportError:
        from comfy_api.input_impl import VideoFromFile
        return VideoFromFile(path)


def _run_worker(job_path, frame_count):
    """Run the renderer process, forwarding progress and honouring ComfyUI's Cancel button."""
    command = [sys.executable]
    if sys.flags.no_user_site:
        command.append("-s")
    command += [WORKER, job_path]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    process = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env,
        text=True, encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    lines = queue.Queue()

    def read_output():
        for text in process.stdout:
            lines.put(text)
        lines.put(None)

    threading.Thread(target=read_output, daemon=True).start()
    progress = comfy.utils.ProgressBar(frame_count)
    log_tail = collections.deque(maxlen=30)
    done = False
    try:
        while True:
            comfy.model_management.throw_exception_if_processing_interrupted()
            try:
                line = lines.get(timeout=0.25)
            except queue.Empty:
                continue
            if line is None:
                break
            if not line.startswith(PROTOCOL_PREFIX):
                log_tail.append(line.rstrip())
                continue
            message = json.loads(line[len(PROTOCOL_PREFIX):])
            if "frame" in message:
                progress.update_absolute(message["frame"], message["total"])
            elif "gpu" in message:
                logging.info("[Arch Forge] Rendering on %s, %sx supersampling, about %s MB VRAM",
                             message["gpu"], message["supersample"], message["vram_mb"])
            elif message.get("done"):
                done = True
        code = process.wait()
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    details = "\n".join(log_tail)
    if code != 0 or not done:
        raise RuntimeError(f"Arch Forge 3D render failed (exit code {code}).\n{details}")
    if details:
        logging.info("[Arch Forge] Renderer messages:\n%s", details)


class ArchForge3DVideoRender:
    """Render a GLB along a camera path straight to an MP4, using little VRAM and none once it has finished."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "camera_path": ("STRING", {"forceInput": True}),
                "background": (list(BACKGROUNDS), {"default": "studio_light",
                                                   "tooltip": "Replaced by the panorama when one is connected."}),
                "plinth": ("BOOLEAN", {"default": True, "tooltip": "Round display base. Turn off for flythroughs."}),
                "shadows": ("BOOLEAN", {"default": True}),
                "sun_intensity": ("FLOAT", {"default": 2.0, "min": 0.0, "max": 10.0, "step": 0.1}),
                "sun_azimuth_deg": ("FLOAT", {"default": 55.0, "min": -180.0, "max": 180.0, "step": 1.0}),
                "sun_elevation_deg": ("FLOAT", {"default": 45.0, "min": 5.0, "max": 85.0, "step": 1.0}),
                "environment_intensity": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 5.0, "step": 0.05}),
                "supersample": ("INT", {"default": 2, "min": 1, "max": 2,
                                        "tooltip": "2 gives cleaner edges; 1 uses about a quarter of the "
                                                   "render-buffer VRAM."}),
                "max_texture_size": ([1024, 2048, 4096], {"default": 2048,
                                                          "tooltip": "Larger model textures are scaled down."}),
                "quality": (list(QUALITY_CRF), {"default": "presentation (crf 16)"}),
                "play_model_animation": ("BOOLEAN", {"default": True,
                                                     "tooltip": "Play the first animation stored in the GLB."}),
                "free_vram_first": ("BOOLEAN", {"default": True,
                                                "tooltip": "Unload diffusion models before rendering. Keep on for "
                                                           "low VRAM GPUs."}),
                "filename_prefix": ("STRING", {"default": "ArchForge/presentation"}),
            },
            "optional": {
                "model_3d": (MODEL_3D_TYPES,),
                "glb_path": ("STRING", {"default": "", "multiline": False,
                                        "tooltip": "Used when model_3d is not connected. Absolute, or relative to "
                                                   "the output, input or temp folder."}),
                "panorama": ("IMAGE", {"tooltip": "2:1 equirectangular image used as sky and lighting."}),
                "background_3d": (MODEL_3D_TYPES, {"tooltip": "From Scene Background: a ground and surroundings with "
                                                              "depth, shown in place of the flat sky. Turn plinth "
                                                              "off."}),
                "audio": ("AUDIO", {"tooltip": "Soundtrack. It starts with the video and is cut to its length."}),
                "bloom": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 3.0, "step": 0.05,
                                    "tooltip": "Soft halo around very bright areas, such as an emissive texture. "
                                               "0 turns it off; start at 0.5."}),
            },
        }

    RETURN_TYPES = ("VIDEO", "IMAGE", "STRING")
    RETURN_NAMES = ("video", "poster", "video_path")
    FUNCTION = "render"
    OUTPUT_NODE = True
    CATEGORY = "ArchForge/3D"

    @classmethod
    def IS_CHANGED(cls, glb_path="", **kwargs):
        # Re-render when the file behind an unchanged path was overwritten.
        path = find_model_path(glb_path) if isinstance(glb_path, str) else None
        return os.path.getmtime(path) if path else ""

    def render(self, camera_path, background, plinth, shadows, sun_intensity, sun_azimuth_deg, sun_elevation_deg,
               environment_intensity, supersample, max_texture_size, quality, play_model_animation, free_vram_first,
               filename_prefix, model_3d=None, glb_path="", panorama=None, bloom=0.0,
               background_3d=None, audio=None):
        _check_dependencies()
        path = parse_camera_path(camera_path)
        check_background(background_3d, path)
        temp_root = folder_paths.get_temp_directory()
        os.makedirs(temp_root, exist_ok=True)
        work_dir = tempfile.mkdtemp(prefix="archforge_render_", dir=temp_root)
        try:
            if model_3d is not None:
                model = save_model_3d(model_3d, os.path.join(work_dir, "model"))
            else:
                model = find_model_path(glb_path)
                if model is None:
                    raise ValueError(f"No 3D model: connect model_3d or set glb_path (got '{glb_path}').")
                if not model.lower().endswith(MODEL_EXTENSIONS):
                    raise ValueError(f"Arch Forge 3D Video Render reads .glb and .gltf files, got: {model}")

            panorama_path = None
            if panorama is not None:
                pixels = (panorama[0, :, :, :3].detach().cpu().numpy().clip(0.0, 1.0) * 255.0).astype(np.uint8)
                panorama_path = os.path.join(work_dir, "panorama.png")
                Image.fromarray(pixels).save(panorama_path, compress_level=1)

            background_path = None
            if background_3d is not None:
                background_path = save_model_3d(background_3d, os.path.join(work_dir, "background"))

            folder, name, counter, subfolder, _ = folder_paths.get_save_image_path(
                filename_prefix, folder_paths.get_output_directory(), path["width"], path["height"])
            filename = f"{name}_{counter:05}_.mp4"
            output = os.path.join(folder, filename)
            poster_path = os.path.join(work_dir, "poster.png")
            bottom, top = BACKGROUNDS[background]
            job = {
                "model": model,
                "camera_path": path,
                "output": output,
                "poster": poster_path,
                "panorama": panorama_path,
                "background": background_path,
                "audio": _save_audio(audio, os.path.join(work_dir, "audio.npy")) if audio is not None else None,
                "audio_rate": int(audio["sample_rate"]) if audio is not None else 0,
                "background_bottom": bottom,
                "background_top": top,
                "plinth": plinth,
                "shadows": shadows,
                "sun_intensity": sun_intensity,
                "sun_azimuth_deg": sun_azimuth_deg,
                "sun_elevation_deg": sun_elevation_deg,
                "environment_intensity": environment_intensity,
                "supersample": int(supersample),
                "max_texture_size": int(max_texture_size),
                "crf": QUALITY_CRF[quality],
                "play_model_animation": play_model_animation,
                "bloom": float(bloom),
            }
            job_path = os.path.join(work_dir, "job.json")
            with open(job_path, "w", encoding="utf-8") as handle:
                json.dump(job, handle)

            if free_vram_first:
                comfy.model_management.unload_all_models()
                comfy.model_management.soft_empty_cache()
            try:
                _run_worker(job_path, len(path["frames"]))
            except BaseException:
                # A cancelled worker is killed before it can remove its own unfinished file.
                if os.path.exists(output):
                    os.remove(output)
                raise

            with Image.open(poster_path) as image:
                poster = torch.from_numpy(np.array(image.convert("RGB")).astype(np.float32) / 255.0)[None]
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

        return {
            "ui": {"images": [{"filename": filename, "subfolder": subfolder, "type": "output"}],
                   "animated": (True,)},
            "result": (_video_from_file(output), poster, output),
        }


NODE_CLASS_MAPPINGS = {"ArchForge3DVideoRender": ArchForge3DVideoRender}
NODE_DISPLAY_NAME_MAPPINGS = {"ArchForge3DVideoRender": "Arch Forge 3D Video Render (GLB → MP4)"}
