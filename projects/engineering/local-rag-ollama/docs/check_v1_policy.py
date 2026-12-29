"""核对虚构制度与验收预期是否一致，文案结构改变时要求重新评审。"""
from pathlib import Path
import re
import unittest


class PolicySource(unittest.TestCase):
    def test_sample_matrix(self):
        source = Path(__file__).resolve().parents[1] / "sample_docs/差旅报销制度.md"
        text = source.read_text(encoding="utf-8")
        rows = re.findall(
            r"^- (一线城市（[^）]+）|其他城市)：普通员工每晚不超过 *(\d+) *元，部门负责人不超过 *(\d+) *元。",
            text, re.MULTILINE)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][0], "其他城市")
        names = rows[0][0].removeprefix("一线城市（").removesuffix("）").split("、")
        self.assertEqual(set(names), {"北京", "上海", "广州", "深圳"})
        for city in ["北京", "上海", "广州", "深圳", "南京"]:
            row = rows[0] if city in names else rows[1]
            for i, role in enumerate(["普通员工", "部门负责人"], start=1):
                with self.subTest(city=city, role=role):
                    expected = (350, 500) if city == "南京" else (500, 700)
                    self.assertEqual(int(row[i]), expected[i-1])


if __name__ == "__main__":
    unittest.main()
