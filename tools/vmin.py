"""vmin — vermo 源码 minimizer（M03）

职责边界（依 M02 实测结论确定）:
  * 只做两件事: 去排版、丢弃可丢弃注释。
  * 不做关键字缩写 —— 140 组配对实测 74 组净收益为 0，常用英文词本就是单 token。
  * 铁律: 不存在「不可逆且未登记」的变换。压缩版 + sidecar 必须能字节级还原。

用法:
    python3 vmin.py compress a.vmo [--mode lean|strict] [--out a.min.vmo]
    python3 vmin.py expand  a.min.vmo a.vmo.sidecar.json
    python3 vmin.py stats   a.vmo

模型侧输入 = compress 的产物；人侧视图 = expand 的产物（对应 M26）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SIDE_VERSION = 1

DEFAULT_MODE = "strict"
MODES = ("lean", "strict")

# 自定义清除指令前缀。保留前缀，普通标识符与注释不得以它开头。
CLEAR_PREFIX = "#!vclear"

# 装饰性分隔线: 注释体去空白后只剩单一重复符号
DECOR_CHARS = set("-=*_~#")
# 许可证头关键词（仅在文件起始注释块内生效）
LICENSE_WORDS = ("copyright", "license", "licence", "spdx", "warranty",
                 "all rights reserved", "mit license", "apache")
# 语句起始关键字，用于判断"这行注释其实是死代码"
CODE_HEAD = re.compile(
    r"^(let|const|fn|ret|return|if|elif|else|for|while|loop|match|use|import|"
    r"pub|type|struct|enum|impl|trait|print|assert|mut|async|await)\b")
# 调用形态: foo(...) 结尾
CALL_TAIL = re.compile(r"[\w)\]]\s*\([^()]*\)\s*[;]?\s*$")


def _split_comment(line: str) -> tuple[str, str] | None:
    """返回 (marker, body)。line 为纯注释行时才返回。"""
    s = line.strip()
    for m in ("//!", "///", "//", "--", "#", "/*", "*/"):
        if s.startswith(m):
            return m, s[len(m):].strip()
    return None


def _is_decor(body: str) -> bool:
    """分隔线，如 ====、-----、#####"""
    c = re.sub(r"\s", "", body)
    if len(c) < 3:
        return False
    return len(set(c)) == 1 and set(c) <= DECOR_CHARS


def _looks_like_dead_code(body: str) -> bool:
    """整行注释的内容其实是一段被注释掉的代码。"""
    if not body:
        return False
    if body[-1] in ";}{)":
        return True
    if CODE_HEAD.match(body):
        return True
    if CALL_TAIL.search(body):
        return True
    return False


def _parse_clear_directive(line: str) -> tuple[bool, str] | None:
    """解析 #!vclear <chars> / #!vclear off。返回 (enabled, chars)；非指令返回 None。"""
    s = line.strip()
    if not s.startswith(CLEAR_PREFIX):
        return None
    arg = s[len(CLEAR_PREFIX):].strip()
    if arg.lower() in ("off", "none", ""):
        return (False, "")
    return (True, arg)


def compress(src: str, mode: str = DEFAULT_MODE) -> tuple[str, dict]:
    """压缩源码，返回 (压缩文本, sidecar)。纯函数，逐行处理。"""
    if mode not in MODES:
        raise ValueError(f"未知 mode: {mode}，可选 {MODES}")

    lines = src.split("\n")
    rows: list[dict] = []
    cuts: list[dict] = []
    out: list[str] = []

    clear_enabled, clear_chars = False, set()
    # 文件起始的连续注释区，用于识别许可证头
    head_zone = True
    head_idx = 0

    for idx, line in enumerate(lines):
        # 1) 预处理指令: 只影响后续行，自身不进入压缩版，但整行存档以便还原
        directive = _parse_clear_directive(line)
        if directive is not None:
            clear_enabled, chars = directive
            clear_chars = set(chars) if clear_enabled else set()
            bad = clear_chars & set(" \t\r\n")
            if bad:
                raise ValueError(f"{CLEAR_PREFIX} 不得清除空白字符: {sorted(bad)}")
            rows.append({"k": 0, "d": line})
            continue

        # 2) 拆分: 行首缩进 / 内容 / 行尾空白（\r 归入行尾空白，故 CRLF 天然可逆）
        body = line.lstrip(" \t")
        indent = line[:len(line) - len(body)]
        stripped = body.rstrip(" \t\v\f\r")
        trailing = body[len(stripped):]

        # 全空白行（含空行）: 从压缩版省略，原文整行存档
        if stripped == "":
            rows.append({"k": 0, "d": line})
            continue

        cm = _split_comment(line)

        # 头部注释区判定
        in_head_block = head_zone and cm is not None
        if cm is None:
            head_zone = False

        drop = False
        if mode == "strict" and cm is not None:
            marker, cbody = cm
            if _is_decor(cbody):
                drop = True
            elif in_head_block and head_idx < 12 and any(w in cbody.lower() for w in LICENSE_WORDS):
                drop = True
            elif marker not in ("//!", "///") and _looks_like_dead_code(cbody):
                drop = True

        if drop:
            rows.append({"k": 0, "d": line})
        else:
            # 3) 自定义字符清除: 逐字符删除并登记插入位置（登记是还原的唯一依据）
            text = stripped
            if clear_chars:
                rebuilt = []
                for ch in text:
                    if ch in clear_chars:
                        cuts.append({"r": len(rows), "p": len(rebuilt), "x": ch})
                    else:
                        rebuilt.append(ch)
                text = "".join(rebuilt)
            rows.append({"k": 1, "i": indent, "s": text, "t": trailing})
            out.append(text)

        if in_head_block:
            head_idx += 1

    sidecar = {"v": SIDE_VERSION, "mode": mode, "rows": rows, "cuts": cuts}
    return "\n".join(out), sidecar


