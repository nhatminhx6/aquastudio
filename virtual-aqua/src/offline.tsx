import * as T from "three";
import { createRoot } from "react-dom/client";
import { UI } from "./UI";
import { mount } from "./tank";
createRoot(document.getElementById("root")!).render(<UI />);
const gl = new T.WebGLRenderer({ antialias: true }),
  scene = new T.Scene(),
  camera = new T.PerspectiveCamera(26, innerWidth / innerHeight, 0.1, 600);
document.body.prepend(gl.domElement);
const resize = () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  gl.setSize(innerWidth, innerHeight);
};
window.onresize = resize;
resize();
const tank = mount(gl, scene, camera, (n) => gl.setPixelRatio(n)),
  clock = new T.Clock();
gl.setAnimationLoop(() => {
  tank.frame(clock.getDelta());
  gl.render(scene, camera);
});
