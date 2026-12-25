import json
import unittest

from aquaintel import leads, listener
from aquaintel.classification import INTENTS, classify, intents_of, kind_of
from aquaintel.classification.purpose import LABELS, model, read
from aquaintel.classification.train import HAND, NAMES, families


class PurposeTest(unittest.TestCase):
    # Reworded from what people write in the groups. None of these lines is in the training list.
    CASES = {
        'offer': ('Quận 7 cần - 2 cặp hồng mi size 8, 250k', 'Ly thánh hồ 844 full lọc 700k Bình Tân', 'Trừ bớt đàn molly cho đỡ chật hồ ae ib nha', 'Ai cần mua chân hồ thì nhắn em',
                  'Lũa sa tùng hợp bể 90 mời ace tham khảo', 'Nhận làm chân hồ theo yêu cầu, zalo 0900000000', 'Tặng bầy ốc cho bạn nào ở quận 9 qua lấy'),
        'want': ('Cần mua lọc thùng cũ', 'Em cần tìm hồ 644 khu vực Gò Vấp', 'Cần + cặp tambra size 10', 'Ae nào thanh lý đèn 60cm không ạ', 'E tìm mái assi kv hcm', 'Có ai bán tép đỏ không ạ'),
        'question': ('Cá em bị nấm trắng thì chữa sao ạ', 'Cho em hỏi con này là cá gì vậy', 'Hồ 60 nuôi cá dĩa được không các bác', 'Mn cho em xin cách diệt rêu tóc với ạ'),
        'talk': ('Chúc anh em cuối tuần vui vẻ', 'Ngắm cá buổi sáng thấy yêu đời ghê', 'Lạnh quá ae ơi'),
        'unsure': ('', '   ', '...'),
    }

    def test_reads_the_way_people_write(self):
        for kind, texts in self.CASES.items():
            for text in texts:
                self.assertEqual(read(text)[0], kind, (text, read(text)))

    def test_model_file_is_whole(self):
        labels, bias, weights, known = model()
        self.assertEqual(set(labels), set(LABELS)-{'unsure'})
        self.assertTrue(len(bias) == 4 and len(weights) > 1000 and all(len(w) == 4 for w in weights.values()) and set(weights) <= known)
        self.assertGreater(len(json.loads(HAND.read_text())), 1500)
        self.assertLessEqual(set(json.loads(HAND.read_text()).values()), set(NAMES))

    def test_purposes_agree_with_the_group(self):
        for kind in LABELS:
            for hints in ([], ['buy', 'clearance'], ['share', 'exchange'], ['ask', 'sell', 'buy']):
                found = intents_of(kind, hints)
                self.assertEqual(kind_of(found), kind)
                self.assertLessEqual(set(found), set(INTENTS))
        self.assertEqual(classify(dict(text='Thanh lý hồ 60 giá 300k'))['intents'], ['clearance'])

    def test_a_question_about_a_fish_is_not_a_deal_or_an_alert(self):
        row = dict(id='1', text='Cho em hỏi cần mua thuốc gì để chữa nấm cho fila ạ', url='')
        self.assertEqual(read(row['text'])[0], 'question')
        self.assertFalse(leads.buying(row) or leads.selling(row))
        self.assertEqual(listener.feed([row], 'buy', 'fila')['total'], 0)
        self.assertEqual(listener.feed([row], 'any', 'fila')['posts'][0]['purpose'], 'question')

    def test_near_copies_stay_together(self):
        a, b, c = families(['Lũa kim sa tùng nguyên khối hợp bể 90 ạ', 'lũa kim sa tùng nguyên khối hợp bể 80 ạ', 'Tìm fila'])
        self.assertTrue(a == b != c)


if __name__ == '__main__':
    unittest.main()
