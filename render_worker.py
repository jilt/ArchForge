"""Offscreen GLB to MP4 renderer. Runs as its own process: python render_worker.py job.json

Why a separate process: pygfx's glTF loader keeps every loaded model cached, and the wgpu device holds VRAM for as
long as it lives. When this process exits the OS takes all of it back, so nothing stays behind for the next
diffusion run. Frames go straight from the GPU to the encoder one at a time, so clip length does not affect memory.

Do not import ComfyUI or torch here.
"""
import json
import math
import os
import sys

import numpy as np

PROTOCOL_PREFIX = "@archforge "
MAX_INTERNAL_SIDE = 7680  # stays under the 8192 texture limit every desktop GPU supports
MATERIAL_MAPS = (
    "map", "normal_map", "roughness_map", "metalness_map", "ao_map", "emissive_map", "light_map", "specular_map",
    "specular_intensity_map", "clearcoat_normal_map", "clearcoat_roughness_map", "iridescence_map",
    "iridescence_thickness_map", "anisotropy_map", "sheen_roughness_map", "sheen_color_map",
)


def send(**message):
    print(PROTOCOL_PREFIX + json.dumps(message), flush=True)


# ---------------------------------------------------------------- environment

def equirect_to_cube(equirect, size):
    """Resample an RGB uint8 equirect image to the 6xSxSx4 cube layout pygfx expects.

    The panorama's centre lands on -Z, directly behind the model as seen from its front.
    """
    h, w = equirect.shape[:2]
    axis = (np.arange(size, dtype=np.float32) + 0.5) / size * 2.0 - 1.0
    v, u = np.meshgrid(axis, axis, indexing="ij")
    one = np.ones_like(u)
    faces = [(one, -v, -u), (-one, -v, u), (u, one, v), (u, -one, -v), (u, -v, one), (-u, -v, -one)]
    source = np.concatenate([equirect[:, -1:], equirect, equirect[:, :1]], axis=1).astype(np.float32)
    cube = np.full((6, size, size, 4), 255, dtype=np.uint8)
    for index, (cx, y, z) in enumerate(faces):
        x = -cx  # cube maps are left-handed; pygfx flips x when it samples
        norm = np.sqrt(x * x + y * y + z * z)
        px = (0.5 + np.arctan2(x, -z) / (2.0 * math.pi)) * w + 0.5  # +1 for the wrap column, -0.5 for centres
        py = np.clip(np.arccos(np.clip(y / norm, -1.0, 1.0)) / math.pi * h - 0.5, 0.0, h - 1.0)
        x0 = np.clip(np.floor(px).astype(np.int32), 0, w)
        y0 = np.floor(py).astype(np.int32)
        y1 = np.minimum(y0 + 1, h - 1)
        fx, fy = (px - x0)[..., None], (py - y0)[..., None]
        top = source[y0, x0] * (1.0 - fx) + source[y0, x0 + 1] * fx
        bottom = source[y1, x0] * (1.0 - fx) + source[y1, x0 + 1] * fx
        cube[index, ..., :3] = np.clip(top * (1.0 - fy) + bottom * fy + 0.5, 0, 255).astype(np.uint8)
    return cube


def studio_equirect():
    """A neutral softbox studio. Without something to reflect, metallic PBR materials render black."""
    h, w = 128, 256
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    image = np.repeat(np.interp(y, [0.0, 0.45, 0.55, 1.0], [225.0, 175.0, 120.0, 85.0]), w, axis=1)
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    for centre in (0.2, 0.7):
        box = np.exp(-(((x - centre) / 0.07) ** 4)) * np.exp(-(((y - 0.3) / 0.12) ** 4))
        image = image + box * (255.0 - image)
    return np.repeat(image[..., None], 3, axis=2).astype(np.uint8)


# --------------------------------------------------------------------- scene

def iter_meshes(gfx, root):
    return [ob for ob in root.iter() if isinstance(ob, gfx.Mesh)]


