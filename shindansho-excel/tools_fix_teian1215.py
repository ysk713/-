"""2026-12-15 提案一覧で「直す」となったものを直す（何度かけても同じになる）。
    python3 shindansho-excel/tools_fix_teian1215.py [xlsx]
番号は提案一覧（claude.ai のスプレッドシート）の番号。
"""
import sys
from pathlib import Path
import openpyxl
from openpyxl.styles import Font
from openpyxl.styles.numbers import NumberFormat

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
G = wb["入力ガイド"]
done = []


def rep(cell, old, new, sheet=ws, count=None, tag=""):
    """cell の中の old を new に置きかえる（すでに new なら何もしない）"""
    v = sheet[cell].value
    if v is None or new in v:
        return
    if old not in v:
        raise SystemExit(f"{sheet.title}!{cell} に見つからない：{old[:60]}")
    if count is not None:
        assert v.count(old) == count, (cell, v.count(old), old[:60])
    sheet[cell] = v.replace(old, new)
    done.append(f"{tag} {sheet.title}!{cell}")


# ---- 15：下のチェック結果の番号を「チェック1〜6」にして、上の見出しの番号（①発行日〜⑦）と分ける ----
for r, n in zip(range(36, 42), "①②③④⑤⑥"):
    v = ws[f"A{r}"].value
    if v.startswith(n + " "):
        ws[f"A{r}"] = f"チェック{'①②③④⑤⑥'.index(n) + 1}　" + v[2:]
        done.append(f"15 A{r}")
rep("A43", "⑥署名は別途", "チェック6の署名は別途", tag="15")
rep("A43", "上記①〜⑤をご確認ください", "上のチェック1〜5の赤い行をご確認ください", tag="15")
rep("A1", "下の「⑦チェック結果」と赤い欄を直してください", "下の「⑦ チェック結果」の赤い行と、赤い欄を直してください", tag="15")
for c, pairs in {
    "B7": [],
    "B9": [("空欄にすると①②で知らせます", "空欄にするとチェック1・2で知らせます"), ("米国式で入れると①で知らせます", "米国式で入れるとチェック1で知らせます")],
    "B12": [("④で知らせ", "チェック4で知らせ")],
    "B13": [("自動チェック（①〜⑤）", "自動チェック（チェック1〜5）"), ("④⑤は問題のある薬の行", "チェック4・5は問題のある薬の行"), ("④で「含有量」", "チェック4で「含有量」")],
    "B14": [("⑤で知らせ", "チェック5で知らせ")],
    "B16": [("自動チェック（①〜⑤）", "自動チェック（チェック1〜5）")],
}.items():
    for o, n in pairs:
        rep(c, o, n, sheet=G, tag="15")
P = wb["包装単位"]
rep("A2", "倍数か④で確かめます", "倍数かチェック4で確かめます", sheet=P, tag="15")

# ---- 16：「公館の代表者」「医務官氏名」の見出しを、ほかの見出しと同じ黒い太字に ----
for a, text in (("A14", "公館の代表者\n（共済公信の表紙に入ります）"), ("A15", "医務官氏名\n（診断書・指示書には印刷しません）")):
    c = ws[a]
    if c.font.color is not None and c.font.color.rgb == "FF8C8C8C":
        c.font = Font(name=ws["A5"].font.name, size=10, bold=True)
        c.value = text
        from copy import copy as _cp
        al = _cp(c.alignment); al.wrap_text = True; al.vertical = "center"; c.alignment = al
        done.append(f"16 {a}")
for a, src in (("D15", "D5"), ("G15", "G5")):   # 「姓」「名」の見出しも、ほかの行と同じ見た目に
    if ws[a]._style != ws[src]._style:
        ws[a]._style = ws[src]._style
        done.append(f"16 {a}")
for a, note in (("J14", "大使・総領事・臨時代理大使などの職名と氏名（空欄可）"), ("J15", "委任状に使います（空欄可）")):
    if ws[a].value != note:
        ws[a] = note
        ws[a].font = Font(name=ws["J14"].font.name, size=9, color="FF8C8C8C")
        done.append(f"16 {a}")

