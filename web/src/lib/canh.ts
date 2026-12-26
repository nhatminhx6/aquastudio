// Phối cảnh của hồ ảo. Số đo camera phải khớp với scripts/ve-nen.py, nơi vẽ ảnh nền.
import { TOI_DA, type Cay } from './ho-ao';
const XA = 2.6, SAU = 0.8, MAT = 0.55;
/** Độ sâu 0 (sát kính) tới 1 (vách sau) ra: tỉ lệ thu nhỏ và độ cao mặt nền, tính theo chiều cao khung. */
export const sauRa = (t: number) => { const p = XA / (XA + SAU * t); return { p, cao: MAT + (0.05 + 0.13 * t ** 1.3 - MAT) * p }; };
const le = (p: number, rong: number) => 0.5 - p / 2 + Math.min(rong * 0.36, p * 0.45);
/** Cây nằm ở đâu trên khung: tâm gốc và bề ngang, tính theo phần của khung. */
export const choCay = (c: Cay, rong: number) => {
  const { p, cao } = sauRa(c.y / TOI_DA.y), w = Math.min(0.6, rong * c.s) * p, l = le(p, w);
  return { x: l + c.x / 100 * (1 - 2 * l), day: cao - 0.012 * p, w, p };
};
/** Ngược lại: từ chỗ ngón tay trên khung ra x, y của cây. */
export const tuCho = (x: number, day: number, s: number, rong: number) => {
  let a = 0, b = TOI_DA.y;
  for (let i = 0; i < 18; i++) { const m = (a + b) / 2, r = sauRa(m / TOI_DA.y); if (r.cao - 0.012 * r.p < day) a = m; else b = m; }
  const { p } = sauRa(a / TOI_DA.y), l = le(p, Math.min(0.6, rong * s) * p);
  return { x: (x - l) / (1 - 2 * l) * 100, y: a };
};

