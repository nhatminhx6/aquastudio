import * as T from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { create } from "zustand";
import { fish, food, time, step, feed, water, random } from "./world";
import { garden } from "./garden";
import { stock } from "./fish";
export const useTank = create(() => ({
  paused: false,
  feeding: false,
  relax: false,
  bubbles: true,
  light: true,
  power: 1,
  auto: false,
  follow: -1,
  quality: 1,
  reset: 0,
  ready: false,
}));
export const set = useTank.setState;
export function mount(
  gl: T.WebGLRenderer,
  scene: T.Scene,
  camera: T.PerspectiveCamera,
  dpr: (n: number) => void,
) {
  const canvas = gl.domElement,
    controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.enablePan = false;
  controls.minDistance = 64;
  controls.maxDistance = 300;
  controls.minPolarAngle = 0.4;
  controls.maxPolarAngle = 1.61;
  controls.maxAzimuthAngle = 1.4;
  controls.minAzimuthAngle = -1.4;
  const center = new T.Vector3(0, 22, 0),
    target = center.clone();
  function reset() {
    const distance =
      Math.max(27, 48 / camera.aspect) /
      Math.tan(T.MathUtils.degToRad(camera.fov / 2));
    camera.position.set(0, 28, 22 + distance);
    controls.target.copy(center);
    controls.update();
  }
  reset();
  scene.background = new T.Color(0x080e11);
  scene.fog = new T.FogExp2(0x163939, 0.00125);
  gl.toneMapping = T.ACESFilmicToneMapping;
  gl.shadowMap.enabled = true;
  gl.shadowMap.type = T.PCFSoftShadowMap;
  const pm = new T.PMREMGenerator(gl),
    room = new RoomEnvironment(),
    env = pm.fromScene(room);
  scene.environment = env.texture;
  room.dispose();
  pm.dispose();
  const light = new T.DirectionalLight(0xfffce8, 3);
  light.position.set(-13, 75, 19);
  light.castShadow = true;
  Object.assign(light.shadow.camera, {
    left: -52,
    right: 52,
    top: 52,
    bottom: -52,
    near: 1,
    far: 130,
  });
  light.shadow.camera.updateProjectionMatrix();
  light.shadow.mapSize.set(1024, 1024);
  light.shadow.normalBias = 0.1;
  scene.add(light, new T.HemisphereLight(0xceffff, 0x94846e, 0.86));
  const { clock, light: backlight } = garden(scene),
    makeFish = stock();
  const models = fish.map((f, i) => {
    const m = makeFish(f.big, i);
    scene.add(m);
    return m;
  });
  const pellets = new T.InstancedMesh(
    new T.SphereGeometry(0.19, 8, 6),
    new T.MeshBasicMaterial({ color: 0xffb85d }),
    food.length,
  );
  const bubbles = new T.InstancedMesh(
    new T.SphereGeometry(1, 8, 6),
    new T.MeshPhysicalMaterial({
      transparent: true,
      opacity: 0.4,
      roughness: 0.05,
      metalness: 0.55,
      depthWrite: false,
    }),
    84,
  );
  bubbles.frustumCulled = pellets.frustumCulled = false;
  scene.add(pellets, bubbles);
  const rand = random(435),
    dust = new T.Points(
      new T.BufferGeometry().setAttribute(
        "position",
        new T.Float32BufferAttribute(
          Array.from({ length: 1350 }, (_, i) =>
            i % 3 === 0
              ? rand() * 84 - 42
              : i % 3 === 1
              ? rand() * 34 + 6
              : rand() * 40 - 20,
          ),
          3,
        ),
      ),
      new T.PointsMaterial({
        transparent: true,
        opacity: 0.39,
        size: 0.24,
        depthWrite: false,
      }),
    );
  dust.material.onBeforeCompile = (s) => {
    s.uniforms.flow = clock;
    s.vertexShader =
      "uniform float flow;\n" +
      s.vertexShader.replace(
        "#include <begin_vertex>",
        `
    vec3 transformed=position;
    transformed.x+=1.6*sin(.28*flow+position.z*.32+position.y*.21);
    transformed.y+=.71*cos(.4*flow+position.x*.5);
    `,
      );
    s.fragmentShader = s.fragmentShader.replace(
      "#include <color_fragment>",
      `#include <color_fragment>
    diffuseColor.a*=1.-smoothstep(.1,.5,length(gl_PointCoord-.5));`,
    );
  };
  scene.add(dust);
  const ray = new T.Raycaster(),
    pointer = new T.Vector2(),
    hit = new T.Vector3(),
    plane = new T.Plane(new T.Vector3(0, 1, 0), -water);
  function click(e: MouseEvent) {
    const state = useTank.getState();
    if (state.relax) {
      set({ relax: false });
      return;
    }
    pointer.set(
      (e.clientX / innerWidth) * 2 - 1,
      1 - (e.clientY / innerHeight) * 2,
    );
    ray.setFromCamera(pointer, camera);
    if (state.feeding) {
      if (
        ray.ray.intersectPlane(plane, hit) &&
        Math.abs(hit.x) <= 45 &&
        Math.abs(hit.z) <= 22.5
      ) {
        feed(hit.x, hit.z);
        set({ feeding: false });
      }
      return;
    }
    const obj = ray.intersectObjects(models, true)[0]?.object;
    set({ follow: obj?.parent?.userData.index ?? -1, auto: false });
  }
  canvas.addEventListener("click", click);
  let last = -1,
    quality = -1,
    ratio = 1,
    frames = 0,
    elapsed = 0,
    aspect = 0;
  function frame(delta: number) {
    const s = useTank.getState(),
      dt = Math.min(delta, 0.05);
    if (last !== s.reset || aspect !== camera.aspect) {
      reset();
      last = s.reset;
      aspect = camera.aspect;
    }
    if (quality !== s.quality) {
      quality = s.quality;
      ratio = [0.75, 1, 1.5][quality];
      dpr(ratio);
      light.castShadow = quality > 0;
    }
    frames++;
    elapsed += delta;
    if (elapsed >= 2) {
      const fps = frames / elapsed,
        stats = document.querySelector("#fps");
      if (stats) stats.textContent = Math.round(fps) + " FPS";
      const next = Math.max(
        0.6,
        Math.min(
          [0.75, 1, 1.5][quality],
          ratio + (fps < 35 ? -0.15 : fps > 56 ? 0.05 : 0),
        ),
      );
      if (next !== ratio) {
        ratio = next;
        dpr(next);
      }
      frames = elapsed = 0;
    }
    if (s.feeding && camera.position.y < 67) camera.position.y += dt * 45;
    if (!s.paused) step(dt);
    clock.value = time;
    backlight.value = s.light ? 0.42 + 0.58 * s.power : 0.088;
    light.intensity = s.light ? s.power * 3.2 : 0;
    scene.environmentIntensity = s.light ? 0.47 : 0.1;
    gl.toneMappingExposure = s.light ? 0.83 + s.power * 0.22 : 0.36;

    for (let i = 0; i < models.length; i++) {
      const m = models[i],
        f = fish[i];
      m.position.set(f.x, f.y, f.z);
      m.rotation.set(-0.14 * f.steering, f.yaw, f.pitch, "YXZ");
      m.userData.motion.value.set(f.phase, f.steering, f.effort, time);
    }
    pellets.count = 0;
    for (const p of food)
      if (p.active)
        pellets.setMatrixAt(
          pellets.count++,
          matrix.makeTranslation(p.x, p.y, p.z),
        );
    pellets.instanceMatrix.needsUpdate = true;
    bubbles.visible = s.bubbles;
    if (s.bubbles)
      for (let i = 0; i < bubbles.count; i++) {
        const seed = i * 137.508,
          radius = 0.045 + 0.118 * (0.5 + 0.5 * Math.sin(seed)) ** 2;
        const u = (time * (0.088 + radius * 0.58) + i * 0.618034) % 1;
        const size =
          radius * (1 + 0.24 * u) * Math.min(1, u * 24, (1 - u) * 55);
        const y = 6 + (water - 6) * u,
          spread = 0.31 + 1.75 * u;
        bubbles.setMatrixAt(
          i,
          matrix
            .makeScale(size, size * 0.94, size)
            .setPosition(
              (i % 3 ? 34 : -36) +
                spread * Math.sin(seed) +
                0.35 * Math.sin(seed + y * 0.87) +
                u * 1.1,
              y,
              4 + spread * Math.cos(seed) + 0.23 * Math.cos(y * 0.67 + seed),
            ),
        );
      }
    bubbles.instanceMatrix.needsUpdate = true;
    target.copy(center);
    if (s.follow >= 0) target.lerp(models[s.follow].position, 0.82);
    controls.target.lerp(target, 1 - Math.exp(-dt * 3));
    controls.autoRotate = s.auto;
    controls.autoRotateSpeed = 0.33 * Math.cos(time * 0.1);
    controls.update(dt);
    if (!s.ready) set({ ready: true });
  }
  const matrix = new T.Matrix4();
  return {
    frame,
    dispose() {
      controls.dispose();
      canvas.removeEventListener("click", click);
      env.dispose();
      light.shadow.dispose();
      scene.traverse((obj) => {
        if (
          obj instanceof T.Mesh ||
          obj instanceof T.Points ||
          obj instanceof T.LineSegments
        ) {
          obj.geometry.dispose();
          obj.material.map?.dispose();
          obj.material.dispose();
          if (obj instanceof T.InstancedMesh) obj.dispose();
        }
      });
      scene.clear();
    },
  };
}
