import * as T from "three";
import { floor, random } from "./world";

type Species = "monteCarlo" | "anubias" | "vallisneria" | "hairgrass";

// Each strip follows a curved midrib. The narrow lower section is the petiole.
function leafShape(kind: Species, variant: number) {
  const round = kind === "monteCarlo",
    wide = kind === "anubias",
    ribbon = kind === "vallisneria";
  const rows = round ? 7 : wide ? 16 : ribbon ? 14 : 6,
    cols = wide ? 6 : round || ribbon ? 2 : 1;
  const geo = new T.PlaneGeometry(1, 1, cols, rows),
    { position: p, uv } = geo.attributes;
  const stem = round ? 2 / rows : wide ? 0.3125 : 0;
  const sign = variant === 1 ? -1 : 1;
  let y = 0,
    z = 0;
  for (let j = 0; j <= rows; j++) {
    const t = j / rows,
      u = Math.max(0, (t - stem) / (1 - stem));
    const bend = round
      ? 1.36 * T.MathUtils.smoothstep(t, 0.1, 0.68)
      : wide
      ? (1.08 + 0.24 * variant) * t * t
      : ribbon
      ? 0.28 * Math.sin(t * 6 + variant) + t * 0.42
      : t * 0.45;
    if (j) {
      y += Math.cos(bend) / rows;
      z += Math.sin(bend) / rows;
    }
    const width =
      round || wide
        ? 0.055 +
          0.945 *
            Math.sin(Math.PI * u) ** (round ? 0.44 : 0.65) *
            (wide ? 1.17 - 0.42 * u : 1)
        : ribbon
        ? (1 - 0.23 * t) * (1 - 0.95 * t ** 12)
        : 1 - 0.98 * t ** 2;
    const twist = sign * (ribbon ? 2.3 * t : wide ? 0.39 * u : 0.19 * t);
    for (let k = 0; k <= cols; k++) {
      const i = (rows - j) * (cols + 1) + k,
        x = (2 * k) / cols - 1;
      const lateral = x * width * 0.5;
      const fold =
        width *
        (0.095 * Math.abs(x) +
          (wide ? 0.042 * x * x * Math.sin(u * 22 + variant) : 0));
      const depth =
        (fold * Math.cos(twist) + lateral * Math.sin(twist)) *
        (round ? 0.59 : wide ? 0.33 : 0.045);
      p.setXYZ(
        i,
        lateral * Math.cos(twist) - fold * Math.sin(twist),
        y - depth * Math.sin(bend),
        z + depth * Math.cos(bend),
      );
      uv.setXY(i, k / cols, t);
    }
  }
  geo.computeVertexNormals();
  return geo;
}

