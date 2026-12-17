"""夜通しの試用（2026-12-09〜10）の提案のうち、利用者が「10 以外直す」と決めた12件を入れる。
（10＝共済公信の代表者が空のとき①で知らせる、はしない）
  1. 週1回・月1回・隔日の薬で、服用日に何回か飲む（「週1回 月曜朝夕・火曜朝」など）と総量が足りなかった
     → 用法の朝・昼・夕（晩）・寝る前の数（「毎食」は3）を1回の服用日の回数とみなし、総量（P）と包装単位の計算に掛ける（入力!EA）。
  2. 途中までの薬品名（「モンテ」など）を④で知らせる。候補が2つ以上あり、どの候補とも一致せず、
     医薬品マスター・頻用薬に「その名前＋錠・カプセル・塩酸塩…」で始まる薬がないときだけ（「アムロジピン」「ソリフェナシン」は知らせない）。
  3. 一般名を塩の名前まで書いたとき（「〜ナトリウム水和物錠」）も、塩の名前を外して医薬品マスターと照らし合わせる（入力!EB）。
  4. 病名の略語・よく使う書き方（COPD・GERD・SLE・CKD・蕁麻疹・喘息・高脂血症など）は、病名一覧にあるのと同じ扱い
     （「途中までの入力」「病名一覧にない」と言わない）。病名一覧の AE〜AF 列に一覧を置く。
  5. 週1回・月1回・隔日の薬で期間が100日を超えるときは、「91回分（91週）」のような誤った期間を印刷せず「（日数の欄に回数を）」と出す。
  6. 用量の欄に「10mg」のような含有量の単位を書いたら④で知らせる。
  7. 用法が「分3」だけ（食後・朝などがない）なら④で知らせる。
  8. ⑤で購送できないと分かった行には、④の含有量の知らせ・⑦の下の「医薬品マスターに見つからない」を出さない。
  9. 薬品名と含有量の欄の両方に同じ規格を書いたら、42行目に参考（ℹ）で知らせる（判定は変えない。入力!EC）。
 11. 会社名の欄の半角カナを全角に直して印刷する（「ｻﾜｲ」→「サワイ」。入力値!DO・DP）。
 12. 職員コードの英字を大文字にそろえる。
 13. ⑤の知らせの後ろの長い定型の説明をやめ「（詳しくは入力ガイド）」にする（入力ガイドに同じ説明がある）。
本体に直接かける（すでに直してあれば何もしない）。
    python3 shindansho-excel/tools_fix_teian1210.py [ファイル]   → そのあと python3 shindansho-excel/tools_build.py
"""
import copy
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
wv = wb["入力値"]
wbn = wb["病名一覧"]
if ws["EA24"].value is not None:
    raise SystemExit("すでに直してあります（何もしませんでした）")

FORMS = '{"錠*","カプセル*","OD*","散*","顆粒*","細粒*","テープ*","パップ*","配合*","ドライ*","内用*","徐放*","腸溶*","口腔*","チュアブル*","シロップ*","吸入*","エキス*","「*","塩酸塩*","コハク酸塩*","フマル酸塩*","酒石酸*","マレイン酸*","メシル酸*","ベシル酸*","トシル酸*","クエン酸*","硫酸*","リン酸*","酢酸*","臭化*","ナトリウム*","カルシウム*","カリウム*","マグネシウム*","水和物*"}'
SALTS = ["プロピレングリコール水和物", "トシル酸塩水和物", "ナトリウム水和物", "カルシウム水和物", "マグネシウム水和物", "カリウム水和物",
         "水和物", "トシル酸塩", "フマル酸塩", "マレイン酸塩", "酒石酸塩", "メシル酸塩", "ベシル酸塩", "コハク酸塩", "クエン酸塩",
         "臭化水素酸塩", "硫酸塩", "塩酸塩", "ナトリウム", "カルシウム", "カリウム"]
_F = "ヲァィゥェォャュョッーアイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワン"
_H = "ｦｧｨｩｪｫｬｭｮｯｰｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜﾝ"
_V = [("ｶ", "ガ"), ("ｷ", "ギ"), ("ｸ", "グ"), ("ｹ", "ゲ"), ("ｺ", "ゴ"), ("ｻ", "ザ"), ("ｼ", "ジ"), ("ｽ", "ズ"), ("ｾ", "ゼ"), ("ｿ", "ゾ"),
      ("ﾀ", "ダ"), ("ﾁ", "ヂ"), ("ﾂ", "ヅ"), ("ﾃ", "デ"), ("ﾄ", "ド"), ("ﾊ", "バ"), ("ﾋ", "ビ"), ("ﾌ", "ブ"), ("ﾍ", "ベ"), ("ﾎ", "ボ"), ("ｳ", "ヴ")]
_P = [("ﾊ", "パ"), ("ﾋ", "ピ"), ("ﾌ", "プ"), ("ﾍ", "ペ"), ("ﾎ", "ポ")]
KANA = [(h + "ﾞ", z) for h, z in _V] + [(h + "ﾟ", z) for h, z in _P] + list(zip(_H, _F))   # 濁点つきを先に
assert len(_F) == len(_H)
ALIASES = [("COPD", "慢性閉塞性肺疾患"), ("GERD", "胃食道逆流症"), ("SLE", "全身性エリテマトーデス"), ("CKD", "慢性腎臓病"),
           ("ADHD", "注意欠如・多動症"), ("PTSD", "心的外傷後ストレス障害"), ("IBS", "過敏性腸症候群"), ("BPH", "前立腺肥大症"),
           ("OAB", "過活動膀胱"), ("RA", "関節リウマチ"), ("PMS", "月経前症候群"), ("NASH", "非アルコール性脂肪肝炎"),
           ("MASH", "代謝機能障害関連脂肪肝炎"), ("GAD", "全般性不安障害"), ("OSAS", "閉塞性睡眠時無呼吸症候群"),
           ("蕁麻疹", "蕁麻疹"), ("じんましん", "蕁麻疹"), ("喘息", "気管支喘息"), ("高脂血症", "脂質異常症"),
           ("高コレステロール血症", "脂質異常症"), ("糖尿病性腎症", "糖尿病性腎症")]


def hidden_like(col_new, col_src="DZ"):
    s = ws.column_dimensions[col_src]
    d = ws.column_dimensions[col_new]
    d.hidden, d.width = s.hidden, s.width


for c in ("EA", "EB", "EC"):
    hidden_like(c)

