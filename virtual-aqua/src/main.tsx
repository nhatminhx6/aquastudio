import { useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Stats } from "@react-three/drei";
import { Bloom, EffectComposer } from "@react-three/postprocessing";
import type { PerspectiveCamera } from "three";
import { mount, useTank } from "./tank";
import { UI } from "./UI";
import "./tailwind.css";
import "./style.css";
function Tank() {
  const { gl, scene, camera, setDpr } = useThree();
  const ref = useRef<ReturnType<typeof mount> | null>(null);
  useEffect(() => {
    const t = mount(gl, scene, camera as PerspectiveCamera, setDpr);
    ref.current = t;
    return () => t.dispose();
  }, [gl, scene, camera, setDpr]);
  useFrame((_, dt) => ref.current?.frame(dt));
  const high = useTank((s) => s.quality === 2);
  const stats = useTank((s) => !s.relax);
  return (
    <>
      {high && (
        <EffectComposer multisampling={0}>
          <Bloom intensity={0.14} luminanceThreshold={0.92} mipmapBlur />
        </EffectComposer>
      )}
      {import.meta.env.DEV && stats && <Stats className="stats" />}
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <>
    <Canvas camera={{ fov: 26, near: 0.1, far: 600 }}>
      <Tank />
    </Canvas>
    <UI />
  </>,
);
