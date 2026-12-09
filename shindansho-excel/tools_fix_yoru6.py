"""夜通しの試用 第6回（2026-12-10 夜）で見つかった問題を直す。
  1. 包装単位の倍数の知らせが、100日を超える日数をすすめていた（ファボワール錠28を90日→「112にするなら日数112」）
     → 毎日飲む薬（周期でない）で、切り上げると100日を超えるときは、100日以内でいちばん多い倍数をすすめる
       （「84にするなら日数84」）。漢方（42包）の知らせも同じ。
  2. 会社名の欄に「なし」「無し」「-」などと書くと「エゼチミブ錠「なし」」と印刷されていた
     → 「なし」「無し」「ナシ」「-」「ー」「特になし」「指定なし」「不要」は空欄とみなす。
  3. 病名を全角の数字・英字で書くと（「２型糖尿病」）病名一覧にあるのに「病名一覧にない病名」と出ていた
     → 半角にそろえた名前でも病名一覧と照らし合わせる。
  4. 同じ薬・同じ含有量を2行に入れても何も言われず、診断書・指示書に2行とも印刷されていた
     → ④で「同じ薬・同じ含有量の行がほかにもある（1行にまとめる）」と知らせる。
本体に直接かける（すでに直してあれば何もしない）。
    python3 shindansho-excel/tools_fix_yoru6.py [ファイル]   → そのあと python3 shindansho-excel/tools_build.py
"""
import sys
from pathlib import Path
import openpyxl

DST = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "shindansho-shijisho.xlsx"
wb = openpyxl.load_workbook(DST)
ws = wb["入力"]
wv = wb["入力値"]
if "同じ薬・同じ含有量" in str(ws["AC24"].value):
    raise SystemExit("すでに直してあります（何もしませんでした）")

NONE = '{"なし","無し","ﾅｼ","-","ｰ","―","—","特になし","特に無し","指定なし","指定無し","不要"}'

for r in range(24, 34):
    # 1. 包装単位の倍数：100日を超えるなら、100日以内のいちばん多い倍数
    ac = ws[f"AC{r}"].value
    up = f"ROUNDUP(AW{r}/AV{r},0)"
    assert ac.count(up) == 3, r
    day = f"IF(Y{r}>0,Y{r},W{r}*U{r})"
    k = (f"IFERROR(IF(AND(T{r}=1,DX{r}=\"\",AV{r}*{up}/{day}>100,INT(100*{day}/AV{r})>=1),"
         f"INT(100*{day}/AV{r}),{up}),{up})")
    ac = ac.replace(up, k)

    # 4. 同じ薬・同じ含有量の行
    key = f'IF(AND(入力値!E{r}<>"",Y{r}>0),"用量と不均等の両方に入力（どちらか一方に）・","")'
    assert key in ac, r
    dup = (f'&IF(SUMPRODUCT((入力値!$B$24:$B$33=入力値!B{r})*(入力値!$C$24:$C$33&""=入力値!C{r}&""))>1,'
           f'"同じ薬・同じ含有量の行がほかにもある（1行にまとめる）・","")')
    ws[f"AC{r}"] = ac.replace(key, key + dup, 1)

    dj = ws[f"DJ{r}"].value
    assert dj == f'=IF(DH{r},AV{r}*ROUNDUP(DI{r}/AV{r},0),"")', r
    u2 = f"ROUNDUP(DI{r}/AV{r},0)"
    ws[f"DJ{r}"] = (f'=IF(DH{r},AV{r}*IFERROR(IF(AND(T{r}=1,DX{r}="",AV{r}*{u2}/W{r}>100,INT(100*W{r}/AV{r})>=1),'
                    f'INT(100*W{r}/AV{r}),{u2}),{u2}),"")')

    # 2. 会社名の「なし」など
    dg = wv[f"DG{r}"].value
    assert dg == f'=IF(LEFT(入力!DG{r}&"",2)="例：","",入力!DG{r}&"")', r
    wv[f"DG{r}"] = (f'=IF(OR(LEFT(入力!DG{r}&"",2)="例：",OR(TRIM(ASC(SUBSTITUTE(入力!DG{r}&"","　"," ")))={NONE})),"",入力!DG{r}&"")')

# 3. 病名：半角にそろえた名前でも照らし合わせる
dr = ws["DR18"].value
n = 0
for c in ["D18", "F18", "H18", "K18", "O18", "D19", "F19", "H19", "K19", "O19"]:
    old = f'COUNTIF(病名一覧!$A$3:$A$800,TRIM({c}&""))>0'
    if old in dr:
        dr = dr.replace(old, f'COUNTIF(病名一覧!$A$3:$A$800,TRIM({c}&""))+COUNTIF(病名一覧!$A$3:$A$800,ASC(TRIM({c}&"")))>0')
        n += 1
assert n == 10, n
ws["DR18"] = dr

wb.save(DST)
print("直しました：", DST)
