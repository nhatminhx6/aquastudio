import * as T from "three";
import { floor, water } from "./world";

// Bring the planted banks forward while leaving open water at the rear.
export function valley(clock: { value: number }) {
  const mesh = new T.PlaneGeometry(90, water, 180, 90);
  const p = mesh.attributes.position,
    uv = mesh.attributes.uv;
  const smooth = T.MathUtils.smoothstep;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i),
      v = uv.getY(i);
    const edge = smooth(Math.abs(x), 34, 45);
    const bank = 1 - smooth(v + 0.012 * Math.sin(x * 0.51), 0.12, 0.92);
    const island = 1 - smooth(x + v * 24, -24, 3);
    const z =
      -22 +
      edge * 26 +
      (1 - edge) * (bank * (10 + 3 * Math.sin(0.26 * x)) + island * 10);
    const base = floor(x, z) - 0.4;
    p.setXYZ(i, x, base + (water - base) * v, z);
  }
  mesh.computeVertexNormals();
  const map = new T.TextureLoader().load("/valley.png");
  map.colorSpace = T.SRGBColorSpace;
  map.anisotropy = 4;
  const light = { value: 1 };
  const material = new T.MeshBasicMaterial({
    map,
    fog: false,
    toneMapped: false,
    side: T.DoubleSide,
  });
  material.onBeforeCompile = (s) => {
    s.uniforms.tick = clock;
    s.uniforms.power = light;
    s.fragmentShader =
      "uniform float tick,power;\n" +
      s.fragmentShader.replace(
        "#include <map_fragment>",
        `
 vec2 st=vMapUv;
 float current=sin(tick*.76+st.x*24.+st.y*9.)+.43*sin(tick*1.26+st.y*38.);
 st.x+=.00095*current*smoothstep(.06,.6,st.y);
 float ray=st.x+.21*st.y+.007*sin(tick*.36+st.x*12.);
 float shafts=pow(.5+.5*sin(ray*68.+sin(ray*33.+tick*.21)),4.)*.07;
 vec3 col=texture2D(map,st).rgb;
 col+=vec3(.4,.93,1.)*shafts*st.y*exp(-16.*pow(abs(st.x-.58),2.));
 diffuseColor.rgb*=col*power;
 `,
      );
  };
  return { mesh: new T.Mesh(mesh, material), light };
}
