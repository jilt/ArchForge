# Arch Forge

**A local, creative upscaler for architectural and sci-fi imagery in ComfyUI.**
Feed it a drawing, clay render, viewport capture or concept image, depth map based creative upscaler. Get back a finished, upscaled architectural or 3D conversion ready image, generated on your own low VRAM GPU, in one node.

![Perspective](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/9d0c08a1-b22c-49e1-8e3d-6aafee4f549b.jpeg) ![scifi](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/bb895aa8-f579-4e1f-9810-a018cc76c278.jpeg)

---

| Input | SDXL output |
|---|---|
| ![before](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/HVQWq13X0AAAZaQ.jpg) | ![after](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/HVQWqUZXgAESXIm.jpg) |

| Input | MOSS output |
|---|---|
| ![MOSS input](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/urban-purple-jungle_00009_.png) | ![MOSS output](https://raw.githubusercontent.com/jilt/ArchForge/refs/heads/main/examples/stray-moss_00048.png) |

## Benchmarks

### Version 1.1.1 — MOSS benchmark comparison with Impact Pack and [PULSE upscaler](https://github.com/HerRei/local-upscale)

Developer-run measurements collected on December 13, 2026, on an NVIDIA GeForce RTX 3060 (12 GB VRAM, `LOW_VRAM`), Windows, and PyTorch 2.11.0+cu130. All five runs start from the same 25-step base MOSS generation (`juggernaut_moss_turbo_v1_fp8_scaled.safetensors`, ~110–113 s) and upscale 2× to **1984×1984**.

| Configuration | SR Upscaler | Refinement Sampling | Total Elapsed Time | Ratio vs. Arch Forge |
|---|---|---|---:|---:|
| **Arch Forge 1.1.1 (MOSS)** | PULSE (`4xLocalSRPhoto_PULSE-96x12`) | 17 + 5 steps (43.38 s) | **197.14 s** (3m 17s) | 1.00× |
| **Arch Forge 1.1.1 (MOSS)** | `RealESRGAN_x2plus.pth` | 17 + 5 steps (43.86 s) | **201.32 s** (3m 21s) | 1.02× |
| Impact Pack (Tiled) | `RealESRGAN_x2plus.pth` | 25 steps (608.98 s) | 735.97 s (12m 16s) | 3.66× slower (vs. AF RealESRGAN) |
| Impact Pack | `RealESRGAN_x2plus.pth` | 32 steps (768.92 s) | 890.11 s (14m 50s) | 4.42× slower (vs. AF RealESRGAN) |
| Impact Pack | PULSE (`4xLocalSRPhoto_PULSE-96x12`) | 32 steps (782.00 s) | 909.47 s (15m 09s) | 4.61× slower (vs. AF PULSE) |

On an RTX 3060 12 GB in `LOW_VRAM` mode, **Arch Forge completes the full MOSS generation + 2× upscale in ~3.3 minutes**, compared to **12.3–15.2 minutes** with Impact Pack—**3.66× to 4.61× faster end-to-end**, and **~9× faster** on the upscale/refinement stage alone. Impact Pack decodes, enlarges to target resolution, and then runs 25–32 diffusion steps at ~14.3–14.9 s/it; Arch Forge runs its two MOSS refinement passes at native resolution (~1.7–2.0 s/it), then applies optional SSAO and the final neural enlargement (`PULSE` or `RealESRGAN`) in pixel space.

#### Measurement limits (v1.1.1)

- One capture per configuration; no repeated-run medians or controlled cold/warm comparison.
- Arch Forge runs 17 + 5 native-resolution refinement steps with depth/style LoRAs and SSAO, whereas Impact Pack runs 25 (tiled) or 32 (untiled) high-resolution refinement steps; these are observed end-to-end workflow timings, not matched-settings speedups or image-quality comparisons.
- Impact Pack's PULSE run used a minimal local `spandrel.ImageModelDescriptor` loader wrapper because `spandrel` does not yet register PULSE natively.

<details>
<summary><strong>Version 1.0 — SDXL benchmark comparison with Impact Pack (Nov 10, 2026)</strong></summary>

Developer-run measurements collected on November 10, 2026, on an NVIDIA GeForce RTX 3060 with 12 GB VRAM, Windows, and PyTorch 2.11.0+cu130. These results describe the tested version 1.0 configurations (SDXL engine), not every preset or later release.

The comparison measures elapsed time from the start of the second SDXL sampling call to workflow termination (`workflow_end_time - sampling_data[1].sampler_sample_start_time`). It excludes the initial 25-step image-generation sampler and includes downstream decoding, enlargement, finishing, and output saving where executed.

| Configuration | Recorded sampling steps | Sampling call | Time after sampling until workflow ends | Combined elapsed time |
|---|---:|---:|---:|---:|
| Arch Forge 2× | 17 | 41.19 s | 11.79 s | 52.98 s |
| Impact Pack 2× | 20 | 175.04 s | 22.37 s | 197.41 s |
| Arch Forge 4× | 17 | 40.42 s | 33.92 s | 74.34 s |
| Impact Pack 4× | 20 | 1,649.58 s | 891.22 s | 2,540.80 s (42 min 21 s) |

In these captures, the Impact Pack interval was 3.73× as long at 2× and 34.18× as long at 4×. Note that the Impact Pack 4× final decode was flagged `valid_timing: false` and should be treated as a diagnostic result.

- [Benchmark files](https://drive.google.com/drive/folders/1XNS9gTpFzeOiOHFKHRbmMNiWj1JOyIaf)

</details>

## Who it is for

Arch Forge is built for people who **already run ComfyUI** and want a repeatable, one-node way to enrich architectural images:

- Archviz freelancers and studios who want a private, no-per-render-fee enhancement pass on client material.
- Concept and environment artists (sci-fi, cyberpunk, game art) who need materials, lighting and detail added to a blockout without losing the layout.
- Anyone replacing a sprawl of preprocessing, ControlNet, upscale and sharpen nodes with one grouped control panel.

**Not for:** BIM/CAD-exact visualization, plugin-inside-your-modeller workflows, hosted/no-GPU use, or video pipelines. Cloud tools and host-software plugins are the better fit for those. Arch Forge trades convenience for control, privacy and zero per-image cost.

<details>
<summary><strong>Why Local</strong></summary>

| | Arch Forge | Typical paid cloud / plugin tools |
|---|---|---|
| Where it runs | Your GPU, inside ComfyUI | Vendor servers or a host-software plugin |
| Cost model | Free (MIT). Your hardware and electricity | Subscription and/or credits per render or upscale |
| Client material | Never uploaded by the node | Uploaded to the vendor service |
| Control | Models, LoRAs, ControlNets, samplers and post-production are all exposed | Curated presets and sliders |
| Setup | Install the node and a few node packs; bring your own models | Sign up and go |
| Best at | Repeatable, tweakable, private enhancement | Convenience, support, hosted capacity |

</details>

<details>
<summary><strong>Two engines, one node</strong></summary>

A **workflow** switch at the top of the node panel selects the engine. All post production effects (ambient occlusion, sharpening and perspective straightening) are shared

| | SDXL | MOSS |
|---|---|---|
| Structure guidance | Canny + Depth ControlNets | Depth control LoRA (pass 1), Canny control LoRA (pass 2, optional) |
| Models | SDXL checkpoint, up to 4 LoRAs | MOSS-Image model, text encoder and VAE, up to 4 LoRAs |
| Sampling | One img2img pass | Two passes: `start_at_step` → `end_at_step`, then `end_at_step` → `steps` |
| Good for | Fast local SDXL exploration on 8–12 GB GPUs | Detail-rich, prompt-faithful results with MOSS-Image |
</details>

## Custom node flow

```mermaid
flowchart TD
    IN([input_image]) --> SW{workflow switch}

    %% SDXL branch
    SW -->|SDXL| S_PRE[Canny Filter + MiDaS Depth]
    S_PRE --> S_CN[Apply Canny & Depth ControlNets<br/>+ LoRAs 1–4]
    S_CN --> S_SAMP[Single Img2Img Sampler<br/>start_at_step → end_at_step]
    S_SAMP --> S_DEC[SDXL VAE Decode]

    %% MOSS branch
    SW -->|MOSS| M_PRE[MiDaS Depth Map]
    M_PRE --> M_P1[Pass 1: Layout<br/>Depth Control LoRA + LoRAs 1–3<br/>start_at_step → end_at_step]
    M_P1 --> M_P2[Pass 2: Detail<br/>Optional Canny LoRA via keep_artifacts + LoRAs 1–4<br/>end_at_step → steps]
    M_P2 --> M_DEC[MOSS VAE Decode]

    %% Shared post-production
    S_DEC --> POST
    M_DEC --> POST
    subgraph POST [Shared Post-Production]
        SSAO[Optional MiDaS SSAO Blend] --> UP[Pixel-Space SR Upscale<br/>PULSE NPU Upscaler or Spandrel Model]
        UP --> SHARP[Optional Lucy + Final Sharpen]
        SHARP --> PERSP[Optional Perspective Straighten]
    end
    POST --> OUT([Final Upscaled Image])
```

<details>
<summary><strong>Detailed breakdown of the SDXL and MOSS flows</strong></summary>

### SDXL flow
1. **Preprocessing:** Generates a Canny edge map (`Image Canny Filter`) and a MiDaS depth map (`MiDaS-DepthMapPreprocessor`) from `input_image`.
2. **Conditioning & LoRAs:** Loads the SDXL checkpoint, applies up to four LoRAs, and attaches the Canny and Depth ControlNets with their respective strength and start/end timing ranges.
3. **Sampling & Decode:** Encodes `input_image` to latent, runs one img2img pass from `start_at_step` to `end_at_step`, and decodes with the SDXL VAE.
4. **Shared Post-Production:** Passes the decoded image through optional SSAO, pixel-space SR upscaling (standard `spandrel` model or built-in PULSE via `npu upscaler`), optional Lucy + final sharpening, and optional perspective straightening.

### MOSS flow
The MOSS engine runs one schedule of `steps` and splits it into two sampler calls at `end_at_step`. Both calls use the same seed, sampler, scheduler, CFG, and prompts.

1. **Start:** `input_image` is encoded to a latent and noise is added at the level of `start_at_step`. Steps before `start_at_step` never run.
2. **Pass 1 (`start_at_step` → `end_at_step`, layout):** A MiDaS depth map is extracted from `input_image`. The model loads `moss_depth_lora` (`depth_strength`) plus LoRAs 1–3, and encodes the prompt together with the depth map. This pass locks large-scale layout, perspective, and depth.
3. **Pass 2 (`end_at_step` → `steps`, detail):** Continues from pass 1's result with LoRAs 1–4 (LoRA 4 is pass 2 only, and its CLIP is used by every text encode):
   - **`keep_artifacts` ON:** Adds `moss_canny_lora` (`canny_strength`), a Canny edge map, and the VAE in the text encoders to hold input edges tightly.
   - **`keep_artifacts` OFF:** Uses the original image as reference with no canny LoRA and no VAE in the encoders for more creative freedom.
4. **Noise handoff (`moss_leftover_noise_handoff`):**
   - **OFF (default):** Pass 1 finishes with a clean latent; pass 2 adds fresh noise and refines it like a second img2img pass.
   - **ON:** Pass 1 stops with its remaining noise and pass 2 adds none, acting as one continuous run that switches conditioning at `end_at_step`.
5. **Decode & Shared Post-Production:** Decodes with the MOSS VAE and runs the same SSAO, SR upscale (`PULSE` or `spandrel`), sharpening, and perspective-straighten chain as SDXL.

**Rules:** `0 <= start_at_step < end_at_step <= steps`. If `end_at_step == steps`, pass 2 has nothing left to run, so `keep_artifacts` and LoRA 4 do nothing.

**Ignored in MOSS:** `canny_start`, `canny_end`, `depth_start`, `depth_end`, `canny_threshold_*`, and the SDXL ControlNet/checkpoint fields.

**Reference MOSS settings:** steps `25`, cfg `2.5`, sampler `er_sde`, scheduler `simple`, start `6`, end `14`, depth strength `1.0`, canny strength `0.6`, Canny `120` / `220` at resolution `1024`, MiDaS `bg_threshold` `0.5`.

</details>

## Quick start

1. Install the node (see below) and restart ComfyUI. Hard-refresh the browser and add a **new** Arch Forge node (saved nodes keep an old widget list).
2. Connect a sketch, clay render, concept render or base architectural image to `input_image`.
3. Choose **SDXL** or **MOSS** with the switch at the top of the panel.
4. Open **Models** and pick your checkpoint (or MOSS model, text encoder and VAE), LoRAs, the ControlNets or control LoRAs, and an upscale model.
5. Open **Prompts** and describe materials, lighting, place and camera treatment.
6. Keep the default Canny and Depth values for the first run, with a fixed seed.
7. Enable post-processing one stage at a time and compare.
8. For visible keystone, open **Persp Straighen**, enable it, use Auto-crop, and start at strength `0.70` to `1.00`.

## Installation

### ComfyUI Manager / Registry
Search for **Arch Forge** in ComfyUI Manager and choose **Install**. Version 1.1.1 includes both the SDXL and MOSS workflows plus built-in PULSE (`npu upscaler`) support.

### Manual installation
```bash
cd ComfyUI/custom_nodes
git clone [https://github.com/jilt/ArchForge.git](https://github.com/jilt/ArchForge.git) arch_forge
cd arch_forge
../../python_embeded/python.exe -m pip install -r requirements.txt
```
Restart ComfyUI after installation, then hard-refresh the browser if the custom UI does not appear immediately.

### Requirements
- ComfyUI with a current frontend recommended.
- Python 3.10 or later.
- SDXL workflow: an SDXL-compatible checkpoint plus Canny and Depth ControlNets.
- MOSS workflow: the MOSS-Image models from [Comfy-Org/MOSS-Image](https://huggingface.co/Comfy-Org/MOSS-Image) (diffusion model, text encoder and VAE), the depth and canny control LoRAs, and a ComfyUI build that includes `TextEncodeMOSSImageEdit`.
- Optional PULSE upscaling: place a LocalSR PULSE `.safetensors` model (e.g., `4xLocalSRPhoto_PULSE-96x12.safetensors` from [HerRei/localsr-models](https://huggingface.co/HerRei/localsr-models)) in `ComfyUI/models/upscale_models/` and enable `npu upscaler` in the **Upscale** group. No extra Python packages required.
- An NVIDIA GPU; 8–12 GB VRAM is a practical starting point, but actual use depends on source resolution, models, LoRAs, ControlNets, selected upscaler and batch size.
- `opencv-python` and `numpy` for the native perspective-straightening helper (OpenCV LSD line detection; no separate perspective-correction node needed).

### Node packs it calls
| Dependency | Used for | Required? |
|---|---|---|
| [ComfyUI ControlNet Auxiliary Preprocessors](https://github.com/comfyorg/comfyui-controlnet-aux) | `MiDaS-DepthMapPreprocessor` for depth and SSAO depth maps; `CannyEdgePreprocessor` for MOSS | Required for the depth pipeline, SSAO and MOSS canny |
| [WAS Node Suite](https://github.com/WASasquatch/was-node-suite-comfyui) | `Image SSAO (Ambient Occlusion)`, `Image Lucy Sharpen`, SDXL `Image Canny Filter` | Required when SSAO, Lucy Sharpen or the SDXL workflow is used |

Core ComfyUI supplies the checkpoint, LoRA, ControlNet, sampler, VAE, ImageBlend, ImageSharpen and model-upscale nodes.

## Control groups
The custom UI starts compact and keeps all groups collapsed. Clicking a group shows its widgets and resizes the node to fit; the fields shown depend on the workflow switch.

| UI group | Main controls |
|---|---|
| **Models** | Checkpoint (SDXL) or MOSS model/text encoder/VAE, plus four LoRA slots and strengths |
| **Prompts** | Positive and negative prompts |
| **Canny** | Canny ControlNet (SDXL) or canny LoRA and `keep_artifacts` (MOSS), strength, thresholds |
| **Depth** | Depth ControlNet (SDXL) or depth LoRA (MOSS), strength/timing, MiDaS resolution and parameters |
| **Sampling** | Seed, steps, CFG, sampler, scheduler, and step range |
| **Ambient Occlusion** | MiDaS depth resolution, SSAO controls, and blend settings |
| **Sharpen** | Lucy sharpening and final sharpening controls |
| **Persp Straighen** | Native auto-straighten enable, strength, and crop control |
| **Upscale** | Selected ComfyUI upscale model and `npu upscaler` (PULSE) toggle |

The label **Persp Straighen** keeps the spelling used by the shipped interface.

## Controls
### Models
| Parameter | Description |
|---|---|
| `workflow` | `SDXL` (default) or `MOSS`; set from the select at the top of the panel |
| `checkpoint_name` | SDXL checkpoint used for generation |
| `moss_unet_name`, `moss_clip_name`, `moss_vae_name` | MOSS diffusion model, text encoder (type flux2) and VAE |
| `lora_name_1` through `lora_name_4` | Up to four optional LoRA files (in MOSS, slot 4 applies to pass 2 only) |
| `lora_strength_*_model` | Model-side strength for each LoRA |
| `lora_strength_*_clip` | CLIP-side strength for each LoRA |

### Prompts
| Parameter | Description |
|---|---|
| `positive_prompt` | Desired scene, materials, lighting, atmosphere, style, and camera qualities |
| `negative_prompt` | Artifacts, unwanted styles, impossible geometry, and other things to avoid |

### Canny
| Parameter | Description |
|---|---|
| `canny_controlnet` | Canny/edge ControlNet model (SDXL) |
| `canny_strength` | Canny ControlNet strength (SDXL) or canny LoRA strength (MOSS) |
| `canny_start` / `canny_end` | Denoising range during which Canny conditioning applies (SDXL) |
| `canny_enable_threshold` | Enables thresholded Canny preprocessing (SDXL) |
| `canny_threshold_low` / `canny_threshold_high` | Canny threshold range (SDXL) |
| `moss_canny_lora` | MOSS canny control LoRA used in pass 2 |
| `moss_canny_low` / `moss_canny_high` / `moss_canny_resolution` | MOSS Canny preprocessor thresholds and resolution |
| `keep_artifacts` | MOSS pass 2: on = canny LoRA + Canny map + VAE in the encoders; off = original image, no canny LoRA, no VAE |

### Depth
| Parameter | Description |
|---|---|
| `depth_controlnet` | Depth ControlNet model (SDXL) |
| `moss_depth_lora` | MOSS depth control LoRA used in pass 1 |
| `depth_strength` | Depth ControlNet strength (SDXL) or depth LoRA strength (MOSS) |
| `depth_start` / `depth_end` | Denoising range during which Depth conditioning applies (SDXL only) |
| `depth_resolution` | MiDaS depth-preprocessor analysis resolution |
| `depth_midas_a` | MiDaS depth preprocessor parameter |
| `depth_midas_bg_threshold` | MiDaS background threshold |

### Sampling
| Parameter | Description |
|---|---|
| `seed` | Random seed |
| `steps` | Total sampling steps |
| `cfg` | Classifier-free guidance scale |
| `sampler_name` | ComfyUI sampler |
| `scheduler` | ComfyUI scheduler |
| `start_at_step` | Denoising start step |
| `end_at_step` | Denoising end step (MOSS: handoff between pass 1 and pass 2) |
| `moss_leftover_noise_handoff` | MOSS: pass 1 returns leftover noise and pass 2 adds none |

Require `0 <= start_at_step < end_at_step <= steps`.

### Ambient Occlusion
| Parameter | Description |
|---|---|
| `enable_ssao` | Enables the post-decode SSAO pass |
| `ssao_resolution` | MiDaS depth resolution used for SSAO |
| `ssao_strength` | Ambient-occlusion intensity |
| `ssao_radius` | Occlusion neighborhood radius |
| `ssao_blur` | AO blur amount |
| `ssao_specular_threshold` | Threshold for the optional specular mask |
| `ssao_enable_specular` | Enables specular masking in the SSAO node |
| `ssao_tile_size` | SSAO tile size |
| `ssao_blend_factor` | Blend strength between decoded image and SSAO composite |
| `ssao_blend_mode` | Image blend mode; the tunnel workflow uses `multiply` |

SSAO is optional. It is usually more useful as restrained depth shading than as a heavy effect.

### Upscale and sharpen
| Parameter | Description |
