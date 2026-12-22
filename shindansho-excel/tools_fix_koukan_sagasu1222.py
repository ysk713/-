"""所属の公館を、ひらがな・途中までの国名でも探せるようにし、▼の候補をしぼる（利用者 2026-12-22
「ひらがなでいれるとでてこない。また、インドといれたら、インドしかでてこない。インドネシアもえらべるように。」）。
- 在外公館リストの D 列（非表示）に、コード・公館名・国や都市の名前・よみ（ひらがな）・別名を「|」で区切って入れる。
- F〜I 列（非表示）で、入力した文字を含む公館を数え、▼の候補を作る（F・G＝患者所属、H・I＝医務官所属）。
- 右の公館名：ぴったりの国名（インド）→ その公館。ぴったりがなく候補が1件 → その公館。2件以上 → 「候補が○件。▼で選ぶ」と出し、勝手に選ばない。
何度かけても同じになる。
"""
import re
import sys
from copy import copy
from pathlib import Path
import openpyxl

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
R1, R2 = 4, 265
YOMI = {  # 漢字を含む名前のよみと別名
    "大韓民国": "だいかんみんこく 韓国 かんこく", "済州": "ちぇじゅ さいしゅう チェジュ", "釜山": "ぷさん ふざん プサン",
    "中華人民共和国": "ちゅうかじんみんきょうわこく 中国 ちゅうごく 北京 ぺきん", "広州": "こうしゅう", "上海": "しゃんはい シャンハイ",
    "瀋陽": "しんよう", "大連": "だいれん", "青島": "ちんたお チンタオ", "香港": "ほんこん ホンコン", "重慶": "じゅうけい",
    "東ティモール": "ひがしてぃもーる", "台北": "たいぺい たいほく 台湾 たいわん", "高雄": "たかお", "アメリカ合衆国": "あめりかがっしゅうこく アメリカ あめりか 米国 べいこく",
    "ドミニカ共和国": "どみにかきょうわこく ドミニカ どみにか", "英国": "えいこく イギリス いぎりす", "北マケドニア": "きたまけどにあ",
    "アラブ首長国連邦": "あらぶしゅちょうこくれんぽう UAE", "コンゴ民主共和国": "こんごみんしゅきょうわこく コンゴ こんご",
    "南アフリカ共和国": "みなみあふりかきょうわこく 南アフリカ みなみあふりか 南ア", "南スーダン": "みなみすーだん",
    "東南アジア諸国連合": "とうなんあじあしょこくれんごう ASEAN アセアン あせあん", "国際連合": "こくさいれんごう 国連 こくれん",
    "国際民間航空機関": "こくさいみんかんこうくうきかん ICAO", "ウィーン国際機関": "うぃーんこくさいきかん", "ジュネーブ国際機関": "じゅねーぶこくさいきかん",
    "軍縮会議": "ぐんしゅくかいぎ", "経済協力開発機構": "けいざいきょうりょくかいはつきこう OECD", "欧州連合": "おうしゅうれんごう EU",
    "北大西洋条約機構": "きたたいせいようじょうやくきこう NATO", "国際連合教育科学文化機関": "こくさいれんごうきょういくかがくぶんかきかん ユネスコ ゆねすこ UNESCO",
    "アフリカ連合": "あふりかれんごう AU",
}
hira = lambda s: "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


def tokens(code, name):
    core = re.sub(r"(日本政府代表部|出張駐在官事務所|領事事務所|総領事館|大使館|事務所)$", "", name.strip("（）")).removeprefix("在")
    ts = [code, name, core]
    if re.search(r"[一-龥]", core):
        for a in YOMI[core].split():  # よみがなければここで止まる
            ts.append(a)
            if name.endswith("大使館"):
                ts.append(f"在{a}大使館")
    else:
        ts.append(hira(core))
        if "・" in core:
            ts += [core.replace("・", ""), hira(core).replace("・", "")]
    return "|" + "|".join(dict.fromkeys(ts)) + "|"


wb = openpyxl.load_workbook(SRC, rich_text=True)
ws, z = wb["入力"], wb["在外公館リスト"]
n = 0


def put(sh, a, v):
    global n
    if sh[a].value != v:
        sh[a].value = v
        n += 1


put(z, "D2", "検索用（よみ・別名）")
for r in range(R1, R2 + 1):
    put(z, f"D{r}", tokens(z[f"A{r}"].value, z[f"B{r}"].value))