# ---- 17：「例：…」の灰色（12/16 追記：このファイルのパレットでは [Color15] は青だった。tools_fix_reibun1216.py で [Color7] に直した）----
for cf in ws.conditional_formatting:
    for r in cf.rules:
        if r.dxf is not None and r.dxf.numFmt is not None and "[Color16]" in (r.dxf.numFmt.formatCode or ""):
            r.dxf.numFmt = NumberFormat(numFmtId=r.dxf.numFmt.numFmtId, formatCode=r.dxf.numFmt.formatCode.replace("[Color16]", "[Color15]"))
            done.append("17 " + str(cf.sqref))


# ======== ここから式の直し ========
import re


def split_top(s, sep="&"):
    """式の文字列を、かっこと "…" の外にある sep で分ける"""
    parts, depth, inq, cur, i = [], 0, False, "", 0
    while i < len(s):
        ch = s[i]
        if inq:
            cur += ch
            if ch == '"':
                if i + 1 < len(s) and s[i + 1] == '"':
                    cur += '"'; i += 1
                else:
                    inq = False
        elif ch == '"':
            inq = True; cur += ch
        elif ch == "(":
            depth += 1; cur += ch
        elif ch == ")":
            depth -= 1; cur += ch
        elif ch == sep and depth == 0:
            parts.append(cur); cur = ""
        else:
            cur += ch
        i += 1
    parts.append(cur)
    return parts


def setf(cell, f, tag, sheet=None):
    sh = sheet or ws
    if sh[cell].value != f:
        sh[cell] = f
        done.append(f"{tag} {sh.title}!{cell}")


HELP = ["EF", "EG", "EH", "EI", "EJ", "EK", "EL", "EM", "EN", "EO", "EP", "EQ", "ER", "ES", "ET", "EU", "EV", "EW", "EX", "EY"]
for col in HELP:
    ws.column_dimensions[col].hidden = True
    ws.column_dimensions[col].width = 13

