import type { ImageMetadata } from 'astro';
import thanTien from '../assets/ca-than-tien.png';
import neon from '../assets/ca-neon-xanh.png';
import anubias from '../assets/cay-anubias.png';
import rotala from '../assets/cay-rotala-do.png';
import monte from '../assets/cay-tran-chau-monte-carlo.png';
import crypto from '../assets/cay-cryptocoryne.png';

export interface SanPham {
  slug: string;
  loai: 'ca' | 'cay';
  ten: string;
  tenNgan: string;
  khoaHoc: string;
  /** Các cỡ bán. GIÁ ĐANG LÀ SỐ MẪU, sửa ở đây trước khi mở web. */
  co: { id: string; ten: string; gia: number }[];
  donVi: string;
  conHang: boolean;
  lit: number;
  title: string;
  moTa: string;
  gioiThieu: string;
  ghiChu: string;
  anh: ImageMetadata;
  alt: string;
  nen: string;
  thanhDo: { ten: string; tu: number; den: number; min: number; max: number; donVi: string }[];
  bang: [string, string][];
  muc: { h: string; p: string[] }[];
  hoi: { q: string; a: string }[];
  lienQuan: string[];
  capNhat: string;
  /** Dùng cho hồ ảo. dan: số con ít nhất của một đàn, ky: loài không nên nuôi chung. */
  nuoi?: { dan?: number; litMoiCon: number; ky: string[] };
  /** Bề ngang một khóm cây trong hồ ảo, tính bằng cm. */
  rong?: number;
}

