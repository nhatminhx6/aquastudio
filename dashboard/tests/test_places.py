from unittest import TestCase

from aquaintel.classification.context import aligned
from aquaintel.places import areas, label


def find(text):
    return areas(*aligned(text))


class Places(TestCase):
    def test_districts_carry_their_province(self):
        for text, expected in (('Thanh lý hồ Q12 HCM', ['TP.HCM/Quận 12']), ('Kv sg q4 q7', ['TP.HCM/Quận 4', 'TP.HCM/Quận 7']), ('Bán hồ kv sài gòn', ['TP.HCM']),
                               ('Dĩ An, Bình Dương', ['Bình Dương/Dĩ An']), ('ở an phú đông', ['TP.HCM/Quận 12']), ('Biên Hoà cần trừ', ['Đồng Nai/Biên Hòa']),
                               ('bể ở linh đàm hn', ['Hà Nội/Hoàng Mai']), ('kv đức hoà', ['Long An/Đức Hòa']), ('loanh quang bình thạnh, thủ đức', ['TP.HCM/Bình Thạnh', 'TP.HCM/Thủ Đức']), ('kv TDM', ['Bình Dương/Thủ Dầu Một']),
                               ('Thủ Đức - Dĩ An', ['TP.HCM/Thủ Đức', 'Bình Dương/Dĩ An']), ('Vsip-Bắc ninh', ['Bắc Ninh'])):
            self.assertEqual(find(text), expected, text)

    def test_ordinary_words_are_not_places(self):
        for text in ('Cho cá đi ăn', 'giá lại mềm', 'em quân 0971813572', 'đống đá cũ', 'cao bằng nhau', 'biến hoá khó lường', 'chậu nhựa Long Thành 61x42',
                     'Tdm mini 160 ưng cây nào', 'đông anh em quá', 'xa lộ Hà Nội', 'kim long an toàn', 'cỏ huệ nước', 'quán 2 tầng', 'Có gửi ra Hà Nội'):
            self.assertEqual(find(text), [], text)

    def test_shared_ward_names_follow_the_next_province(self):
        self.assertEqual(find('Khu công nghiệp Tân Bình. Bình Dương'), ['Bình Dương'])
        self.assertEqual(find('Giao Gò Vấp, Tân Bình, Bình Dương'), ['TP.HCM/Gò Vấp', 'TP.HCM/Tân Bình', 'Bình Dương'])

    def test_label(self):
        self.assertEqual([label(a) for a in ('TP.HCM/Quận 7', 'Bình Dương/Dĩ An', 'Huế')], ['Quận 7', 'Dĩ An, Bình Dương', 'Huế'])