SI = wb["指示書"]
for r in range(24, 34):
    k = r - 23
    B = f"入力値!B{r}"
    # --- EF：曜日で飲む薬の行か（AC の「曜日で飲む薬は…」と同じ条件）---
    pre = f'=IF(入力値!B{r}="","",'
    ac = ws[f"AC{r}"].value
    if ac == f"{pre}EW{r}&EX{r}&EY{r})":   # すでに3つに分けてある
        ac = pre + "&".join(ws[f"{c_}{r}"].value[len(pre):-1] for c_ in ("EW", "EX", "EY")) + ")"
    assert ac.startswith(pre) and ac.endswith(")")
    ps = split_top(ac[len(pre):-1])
    youbi = [x for x in ps if "曜日で飲む薬は" in x]
    assert len(youbi) == 1
    cond = split_top(youbi[0][3:-1], ",")[0]
    setf(f"EF{r}", "=" + cond, "2")
    # --- EG：印刷用の用法（「3×」「1x1」「2回/日」「BID」などを「1日3回」の書き方に直す）---
    t = f'TRIM(AL{r}&"")'
    K = f'UPPER(SUBSTITUTE(SUBSTITUTE(ASC({t}),"×","X"),"✕","X"))'
    def rest(n):
        return f'IF(TRIM(MID({t},{n},999))="",""," "&TRIM(MID({t},{n},999)))'
    eg = (f'=IF({t}="","",IF(AND(ISNUMBER(-MID({K},1,1)),MID({K},2,1)="X"),"1日"&LEFT({K},1)&"回"&IF(ISNUMBER(-MID({K},3,1)),{rest(4)},{rest(3)}),'
          f'IF(AND(ISNUMBER(-MID({K},1,1)),MID({K},2,3)="回/日"),"1日"&LEFT({K},1)&"回"&{rest(5)},'
          f'IF(AND(OR(LEFT({K},3)="BID",LEFT({K},3)="TID",LEFT({K},3)="QID"),OR(LEN({K})=3,MID({K},4,1)=" ")),"1日"&IF(LEFT({K},1)="B",2,IF(LEFT({K},1)="T",3,4))&"回"&{rest(4)},{t}))))')
    setf(f"EG{r}", eg, "14")
    # --- EH：規格（○mg）のない薬か（医薬品マスターに同じ名前があり、名前に数字がない。例：ミヤBM細粒）---
    eh = (f'=AND(AY{r}<>"",COUNTIF(医薬品マスター!$A$4:$A$15004,SUBSTITUTE(AY{r}," ",""))>0,'
          f'SUMPRODUCT(--ISNUMBER(FIND({{"0","1","2","3","4","5","6","7","8","9","０","１","２","３","４","５","６","７","８","９"}},AY{r})))=0)')
    setf(f"EH{r}", eh, "20")
    # --- EI：向精神薬で30日を超える行 ---
    setf(f"EI{r}", f'=IF(AND(CI{r},ISNUMBER(DW{r}),N(DW{r})>30),"（{k}）"&TRIM(CLEAN({B}))&"（約"&DW{r}&"日分）　","")', "18")
    # --- EJ：塗り薬・点眼薬・坐薬など「使う」薬か ---
    ej = "=OR(" + ",".join(f'ISNUMBER(SEARCH("{w}",AE{r}&""))' for w in ("塗り薬", "軟膏", "点眼", "点鼻", "点耳", "坐薬", "外用", "スプレー")) + ")"
    setf(f"EJ{r}", ej, "8")
    # --- EK：その行の含有量（指示書の含有量の欄と同じ求め方）、EL：印刷する薬品名（含有量の欄に出す規格は名前から外す）---
    c13 = SI["C13"].value
    ek = c13.replace("INDEX(入力値!$C$24:$C$33,入力!$DB$24)", f"入力値!C{r}").replace("INDEX(入力値!$B$24:$B$33,入力!$DB$24)", B)
    assert "DB$24" not in ek
    setf(f"EK{r}", ek, "1")
    n, sx = f"CZ{r}", f"EK{r}"
    pos = f"IFERROR(FIND({sx},{n}),0)"
    el = (f'=IF(OR({sx}="",{sx}="配合",{pos}=0),{n},IF(AND({pos}>1,OR(ISNUMBER(-MID({n},{pos}-1,1)),MID({n},{pos}-1,1)=".",MID({n},{pos}-1,1)="．")),{n},'
          f'TRIM(LEFT({n},{pos}-1)&MID({n},{pos}+LEN({sx}),999))))')
    setf(f"EL{r}", el, "1・3")

    # --- AC（④の知らせ）---
    new = list(ps)
    for i, x in enumerate(new):
        if '"含有量（空欄）・"' in x and f"NOT(EH{r})" not in x:
            x = x.replace(f"NOT(CP{r}),", f"NOT(CP{r}),NOT(EH{r}),")
            x = x.replace('"含有量（空欄）・"', f'IF(OR(ISNUMBER(SEARCH("ツムラ",{B})),ISNUMBER(SEARCH("エキス",{B})),ISNUMBER(SEARCH("湯",{B})),ISNUMBER(SEARCH("散",{B})),ISNUMBER(SEARCH("漢方",{B}))),"含有量（空欄。漢方は1包の量を「2.5g」のように）・","含有量（空欄）・")')
            new[i] = x
        if '"剤形（空欄）・"' in x and f'TRIM(入力値!F{r})="個"' not in x:
            new[i] = x.replace(f'TRIM(入力値!F{r})="枚",', f'TRIM(入力値!F{r})="枚",TRIM(入力値!F{r})="個",')
        if "用法から1日の回数が分からない" in x and not x.startswith(f"IF(EF{r},"):
            new[i] = f'IF(EF{r},"",{x})'
        if "で100日を超える" in x:
            if not x.startswith(f"IF(EF{r},"):
                x = f'IF(EF{r},"",{x})'
            new[i] = x.replace('"。週1回・月1回などの薬は日数の欄に回数を（13週なら13）"', '"。週1回・月1回などの薬は日数の欄に回数を（13週なら13、週2回なら26、1日おきなら45）"')
    if not any("用量が1回" in x for x in new):
        u = f'TRIM(AA{r}&"")'
        new.append(f'IF(AND(AE{r}="",Y{r}=0,ISNUMBER(U{r}),OR(AND(OR({u}="錠",{u}="カプセル"),N(U{r})>=4),AND({u}="包",N(U{r})>=3))),'
                   f'"用量が1回"&U{r}&{u}&"と多い（用量は1回の量で、1日の量ではない。1回"&U{r}&{u}&"で合っていればこのままでよい）・","")')
    if new != ps:
        setf(f"AC{r}", pre + "&".join(new) + ")", "A・2・4・11・19・20")
    # --- DN・DO：頓服の上限「MAX3」「最大3回」も読む ---
    for col in ("DN", "DO"):
        v = ws[f"{col}{r}"].value
        o = f'ASC(TRIM(入力値!L{r}&""))'
        nn = f'SUBSTITUTE(SUBSTITUTE(UPPER(ASC(TRIM(入力値!L{r}&""))),"MAX",""),"最大","")'
        if nn not in v:
            setf(f"{col}{r}", v.replace(o, nn), "7")
    # --- AE：⑤の外用薬の説明にトローチ・うがい薬 ---
    rep(f"AE{r}", "（外用薬：点眼・点鼻・軟膏・ガスを使う吸入薬など）", "（外用薬：点眼・点鼻・軟膏・口の中に使う薬（トローチ・うがい薬）・ガスを使う吸入薬など）", tag="11")