export const sanPham: SanPham[] = [
  {
    nuoi: { litMoiCon: 50, ky: ['ca-neon-xanh'] },
    slug: 'ca-than-tien', loai: 'ca', ten: 'Cá thần tiên', tenNgan: 'Thần tiên', khoaHoc: 'Pterophyllum scalare',
    co: [{ id: '4cm', ten: '4 cm', gia: 35000 }, { id: '7cm', ten: '7 cm', gia: 60000 }, { id: '10cm', ten: '10 cm', gia: 95000 }],
    donVi: 'con', conHang: true, lit: 100,
    title: 'Cá thần tiên: giá bán, cách nuôi, cỡ hồ',
    moTa: 'Mua cá thần tiên cỡ 4, 7 và 10 cm. Xem giá, hồ tối thiểu, nhiệt độ, độ pH, cá nuôi chung được và cách thả cá mới về.',
    gioiThieu: 'Mình dẹt, vây dài, bơi chậm. Chúng nhận ra người cho ăn và hay bơi theo tay bạn trước mặt kính.',
    ghiChu: 'Hồ từ 100 lít', anh: thanTien, alt: 'Cá thần tiên bạc sọc đen, vây lưng và vây bụng dài', nen: '#CFE3DC',
    thanhDo: [{ ten: 'Nhiệt độ', tu: 24, den: 28, min: 18, max: 32, donVi: ' °C' }, { ten: 'Độ pH', tu: 6, den: 7.5, min: 5, max: 9, donVi: '' }, { ten: 'Độ cứng GH', tu: 3, den: 10, min: 0, max: 20, donVi: ' °dGH' }],
    bang: [['Tên khoa học', 'Pterophyllum scalare'], ['Nguồn gốc', 'Lưu vực sông Amazon, Nam Mỹ'], ['Cỡ trưởng thành', 'Dài khoảng 15 cm, tính cả vây thì cao hơn'], ['Hồ tối thiểu', '100 lít, cao từ 45 cm'], ['Tính cách', 'Hiền, giữ chỗ khi bắt cặp'], ['Thức ăn', 'Cám viên, trùn chỉ, bo bo, artemia']],
    muc: [
      { h: 'Hồ nào vừa cho cá thần tiên', p: ['Thần tiên cao mình nên cần cột nước sâu hơn là hồ dài. Hồ 100 lít, cao từ 45 cm nuôi được một đôi. Mỗi con lớn thêm vào nên tính thêm khoảng 50 lít.', 'Chọn dòng nước nhẹ. Vài khóm cây lá cao hoặc nhánh lũa dựng đứng cho cá chỗ núp mà vẫn chừa khoảng trống phía trước để bơi.'] },
      { h: 'Cho cá thần tiên ăn gì', p: ['Cho ăn một đến hai lần mỗi ngày, lượng vừa hết trong khoảng hai phút. Lấy cám viên chìm chậm làm chính, xen thức ăn tươi hoặc đông lạnh vài bữa mỗi tuần.', 'Cá con cần ăn nhiều bữa nhỏ hơn cá lớn. Thức ăn thừa nên hút ra ngay để nước không bẩn.'] },
      { h: 'Nuôi chung với cá nào', p: ['Thần tiên lớn sẽ ăn cá vừa miệng, và cá neon thì vừa miệng. Nên chọn cá hiền, thân dày và lớn hơn 5 cm.', 'Tránh các loài hay rỉa vây như tứ vân, vì vây dài của thần tiên rất dễ bị cắn.'] },
    ],
    hoi: [
      { q: 'Cá thần tiên cần hồ bao nhiêu lít?', a: 'Từ 100 lít cho một đôi, hồ cao từ 45 cm. Mỗi con lớn thêm vào nên tính thêm khoảng 50 lít.' },
      { q: 'Cá thần tiên nuôi chung với cá neon được không?', a: 'Không nên. Thần tiên trưởng thành có thể ăn neon vì neon chỉ dài khoảng 3,5 cm.' },
      { q: 'Cá thần tiên sống được bao lâu?', a: 'Nuôi tốt thì thường được nhiều năm, có con sống tới khoảng 10 năm.' },
    ],
    lienQuan: ['cay-anubias', 'cay-cryptocoryne', 'ca-neon-xanh'], capNhat: '2026-12-26',
  },
  {
    nuoi: { dan: 8, litMoiCon: 5, ky: ['ca-than-tien'] },
    slug: 'ca-neon-xanh', loai: 'ca', ten: 'Cá neon xanh', tenNgan: 'Neon xanh', khoaHoc: 'Paracheirodon innesi',
    co: [{ id: 'con', ten: '2 đến 3 cm', gia: 6000 }],
    donVi: 'con', conHang: true, lit: 40,
    title: 'Cá neon xanh: giá bán, cách nuôi theo đàn',
    moTa: 'Mua cá neon xanh nuôi theo đàn cho hồ thủy sinh từ 40 lít. Xem giá, số con nên thả, nhiệt độ, độ pH và cá nuôi chung hợp nhất.',
    gioiThieu: 'Một vệt xanh sáng chạy dọc thân, nửa sau đỏ rực. Đi cả đàn mới thấy hết cái đẹp.',
    ghiChu: 'Hồ từ 40 lít', anh: neon, alt: 'Cá neon xanh với sọc xanh sáng dọc thân và đuôi đỏ', nen: '#CFE3DC',
    thanhDo: [{ ten: 'Nhiệt độ', tu: 20, den: 26, min: 18, max: 32, donVi: ' °C' }, { ten: 'Độ pH', tu: 5, den: 7, min: 4, max: 9, donVi: '' }, { ten: 'Độ cứng GH', tu: 1, den: 10, min: 0, max: 20, donVi: ' °dGH' }],
    bang: [['Tên khoa học', 'Paracheirodon innesi'], ['Nguồn gốc', 'Thượng nguồn Amazon, Nam Mỹ'], ['Cỡ trưởng thành', 'Khoảng 3,5 cm'], ['Hồ tối thiểu', '40 lít cho một đàn 8 con'], ['Tính cách', 'Hiền, nhát, sống theo đàn'], ['Thức ăn', 'Cám hạt mịn, artemia, bo bo']],
    muc: [
      { h: 'Nên thả bao nhiêu con neon', p: ['Neon là cá sống đàn. Từ 8 con trở lên chúng mới dạn và bơi cùng hướng. Ít hơn, cá hay núp và nhạt màu.', 'Có thể ước lượng 5 lít nước cho một con. Hồ 60 lít thả được khoảng 12 con, và nên thả làm hai đợt cách nhau vài tuần để hồ kịp thích nghi.'] },
      { h: 'Nước và ánh sáng cho neon', p: ['Neon hợp nước mềm, hơi chua. Chỉ nên thả vào hồ đã chạy ổn định vài tuần, vì cá rất nhạy với nước mới.', 'Đáy sẫm màu, cây rậm hai bên và ánh sáng vừa phải giúp vệt xanh nổi hơn hẳn.'] },
      { h: 'Nuôi chung với cá nào', p: ['Các loài nhỏ và hiền là hợp nhất, như chuột corydoras, tép cảnh cỡ lớn hoặc các loài tetra nhỏ khác.', 'Không thả chung với cá miệng to như thần tiên trưởng thành.'] },
    ],
    hoi: [
      { q: 'Nuôi cá neon tối thiểu mấy con?', a: 'Từ 8 con trở lên. Neon sống theo đàn, nuôi ít cá sẽ nhát và nhạt màu.' },
      { q: 'Cá neon có cần sưởi không?', a: 'Neon sống tốt ở 20 đến 26 °C. Nơi có mùa đông lạnh nên gắn sưởi để nhiệt độ không tụt đột ngột.' },
      { q: 'Hồ 60 lít nuôi được bao nhiêu cá neon?', a: 'Khoảng 12 con, với hồ có lọc và đã chạy ổn định.' },
    ],
    lienQuan: ['cay-tran-chau-monte-carlo', 'cay-rotala-do', 'ca-than-tien'], capNhat: '2026-12-26',
  },
  {
    rong: 14,
    slug: 'cay-anubias', loai: 'cay', ten: 'Cây Anubias', tenNgan: 'Anubias', khoaHoc: 'Anubias barteri',
    co: [{ id: 'khom', ten: 'Một khóm', gia: 75000 }], donVi: 'khóm', conHang: true, lit: 0,
    title: 'Cây Anubias: giá bán, cách buộc lũa, chăm sóc',
    moTa: 'Mua cây Anubias, cây thủy sinh dễ trồng, ít sáng vẫn sống, không cần CO2. Xem giá, cách buộc lên lũa và cách tránh rêu bám lá.',
    gioiThieu: 'Lá dày, xanh sẫm, gần như không cần chăm. Buộc lên lũa hoặc đá là sống.',
    ghiChu: 'Ít sáng vẫn sống, buộc lên lũa', anh: anubias, alt: 'Khóm cây Anubias lá tròn xanh sẫm bám trên đá', nen: '#D5E3D3',
    thanhDo: [], bang: [['Tên khoa học', 'Anubias barteri'], ['Nguồn gốc', 'Tây Phi'], ['Vị trí', 'Tiền cảnh, trung cảnh, trên lũa và đá'], ['Ánh sáng', 'Yếu đến vừa'], ['CO2', 'Không bắt buộc'], ['Tốc độ lớn', 'Chậm'], ['Nhiệt độ', '22 đến 28 °C']],
    muc: [
      { h: 'Cách trồng Anubias', p: ['Dùng chỉ hoặc keo dán thủy sinh cố định thân rễ lên lũa, đá. Rễ sẽ tự bám sau vài tuần.', 'Đừng vùi thân rễ xuống nền. Phần thân nằm ngang màu xanh đó bị vùi sẽ thối, và cả cây chết theo.'] },
      { h: 'Vì sao lá Anubias hay bị rêu', p: ['Lá sống lâu và lớn chậm nên rêu có thời gian bám. Đặt cây chỗ bóng, dưới tán cây cao hoặc sau nhánh lũa sẽ đỡ hẳn.', 'Lá bám rêu nặng thì cắt sát gốc, cây sẽ ra lá mới.'] },
    ],
    hoi: [
      { q: 'Anubias có cần CO2 không?', a: 'Không bắt buộc. Có CO2 thì cây lớn nhanh hơn một chút, không có vẫn sống khỏe.' },
      { q: 'Trồng Anubias xuống nền được không?', a: 'Chỉ cho rễ xuống nền, còn thân rễ phải để hở. Vùi thân rễ thì cây sẽ thối.' },
    ],
    lienQuan: ['cay-cryptocoryne', 'ca-than-tien', 'cay-rotala-do'], capNhat: '2026-12-26',
  },
  {
    rong: 16,
    slug: 'cay-rotala-do', loai: 'cay', ten: 'Cây Rotala đỏ', tenNgan: 'Rotala đỏ', khoaHoc: 'Rotala rotundifolia',
    co: [{ id: 'khom', ten: 'Một khóm', gia: 35000 }], donVi: 'khóm', conHang: true, lit: 0,
    title: 'Cây Rotala đỏ: giá bán, cách trồng lên màu',
    moTa: 'Mua cây Rotala đỏ trồng hậu cảnh hồ thủy sinh. Xem giá, mức ánh sáng và CO2 để cây lên màu đỏ, cách cắt tỉa cho bụi dày.',
    gioiThieu: 'Bụi cao phía sau hồ, ngọn ửng đỏ khi đủ sáng. Cắt càng đều, bụi càng dày.',
    ghiChu: 'Đủ sáng và CO2 thì lên màu', anh: rotala, alt: 'Bụi cây Rotala ngọn đỏ, thân dưới xanh', nen: '#F0D9C8',
    thanhDo: [], bang: [['Tên khoa học', 'Rotala rotundifolia'], ['Nguồn gốc', 'Nam Á và Đông Nam Á'], ['Vị trí', 'Hậu cảnh'], ['Ánh sáng', 'Vừa đến mạnh'], ['CO2', 'Nên có'], ['Tốc độ lớn', 'Nhanh'], ['Nhiệt độ', '20 đến 28 °C']],
    muc: [
      { h: 'Làm sao cho Rotala lên màu đỏ', p: ['Màu đỏ đến từ ánh sáng mạnh, CO2 đủ và ổn định, dinh dưỡng cân đối. Thiếu một trong ba, cây vẫn sống nhưng ngả xanh.', 'Tăng sáng từ từ, mỗi tuần một ít. Tăng nhanh quá thì rêu lên trước khi cây kịp lên màu.'] },
      { h: 'Cách trồng và cắt tỉa', p: ['Cắm từng nhóm hai đến ba ngọn, cách nhau khoảng 2 cm. Khi cây gần chạm mặt nước thì cắt còn một nửa.', 'Mỗi vết cắt ra hai ngọn mới, nên sau vài lần cắt bụi sẽ dày. Ngọn vừa cắt có thể cắm lại làm cây mới.'] },
    ],
    hoi: [
      { q: 'Rotala đỏ không có CO2 thì sống được không?', a: 'Sống được, nhưng cây lớn chậm, thân thưa và thường giữ màu xanh.' },
      { q: 'Bao lâu cắt Rotala một lần?', a: 'Tùy ánh sáng, thường hai đến bốn tuần một lần, khi ngọn gần chạm mặt nước.' },
    ],
    lienQuan: ['cay-tran-chau-monte-carlo', 'cay-anubias', 'ca-neon-xanh'], capNhat: '2026-12-26',
  },
  {
    rong: 14,
    slug: 'cay-tran-chau-monte-carlo', loai: 'cay', ten: 'Cây trân châu Monte Carlo', tenNgan: 'Monte Carlo', khoaHoc: 'Micranthemum tweediei',
    co: [{ id: 'khom', ten: 'Một khóm', gia: 60000 }], donVi: 'khóm', conHang: true, lit: 0,
    title: 'Trân châu Monte Carlo: giá, cách trải nền',
    moTa: 'Mua cây trân châu Monte Carlo trải nền hồ thủy sinh. Xem giá, cách chia khóm và cấy, nhu cầu ánh sáng, CO2 và cách cắt cho thảm dày.',
    gioiThieu: 'Lá tròn nhỏ, bò sát nền thành thảm xanh. Dễ hơn trân châu Cuba mà vẫn mịn.',
    ghiChu: 'Trải nền, cắt thấp sẽ dày', anh: monte, alt: 'Khóm trân châu Monte Carlo lá tròn nhỏ xanh non', nen: '#DDE8BF',
    thanhDo: [], bang: [['Tên khoa học', 'Micranthemum tweediei'], ['Nguồn gốc', 'Nam Mỹ'], ['Vị trí', 'Tiền cảnh, trải nền'], ['Ánh sáng', 'Vừa đến mạnh'], ['CO2', 'Nên có'], ['Tốc độ lớn', 'Vừa'], ['Nhiệt độ', '20 đến 26 °C']],
    muc: [
      { h: 'Cách trải nền Monte Carlo', p: ['Chia khóm thành các cụm nhỏ cỡ đầu ngón tay, cấy cách nhau 2 đến 3 cm. Dùng nhíp ấn rễ xuống nền, chừa lá phía trên.', 'Nền hạt nhỏ giữ rễ tốt hơn sỏi to. Vài tuần đầu cần CO2 đều để cây kịp bám trước khi bong.'] },
      { h: 'Cắt thế nào cho thảm dày', p: ['Khi thảm dày hơn 3 cm thì cắt thấp. Để quá dày, lớp dưới thiếu sáng sẽ vàng rồi bong cả mảng.', 'Cắt xong nên vớt sạch lá vụn và thay một phần nước.'] },
    ],
    hoi: [
      { q: 'Trân châu Monte Carlo khác gì trân châu Cuba?', a: 'Lá Monte Carlo lớn hơn một chút và cây chịu được ánh sáng thấp hơn, nên người mới dễ trồng hơn.' },
      { q: 'Bao lâu thì Monte Carlo phủ kín nền?', a: 'Với đủ sáng và CO2, thường mất khoảng một đến hai tháng, tùy lượng cây cấy ban đầu.' },
    ],
    lienQuan: ['cay-rotala-do', 'ca-neon-xanh', 'cay-cryptocoryne'], capNhat: '2026-12-26',
  },
  {
    rong: 16,
    slug: 'cay-cryptocoryne', loai: 'cay', ten: 'Cây Cryptocoryne', tenNgan: 'Cryptocoryne', khoaHoc: 'Cryptocoryne wendtii',
    co: [{ id: 'khom', ten: 'Một khóm', gia: 45000 }], donVi: 'khóm', conHang: true, lit: 0,
    title: 'Cây Cryptocoryne: giá bán, cách trồng, rụng lá',
    moTa: 'Mua cây Cryptocoryne (tiêu thảo) cho hồ ít sáng, không cần CO2. Xem giá, cách trồng và vì sao cây rụng lá khi mới đổi hồ.',
    gioiThieu: 'Còn gọi là tiêu thảo. Lá gợn sóng, từ xanh ô liu tới nâu đỏ, hợp hồ ít sáng.',
    ghiChu: 'Rụng lá tuần đầu là bình thường', anh: crypto, alt: 'Khóm Cryptocoryne lá gợn sóng xanh ô liu và nâu đỏ', nen: '#E6DDC2',
    thanhDo: [], bang: [['Tên khoa học', 'Cryptocoryne wendtii'], ['Tên khác', 'Tiêu thảo'], ['Nguồn gốc', 'Sri Lanka'], ['Vị trí', 'Trung cảnh'], ['Ánh sáng', 'Yếu đến vừa'], ['CO2', 'Không bắt buộc'], ['Nhiệt độ', '22 đến 28 °C']],
    muc: [
      { h: 'Vì sao cây rụng lá khi mới về', p: ['Cryptocoryne phản ứng mạnh khi nước hoặc ánh sáng đổi đột ngột. Lá có thể nhũn và rụng gần hết trong vài tuần đầu.', 'Đừng nhổ bỏ. Cắt lá hỏng, để yên gốc, cây sẽ ra lá mới hợp với hồ của bạn.'] },
      { h: 'Cách trồng Cryptocoryne', p: ['Trồng gốc xuống nền, để phần cổ rễ ngang mặt nền. Cây ăn dinh dưỡng qua rễ nhiều nên hợp nền giàu dinh dưỡng hoặc phân nhét gốc.', 'Chọn chỗ trồng một lần cho lâu dài. Mỗi lần dời, cây lại có thể rụng lá.'] },
    ],
    hoi: [
      { q: 'Cryptocoryne rụng hết lá có chết không?', a: 'Thường là không. Còn gốc và rễ chắc thì cây sẽ ra lá mới sau vài tuần.' },
      { q: 'Cryptocoryne có cần nhiều ánh sáng không?', a: 'Không. Cây sống tốt ở ánh sáng yếu đến vừa.' },
    ],
    lienQuan: ['cay-anubias', 'ca-than-tien', 'cay-tran-chau-monte-carlo'], capNhat: '2026-12-26',
  },
];

export const duong = (p: Pick<SanPham, 'loai' | 'slug'>) => `/${p.loai === 'ca' ? 'ca-canh' : 'cay-thuy-sinh'}/${p.slug}/`;
export const giaTu = (p: SanPham) => Math.min(...p.co.map((c) => c.gia));
export const vnd = (n: number) => n.toLocaleString('vi-VN') + '₫';
export const tim = (slug: string) => {
  const p = sanPham.find((x) => x.slug === slug);
  if (!p) throw new Error('Không có sản phẩm ' + slug);
  return p;
};