def limit_textures(gfx, meshes, max_size):
    """Shrink oversized textures before their first upload. Returns the estimated texture VRAM in bytes."""
    from PIL import Image

    replaced, counted, total = {}, set(), 0
    for mesh in meshes:
        for name in MATERIAL_MAPS:
            texture_map = getattr(mesh.material, name, None)
            if texture_map is None:
                continue
            texture = texture_map.texture
            key = id(texture)
            if key not in replaced:
                new = texture
                width, height = texture.size[:2]
                data = texture.data
                if max(width, height) > max_size and data is not None and data.dtype == np.uint8 and data.ndim == 3:
                    scale = max_size / max(width, height)
                    size = (max(1, round(width * scale)), max(1, round(height * scale)))
                    small = np.asarray(Image.fromarray(data).resize(size, Image.Resampling.BOX))
                    new = gfx.Texture(small.copy(), dim=2, colorspace=texture.colorspace,
                                      generate_mipmaps=texture.generate_mipmaps)
                # Keep the old texture alive too, so its id cannot be reused.
                replaced[key] = (texture, new)
            new = replaced[key][1]
            if new is not texture:
                texture_map.texture = new
            if id(new) not in counted:
                counted.add(id(new))
                total += int(new.size[0] * new.size[1] * 4 * (4 / 3 if new.generate_mipmaps else 1))
    return total


def geometry_bytes(meshes):
    total, seen = 0, set()
    for mesh in meshes:
        if id(mesh.geometry) in seen:
            continue
        seen.add(id(mesh.geometry))
        for name in ("indices", "positions", "normals", "texcoords", "texcoords1", "colors", "tangents"):
            total += getattr(getattr(mesh.geometry, name, None), "nbytes", 0) or 0
    return total


def load_model(gfx, path, max_texture_size):
    """Load the model centred on the origin with its longest side at 2 units, as the Three.js viewer does.

    Also returns that centre and scale. A scene's background and camera get the same ones, so the building keeps its
    measured size against them while shadows and lights can rely on a fixed range.
    """
    gltf = gfx.load_gltf(path, quiet=False, remote_ok=False)
    root = gltf.scene or (gltf.scenes[0] if gltf.scenes else None)
    if root is None:
        raise RuntimeError("The model file contains no scene.")
    meshes = iter_meshes(gfx, root)
    if not meshes:
        raise RuntimeError("The model file contains no meshes.")
    bounds = root.get_world_bounding_box()
    if bounds is None or not np.all(np.isfinite(bounds)):
        raise RuntimeError("The model has no usable bounds; its geometry is empty or damaged.")
    extent = bounds[1] - bounds[0]
    scale = 2.0 / max(float(extent.max()), 1e-9)
    wrapper = gfx.Group()
    wrapper.add(root)
    wrapper.local.scale = (scale, scale, scale)
    centre = (bounds[0] + bounds[1]) * 0.5
    wrapper.local.position = -centre * scale
    texture_bytes = limit_textures(gfx, meshes, max_texture_size)
    return gltf, wrapper, meshes, extent * scale, texture_bytes, centre, scale


def load_background(gfx, path, centre, scale):
    """Load the scene's surroundings. They already carry the light of the picture, so no lights apply to them."""
    gltf = gfx.load_gltf(path, quiet=True, remote_ok=False)
    root = gltf.scene or gltf.scenes[0]
    meshes = iter_meshes(gfx, root)
    for mesh in meshes:
        mesh.material = gfx.MeshBasicMaterial(map=mesh.material.map, side="both")
    wrapper = gfx.Group()
    wrapper.add(root)
    wrapper.local.scale = (scale, scale, scale)
    wrapper.local.position = -centre * scale
    bounds = wrapper.get_world_bounding_box()
    return wrapper, meshes, float(np.linalg.norm(bounds[1] - bounds[0]))