/** Ảnh cây ngả màu nước theo độ sâu, tối dần về gốc, chân lún vào nền. Mỗi mức sâu nướng sẵn một bản. */
const kho = new Map<string, HTMLCanvasElement>();
const anhCay = (im: HTMLImageElement, sau: number) => {
  const muc = Math.round(sau * 5), khoa = im.src + muc, co = kho.get(khoa); if (co) return co;
  const c = document.createElement('canvas'), w = c.width = im.naturalWidth, h = c.height = im.naturalHeight, g = c.getContext('2d')!;
  g.drawImage(im, 0, 0); g.globalCompositeOperation = 'source-atop';
  g.fillStyle = `rgba(24,92,104,${0.02 + muc * 0.032})`; g.fillRect(0, 0, w, h);
  const toi = g.createLinearGradient(0, h * 0.35, 0, h); toi.addColorStop(0, 'rgba(6,30,34,0)'); toi.addColorStop(1, 'rgba(6,30,34,.42)'); g.fillStyle = toi; g.fillRect(0, 0, w, h);
  g.globalCompositeOperation = 'soft-light';
  const sang = g.createLinearGradient(0, 0, 0, h * 0.6); sang.addColorStop(0, 'rgba(255,250,225,.4)'); sang.addColorStop(1, 'rgba(235,255,240,0)');
  // soft-light tô cả phần trong suốt, nên cắt lại theo hình cây.
  g.fillStyle = sang; g.fillRect(0, 0, w, h); g.globalCompositeOperation = 'destination-in'; g.drawImage(im, 0, 0);
  g.globalCompositeOperation = 'destination-out'; g.fillStyle = '#000'; g.filter = 'none'; g.beginPath(); g.moveTo(0, h);
  for (let x = 0; x <= w; x += 6) g.lineTo(x, h * (0.968 - 0.012 * Math.sin(x * 0.045) - 0.008 * Math.sin(x * 0.13 + 1)));
  g.lineTo(w, h); g.fill(); kho.set(khoa, c); return c;
};
const elip = (g: CanvasRenderingContext2D, x: number, y: number, rx: number, ry: number, mau: string, a: number) => {
  g.save(); g.translate(x, y); g.scale(rx, ry); const m = g.createRadialGradient(0, 0, 0, 0, 0, 1);
  m.addColorStop(0, `rgba(${mau},${a})`); m.addColorStop(0.55, `rgba(${mau},${a * 0.55})`); m.addColorStop(1, `rgba(${mau},0)`);
  g.fillStyle = m; g.beginPath(); g.arc(0, 0, 1, 0, 7); g.fill(); g.restore();
};
export const bongCay = (g: CanvasRenderingContext2D, W: number, H: number, k: ReturnType<typeof choCay>, chon: boolean) => {
  const x = k.x * W, y = (1 - k.day) * H, w = k.w * W;
  elip(g, x + w * 0.05, y - w * 0.015, w * 0.62, w * 0.17, '8,24,24', 0.42); elip(g, x, y - w * 0.03, w * 0.38, w * 0.075, '4,14,14', 0.75);
  if (chon) { g.save(); g.strokeStyle = 'rgba(246,243,233,.95)'; g.lineWidth = 2; g.beginPath(); g.ellipse(x, y - w * 0.03, w * 0.5, w * 0.13, 0, 0, 7); g.stroke(); g.restore(); }
};
export const bongCa = (g: CanvasRenderingContext2D, W: number, H: number, x: number, dai: number, sau: number, a: number) => elip(g, x, (1 - sauRa(sau).cao) * H, dai * 0.45, dai * 0.08, '8,24,24', 0.2 * a);
/** Vẽ cây thành từng lát ngang, càng lên ngọn càng đung đưa. */
export const veCay = (g: CanvasRenderingContext2D, W: number, H: number, im: HTMLImageElement, k: ReturnType<typeof choCay>, sau: number, lat: boolean, t: number, pha: number, no: number) => {
  const s = anhCay(im, sau), w = k.w * W * no, h = w * s.height / s.width, n = Math.max(10, Math.min(40, Math.round(h / 7)));
  g.save(); g.translate(k.x * W, (1 - k.day) * H); if (lat) g.scale(-1, 1);
  for (let i = 0; i < n; i++) {
    const cao = Math.max(0, 1 - (i + 0.5) / n - 0.16), lech = (Math.sin(t * 0.85 + pha - cao * 1.6) + 0.4 * Math.sin(t * 1.9 + pha * 2 - cao * 3)) * cao * cao * w * 0.045;
    const y0 = Math.floor(i * s.height / n), y1 = Math.floor((i + 1) * s.height / n);
    g.drawImage(s, 0, y0, s.width, y1 - y0, -w / 2 + lech, -h + y0 / s.height * h, w, (y1 - y0) / s.height * h + 0.35);
  }
  g.restore();
};

