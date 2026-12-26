import { cuaHang as c } from '../data/cua-hang';
import { duong, giaTu, type SanPham } from '../data/san-pham';

type Site = URL | undefined;
export const tuyet = (p: string, site: Site) => new URL(p, site).href;

export function toChuc(site: Site) {
  const coDiaChi = c.diaChi && c.thanhPho;
  return {
    '@type': coDiaChi ? 'PetStore' : 'OnlineStore',
    '@id': tuyet('/#cua-hang', site),
    name: c.ten,
    alternateName: c.tenDayDu,
    description: c.moTa,
    slogan: c.khauHieu,
    url: tuyet('/', site),
    logo: tuyet('/icon-512.png', site),
    image: tuyet('/og/trang-chu.jpg', site),
    sameAs: [c.facebook],
    ...(c.dienThoai && { telephone: c.dienThoai }),
    ...(c.email && { email: c.email }),
    ...(coDiaChi && {
      address: { '@type': 'PostalAddress', streetAddress: c.diaChi, addressLocality: c.quan || c.thanhPho, addressRegion: c.thanhPho, addressCountry: 'VN' },
      ...(c.viDo && { geo: { '@type': 'GeoCoordinates', latitude: c.viDo, longitude: c.kinhDo } }),
      ...(c.gioMoCua && { openingHours: c.gioMoCua }),
      currenciesAccepted: 'VND',
    }),
  };
}

export const vetDuong = (vet: [string, string][], site: Site) => ({
  '@type': 'BreadcrumbList',
  itemListElement: vet.map(([name, url], i) => ({ '@type': 'ListItem', position: i + 1, name, item: tuyet(url, site) })),
});

export const danhSach = (ds: SanPham[], site: Site) => ({
  '@type': 'ItemList',
  itemListElement: ds.map((p, i) => ({ '@type': 'ListItem', position: i + 1, url: tuyet(duong(p), site), name: p.ten })),
});

export function sanPhamLd(p: SanPham, anh: string[], site: Site) {
  const url = tuyet(duong(p), site);
  const chung = { description: p.moTa, image: anh.map((a) => tuyet(a, site)), brand: { '@type': 'Brand', name: c.ten }, category: p.loai === 'ca' ? 'Cá cảnh' : 'Cây thủy sinh' };
  const offer = (gia: number, u: string) => ({
    '@type': 'Offer', url: u, price: gia, priceCurrency: 'VND', itemCondition: 'https://schema.org/NewCondition',
    availability: 'https://schema.org/' + (p.conHang ? 'InStock' : 'OutOfStock'), seller: { '@id': tuyet('/#cua-hang', site) },
  });
  if (p.co.length === 1) return { '@type': 'Product', '@id': url + '#sp', name: p.ten, sku: p.slug, ...chung, offers: offer(giaTu(p), url) };
  return {
    '@type': 'ProductGroup', '@id': url + '#sp', name: p.ten, productGroupID: p.slug, url, variesBy: ['https://schema.org/size'], ...chung,
    hasVariant: p.co.map((k) => ({ '@type': 'Product', name: `${p.ten} ${k.ten}`, sku: `${p.slug}-${k.id}`, size: k.ten, ...chung, offers: offer(k.gia, `${url}?co=${k.id}`) })),
  };
}

export const hoiDap = (hoi: { q: string; a: string }[]) => ({
  '@type': 'FAQPage',
  mainEntity: hoi.map((h) => ({ '@type': 'Question', name: h.q, acceptedAnswer: { '@type': 'Answer', text: h.a } })),
});