def make_bloom_pass(strength, levels):
    """Bloom for areas brighter than white only.

    pygfx's own pass has no threshold, so it would also brighten the sky and every lit wall. This keeps its blur
    chain and changes the first step (bright areas only) and the last one (add the halo, keep the image).
    """
    from pygfx.renderers.wgpu import PhysicalBasedBloomPass
    from pygfx.renderers.wgpu.engine.effectpasses import FullQuadPass

    class BrightPass(FullQuadPass):
        uniform_type = dict(threshold="f4")
        wgsl = """
            fn bright(c: vec3<f32>) -> vec4<f32> {
                let peak = max(c.r, max(c.g, c.b));
                let excess = max(peak - u_effect.threshold, 0.0) / max(peak, 0.0001);
                // Weighting by brightness stops single very bright pixels from flickering.
                let weight = 1.0 / (1.0 + peak);
                return vec4<f32>(c * excess * weight, weight);
            }

            @fragment
            fn fs_main(varyings: Varyings) -> @location(0) vec4<f32> {
                let uv = varyings.texCoord;
                var sum = bright(textureSample(colorTex, texSampler, uv, vec2i(-1, -1)).rgb);
                sum += bright(textureSample(colorTex, texSampler, uv, vec2i(1, -1)).rgb);
                sum += bright(textureSample(colorTex, texSampler, uv, vec2i(-1, 1)).rgb);
                sum += bright(textureSample(colorTex, texSampler, uv, vec2i(1, 1)).rgb);
                return vec4<f32>(sum.rgb / sum.a, 1.0);
            }
        """

    class AddPass(FullQuadPass):
        uniform_type = dict(bloom_strength="f4")
        wgsl = """
            @fragment
            fn fs_main(varyings: Varyings) -> @location(0) vec4<f32> {
                let original = textureSample(originalTex, texSampler, varyings.texCoord);
                let halo = textureSample(bloomTex, texSampler, varyings.texCoord).rgb;
                return vec4<f32>(original.rgb + halo * u_effect.bloom_strength, original.a);
            }
        """

    class GlowPass(PhysicalBasedBloomPass):
        def __init__(self):
            # The blur chain adds its levels together, so divide by their number.
            super().__init__(bloom_strength=strength / levels, max_mip_levels=levels)
            self._bright_pass = BrightPass()
            self._bright_pass._uniform_data["threshold"] = 1.0
            self._composite_pass = AddPass()

        def _perform_downsampling(self, command_encoder, source_view):
            for level in range(self._bloom_texture.mip_level_count):
                target_view = self._bloom_texture.create_view(base_mip_level=level, mip_level_count=1)
                step = self._bright_pass if level == 0 else self._downsample_pass
                step.render(command_encoder, colorTex=source_view, targetTex=target_view)
                source_view = target_view

    return GlowPass()


def add_sun(gfx, scene, job):
    azimuth = math.radians(job["sun_azimuth_deg"])
    elevation = math.radians(job["sun_elevation_deg"])
    sun = gfx.DirectionalLight("#fff6ea", job["sun_intensity"])
    sun.local.position = (
        5.0 * math.cos(elevation) * math.sin(azimuth),
        5.0 * math.sin(elevation),
        5.0 * math.cos(elevation) * math.cos(azimuth),
    )
    if job["shadows"]:
        sun.cast_shadow = True
        # Generated meshes are often open shells, so shadow both sides and use a bias against acne.
        sun.shadow.cull_mode = "none"
        sun.shadow.bias = 0.003
        sun.shadow.camera.width = 4.6
        sun.shadow.camera.height = 4.6
        sun.shadow.camera.depth_range = (1.0, 9.0)
    scene.add(sun)


def add_plinth(gfx, scene, extent, shadows):
    radius = 0.5 * math.hypot(float(extent[0]), float(extent[2])) * 1.15
    thickness = 0.04
    plinth = gfx.Mesh(
        gfx.cylinder_geometry(radius, radius, thickness, radial_segments=128),
        gfx.MeshStandardMaterial(color="#b9b7b2", roughness=0.9, metalness=0.0),
    )
    # The cylinder's axis is local Z; turn it upright and put its top just under the model.
    half = math.sqrt(0.5)
    plinth.local.rotation = (-half, 0.0, 0.0, half)
    plinth.local.position = (0.0, -0.5 * float(extent[1]) - thickness * 0.5 - 0.002, 0.0)
    plinth.receive_shadow = shadows
    scene.add(plinth)
    return plinth