rep("A40", "液体・軟膏・スプレー式・坐薬・冷所品、単位がmLの薬", "液体・軟膏・スプレー式・坐薬・冷所品、口の中に使う薬（トローチ・うがい薬）、単位がmLの薬", tag="11")
rep("B14", "薬品名に注射薬・点眼薬・点鼻薬・軟膏などの名前", "口の中に使う薬（トローチ・うがい薬）も外用薬として購送できません。薬品名に注射薬・点眼薬・点鼻薬・軟膏などの名前", sheet=G, tag="11")

# --- 条件付き書式：含有量の赤（規格のない薬は赤くしない）、剤形の赤（単位「個」なら剤形は空でよい）---
for cf in ws.conditional_formatting:
    if str(cf.sqref) == "C24:C33":
        for r_ in cf.rules:
            f0 = r_.formula[0]
            if f0.startswith("AND(NOT($CP24),") and "NOT($EH24)" not in f0:
                r_.formula = ["AND(NOT($CP24),NOT($EH24)," + f0[len("AND(NOT($CP24),"):]]
                done.append("20 CF C24:C33")
    if str(cf.sqref) == "G24:G33":
        for r_ in cf.rules:
            f0 = r_.formula[0]
            if 'TRIM(入力値!$F24)="枚",' in f0 and '="個"' not in f0:
                r_.formula = [f0.replace('TRIM(入力値!$F24)="枚",', 'TRIM(入力値!$F24)="枚",TRIM(入力値!$F24)="個",')]
                done.append("19 CF G24:G33")

# --- A42：「両方に同じ規格」の知らせをやめ、向精神薬30日超えの参考を足す ---
a42 = ws["A42"].value
ec = '&IF((EC24&EC25&EC26&EC27&EC28&EC29&EC30&EC31&EC32&EC33)="","","　ℹ 薬品名と含有量の欄の両方に同じ規格："&EC24&EC25&EC26&EC27&EC28&EC29&EC30&EC31&EC32&EC33&"→ どちらか一方でよい（指示書では含有量の欄と重なります）。")'
if ec in a42:
    a42 = a42.replace(ec, "")
    done.append("1 A42")
EI = "&".join(f"EI{r}" for r in range(24, 34))
add42 = f'&IF(({EI})="","","　ℹ 向精神薬で30日分を超えています："&{EI}&"→ 日本の保険では、多くの向精神薬は1回に30日分まで（14日・90日の薬もあります）。日数を確かめてください。")'
if "向精神薬で30日分を超えて" not in a42:
    a42 += add42
    done.append("18 A42")
ws["A42"] = a42

# --- 指示書・診断書：薬品名は規格を外した名前（EL）、用法は直した書き方（EG）---
DS = wb["診断書"]
for sh, rows in ((SI, range(13, 23)), (DS, range(15, 25))):
    for rr in rows:
        b = sh[f"B{rr}"].value
        if "入力!$CZ$24:$CZ$33" in b:
            sh[f"B{rr}"] = b.replace("入力!$CZ$24:$CZ$33", "入力!$EL$24:$EL$33")
            done.append(f"1・3 {sh.title}!B{rr}")
        d = sh[f"D{rr}"].value
        if "入力!$AL$24:$AL$33" in d:
            sh[f"D{rr}"] = d.replace("入力!$AL$24:$AL$33", "入力!$EG$24:$EG$33")
            done.append(f"14 {sh.title}!D{rr}")

# --- 診断書の結び：塗り薬・点眼薬などがあれば「服用・使用中」---
a26 = DS["A26"].value
o = 'IF(AND(入力!AU2="",入力!AU3=""),入力!AK3&"を服用中であるが、服用にて",入力!AU10&"であるが、使用にて")'
n = 'IF(AND(入力!AU2="",入力!AU3=""),入力!AK3&IF(OR(入力!EJ24:EJ33),"を服用・使用中であるが、使用にて","を服用中であるが、服用にて"),IF(OR(入力!EJ24:EJ33),SUBSTITUTE(入力!AU10,"を服用中","を服用・使用中"),入力!AU10)&"であるが、使用にて")'
if o in a26:
    DS["A26"] = a26.replace(o, n)
    done.append("8 診断書!A26")

