#!/usr/bin/env python3
"""M01 词表交集工具 v2
主分档：Qwen 系 / DeepSeek-V3 系 / Llama-3 系 三套（用户定的三套）。
参考列：DeepSeek-Coder 系 100k 词表（实测为独立第四套，仅标记风险，不改分档）。
分档原则：三套均单 token => 采用；两套 => 推荐；其余 => 待定。符号类不参与分档。
"""
import csv
from pathlib import Path
from tokenizers import Tokenizer

MAIN = {"qwen": "tok/qwen.json", "deepseek": "tok/deepseek_v3.json", "llama": "tok/llama3.json"}
REF  = {"ds_coder": "tok/deepseek_coder_v2.json"}

CAND = {
 "关键字-声明": ["fn","ret","let","mut","const","type","struct","enum","impl","trait","use","pub","as","static","global","local","inline","unsafe","prim","doc"],
 "关键字-控制": ["if","elif","else","for","while","loop","in","of","match","with","break","cont","yield","defer","try","catch","throw","do"],
 "关键字-异步": ["async","await","task","job","spawn","join","wait","sleep","tick","timer","stop","done","cancel","sync","shared","atomic","guard","lock","chan","send","recv","all","any","race","select","timeout","retry","interval","pool"],
 "内存原语":   ["arena","pool","own","borrow","move","drop","box","pin","cell","ref","slice","span","buf","bytes","raw","cap","alloc","free","size","len","heap","stack","ring"],
 "容器与类型": ["vec","list","map","set","dict","opt","res","ok","err","pair","tuple","queue","grid","bool","int","uint","num","true","false","byte","bit","str","text","char"],
 "数值类型":   ["u8","u16","u32","u64","i8","i16","i32","i64","f32","f64","f16","usize","isize","word","kib","mib","gib"],
 "迭代操作":   ["each","iter","filt","fold","scan","take","skip","chunk","win","zip","chain","rev","sort","find","any_of","all_of","count","sum","min","max","uniq","flat","group","step","next"],
 "串与格式":   ["fmt","print","line","out","trim","pad","split","join","upper","lower","up","low","rep","contains","starts","ends","cut","to_str","from_str","num_str","slice_str"],
 "IO与网络":   ["read","write","open","close","path","file","dir","copy","flush","seek","exists","json","hex","base64","enc","dec","net","http","req","resp","url","fs","os"],
 "时间":       ["time","now","dur","ms","sec","utc","stamp","elapsed","date","clock","ts"],
 "测试":       ["test","assert","expect","bench","mock","proptest","cover"],
 "命名空间":   ["core","vec","str","buf","iter","res","task","time","fmt","test","io","mem","net","os","fs","math","rand","log","db","sync","edge"],
 "端侧受限档": ["tpl","slot","intent","conf","gate","allow","deny","host","edge","device","firmware","proto","schema","fallback","default","limit","budget","quota","perm","audit"],
 "通用名":     ["name","id","key","val","item","index","pos","prev","nxt","first","last","head","tail","push","pop","ins","del","add","sub","ext","clear","new","get","put","at","from","into","init","deinit","self","this"],
 "符号-不计档": ["->","=>","::",".","#","$","!","?","@","|>","<-",":=","!!","&&","||","<>","<<",">>","~~"],
}

def probe(tk, w):
    enc = tk.encode(w, add_special_tokens=False)
    lossy = tk.decode(enc.ids) != w
    return len(enc.ids), "|".join(enc.tokens), ("有损" if lossy else "")

