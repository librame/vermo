import csv
from pathlib import Path
from tokenizers import Tokenizer
MAIN={"qwen":"tokenizers/qwen.json","deepseek":"tokenizers/deepseek_v3.json","llama":"tokenizers/llama3.json"}
tk={k:Tokenizer.from_file(str(Path(p).resolve())) for k,p in MAIN.items()}
def n_single(w):
    c=0
    for n,t in tk.items():
        e=t.encode(w,add_special_tokens=False)
        if len(e.ids)==1 and t.decode(e.ids)==w: c+=1
    return c
def tier(w): return {3:"采用",2:"推荐"}.get(n_single(w),"待定")

# 1) 命名空间 21 词全量核验
NS=["core","vec","str","buf","iter","res","task","time","fmt","test","io","mem","net","os","fs","math","rand","log","db","sync","edge"]
ns_res=[(w,tier(w)) for w in NS]
print("=== 命名空间 21 词档位 ===")
print("采用:",", ".join(w for w,t in ns_res if t=="采用"))
print("推荐:",", ".join(w for w,t in ns_res if t=="推荐") or "（无）")
print("待定:",", ".join(w for w,t in ns_res if t=="待定") or "（无）")

# 2) 待定项的替代形态实测
ALTS={
 "位宽类型(替 u8/u16/u32/u64)":["byte","sbyte","ubyte","word","hword","dword","qword","int8","int16","int32","int64","uint32","float32","float64","double","single","real","nibble"],
 "存储单位(替 kib/mib/gib)":["kb","mb","gb","kilo","mega","giga","kbyte","mbyte","kilobyte","megabyte"],
 "编码(替 base64)":["b64","codec","binary","digest","hash","crypto","encode","decode","packet","frame"],
 "字符串转换(替 to_str/from_str)":["into","from","parse","cast","show","emit","input","output","read_str","string"],
 "谓词(替 any_of/all_of)":["every","some","exists","check","verify","match_any","contains","includes"],
 "生命周期(替 deinit)":["end","exit","term","kill","shutdown","dispose","finish","teardown"],
 "测试(替 proptest)":["fuzz","prop","spec","example","case"],
 "端侧(替 firmware)":["rom","image","board","chip","mcu","target","node","agent","runner"],
 "计数/指针(替 nxt/usize)":["next","prev","after","before","addr","ptr","idx","slot_id","rank"],
}
print("\n=== 待定项替代形态 ===")
lines=["","## 待定项的替代形态（实测档位）",""]
for grp,ws in ALTS.items():
    ok=[];mid=[];no=[]
    for w in ws:
        t=tier(w); (ok if t=="采用" else mid if t=="推荐" else no).append(w)
    print(f"[{grp}] 采用={ok}  推荐={mid}  待定={no}")
    lines.append(f"**{grp}**")
    lines.append(f"- 可用（三套单 token）：{', '.join(ok) if ok else '（无）'}")
    lines.append(f"- 需标注（两套）：{', '.join(mid) if mid else '（无）'}")
    lines.append(f"- 仍被切（放弃）：{', '.join(no) if no else '（无）'}")
    lines.append("")
p=Path("M01_报告.md"); s=p.read_text(encoding="utf-8")
s=s.replace("\n---\n\n内容由 AI 生成\n","").rstrip()
nadopt=[w for w,t in ns_res if t=="采用"]
s+="\n\n## 命名空间 21 词全量核验（跨类别去重后补测）\n\n"
s+=f"- 采用（{len(nadopt)}/21）：{', '.join(nadopt)}\n"
bad=[w for w,t in ns_res if t!="采用"]
s+=f"- 非采用：{', '.join(bad) if bad else '（无，21 词全部可用）'}\n"
s+="\n"+"\n".join(lines)
p.write_text(s+"\n---\n\n内容由 AI 生成\n",encoding="utf-8")
print("\n报告已更新")