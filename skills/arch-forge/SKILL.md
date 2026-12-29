---
name: arch-forge
description: Configure and troubleshoot ComfyUI workflows using ArchForge nodes.
metadata:
  title: Arch Forge
  category: dev
  tags:
    - dev
    - comfyui
---

# Arch Forge — Agent Skill Reference

Use this skill when creating, editing, or debugging ComfyUI workflows that use **Arch Forge** (`jilt/ArchForge`).

## Steps

1. **Select the engine and pipeline.** Choose `workflow = "SDXL"` (single-pass ControlNet img2img), `workflow = "MOSS"` (two-pass depth → detail/canny), or the `ArchForge/360` chain (`ArchForgeCircularVAEDecode` → `ArchForgeEquirectSeamFix` → `ArchForgeEquirectSlicer` → `ArchForge3DViewer`).
2. **Validate models and step bounds.** Match model files to the selected engine (SDXL checkpoint vs. MOSS UNet/CLIP/VAE) and enforce `0 <= start_at_step < end_at_step <= steps` (in MOSS, `end_at_step == steps` skips pass 2).
3. **Configure guidance and post-production.** Set Canny/Depth strengths, `keep_artifacts` and `moss_leftover_noise_handoff` (MOSS), SSAO (`multiply` blend preferred), SR upscale (`npu upscaler = true` for LocalSR PULSE `.safetensors`), Lucy/final sharpen, and optional perspective straighten (`perspective_strength = 0.70–0.85`).
4. **Verify dependencies.** Confirm ComfyUI has `TextEncodeMOSSImageEdit` (for MOSS), `comfyui_controlnet_aux`, WAS Node Suite (Revised) (`was-ns`, not v3), and `opencv-python` + `numpy` (for perspective straighten).
5. **Apply presets or troubleshoot.** Start from the RTX 3060 12 GB presets below; if widgets are missing after an update, instruct the user to restart ComfyUI, hard-refresh (`Ctrl+Shift+R`), and place a new node.

## Node Inventory

