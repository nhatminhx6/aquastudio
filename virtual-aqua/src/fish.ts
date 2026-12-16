import * as T from "three";

// Atlas coordinates measured on the 400 x 600 reference. Each station
// describes x, dorsal edge, ventral edge and half thickness in cm.
const angel = [
  [96, 177, 227, 0],
  [121, 182, 226, 0.14],
  [145, 178, 228, 0.25],
  [170, 151, 249, 0.42],
  [196, 117, 272, 0.57],
  [222, 98, 287, 0.69],
  [246, 98, 282, 0.75],
  [276, 110, 272, 0.77],
  [302, 121, 262, 0.72],
  [325, 137, 251, 0.61],
  [346, 155, 230, 0.48],
  [364, 169, 214, 0.31],
  [382, 182, 195, 0.14],
  [389, 186, 186, 0],
];
const tetra = [
  [64, 528, 553, 0],
  [92, 529, 552, 0.07],
  [124, 523, 557, 0.115],
  [164, 516, 565, 0.17],
  [210, 509, 572, 0.215],
  [248, 503, 577, 0.25],
  [284, 504, 575, 0.255],
  [320, 512, 570, 0.22],
  [348, 520, 562, 0.18],
  [372, 530, 552, 0.11],
  [385, 541, 541, 0],
];

function anatomy(big: boolean) {
  const stations = big ? angel : tetra,
    scale = big ? 0.0205 : 0.0092;
  const worldX = (x: number) => (x - 200) * scale;
  const worldY = (y: number) => ((big ? 204 : 541) - y) * scale;
  const body = new T.BufferGeometry(),
    points: number[] = [],
    uv: number[] = [],
    indices: number[] = [];
  const rings = 24;
  stations.forEach(([x, top, bottom, width], i) => {
    for (let j = 0; j < rings; j++) {
      const theta = (j * 2 * Math.PI) / rings;
      const y = T.MathUtils.lerp(top, bottom, (1 - Math.cos(theta)) / 2);
      points.push(worldX(x), worldY(y), Math.sin(theta) * width);
      uv.push(x / 400, 1 - y / 600);
      if (i) {
        const a = (i - 1) * rings + j,
          b = (i - 1) * rings + ((j + 1) % rings);
        indices.push(a, b, a + rings, b, b + rings, a + rings);
      }
    }
  });
  body.setAttribute("position", new T.Float32BufferAttribute(points, 3));
  body.setAttribute("uv", new T.Float32BufferAttribute(uv, 2));
  body.setIndex(indices);
  body.computeVertexNormals();
  // The translucent membrane runs through the centre of the opaque volume.
  const fins = new T.PlaneGeometry(1, 1, big ? 42 : 24, big ? 44 : 10);
  const attrs = fins.attributes;
  for (let i = 0; i < attrs.position.count; i++) {
    const u = attrs.uv.getX(i),
      v = attrs.uv.getY(i);
    const y = big
      ? (1 - v) * (u < 0.38 ? 477 : 466)
      : T.MathUtils.lerp(600, u < 0.38 ? 482 : 467, v);
    attrs.uv.setXY(i, u, 1 - y / 600);
    attrs.position.setXYZ(i, worldX(u * 400), worldY(y), 0);
  }
  return { body, fins };
}
export function stock() {
  const map = new T.TextureLoader().load("/fish.png");
  map.colorSpace = T.SRGBColorSpace;
  map.anisotropy = 8;
  const shapes = [anatomy(false), anatomy(true)];
  return (big: boolean, index: number) => {
    const { body, fins } = shapes[Number(big)];
    const root = new T.Group(),
      motion = { value: new T.Vector4() };
    const skin = new T.MeshStandardMaterial({
      map,
      metalness: 0.13,
      roughness: 0.41,
      emissiveMap: map,
      emissive: 0x828282,
      side: T.DoubleSide,
    });
    const membrane = new T.MeshBasicMaterial({
      map,
      transparent: true,
      opacity: big ? 0.81 : 0.69,
      depthWrite: false,
      side: T.DoubleSide,
      alphaTest: 0.09,
    });
    membrane.forceSinglePass = true;
    for (const mat of [skin, membrane]) {
      mat.customProgramCacheKey = () => String(big);
      mat.onBeforeCompile = (s) => {
        s.uniforms.motion = motion;
        s.fragmentShader =
          "uniform vec4 motion; varying vec3 waterPos;\n" +
          s.fragmentShader.replace(
            "#include <opaque_fragment>",
            `
 vec2 q=waterPos.xz+.2*waterPos.y;
 float t=motion.w;
 float wave=sin(q.x*.86+t*.6+sin(q.y))+cos(q.y*1.55-t*.5+sin(q.x*.6+t*.32));
 float pool=1.-smoothstep(15.,44.,abs(waterPos.x-3.));
 float depth=smoothstep(7.,39.,waterPos.y);
 float lightField=.52+.32*pool+.21*depth+.25*exp(-abs(wave)*7.);
 outgoingLight*=lightField*mix(vec3(.81,.96,1.),vec3(1.,1.,.98),depth);
 #include <opaque_fragment>`,
          );

        s.vertexShader =
          "uniform vec4 motion; varying vec3 waterPos;\n" +
          s.vertexShader.replace(
            "#include <begin_vertex>",
            `
 vec3 transformed=position; float beat=motion.x;
 float u=position.x/${big ? "4.1" : "1.84"};
 float bend=pow(max(0.,.37-u),2.);
 float flex=motion.y*bend;
 transformed.z-=flex*${big ? ".59" : ".29"};
 transformed.x+=flex*motion.y*${big ? ".17" : ".08"};
 transformed.z+=sin(beat+u*3.4)*(.21+.79*motion.z)*bend*${big ? ".36" : ".17"};
 float fringe=smoothstep(${big ? "1.9,4.5" : ".31,.68"},abs(position.y));
 transformed.z+=fringe*sin(beat*.63+position.y*1.45)*${big ? ".29" : ".048"};
 waterPos=(modelMatrix*vec4(transformed,1.)).xyz;
 `,
          );
      };
    }
    const size = 0.94 + 0.06 * Math.sin(index * 45.7);
    root.scale.setScalar(size);
    root.add(new T.Mesh(body, skin), new T.Mesh(fins, membrane));
    root.userData = { motion, index };
    return root;
  };
}