# --------------------------------------------------------------------- video

class VideoWriter:
    """Streaming H.264 encoder: holds only the encoder's own look-ahead frames."""

    def __init__(self, path, width, height, fps, crf, audio=None, sample_rate=0):
        import av

        self._av = av
        self._container = av.open(path, mode="w", options={"movflags": "faststart"})
        self._stream = self._container.add_stream("h264", rate=fps)
        self._stream.width = width
        self._stream.height = height
        self._stream.pix_fmt = "yuv420p"
        self._stream.options = {"crf": str(crf), "preset": "medium"}
        context = self._stream.codec_context
        # BT.709, limited range. Untagged HD video shows shifted colours in some players.
        context.color_primaries = context.color_trc = context.colorspace = context.color_range = 1
        self._fps, self._audio, self._rate = fps, audio, sample_rate  # audio: float32, channels x samples
        self._frames = self._samples = 0
        if audio is not None:
            self._sound = self._container.add_stream("aac", rate=sample_rate)
            self._sound.layout = "stereo" if audio.shape[0] == 2 else "mono"
            self._sound.bit_rate = 192000

    def write(self, rgb):
        frame = self._av.VideoFrame.from_ndarray(rgb, format="rgb24")
        frame = frame.reformat(format="yuv420p", dst_colorspace=1)
        self._container.mux(self._stream.encode(frame))
        self._frames += 1
        if self._audio is None:
            return
        # Keep the sound level with the picture, so the file never has to buffer one of them. It ends with the video.
        end = min(round(self._frames / self._fps * self._rate), self._audio.shape[1])
        if end > self._samples:
            piece = self._av.AudioFrame.from_ndarray(
                np.ascontiguousarray(self._audio[:, self._samples:end]), format="fltp", layout=self._sound.layout.name)
            piece.sample_rate, piece.pts = self._rate, self._samples
            self._container.mux(self._sound.encode(piece))
            self._samples = end

    def close(self, flush=True):
        try:
            if flush:
                self._container.mux(self._stream.encode(None))
                if self._samples:
                    self._container.mux(self._sound.encode(None))
        finally:
            self._container.close()


# ---------------------------------------------------------------------- main

