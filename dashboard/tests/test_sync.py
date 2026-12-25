from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import shutil
import subprocess

from aquaintel import fanpage, leads, sync, ui
from aquaintel.classification import ClassificationStore
from aquaintel.ledger import ledger
from aquaintel.listener import Watcher, listener
from aquaintel.radar import radar
from aquaintel.seek import seek
from aquaintel.video import video
from test_video import DATA


class SyncTest(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.hub,self.a,self.b = [Path(folder.name)/name/'data' for name in ('hub','a','b')]
        sync.configure(self.hub,dict(role='hub'))
        self.opts = dict(role='client',host='demo@mini.local',path=str(self.hub.parent),minutes=1)
        for root in [self.a,self.b]:
            sync.configure(root,self.opts)
        self.item = dict(action='create',kind='out',category='Cá',name='Congo',unit='con',
                         qty='10',price=80000,note='',day='2026-01-05')

    def send(self,req):
        return json.loads(sync.encode(sync.exchange(self.hub,json.loads(sync.encode(req)))))

    def run_sync(self,root):
        sync.replicate(root,self.send)

    def cash(self,root,**kwargs):
        return ledger(root/'cashbook.sqlite',kwargs or dict(action='list'))

    def test_three_macs_conflict_and_delete(self):
        for root,name in [(self.a,'Fila'),(self.b,'Congo')]:
            self.cash(root,**dict(self.item,name=name))
            self.run_sync(root)
        self.run_sync(self.a)
        for root in [self.hub,self.a,self.b]:
            self.assertEqual({r['name'] for r in self.cash(root)}, {'Fila','Congo'})
        for root,note in [(self.a,'a'),(self.b,'b')]:
            row=next(r for r in self.cash(root) if r['name']=='Fila')
            self.cash(root,**dict(self.item,action='update',name='Fila',id=row['id'],revision=row['revision'],note=note))
            self.run_sync(root)
        conflict,=sync.status(self.b)['conflicts']
        self.assertEqual((conflict['local'][-2],conflict['remote'][-2]),('b','a'))
        sync.resolve(self.b,conflict['key'],'local',conflict['token'])
        self.run_sync(self.b)
        self.run_sync(self.a)
        row=next(r for r in self.cash(self.a) if r['name']=='Fila')
        self.assertEqual(row['note'],'b')
        self.cash(self.a,action='remove',id=row['id'],revision=row['revision'])
        self.run_sync(self.a)
        self.run_sync(self.b)
        self.assertEqual(len(self.cash(self.b)),1)
        self.run_sync(self.b)
        self.assertEqual(sync.status(self.b)['sent'],0)

    def test_posts_hide_and_history(self):
        for root,name in [(self.hub,'hub'),(self.a,'client')]:
            folder = root/'ui'/name/'test'/'posts'
            folder.mkdir(parents=True)
            (folder/'posts.json').write_text(json.dumps([dict(id='42',url='https://example.org',text='Congo',comments=[dict(id=name,text=name)])]))
            (folder/'posts.csv').touch()
        self.run_sync(self.a)
        self.run_sync(self.b)
        self.run_sync(self.a)
        for root in (self.hub,self.a,self.b):
            with patch.object(ui,'BASE',root/'ui'):
                row,=ui.aggregate_rows()
                self.assertEqual(len(row['comments']),2)
                self.assertEqual(len(ui.archives())+len(sync.remote_index(root)[0]),2)
        with patch.object(ui,'BASE',self.b/'ui'):
            ui.bury(['42'])
        self.run_sync(self.b)
        self.run_sync(self.a)
        with patch.object(ui,'BASE',self.a/'ui'):
            self.assertFalse(ui.aggregate_rows())

    def test_manual_labels_and_radar(self):
        row = dict(id='1',text='Congo')
        def labels(root):
            return ClassificationStore(root/'classification.sqlite')
        labels(self.a).save(row,dict(categories=['fish'],intents=['sell'],entities=[]))
        radar(self.a/'radar.sqlite',dict(action='add',url='https://example.org/thread/1',text='Cần mua Congo'))
        self.run_sync(self.a)
        self.run_sync(self.b)
        self.assertEqual(labels(self.b).enrich([dict(row)])[0]['classification']['method'],'manual')
        labels(self.b).reset(row)
        lead,=radar(self.b/'radar.sqlite',{})['rows']
        radar(self.b/'radar.sqlite',dict(action='delete',id=lead['id']))
        self.run_sync(self.b)
        self.run_sync(self.a)
        self.assertNotEqual(labels(self.a).enrich([dict(row)])[0]['classification']['method'],'manual')
        self.assertEqual(radar(self.a/'radar.sqlite',{})['rows'],[])

    def test_favorites_are_shared_and_removed(self):
        stars = lambda root: sync.favorites.read(root)
        for pid in ('1','2'):
            sync.favorites.change(self.a,pid,True)
        sync.favorites.change(self.b,'3',True)
        for root in (self.a,self.b,self.a):
            self.run_sync(root)
        for root in (self.hub,self.a,self.b):
            self.assertEqual(set(stars(root)),{'1','2','3'})
        sync.favorites.change(self.b,'1',False)
        sync.favorites.change(self.hub,'2',False)
        for root in (self.b,self.a):
            self.run_sync(root)
        for root in (self.hub,self.a,self.b):
            self.assertEqual(stars(root),['3'])
            self.assertFalse(sync.status(root)['conflicts'])
        self.run_sync(self.a)
        self.assertEqual((sync.status(self.a)['sent'],sync.status(self.a)['received']),(0,0))
        (self.a/'favorites.json').unlink()
        with self.assertRaisesRegex(ValueError,'favorites'):
            self.run_sync(self.a)
        self.assertEqual(stars(self.hub),['3'])

    def test_favorites_wait_until_both_macs_are_updated(self):
        sync.favorites.change(self.hub,'1',True)
        sync.favorites.change(self.a,'2',True)
        def old_client(req):
            return self.send({k:v for k,v in req.items() if k!='more'})
        def old_hub(req):
            self.assertFalse([k for k in req.get('changes',{}) if k.startswith('love/')])
            reply = old_client(req)
            self.assertFalse([k for k in reply.get('delta',{}) if k.startswith('love/')])
            reply.pop('more')
            return reply
        sync.replicate(self.a,old_hub)
        self.assertEqual(sync.favorites.read(self.a),['2'])
        self.run_sync(self.a)
        for root in (self.hub,self.a):
            self.assertEqual(set(sync.favorites.read(root)),{'1','2'})

    def scan(self,root,rows):
        folder = root/'ui'/'x'/'test'/'posts'
        folder.mkdir(parents=True,exist_ok=True)
        (folder/'posts.json').write_text(json.dumps(rows))
        (folder/'posts.csv').touch()

    def ring(self,root):
        with patch.object(ui,'BASE',root/'ui'):
            Watcher(root/'listener.sqlite',ui.heard_stamp,ui.heard_rows).check()
            return listener(root/'listener.sqlite',{},ui.heard_rows)

    def test_alerts_keep_one_read_state(self):
        rows = [dict(id=str(i),url='https://example.org',text=f'Cần mua cá Congo size {i} khu vực quận {i} giao tận nơi') for i in (1,2)]
        path = self.a/'listener.sqlite'
        listener(path,dict(action='save',kind='any',words='congo'),lambda:[])
        self.scan(self.a,rows)
        first = self.ring(self.a)
        self.assertEqual(first['unread'],2)
        read = first['alerts'][0]
        listener(path,dict(action='read',id=read['id']),lambda:[])
        self.run_sync(self.a)
        self.run_sync(self.b)
        for root in (self.hub,self.b):
            there = self.ring(root)
            self.assertEqual((there['unread'],len(there['alerts'])),(1,2))
            self.assertEqual([x['text'] for x in there['alerts'] if x['seen']],[read['text']])
        listener(self.b/'listener.sqlite',dict(action='read_all',upto=99),lambda:[])
        self.run_sync(self.b)
        self.run_sync(self.a)
        for root in (self.hub,self.a):
            self.assertEqual(self.ring(root)['unread'],0)
        # A post read on one Mac before the other found it stays quiet there.
        self.scan(self.a,rows+[dict(rows[0],id='3',text='Cần mua cá Congo trưởng thành ở Thủ Đức, ai có nhắn em nhé')])
        self.assertEqual(self.ring(self.a)['unread'],1)
        listener(path,dict(action='read_all',upto=99),lambda:[])
        self.run_sync(self.a)
        self.assertEqual(self.ring(self.hub)['unread'],0)
        rule = listener(path,{},lambda:[])['rules'][0]['id']
        listener(path,dict(action='delete',id=rule),lambda:[])
        self.run_sync(self.a)
        self.run_sync(self.b)
        self.assertEqual((self.ring(self.b)['rules'],self.ring(self.b)['alerts']),([],[]))
        self.run_sync(self.a)
        self.assertEqual((sync.status(self.a)['sent'],sync.status(self.a)['received']),(0,0))

    def test_wants_deals_names_videos_and_products(self):
        def wants(root,**body):
            return seek(root/'seek.sqlite',body,lambda:[])
        def videos(root,**body):
            return video(root/'video.sqlite',body or dict(action='list'))
        def shop(root,**body):
            return fanpage.Fanpage(root/'fanpage.sqlite').handle(body or dict(action='list'))
        item = dict(action='product',name='Congo',price=80000,stock=True)
        start = wants(self.a)['wants'][0]
        wants(self.a,action='save',words='cá dĩa',days=5,zone='')
        wants(self.a,action='delete',id=start['id'])
        wants(self.a,action='mark',post='9',state='asked')
        with leads.connect(self.a/'leads.sqlite') as db:
            db.execute("INSERT INTO deals VALUES ('d','sent',1)")
        with leads.connect(self.b/'leads.sqlite') as db:
            db.execute("INSERT INTO deals VALUES ('d','new',1)")
        sync.shared.native.save_names(self.a,{'hoi':'Hội cá'})
        made = videos(self.a,action='save',name='Clip',data=DATA)['id']
        shop(self.a,**item)
        shop(self.a,action='shop',ship='30k',address='Q12')
        for root in (self.a,self.b,self.a):
            self.run_sync(root)
        for root in (self.hub,self.b):
            self.assertEqual([w['words'] for w in wants(root)['wants']],['cá dĩa'])
            with leads.connect(root/'leads.sqlite') as db:
                self.assertEqual(db.execute('SELECT id,state FROM deals').fetchall(),[('d','sent')])
            self.assertEqual(sync.shared.native.group_names(root),{'hoi':'Hội cá'})
            self.assertEqual([p['name'] for p in videos(root)['projects']],['Clip'])
            view = shop(root)
            self.assertEqual((view['products'][0]['price'],view['ship'],view['address'],view['connected']),(80000,'30k','Q12',False))
        videos(self.a,action='remove',id=made)
        shop(self.a,**dict(item,id=1,price=90000))
        there = shop(self.b)['products'][0]['id']
        shop(self.b,action='remove_product',id=there)
        self.run_sync(self.a)
        self.run_sync(self.b)
        self.assertEqual(videos(self.b)['projects'],[])
        conflict, = sync.status(self.b)['conflicts']
        self.assertIsNone(conflict['local'])
        sync.resolve(self.b,conflict['key'],'remote',conflict['token'])
        self.assertEqual(shop(self.b)['products'][0]['price'],90000)
        shop(self.a,action='remove_product',id=1)
        self.run_sync(self.a)
        self.run_sync(self.b)
        self.assertEqual(shop(self.b)['products'],[])
        self.assertFalse(sync.status(self.b)['conflicts'])

    def test_page_token_and_messages_stay_on_their_mac(self):
        page = fanpage.Fanpage(self.a/'fanpage.sqlite')
        with page.db() as db:
            page.put(db,token='secret-token',page='7',mode='auto')
            db.execute("INSERT INTO items(page,id,person,text,state) VALUES ('7','m','p','private-text','ready')")
        self.run_sync(self.a)
        self.assertNotIn(b'secret-token',(self.hub/'fanpage.sqlite').read_bytes())
        self.assertNotIn(b'private-text',(self.hub/'fanpage.sqlite').read_bytes())

    def test_remote_command_and_offline_retry(self):
        self.cash(self.a,**self.item)
        service=sync.Service(self.a)
        with patch.object(sync,'ssh_request',side_effect=ValueError('offline')):
            self.assertEqual(service.handle(dict(action='run'))['error'],'offline')
        self.assertEqual(len(self.cash(self.a)),1)
        shutil.copytree(sync.ROOT/'aquaintel', self.hub.parent/'aquaintel',ignore=shutil.ignore_patterns('__pycache__'))
        (self.hub.parent/'.venv').symlink_to(sync.ROOT/'.venv')
        real_run=subprocess.run
        def local_ssh(cmd,**kw):
            self.assertIn('-oStrictHostKeyChecking=yes',cmd)
            self.assertEqual(cmd[-2],self.opts['host'])
            return real_run(['/bin/sh','-c',cmd[-1]],**kw)
        with patch.object(sync.subprocess,'run',side_effect=local_ssh):
            result=service.handle(dict(action='run'))
            self.assertFalse(result['error'],result)
        self.assertEqual(len(self.cash(self.hub)),1)

    def test_lost_reply_then_retry_and_wrong_hub(self):
        self.cash(self.a,**self.item)
        def lost(req):
            reply=self.send(req)
            if not req.get('probe'):
                raise OSError('lost')
            return reply
        with self.assertRaises(OSError):
            sync.replicate(self.a,lost)
        self.run_sync(self.a)
        self.assertEqual(len(self.cash(self.hub)),1)
        self.assertFalse(sync.status(self.a)['conflicts'])
        with self.assertRaises(ValueError):
            sync.replicate(self.a,lambda req:dict(version=1,hub='different'))
        with self.assertRaises(ValueError):
            sync.configure(self.a,dict(self.opts,host='-oProxyCommand=bad'))

    def test_missing_or_recreated_database_is_not_a_mass_deletion(self):
        self.run_sync(self.a)
        (self.a/'classification.sqlite').unlink()
        with self.assertRaisesRegex(ValueError,'Thiếu'):
            self.run_sync(self.a)
        ClassificationStore(self.a/'classification.sqlite').connect().close()
        with self.assertRaisesRegex(ValueError,'thay thế'):
            self.run_sync(self.a)

    def test_change_during_transfer_and_remote_resolution(self):
        self.cash(self.hub,**self.item)
        self.run_sync(self.a)
        self.cash(self.hub,**dict(self.item,action='update',id=1,revision=1,note='hub'))
        def edit(req):
            if not req.get('probe'):
                self.cash(self.a,**dict(self.item,action='update',id=1,revision=1,note='local'))
            return self.send(req)
        sync.replicate(self.a,edit)
        conflict,=sync.status(self.a)['conflicts']
        self.assertEqual(self.cash(self.a)[0]['note'],'local')
        sync.resolve(self.a,conflict['key'],'remote',conflict['token'])
        self.run_sync(self.a)
        self.assertEqual(self.cash(self.a)[0]['note'],'hub')
        self.assertFalse(sync.status(self.a)['conflicts'])

    def test_wrong_role_and_timer(self):
        service=sync.Service(self.a)
        with patch.object(sync,'ssh_request',side_effect=lambda cfg,r:self.send(r)) as request:
            service.handle({'action':'auto'})
            request.assert_not_called()
            with patch.object(sync.time,'time',return_value=10**10):
                service.handle({'action':'auto'})
                self.assertEqual(request.call_count,2)
                service.handle({'action':'auto'})
                self.assertEqual(request.call_count,2)
        sync.configure(self.hub,dict(role='off'))
        with self.assertRaisesRegex(ValueError,'trung tâm'):
            self.run_sync(self.a)

    def test_http_sync_service(self):
        import threading
        from urllib.request import Request, urlopen
        with ui.ThreadingHTTPServer((ui.HOST,0),ui.Handler) as server:
            server.job=None
            server.secret='test'
            server.sync_service=sync.Service(self.a)
            base=f'http://{ui.HOST}:{server.server_port}'
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                with patch.object(sync,'ssh_request',side_effect=lambda cfg,r:self.send(r)):
                    req=Request(base+'/db-sync',b'{"action":"run"}',
                                {'Content-Type':'application/json','Origin':base})
                    with urlopen(req,timeout=5) as resp:
                        self.assertEqual(json.load(resp)['hub'],sync.status(self.hub)['device'])
            finally:
                server.shutdown()