def expand(comp: str, sidecar: dict) -> str:
    """由压缩文本与 sidecar 重建原文件，必须字节级相等。"""
    if sidecar.get("v") != SIDE_VERSION:
        raise ValueError(f"sidecar 版本不符: {sidecar.get('v')} != {SIDE_VERSION}")
    if sidecar.get("mode") not in MODES:
        raise ValueError(f"sidecar mode 非法: {sidecar.get('mode')}")

    rows = sidecar["rows"]
    # 按行分组插入点，行内逆序插回，保证已记录的偏移不被破坏
    by_row: dict[int, list[dict]] = {}
    for c in sidecar.get("cuts", []):
        by_row.setdefault(c["r"], []).append(c)

    parts: list[str] = []
    for idx, row in enumerate(rows):
        if row["k"] == 0:
            parts.append(row["d"])
            continue
        text = row["s"]
        for c in sorted(by_row.get(idx, []), key=lambda z: z["p"], reverse=True):
            p = max(0, min(len(text), c["p"]))
            text = text[:p] + c["x"] + text[p:]
        parts.append(row["i"] + text + row["t"])

    if len(parts) != len(rows):
        raise ValueError("行数不匹配，sidecar 与压缩文本不对应")
    return "\n".join(parts)


def stats(src: str, mode: str = DEFAULT_MODE) -> dict:
    comp, sidecar = compress(src, mode)
    raw_b, min_b = len(src.encode()), len(comp.encode())
    return {
        "mode": mode,
        "src_bytes": raw_b,
        "min_bytes": min_b,
        "saved_bytes": raw_b - min_b,
        "saved_pct": round(100.0 * (raw_b - min_b) / raw_b, 1) if raw_b else 0.0,
        "src_lines": len(src.split("\n")),
        "min_lines": len(comp.split("\n")) if comp else 0,
        "dropped_lines": sum(1 for r in sidecar["rows"] if r["k"] == 0),
        "clears": len(sidecar["cuts"]),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="vermo 源码 minimizer（可逆）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("compress", help="生成模型侧压缩源码")
    p1.add_argument("file")
    p1.add_argument("--mode", choices=MODES, default=DEFAULT_MODE)
    p1.add_argument("--out", help="压缩文本输出路径，默认 <file>.min.vmo")
    p1.add_argument("--sidecar", help="sidecar 输出路径，默认 <file>.sidecar.json")

    p2 = sub.add_parser("expand", help="还原为人侧源码")
    p2.add_argument("min")
    p2.add_argument("sidecar")
    p2.add_argument("--out", required=True)

    p3 = sub.add_parser("stats", help="压缩效果统计")
    p3.add_argument("file")
    p3.add_argument("--mode", choices=MODES, default=DEFAULT_MODE)

    a = ap.parse_args(argv)

    if a.cmd == "compress":
        src = Path(a.file).read_text(encoding="utf-8")
        comp, sidecar = compress(src, a.mode)
        oout = Path(a.out) if a.out else Path(a.file).with_suffix(".min.vmo")
        oside = Path(a.sidecar) if a.sidecar else Path(a.file + ".sidecar.json")
        oout.write_text(comp, encoding="utf-8")
        oside.write_text(json.dumps(sidecar, ensure_ascii=False, indent=1), encoding="utf-8")
        if expand(comp, sidecar) != src:
            print("错误: 往返校验失败，拒绝输出", file=sys.stderr)
            return 2
        st = stats(src, a.mode)
        print(f"压缩 {oout}  sidecar {oside}")
        print(f"字节 {st['src_bytes']} -> {st['min_bytes']}  省 {st['saved_pct']}%  "
              f"行 {st['src_lines']} -> {st['min_lines']}  丢弃 {st['dropped_lines']}")
        return 0

    if a.cmd == "expand":
        comp = Path(a.min).read_text(encoding="utf-8")
        sidecar = json.loads(Path(a.sidecar).read_text(encoding="utf-8"))
        Path(a.out).write_text(expand(comp, sidecar), encoding="utf-8")
        print(f"还原 -> {a.out}")
        return 0

    if a.cmd == "stats":
        src = Path(a.file).read_text(encoding="utf-8")
        print(json.dumps(stats(src, a.mode), ensure_ascii=False, indent=1))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
