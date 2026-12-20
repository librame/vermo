"""M03 vmin 往返测试 —— 先立契约，再写实现。

不可违背的契约（来自已批准的设计规则）:
  C1  compress/expand 是纯函数，逐行处理，不依赖上下文顺序
  C2  任意输入都必须字节级还原: expand(compress(src)) == src
  C3  不存在「不可逆且未登记」的变换 —— sidecar 必须足以重建
  C4  压缩只应删排版与已判定可丢弃的注释，不得改动任何代码字符
  C5  自定义清除关键字必须登记，未登记即拒绝
"""
import json
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vmin


SAMPLE_PLAIN = "\n".join([
    "fn add a b",
    "    ret a plus b",
    "",
    "fn main",
    "    let xs = [1, 2, 3]",
    "    for x in xs",
    "        print x",
    "    ",
])

SAMPLE_COMMENTS = "\n".join([
    "// Copyright (c) 2026Someone",
    "// SPDX-License-Identifier: Apache-2.0",
    "//",
    "//==============================================",
    "fn load path",
    "    // 读取配置文件并解析",
    "    let cfg = parse(path)",
    "    // let old = read(path);",
    "    // print dbg(cfg)",
    "    ret cfg",
])

SAMPLE_TABS_TRAILING = "fn f\n\tlet a = 1   \n\tret a\n"
SAMPLE_CRLF = "fn f\r\n\tlet a = 1\r\n\tret a\r\n"
SAMPLE_NOEOFNL = "fn f\n    ret 1"
SAMPLE_UNICODE = "fn 说明 x\n    // 中文注释，带全角标点。\n    ret x\n"
SAMPLE_ONLY_BLANK = "\n\n\n"
SAMPLE_EMPTY = ""


class TestRoundTrip(unittest.TestCase):
    """C2 + C3: 任何输入都必须字节级还原。"""

    @staticmethod
    def cases():
        return [
            ("empty", SAMPLE_EMPTY),
            ("plain", SAMPLE_PLAIN),
            ("comments", SAMPLE_COMMENTS),
            ("tabs_trailing", SAMPLE_TABS_TRAILING),
            ("crlf", SAMPLE_CRLF),
            ("no_eof_newline", SAMPLE_NOEOFNL),
            ("unicode", SAMPLE_UNICODE),
            ("only_blank", SAMPLE_ONLY_BLANK),
            ("single_line", "ret 1"),
            ("deep_indent", "fn f\n        \n            ret 1"),
        ]

    def test_roundtrip_strict(self):
        for name, src in self.cases():
            for mode in ("lean", "strict"):
                comp, sidecar = vmin.compress(src, mode)
                back = vmin.expand(comp, sidecar)
                self.assertEqual(src, back, f"还原失败: {name} / {mode}")

    def test_roundtrip_random(self):
        """随机文本也要能还原 —— 覆盖手工样例漏掉的组合。"""
        rnd = random.Random(20261220)
        atoms = [
            "", "   ", "\t", "fn f", "    ret 1", "// note", "//! doc",
            "//=====", "// let dead = 1;", "let x = [1, 2]", "}", "中文\t尾",
            "/*", "*/", "  //", "a", "    ", "print x   ",
        ]
        for i in range(400):
            src = "\n".join(rnd.choice(atoms) for _ in range(rnd.randint(0, 25)))
            mode = rnd.choice(["lean", "strict"])
            comp, sidecar = vmin.compress(src, mode)
            self.assertEqual(src, vmin.expand(comp, sidecar), f"随机用例 {i} 失败")

    def test_deterministic(self):
        """C1: 纯函数，重复调用结果一致。"""
        a = vmin.compress(SAMPLE_COMMENTS, "strict")
        b = vmin.compress(SAMPLE_COMMENTS, "strict")
        self.assertEqual(a[0], b[0])
        self.assertEqual(json.dumps(a[1], sort_keys=True, ensure_ascii=False),
                         json.dumps(b[1], sort_keys=True, ensure_ascii=False))


class TestCompressionEffect(unittest.TestCase):
    """C4: 删的只能是排版与可丢弃注释。"""

    def test_indent_removed(self):
        comp, _ = vmin.compress(SAMPLE_PLAIN, "lean")
        for ln in comp.split("\n"):
            self.assertEqual(ln, ln.lstrip(), "压缩版不应保留行首缩进")

    def test_code_chars_preserved(self):
        """去掉缩进与空行后，每行内容必须与原始行的 strip 结果一致。"""
        comp, _ = vmin.compress(SAMPLE_PLAIN, "lean")
        want = [ln.strip() for ln in SAMPLE_PLAIN.split("\n") if ln.strip()]
        self.assertEqual(want, [ln for ln in comp.split("\n") if ln])

    def test_blank_dropped_and_recoverable(self):
        comp, sidecar = vmin.compress(SAMPLE_PLAIN, "lean")
        self.assertNotIn("\n\n", comp)
        self.assertTrue(any(d.get("k") == 0 for d in sidecar["rows"]))

    def test_strict_drops_decor_and_deadcode(self):
        lean, _ = vmin.compress(SAMPLE_COMMENTS, "lean")
        strict, sidecar = vmin.compress(SAMPLE_COMMENTS, "strict")
        self.assertLess(len(strict), len(lean))
        self.assertNotIn("=====", strict)
        self.assertNotIn("let old =", strict)
        # 但说明性注释必须留在压缩版里（C4：注释是廉价的意图信号）
        self.assertIn("读取配置文件并解析", strict)

    def test_lean_keeps_all_comments(self):
        lean, _ = vmin.compress(SAMPLE_COMMENTS, "lean")
        self.assertIn("let old =", lean)

    def test_strict_smaller_than_source(self):
        comp, _ = vmin.compress(SAMPLE_COMMENTS, "strict")
        self.assertLess(len(comp.encode()), len(SAMPLE_COMMENTS.encode()))


class TestCustomClear(unittest.TestCase):
    """C5: 自定义清除必须登记，且仍可还原。"""

    def test_declared_clear_roundtrip(self):
        src = "#!vclear ;\nfn f\n    ret 1;\n"
        comp, sidecar = vmin.compress(src, "strict")
        self.assertIn("ret 1", comp)
        self.assertNotIn(";", comp.split("ret 1")[1][:6])
        self.assertTrue(sidecar.get("cuts"), "清除动作必须登记")
        self.assertEqual(src, vmin.expand(comp, sidecar))

    def test_undeclared_semicolon_untouched(self):
        src = "fn f\n    ret 1;\n"
        comp, sidecar = vmin.compress(src, "strict")
        self.assertIn("ret 1;", comp)
        self.assertEqual([], sidecar.get("cuts", []))


class TestSidecarShape(unittest.TestCase):
    def test_json_serialisable_and_versioned(self):
        _, sidecar = vmin.compress(SAMPLE_PLAIN, "strict")
        blob = json.dumps(sidecar, ensure_ascii=False)
        self.assertEqual(sidecar["v"], vmin.SIDE_VERSION)
        self.assertEqual(len(sidecar["rows"]), len(SAMPLE_PLAIN.split("\n")))
        self.assertIn("rows", json.loads(blob))

    def test_row_count_matches_source_lines(self):
        """行数一致是逐行还原成立的前提。"""
        for src in (SAMPLE_PLAIN, SAMPLE_COMMENTS, SAMPLE_CRLF, SAMPLE_ONLY_BLANK):
            _, sidecar = vmin.compress(src, "strict")
            self.assertEqual(len(sidecar["rows"]), len(src.split("\n")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
