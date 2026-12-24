import unittest
from pathlib import Path
from test_workflow import fixture, compile_plan
from intake import start
from plan import build

def scenario(n=1):
    d=fixture(n)
    d['brief']['music_player']='常用播放器'
    for s in d['sections']:
        s['music']=dict(mood='放松',weather='微风',style='街拍',title='示例歌',artist='示例歌手',
                        reason='鼓点适合迈步。',cue='走到路灯旁，回头看我。',backup='风大时暂停。',source='公开歌单名')
    return d

class Music(unittest.TestCase):
    def test_preference(self):
        b=fixture()['brief']
        profile=dict(music_player='常用播放器')
        self.assertEqual(start(b,profile)['music_player'],'常用播放器')
        self.assertNotIn('music_player',start(dict(b,music_player=False),profile))
        d=fixture()
        d['profile']=profile
        with self.assertRaisesRegex(ValueError,'music_player'):compile_plan(d)
        build(d,Path('.'),False,readback=True)
        d['brief']['music_player']=False
        self.assertFalse(any(p.get('kind')=='music' or 'music_line' in p for p in compile_plan(d)['pages']))

    def test_missing(self):
        for key in ('mood','weather','style','title','artist','reason','cue','backup'):
            d=scenario()
            del d['sections'][0]['music'][key]
            with self.assertRaisesRegex(ValueError,'选曲'):compile_plan(d)

    def test_pagination(self):
        d=scenario(5)
        d['sections'][1]['music']=dict(quiet='风大',cue='看我手势。')
        pages=compile_plan(d)['pages']
        self.assertEqual([len(p['items']) for p in pages if p.get('kind')=='music'],[4,1])
        for _,name,num in pages[1]['entries']:
            site=pages[num-1]
            self.assertEqual(site['title'],name)
            if name=='1':
                self.assertIn('不放音乐',site['music_line'])
            else:
                self.assertIn('示例歌手',site['music_line'])
                self.assertIn('公开歌单名',site['notes'][0])
    def test_private_source(self):
        d=scenario()
        d['sections'][0]['music']['source']='sessionid=bad'
        with self.assertRaisesRegex(ValueError,'公开名称'):compile_plan(d)


class Library(unittest.TestCase):
    def setUp(self):
        from tempfile import TemporaryDirectory
        self.folder=TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name)
        self.source=dict(platform='汽水音乐',owner='测试',section='创建的歌单',directory_complete=True,
                         playlists={'1':dict(name='同名',total=2,rows={'1':['示例歌','示例歌手','03:00'],'2':['示例歌','翻唱','04:03']}),
                                    '2':dict(name='同名',total=1,rows={'1':['示例歌','示例歌手','03:00']})})

    def test_compare(self):
        from music_library import sync,load
        one=sync(self.root,'测试',self.source)
        self.assertEqual((one['lists'],one['tracks'],one['versions']),(2,3,2))
        two=sync(self.root,'测试',self.source)
        self.assertNotEqual(one['id'],two['id'])
        self.assertEqual(two['status'],'UNCHANGED')
        self.source['playlists']['1']['rows']['2'][1]='另一位'
        with self.assertRaisesRegex(ValueError,'减少'):sync(self.root,'测试',self.source)
        new=sync(self.root,'测试',self.source,confirm=True)
        self.assertEqual((new['added'],new['removed']),(1,1))
        self.assertTrue((self.root/'history'/(two['id']+'.md')).is_file())
        del self.source['playlists']['1']['rows']['2']
        with self.assertRaisesRegex(ValueError,'序号'):sync(self.root,'测试',self.source,confirm=True)
        self.assertEqual(load(self.root/'library.md')['check']['id'],new['id'])
        fallback=sync(self.root,'测试',reason='暂无法访问')
        self.assertEqual(fallback['verified_at'],new['verified_at'])
        self.assertEqual(fallback['status'],'CACHED')

    def test_enforce_library(self):
        from music_library import sync
        d=scenario()
        d['profile']=dict(music_library=str(self.root),music_owner='测试')
        result=sync(self.root,'测试',self.source)
        with self.assertRaisesRegex(ValueError,'music_check'):compile_plan(d)
        d['brief']['music_check']=result['id']
        m=d['sections'][0]['music']
        m.update(place='湖边',scene='步道',model='初次拍摄',alternate=dict(title='示例歌',artist='翻唱'),backup='换翻唱《示例歌》')
        page=next(p for p in compile_plan(d)['pages'] if p['type']=='site')
        self.assertIn('同名',page['notes'][0])
        for key in ['place','model','scene']:
            original=m.pop(key)
            with self.assertRaisesRegex(ValueError,key):compile_plan(d)
            m[key]=original
        m['artist']='错版'
        with self.assertRaisesRegex(ValueError,'不在资料库'):compile_plan(d)
        m['artist']='示例歌手'
        d['brief']['music_check']=sync(self.root,'测试',reason='页面未完整加载')['id']
        self.assertNotIn('沿用上次歌单',next(p for p in compile_plan(d)['pages'] if p.get('kind')=='music')['title'])

    def test_cached_pages_readback(self):
        from music_library import sync
        sync(self.root,'测试',self.source)
        d=scenario(5)
        d['profile']=dict(music_library=str(self.root),music_owner='测试')
        d['brief']['music_check']=sync(self.root,'测试',reason='网络不可用')['id']
        for s in d['sections']:
            s['music'].update(place='湖边',scene='步道',model='初次拍摄')
        expected=build(d,Path('.'),False,readback=True)['pages']
        actual=compile_plan(d)['pages']
        pairs=[(a,b) for a,b in zip(expected,actual) if a.get('kind')=='music']
        self.assertEqual(len(pairs),2)
        for a,b in pairs:
            self.assertEqual(b['title'],a['title'])

    def test_md_and_interval(self):
        from datetime import datetime,timedelta
        from music_library import sync,status,load
        self.source['playlists']['1']['rows']['2'][0]='待核 #示例…'
        self.source['playlists']['1']['rows']['1'][0]='示例歌 | （现场版）'
        profile=dict(music_library=str(self.root),music_owner='测试',music_player='汽水音乐')
        self.assertTrue(status(profile)['due'])
        result=sync(self.root,'测试',self.source)
        self.assertEqual([f.name for f in self.root.iterdir()],['library.md'])
        path=self.root/'library.md'
        self.assertEqual(load(path)['playlists'][0]['tracks'][0][0],'示例歌 | （现场版）')
        self.assertIn('待核\t待核 #示例…',path.read_text())
        at=datetime.fromisoformat(result['checked_at'])
        self.assertFalse(status(profile,at+timedelta(days=14,hours=23,minutes=59))['due'])
        self.assertTrue(status(profile,at+timedelta(days=15))['due'])
        self.assertTrue(status(profile,at+timedelta(days=60))['due'])
        b=fixture()['brief']
        self.assertEqual(start(b,profile)['music_sync']['id'],result['id'])
        self.assertNotIn('music_sync',start(dict(b,music_player=False),profile))
        self.assertNotIn('music_sync',start({},profile))
        path.write_text(path.read_text().replace('    可选','忽略',1))
        with self.assertRaisesRegex(ValueError,'曲目数'):status(profile)

    def test_verify_reuses_local_for_15_days(self):
        from music_library import sync,save,load
        from datetime import datetime,timezone,timedelta
        d=scenario()
        d['profile']=dict(music_library=str(self.root),music_owner='测试')
        d['brief']['music_check']=sync(self.root,'测试',self.source)['id']
        d['sections'][0]['music'].update(place='湖边',scene='步道',model='初次拍摄')
        path=self.root/'library.md'
        data=load(path)
        for days in (2,14,15):
            data['check']['checked_at']=(datetime.now(timezone.utc)-timedelta(days=days)).isoformat()
            save(path,data)
            if days<15:
                compile_plan(d)
            else:
                with self.assertRaisesRegex(ValueError,'15 天'):compile_plan(d)
        fallback=sync(self.root,'测试',reason='网络不可用')
        d['brief']['music_check']=fallback['id']
        plan=compile_plan(d)
        self.assertTrue(any('沿用' in w for w in plan['summary']['warnings']))
        self.assertFalse(any('沿用' in page['title'] for page in plan['pages']))

