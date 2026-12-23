from pathlib import Path
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'portrait-shoot-planner/scripts'))
import prepare

class Preparation(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT/'examples/prep.json').read_text(encoding="utf8"))

    def test_isolation(self):
        self.data['private']['observations'][0]['evidence'] = 'PRIVATE_MARK'
        self.data['share']['extra'] = 'HIDDEN_MARK'
        model = prepare.render(self.data,'model')
        self.assertNotIn('PRIVATE_MARK',model)
        self.assertNotIn('HIDDEN_MARK',model)
        self.assertNotIn('PRIVATE_MARK',prepare.insert({'preparation':self.data}))
        self.assertIn('PRIVATE_MARK',prepare.render(self.data,'photographer'))
        self.assertEqual(prepare.render({'share':self.data['share']},'model'),model)

    def test_escaped_text(self):
        self.data['share']['title']='<script>oops()</script>'
        page = prepare.render(self.data,'model')
        self.assertIn('&lt;script&gt;',page)
        self.assertNotIn('<script>oops()',page)

    def test_outdoor(self):
        self.data['private']['scenes'][0]['space']='inside'
        with self.assertRaises(ValueError):
            prepare.render(self.data,'photographer')

    def test_status(self):
        self.data['share']['styling']['outfit']['status']='unknown'
        with self.assertRaises(ValueError):
            prepare.render(self.data,'model')

    def test_legacy(self):
        self.assertEqual(prepare.insert({}),'')
        self.assertIn('服装与鞋',prepare.insert({'preparation':self.data}))

if __name__=='__main__':
    unittest.main(verbosity=2)