def render(job):
    from PIL import Image
    import pygfx as gfx
    from pygfx.renderers.wgpu import select_power_preference
    from rendercanvas.offscreen import RenderCanvas

    path = job["camera_path"]
    width, height, fps, frames = path["width"], path["height"], path["fps"], path["frames"]

    select_power_preference("high-performance")
    send(stage="Loading model")
    gltf, model, meshes, extent, texture_bytes, centre, scale = load_model(gfx, job["model"], job["max_texture_size"])

    # ---- scene
    scene = gfx.Scene()
    if job.get("panorama"):
        with Image.open(job["panorama"]) as image:
            panorama = np.asarray(image.convert("RGB"))
        cube_size = int(min(2048, max(256, panorama.shape[1] // 4)))
        cube = equirect_to_cube(panorama, cube_size)
    else:
        cube_size = 128
        cube = equirect_to_cube(studio_equirect(), cube_size)
    environment = gfx.Texture(cube, dim=2, size=(cube_size, cube_size, 6), generate_mipmaps=True)
    scene.environment = environment
    if job.get("panorama"):
        scene.add(gfx.Background(None, gfx.BackgroundSkyboxMaterial(map=environment)))
    else:
        scene.add(gfx.Background(None, gfx.BackgroundMaterial(job["background_bottom"], job["background_top"])))
    scene.add(model)
    background_meshes, depth_range = [], (0.01, 100.0)
    if job.get("background"):
        background, background_meshes, span = load_background(gfx, job["background"], centre, scale)
        scene.add(background)
        depth_range = (0.02, max(100.0, 2.0 * span))
    add_sun(gfx, scene, job)
    for mesh in meshes:
        mesh.cast_shadow = mesh.receive_shadow = job["shadows"]
    lit = list(meshes)
    if job["plinth"]:
        lit.append(add_plinth(gfx, scene, extent, job["shadows"]))
    for mesh in lit:
        if hasattr(mesh.material, "env_map_intensity"):
            mesh.material.env_map_intensity = job["environment_intensity"]

    # ---- clips stored in the GLB
    mixer = None
    clips = [clip for clip in (gltf.animations or []) if clip.duration > 0]
    if job["play_model_animation"] and clips:
        mixer = gfx.AnimationMixer()
        mixer.clip_action(clips[0]).play()
        mixer.update(0)

    # ---- camera. pygfx measures fov over the mean of width and height; the path stores it vertically.
    aspect = width / height
    fov = 2.0 * math.degrees(math.atan(math.tan(math.radians(path["fov_deg"]) * 0.5) * (1.0 + aspect) * 0.5))
    camera = gfx.PerspectiveCamera(fov, aspect, depth_range=depth_range)
    if path.get("space") == "scene":
        # From the scene's metres to the model's normalized space.
        frames = (np.array(frames).reshape(-1, 2, 3) - centre) * scale
        frames = frames.reshape(-1, 6).tolist()
    scene.add(camera)

    # ---- renderer
    supersample = job["supersample"]
    if max(width, height) * supersample > MAX_INTERNAL_SIDE:
        supersample = 1
    canvas = RenderCanvas(size=(width, height), pixel_ratio=1.0)
    bloom = job.get("bloom", 0.0)
    # Bloom needs float buffers, because 8-bit ones cannot hold anything brighter than white.
    renderer = gfx.WgpuRenderer(canvas, pixel_scale=supersample, color_precision="float16" if bloom > 0 else "uint8")
    if bloom > 0:
        # One more blur level when supersampling keeps the halo the same size in the video.
        renderer.effect_passes = (*renderer.effect_passes, make_bloom_pass(bloom, 7 if supersample == 2 else 6))
    internal_pixels = width * height * supersample ** 2
    adapter = renderer.device.adapter
    send(
        stage="Rendering",
        gpu=str(getattr(adapter, "summary", "unknown GPU")),
        supersample=supersample,
        # Estimate: colour, pick, depth-stencil and post-processing targets are about 32 bytes per internal pixel.
        # Bloom adds 8 for the float buffers and about 3 for its half-size blur chain.
        vram_mb=round((
            texture_bytes + geometry_bytes(meshes + background_meshes) + cube.nbytes * 4 / 3 + internal_pixels * (43 if bloom > 0 else 32)
            + (1024 * 1024 * 4 if job["shadows"] else 0)
        ) / 1e6),
    )

    # The canvas logs draw errors instead of raising them, so catch them here and raise after the draw.
    errors = []

    def draw():
        try:
            renderer.render(scene, camera)
        except Exception as exc:  # re-raised in the frame loop
            errors.append(exc)
            raise

    canvas.request_draw(draw)

    audio = np.load(job["audio"]) if job.get("audio") else None
    writer = VideoWriter(job["output"], width, height, fps, job["crf"], audio, job.get("audio_rate", 0))
    finished = False
    try:
        previous = None
        for index, frame in enumerate(frames):
            if index and mixer is not None:
                mixer.update(1.0 / fps)
            camera.local.position = tuple(frame[:3])
            camera.look_at(np.array(frame[3:], dtype=float))
            image = canvas.draw()
            if errors:
                raise errors[0]
            if image is None or image is previous:
                raise RuntimeError("The GPU returned no image for this frame.")
            previous = image
            rgb = np.ascontiguousarray(np.asarray(image)[..., :3])
            if rgb.shape != (height, width, 3) or rgb.dtype != np.uint8:
                raise RuntimeError(f"Unexpected frame format: {rgb.shape} {rgb.dtype}")
            if index == 0:
                Image.fromarray(rgb).save(job["poster"])
            writer.write(rgb)
            send(frame=index + 1, total=len(frames))
        finished = True
    finally:
        writer.close(flush=finished)
        if not finished and os.path.exists(job["output"]):
            os.remove(job["output"])
    send(done=True)


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as handle:
        render(json.load(handle))