/** Vân sáng trên nền và tia nắng, tính bằng WebGL. Máy không có WebGL thì vẫn còn ảnh nền. */
export function moSang(cv: HTMLCanvasElement) {
  const gl = cv.getContext('webgl', { alpha: true, antialias: false, depth: false }); if (!gl) return null;
  const nho = (loai: number, ma: string) => { const s = gl.createShader(loai)!; gl.shaderSource(s, ma); gl.compileShader(s); return s; };
  const p = gl.createProgram()!;
  gl.attachShader(p, nho(gl.VERTEX_SHADER, 'attribute vec2 a;varying vec2 u;void main(){u=a*.5+.5;gl_Position=vec4(a,0.,1.);}'));
  gl.attachShader(p, nho(gl.FRAGMENT_SHADER, `precision highp float;varying vec2 u;uniform float t,m;
float cao(float z){return .05+.13*pow(max(z,0.)/.8,1.3);}
float van(vec2 p){vec2 q=mod(p*6.28318,6.28318)-250.,i=q;float c=1.;for(int n=0;n<4;n++){float k=t*.55*(1.-3.5/float(n+1));i=q+vec2(cos(k-i.x)+sin(k+i.y),sin(k-i.y)+cos(k+i.x));c+=1./length(vec2(q.x/(sin(i.x+k)/.005),q.y/(cos(i.y+k)/.005)));}c=1.17-pow(c/4.,1.4);return pow(abs(c),8.);}
void main(){vec2 s=vec2((u.x-.5)*1.5,u.y),d=vec2(s.x,s.y-.55)/2.6;vec3 o=vec3(0.);
if(s.y>.05&&s.y+d.y*.8<cao(.8)){float a=0.,b=.8;for(int i=0;i<10;i++){float z=(a+b)*.5;if(s.y+d.y*z>cao(z))a=z;else b=z;}
float x=s.x+d.x*a;if(abs(x)<.75)o+=vec3(1.,.97,.82)*min(van(vec2(x*1.25+.1,a*1.25)),1.3)*m*smoothstep(.75,.6,abs(x))*(1.-.45*a/.8);}
if(d.y>0.){float z=(.955-s.y)/d.y,x=s.x+d.x*z;if(z>0.&&z<.8&&abs(x)<.75)o+=vec3(.8,1.,.95)*min(van(vec2(x*.9+.3,z*2.2)),1.)*.45*smoothstep(0.,.12,z);}
float g=(u.x-.56)/(1.55-u.y),r=pow(.5+.5*sin(g*31.+sin(t*.17)*1.6+1.),3.)*.6+pow(.5+.5*sin(g*53.-t*.13),4.)*.5;
o+=vec3(.72,.95,.88)*r*.13*smoothstep(.15,.95,u.y)*smoothstep(.62,.1,abs(g))*step(u.y,.95);
o=min(o*1.25,1.);gl_FragColor=vec4(o,max(o.r,max(o.g,o.b)));}`));
  gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) return null;
  gl.useProgram(p); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.bindAttribLocation(p, 0, 'a'); gl.vertexAttribPointer(gl.getAttribLocation(p, 'a'), 2, gl.FLOAT, false, 0, 0);
  const ut = gl.getUniformLocation(p, 't'), um = gl.getUniformLocation(p, 'm');
  return (t: number, manh: number) => {
    const k = innerWidth < 700 ? 1 : 0.75, w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k); if (!w || gl.isContextLost()) return;
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; gl.viewport(0, 0, w, h); }
    gl.uniform1f(ut, t); gl.uniform1f(um, manh); gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}

/** Ảnh nhỏ của một hồ mẫu, vẽ bằng đúng cây, cá và nền của hồ thật. */
export const veMau = (cv: HTMLCanvasElement, nen: CanvasImageSource, cay: { c: Cay; rong: number; im: HTMLImageElement }[], ca: { im: HTMLImageElement; dai: number }[]) => {
  const g = cv.getContext('2d')!, W = cv.width, H = cv.height; g.imageSmoothingQuality = 'high'; g.drawImage(nen, 0, 0, W, H);
  const ds = [...cay].sort((a, b) => b.c.y - a.c.y); ds.forEach((v) => bongCay(g, W, H, choCay(v.c, v.rong), false));
  ds.forEach((v) => veCay(g, W, H, v.im, choCay(v.c, v.rong), v.c.y / TOI_DA.y, v.c.f, 0, 0, 1));
  const so = (i: number, k: number) => { const v = Math.sin((i + 1) * 12.9898 + k * 78.233) * 43758.5453; return v - Math.floor(v); };
  ca.forEach((f, i) => { const w = f.dai * W, h = w * f.im.naturalHeight / f.im.naturalWidth; g.drawImage(f.im, W * (ca.length < 6 ? 0.36 + 0.17 * i : 0.32 + 0.4 * so(i, 1)) - w / 2, H * (0.24 + 0.26 * so(i, 2)) - h / 2, w, h); });
};