export function plantBanks(scene: T.Scene, clock: { value: number }) {
  const r = random(71389),
    pose = new T.Object3D(),
    tint = new T.Color();
  const mat = new T.MeshStandardMaterial({
    side: T.DoubleSide,
    roughness: 0.57,
  });
  mat.onBeforeCompile = (s) => {
    s.uniforms.flow = clock;
    s.vertexShader =
      "uniform float flow; varying vec2 blade;\n" +
      s.vertexShader
        .replace(
          "#include <begin_vertex>",
          `#include <begin_vertex>
 blade=uv;
 vec3 base=instanceMatrix[3].xyz;
 float wave=sin(flow*1.16+base.x*.29+base.z*.12)+.32*sin(flow*1.8+base.z*.47);
 `,
        )
        .replace(
          "#include <project_vertex>",
          `#include <project_vertex>
 vec3 sway=vec3(.032,0.,.012)*wave*uv.y*uv.y*length(instanceMatrix[1].xyz);
 mvPosition.xyz+=mat3(viewMatrix)*sway;
 gl_Position=projectionMatrix*mvPosition;`,
        );
    s.fragmentShader =
      "varying vec2 blade;\n" +
      s.fragmentShader
        .replace(
          "#include <color_fragment>",
          `#include <color_fragment>
 float x=abs(blade.x-.5)*2.;
 float rib=exp(-32.*x);
 float veins=pow(max(0.,cos(64.*blade.y-6.*x+1.8*x*x)),12.)*(1.-smoothstep(.05,.22,fwidth(blade.y)));
 float edge=smoothstep(.88,1.,x);
 diffuseColor.rgb*=mix(.18,1.14,smoothstep(.06,.92,blade.y))*(1.+rib*.37+veins*.14+edge*.18);
 diffuseColor.r*=.85+.28*blade.y;
 `,
        )
        .replace(
          "#include <opaque_fragment>",
          `outgoingLight+=diffuseColor.rgb*(.065+.14*blade.y);
 #include <opaque_fragment>`,
        );
  };
  function patch(
    kind: Species,
    roots: number,
    leaves: number,
    banks: number[][],
    palette: number[],
  ) {
    const groups = [0, 1, 2].map(
      (v) =>
        new T.InstancedMesh(
          leafShape(kind, v),
          mat,
          Math.ceil((roots * leaves) / 3),
        ),
    );
    const counts = [0, 0, 0];
    const carpet = kind === "monteCarlo",
      wide = kind === "anubias",
      long = kind === "vallisneria";
    for (let i = 0; i < roots; i++) {
      const [cx, cz, rx, rz] = banks[i % banks.length];
      const theta = r() * Math.PI * 2,
        d = Math.sqrt(r());
      const x = cx + Math.cos(theta) * rx * d,
        z = cz + Math.sin(theta) * rz * d;
      const size =
        (1.22 - 0.43 * d * d) *
        (0.69 + 0.55 * r()) *
        (1 + 0.12 * Math.cos(x * 0.76 + z * 0.47));
      const angle = r() * 6.28,
        shade = palette[Math.floor(r() * palette.length)];
      for (let n = 0; n < leaves; n++) {
        const idx = (i * leaves + n) % 3,
          m = groups[idx],
          slot = counts[idx]++;
        const age = n / leaves;
        const len =
          size *
          (0.78 + 0.39 * r()) *
          (carpet ? 1.13 : wide ? 5.1 : long ? 13 : 2.75);
        const width =
          (carpet ? 0.54 : wide ? 0.34 : long ? 0.036 : 0.024) *
          len *
          (0.84 + 0.32 * r());
        pose.position.set(x, floor(x, z) - 0.115, z);
        pose.rotation.set(
          (carpet ? 0.06 : wide ? 0.04 : 0.02) +
            age * (carpet ? 0.48 : wide ? 0.67 : long ? 0.28 : 0.65),
          angle + n * 2.4 + 0.22 * r(),
          (r() - 0.5) * 0.26,
          "YXZ",
        );
        pose.scale.set(width, len, len);
        pose.updateMatrix();
        m.setMatrixAt(slot, pose.matrix);
        tint
          .setHex(shade)
          .multiplyScalar((1.25 - 0.59 * age) * (0.81 + 0.36 * r()));
        m.setColorAt(slot, tint);
      }
    }
    for (const [index, m] of groups.entries()) {
      m.count = counts[index];
      m.receiveShadow = true;
      m.castShadow = wide || long;
      scene.add(m);
    }
  }
  patch(
    "vallisneria",
    36,
    8,
    [
      [-38, -9, 3, 4],
      [-21, -10, 5, 3],
      [37, -8, 4, 5],
      [29, -11, 4, 4],
    ],
    [0x547d24, 0x779b32, 0x396329],
  );
  patch(
    "anubias",
    32,
    7,
    [
      [-35, 4, 5, 3],
      [-19, 2, 4, 3],
      [-13, 4, 3, 2],
      [24, 1, 4, 3],
      [36, 4, 4, 3],
    ],
    [0x285b26, 0x396d26, 0x567c2b, 0x285322],
  );
  patch(
    "hairgrass",
    170,
    7,
    [
      [-36, 12, 6, 5],
      [-11, 8, 5, 3],
      [30, 11, 6, 4],
      [39, 8, 3, 4],
      [-23, 5, 4, 3],
    ],
    [0x8aa830, 0x56872c, 0x95ae46],
  );
  patch(
    "monteCarlo",
    490,
    4,
    [
      [-35, 14, 8, 6],
      [-25, 12, 9, 6],
      [-15, 9, 8, 5],
      [-7, 6, 5, 3],
      [-27, 17, 6, 3],
      [20, 7, 6, 5],
      [27, 10, 8, 6],
      [37, 14, 6, 6],
      [33, 17, 6, 3],
    ],
    [0x689629, 0x84ae30, 0x598d24, 0x94b938],
  );
}
