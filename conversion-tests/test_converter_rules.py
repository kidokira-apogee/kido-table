import importlib.util
from pathlib import Path
import unittest
import openpyxl
from openpyxl.styles import Font

SCRIPT = Path(__file__).parent / "20261213-standalone" / "convert_excel.py"
spec = importlib.util.spec_from_file_location("converter", SCRIPT)
converter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(converter)

class ConverterRuleTests(unittest.TestCase):
    # Regression coverage for the 2026-12-16 affiliation and turn-display rules.
    def test_a3_fallback_title_and_course_direction(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A1"] = "2026年12月13日 中京 4回中京4日目 17頭 [11:10発走]"
        ws["A2"] = "【４Ｒ】"
        ws["A3"] = "２歳・未勝利(馬齢)(混)[指定] 芝2000m (A)"
        race = converter.parse_race(ws)
        self.assertEqual(race["name"], "２歳・未勝利")
        self.assertEqual(race["classLabel"], "(混)[指定]")
        self.assertEqual(race["weightType"], "馬齢")
        self.assertEqual(race["direction"], "左")
        self.assertEqual(race["distanceM"], 2000)

    def test_a2_special_name_takes_precedence(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A1"] = "2026年12月13日 中山 5回中山4日目 16頭 [15:20発走]"
        ws["A2"] = "【１１Ｒ】 第19回カペラＳ"
        ws["A3"] = "３歳以上・オープン・Ｇ３(別定)(国際)(指定) ダート1200m"
        race = converter.parse_race(ws)
        self.assertEqual(race["name"], "第19回カペラＳ")
        self.assertEqual(race["classLabel"], "(国際)(指定)")
        self.assertEqual(race["weightType"], "別定")
        self.assertEqual(race["direction"], "右")

    def test_all_jra_venue_directions_are_mapped(self):
        expected = {"札幌":"右", "函館":"右", "福島":"右", "新潟":"左", "東京":"左", "中山":"右", "中京":"左", "京都":"右", "阪神":"右", "小倉":"右"}
        self.assertEqual(converter.DIRECTIONS, expected)
        self.assertEqual(set(converter.VENUES), set(expected))

    def test_actual_frame_number_validation(self):
        self.assertTrue(converter.valid_frame(1))
        self.assertTrue(converter.valid_frame(8))
        self.assertFalse(converter.valid_frame(None))
        self.assertFalse(converter.valid_frame(0))
        self.assertFalse(converter.valid_frame(9))
        self.assertFalse(converter.valid_frame(1.5))

    def test_empty_recent_run_is_omitted(self):
        self.assertFalse(converter.run_exists({"dateRaw": None, "courseRaw": None, "raceName": None, "jockey": None, "finish": None}))
        self.assertTrue(converter.run_exists({"dateRaw": "2026.12.01"}))

    def test_hidden_stats_are_not_preserved_in_raw_cells(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A32"] = 3
        ws["B32"] = 1
        ws["BD32"] = "hidden"
        ws["BC32"] = "allowed"
        cells = converter.sparse_row(ws, 32)["cells"]
        self.assertNotIn("BD", cells)
        self.assertIn("BC", cells)

    def test_comment_signature_removal_preserves_body_whitespace(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A131"] = 1
        ws["B131"] = "馬名"
        ws["B132"] = "本文末尾の空白  （藤井記者）"
        groups = converter.comments(ws)
        self.assertEqual(groups[1]["current"], "本文末尾の空白  ")
        self.assertEqual(groups[1]["audit"][0]["removedSignature"], "藤井記者")

    def test_comment_header_matches_horse_name_and_ichioshi_prefix(self):
        self.assertTrue(converter.comment_header_matches("サンヴィクトワール【武井亮厩舎】", "サンヴィクトワール"))
        self.assertTrue(converter.comment_header_matches("【イチ押し】サンヴィクトワール【武井亮厩舎】", "サンヴィクトワール"))
        self.assertFalse(converter.comment_header_matches("【イチ押し】別の馬【武井亮厩舎】", "サンヴィクトワール"))

    def test_jockey_and_trainer_affiliation_are_separate_fields(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["F5"] = "美浦"
        fields, valid = converter.affiliation_fields(ws, 5)
        self.assertTrue(valid)
        self.assertEqual(fields["jockeyAffiliation"], "美浦")
        self.assertEqual(fields["trainerAffiliation"], "美浦")

    def test_affiliation_color_mismatch_is_invalid(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["F5"] = "美浦"
        ws["F5"].font = Font(color="FF0000FF")
        fields, valid = converter.affiliation_fields(ws, 5)
        self.assertFalse(valid)
        self.assertEqual(fields["jockeyAffiliation"], "美浦")
        self.assertEqual(fields["trainerAffiliation"], "美浦")

    def test_turn_record_is_selected_by_race_direction(self):
        turns = [
            {"label": "右回", "record": [1, 2, 3, 4]},
            {"label": "左回", "record": [5, 6, 7, 8]},
        ]
        self.assertEqual(converter.select_turn_record(turns, "右"), turns[0])
        self.assertEqual(converter.select_turn_record(turns, "左"), turns[1])
        self.assertIsNone(converter.select_turn_record(turns, None))

    def test_data_block_keeps_both_turn_records(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A32"] = 1
        ws["B32"] = 1
        ws["AE34"] = "右回"
        ws["AF34"], ws["AG34"], ws["AH34"], ws["AI34"] = 1, 2, 3, 4
        ws["AE35"] = "左回"
        ws["AF35"], ws["AG35"], ws["AH35"], ws["AI35"] = 5, 6, 7, 8
        _, tabs, _, _ = converter.data_block(ws, 1)
        self.assertEqual(len(tabs["conditions"]["turn"]), 2)
        self.assertEqual(converter.select_turn_record(tabs["conditions"]["turn"], "右")["record"], [1, 2, 3, 4])
        self.assertEqual(converter.select_turn_record(tabs["conditions"]["turn"], "左")["record"], [5, 6, 7, 8])

if __name__ == "__main__":
    unittest.main()