def main():
    m = {k: Tokenizer.from_file(str(Path(__file__).parent / p)) for k, p in MAIN.items()}
    r = {k: Tokenizer.from_file(str(Path(__file__).parent / p)) for k, p in REF.items()}
    mnames, rnames = list(MAIN), list(REF)

    seen, rows = set(), []
    for cat, words in CAND.items():
        symbol = cat.endswith("不计档")
        for w in words:
            if w in seen:
                continue
            seen.add(w)
            row = {"类别": cat, "候选": w}
            singles = 0
            for n in mnames:
                tk = m[n]
                nb, p, note = probe(tk, w)
                nl, _, _ = probe(tk, " " + w)
                row[f"{n}_裸token数"] = nb
                row[f"{n}_带空格token数"] = nl
                row[f"{n}_切分"] = p[:70]
                row[f"{n}_备注"] = note
                if nb == 1 and not note:
                    singles += 1
            for n in rnames:
                nb, p, note = probe(r[n], w)
                row[f"{n}_裸token数(参考)"] = nb
                row[f"{n}_切分(参考)"] = p[:70]
            row["三套单token数"] = singles
            row["第四套风险"] = ("风险" if symbol is False and singles == 3 and
                                 any(row[f"{n}_裸token数(参考)"] != 1 for n in rnames) else "")
            row["分档"] = ("不计档" if symbol else {3: "采用", 2: "推荐"}.get(singles, "待定"))
            rows.append(row)

    out = Path(__file__).parent
    with open(out / "M01_matrix.csv", "w", newline="", encoding="utf-8-sig") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader(); wr.writerows(rows)

    graded = [x for x in rows if x["分档"] != "不计档"]
    tiers = {t: [x for x in graded if x["分档"] == t] for t in ["采用", "推荐", "待定"]}
    risky = [x for x in graded if x["第四套风险"] == "风险"]

    lines = ["# M01 词表交集验证结果", "",
        f"- 参与分档候选：{len(graded)}（另有 {len(rows)-len(graded)} 个符号类不计档）",
        f"- 采用（三套均单 token）：**{len(tiers['采用'])}**",
        f"- 推荐（两套单 token）：**{len(tiers['推荐'])}**",
        f"- 待定（≤一套单 token）：**{len(tiers['待定'])}**",
        f"- 三套通过但第四套（DeepSeek-Coder 100k）不通过的**风险词：{len(risky)}**", "",
        "## 采用（三套均单 token）", ""]
    bycat = {}
    for x in tiers["采用"]:
        bycat.setdefault(x["类别"], []).append(x["候选"])
    for c, ws in bycat.items():
        lines.append(f"**{c}**：{', '.join(sorted(set(ws)))}")
        lines.append("")
    lines += ["## 推荐（两套单 token，可用但需标注）", "",
              ", ".join(sorted(x["候选"] for x in tiers["推荐"])) or "（无）", "",
              "## 待定（在至少一套词表中被切碎）", ""]
    for x in sorted(tiers["待定"], key=lambda z: (z["类别"], z["候选"])):
        det = "  ".join(n + "=" + str(x[n + "_裸token数"]) + "[" + x[n + "_切分"][:26] + "]" for n in mnames)
        lines.append("- `" + x["候选"] + "` 单token数=" + str(x["三套单token数"]) + " | " + det)
    lines += ["", "## 风险词（三套通过，第四套 DeepSeek-Coder 不通过）", ""]
    for x in sorted(risky, key=lambda z: z["类别"]):
        lines.append("- `" + x["候选"] + "`（" + x["类别"] + "） 第四套=" + str(x["ds_coder_裸token数(参考)"]) + " [" + x["ds_coder_切分(参考)"][:30] + "]")
    (out / "M01_报告.md").write_text("\n".join(lines) + "\n\n---\n\n内容由 AI 生成\n", encoding="utf-8")

    print(f"分档候选={len(graded)}  采用={len(tiers['采用'])}  推荐={len(tiers['推荐'])}  待定={len(tiers['待定'])}  风险={len(risky)}")
    print("\n=== 待定清单 ===")
    for x in sorted(tiers["待定"], key=lambda z: (z["类别"], z["候选"])):
        print(f"  [{x['类别']}] {x['候选']} -> 单token数{x['三套单token数']}")
    print("\n=== 风险词 ===")
    for x in sorted(risky, key=lambda z: z["类别"]):
        print("  [" + x["类别"] + "] " + x["候选"] + " ds_coder=" + str(x["ds_coder_裸token数(参考)"]))

if __name__ == "__main__":
    main()
