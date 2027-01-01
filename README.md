# Arch Forge

**Low VRAM architectural visualization for ComfyUI: from sketch to finished image, 360° view and 3D presentation video.**

Arch Forge is a suite of ComfyUI nodes that run on your own GPU. Give it a drawing, clay render, viewport capture or concept image, and it returns a detailed, upscaled architectural image that keeps your layout. Turn that image into a GLB with an image-to-3D workflow, and Arch Forge can preview it, move a camera around it and render a client-ready MP4.

![Perspective](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/9d0c08a1-b22c-49e1-8e3d-6aafee4f549b.jpeg) ![scifi](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/bb895aa8-f579-4e1f-9810-a018cc76c278.jpeg) ![PULSE](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/archforge1.1.1.png)

| Input | SDXL output |
|---|---|
| ![before](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/HVQWq13X0AAAZaQ.jpg) | ![after](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/HVQWqUZXgAESXIm.jpg) |

| Input | MOSS output |
|---|---|
| ![MOSS input](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/urban-purple-jungle_00009_.png) | ![MOSS output](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/stray-moss_00048.png) |

## Contents

- [What is in the suite](#what-is-in-the-suite)
- [Who it is for](#who-it-is-for)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Creative upscaler](#creative-upscaler)
- [360° panoramas](#360-panoramas)
- [3D viewer](#3d-viewer)
- [3D presentation video](#3d-presentation-video)
- [Example workflows](#example-workflows)
- [Benchmarks](#benchmarks)
- [Troubleshooting](#troubleshooting)
- [Project structure](#project-structure)
- [Changelog](#changelog)
- [Credits](#credits) and [License](#license)

## What is in the suite

| Node | Menu | What it does |
|---|---|---|
| **Arch Forge** | `arch_forge` | Creative upscaler with an SDXL and a MOSS-Image engine, ambient occlusion, sharpening and perspective straightening |
| **Arch Forge Circular VAE Decode (360°)** | `ArchForge/360` | Decodes a panorama latent without a seam at the left and right edges |
| **Arch Forge Equirectangular Seam Fix (360°)** | `ArchForge/360` | Blends the panorama seam, or prepares it for inpainting |
| **Arch Forge Equirectangular Slicer (360°)** | `ArchForge/360` | Cuts a panorama into flat perspective views |
| **Arch Forge Photo to 360° Panorama** | `ArchForge/360` | Places a photo on the front of a 2:1 panorama and marks the area to repaint for inpainting |
| **Arch Forge Photo Scene (MoGe)** | `ArchForge/3D` | Reads the photo's camera (field of view, tilt) and depth from MoGe |
| **Arch Forge Place Building (3D)** | `ArchForge/3D` | Levels the Pixal3D model and gives it the size and distance measured in the photo |
| **Arch Forge Scene Background (3D)** | `ArchForge/3D` | Turns the panorama into a ground and surroundings with depth |
| **Arch Forge Audio Camera Motion (3D)** | `ArchForge/3D` | Moves the camera to the beat of a track |
| **Arch Forge 3D Viewer (360° / GLB)** | `ArchForge/360` | Interactive Three.js viewport for panoramas and GLB models |
| **Arch Forge Camera Path (3D)** | `ArchForge/3D` | Designs one camera move for both the viewer and the video |
| **Arch Forge Emissive Texture (Glow)** | `ArchForge/3D` | Makes neon and lit windows on a textured mesh glow |
| **Arch Forge 3D Video Render (GLB → MP4)** | `ArchForge/3D` | Renders a GLB along the camera path to an H.264 video |
| **Arch Forge Save Textures (PNG)** | `ArchForge/3D` | Saves the textures inside a GLB as separate PNG files |

Each part works on its own. Together they cover a full presentation:

```mermaid
flowchart LR
    A([Sketch or clay render]) --> B[Arch Forge<br/>creative upscaler]
    B --> C([Finished image])
    C --> D[Image-to-3D workflow<br/>e.g. Pixal3D]
    D --> E[3D Viewer<br/>approve the shot]
    D --> F[3D Video Render]
    P[Camera Path] --> E
    P --> F
    F --> G([Presentation MP4])
```

Arch Forge does not generate the 3D model itself. That step uses ComfyUI's own nodes or another node pack.

## Who it is for

- Archviz freelancers and studios who want a private enhancement and presentation pass on client material, with no fee per render.
- Concept and environment artists who need materials, light and detail on a blockout without losing the layout.
- ComfyUI users who want one grouped control panel instead of many preprocessing, ControlNet, upscale and sharpen nodes.

**Not for:** BIM/CAD-exact visualization, plugins inside your modelling software, use without a GPU, or AI video generation. The video node renders your 3D model; it does not invent footage.

<details>
<summary><strong>Local compared with cloud tools</strong></summary>

| | Arch Forge | Typical paid cloud or plugin tools |
|---|---|---|
| Where it runs | Your GPU, inside ComfyUI | Vendor servers or a host-software plugin |
| Cost | Free and open source (GPL v2 or later). Your hardware and electricity | Subscription or credits |
| Client material | Never uploaded by the nodes | Uploaded to the vendor |
| Control | Models, LoRAs, ControlNets, samplers and post-production are exposed | Curated presets and sliders |
| Setup | Install the nodes and bring your own models | Sign up and go |
| Best at | Repeatable, adjustable, private work | Convenience, support, hosted capacity |

</details>

## Installation

### 1. Install the nodes

**ComfyUI Manager:** search for **Arch Forge** and choose **Install**.

**Manual:**

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/jilt/ArchForge.git
cd ArchForge
python -m pip install -r requirements.txt
```

Use the Python that runs ComfyUI. With the Windows portable build, replace the last line with:

```bat
..\..\..\python_embeded\python.exe -m pip install -r requirements.txt
```

This one file installs the Python packages for every node in the suite, including the video renderer. Restart ComfyUI, then hard-refresh the browser with `Ctrl+Shift+R`.

> [!WARNING]
> The video renderer needs numpy 2.1 or newer, and pip will upgrade an older version. Some older node packs do not support numpy 2, so check yours first.

On Python 3.10, pip skips the video renderer's packages. Every other node still works.

### 2. Install the node packs it uses

The upscaler calls nodes from two other ComfyUI node packs. They are not Python packages, so `requirements.txt` does not install them. In **ComfyUI Manager**, search for each name below, choose **Install**, then restart ComfyUI.

| Name in ComfyUI Manager | Used for | Needed when |
|---|---|---|
| [ComfyUI's ControlNet Auxiliary Preprocessors](https://github.com/Fannovel16/comfyui_controlnet_aux) | MiDaS depth, MOSS canny map | Always, for the upscaler |
| [WAS Node Suite (Revised)](https://github.com/ltdrdata/was-node-suite-comfyui) | SDXL canny filter, SSAO, Lucy sharpen | You use SDXL, SSAO or Lucy sharpen (SSAO and Lucy are on by default) |

> [!IMPORTANT]
> Choose **WAS Node Suite (Revised)**, not **WAS Node Suite v3**. Version 3 changed the inputs of its SSAO node, so Arch Forge stops with an error when SSAO is on, and the SDXL canny threshold switch no longer turns off.

The 360° and 3D nodes do not need either pack.

### 3. Add models

Only the engine you select needs its models. Both engines need an upscale model.

| Engine | Model | Folder in `ComfyUI/models/` |
|---|---|---|
| SDXL | SDXL checkpoint | `checkpoints` |
| SDXL | Canny ControlNet and Depth ControlNet for SDXL | `controlnet` |
| MOSS | Diffusion model from [Comfy-Org/MOSS-Image](https://huggingface.co/Comfy-Org/MOSS-Image) | `diffusion_models` |
| MOSS | Text encoder | `text_encoders` |
| MOSS | VAE, e.g. `flux2-vae_small.safetensors` | `vae` |
| MOSS | Depth control LoRA; canny control LoRA for `keep_artifacts` | `loras` |
| Both | Upscale model, e.g. `RealESRGAN_x2plus.pth` | `upscale_models` |
| Both, optional | PULSE model from [HerRei/localsr-models](https://huggingface.co/HerRei/localsr-models) | `upscale_models` |
| Both, optional | Up to four style or detail LoRAs | `loras` |

### Requirements

- A current ComfyUI build. MOSS needs one that includes the `TextEncodeMOSSImageEdit` node.
- Python 3.10 or newer, or 3.11 or newer for the video renderer.
- An NVIDIA GPU. 8–12 GB of VRAM is a practical starting point for the upscaler; actual use depends on image size, models, LoRAs and batch size.
- Internet access in the browser for the 3D viewer, which loads Three.js from `esm.sh`.

## Quick start

### Enhance an image

1. Add an **Arch Forge** node and connect a sketch, clay render or concept image to `input_image`.
2. Choose **SDXL** or **MOSS** with the switch at the top of the node.
3. Open **Models** and pick your models. The ControlNets or control LoRAs are under **Canny** and **Depth**, and the upscale model is under **Upscale**.
4. Open **Prompts** and describe the materials, lighting, place and camera.
5. For **MOSS**, change the sampling settings: the node's defaults suit SDXL. See [starting settings](#starting-settings).
6. Connect `upscaled_image` to **Save Image**, set a fixed seed and run.
7. Change one group at a time and compare.

### Make a presentation video

1. Connect **Mesh to File3D** to `model_3d` on **3D Viewer** and **3D Video Render**. You can also type a file name in `glb_path`.
2. Connect **Camera Path** to `camera_path` on both nodes.
3. Start with `1280x720`, 3 seconds. Adjust the move in the viewer, then render at full size.

## Creative upscaler

### Two engines

| | SDXL | MOSS |
|---|---|---|
| Keeps structure with | Canny and Depth ControlNets | Depth control LoRA, optional canny control LoRA |
| Models | SDXL checkpoint, up to 4 LoRAs | MOSS-Image model, text encoder, VAE, up to 4 LoRAs |
| Sampling | One image-to-image pass | Two passes: layout, then detail |
| Good for | Fast exploration on 8–12 GB GPUs | Detailed results that follow the prompt closely |

Ambient occlusion, upscaling, sharpening and perspective straightening work the same way for both.

```mermaid
flowchart TD
    IN([input_image]) --> SW{workflow switch}

    SW -->|SDXL| S_PRE[Canny filter + MiDaS depth]
    S_PRE --> S_CN[Canny and Depth ControlNets<br/>+ LoRAs 1–4]
    S_CN --> S_SAMP[One image-to-image pass<br/>start_at_step → end_at_step]
    S_SAMP --> S_DEC[VAE decode]

    SW -->|MOSS| M_PRE[MiDaS depth]
    M_PRE --> M_P1[Pass 1: layout<br/>depth LoRA + LoRAs 1–3<br/>start_at_step → end_at_step]
    M_P1 --> M_P2[Pass 2: detail<br/>LoRAs 1–4, optional canny LoRA<br/>end_at_step → steps]
    M_P2 --> M_DEC[VAE decode]

    S_DEC --> SSAO
    M_DEC --> SSAO
    subgraph POST [Shared post-production]
        SSAO[Optional ambient occlusion] --> UP[Upscale model<br/>standard or PULSE]
        UP --> SHARP[Optional Lucy + final sharpen]
        SHARP --> PERSP[Optional perspective straighten]
    end
    PERSP --> OUT([upscaled_image])
```

Diffusion runs at the size of your input image, and enlargement happens afterwards in pixel space. This is what keeps VRAM use and time low. The upscale model sets the output size: an x2 model doubles it, an x4 model makes it four times larger.

### Starting settings

`start_at_step` controls how much the image changes. Lower values change more; higher values stay closer to the input.

| Setup | Steps | CFG | Sampler / scheduler | Start → end | Depth | Canny |
|---|---:|---:|---|---|---:|---:|
| SDXL, node defaults | 32 | 5.0 | `dpmpp_sde` / `karras` | 15 → 32 | 0.5 | 0.8 |
| MOSS, reference | 25 | 2.5 | `er_sde` / `simple` | 6 → 14 | 1.0 | 0.6 |
| MOSS SFT example | 25 | 2.5 | `er_sde` / `simple` | 6 → 20 | 1.0 | 0.6* |
| MOSS base example | 40 | 4.0 | `euler` / `simple` | 10 → 35 | 1.0 | off* |
| MOSS turbo example | 24 | 1.0 | `euler_ancestral` / `simple` | 8 → 20 | 0.6 | 0.6* |

\* These examples have `keep_artifacts` off, so the canny LoRA is not applied.

The step range must satisfy `0 <= start_at_step < end_at_step <= steps`.

### How the MOSS passes work

1. The input image is encoded and noise is added at the level of `start_at_step`.
2. **Pass 1, layout.** The depth map and `moss_depth_lora` lock the large shapes, perspective and depth.
3. **Pass 2, detail.** It continues from `end_at_step` to `steps`:
   - `keep_artifacts` **off**: the original image is the reference, which leaves more creative freedom.
   - `keep_artifacts` **on**: a canny map and `moss_canny_lora` hold the input's edges tightly.
4. `moss_leftover_noise_handoff` sets how the passes connect. **Off:** pass 2 adds fresh noise, like a second image-to-image pass. **On:** both passes form one continuous run.

If `end_at_step` equals `steps`, pass 2 does not run, so `keep_artifacts` and the LoRA 4 model strength have no effect.

### PULSE upscaling

PULSE is a compact upscaler designed for NPUs and low-cost hardware. ComfyUI's standard upscale loader does not support it, so Arch Forge includes its own.

1. Put a PULSE `.safetensors` file, such as `4xLocalSRPhoto_PULSE-96x12.safetensors`, in `ComfyUI/models/upscale_models/`.
2. In **Upscale**, select it and turn on `npu upscaler`.

Despite the switch's name, the model runs on the device ComfyUI uses, normally your GPU. Turn the switch off for every other upscale model.

### Perspective straightening

This corrects a tilted camera and converging verticals. It detects lines, estimates the vertical vanishing point, and rotates the virtual camera to match.

- It works best on facades and buildings with clear vertical edges.
- Start with `perspective_strength` at `0.70–0.85` and keep `perspective_auto_crop` on.
- It returns the image unchanged when the evidence is weak, so no change can be the correct result.
- It never straightens horizontally, because that would distort streets, tunnels and corner views.
- It accepts one image at a time, not batches.
- Leave it off for deliberately tilted, organic or fisheye images.

### Parameter reference

The node opens with every group collapsed and shows only the fields of the selected engine.

<details>
<summary><strong>Models and Prompts</strong></summary>

| Parameter | Engine | Description |
|---|---|---|
| `workflow` | Both | `SDXL` (default) or `MOSS` |
| `checkpoint_name` | SDXL | SDXL checkpoint |
| `vae_name` | SDXL | Replaces the checkpoint's VAE. Default: `Checkpoint VAE` |
| `moss_unet_name`, `moss_clip_name`, `moss_vae_name` | MOSS | Diffusion model, text encoder and VAE |
| `lora_name_1` … `lora_name_4` | Both | Optional LoRAs. In MOSS, slot 4's model part applies to pass 2 only; its text-encoder part applies to both |
| `lora_strength_*_model`, `lora_strength_*_clip` | Both | Strength on the model and the text encoder |
| `positive_prompt` | Both | Scene, materials, lighting, atmosphere and camera |
| `negative_prompt` | Both | What to avoid. Has no effect at CFG 1.0 |

</details>

<details>
<summary><strong>Canny and Depth</strong></summary>

| Parameter | Engine | Default | Description |
|---|---|---:|---|
| `canny_controlnet` | SDXL | – | Canny ControlNet |
| `canny_strength` | Both | 0.8 | ControlNet strength, or canny LoRA strength in MOSS |
| `canny_start` / `canny_end` | SDXL | 0.0 / 0.9 | Part of the sampling where canny applies |
| `canny_enable_threshold` | SDXL | on | Use the two thresholds below |
| `canny_threshold_low` / `canny_threshold_high` | SDXL | 0.2 / 0.8 | Edge detection thresholds |
| `moss_canny_lora` | MOSS | None | Canny control LoRA, required when `keep_artifacts` is on |
| `keep_artifacts` | MOSS | off | Hold the input's edges in pass 2 |
| `moss_canny_low` / `moss_canny_high` | MOSS | 120 / 220 | Edge detection thresholds. Lower values find more detail |
| `moss_canny_resolution` | MOSS | 1024 | Canny map resolution |
| `depth_controlnet` | SDXL | – | Depth ControlNet |
| `moss_depth_lora` | MOSS | None | Depth control LoRA, required |
| `depth_strength` | Both | 0.5 | ControlNet strength, or depth LoRA strength in MOSS |
| `depth_start` / `depth_end` | SDXL | 0.2 / 0.7 | Part of the sampling where depth applies |
| `depth_resolution` | Both | 1024 | Depth map resolution |
| `depth_midas_a` | Both | 6.28 | MiDaS angle parameter |
| `depth_midas_bg_threshold` | Both | 0.1 | MiDaS background threshold. The MOSS reference uses 0.5 |

</details>

<details>
<summary><strong>Sampling</strong></summary>

| Parameter | Default | Description |
|---|---:|---|
| `seed` | 0 | Keep it fixed when comparing settings |
| `steps` | 32 | Total steps in the schedule |
| `cfg` | 5.0 | How strongly the prompt is followed |
| `sampler_name` / `scheduler` | `dpmpp_sde` / `karras` | ComfyUI sampler and scheduler |
| `start_at_step` | 15 | First step that runs |
| `end_at_step` | 32 | Last step in SDXL; change from pass 1 to pass 2 in MOSS |
| `moss_leftover_noise_handoff` | off | MOSS: join both passes into one continuous run |

</details>

<details>
<summary><strong>Ambient occlusion (SSAO)</strong></summary>

| Parameter | Default | Description |
|---|---:|---|
| `enable_ssao` | on | Adds contact shading after decoding |
| `ssao_resolution` | 512 | Depth map resolution for SSAO |
| `ssao_strength` | 0.3 | Shading intensity |
| `ssao_radius` | 2.0 | Shading radius |
| `ssao_blur` | 2.0 | Shading blur |
| `ssao_enable_specular` / `ssao_specular_threshold` | on / 200 | Protects bright highlights |
| `ssao_tile_size` | 1 | SSAO tile size |
| `ssao_blend_factor` | 0.2 | Amount mixed into the image |
| `ssao_blend_mode` | `multiply` | `multiply` keeps contrast better than `normal` |

It works best as light depth shading, not as a strong effect.

</details>

<details>
<summary><strong>Upscale, Sharpen and Persp Straighen</strong></summary>

| Parameter | Default | Description |
|---|---:|---|
| `upscale_model` | – | Model from `models/upscale_models/`. Always required |
| `npu upscaler` | off | Load the selected file as a PULSE model |
| `enable_lucy` | on | Lucy-Richardson sharpening |
| `lucy_iterations` / `lucy_kernel_size` | 3 / 5 | Lucy settings. The kernel size must be odd |
| `enable_final_sharpen` | on | Final sharpening |
| `sharpen_radius` / `sharpen_sigma` / `sharpen_alpha` | 1 / 1.0 / 0.5 | Final sharpening settings |
| `enable_perspective_correction` | off | Straighten tilt and converging verticals |
| `perspective_strength` | 1.0 | Amount of the detected correction to apply |
| `perspective_auto_crop` | on | Crop the empty borders and keep the aspect ratio |

If the image looks grainy, lower `lucy_iterations` or turn off the final sharpening. **Persp Straighen** is spelled as it appears in the node.

</details>

## 360° panoramas

These nodes work with 2:1 equirectangular panoramas, from any model that can generate them.

```text
Panorama latent ─► Circular VAE Decode ─► Seam Fix ─► Slicer ─► 3D Viewer
                                                      (views + camera_json)
```

To build a panorama around a photo, use **Photo to 360° Panorama**. It keeps the photo's surroundings on the front and marks everything else for repainting: the rest of the panorama, plus the subject if you connect its mask to `subject_mask`. Use a photo with a real setting, because a plain studio background would be kept too. Encode the output with VAE Encode, connect the mask to Set Latent Noise Mask, and sample at denoise 1.0. The complete style workflows do this for their 360° step.

To view a panorama without slicing it, connect it to `equirect_image` on the viewer.

| Node | Main settings |
|---|---|
| **Circular VAE Decode** | `pad_latent_cols` (16): how far the image wraps around while decoding. Use it in place of **VAE Decode** |
| **Seam Fix** | `mode` and `seam_width_px` (32) |
| **Photo to 360° Panorama** | `fov_deg` (60) and `pitch_deg` (0) describe the photo's camera; -20 means it looks down 20°. `mask_grow_px` (24) sets how far the repainting reaches into the kept photo |
| **Slicer** | `preset`, `face_size` (1024), `fov_deg` (90), `pitch_deg` (0), `yaw_offset_deg` (0) |

**Seam Fix modes**

- `feather_blend`: blends both edges together. Use it for faint seams.
- `roll_50_for_inpaint`: moves the seam to the centre and outputs a `seam_mask`. Inpaint the masked area, then use a second Seam Fix node with `unroll_50` to move everything back.

**Slicer presets**

- `cubemap_6`: front, right, back, left, up and down at 90° each. `fov_deg` and `pitch_deg` are ignored.
- `ring_4`, `ring_6`, `ring_8`: evenly spaced views around the horizon.

`camera_json` records the direction and field of view of every slice, so the viewer can put each one back in place.

## 3D viewer

An interactive viewport inside the node. Drag to look around, scroll to zoom, and use **Reset** to return to the starting view.

| Input | Shows |
|---|---|
| `model_3d` | A model from ComfyUI's **Mesh to File3D** or another File3D node |
| `glb_path` | A `.glb` file: a full path, or a path inside ComfyUI's output, input or temp folder |
| `equirect_image` | A panorama. With a model connected, it becomes the sky behind it |
| `views` + `camera_json` | The slices from the Slicer |
| `camera_path` | Plays the camera move on the model |
| `background_3d` | The ground and surroundings from **Scene Background**, in place of the flat sky |

Every input is optional. A model is shown first, then slices, then the panorama. `model_3d` takes priority over `glb_path`. The first animation stored in the GLB plays automatically.

With a camera path connected, **Free look** stops the move so you can inspect the model, and **Play path** starts it again. Models with an emissive texture also get a **Glow** button, which turns the halo on and off.

## 3D presentation video

**Camera Path** drives both the viewer and the final render, so you can approve the shot before rendering it.

```text
Mesh to File3D ─┬─► 3D Viewer         (live preview)
                └─► 3D Video Render   (MP4)
Camera Path ────┴─► camera_path on both
```

### Camera moves

| Move | What happens | Good for |
|---|---|---|
| `orbit` | Circles the model at a constant speed. A 360° sweep loops seamlessly | Portfolio loops, full overview |
| `arc` | Swings gently from one side to the other | A main facade |
| `dolly_in` | Moves closer | Drawing attention to the design |
| `crane_up` | Rises from near ground level | Showing scale |
| `hero_reveal` | Comes down and in from a high, distant view | Opening shots |
| `flythrough` | Travels straight through the model | Interiors, streets, tunnels |

| Setting | Default | Description |
|---|---:|---|
| `resolution` | 1920x1080 | 720p, 1080p, 1440p and 4K in 16:9; also 1:1, 4:5 and 9:16 |
| `seconds` / `fps` | 8 / 24 | Up to 3600 frames in total |
| `fov_deg` | 35 | 25–40 suits exteriors; 60–75 suits interiors |
| `distance` | 1.0 | 1.0 frames the whole model. Not used by `flythrough` |
| `elevation_deg` | 18 | Camera height angle. Not used by `flythrough` |
| `start_azimuth_deg` | 30 | Starting direction. 0 faces the model's front |
| `sweep_deg` | 360 | Rotation for `orbit`, `arc` and `hero_reveal`. The last two stop at 180° |
| `look_at_height` | 0 | From -1 to 1. 0 is the model's centre. For `flythrough`, the camera height |
| `reverse` | off | Plays the move backwards |

### A background with depth

A panorama used as sky is infinitely far away, so the building seems to slide over it. These nodes rebuild the space of the photo instead, using ComfyUI's own MoGe nodes:

```text
Full photo ─► Run MoGe Inference ─► Photo Scene ─┬─► photo_fov, pitch_deg ─► Photo to 360° Panorama
              Remove Background ───►             ├─► pixal3d_fov ─► Pixal3D Conditioning
                                                 └─► scene ─► Place Building ◄─ Pixal3D mesh
Panorama ─► Run MoGe Panorama Inference ─► Scene Background ◄─ scene
                                                 └─► background_3d on the viewer and the video
Place Building scene ─► Camera Path
```

- **Photo Scene** needs MoGe run on the full photo, not the crop. `pixal3d_fov` is already converted to the crop, so keep `pad_factor` the same as on **Crop Image to Mask**.
- **Place Building** takes the unrotated Pixal3D mesh and replaces **Rotate Mesh**. It matches the mesh to MoGe's depth inside the mask. Sizes are in metres, but they are estimates: do not use them as survey data.
- **Scene Background** keeps the view from the photo's camera unchanged and adds parallax everywhere else. Without `panorama_geometry` it makes a flat ground and a dome.
- With `scene` connected, **Camera Path** opens on the photo's own view. `fov_deg`, `distance`, `elevation_deg` and `start_azimuth_deg` are then not used, `arc` and `hero_reveal` move away from the photo, and `reverse` ends on it.

| Setting | Default | Description |
|---|---:|---|
| `ground` | auto | Reads the camera's tilt from the ground and the building's walls. `manual` uses `pitch_deg` |
| `clear_radius` | 1.8 | Space kept free for the camera, in photo-camera distances. Nearer objects move out to its edge |
| `dome_radius` | 8 | Distance of the sky and horizon. Smaller gives more parallax |

Surfaces the photo's camera could not see are stretched, which shows most on long sweeps. The building casts no shadow on this ground. A light video-to-video pass over the finished clip could add contact shadows and haze; the workflows do not include one.

MoGe's model weights are licensed for non-commercial use (CC BY-NC-SA 4.0). Check this before using the results in paid work.

### Camera moves to music

```text
Load Audio ─┬─► Rhythm Feature Extractor ─► feature ─┐
            │   Camera Path ────────► camera_path ───┴─► Audio Camera Motion ─► camera_path on the viewer and the video
            └─► audio on 3D Video Render
```

The extractor comes from the [RyanOnTheInside](https://github.com/ryanontheinside/ComfyUI_RyanOnTheInside) node pack. Any of its `FEATURE` outputs works, including MIDI and pitch; `beat_locations` suits most music. Leave `frame_count` at 0 so it covers the whole track.

| Setting | Default | Description |
|---|---:|---|
| `push_in` | 0.06 | How far each beat moves the camera in. 0 turns it off |
| `speed` | 1.0 | Extra speed on the beats. The route and the length stay the same. 0 turns it off |
| `release` | 0.2 | Seconds each beat takes to fade |

The first frame is never changed, and looping orbits still loop. To loop the music too, set `seconds` to a whole number of bars: bars × 240 / BPM. The viewer previews the motion without sound.

### Glow and bloom

Image-to-3D models paint neon and lit windows as plain colour, so they go dark with the rest of the scene. **Emissive Texture** picks the bright, saturated areas of the texture and makes them shine. Place it right after ComfyUI's **Apply Texture to Mesh**, and preview `emissive_map` to see what will glow.

| Setting | Default | Description |
|---|---:|---|
| `strength` | 3.0 | Brightness of the glow. Bloom needs more than 1 |
| `brightness_threshold` | 0.55 | Raise it if surfaces glow that should not |
| `saturation_threshold` | 0.4 | Keeps white and grey surfaces from glowing |
| `softness` | 0.1 | How gradually the glow starts |
| `colours` | `all` | `warm` limits it to red to yellow, such as lit windows |

Then set `bloom` on the video node to add a halo; start at 0.5. Bloom affects everything brighter than white, including strong sunlight on pale walls. Glowing areas do not light the surfaces around them. The glow is stored in the GLB, so other glTF viewers can show it too.

### Textures as separate files

A GLB keeps its textures inside the model file. To get them as PNG files as well, connect **Mesh to File3D** to `model_3d` on **Save Textures**, or enter a saved GLB in `glb_path`. The files go to `output/ArchForge/textures`, named after their use:

| File ends in | Contents |
|---|---|
| `base_color` | Colour, with transparency if the model has it |
| `metallic_roughness` | Roughness in the green channel, metalness in the blue channel |
| `occlusion_roughness_metallic` | The same, with ambient occlusion in the red channel |
| `normal` | Surface detail (OpenGL, green up) |
| `emissive` | Glow, from **Emissive Texture** |

Only the textures the model has are saved. PNG textures are copied unchanged, and other formats are converted. The GLB is not modified.

### Render settings

| Setting | Default | Description |
|---|---:|---|
| `background` | `studio_light` | `studio_light`, `studio_dark` or `white` |
| `panorama` | – | Optional 2:1 image that replaces the background and lights the model |
| `background_3d` | – | Optional ground and surroundings from **Scene Background**, shown in place of the flat sky. Turn `plinth` off, and keep `panorama` connected for the light |
| `audio` | – | Optional soundtrack. Starts with the video and is cut to its length |
| `plinth` | on | Round display base. Turn it off for `flythrough` |
| `shadows` | on | Sun shadows |
| `sun_intensity` | 2.0 | Sun brightness |
| `sun_azimuth_deg` / `sun_elevation_deg` | 55 / 45 | Sun direction and height |
| `environment_intensity` | 1.0 | Brightness of the light from the surroundings |
| `supersample` | 2 | 2 gives cleaner edges; 1 uses much less VRAM |
| `max_texture_size` | 2048 | Larger model textures are scaled down |
| `quality` | `presentation` | `presentation`, `web` or `draft`, from largest to smallest file |
| `bloom` | 0 | Halo around very bright areas. 0 turns it off |
| `play_model_animation` | on | Plays the first animation stored in the GLB |
| `free_vram_first` | on | Unloads diffusion models before rendering |
| `filename_prefix` | `ArchForge/presentation` | Location and name inside ComfyUI's output folder |

The node outputs `video`, `poster` (the first frame as an image) and `video_path`. Files are H.264 MP4, with sound when `audio` is connected. ComfyUI's **Cancel** button stops a render and removes the unfinished file.

### Low VRAM by design

- Diffusion models are unloaded before rendering starts.
- Frames go to the video file one at a time, so a longer clip needs no more memory.
- Rendering runs in a separate process that returns all its VRAM when it ends.

The largest cost is usually the render buffers. These are **calculated estimates, not measurements**:

| Video size | `supersample` 1 | `supersample` 2 |
|---|---:|---:|
| 1280×720 | ~30 MB | ~120 MB |
| 1920×1080 or 1080×1920 | ~65 MB | ~265 MB |
| 2560×1440 | ~120 MB | ~470 MB |
| 3840×2160 | ~265 MB | ~1.1 GB |

Bloom adds about a third to these figures. Add about 22 MB for each 2048 px texture, including an emissive one, or 6 MB at 1024 px, plus the model's geometry and the graphics driver's own use. The ComfyUI console prints an estimate for every render.

If memory is tight, set `supersample` to 1 first, then `max_texture_size` to 1024.

### Limits

- Models must be GLB or glTF. GLB is safer, because it keeps textures in the same file.
- The viewer's lighting is simpler than the video's. Framing is designed to match; brightness and shadows will differ.
- Draco-compressed models may also need the `DracoPy` Python package for rendering.
- Only the first animation in a file is played.

## Example workflows

Drag a file from [`examples/`](examples) into ComfyUI, then select your own models: the file names saved in the examples will differ from yours.

| File | Engine | Shows |
|---|---|---|
| `scifi-tunnel-arch-forge.json` | SDXL | Generates a tunnel view, then enhances it |
| `brutalist-megastructure.json` | SDXL | Generates a brutalist space station, then enhances it |
| `archforge-moss-base.json` | MOSS | Corridor and neon portal with a base model |
| `archforge-moss-sft.json` | MOSS | Hillside megastructure at dusk with an SFT model |
| `archforge-moss-brutalist.json` | MOSS | Brutalist pavilion with vertical gardens |
| `archforge-MOSS-turbo.json` | MOSS | Turbo model with PULSE upscaling |

The two SDXL examples also use the Comfyroll node pack (nodes starting with `CR`). 
### Complete style workflows

Each of these goes from a text prompt to a finished video with the Arch Forge nodes. The hillside and cyberpunk versions also use glow and bloom. They create their own concept image, so you do not need an input file.

| MOSS | SDXL | Style | Video |
|---|---|---|---|
| `3D-MOSS-hillside-megastructure.json` | `3D-hillside-megastructure.json` | Monumental terraced city at dusk | 10 s reveal from above, 1920×1080 |
| `3D-MOSS-cyberpunk-street.json` | `3D-cyberpunk-street.json` | Rainy neon street block at night | 8 s arc, vertical 1080×1920 |
| `3D-MOSS-metaverse-plaza.json` | `3D-metaverse-plaza.json` | Bright low-poly landmark, inspired by social worlds such as Decentraland | 13.7 s looping orbit to music, 1920×1080 |

```text
1. Concept image ─► Arch Forge ─► 3. Image to 3D (Pixal3D) ─► 4. 3D Viewer + 3D Video Render
2. 360° panorama ─► Photo to 360° Panorama ─► inpaint ─► Circular VAE Decode ─► Seam Fix ─► Slicer ─► 3D Viewer
                                    ▲                                         └─► ground, surroundings and light for group 4
   camera and subject mask from group 3 (MoGe and Remove Background on the full picture)
```

They need a current ComfyUI with its built-in Pixal3D nodes, both [node packs](#2-install-the-node-packs-it-uses) and extra models. The **Read me first** note inside each workflow lists the models with download links. To start from your own sketch, connect a **Load Image** node to `input_image` in place of the generated concept.

The MOSS versions make the 360° world with [MOSS-Image 360](https://huggingface.co/jimmycarter/moss-image-360), a 10 GB model. After downloading it, rename it to `moss_image_360.safetensors` and put it in `diffusion_models`.

MoGe reads the camera from the finished picture, so the panorama, the 3D model and the video share one camera, and the video opens on the picture's own view. See [A background with depth](#a-background-with-depth).

The plaza model is reduced to 40,000 triangles, Decentraland's limit for four parcels. Check scale, materials and file size yourself before publishing a scene. Arch Forge is not affiliated with Decentraland.

## Benchmarks

Measured by the developer on an NVIDIA GeForce RTX 3060 (12 GB, `LOW_VRAM` mode), Windows, PyTorch 2.11.0+cu130. The 3D video renderer has not been benchmarked yet.

### MOSS, version 1.1.1 (December 13, 2026)

All runs start from the same 25-step MOSS image (about 110–113 s, included in the total) and upscale 2× to 1984×1984.

| Configuration | Upscaler | Refinement sampling | Total time | Compared with Arch Forge |
|---|---|---:|---:|---:|
| **Arch Forge** | PULSE | 43.38 s | **197.14 s** (3m 17s) | – |
| **Arch Forge** | RealESRGAN x2 | 43.86 s | **201.32 s** (3m 21s) | – |
| Impact Pack, tiled | RealESRGAN x2 | 608.98 s | 735.97 s (12m 16s) | 3.66× as long |
| Impact Pack | RealESRGAN x2 | 768.92 s | 890.11 s (14m 50s) | 4.42× as long |
| Impact Pack* | PULSE | 782.00 s | 909.47 s (15m 09s) | 4.61× as long |

Each Impact Pack row is compared with the Arch Forge run that uses the same upscaler. The difference comes from the method: Impact Pack enlarges first and then samples at high resolution (about 14.3–14.9 s per step), while Arch Forge samples at the original size (about 1.7–2.0 s per step) and enlarges afterwards.

\* Used a custom loader, because ComfyUI's loader [does not support PULSE yet](https://github.com/chaiNNer-org/spandrel/issues/336#issuecomment-7675422962). PULSE is by [@HerRei](https://github.com/HerRei/local-upscale).

**Limits of these measurements**

- One run per configuration, with no repeated medians and no controlled cold or warm start.
- The settings are not matched. Arch Forge runs 17 + 5 refinement steps at the original size; Impact Pack runs 25 or 32 at high resolution.
- They compare time only, not image quality.

<details>
<summary><strong>SDXL, version 1.0 (November 10, 2026)</strong></summary>

Time from the start of the second SDXL sampling call to the end of the workflow. The initial 25-step image generation is not included.

| Configuration | Steps | Sampling | After sampling | Total |
|---|---:|---:|---:|---:|
| Arch Forge 2× | 17 | 41.19 s | 11.79 s | 52.98 s |
| Impact Pack 2× | 20 | 175.04 s | 22.37 s | 197.41 s |
| Arch Forge 4× | 17 | 40.42 s | 33.92 s | 74.34 s |
| Impact Pack 4× | 20 | 1,649.58 s | 891.22 s | 2,540.80 s (42m 21s) |

Impact Pack took 3.73× as long at 2× and 34.18× as long at 4×. Its final 4× decode was flagged `valid_timing: false`, so treat that row as indicative only.

[Benchmark files](https://drive.google.com/drive/folders/1XNS9gTpFzeOiOHFKHRbmMNiWj1JOyIaf)

</details>

## Troubleshooting

### Installation and interface

| Problem | Solution |
|---|---|
| The nodes do not appear | Check that the folder is directly inside `ComfyUI/custom_nodes/`, restart, and look for an Arch Forge import error in the console |
| The panel looks old, or fields are missing | Restart ComfyUI, press `Ctrl+Shift+R`, and add a **new** Arch Forge node. Saved nodes keep their old fields |
| A new model file is not listed | Press `R` in ComfyUI to refresh the lists |
| "ArchForge requires registered node …" | Install the [node pack](#2-install-the-node-packs-it-uses) that provides the named node, then restart |
| Error mentions `depth_images` or `tile_size` | WAS Node Suite v3 is installed. Replace it with [WAS Node Suite (Revised)](#2-install-the-node-packs-it-uses), or turn SSAO off |

### Upscaler

| Problem | Solution |
|---|---|
| `TextEncodeMOSSImageEdit` is missing | Update ComfyUI |
| MOSS asks for a model or LoRA | Select the model, text encoder, VAE and depth LoRA. With `keep_artifacts` on, select the canny LoRA too |
| MOSS results look wrong with default settings | Use the MOSS [starting settings](#starting-settings) |
| PULSE model does not load | Turn on `npu upscaler` and select a PULSE `.safetensors` file |
| Another upscale model does not load | Turn off `npu upscaler` |
| Out of memory | Use a smaller input image or fewer LoRAs, or a smaller upscale factor |
| Perspective does not change | Try strength `1.00` on an image with clear verticals. No change can be intentional |
| OpenCV import error | Install `requirements.txt` with ComfyUI's Python |

### 3D and video

| Problem | Solution |
|---|---|
| "needs extra packages" | Run the exact command shown in the error, then restart ComfyUI |
| Another node pack breaks after installing Arch Forge | It probably does not support numpy 2. Update that pack |
| The viewer stays on "Loading Three.js scene…" or shows an error | Check that the browser can reach `esm.sh` |
| The model is not found | Use a full path, or a path relative to the output, input or temp folder |
| Speckles in the shadows | Raise or turn the sun, or turn off `shadows` |
| The video is too bright or flat | Lower `environment_intensity`, then adjust `sun_intensity` |
| The camera hits a disc in a flythrough | Turn off `plinth` |
| The building leans or the ground is tilted | Set `ground` to `manual` on **Photo Scene** and enter the photo's angle in `pitch_deg` |
| Things in the background stretch | Shorten the sweep, raise `clear_radius`, or disconnect `panorama_geometry` from **Scene Background** |
| Too much of the model glows | Raise `brightness_threshold` on **Emissive Texture**, or set `colours` to `warm` |
| The render fails | The node's error includes the renderer's log. Please add it to your [issue](https://github.com/jilt/ArchForge/issues) |

## Project structure

```text
ArchForge/
├── __init__.py             # registers the nodes
├── arch_forge_node.py      # creative upscaler (SDXL and MOSS)
├── pulse_arch.py           # PULSE / LocalSR upscaler
├── perspective/            # line detection, vanishing point, correction, crop
├── equirect_seam_fix.py    # circular VAE decode and seam fix
├── equirect_slicer.py      # panorama slicer
├── equirect_photo.py       # photo onto the front of a panorama
├── photo_scene.py          # photo camera, building placement and background geometry
├── viewer_3d.py            # 3D viewer node
├── camera_path.py          # camera moves shared by viewer and video
├── camera_audio.py         # camera motion from music
├── model_source.py         # GLB and File3D input handling
├── video_render_3d.py      # GLB → MP4 node
├── emissive_texture.py     # glow texture for meshes
├── save_textures.py        # GLB textures → PNG node
├── render_worker.py        # renderer, runs as a separate process
├── web/                    # grouped panel and Three.js viewer
├── examples/               # workflows and pictures
├── skills/arch-forge/      # reference for AI coding agents
└── requirements.txt        # packages for all nodes
```

## Roadmap

- Outdoor-building example workflow.
- Benchmark medians from repeated runs on more GPUs.

Bug reports and ideas are welcome in [Issues](https://github.com/jilt/ArchForge/issues). You can support the project on [Ko-fi](https://ko-fi.com/jeeltcraft).

## Changelog

### v1.2.0
- Added **Arch Forge Camera Path** and **Arch Forge 3D Video Render** for low VRAM GLB → MP4 presentations.
- The 3D viewer accepts ComfyUI File3D models, plays camera paths and GLB animations, and can show a panorama behind a model.
- Added **Arch Forge Photo to 360° Panorama**, which builds the 360° background around a photo.
- Added **Arch Forge Photo Scene**, **Place Building** and **Scene Background**: MoGe on the full photo sets the camera, the building's size and distance, and a background with parallax.
- Added **Arch Forge Audio Camera Motion**, and an `audio` input on 3D Video Render.
- Added **Arch Forge Emissive Texture**, with bloom in the video and the 3D viewer.
- Added **Arch Forge Save Textures**, which saves the textures of a GLB as PNG files.
- Workflows saved with the first versions of Arch Forge load with their values in the right fields again.
- Rewrote the README, including documentation for the 360° nodes.
- Added three complete style workflows, each in a MOSS and an SDXL version.

### v1.1.1
- Added built-in **PULSE / LocalSR** upscaler support.
- Added MOSS 2× benchmarks against Impact Pack on an RTX 3060 12 GB.
- Updated the example workflows and added turbo and brutalist MOSS workflows.

<details>
<summary><strong>Earlier versions</strong></summary>

### v1.1.0
- Added the **workflow** switch (SDXL / MOSS). The panel shows only the fields of the selected workflow.
- Added the two-pass MOSS flow with depth and canny control LoRAs, `keep_artifacts` and the optional leftover-noise handoff.
- Added a fourth LoRA slot.
- Removed the **Persp wrap** button.
- Validation now checks only the selected workflow's models.
- Added MOSS reference images.

### v1.0.2
- Reorganized the panel into groups.
- Added optional ambient occlusion based on MiDaS depth.
- Added optional Lucy-Richardson sharpening.
- Replaced the perspective correction with a more conservative method: robust line evidence, a confidence check, valid cropping and no automatic horizontal correction.
- Added `scifi-tunnel-arch-forge.json`.

### v1.0.1
- Added automatic perspective straightening.

### v1.0.0
- First release: SDXL enhancement with three LoRA slots, Canny and Depth ControlNet, upscaling and sharpening.

</details>

## Credits

- Built by [jeeltcraft](https://www.jeeltcraft.com/).
- Built on ComfyUI, SDXL, MOSS-Image, ControlNet and OpenCV. The 3D viewer uses [Three.js](https://threejs.org/), and the video renderer uses [pygfx](https://github.com/pygfx/pygfx) and [PyAV](https://github.com/PyAV-Org/PyAV).
- PULSE is based on Philip Hofmann's [PULSE](https://huggingface.co/Phips/PULSE) specification and [HerRei/localsr-models](https://huggingface.co/HerRei/localsr-models) (both MIT).
- Perspective straightening is informed by [metamountain/Perspective-Correction](https://github.com/metamountain/Perspective-Correction).

## License

Arch Forge is free software: you can redistribute it and/or modify it under the terms of the [GNU General Public License](LICENSE) as published by the Free Software Foundation, either version 2 of the License, or (at your option) any later version. The bundled PULSE code (`pulse_arch.py`) is based on MIT-licensed work; see [Credits](#credits).
