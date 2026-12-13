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

### Version 1.1.1 — MOSS 2× benchmark comparison with Impact Pack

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

## Why local

| | Arch Forge | Typical paid cloud / plugin tools |
|---|---|---|
| Where it runs | Your GPU, inside ComfyUI | Vendor servers or a host-software plugin |
| Cost model | Free (MIT). Your hardware and electricity | Subscription and/or credits per render or upscale |
| Client material | Never uploaded by the node | Uploaded to the vendor service |
| Control | Models, LoRAs, ControlNets, samplers and post-production are all exposed | Curated presets and sliders |
| Setup | Install the node and a few node packs; bring your own models | Sign up and go |
| Best at | Repeatable, tweakable, private enhancement | Convenience, support, hosted capacity |

## Two engines, one node

A **workflow** switch at the top of the node panel selects the engine. Everything after the sampler (ambient occlusion, model upscale, Lucy and final sharpening, perspective straighten) is shared and behaves the same in both.

| | SDXL (default) | MOSS |
|---|---|---|
| Structure guidance | Canny + Depth ControlNets | Depth control LoRA (pass 1), Canny control LoRA (pass 2, optional) |
| Models | SDXL checkpoint, up to 4 LoRAs | MOSS-Image model, text encoder and VAE, up to 4 LoRAs |
| Sampling | One img2img pass | Two passes: `start_at_step` → `end_at_step`, then `end_at_step` → `steps` |
| Good for | Fast local SDXL exploration on 8–12 GB GPUs | Detail-rich, prompt-faithful results with MOSS-Image |

### Custom node flows (SDXL & MOSS)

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
2. **Conditioning & LoRAs:** Loads the SDXL checkpoint,
