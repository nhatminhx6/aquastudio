import { foliage } from "./foliage";
import { plantBanks } from "./plants";
import { valley } from "./valley";
import * as T from "three";
import { floor, rocks, random, water } from "./world";
export function garden(scene: T.Scene) {
  const r = random(702),
    clock = { value: 0 };
  function add(geo: T.BufferGeometry, mat: T.Material, x = 0, y = 0, z = 0) {
    const m = new T.Mesh(geo, mat);
    m.position.set(x, y, z);
    scene.add(m);
    return m;
  }
  function box(
    w: number,
    h: number,
    d: number,
    m: T.Material,
    x: number,
    y: number,
    z: number,
  ) {
    return add(new T.BoxGeometry(w, h, d), m, x, y, z);
  }
  const glass = new T.MeshPhysicalMaterial({
    transparent: true,
    opacity: 0.022,
    color: 0xabffee,
    depthWrite: false,
    roughness: 0.1,
    side: T.DoubleSide,
  });
  const edge = new T.MeshBasicMaterial({
    color: 0x9ae6d7,
    transparent: true,
    opacity: 0.34,
    depthWrite: false,
  });
  for (const s of [-1, 1]) {
    box(90, 45, 0.55, glass, 0, 22.5, s * 22.5);
    box(0.55, 45, 45, glass, s * 45, 22.5, 0);
    box(90, 0.14, 0.56, edge, 0, 45, s * 22.5);
    box(0.56, 0.14, 45, edge, s * 45, 45, 0);
    box(90, 0.09, 0.22, edge, 0, water, s * 22.5);
    for (const b of [-1, 1]) box(0.26, 45, 0.26, edge, s * 45, 22.5, b * 22.5);
  }
  box(91, 1, 46, new T.MeshStandardMaterial({ color: 0x151b1b }), 0, -0.5, 0);
  const backdrop = valley(clock);
  scene.add(backdrop.mesh);
  const surface = new T.MeshPhysicalMaterial({
    color: 0x8ae7dc,
    transparent: true,
    opacity: 0.19,
    side: T.DoubleSide,
    depthWrite: false,
    roughness: 0.105,
  });
  surface.onBeforeCompile = (s) => {
    s.uniforms.t = clock;
    s.vertexShader =
      "uniform float t;\n" +
      s.vertexShader
        .replace(
          "#include <beginnormal_vertex>",
          `
      #include <beginnormal_vertex>
      float a=position.x*.86+position.z*.52+t*1.13;
      float b=position.z*1.62-position.x*.49-t*.89;
      float c=position.x*1.71+position.z*1.25+t*1.67;
      objectNormal=normalize(vec3(-.056*cos(a)+.022*cos(b)-.034*cos(c),1.,-.034*cos(a)-.073*cos(b)-.025*cos(c)));
      `,
        )
        .replace(
          "#include <begin_vertex>",
          `
      vec3 transformed=position;
      transformed.y+=.065*sin(a)+.045*sin(b)+.02*sin(c);
      `,
        );
  };
  add(
    new T.PlaneGeometry(90, 45, 168, 72).rotateX(-Math.PI / 2),
    surface,
    0,
    water,
  );
  function stone(color: number) {
    const mat = new T.MeshStandardMaterial({ color, roughness: 0.89 });
    mat.onBeforeCompile = (s) => {
      s.uniforms.t = clock;
      s.vertexShader =
        "varying vec3 wp;\n" +
        s.vertexShader.replace(
          "#include <begin_vertex>",
          "#include <begin_vertex>\nwp=(modelMatrix*vec4(position,1.)).xyz;",
        );
      s.fragmentShader =
        "uniform float t;varying vec3 wp;\n" +
        s.fragmentShader.replace(
          "#include <color_fragment>",
          `#include <color_fragment>
 vec2 q=wp.xz+.2*wp.y;
 float wave=sin(q.x*.86+t*.6+sin(q.y)) + cos(q.y*1.55-t*.5+sin(q.x*.6+t*.32));
 float grain=fract(sin(dot(floor(wp.xz*14.+wp.y*3.),vec2(41.3,72.7)))*4567.);
 diffuseColor.rgb*=(.7+.46*grain+.36*exp(-abs(wave)*8.))*(.93+.07*sin(wp.y*10.+q.x*2.+sin(q.y*4.)));
 `,
        );
    };
    return mat;
  }
  const sand = stone(0xc6bb97),
    bed = new T.PlaneGeometry(90, 45, 180, 90).rotateX(-Math.PI / 2);
  const p = bed.attributes.position;
  for (let i = 0; i < p.count; i++)
    p.setY(i, floor(p.getX(i), p.getZ(i)) + r() * 0.12);
  bed.computeVertexNormals();
  const topSand = stone(0xc6bb97);
  topSand.vertexColors = true;
  add(bed, topSand).receiveShadow = true;
  box(90, 2, 45, sand, 0, 1, 0);
  const slate = stone(0x383c32);
  for (const [x, y, z, w, h, d] of rocks) {
    const geo = new T.IcosahedronGeometry(1, 12),
      v = geo.attributes.position;
    for (let j = 0; j < v.count; j++) {
      const a = v.getX(j),
        b = v.getY(j),
        c = v.getZ(j);
      const n =
        0.91 +
        0.09 * Math.sin(9 * a + 4 * b) * Math.sin(8 * c) +
        0.045 * Math.cos(21 * b + 8 * c + 13 * a);
      v.setXYZ(j, (a * n + b * 0.24) * w, b * n * h, c * n * d);
    }
    geo.computeVertexNormals();
    const m = add(geo, slate, x, floor(x, z) - 0.7, z + 1);
    m.scale.set(0.83, 0.43, 0.8);
    m.rotation.z = x < 0 ? -0.24 : 0.22;
    m.castShadow = m.receiveShadow = true;
  }
  plantBanks(scene, clock);
  foliage(scene, clock, backdrop.light, bed);
  return { clock, light: backdrop.light };
}
