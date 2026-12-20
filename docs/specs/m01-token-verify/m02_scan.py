import csv
from pathlib import Path
from tokenizers import Tokenizer
MAIN={"qwen":"tokenizers/qwen.json","deepseek":"tokenizers/deepseek_v3.json","llama":"tokenizers/llama3.json"}
tk={k:Tokenizer.from_file(str(Path(p).resolve())) for k,p in MAIN.items()}
def toks(w):
    out={}
    for n,t in tk.items():
        e=t.encode(w,add_special_tokens=False); out[n]=len(e.ids)
    return out
def is_single(w): return all(v==1 for v in toks(w).values())

PAIRS={
"声明/控制":[("function","fn"),("method","fn"),("return","ret"),("continue","cont"),("break","brk"),
            ("implementation","impl"),("interface","trait"),("structure","struct"),("mutable","mut"),
            ("constant","const"),("namespace","ns"),("import","use"),("public","pub"),("private","priv"),
            ("otherwise","else"),("enumerate","enum"),("yield_value","yield"),("assert_equal","assert")],
"类型":[("string","str"),("boolean","bool"),("character","char"),("integer","int"),("unsigned","uint"),
       ("number","num"),("object","obj"),("nullable","opt"),("optional","opt"),("result_value","res"),
       ("nothing","none"),("empty","unit"),("automatic","auto"),("myself","self")],
"容器与操作":[("length","len"),("capacity","cap"),("append","push"),("insert","ins"),("remove","del"),
             ("delete","del"),("contains","has"),("includes","has"),("exists","has"),("counter","count"),
             ("index","idx"),("position","pos"),("previous","prev"),("next_item","nxt"),("iterator","iter"),
             ("enumerate_items","each"),("filter","filt"),("reduce","fold"),("aggregate","fold"),
             ("transform","map"),("project","map"),("flatten","flat"),("distinct","uniq"),("unique","uniq"),
             ("first_item","first"),("last_item","last"),("minimum","min"),("maximum","max"),
             ("concatenate","join"),("substring","cut"),("substring_of","slice"),("to_string","into"),
             ("from_string","parse"),("try_parse","parse"),("format_with","fmt"),("dictionary","dict"),
             ("collection","list"),("window_size","win"),("group_by","group"),("sorted","sort")],
"IO/网络":[("input","in"),("output","out"),("receive","recv"),("send_data","send"),("request","req"),
          ("response","resp"),("message","msg"),("network","net"),("file_system","fs"),("operating_system","os"),
          ("binary","bin"),("encode_with","enc"),("decode_with","dec"),("packet","pkg"),("frame","frame")],
"异步/并发":[("asynchronous","async"),("thread","task"),("concurrent","sync"),("when_all","all"),
            ("when_any","any"),("sleep_for","sleep"),("interval_tick","tick"),("cancel_job","cancel"),
            ("acquire_lock","lock"),("release_lock","unlock"),("atomic_value","atomic"),("dispose","end"),
            ("shutdown","stop"),("wait_for","wait"),("worker_job","job"),("worker_pool","pool")],
"错误/流程":[("exception","err"),("failure","err"),("unwrap_or","else"),("fallback_value","default"),
            ("guard_clause","guard"),("permission","perm"),("limit_value","limit"),("budget_cost","budget")],
"端侧/工程":[("firmware_image","rom"),("hardware","hw"),("software","sw"),("template","tpl"),
            ("schema_def","schema"),("device_node","node"),("host_app","host"),("edge_node","edge"),
            ("confidence","conf"),("threshold","gate"),("allow_rule","allow"),("deny_rule","deny"),
            ("audit_log","log"),("property_test","prop"),("example_case","case"),("fuzz_run","fuzz")],
"单位/数值":[("kibibytes","kb"),("mebibytes","mb"),("gibibytes","gb"),("millisecond","ms"),
            ("second","sec"),("minute","min"),("hour","hr"),("timestamp","ts"),("duration","dur"),
            ("u32_value","word"),("u8_value","byte"),("f64_value","double"),("f32_value","single")],
}
rows=[]
for grp,ps in PAIRS.items():
    for long,alt in ps:
        tl,ta=toks(long),toks(alt)
        lmin,amax=min(tl.values()),max(ta.values())
        save=lmin-(1 if amax==1 else amax)
        if is_single(alt) and lmin>=2: verdict="收录"
        elif is_single(alt): verdict="无收益(原词已1token)"
        else: verdict="替代词不合格"
        rows.append({"组":grp,"长原词":long,"原token":f"{tl['qwen']}/{tl['deepseek']}/{tl['llama']}",
                     "规范名":alt,"规范token":f"{ta['qwen']}/{ta['deepseek']}/{ta['llama']}",
                     "净省":save,"判定":verdict})
out=Path(__file__).parent
with open(out/"M02_pairs.csv","w",newline="",encoding="utf-8-sig") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
good=[r for r in rows if r["判定"]=="收录"]
print(f"配对总数={len(rows)} 收录={len(good)} 无收益={sum(1 for r in rows if '无收益' in r['判定'])} 不合格={sum(1 for r in rows if '不合格' in r['判定'])}")
for grp in PAIRS:
    sub=[r for r in good if r["组"]==grp]
    if not sub: continue
    print(f"\n[{grp}]")
    for r in sorted(sub,key=lambda z:-z["净省"]):
        print(f"  {r['长原词']:16s} {r['原token']:>9s} -> {r['规范名']:8s} 省{r['净省']}")
print("\n[无收益样本(原词本就1token,不收录)]")
print("  ",", ".join(r["长原词"] for r in rows if "无收益" in r["判定"])[:600])
print("\n[替代词不合格]","、".join(r["长原词"]+"->"+r["规范名"] for r in rows if "不合格" in r["判定"]))