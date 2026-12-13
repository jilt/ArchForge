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

    let state = null;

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
        function animate() {
            rafId = requestAnimationFrame(animate);
            controls.update();
            renderer.render(scene, camera);
        }
        animate();

        resetBtn.onclick = () => {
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
            dispose: () => {
                cancelAnimationFrame(rafId);
                ro.disconnect();
                renderer.dispose();
            },
        };
        return state;
    }

    function clearContent(s) {
        while (s.contentGroup.children.length > 0) {
            const obj = s.contentGroup.children.pop();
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
        try {
            status.textContent = "Loading Three.js scene...";
            const s = await ensureScene();
            const { THREE, GLTFLoader } = s;
            clearContent(s);

            const texLoader = new THREE.TextureLoader();

            if (payload.glb) {
                s.mode = "glb";
                const loader = new GLTFLoader();
                loader.load(
                    viewUrl(payload.glb),
                    (gltf) => {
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
                        status.textContent = `GLB loaded (${payload.glb})`;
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
