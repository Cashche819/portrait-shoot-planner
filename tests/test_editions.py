"""Two audiences, physical scouting and far-to-near sorting regression tests."""
import unittest
from datetime import date, timedelta
from pathlib import Path
from test_boards import complete, compile_plan
from editions import client, skeleton, visit_gaps, OBS
from elements import queries, SCALES

def sample():
    d=complete()
    d['brief']['date']=(date.today()+timedelta(days=2)).isoformat()
    d['stage']='scout'
    d['share']=dict(title='树下散步',meeting='广场东门',direction='走到树下时回头看我',route='从树下走到台阶',
                    outfit='浅色上衣配长裤',styling='按平时习惯化妆',bring='一双平底鞋',warmup='我先做一遍',
                    backup='下雨就改期',confirm='请确认集合时间')
    for s in d['sections']:
        for i,r in enumerate(s['rows']):
            r['composition']=['三角形','留白','引导线','对称','层次','中心'][i%6]
            for j,t in enumerate(r['refs']):
                t.update(framing='全景' if j==0 else SCALES[[0,2,3,4][(i*2+j-1)%4]],feet_visible=True,human_detail=True,
                         posture=['坐姿','行走','倚撑','蹲跪','旋转'][(i+j)%5])
    return d

def visited():
    d=sample()
    v=skeleton(d)
    v.update(date=date.today().isoformat(),time='15:00',meeting=d['share']['meeting'],changes='改走小路')
    for rec in v['stations'].values():
        rec.update({k:'测试记录'+k for k in OBS})
        rec.update(basis='field_notes',elements={name:'保留，现场能拍' for name in rec['elements']})
    d.update(stage='final',visit=v)
    return d

class Editions(unittest.TestCase):
    def test_five_per_point(self):
        d=sample()
        self.assertEqual(tuple(next(queries(d))['scales']),SCALES)
        p=compile_plan(d)
        self.assertEqual(p['pages'][1]['type'],'board')
        self.assertEqual(p['summary']['target'],150)
        self.assertTrue(p['summary']['book']['ready'])
        for _,name,i in p['pages'][0]['entries']:
            self.assertIn(name,p['pages'][i-1]['label'])
        for s in range(3):
            for element in ['墙','台阶']:
                seq=[t['framing'] for a in p['pages'] if a.get('station_index')==s and a['element']==element for t in a['photos'][:-1]]
                self.assertEqual(seq,sorted(seq,key=SCALES.index))
                self.assertEqual(set(seq),set(SCALES))
    def test_one_point_missing(self):
        d=visited()
        for r in d['sections'][0]['rows']:
            for t in r['refs']:
                if r['element']=='墙' and t['framing']=='特写':t['framing']='近景'
        with self.assertRaisesRegex(ValueError,'墙 缺特写'):compile_plan(d)
        d.update(stage='scout',draft=True)
        d['front'][0]='草案'
        d['sections'][0].update(gap='缺特写',retry=['换词无果'])
        p=compile_plan(d)
        self.assertFalse(p['summary']['book']['ready'])
        self.assertIn('特写',p['summary']['stations'][0]['points'][0]['missing'])
        self.assertIn('补特写',str([a for a in p['pages'] if a.get('kind')=='visit']))
    def test_human_only(self):
        d=sample()
        d['sections'][0]['rows'][1]['refs'][2]['human_detail']=False
        with self.assertRaisesRegex(ValueError,'人物动作细节'):compile_plan(d)
    def test_real_visit(self):
        d=sample()
        d.update(stage='final')
        with self.assertRaisesRegex(ValueError,'实勘'):compile_plan(d)
        d=visited()
        self.assertFalse(visit_gaps(d))
        self.assertIn('改走小路',str(compile_plan(d)['pages']))
        self.assertEqual(skeleton(d),d['visit'])
        for key in ('evidence','light','wind','transfer','revision','position','basis'):
            d=visited()
            d['visit']['stations']['0'][key]='待核实'
            with self.assertRaisesRegex(ValueError,'实勘'):compile_plan(d)
        d=visited()
        d['visit']['stations']['0']['elements']['墙']='排除，封闭'
        with self.assertRaisesRegex(ValueError,'实勘'):compile_plan(d)
    def test_no_leaks(self):
        d=sample()
        d['brief']['model']='私人分析'
        d['share'].update(notes=['内部备注'],private='秘密',links=['私有链接'])
        p=client(d,Path('.'),False)
        self.assertEqual(len(p['pages']),3)
        for text in ['私人分析','内部备注','秘密','私有链接','定焦','测试广场']:
            self.assertNotIn(text,str(p))
        for patch in (dict(rights='reference_only',share_ok=True),dict(share_ok=False)):
            d['share']['photos']=[dict(d['extra'][0],**patch)]
            with self.assertRaisesRegex(ValueError,'分享许可'):client(d,Path('.'),False)
        d['share'].update(photos=[dict(d['extra'][0],share_ok=True,origin='秘密')]*5,demo='示范')
        p=client(d,Path('.'),False,readback=True)
        self.assertEqual(len(p['pages']),4)
        self.assertNotIn('秘密',str(p))
        d['share']['title']='模特身高'
        with self.assertRaisesRegex(ValueError,'私人'):client(d,Path('.'),False)
    def test_meeting_conflict(self):
        d=visited()
        d['share']['meeting']='西门'
        with self.assertRaisesRegex(ValueError,'集合点'):client(d,Path('.'),False)
