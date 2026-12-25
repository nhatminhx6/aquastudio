from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from aquaintel.listener import connect, intent, Watcher, listener, match, offer, phrases, unread
from aquaintel.native import EmbeddedJob


def hit(kind, words, text):
    return match(text, kind, phrases(words)) is not None


class ListenerTest(TestCase):
    def test_buyers(self):
        for text in ('Cần mua 10 con hồng mi', 'Tìm Fila trống 8-9 HCM', 'can mua fila', 'miền nam cần kiếm mái fila ạ',
                     'Thủ Đức có anh em nào chia fila ko', 'Có bác nào ở HN thanh lý mi bóng đêm ko ạ?',
                     'Cần mua gấp:\n- 5 neon\n- 2 fila', 'có pass lẻ không bạn, mình cần 2 fila'):
            self.assertTrue(hit('buy', 'hồng mi', text), text)
            self.assertFalse(hit('sell', 'hồng mi', text), text)

    def test_sellers(self):
        for text in ('Fila size 7-8 60k', 'Cần trừ nguyên đàn. Fila sz13', 'Thanh lý:\n- fila 2 con',
                     'Ai cần mua fila ib em', 'Em bán fila', 'Fila tìm chủ mới ạ'):
            self.assertTrue(hit('sell', 'hồng mi', text), text)
            self.assertFalse(hit('buy', 'hồng mi', text), text)
        for text in ('Fila này ổn không các bác', 'Đã bán fila', 'Cần tìm fila (đã mua ạ)'):
            self.assertFalse(hit('sell', 'hồng mi', text) or hit('buy', 'hồng mi', text), text)
        self.assertFalse(hit('buy', 'fila', 'Fila tím bạn nào nuôi rồi'))

    def test_racks(self):
        words = 'dàn hồ 2 tầng, 3 tầng'
        for text in ('Thanh lý dàn hồ 3 tầng', 'Pass giàn bể 2 tang 5tr', 'Bán dàn 3 tầng 6 hồ', 'thanh ly ke ho ca 2tang',
                     'Cần ra dàn hồ\nLoại 2-3 tầng', 'Bán dàn hồ hai tầng'):
            self.assertTrue(hit('sell', words, text), text)
        for text in ('Bán dàn hồ, mua 2 tặng 1', 'Bán dàn 2 hồ 4 tầng', 'Bán đèn 3 tầng', 'Cần mua dàn hồ 2 tầng'):
            self.assertFalse(hit('sell', words, text), text)
        for bad in ('', ' , ', '3', 'a'*301):
            with self.assertRaises(ValueError):
                phrases(bad)

    def test_missing_letter(self):
        for words in ('dàn 2 tần, dàn 3 tần', 'dan 2 tan, dan 3 tan', 'dàn 2 tầng, dàn 3 tầng'):
            for text in ('Thanh lý dàn hồ 3 tầng', 'Pass giàn 2 tang', 'Bán dàn 2 tần', 'thanh ly dan ho 3 tan'):
                self.assertTrue(match(text, 'sell', phrases(words)), (words, text))
            self.assertIsNone(match('Bán dàn 4 tầng', 'sell', phrases(words)))

    def test_misspelled(self):
        for words, text in (
                ('hồng mi', 'Bán hồng my 50k'), ('hồng mi', 'Bán hông mi'), ('hồng mi', 'Bán hổng mi'), ('hồng mi', 'Bán hồn mi size 4'),
                ('hồng mi', 'Bán hồngmi'), ('hồng mi', 'Bán filla indo'), ('cá rồng', 'Pass ká rồng'), ('krishna', 'Pass karishna'),
                ('krishna', 'Bán krisnha'), ('tủ sắt', 'Bán tủ xắt'), ('hồ cubic', 'Bán hồ cupic 40'), ('dàn hồ 2 tầng', 'Thanh lí dàng hồ 2 tần'),
                ('dàn hồ 2 tầng', 'tl hồ dàn 2 tầng'),
                # The keyword is the misspelled one.
                ('hồng my', 'Bán hồng mi'), ('hồng my', 'Bán fila'), ('krisnha', 'Bán krisna'), ('hồ cupic', 'Bán hồ cubic')):
            self.assertTrue(match(text, 'sell', phrases(words)), (words, text))
        for words, text in (
                ('congo', 'Bán hồ công ty'), ('cá hổ', 'Bán cá hồ'), ('cá hổ', 'Bán cá có size'), ('dàn hồ', 'Bán dọn hồ'), ('hồ kính', 'Bán hồ mình'),
                ('2 tầng', 'Bán 2 tặng 1'), ('cá vàng', 'Bán cá vẫn khỏe'), ('timer', 'Bán tiger'), ('fila', 'Bán file'), ('dàn hồ 2 tầng', 'Bán dàng hồ 3 tần')):
            self.assertIsNone(match(text, 'sell', phrases(words)), (words, text))

    def test_search(self):
        rows = [dict(id=1, text='Bán bộ hồ 2 tầng'), dict(id=2, text='Hỏi', comments=[dict(text='có hồng my nè')]), dict(id=3, text='Bán đèn')]
        found = lambda words: listener(Path('unused'), dict(action='search', words=words), lambda: rows)['ids']
        self.assertEqual(found('2 tần,3 tần'), ['1'])
        self.assertEqual(found('fila, 2 tan'), ['1', '2'])
        self.assertEqual(found('2'), [])

    def test_each_listing_names_the_post_to_star(self):
        rows = [dict(id=1, text='Bán fila 50k'), dict(id='2', text='Hỏi giá', comments=[dict(id='c9', text='Mình bán fila nè')]),
                dict(id='radar/7', text='Bán fila đẹp')]
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'listener.sqlite'
            alerts = listener(path, dict(action='save', kind='any', words='fila'), lambda: rows)['alerts']
            self.assertEqual({a['text']: a['post'] for a in alerts}, {'Bán fila 50k': '1', 'Mình bán fila nè': '2', 'Bán fila đẹp': None})
            gone = listener(path, dict(action='list'), lambda: rows[1:])['alerts']
            self.assertNotIn('post', next(a for a in gone if a['text'] == 'Bán fila 50k'))
        found = listener(Path('unused'), dict(action='feed', words='fila'), lambda: rows)['posts']
        self.assertEqual({p['text']: p['post'] for p in found}, {'Bán fila 50k': '1', 'Mình bán fila nè': '2', 'Bán fila đẹp': None})

    def test_store(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'listener.sqlite'
            post = lambda i, text: dict(id=str(i), text=text, url='https://www.facebook.com/groups/a/posts/1/')
            saved = [post(1, 'Tìm fila')]
            offer(path, saved)
            self.assertFalse(path.exists())
            state = listener(path, dict(action='save', kind='buy', words='hồng mi'), lambda: saved)
            self.assertEqual((state['added'], state['unread'], len(state['alerts'])), (1, 0, 1))
            self.assertIn('fila', state['rules'][0]['also'])
            repost = 'Cần mua 10 con hồng mi bóng đêm size 7-8 ở khu vực HCM ạ'
            offer(path, [post(2, repost)])
            offer(path, [post(2, repost), post(3, repost.upper()), post(4, 'Bán fila 60k')])
            self.assertEqual(unread(path), 1)
            offer(path, [dict(post(5, 'Đẹp quá'), comments=[dict(id='c', text='Em cần 2 fila')])])
            state = listener(path, dict(action='list'), None)
            self.assertEqual(state['unread'], 2)
            self.assertTrue(state['alerts'][0]['comment'])
            seen = state['alerts'][0]['id']
            offer(path, [post(6, 'Tìm fila mái')])
            self.assertEqual(listener(path, dict(action='read_all', upto=seen), None)['unread'], 1)
            rule = state['rules'][0]['id']
            listener(path, dict(action='toggle', id=rule, enabled=False), None)
            offer(path, [post(7, 'Tìm fila trống')])
            self.assertEqual(unread(path), 1)
            state = listener(path, dict(action='toggle', id=rule, enabled=True), lambda: [post(7, 'Tìm fila trống')])
            self.assertEqual((state['unread'], len(state['alerts'])), (1, 5))
            with self.assertRaises(ValueError):
                listener(path, dict(action='save', kind='buy', words='hồng mi'), lambda: [])
            state = listener(path, dict(action='save', id=rule, kind='sell', words='congo'), lambda: [])
            self.assertEqual(state['alerts'], [])
            self.assertEqual(listener(path, dict(action='delete', id=rule), None)['rules'], [])

    def test_dates(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'listener.sqlite'
            url = 'https://www.facebook.com/groups/a/posts/1/'
            old = dict(id='1', text='Tìm fila', url=url, seen_at='2026-12-16T00:00:00+00:00', seen_precision='day')
            new = dict(id='2', text='Cần mua fila', url=url, published_at='2026-12-20T00:00:00+00:00', published_precision='hour',
                       collected_at='2026-12-23T00:00:00+00:00')
            talk = dict(id='3', text='Đẹp quá', url=url, published_at='2026-12-01T00:00:00+00:00', comments=[
                dict(id='c', text='Em cần 2 fila', published_at='2026-12-22T00:00:00+00:00', published_precision='day')])
            listener(path, dict(action='save', kind='buy', words='hồng mi'), lambda: [old, new, talk])
            alerts = listener(path, dict(action='list'), None)['alerts']
            self.assertEqual([a['published_at'] for a in alerts], [talk['comments'][0]['published_at'], new['published_at'], None])
            self.assertEqual((alerts[0]['published_precision'], alerts[1]['seen_at']), ('day', new['collected_at']))
            self.assertEqual((alerts[2]['seen_at'], alerts[2]['seen_precision']), (old['seen_at'], 'day'))
            # A later scan reads the exact posting time.
            exact = dict(old, published_at='2026-12-15T03:00:00+00:00', published_precision=None)
            alerts = listener(path, dict(action='list'), lambda: [exact])['alerts']
            self.assertEqual(alerts[2]['published_at'], exact['published_at'])
            self.assertEqual(len(alerts), 3)

    def test_watcher(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'listener.sqlite'
            rows, stamp = [], [0]
            watcher = Watcher(path, lambda: stamp[0], lambda: rows)
            watcher.check()
            listener(path, dict(action='save', kind='sell', words='dàn hồ 3 tầng'), lambda: rows)
            rows.append(dict(id='1', text='Pass dàn hồ 3 tầng', url=''))
            watcher.check()
            stamp[0] = 1
            watcher.check()
            watcher.check()
            self.assertEqual(unread(path), 1)
            # After an update improves matching, old posts it newly finds stay quiet and new ones do not.
            with connect(path) as db:
                db.execute('PRAGMA user_version=0')
                db.execute('DELETE FROM alerts')
            watcher = Watcher(path, lambda: stamp[0], lambda: rows)
            watcher.check()
            self.assertEqual((unread(path), len(listener(path, dict(action='list'), lambda: rows)['alerts'])), (0, 1))
            rows.append(dict(id='2', text='Bán dàn hồ 3 tầng', url=''))
            stamp[0] = 2
            watcher.check()
            self.assertEqual(unread(path), 1)

    def test_update_drops_alerts_it_no_longer_accepts(self):
        self.assertEqual(intent('Trải nghiệm xong, cần thy lánh'), 'sell')
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'listener.sqlite'
            rows = [dict(id='1', text='Tìm fila', url=''), dict(id='2', text='Cần tìm mi fila', url='')]
            listener(path, dict(action='save', kind='buy', words='hồng mi'), lambda: rows)
            with connect(path) as db:
                db.execute('PRAGMA user_version=2')
                db.execute("UPDATE alerts SET payload=replace(payload,'Cần tìm mi fila','Cần thy lánh mi fila') WHERE source='2'")
            Watcher(path, lambda: 1, lambda: []).check()
            self.assertEqual([a['text'] for a in listener(path, dict(action='list'), lambda: rows)['alerts']], ['Tìm fila'])

    def test_posts_dropped_by_the_price_filter_are_heard(self):
        with TemporaryDirectory() as tmp:
            job = EmbeddedJob(Path(tmp)/'ui')
            heard = []
            job.on_rows = heard.extend
            job.start(dict(url='https://www.facebook.com/groups/demo/', limit=5, comments=False, priceOnly=True))
            job.batch(dict(token=job.poll()['token'], rows=[dict(id='9', text='Pass dàn hồ 3 tầng', comments=['x'])]))
            self.assertEqual(job.rows(), [])
            self.assertEqual(heard[0]['url'], 'https://www.facebook.com/groups/demo/posts/9/')
            self.assertIsNone(heard[0]['comments'])

    def test_feed(self):
        post = lambda i, text, at=None, **more: dict(id=str(i), text=text, url='', published_at=at, seen_at='2026-12-23T09:00:00+00:00', **more)
        rows = [post(1, 'Tìm fila', '2026-12-20T00:00:00+00:00'), post(2, 'Bán fila 60k', '2026-12-22T00:00:00Z'),
                post(3, '', '2026-12-21T00:00:00+00:00'), post(4, 'Hồ đẹp quá'),
                post(5, 'Đẹp', '2026-12-19T00:00:00+00:00', comments=[dict(id='c', text='Em cần mua 2 fila', published_at='2026-12-23T00:00:00+00:00')])]
        ids = lambda **body: [p['id'] for p in listener(None, dict(action='feed', **body), lambda: rows)['posts']]
        self.assertEqual(ids(), ['2', '3', '1', '5', '4'])
        self.assertEqual(ids(kind='buy'), ['5/c', '1'])
        self.assertEqual(ids(kind='sell'), ['2'])
        self.assertEqual(ids(words='hồng mi'), ['5/c', '2', '1'])
        self.assertEqual(ids(kind='sell', words='hồng mi'), ['2'])
        page = listener(None, dict(action='feed', limit=2), lambda: rows)
        self.assertEqual((len(page['posts']), page['total'], page['posts'][0]['purpose']), (2, 5, 'sell'))
        repost = 'Cần mua 10 con hồng mi bóng đêm size 7-8 ở khu vực HCM ạ'
        rows = [post(1, repost, '2026-12-20T00:00:00+00:00'), post(2, repost, '2026-12-21T00:00:00+00:00')]
        self.assertEqual(ids(), ['2'])
        with self.assertRaises(ValueError):
            ids(kind='x')

    def test_plus_and_minus(self):
        for text in ('Cần + fila sz 8', 'E cần ( + ) 2 fila', 'E cần +1 cặp fila', 'Cần + fila, ai pass quăng vô cmt', 'Cần mua:\n- 5 neon\n- 2 fila',
                     'Cần tìm - 1 cặp fila'):
            self.assertTrue(hit('buy', 'fila', text), text)
        for text in ('E cần - 2 em fila', 'Cần (-) fila', 'Cần – đàn fila', 'HN đông quá e -4 fila ạ', 'Hcm em - cặp fila', 'Mình cần -\nFila 3 con',
                     'Fila cho ai cần + ship'):
            self.assertTrue(hit('sell', 'fila', text), text)
            self.assertFalse(hit('buy', 'fila', text), text)
