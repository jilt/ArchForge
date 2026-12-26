# Anna — Strategic Positioning Report

Version 1.0 · 1 December 2026 · Prepared for Laura Camellini (jeeltcraft)

> **Status:** This is a strategy draft, not a final positioning. Anna is treated here as the user-facing app layer for the ArchForge ComfyUI workflow (Anna UI → FastAPI → fixed server-side ComfyUI workflow). Target user and public/private launch are still open decisions (see the last section).

---

## 1. Executive summary

**Recommended position:** Anna is a *layout-locked concept-art engine for worldbuilders*. You bring a rough massing image or sketch, and Anna returns a finished concept scene in a signature visual world without moving your buildings.

**Why this position:** The AI architecture-render market is crowded, priced at roughly $16–$119/month, and competing on photoreal client renders plus CAD plugins. Generic "ComfyUI workflow as an app" platforms compete on infrastructure and price per GPU-second. Neither group sells stylized concept art with a measurable structural-fidelity guarantee to game, film and worldbuilding buyers.

**What has changed since the first draft:** The gap is narrowing. [Chaos Veras](https://www.chaos.com/veras) now advertises reference-image style extraction, prompt control that keeps massing intact, and a node-based workflow builder (Veras Nodes). [Krea](https://www.krea.ai/pricing) now ships Krea Nodes and an App Builder. [LookX](https://www.lookx.ai/pricing) offers custom style-model training and a Style Adapter. As a result, "style + structure" on its own is no longer a defensible claim. Anna's advantage has to come from a combination of these: proven fidelity numbers, curated style worlds, a non-AEC buyer, and an open, self-hostable pipeline.

**Five differentiation axes (detailed in section 5):**

| # | Axis | One-line claim | Priority |
|---|---|---|---|
| A1 | Structural fidelity as a published metric | "Your layout survives: X of 10 guidance images keep their massing, published." | Must-win |
| A2 | Signature style worlds | Curated, named visual worlds instead of generic presets or DIY training | Must-win |
| A3 | Worldbuilder buyer, not AEC client | Built for game, film and IP concepting, not client presentation | Must-win |
| A4 | Open, ownable pipeline | Transparent ComfyUI graph, self-host on your own GPU, no lock-in | Supporting |
| A5 | Still-to-shot motion | Turn a locked concept frame into a short establishing shot | Later bet |

---

## 2. Inputs and method

This report combines two inputs. Neither original skill could be executed in this environment, so both were applied as methods by hand.

| Input | What it contributed | Limitation |
|---|---|---|
| **Competitor Monitor** method | Competitor set, product claims, pricing, feature deltas since the last scan | The skill's `scripts/competitor-monitor.mjs`, `memory/` and `./notify` dependencies were not available. This scan was done manually on 1 Dec 2026 from public pages. |
| **Idea Forge** method (`validate` mode) | Timing / Fit / Edge screen, cheap validation tests, kill criteria | The skill's `soul/`, `STRATEGY.md` and `memory/products.md` files were not available. Fit is scored against what is known about ArchForge from earlier sessions. |
| Earlier Anna/ArchForge sessions | Architecture plan; workflow capabilities (canny + depth guidance, perspective correction, upscaling, "preserve proportions and layout" prompting); RTX 3060 timings of about 75–230 s/image; a recurring `UnsupportedModelError` on the upscale model | These are internal observations from pasted logs and workflows, not benchmarks. |

---

## 3. Competitor landscape (refreshed 1 Dec 2026)

### 3.1 Architecture render tools

| Competitor | Core promise | Structure / style controls | Integrations | Pricing seen |
|---|---|---|---|---|
| **mnml.ai** | AI architectural renders and video for designers, students and firms ([mnml.ai pricing](https://mnml.ai/pricing)) | No layout-preservation claim on the pricing page; 12+ tools, 8K upscaling | PNG and DXF export | Lite $29, Plus $49, Studio $119/month; $149 one-time credit pack; 100 free credits ([mnml.ai](https://mnml.ai/pricing)) |
| **Veras (Chaos)** | AI visualization and design exploration from sketches, images or 3D models ([Chaos Veras](https://www.chaos.com/veras)) | Prompt control that keeps massing intact; reference-image style extraction; **Veras Nodes** workflow builder and Nodes Agent ([Chaos Veras](https://www.chaos.com/veras)) | Revit, SketchUp, Rhino, Archicad, Vectorworks, Forma, Allplan, plus a web app ([Chaos Veras](https://www.chaos.com/veras)) | Starter $16.90/month and Pro $29/month billed annually, with a 20% Black Friday discount at the time of the scan ([Chaos buy page](https://www.chaos.com/veras/buy-online)); 14-day trial, then $348/year ([Veras for Revit](https://www.chaos.com/veras-for-revit)) |
| **LookX** | Text and sketch to render and video for architecture and interiors ([LookX](https://www.lookx.ai/pricing)) | **Custom style-model training** and a Style Adapter; no layout-preservation claim ([LookX](https://www.lookx.ai/pricing)) | SketchUp and Rhino plugins ([LookX](https://www.lookx.ai/pricing)) | Pro $20/month, Team $269/month ([LookX price page](https://www.lookx.ai/price.html)) |
| **ArchiVinci** | Renders, floor plans, 3D models and walkthroughs ([ArchiVinci pricing](https://www.archivinci.com/pricing)) | Render style changes, object placement and relighting; no explicit layout guarantee ([ArchiVinci](https://www.archivinci.com/pricing)) | SketchUp plugin; DXF, OBJ, GLB, SVG, PDF and PNG export ([ArchiVinci](https://www.archivinci.com/pricing)) | $39/week, $79/month, $549/year with unlimited renders ([ArchiVinci](https://www.archivinci.com/pricing)) |
| **PromeAI** | Controllable sketch rendering and AIGC for designers ([PromeAI membership](https://www.promeai.pro/member)) | Coin-based generation; commercial rights from Standard upward ([PromeAI](https://www.promeai.pro/member)) | Web | Base $29, Standard $39, Pro $79, Ultimate $118/month, or lower on annual billing ([Render a House](https://www.renderahouse.com/blog/promeai-pricing)) |
| **Rendair** | AI rendering for architects and designers | Not reviewed in detail | Web | Starter $19, Pro $49, Studio Pro $199/month ([Rendair](https://rendair.ai/it/pricing)) |

### 3.2 Workflow-to-app platforms

| Competitor | Core promise | Relevance to Anna | Pricing seen |
|---|---|---|---|
| **Krea** | 20+ AI tools for image, video, 3D and audio, with **Krea Nodes** and an **App Builder** ([Krea pricing](https://www.krea.ai/pricing)) | Can host a "stylized architecture" app built by anyone; no CAD or layout features stated | Free, then Basic $5, Pro $21, Max $42, Business $96/month at discounted rates ([Krea](https://www.krea.ai/pricing)) |
| **ComfyDeploy** | Cloud-hosted ComfyUI for teams, with API and SDKs ([ComfyDeploy](https://www.comfydeploy.com/pricing)) | A possible hosting layer for Anna, not a direct competitor | Free Basic plus usage, e.g. A10G at $0.000337/sec ([ComfyDeploy](https://www.comfydeploy.com/pricing)) |
| **RunComfy** | Cloud ComfyUI and "deploy any workflow as an API" ([RunComfy](https://www.runcomfy.com/pricing)) | A possible alternative to Kaggle for hosting the FastAPI/ComfyUI backend | Pro $19.99/month billed annually; A10G at $1.39–$1.75/hour ([RunComfy](https://www.runcomfy.com/pricing)) |

### 3.3 Adjacent concept-art tools (watchlist)

- [Dreamlands](https://dreamlands.ai/) generates 3D worlds, buildings and game assets from a sentence, and pitches art-direction fidelity to game builders.
- [Virse's AI City Generator](https://www.virse.ai/tools/ai-city-generator) produces fictional skylines and street concepts from text or a style reference, without a base photo.

These tools target the same worldbuilder buyer as Anna, but they start from text rather than a user-drawn layout. That difference is the opening for Anna.

### 3.4 Monitor deltas since the first scan

| Change | Implication for Anna |
|---|---|
| Veras added massing-preserving prompt control, style extraction and Veras Nodes | "Structure + style" is now table stakes in AEC. Anna must win on **published fidelity numbers** and a **non-AEC buyer**. |
| Krea added Nodes and an App Builder at $5–$42/month | "ComfyUI workflow as an app" is a commodity. Do not lead with it. |
| LookX offers custom style training | DIY style training exists. Anna should sell **ready-made, curated style worlds**, not training. |
| Veras Starter dropped to $16.90/month on annual billing, with a temporary 20% discount on top | Price-led positioning against AEC tools is unwinnable on cloud GPU costs. |

---

## 4. Idea Forge screen (validate mode)

Scored from 1 (weak) to 5 (strong).

| Lens | Score | Reasoning |
|---|---:|---|
| **Timing** | 3 | Demand for AI concept art is proven, but incumbents are moving into style control quickly. The window for a stylized, layout-locked niche is open but closing. |
| **Fit** | 4 | ArchForge already uses canny and depth guidance, perspective correction and layout-preserving prompts, and you have ComfyUI, FastAPI and frontend skills. The weak points are reliability (`UnsupportedModelError`) and hosting (Kaggle is unverified). |
| **Edge** | 3 → 4 if A1 + A2 are proven | Edge today is mostly a claim. It becomes real only when the fidelity metric is published and two or three style worlds are recognisably distinct. |
| **Overall** | **Proceed, but gate it** | Run the tests in section 7 before building billing or a public launch. |

---

## 5. Positioning framework

### 5.1 Market map

Two axes separate the field:

- **X-axis — output intent:** photoreal client render ← → stylized concept / worldbuilding
- **Y-axis — structural control:** loose, prompt-led ← → layout-locked to the user's guidance image

```
                   LAYOUT-LOCKED
                        ▲
          Veras         │        ★ ANNA (target)
          (massing      │        layout-locked
           control)     │        + signature worlds
                        │
 PHOTOREAL ─────────────┼───────────────────── STYLIZED
                        │
   mnml.ai, ArchiVinci, │   Krea, Dreamlands,
   PromeAI, Rendair,    │   Virse, Midjourney-style
   LookX                │   general tools
                        ▼
                   PROMPT-LED
```

The top-right quadrant is the white space. Veras is moving toward the top but stays on the photoreal, AEC side. Concept-art tools sit bottom-right because they don't start from the user's layout.

### 5.2 Positioning statement

> **For** game, film and IP worldbuilders who already know the shape of their world, **Anna** is the concept-art engine that **turns a rough massing sketch into a finished scene in a signature visual world without moving your buildings**. **Unlike** architecture render tools that chase photoreal client deliverables, or generic AI art apps that redraw your layout, **Anna publishes its structural-fidelity rate** and ships curated style worlds you can use on day one.

### 5.3 Messaging pillars

1. **"Your layout survives."** Lead with the fidelity metric and before/after overlays.
2. **"Worlds, not presets."** Present each style as a named world with a short brief, palette and lighting rules.
3. **"Made for concepting."** Talk about pitch decks, game bibles and environment exploration, not client sign-off.
4. **"Open under the hood."** Optional for technical buyers: the ComfyUI graph is transparent and self-hostable.

### 5.4 What not to say

- Don't say "photoreal" or "client-ready". That is mnml.ai's and Veras's territory.
- Don't say "turn any ComfyUI workflow into an app". That is Krea's and ComfyDeploy's territory.
- Don't say "unlimited renders". ArchiVinci already sells unlimited plans, and Anna's GPU costs (75–230 s/image on an RTX 3060) can't support it.
- Don't claim fidelity without a number.

---

## 6. Actionable differentiation axes

Each axis includes the claim, how to prove it, the competitive exposure, build actions and a kill criterion.

### A1 — Structural fidelity as a published metric (must-win)

- **Claim:** "N of 10 guidance images keep their massing," published on the landing page with overlays.
- **Proof metric:** Edge-map IoU or SSIM between the canny map of the input and the output, plus a human pass/fail check on building count, skyline and street axis. Target ≥ 8/10 for launch, with a floor of 7/10.
- **Competitive exposure:** Veras claims massing control in its marketing ([Chaos Veras](https://www.chaos.com/veras)), but no competitor reviewed here publishes a fidelity rate.
- **Build actions:**
  1. Assemble a fixed 10-image held-out benchmark set (sketches, block-outs, photos) that is never used for tuning.
  2. Add a FastAPI `/jobs/{id}/fidelity` endpoint that returns the edge-overlap score with each result.
  3. Show a toggleable "layout overlay" in the Anna UI.
- **Kill criterion:** fewer than 7 of 10 pass after two tuning rounds → drop the "layout-locked" headline and fall back to A2 + A3.

### A2 — Signature style worlds (must-win)

- **Claim:** "Pick a world, keep your layout." Launch with three named worlds, for example *Hillside Megastructure*, *Rain-slick Cyberpunk Street* and one contrasting world.
- **Proof metric:** In a blind test, viewers can tell the three worlds apart ≥ 80% of the time, and each world stays consistent across 10 different layouts.
- **Competitive exposure:** LookX and Veras offer style references or training ([LookX](https://www.lookx.ai/pricing), [Chaos Veras](https://www.chaos.com/veras)). Those put the art-direction work on the user. Anna sells finished art direction.
- **Build actions:**
  1. Lock one LoRA or style-reference set and one prompt template per world in the server-side workflow.
  2. Write a one-page world brief for each style: palette, lighting, materials, era and negative cues.
  3. Expose worlds as a single dropdown in Anna, without raw prompt editing in v1.
- **Kill criterion:** worlds blur together in the blind test, or a world drifts across layouts → reduce to one hero world.

### A3 — Worldbuilder buyer, not AEC client (must-win)

- **Claim:** "Concept art for game, film and IP teams."
- **Proof metric:** Five concept artists or indie game developers see three before-and-after pairs. Success is at least two asking for access or offering to pay.
- **Competitive exposure:** All the render tools reviewed above sell to architects and designers through CAD plugins. Concept-art tools like Dreamlands and Virse start from text ([Dreamlands](https://dreamlands.ai/), [Virse](https://www.virse.ai/tools/ai-city-generator)).
- **Build actions:**
  1. Accept inputs that worldbuilders already have: block-outs from Blender or game engines, napkin sketches and greybox screenshots.
  2. Export at concept-art sizes (16:9, 21:9 and vertical key art), not CAD formats.
  3. Recruit test users in Farcaster creative channels, indie-game Discords and the ComfyUI community.
- **Kill criterion:** zero access requests from the five interviews → re-test with architecture students before reconsidering AEC.

### A4 — Open, ownable pipeline (supporting)

- **Claim:** "Run it in the cloud or on your own GPU. The workflow is yours."
- **Proof metric:** A self-host guide that a technical user can follow from zero to first render in under 30 minutes.
- **Competitive exposure:** Veras is cloud-only, and Krea, mnml.ai and LookX are closed SaaS. ComfyDeploy and RunComfy are infrastructure rather than finished products ([ComfyDeploy](https://www.comfydeploy.com/pricing), [RunComfy](https://www.runcomfy.com/pricing)).
- **Build actions:**
  1. Keep the workflow fixed on the server and versioned in the ArchForge repo.
  2. Publish a "local mode" where the Anna UI points at a local FastAPI/ComfyUI instance.
  3. Move hosting from Kaggle (unverified for long-running APIs) to RunComfy or ComfyDeploy, and benchmark cost per image.
- **Kill criterion:** self-host setup takes more than an hour for testers → keep it as a docs-only bonus, not a pillar.

### A5 — Still-to-shot motion (later bet)

- **Claim:** "Turn your concept frame into a five-to-eight-second establishing shot."
- **Rationale:** Your LTX keyframe work (vehicle liftoff, locked-off camera, controlled motion beats) is a natural extension. mnml.ai, Veras and Krea all bundle video ([mnml.ai](https://mnml.ai/pricing), [Chaos Veras](https://www.chaos.com/veras), [Krea](https://www.krea.ai/pricing)), so video is not a differentiator on its own. A layout-locked camera move would be.
- **Gate:** Start only after A1 and A2 pass, and the spike and pilot-clipping hallucinations from the earlier tests are solved with a repeatable fix.

### 6.1 Differentiation scorecard

✓ = strong or explicit · ~ = partial or claimed · — = absent or not stated. Scores reflect public product pages reviewed on 1 Dec 2026.

| Axis | Anna (target) | Veras | mnml.ai | LookX | ArchiVinci | Krea |
|---|---|---|---|---|---|---|
| A1 Published fidelity metric | ✓ | ~ (claim, no metric) | — | — | — | — |
| A2 Curated style worlds | ✓ | ~ (style extraction) | — | ~ (DIY training) | ~ (style change) | ~ (general) |
| A3 Worldbuilder buyer | ✓ | — | — | — | — | ~ |
| A4 Open / self-hostable | ✓ | — | — | — | — | — |
| A5 Layout-locked motion | later | ~ (video) | ~ (video) | ~ (video) | ~ (walkthroughs) | ~ (video) |
| CAD plugins | — (by choice) | ✓ | ~ (DXF) | ✓ | ✓ | — |

---

## 7. Action plan

### Days 0–30: prove the edge

| Action | Owner | Done when |
|---|---|---|
| Fix the recurring `UnsupportedModelError` on the upscale model | Laura | 20 consecutive jobs finish without errors |
| Build the 10-image held-out fidelity benchmark and scoring script | Laura | Score report generated per run |
| Lock three style worlds in the server-side workflow | Laura | Each world has a brief, template and reference set |
| Run the blind style-distinctness test (A2) | Laura plus 5–10 viewers | Result recorded |

### Days 31–60: prove demand

| Action | Done when |
|---|---|
| Five worldbuilder interviews with three before-and-after pairs (A3) | Access or payment requests counted |
| Benchmark cost per image on RunComfy and ComfyDeploy against Kaggle | Cost per image and p95 latency known |
| Ship the Anna MVP: upload → world dropdown → job status → result with fidelity score and overlay | End-to-end demo works on public hosting |

### Days 61–90: package and price

| Action | Done when |
|---|---|
| Landing page built on the positioning statement, with fidelity number and overlays | Live |
| Credit-based pricing (free trial credits, then a small pack), modeled on measured cost per image | Unit margin positive at the expected volume |
| Decide on A5 (motion) based on A1/A2 results | Go/no-go recorded |

**Pricing guardrail:** AEC tools anchor at about $16–$49/month for entry and mid tiers ([Chaos](https://www.chaos.com/veras/buy-online), [mnml.ai](https://mnml.ai/pricing), [LookX](https://www.lookx.ai/price.html)), and Krea starts at $5/month ([Krea](https://www.krea.ai/pricing)). Price on credits per scene, not unlimited use, and set the floor from measured GPU cost, for example A10G time on [RunComfy](https://www.runcomfy.com/pricing) or [ComfyDeploy](https://www.comfydeploy.com/pricing).

---

## 8. Risks and mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| Veras or Krea launches a "stylized worlds" pack | Medium–high | Move fast on A1's published metric and A3's buyer focus, which are slower for AEC incumbents to copy |
| Fidelity misses the 7/10 floor | Medium | Tune ControlNet weights and depth/canny balance; fall back to A2 + A3 |
| Hosting cost or reliability (Kaggle) | High | Move to RunComfy or ComfyDeploy; offer a local mode (A4) |
| Hallucinations in style worlds, like the earlier spike artifacts | Medium | Keep per-world negative prompts and a regression set in the benchmark |
| Worldbuilder buyers won't pay | Medium | Test with architecture students and content creators as a second segment |

---

## 9. Open decisions

1. **Target user:** worldbuilders (recommended), architecture students, or AEC professionals?
2. **Launch mode:** public product, private tool, or open-source workflow with a hosted demo?
3. **Hosting:** keep Kaggle for prototyping only, or move straight to RunComfy or ComfyDeploy?
4. **Brand:** does "Anna" stay as the product name, or does it become the UI shell under an ArchForge brand?

---

## Sources

- mnml.ai pricing — https://mnml.ai/pricing
- Chaos Veras product page — https://www.chaos.com/veras
- Chaos Veras buy online — https://www.chaos.com/veras/buy-online
- Veras for Revit (trial and license) — https://www.chaos.com/veras-for-revit
- LookX pricing (features) — https://www.lookx.ai/pricing
- LookX price page — https://www.lookx.ai/price.html
- ArchiVinci pricing — https://www.archivinci.com/pricing
- PromeAI membership — https://www.promeai.pro/member
- PromeAI pricing summary (Render a House) — https://www.renderahouse.com/blog/promeai-pricing
- Rendair pricing — https://rendair.ai/it/pricing
- Krea pricing — https://www.krea.ai/pricing
- ComfyDeploy pricing — https://www.comfydeploy.com/pricing
- RunComfy pricing — https://www.runcomfy.com/pricing
- Dreamlands — https://dreamlands.ai/
- Virse AI City Generator — https://www.virse.ai/tools/ai-city-generator
- Internal: earlier Anna/ArchForge sessions (architecture plan, workflow configuration, RTX 3060 timings, upscale-model error logs)