| Node Class | Display Name | Category | Purpose |
|---|---|---|---|
| `ArchForgeNode` | Arch Forge | `ArchForge` | Single-node SDXL or MOSS-Image creative upscaler with depth/canny guidance, SSAO, SR upscale (Spandrel or PULSE), sharpening, and perspective straighten. |
| `ArchForgeCircularVAEDecode` | Arch Forge Circular VAE Decode (360°) | `ArchForge/360` | Decodes 2:1 equirectangular latents with horizontal circular wrap padding to eliminate VAE border seams. |
| `ArchForgeEquirectSeamFix` | Arch Forge Equirectangular Seam Fix (360°) | `ArchForge/360` | Fixes or prepares the horizontal wrap seam (`feather_blend`, `roll_50_for_inpaint` + `seam_mask`, `unroll_50`). |
| `ArchForgeEquirectSlicer` | Arch Forge Equirectangular Slicer (360°) | `ArchForge/360` | Slices a 2:1 equirectangular panorama into distortion-free perspective views (`cubemap_6`, `ring_4`, `ring_6`, `ring_8`) + `camera_json`. |
| `ArchForgePhotoToEquirect` | Arch Forge Photo to 360° Panorama | `ArchForge/360` | Places a photo on the front of a 2:1 panorama (`fov_deg`, `yaw_deg`, `pitch_deg`) and outputs an `inpaint_mask` for the rest and for `subject_mask`. |
| `ArchForgePhotoScene` | Arch Forge Photo Scene (MoGe) | `ArchForge/3D` | From `MoGeInference` on the full photo plus the subject mask: `scene`, `photo_fov`, `pixal3d_fov` (already converted to the crop) and `pitch_deg`. |
| `ArchForgePlaceBuilding` | Arch Forge Place Building (3D) | `ArchForge/3D` | Levels the unrotated Pixal3D `MESH` and scales it to the depth in the mask. Replaces `RotateMesh`. Its `scene` output goes to `ArchForgeCameraPath` and `ArchForgeSceneBackground`. |
| `ArchForgeSceneBackground` | Arch Forge Scene Background (3D) | `ArchForge/3D` | Panorama (+ optional `MoGePanoramaInference` geometry) → `background_3d` GLB with a ground plane and parallax, for the viewer and the video renderer. |
| `ArchForgeAudioCamera` | Arch Forge Audio Camera Motion (3D) | `ArchForge/3D` | `camera_path` + RyanOnTheInside `FEATURE` (e.g. `RhythmFeatureExtractor`, `beat_locations`, `frame_count=0`) → `camera_path` with `push_in` and `speed` on the beats. |
| `ArchForge3DViewer` | Arch Forge 3D Viewer (360° / GLB) | `ArchForge/360` | Interactive Three.js 3D viewport inside ComfyUI for sliced 360° views + `camera_json`, direct equirect panoramas, and `.glb` meshes (`glb_path` or `model_3d`). Plays `camera_path` and GLB animations. |
| `ArchForgeCameraPath` | Arch Forge Camera Path (3D) | `ArchForge/3D` | Bakes a camera move (`orbit`, `arc`, `dolly_in`, `crane_up`, `hero_reveal`, `flythrough`), resolution and fps into `camera_path` for the viewer and the video renderer. |
| `ArchForgeEmissiveTexture` | Arch Forge Emissive Texture (Glow) | `ArchForge/3D` | Adds an emissive map to a textured `MESH` from its bright, saturated colours. Place after `ApplyTextureToMesh`. Pair with `bloom` on the video renderer. |
| `ArchForgeSaveTextures` | Arch Forge Save Textures (PNG) | `ArchForge/3D` | Output node. Saves the textures inside a GLB/glTF (`model_3d` or `glb_path`) as PNG files in the output folder, one per use: base_color, metallic_roughness, normal, emissive. |
| `ArchForge3DVideoRender` | Arch Forge 3D Video Render (GLB → MP4) | `ArchForge/3D` | Renders a GLB along `camera_path` to H.264 MP4 in a separate low VRAM process. Its packages are in `requirements.txt` (Python 3.11+). |

## Required Dependencies

