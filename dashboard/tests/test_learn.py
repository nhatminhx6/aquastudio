from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from aquaintel import learn, ui


def post(text, *groups, method='local', ai=(), entities=()):
    return dict(id=text, text=text, classification=dict(method=method, categories=list(groups) or ['unknown'], entities=list(entities)),
                ai_items=[dict(name=n, category=c, written=w, price=p) for n, c, w, p in ai])


def read(name, group, texts, written='', price=None):
    return [post(t, ai=[(name, group, written, price)]) for t in texts]


THREE = ['thanh lý zorbax còn mới', 'dư zorbax cần bay', 'zorbax cũ ai cần ib']


class Study(TestCase):
    def test_three_separate_posts_teach_a_phrase(self):
        lessons = learn.study(read('zorbax', 'equipment', THREE))
        self.assertEqual(lessons['group'], {'zorbax': ('equipment', 3)})
        self.assertEqual(learn.groups_of('Bán ZORBAX giá rẻ', lessons), ['equipment'])
        self.assertEqual(learn.study(read('zorbax', 'equipment', THREE[:2]))['group'], {})
        self.assertEqual(learn.study(read('zorbax', 'equipment', [THREE[0], THREE[0]+'!', THREE[0].upper()]))['group'], {})

    def test_disagreement_or_a_clash_with_known_posts_fails_the_exam(self):
        rows = read('zorbax', 'equipment', THREE)
        self.assertEqual(learn.study(rows+read('zorbax', 'fish', ['cá zorbax đẹp']))['group'], {})
        known = [post(f'zorbax loại {w}', 'plants') for w in ('một', 'hai')]
        self.assertEqual(learn.study(rows+known)['group'], {})

    def test_one_product_name_typed_by_the_user_is_enough_and_beats_the_ai(self):
        fixed = post('thanh lý zorbax còn mới', 'plants', method='manual', ai=[('zorbax', 'fish', '', None)],
                     entities=[dict(name='Zorbax', category='plants')])
        self.assertEqual(learn.study([fixed])['group'], {'zorbax': ('plants', 3)})

    def test_way_of_writing_a_price(self):
        rows = [post(f'đèn {w} 200ca', ai=[('đèn', 'equipment', '200ca', 200_000)]) for w in ('đỏ', 'xanh', 'trắng')]
        lessons = learn.study(rows)
        self.assertEqual(lessons['price'], {'ca': (1000, 3)})
        self.assertEqual(learn.read_prices('Bán lọc 350ca, gọi 0903366339', lessons), ['350k'])
        # The AI saw the same writing without a price, so it may mean something else.
        self.assertEqual(learn.study(rows+[post('hồ 40ca', ai=[('hồ', 'tanks', '', None)])])['price'], {})
        self.assertIsNone(learn.suffix('200cm', 200_000))

    def test_known_and_hand_labels_never_change(self):
        lessons = dict(group={'zorbax': ('equipment', 3)}, price={})
        for label in (dict(method='manual', categories=['unknown']), dict(method='local', categories=['fish'])):
            self.assertIs(learn.fill_label(label, 'zorbax', lessons), label)
        self.assertEqual(learn.fill_label(dict(method='local', categories=['unknown']), 'zorbax', lessons)['method'], 'learned')


class Saved(TestCase):
    def test_update_drops_wrong_lessons_and_respects_a_ban(self):
        with TemporaryDirectory() as tmp:
            lessons = learn.Lessons(Path(tmp)/'learn.sqlite')
            rows = read('zorbax', 'equipment', THREE)
            self.assertEqual(lessons.update(rows), (1, 0))
            self.assertEqual(lessons.update(rows), (0, 0))
            self.assertEqual(lessons.update(rows+read('zorbax', 'fish', ['cá zorbax đẹp'])), (0, 1))
            lessons.update(rows)
            lessons.ban('group', 'zorbax')
            self.assertEqual(lessons.update(rows), (0, 0))
            self.assertEqual(lessons.read()['group'], {})
            with self.assertRaises(ValueError):
                lessons.ban('group', 'zorbax')

    def test_lessons_label_new_posts_in_the_app(self):
        with TemporaryDirectory() as tmp, mock.patch.object(ui, 'BASE', Path(tmp)/'ui'):
            lessons = learn.Lessons(Path(tmp)/'learn.sqlite')
            lessons.update(read('zorbax', 'equipment', THREE)+[post(f'đèn {w} 200ca', ai=[('đèn', 'equipment', '200ca', 200_000)]) for w in ('đỏ', 'xanh', 'trắng')])
            row, = ui.classify_rows([dict(id='9', text='Thanh lý zorbax 350ca Tân Bình')])
            lessons.note([row])
            day, = lessons.report()['progress']
        self.assertEqual((row['market_categories'], row['classification']['method'], row['prices'], row['price_from']), (['equipment'], 'learned', ['350k'], 'App tự học'))
        self.assertEqual((day['grouped'], day['priced']), (1, 1))
