from pathlib import Path
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'portrait-shoot-planner/scripts'))
from intake import inspect_brief
import prepare

class Brief(unittest.TestCase):
    def setUp(self):
        self.brief={"model":"两位朋友","place":"海滨公园南门","date":"2027-04-11","period":"下午"}
    def test_first_use(self):
        self.assertEqual(inspect_brief({})["missing"], ["model","place","date","period"])
    def test_only_missing(self):
        for key in self.brief:
            with self.subTest(key=key):
                self.assertEqual(inspect_brief(dict(self.brief,**{key:"待定"}))["missing"],[key])
    def test_unknowns_and_dates(self):
        self.assertEqual(inspect_brief(dict(self.brief,date="2027-02-29",period="下午 25:00",place="公园"))["missing"],["place","date","period"])
        self.assertEqual(inspect_brief(dict(self.brief,conflicts=["日期与星期不一致"]))["missing"],["conflicts"])
    def test_photos_and_style_are_optional(self):
        for timing in ("下午", "15:30–17:00", "日落前"):
            self.assertEqual(inspect_brief(dict(self.brief,period=timing))["status"],"FIELDS_PRESENT")

class Packing(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'examples/prep.json').read_text(encoding='utf8'))
        self.private=self.data["private"]
    def test_camera(self):
        page=prepare.render(self.data,'photographer')
        for x in ("演示机身","标准定焦","存储卡","主电池","备用电池","回放","镜头布","来风与站位","待核实"):
            self.assertIn(x,page)
            self.assertNotIn(x, prepare.render(self.data,'model'))
    def test_phone(self):
        self.private["gear"]={"mode":"phone"}
        page = prepare.render(self.data,"photographer")
        self.assertIn("拍摄手机",page)
        self.assertNotIn("主电池",page)
        self.assertNotIn("演示机身",page)
    def test_wind(self):
        self.private["wind"]=[dict(status="forecast",window="模拟示例",adjust="换侧",speed="示例 2 m/s",gust="未提供",checked="演示",source="模拟来源",**{"from":"模拟东风"})]
        self.assertIn("模拟东风",prepare.render(self.data,"photographer"))
        self.assertNotIn("模拟东风",prepare.render(self.data,"model"))
        del self.private["wind"][0]["source"]
        with self.assertRaises(ValueError):
            prepare.render(self.data,"photographer")
    def test_legacy(self):
        del self.private["wind"],self.private["gear"]
        self.assertIn("确认拍摄设备",prepare.render(self.data,"photographer"))

if __name__=='__main__':
    unittest.main(verbosity=2)