# --- 病名：1つの欄に改行で並べた病名は1行ずつ病名一覧と照らす（DR18）---
CELLS = ["D18", "F18", "H18", "K18", "O18", "D19", "F19", "H19", "K19", "O19"]
JCOL = ["J", "L", "N", "P", "R", "T", "V", "X", "Z", "AB"]


def known(x):
    return (f'COUNTIF(病名一覧!$A$3:$A$800,{x})+COUNTIF(病名一覧!$A$3:$A$800,ASC({x}))'
            f'+COUNTIF(病名一覧!$AE$3:$AE$100,{x})+COUNTIF(病名一覧!$AE$3:$AE$100,ASC({x}))')


old_dr, new_dr = [], []
SP = '"' + " " * 100 + '"'   # 改行を100文字の空白に置きかえて1行ずつ取り出す（REPT は使わない）
HCOL = ["EM", "EN", "EO", "EP", "EQ", "ER", "ES", "ET", "EU", "EV"]
for c, j, hc in zip(CELLS, JCOL, HCOL):
    t = f'TRIM({c}&"")'
    old_dr.append(f'IF(OR({t}="",LEFT({c}&"",2)="例：",{known(t)}>0,病名一覧!{j}2>0),"","「"&{t}&"」")')
    lines = []
    for kk in range(1, 4):
        ln = f'TRIM(MID(SUBSTITUTE(SUBSTITUTE({c}&"",CHAR(13),""),CHAR(10),{SP}),{(kk - 1) * 100 + 1},100))'
        lines.append(f'IF(OR({ln}="",{known(ln)}>0),"","「"&{ln}&"」")')
    setf(f"{hc}18", f'=IF(ISNUMBER(FIND(CHAR(10),{c}&"")),IF(LEFT({c}&"",2)="例：","",' + "&".join(lines) + f'),{old_dr[-1]})', "5")
    new_dr.append(f"{hc}18")
if ws["DR18"].value == "=" + "&".join(old_dr) or ws["DR18"].value.startswith("=IF(ISNUMBER(FIND(CHAR(10)"):
    setf("DR18", "=" + "&".join(new_dr), "5")
elif ws["DR18"].value != "=" + "&".join(new_dr):
    raise SystemExit("DR18 の形が想定と違う")

# --- 病名一覧：略語を足す ---
BY = wb["病名一覧"]
abbr = [("BA", "気管支喘息"), ("HT", "高血圧症"), ("HTN", "高血圧症"), ("DM", "糖尿病"), ("DL", "脂質異常症"), ("AF", "心房細動"), ("CHF", "慢性心不全")]
have = {BY[f"AE{i}"].value for i in range(3, 101)}
nxt = max(i for i in range(3, 101) if BY[f"AE{i}"].value) + 1
for a_, full in abbr:
    if a_ not in have:
        BY[f"AE{nxt}"] = a_
        BY[f"AF{nxt}"] = full
        for col in ("AE", "AF"):
            BY[f"{col}{nxt}"]._style = BY[f"{col}{nxt - 1}"]._style
        nxt += 1
        done.append(f"10 病名一覧 {a_}")