for r in range(24, 34):
    x = f'AL{r}&""'
    # 1. 服用日ごとの回数
    ws[f"EA{r}"] = (f'=IF(OR(T{r}=1,入力値!B{r}=""),1,IF(OR(ISNUMBER(SEARCH("週",{x})),ISNUMBER(SEARCH("月",{x})),ISNUMBER(SEARCH("隔日",{x})),ISNUMBER(SEARCH("おき",{x}))),'
                    f'MAX(1,IF(ISNUMBER(SEARCH("毎食",{x})),3,0),(LEN({x})-LEN(SUBSTITUTE({x},"朝","")))+(LEN({x})-LEN(SUBSTITUTE({x},"昼","")))'
                    f'+(LEN({x})-LEN(SUBSTITUTE({x},"夕","")))+(LEN({x})-LEN(SUBSTITUTE({x},"晩","")))'
                    f'+IF(OR(ISNUMBER(SEARCH("寝る前",{x})),ISNUMBER(SEARCH("就寝前",{x})),ISNUMBER(SEARCH("眠前",{x}))),1,0)),1))')
    p = ws[f"P{r}"].value
    old = f"ROUND(U{r}*V{r},2)&AA{r}"
    assert p.count(old) == 1, r
    ws[f"P{r}"] = p.replace(old, f"ROUND(U{r}*V{r}*N(EA{r}),2)&AA{r}")
    aw = ws[f"AW{r}"].value
    old = f",U{r}*V{r}),"
    assert aw.count(old) == 1, (r, aw)
    ws[f"AW{r}"] = aw.replace(old, f",U{r}*V{r}*N(EA{r})),")

    # 3. 塩の名前を外した名前
    e = f'SUBSTITUTE(AY{r}," ","")'
    for s in SALTS:
        e = f'SUBSTITUTE({e},"{s}","")'
    ws[f"EB{r}"] = f'=IF(AY{r}="","",{e})'
    ck = ws[f"CK{r}"].value
    head = f'=IF(OR(入力値!B{r}="",CA{r}>0,'
    assert ck.startswith(head), r
    ck = f'=IF(OR(入力値!B{r}="",AE{r}<>"",CA{r}>0,' + ck[len(head):]          # 8. ⑤の行は出さない
    key = f'IF(OR(COUNTIF(医薬品マスター!$A$4:$A$15004,"*"&SUBSTITUTE(AY{r}," ","")&"*")>0,'
    assert key in ck, r
    ck = ck.replace(key, key + f'AND(LEN(EB{r})>=3,EB{r}<>SUBSTITUTE(AY{r}," ",""),COUNTIF(医薬品マスター!$A$4:$A$15004,"*"&EB{r}&"*")+COUNTIF(医薬品マスター!$D$4:$D$15004,"*"&EB{r}&"*")>0),', 1)
    ws[f"CK{r}"] = ck

    # 9. 薬品名と含有量の両方に同じ規格（参考）
    ws[f"EC{r}"] = (f'=IF(AND(入力値!B{r}<>"",入力!C{r}&""<>入力!CB{r}&"",TRIM(入力値!C{r}&"")<>"",入力値!C{r}<>"配合",'
                    f'ISNUMBER(SEARCH(SUBSTITUTE(ASC(TRIM(入力値!C{r}&""))," ",""),SUBSTITUTE(ASC(入力値!B{r}&"")," ","")))),"（{r - 23}）"&入力値!B{r}&"　","")')

    # 5. 週1・月1・隔日で100日超えは期間を印刷しない
    s = ws[f"S{r}"].value
    assert s.startswith("=IF(OR(入力値!B"), r
    ws[f"S{r}"] = f'=IF(AND(OR(DX{r}="週",DX{r}="月",DX{r}="日"),ISNUMBER(DW{r}),N(DW{r})>100),"（日数の欄に回数を）",' + s[1:] + ")"

    # 8. 含有量の知らせ（⑤の行は出さない）
    ac = ws[f"AC{r}"].value
    a = f'=IF(入力値!B{r}="","",CD{r}&CO{r}&'
    assert ac.startswith(a), r
    ac = f'=IF(入力値!B{r}="","",IF(AE{r}="",CD{r}&CO{r},"")&' + ac[len(a):]
    a = f'IF(AND(CO{r}="",NOT(CP{r}),入力値!C{r}="",'
    assert a in ac, r
    ac = ac.replace(a, f'IF(AND(AE{r}="",CO{r}="",NOT(CP{r}),入力値!C{r}="",', 1)

    # 2・6・7. 途中までの名前、用量にmg、用法が「分3」だけ
    key = f'IF(AND(入力値!E{r}<>"",Y{r}>0),"用量と不均等の両方に入力（どちらか一方に）・","")'
    assert key in ac, r
    eA = f'ASC(入力値!E{r}&"")'
    al = f'TRIM(ASC(AL{r}&""))'
    add = (f'&IF(AND(AE{r}="",CA{r}=0,LEN(DK{r})>=2,COUNTIF(頻用薬!$A$2:$A$2500,DK{r}&"?*")>=2,'
           f'SUMPRODUCT(COUNTIF(医薬品マスター!$A$4:$A$15004,DK{r}&{FORMS}))=0,SUMPRODUCT(COUNTIF(頻用薬!$A$2:$A$2500,DK{r}&{FORMS}))=0),'
           f'"薬品名が途中まで（▼の候補から選ぶか、剤形・規格まで書く）・","")'
           f'&IF(AND(入力値!E{r}<>"",OR(ISNUMBER(SEARCH("mg",{eA})),ISNUMBER(SEARCH("μg",{eA})),ISNUMBER(SEARCH("mcg",{eA}))),'
           f'NOT(ISNUMBER(SEARCH("mg",ASC(入力値!F{r}&""))))),"用量に「mg」など（用量は1回の錠数など。例：1。規格は含有量の欄へ）・","")'
           f'&IF(AND(LEFT({al},1)="分",ISNUMBER(-MID({al},2,1)),NOT(OR(ISNUMBER(SEARCH("食",{al})),ISNUMBER(SEARCH("朝",{al})),ISNUMBER(SEARCH("昼",{al})),'
           f'ISNUMBER(SEARCH("夕",{al})),ISNUMBER(SEARCH("寝",{al})),ISNUMBER(SEARCH("前",{al})),ISNUMBER(SEARCH("後",{al}))))),'
           f'"用法が「分3」だけ（「毎食後」「1日3回食後」のように）・","")')
    ws[f"AC{r}"] = ac.replace(key, key + add, 1)

    # 11. 会社名の半角カナを全角に（置き換えを2つの補助列に分ける：入力値!DO・DP）
    dg = wv[f"DG{r}"].value
    tail = f',"",入力!DG{r}&"")'
    assert dg.endswith(tail), r
    e = f'入力!DG{r}&""'
    for h, z in KANA[:45]:
        e = f'SUBSTITUTE({e},"{h}","{z}")'
    wv[f"DO{r}"] = "=" + e
    e = f"DO{r}"
    for h, z in KANA[45:]:
        e = f'SUBSTITUTE({e},"{h}","{z}")'
    wv[f"DP{r}"] = "=" + e
    wv[f"DG{r}"] = dg[: -len(tail)] + f',"",DP{r})'

