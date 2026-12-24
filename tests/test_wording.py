"""Copy review uses the same slides that will be delivered."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from test_workflow import fixture, compile_plan
from test_directing import example
from wording import review
from workflow import run
from functools import partial
from plan import build


class Wording(unittest.TestCase):
    def test_cross_page(self):
        data = fixture(2)
        data['before'][0]['items'] *= 5
        for section in data['sections']:
            section['rows'][0]['name'] = '沿墙走'
        data['sections'][0]['rows'][1]['name'] = '沿墙走。'
        pages = compile_plan(data)['pages']
        prompts = review(pages, data)
        positions = [i for i, p in enumerate(pages, 1) if p['type']=='pose']
        self.assertEqual([p['page'] for p in prompts], [positions[1]])

    def test_speakers_and_sources(self):
        data, rows = example()
        data['sites']['0']['sites'][0]['caption'] = '台阶俯拍机位'
        rows[0].update(name='让影子说话', note='约 3 米，竖幅连拍，1/500 秒。')
        rows[0]['refs'][0]['caption'] = '从侧面俯拍'
        rows[0]['refs'][1]['caption'] = '放松一点。'
        data['before'][0]['notes']=['氛围感拉满']
        pages = compile_plan(data)['pages']
        saved = deepcopy(pages)
        prompts = review(pages, data)
        self.assertEqual([p['field'] for p in prompts], ['标题','图1口令','图2口令'])
        self.assertEqual(pages, saved)

    def test_audit(self):
        data = fixture()
        data.update(mode='proposal',loc=[],recommend='第一组',before=[
            dict(kind='style',title=t,links=['来源'],photos=data['extra'],tip='逆光时按脸曝光')
            for t in ('沿街走动','树下侧坐')])
        data['brief']['style']='待定'
        data['before'][0]['tip']='本页展示两种姿势'
        result=io.StringIO()
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(result):
            path=Path(folder)/'proposal.json'
            path.write_text(json.dumps(data))
            with patch('workflow.build', side_effect=partial(build,check_files=False)):
                run(path,None)
        audit=json.loads(result.getvalue())
        self.assertEqual(len(audit['title_index']),audit['slides'])
        self.assertEqual([x['page'] for x in audit['copy_review']],[2])