# --- 頻用薬：足す薬（マラリア予防薬・ピリドスチグミン・アプレミラスト・プロカテロールDS・ミヤBM細粒）---
H = wb["頻用薬"]
NC = 14
ADD = [
    ["マラロン配合錠（アトバコン・プログアニル塩酸塩配合錠）", None, "配合", None, None, None, None, "錠", "錠剤", None, None, None, None, None],
    ["アトバコン・プログアニル塩酸塩配合錠（マラロン）", None, "配合", None, None, None, None, "錠", "錠剤", None, "○", None, None, None],
    ["メファキン錠（メフロキン塩酸塩錠）", None, "275mg", None, None, None, None, "錠", "錠剤", None, None, None, None, None],
    ["メフロキン塩酸塩錠（メファキン）", None, "275mg", None, None, None, None, "錠", "錠剤", None, "○", None, None, None],
    ["メスチノン錠（ピリドスチグミン臭化物錠）", None, "60mg", None, None, None, None, "錠", "錠剤", None, None, None, None, None],
    ["ピリドスチグミン臭化物錠（メスチノン）", None, "60mg", None, None, None, None, "錠", "錠剤", None, "○", None, None, None],
    ["オテズラ錠（アプレミラスト錠）", None, "10mg", "20mg", "30mg", None, None, "錠", "錠剤", None, None, None, None, None],
    ["アプレミラスト錠（オテズラ）", None, "10mg", "20mg", "30mg", None, None, "錠", "錠剤", None, "○", None, None, None],
    ["メプチンドライシロップ（プロカテロール塩酸塩ドライシロップ）", None, "0.01%", None, None, None, None, "g", "粉末", None, None, None, None, None],
    ["プロカテロール塩酸塩ドライシロップ（メプチンドライシロップ）", None, "0.01%", None, None, None, None, "g", "粉末", None, "○", None, None, None],
    ["ミヤBM細粒（酪酸菌製剤細粒）", None, None, None, None, None, None, "g", "粉末", None, None, None, None, None],
    ["酪酸菌製剤細粒（ミヤBM細粒）", None, None, None, None, None, None, "g", "粉末", None, "○", None, None, None],
]
last = max(i for i in range(2, 2501) if H.cell(i, 1).value not in (None, ""))
names = {H.cell(i, 1).value for i in range(2, last + 1)}
add_rows = [v for v in ADD if v[0] not in names]
if add_rows:
    rows = [[H.cell(i, c).value for c in range(1, NC + 1)] for i in range(2, last + 1) if H.cell(i, 1).value not in (None, "")]
    rows += add_rows

    def key(nm):
        k1 = 1 if ("配合" in nm.split("（")[0] or "・" in nm.split("（")[0]) else 0
        m = re.search(r"（ツムラ(\d+)番", nm)
        if nm.startswith("ツムラ") and m:
            return (k1, "ツムラ%03d" % int(m.group(1)) + nm)
        return (k1, nm.replace("OD錠", "錠￿"))
    rows.sort(key=lambda v: key(v[0]))
    for k_, v in enumerate(rows):
        for c in range(1, NC + 1):
            H.cell(2 + k_, c).value = v[c - 1]
    done.append(f"13 頻用薬 {len(add_rows)}件")


# --- 「含有量に単位」の知らせ：「0.01%」も単位つきとして扱う（VALUE("0.01%") が数になるため）---
for r in range(24, 34):
    for col in ("AC", "EW", "EX", "EY"):
        v = ws[f"{col}{r}"].value
        o = f'ISNUMBER(IFERROR(VALUE(TRIM(入力値!C{r}&"")),""))),"含有量に単位'
        n = f'ISNUMBER(IFERROR(VALUE(TRIM(入力値!C{r}&"")),"")),NOT(ISNUMBER(FIND("%",入力値!C{r}&"")))),"含有量に単位'
        if v and o in v:
            setf(f"{col}{r}", v.replace(o, n), "13")

# --- ④の式（AC）が Excel の上限（1つの式 8,192字）を超えていたので、3つの欄（EW・EX・EY）に分ける ---
for r in range(24, 34):
    pre = f'=IF(入力値!B{r}="","",'
    short = f"{pre}EW{r}&EX{r}&EY{r})"
    if ws[f"AC{r}"].value == short:
        continue
    ps = split_top(ws[f"AC{r}"].value[len(pre):-1])
    chunks, cur = [], []
    for x in ps:
        if cur and len("&".join(cur + [x])) > 6500:
            chunks.append(cur); cur = []
        cur.append(x)
    chunks.append(cur)
    assert len(chunks) <= 3, len(chunks)
    while len(chunks) < 3:
        chunks.append(['""'])
    for col, ch in zip(("EW", "EX", "EY"), chunks):
        setf(f"{col}{r}", pre + "&".join(ch) + ")", "長さ")
    setf(f"AC{r}", short, "長さ")
for col in ("EW", "EX", "EY"):
    ws.column_dimensions[col].hidden = True
    ws.column_dimensions[col].width = 13
for col in HCOL:
    ws.column_dimensions[col].hidden = True

if not done:
    raise SystemExit("すでに直してあります（何もしませんでした）")
wb.save(DST)
print(f"直しました（{len(done)}か所）：", DST)
for d in done:
    print("  ", d)