for src, c, g, ak, out in (("D11", "F", "G", "AK13", "G11"), ("D12", "H", "I", "AK14", "G12")):
    x = f"入力値!{src}"
    key, cnt, allf = f"${c}$1", f"${c}$2", f"${g}$1"
    put(z, f"{c}1", f'=SUBSTITUTE(TRIM(SUBSTITUTE({x}&"","　"," ")),"日本国","")')
    put(z, f"{c}2", f"={c}{R2}")
    put(z, f"{c}3", f'=IF({key}="",0,IFERROR(MATCH("*|"&{key}&"|*",$D${R1}:$D${R2},0),0))')  # ぴったりの名前の行
    # ▼に全部出すとき：空欄・選んだあと（コード＋公館名）・コードそのもの・候補なし
    put(z, f"{g}1", f'=OR({key}="",ISNUMBER(FIND(" ",{key})),ISNUMBER(MATCH(ASC(UPPER({key})),$A${R1}:$A${R2},0)),{cnt}=0)')
    for r in range(R1, R2 + 1):
        prev = "" if r == R1 else f"{c}{r-1}+"
        put(z, f"{c}{r}", f'={prev}IF({key}="",0,IF(ISNUMBER(SEARCH({key},$D{r})),1,0))')
        k = r - R1
        put(z, f"{g}{r}", f'=IF({allf},$C{r}&"",IF({k+1}>{cnt},"",INDEX($C${R1}:$C${R2},IFERROR(MATCH({k},${c}${R1}:${c}${R2},1),0)+1)))')
    L = "在外公館リスト!"
    B = f"{L}$B${R1}:$B${R2}"
    none = '"（一覧にないコード）"'
    put(ws, ak, f'=IF({x}="","",IFERROR(INDEX({B},MATCH({x}&"",{L}$C${R1}:$C${R2},0)),'
                f'IFERROR(VLOOKUP(LEFT(TRIM(ASC(UPPER({x}&""))),4),IF(OR(LEN(TRIM(ASC({x}&"")))=4,MID(TRIM(ASC({x}&"")),5,1)=" "),在外公館リスト,NA()),2,FALSE),'
                f'IF(IFERROR(FIND("　",{x}),0)=5,MID({x},6,99),'
                f'IF({L}${c}$3>0,INDEX({B},{L}${c}$3),IF({L}${c}$2=1,INDEX({B},MATCH(1,{L}${c}${R1}:${c}${R2},0)),{none}))))))')
    put(ws, out, f'=IF({x}="","",IF({ak}={none},IF({L}${c}$2>1,"（候補が"&{L}${c}$2&"件。▼で選ぶ）",{ak}),'
                 f'IFERROR(INDEX({L}$A${R1}:$A${R2},MATCH({ak},{B},0))&"　","")&{ak}))')
for row in z["D1:I265"]:
    for c in row:
        if not c.protection.locked:
            p = copy(c.protection); p.locked = True
            c.protection = p
            n += 1
for col in "DEFGHI":
    z.column_dimensions[col].hidden = True
v = ws["AK5"].value
for who, ak, c in (("患者所属", "AK13", "F"), ("医務官所属", "AK14", "H")):
    v = v.replace(f'IF({ak}="（一覧にないコード）","{who}（一覧にない公館コード）／","")',
                  f'IF({ak}="（一覧にないコード）",IF(在外公館リスト!${c}$2>1,"{who}（候補が複数。▼で選ぶ）／","{who}（一覧にない公館コード）／"),"")')
if v.count("候補が複数。▼で選ぶ") != 2:
    raise SystemExit("AK5 の式が想定と違います")
put(ws, "AK5", v)
put(ws, "A10", "③ 所属　公館コード（例：612A）か国名（例：タイ。ひらがな・途中まででも可）を入れるか、▼で選ぶ。右に公館名が出ます")
for dv in ws.data_validations.dataValidation:
    for a, g, who in (("D11", "G", "患者所属"), ("D12", "I", "医務官所属")):
        if str(dv.sqref) == a:
            f, p = f"在外公館リスト!${g}${R1}:${g}${R2}", "例：612A・タイ・たい（Enter→▼で候補）"
            if (dv.formula1, dv.prompt) != (f, p):
                dv.formula1, dv.prompt = f, p
                n += 1
g = wb["入力ガイド"]
old = "コード（例：612A）や国名（例：タイ）を直接入れます。"
if old in str(g["B8"].value):
    put(g, "B8", g["B8"].value.replace(old, "コード（例：612A）や国名・都市名（例：タイ。ひらがな・途中まででも可）を直接入れます。途中まで入れてEnterを押し、もう一度▼を開くと、その文字を含む公館だけが出ます（「インド」ならインドとインドネシア）。"))
if n:
    wb.save(SRC)
print(f"{n}か所を直しました" if n else "すでに直してあります")
