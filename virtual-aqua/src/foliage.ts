import * as T from "three";
import { floor, random } from "./world";

// One irregular crown per root. Individual 3D leaves fill the gaps.
export function foliage(
  scene: T.Scene,
  clock: { value: number },
  power: { value: number },
  bed: T.BufferGeometry,
) {
  const map = new T.TextureLoader().load("/plants.png");
  map.colorSpace = T.SRGBColorSpace;
  map.anisotropy = 4;
  const rand = random(9713),
    pose = new T.Object3D(),
    shade = new T.Color();
  const material = new T.MeshBasicMaterial({
    map,
    alphaTest: 0.32,
    alphaToCoverage: true,
    side: T.DoubleSide,
    toneMapped: false,
    fog: false,
  });
  material.onBeforeCompile = (s) => {
    s.uniforms.flow = clock;
    s.uniforms.brightness = power;
    s.vertexShader =
      "uniform float flow; varying vec3 shoot;\n" +
      s.vertexShader.replace(
        "#include <begin_vertex>",
        `#include <begin_vertex>
 vec3 root=instanceMatrix[3].xyz;
 float phase=root.x*.35+root.z*.21;
 float tip=position.y;
 float drift=sin(flow*.93+phase)+.28*sin(flow*1.7+phase+position.x*6.);
 transformed.x+=tip*tip*.023*drift;
 transformed.z+=tip*.014*sin(phase+flow+tip*3.);
 shoot=vec3(root.x+position.x*length(instanceMatrix[0].xyz),tip,root.z);
 `,
      );
    s.fragmentShader =
      "uniform float flow,brightness; varying vec3 shoot;\n" +
      s.fragmentShader.replace(
        "#include <color_fragment>",
        `#include <color_fragment>
 float ripple=sin(shoot.x*.84+flow*.65+sin(shoot.z)) + cos(shoot.z*1.4-flow*.51+sin(shoot.x*.61+flow*.33)+shoot.y*5.);
 diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.008,.055,.043),.09);
 diffuseColor.rgb*=brightness*(.46+.57*smoothstep(.04,.72,shoot.y))*(.94+.27*exp(-abs(ripple)*6.));
 `,
      );
  };
  // x, z, width, height in cm, with warm stems confined to two accents.
  const banks = [
    [
      [-35, 6, 12, 9],
      [-22, 4, 9, 7],
      [-15, 5, 7, 5],
      [25, 4, 10, 8],
      [37, 4, 11, 9],
    ],
    [
      [-33, -6, 12, 21],
      [-26, -6, 10, 16],
      [-20, -5, 7, 11],
      [35, -7, 9, 13],
    ],
    [
      [-37, 14, 12, 4.3],
      [-29, 12, 11, 5],
      [-22, 15, 9, 3.5],
      [-15, 10, 10, 4],
      [-8, 6, 7, 3],
      [18, 8, 8, 3.5],
      [26, 12, 11, 4],
      [35, 15, 13, 5],
      [40, 10, 7, 4],
    ],
    [
      [-38, 1, 11, 14],
      [-27, 3, 11, 10],
      [-10, 1, 8, 7],
      [21, 0, 10, 9],
      [31, 1, 12, 12],
      [39, 0, 9, 13],
    ],
  ];
  // Bake a soft contact footprint directly into the substrate vertices.
  const p = bed.attributes.position;
  const colors = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) {
    let occlusion = 0;
    for (const bank of banks)
      for (const [x, z, w] of bank) {
        const dx = (p.getX(i) - x) / (0.48 * w),
          dz = (p.getZ(i) - z) / (0.32 * w);
        occlusion = Math.max(occlusion, Math.exp(-1.65 * (dx * dx + dz * dz)));
      }
    colors.fill(1 - 0.82 * occlusion, i * 3, i * 3 + 3);
  }
  bed.setAttribute("color", new T.BufferAttribute(colors, 3));
  banks.forEach((positions, id) => {
    const geo = new T.PlaneGeometry(1, 1, 16, 14);
    const { position: p, uv } = geo.attributes;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i),
        y = p.getY(i) + 0.5;
      p.setXYZ(
        i,
        x,
        y,
        (0.25 - x * x) * 0.64 * Math.sin(y * 2.7) +
          0.082 * Math.sin(x * 10 + y * 4) * y +
          0.032 * Math.sin(x * 21 - y * 12) * y,
      );
      uv.setXY(
        i,
        (id % 2) * 0.5 + 0.004 + uv.getX(i) * 0.492,
        (id < 2 ? 0.5 : 0) + 0.004 + uv.getY(i) * 0.492,
      );
    }
    const group = new T.InstancedMesh(geo, material, positions.length);
    let slot = 0;
    for (const [x, z, w, h] of positions) {
      const height = h * (0.88 + rand() * 0.18);
      pose.position.set(x, floor(x, z) - height * 0.16, z);
      pose.rotation.set(
        -0.16 - rand() * 0.17,
        rand() * 0.88 - 0.44,
        (rand() - 0.5) * 0.29,
        "YXZ",
      );
      pose.scale.set(w, height, w);
      pose.updateMatrix();
      group.setMatrixAt(slot, pose.matrix);
      shade.setRGB(
        0.76 + rand() * 0.17,
        0.83 + rand() * 0.14,
        0.81 + rand() * 0.12,
      );
      group.setColorAt(slot++, shade);
    }
    scene.add(group);
  });
}
