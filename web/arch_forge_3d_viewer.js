import { app } from "../../scripts/app.js";

const THREE_URL = "https://esm.sh/three@0.170.0";
const ORBIT_URL = "https://esm.sh/three@0.170.0/examples/jsm/controls/OrbitControls.js";
const GLTF_URL = "https://esm.sh/three@0.170.0/examples/jsm/loaders/GLTFLoader.js";

let threeLibsPromise = null;
function loadThreeLibs() {
    if (!threeLibsPromise) {
        threeLibsPromise = Promise.all([
            import(THREE_URL),
            import(ORBIT_URL),
            import(GLTF_URL),
        ]).then(([THREE, orbitMod, gltfMod]) => ({
            THREE,
            OrbitControls: orbitMod.OrbitControls,
            GLTFLoader: gltfMod.GLTFLoader,
        }));
    }
    return threeLibsPromise;
}

function viewUrl(filename) {
    return `/view?filename=${encodeURIComponent(filename)}&type=temp&t=${Date.now()}`;
}

function createViewerWidget(node) {
    const container = document.createElement("div");
    container.style.cssText =
        "width:100%;height:360px;position:relative;background:#111;border-radius:6px;overflow:hidden;border:1px solid #333;";

    const status = document.createElement("div");
    status.style.cssText =
        "position:absolute;top:6px;left:8px;z-index:2;font:11px monospace;color:#ddd;background:rgba(0,0,0,0.55);padding:3px 6px;border-radius:4px;pointer-events:none;";
    status.textContent = "Arch Forge 3D Viewer — run node to load";
    container.appendChild(status);

    const resetBtn = document.createElement("button");
    resetBtn.textContent = "Reset";
    resetBtn.style.cssText =
        "position:absolute;top:6px;right:8px;z-index:2;font:11px sans-serif;color:#eee;background:#2a2a2a;border:1px solid #555;border-radius:4px;padding:2px 8px;cursor:pointer;";
    container.appendChild(resetBtn);

    const playBtn = document.createElement("button");
    playBtn.style.cssText = resetBtn.style.cssText;
    playBtn.style.right = "58px";
    playBtn.style.display = "none";
    container.appendChild(playBtn);

    let state = null;
    let loadId = 0;

    function setPlaying(s, playing) {
        s.playing = playing;
        s.controls.enabled = !playing;
        playBtn.textContent = playing ? "Free look" : "Play path";
        if (!playing) {
            // Hand the current shot over to the orbit controls.
            s.camera.fov = s.defaultFov;
            s.camera.updateProjectionMatrix();
        }
    }

    // Same per-frame camera data as the MP4 renderer, so the preview shows the final framing.
    function applyCameraPath(s, seconds) {
        const path = s.path;
        const count = path.frames.length;
        const f = path.frames[Math.floor(seconds * path.fps) % count];
        s.camera.position.set(f[0], f[1], f[2]);
        s.controls.target.set(f[3], f[4], f[5]);
        s.camera.lookAt(s.controls.target);
        // Widen the vertical fov when the widget is narrower than the video, so nothing in frame is cut off.
        const half = Math.tan((path.fov_deg * Math.PI) / 360);
        const fit = Math.max(1, path.width / path.height / s.camera.aspect);
        s.camera.fov = (Math.atan(half * fit) * 360) / Math.PI;
        s.camera.updateProjectionMatrix();
    }

    playBtn.onclick = () => {
        if (!state?.path) return;
        state.pathTime = 0;
        setPlaying(state, !state.playing);
    };

    async function ensureScene() {
        if (state) return state;
        const { THREE, OrbitControls, GLTFLoader } = await loadThreeLibs();

        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.setSize(container.clientWidth || 420, container.clientHeight || 360);
        renderer.outputColorSpace = THREE.SRGBColorSpace;
        container.appendChild(renderer.domElement);

        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0x111111);

        const camera = new THREE.PerspectiveCamera(
            75,
            (container.clientWidth || 420) / (container.clientHeight || 360),
            0.05,
            1000
        );
        camera.position.set(0, 0, 0.01);

        const controls = new OrbitControls(camera, renderer.domElement);
        controls.enableDamping = true;
        controls.dampingFactor = 0.08;
        controls.target.set(0, 0, 0);

        const contentGroup = new THREE.Group();
        scene.add(contentGroup);

        const hemi = new THREE.HemisphereLight(0xffffff, 0x333344, 1.2);
        scene.add(hemi);
        const dir = new THREE.DirectionalLight(0xffffff, 1.0);
        dir.position.set(5, 8, 5);
        scene.add(dir);

        const ro = new ResizeObserver(() => {
            const w = container.clientWidth || 420;
            const h = container.clientHeight || 360;
            camera.aspect = w / h;
            camera.updateProjectionMatrix();
            renderer.setSize(w, h);
        });
        ro.observe(container);

        let rafId = 0;
        const clock = new THREE.Clock();
        function animate() {
            rafId = requestAnimationFrame(animate);
            const dt = clock.getDelta();
            state?.mixer?.update(dt);
            if (state?.playing && state.path) {
                state.pathTime += dt;
                applyCameraPath(state, state.pathTime);
            } else {
                controls.update();
            }
            if (state?.sky) state.sky.position.copy(camera.position);
            renderer.render(scene, camera);
        }
        animate();

        resetBtn.onclick = () => {
            if (state?.playing) setPlaying(state, false);
            if (state?.mode === "glb") {
                camera.position.set(0, 1.2, 3.0);
                controls.target.set(0, 0, 0);
            } else {
                camera.position.set(0, 0, 0.01);
                controls.target.set(0, 0, 0);
            }
            controls.update();
        };

        state = {
            THREE,
            GLTFLoader,
            scene,
            camera,
            controls,
            contentGroup,
            mode: "empty",
            defaultFov: camera.fov,
            path: null,
            pathTime: 0,
            playing: false,
            mixer: null,
            sky: null,
            dispose: () => {
                cancelAnimationFrame(rafId);
                ro.disconnect();
                renderer.dispose();
            },
        };
        return state;
    }

    function clearContent(s) {
        s.mixer?.stopAllAction();
        s.mixer = null;
        s.sky = null;
        s.path = null;
        setPlaying(s, false);
        playBtn.style.display = "none";
        while (s.contentGroup.children.length > 0) {
            const obj = s.contentGroup.children[s.contentGroup.children.length - 1];
            s.contentGroup.remove(obj);
            obj.traverse?.((child) => {
                child.geometry?.dispose?.();
                if (child.material) {
                    const mats = Array.isArray(child.material) ? child.material : [child.material];
                    mats.forEach((m) => {
                        m.map?.dispose?.();
                        m.dispose?.();
                    });
                }
            });
        }
    }

    async function loadPayload(payload) {
        const thisLoad = ++loadId;
        try {
            status.textContent = "Loading Three.js scene...";
            const s = await ensureScene();
            if (thisLoad !== loadId) return;
            const { THREE, GLTFLoader } = s;
            clearContent(s);

            const texLoader = new THREE.TextureLoader();

            if (payload.glb) {
                s.mode = "glb";
                if (payload.equirect) {
                    // Panorama centre sits on -Z, behind the model, as in the MP4 renderer.
                    const tex = texLoader.load(viewUrl(payload.equirect));
                    tex.colorSpace = THREE.SRGBColorSpace;
                    const geo = new THREE.SphereGeometry(100, 64, 32);
                    geo.scale(-1, 1, 1);
                    s.sky = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ map: tex }));
                    s.sky.rotation.y = -Math.PI / 2;
                    s.contentGroup.add(s.sky);
                }
                const loader = new GLTFLoader();
                loader.load(
                    viewUrl(payload.glb),
                    (gltf) => {
                        if (thisLoad !== loadId) return;
                        const root = gltf.scene;
                        const box = new THREE.Box3().setFromObject(root);
                        const center = box.getCenter(new THREE.Vector3());
                        const size = box.getSize(new THREE.Vector3());
                        const maxDim = Math.max(size.x, size.y, size.z) || 1;
                        const scale = 2.0 / maxDim;
                        root.position.sub(center).multiplyScalar(scale);
                        root.scale.setScalar(scale);
                        s.contentGroup.add(root);
                        s.camera.position.set(0, 1.0, 2.8);
                        s.controls.target.set(0, 0, 0);
                        s.controls.update();
                        if (gltf.animations?.length) {
                            s.mixer = new THREE.AnimationMixer(root);
                            s.mixer.clipAction(gltf.animations[0]).play();
                        }
                        if (payload.camera_path) {
                            s.path = payload.camera_path;
                            s.pathTime = 0;
                            playBtn.style.display = "";
                            setPlaying(s, true);
                            const seconds = (s.path.frames.length / s.path.fps).toFixed(1);
                            status.textContent = `${s.path.move} ${seconds}s, ${s.path.width}x${s.path.height}`;
                        } else {
                            status.textContent = `GLB loaded (${payload.glb})`;
                        }
                    },
                    undefined,
                    (err) => {
                        status.textContent = `GLB load error: ${err?.message || err}`;
                    }
                );
                return;
            }

            if (payload.views && payload.views.length > 0) {
                s.mode = "views";
                const metaViews = payload.camera_meta?.views || [];
                const radius = 5.0;

                payload.views.forEach((fname, i) => {
                    const m = metaViews[i] || {
                        yaw_deg: (i * 360) / payload.views.length,
                        pitch_deg: 0,
                        fov_deg: 90,
                    };
                    const fovRad = THREE.MathUtils.degToRad(m.fov_deg || 90);
                    const planeSize = 2 * radius * Math.tan(fovRad / 2);

                    const tex = texLoader.load(viewUrl(fname));
                    tex.colorSpace = THREE.SRGBColorSpace;
                    const mat = new THREE.MeshBasicMaterial({ map: tex, side: THREE.DoubleSide });
                    const geo = new THREE.PlaneGeometry(planeSize, planeSize);
                    const mesh = new THREE.Mesh(geo, mat);

                    const yaw = THREE.MathUtils.degToRad(m.yaw_deg || 0);
                    const pitch = THREE.MathUtils.degToRad(m.pitch_deg || 0);

                    const dirVec = new THREE.Vector3(
                        Math.sin(yaw) * Math.cos(pitch),
                        Math.sin(pitch),
                        Math.cos(yaw) * Math.cos(pitch)
                    );
                    mesh.position.copy(dirVec).multiplyScalar(radius);
                    mesh.lookAt(0, 0, 0);
                    s.contentGroup.add(mesh);
                });

                s.camera.position.set(0, 0, 0.01);
                s.controls.target.set(0, 0, 0);
                s.controls.update();
                status.textContent = `360° Views (${payload.views.length}) — drag to look around`;
                return;
            }

            if (payload.equirect) {
                s.mode = "equirect";
                const tex = texLoader.load(viewUrl(payload.equirect));
                tex.colorSpace = THREE.SRGBColorSpace;
                const geo = new THREE.SphereGeometry(10, 64, 32);
                geo.scale(-1, 1, 1);
                const mat = new THREE.MeshBasicMaterial({ map: tex });
                s.contentGroup.add(new THREE.Mesh(geo, mat));
                s.camera.position.set(0, 0, 0.01);
                s.controls.target.set(0, 0, 0);
                s.controls.update();
                status.textContent = "360° Equirectangular — drag to look around";
                return;
            }

            status.textContent = "No views, equirect image, or GLB connected";
        } catch (err) {
            status.textContent = `3D Viewer error: ${err?.message || err}`;
        }
    }

    const widget = node.addDOMWidget("archforge_3d_viewer", "div", container, {
        serialize: false,
        hideOnZoom: false,
    });
    widget.computeSize = () => [420, 380];

    const origOnRemoved = node.onRemoved;
    node.onRemoved = function () {
        state?.dispose?.();
        return origOnRemoved?.apply(this, arguments);
    };

    return { loadPayload };
}

app.registerExtension({
    name: "ArchForge.Viewer3D",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== "ArchForge3DViewer") return;

        const onNodeCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const res = onNodeCreated?.apply(this, arguments);
            this._af3d = createViewerWidget(this);
            this.setSize([440, 460]);
            return res;
        };

        const onExecuted = nodeType.prototype.onExecuted;
        nodeType.prototype.onExecuted = function (message) {
            onExecuted?.apply(this, arguments);
            const payload = message?.archforge_3d?.[0];
            if (payload && this._af3d) {
                this._af3d.loadPayload(payload);
            }
        };
    },
});