- **Core ComfyUI** (current build including `TextEncodeMOSSImageEdit` for MOSS).
- **[ComfyUI ControlNet Auxiliary Preprocessors](https://github.com/Fannovel16/comfyui_controlnet_aux):** `MiDaS-DepthMapPreprocessor` (depth + SSAO) and `CannyEdgePreprocessor` (MOSS).
- **[WAS Node Suite (Revised)](https://github.com/ltdrdata/was-node-suite-comfyui):** not v3, whose SSAO inputs differ. `Image SSAO (Ambient Occlusion)`, `Image Lucy Sharpen`, and SDXL `Image Canny Filter`.
- **Python packages:** `opencv-python` and `numpy` for native perspective straightening. PULSE (`npu upscaler`) requires no extra Python packages.

---

## Engine Rules (`workflow` switch)

### SDXL (`workflow = "SDXL"`)
- Uses `checkpoint_name`, `canny_controlnet`, `depth_controlnet`, and up to 4 LoRAs (`lora_name_1..4`).
- Runs one img2img pass from `start_at_step` to `end_at_step`, then shared post-production (SSAO → SR upscale → Lucy/final sharpen → perspective straighten).

### MOSS (`workflow = "MOSS"`)
- Uses `moss_unet_name`, `moss_clip_name` (flux2/Qwen3.5 text encoder), `moss_vae_name` (`flux2-vae_small`), `moss_depth_lora`, and optional `moss_canny_lora`.
- Splits one schedule of `steps` into **two sampler calls** at `end_at_step` (same seed, sampler, scheduler, CFG, prompts):
  1. **Pass 1 (`start_at_step` → `end_at_step`, layout):** Applies `moss_depth_lora` (`depth_strength`) + MiDaS depth map + LoRAs 1–3.
  2. **Pass 2 (`end_at_step` → `steps`, detail):** Applies LoRAs 1–4 (LoRA 4 is **pass 2 only**; its CLIP is used by every text encode).
     - `keep_artifacts = true`: adds `moss_canny_lora` (`canny_strength`) + Canny edge map + VAE in text encoders (tightly holds input edges).
     - `keep_artifacts = false`: uses original image as reference, no canny LoRA, no VAE in encoders (more creative freedom).
- **Noise handoff (`moss_leftover_noise_handoff`):**
  - `false` (default): pass 1 returns a clean latent; pass 2 adds fresh noise (second img2img pass).
  - `true`: pass 1 returns leftover noise; pass 2 adds none (continuous run switching conditioning at `end_at_step`).
- **Hard constraint:** `0 <= start_at_step < end_at_step <= steps`. If `end_at_step == steps`, pass 2 does not run (`keep_artifacts` and LoRA 4 have no effect).
- **Ignored in MOSS:** `canny_start`, `canny_end`, `depth_start`, `depth_end`, `canny_threshold_*`, `checkpoint_name`, `canny_controlnet`, `depth_controlnet`.

---

## Complete Parameter Reference (`ArchForgeNode`)

### Models
| Parameter | Description |
|---|---|
| `workflow` | `"SDXL"` (default) or `"MOSS"` |
| `checkpoint_name` | SDXL checkpoint |
| `moss_unet_name`, `moss_clip_name`, `moss_vae_name` | MOSS diffusion model, text encoder, and VAE |
| `lora_name_1` .. `lora_name_4` | Up to 4 optional LoRAs (slot 4 = pass 2 only in MOSS) |
| `lora_strength_*_model`, `lora_strength_*_clip` | Per-LoRA model and CLIP strengths |

### Prompts
| Parameter | Description |
|---|---|
| `positive_prompt` | Scene, lighting, materials, camera treatment (put lighting and camera/focus cues early for MOSS) |
| `negative_prompt` | Artifacts and unwanted styles (skipped when `cfg == 1.0`) |

### Canny
| Parameter | Description |
|---|---|
| `canny_controlnet` | SDXL Canny ControlNet |
| `canny_strength` | Canny ControlNet strength (SDXL) or `moss_canny_lora` strength (MOSS) |
| `canny_start` / `canny_end` | SDXL denoising range `[0.0, 1.0]` |
| `canny_enable_threshold`, `canny_threshold_low`, `canny_threshold_high` | SDXL Canny filter thresholds |
| `moss_canny_lora` | MOSS pass-2 canny control LoRA |
| `moss_canny_low`, `moss_canny_high`, `moss_canny_resolution` | MOSS `CannyEdgePreprocessor` settings |
| `keep_artifacts` | MOSS pass-2 mode (`true` = Canny LoRA + Canny map + VAE; `false` = original image) |

### Depth
| Parameter | Description |
|---|---|
| `depth_controlnet` | SDXL Depth ControlNet |
| `moss_depth_lora` | MOSS pass-1 depth control LoRA |
| `depth_strength` | Depth ControlNet strength (SDXL) or `moss_depth_lora` strength (MOSS) |
| `depth_start` / `depth_end` | SDXL denoising range `[0.0, 1.0]` |
| `depth_resolution`, `depth_midas_a`, `depth_midas_bg_threshold` | MiDaS depth preprocessor settings |

### Sampling
| Parameter | Description |
|---|---|
| `seed`, `steps`, `cfg`, `sampler_name`, `scheduler` | Core sampler settings |
| `start_at_step`, `end_at_step` | Denoising step range (`end_at_step` = pass 1 → pass 2 handoff in MOSS) |
| `moss_leftover_noise_handoff` | MOSS continuous-noise handoff toggle |

### Ambient Occlusion (SSAO)
| Parameter | Description |
|---|---|
| `enable_ssao` | Enables post-decode MiDaS SSAO |
| `ssao_resolution`, `ssao_strength`, `ssao_radius`, `ssao_blur` | SSAO geometry/shading parameters |
| `ssao_specular_threshold`, `ssao_enable_specular`, `ssao_tile_size` | Specular mask and tiling |
| `ssao_blend_factor`, `ssao_blend_mode` | Composite blend (prefer `multiply` over `normal` to avoid flattening contrast) |

### Upscale & Sharpen
| Parameter | Description |
|---|---|
| `upscale_model` | File in `ComfyUI/models/upscale_models/` |
| `npu upscaler` | `true` loads LocalSR PULSE `.safetensors` models (e.g. `4xLocalSRPhoto_PULSE-96x12.safetensors`) via built-in `pulse_arch.py` instead of `spandrel` |
| `enable_lucy`, `lucy_iterations`, `lucy_kernel_size` | WAS Suite Lucy-Richardson sharpening (`lucy_kernel_size` must be odd) |
| `enable_final_sharpen`, `sharpen_radius`, `sharpen_sigma`, `sharpen_alpha` | Final `ImageSharpen` pass |

### Perspective Straighten (`Persp Straighen`)
| Parameter | Default | Description |
|---|---:|---|
| `enable_perspective_correction` | `false` | Conservative LSD + vertical vanishing-point roll/pitch homography (`H = K R K^-1`), no auto-yaw |
| `perspective_strength` | `1.0` | Scales detected correction `[0.0, 1.0]` (start at `0.70–0.85`) |
| `perspective_auto_crop` | `true` | Valid same-aspect crop after correction |

---

## Recommended Presets (RTX 3060 12 GB, `LOW_VRAM`)

- **MOSS 2-pass reference:** `steps=25`, `cfg=2.5`, `sampler_name="er_sde"`, `scheduler="simple"`, `start_at_step=6`, `end_at_step=14`, `depth_strength=1.0`, `canny_strength=0.6`, `moss_canny_low=120`, `moss_canny_high=220`, `moss_canny_resolution=1024`, `depth_midas_bg_threshold=0.5`.
- **SDXL architectural tunnel:** `canny_strength=0.80` (`0.00–0.90`), `depth_strength=0.50` (`0.20–0.70`), `ssao_strength=0.30`, `ssao_blend_factor=0.20`, `ssao_blend_mode="multiply"`, Lucy `3` / kernel `5`, final sharpen `radius=1, sigma=1.0, alpha=0.5`.
- **PULSE fast 4× upscale:** `upscale_model="4xLocalSRPhoto_PULSE-96x12.safetensors"`, `npu upscaler=true`.
- **360° equirectangular → 3D Viewer:** `moss-image-360` latent → `ArchForgeCircularVAEDecode` (`pad_latent_cols=16`) → `ArchForgeEquirectSeamFix` (`feather_blend`, `seam_width_px=32`) → `ArchForgeEquirectSlicer` (`cubemap_6` or `ring_6`, `face_size=1024`) → `ArchForge3DViewer` (`views` + `camera_json`, or `glb_path`).

- **GLB → presentation video:** `MeshToFile3D` → `ArchForge3DVideoRender` (`model_3d`), with `ArchForgeCameraPath` → `camera_path` on both the renderer and `ArchForge3DViewer`. Low VRAM: `free_vram_first=true`, `supersample=1`, `max_texture_size=1024`. Flythrough: `plinth=false`, `fov_deg=60–75`.
- **Background with parallax:** `ArchForgePhotoScene` → `ArchForgePlaceBuilding` → `scene` on `ArchForgeCameraPath` and `ArchForgeSceneBackground` → `background_3d` on the viewer and the renderer, `plinth=false`. The path then opens on the photo's camera.

## Troubleshooting Checklist

- **UI widgets missing after update:** Restart ComfyUI, hard-refresh (`Ctrl+Shift+R`), and place a **new** `ArchForgeNode` (old saved nodes retain stale widget lists).
- **PULSE model fails to load:** Confirm `npu upscaler` is enabled and the file is a `.safetensors` PULSE model in `ComfyUI/models/upscale_models/`.
- **`TextEncodeMOSSImageEdit` missing:** Update ComfyUI to a build with MOSS-Image support.
- **OpenCV import error in perspective straighten:** Verify with `.\python_embeded\python.exe -c "import cv2, numpy; print(cv2.__version__, numpy.__version__)"`.