class BundledLibrary(unittest.TestCase):
    def test_clean_install(self):
        from plan import config
        from music_library import music_profile,status
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        import music_library as m
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        assets=Path(tmp.name)/'assets'
        assets.mkdir()
        (assets/'gaoyuan.md').write_bytes((m.ASSETS/'gaoyuan.md').read_bytes())
        isolated=patch.object(m,'ASSETS',assets)
        isolated.start()
        self.addCleanup(isolated.stop)
        profile=config()
        b=fixture()['brief']
        self.assertEqual(start(b,profile)['music_sync']['source'],'bundled')
        self.assertNotIn('music_sync',start(dict(b,music_player=False),profile))
        self.assertNotIn('music_sync',start(dict(b,music_player='其他播放器'),profile))
        self.assertNotIn('music_sync',start(b,dict(profile,music_library=None)))
        self.assertEqual(music_profile(dict(music_owner='其他'), '汽水音乐'),dict(music_owner='其他'))
        self.assertEqual(status(music_profile(profile,'汽水音乐'))['id'],start(b,profile)['music_sync']['id'])

    def test_local_overlay_and_fallback(self):
        import music_library as m
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from datetime import datetime,timedelta
        with TemporaryDirectory() as td, patch.object(m,'ASSETS',Path(td)):
            root=Path(td)/'music'
            profile=dict(music_owner='高源',music_library=str(root))
            bundled=Path(td)/'gaoyuan.md'
            original=Path(m.__file__).resolve().parents[1]/'assets'/'gaoyuan.md'
            bundled.write_bytes(original.read_bytes())
            self.assertEqual(m.status(profile)['source'],'bundled')
            fallback=m.sync(root,'高源',reason='测试离线')
            self.assertEqual(m.status(profile)['id'],fallback['id'])
            self.assertEqual(m.status(profile)['source'],'local')
            self.assertEqual(bundled.read_bytes(),original.read_bytes())
            local=m.load(root/'library.md')
            self.assertEqual(local['playlists'],m.load(original)['playlists'])
            local['verified_at']=(datetime.fromisoformat(local['verified_at'])-timedelta(days=1)).isoformat()
            m.save(root/'library.md',local)
            self.assertEqual(m.status(profile)['source'],'bundled')
            self.assertTrue((root/'library.md').is_file())