# 9. 42行目に参考
a42 = ws["A42"].value
ec = "&".join(f"EC{r}" for r in range(24, 34))
ws["A42"] = a42 + f'&IF(({ec})="","","　ℹ 薬品名と含有量の欄の両方に同じ規格："&{ec}&"→ どちらか一方でよい（指示書では含有量の欄と重なります）。")'

# 13. ⑤の後ろの長い説明
e40 = ws["E40"].value
i = e40.find('&"（麻薬・覚醒剤原料は購送できません。')
assert i > 0
ws["E40"] = e40[:i] + '&"（詳しくは入力ガイド）")'

# 12. 職員コードを大文字に
e8 = wv["E8"].value
assert e8.count("IF(ISTEXT(Y8),") == 1 and e8.endswith(',"-"),Y8)))')
wv["E8"] = e8.replace("IF(ISTEXT(Y8),", "IF(ISTEXT(Y8),UPPER(", 1)[: -len(',Y8)))')] + '),Y8)))'

# 4. 病名の略語・よく使う書き方
wbn["AE2"], wbn["AF2"] = "略語・よく使う書き方（そのまま使えます）", "正式な病名"
for i, (a, f) in enumerate(ALIASES):
    wbn.cell(3 + i, 31, a)
    wbn.cell(3 + i, 32, f)
for c in ("AE", "AF"):
    wbn.column_dimensions[c].width = 22
ali = "COUNTIF($AE$3:$AE$100,{0})+COUNTIF($AE$3:$AE$100,ASC({0}))"
for col in ("K", "M", "O", "Q", "S", "U", "W", "Y", "AA", "AC"):
    src = {"K": "J", "M": "L", "O": "N", "Q": "P", "S": "R", "U": "T", "W": "V", "Y": "X", "AA": "Z", "AC": "AB"}[col]
    old = f"=COUNTIF($A$3:$A$800,{src}1)>0"
    assert wbn[f"{col}2"].value == old, col
    wbn[f"{col}2"] = f"=COUNTIF($A$3:$A$800,{src}1)+COUNTIF($A$3:$A$800,ASC({src}1))+" + ali.format(f"{src}1") + ">0"
dr = ws["DR18"].value
n = 0
for c in ["D18", "F18", "H18", "K18", "O18", "D19", "F19", "H19", "K19", "O19"]:
    old = f'COUNTIF(病名一覧!$A$3:$A$800,ASC(TRIM({c}&"")))>0'
    if old in dr:
        dr = dr.replace(old, f'COUNTIF(病名一覧!$A$3:$A$800,ASC(TRIM({c}&"")))+COUNTIF(病名一覧!$AE$3:$AE$100,TRIM({c}&""))+COUNTIF(病名一覧!$AE$3:$AE$100,ASC(TRIM({c}&"")))>0')
        n += 1
assert n == 10, n
ws["DR18"] = dr

wb.save(DST)
print("直しました：", DST)
