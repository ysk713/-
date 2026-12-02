"""病名一覧の試作品（約200の病名を▼で選べる版）を作る。本体（shindansho-shijisho.xlsx）から作り直す。
    python3 shindansho-excel/tools_make_byomei_shisaku.py
"""
import copy, openpyxl
CATS = {
"循環器": "高血圧症 本態性高血圧症 二次性高血圧症 狭心症 安定狭心症 不安定狭心症 陳旧性心筋梗塞 心不全 慢性心不全 心房細動 発作性心房細動 心房粗動 期外収縮 心室性期外収縮 上室性期外収縮 発作性上室頻拍 洞不全症候群 房室ブロック 肥大型心筋症 拡張型心筋症 心臓弁膜症 大動脈弁狭窄症 僧帽弁閉鎖不全症 閉塞性動脈硬化症 深部静脈血栓症 肺血栓塞栓症 起立性低血圧 低血圧症 下肢静脈瘤 末梢循環障害",
"代謝・内分泌": "2型糖尿病 1型糖尿病 糖尿病 境界型糖尿病 糖尿病性腎症 糖尿病性神経障害 糖尿病網膜症 脂質異常症 高コレステロール血症 高LDLコレステロール血症 高トリグリセライド血症 家族性高コレステロール血症 高尿酸血症 痛風 甲状腺機能低下症 橋本病 甲状腺機能亢進症 バセドウ病 副甲状腺機能亢進症 副腎皮質機能低下症 骨粗鬆症 肥満症 ビタミンD欠乏症 鉄欠乏性貧血 貧血 ビタミンB12欠乏症",
"呼吸器": "気管支喘息 咳喘息 慢性閉塞性肺疾患 肺気腫 慢性気管支炎 気管支拡張症 間質性肺炎 睡眠時無呼吸症候群 アレルギー性鼻炎 花粉症 慢性副鼻腔炎 慢性咳嗽",
"消化器": "逆流性食道炎 胃食道逆流症 慢性胃炎 萎縮性胃炎 胃潰瘍 十二指腸潰瘍 機能性ディスペプシア 過敏性腸症候群 潰瘍性大腸炎 クローン病 慢性便秘症 慢性肝炎 B型慢性肝炎 C型慢性肝炎 脂肪肝 非アルコール性脂肪性肝炎 肝硬変 胆石症 慢性膵炎 痔核",
"腎・泌尿器": "慢性腎臓病 慢性腎不全 腎性貧血 ネフローゼ症候群 IgA腎症 前立腺肥大症 過活動膀胱 神経因性膀胱 尿路結石症 間質性膀胱炎 腹圧性尿失禁",
"神経": "片頭痛 緊張型頭痛 群発頭痛 てんかん 陳旧性脳梗塞 脳梗塞後遺症 脳出血後遺症 パーキンソン病 本態性振戦 むずむず脚症候群 末梢神経障害 坐骨神経痛 三叉神経痛 帯状疱疹後神経痛 認知症 アルツハイマー型認知症 めまい症 良性発作性頭位めまい症 メニエール病 重症筋無力症 多発性硬化症",
"精神": "うつ病 双極性障害 統合失調症 不安障害 全般性不安障害 パニック障害 社交不安障害 強迫性障害 心的外傷後ストレス障害 適応障害 不眠症 注意欠如・多動症 自閉スペクトラム症 アルコール依存症 摂食障害 身体症状症",
"整形・リウマチ": "関節リウマチ 変形性膝関節症 変形性股関節症 変形性腰椎症 腰痛症 腰部脊柱管狭窄症 腰椎椎間板ヘルニア 頸椎症 頸椎椎間板ヘルニア 肩関節周囲炎 線維筋痛症 骨関節症 慢性疼痛 筋筋膜性疼痛症候群 痛風性関節炎 全身性エリテマトーデス シェーグレン症候群 強直性脊椎炎 リウマチ性多発筋痛症",
"皮膚": "アトピー性皮膚炎 湿疹 慢性蕁麻疹 乾癬 尋常性ざ瘡 脂漏性皮膚炎 皮膚そう痒症 白癬 爪白癬 単純疱疹 帯状疱疹 酒さ 円形脱毛症",
"眼・耳鼻": "緑内障 白内障 ドライアイ アレルギー性結膜炎 加齢黄斑変性 難聴 耳鳴症",
"婦人科": "月経困難症 子宮内膜症 子宮筋腫 月経前症候群 更年期障害 機能性子宮出血 過多月経 多嚢胞性卵巣症候群 不妊症",
"感染症・その他": "HIV感染症 結核 慢性前立腺炎 慢性疲労 高カリウム血症 低カリウム血症 低ナトリウム血症 前立腺癌 乳癌 大腸癌 胃癌 肺癌 甲状腺癌 悪性リンパ腫 白血病",
}
NAMES=[]
for k,v in CATS.items():
    for n in v.split():
        if n not in NAMES: NAMES.append(n)
from openpyxl.styles import Alignment, Font, PatternFill, Protection, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
SRC='/home/user/-/shindansho-excel/shindansho-shijisho.xlsx'
DST='/home/user/-/shindansho-excel/shindansho-shijisho_byomei-shisaku.xlsx'
wb=openpyxl.load_workbook(SRC); i=wb['入力']; m=wb['入力値']
# 病名一覧シート
ws=wb.create_sheet('病名一覧', index=wb.sheetnames.index('頻用薬'))
ws['A1']='病名一覧（試作・約200）：入力シートの病名欄の▼の候補。黄色い欄に書き足せます。'
ws['A2']='病名'; ws['B2']='分類'
r=3
for k,v in CATS.items():
    for n in v.split():
        ws.cell(r,1,n); ws.cell(r,2,k); r+=1
last=r-1
for rr in range(r, 401):
    c=ws.cell(rr,1); c.fill=PatternFill('solid',fgColor='FFFFFF99'); c.protection=Protection(locked=False)
ws.column_dimensions['A'].width=30; ws.column_dimensions['B'].width=16
ws['A2'].font=ws['B2'].font=Font(bold=True)
ws.protection.sheet=True
# 病名欄を8つに分ける
for mr in list(i.merged_cells.ranges):
    if str(mr)=='D18:P19': i.unmerge_cells('D18:P19')
blocks=['D18:F18','G18:I18','J18:L18','M18:P18','D19:F19','G19:I19','J19:L19','M19:P19']
base=copy.copy(i['D18']._style)
thin=Side(style='thin',color='FF808080')
for b in blocks:
    i.merge_cells(b)
    a=b.split(':')[0]; c=i[a]
    c._style=copy.copy(base); c.value=None
    c.alignment=Alignment(horizontal='left',vertical='center',wrap_text=True,shrink_to_fit=False)
    c.protection=Protection(locked=False); c.font=Font(name=c.font.name,size=11)
for rr in (18,19):
    for col in range(4,17):
        i.cell(rr,col).border=Border(left=thin,right=thin,top=thin,bottom=thin)
for a,ex in zip([b.split(':')[0] for b in blocks],['例：高血圧症','例：2型糖尿病','例：脂質異常症','例：気管支喘息','例：骨粗鬆症','例：不眠症','例：緑内障','例：花粉症']): i[a]=ex
i['A18']='病名（慢性疾患）\n▼で一覧から選ぶか入力\n（最大8つ。一覧にない病名も可）'
cells=[b.split(':')[0] for b in blocks]
# ▼の候補を絞り込む（薬品名と同じ：途中まで入れてEnter→もう一度▼で、その文字を含む病名だけが出る）
# 病名一覧シートの隠し列 J～Y に、欄ごとに「一致した数の累計」と「一致した病名」を作る
from openpyxl.utils import get_column_letter as L
for n,a in enumerate(cells):
    C=L(10+2*n); R=L(11+2*n)
    ws[f'{C}1']=f'=TRIM(入力!{a}&"")'
    ws[f'{C}2']=f'={C}400'
    ws[f'{R}1']=f'=OR({C}1="",LEFT({C}1,2)="例：",COUNTIF($A$3:$A$400,{C}1)>0,{C}2=0)'
    for rr in range(3,401):
        hit=f'IF(AND(${C}$1<>"",$A{rr}<>"",ISNUMBER(SEARCH(${C}$1,$A{rr}))),1,0)'
        ws[f'{C}{rr}']=('=' if rr==3 else f'={C}{rr-1}+')+hit
        ws[f'{R}{rr}']=f'=IF({rr-2}>${C}$2,"",INDEX($A$3:$A$400,MATCH({rr-2},${C}$3:${C}$400,0)))'
    for col in (C,R): ws.column_dimensions[col].hidden=True
    dv=DataValidation(type='list',formula1=f'IF(病名一覧!${R}$1,病名一覧!$A$3:$A$400,病名一覧!${R}$3:INDEX(病名一覧!${R}$3:${R}$400,病名一覧!${C}$2))',
        allow_blank=True,showErrorMessage=False,showInputMessage=True,promptTitle='病名',prompt='途中まで入れてEnter→▼で候補')
    dv.add(a); i.add_data_validation(dv)
# 8つをつなぐ（「例：」は除く）
def part(a): return f'IF(OR(TRIM({a}&"")="",LEFT({a}&"",2)="例："),"","、"&TRIM({a}&""))'
i['DQ18']='=MID('+'&'.join(part(a) for a in cells)+',2,999)'
i.column_dimensions['DQ'].hidden=True
for a in ('D18','X18'):
    m[a]=m[a].value.replace('入力!D18','入力!$DQ$18')
# 一覧にない病名を42行目で参考として知らせる
def unk(n,a): return f'IF(OR(TRIM({a}&"")="",LEFT({a}&"",2)="例：",COUNTIF(病名一覧!$A$3:$A$400,TRIM({a}&""))>0,病名一覧!{L(10+2*n)}2>0),"","「"&TRIM({a}&"")&"」")'
def cand(n,a): return f'IF(病名一覧!{L(11+2*n)}1,"","「"&TRIM({a}&"")&"」")'
i['DR18']='='+'&'.join(unk(n,a) for n,a in enumerate(cells))
i['DS18']='='+'&'.join(cand(n,a) for n,a in enumerate(cells))
i.column_dimensions['DS'].hidden=True
i.column_dimensions['DR'].hidden=True
i['A42']=i['A42'].value+'&IF(DR18="","","　ℹ 病名一覧にない病名："&DR18&"（そのままで可。書き間違いがないか確認）")&IF(DS18="","","　ℹ "&DS18&"は途中までの入力です。その欄の▼を押すと候補が出ます")'
i['A1']=i['A1'].value.replace('"【ベータ版】入力シート','"【病名一覧の試作】入力シート') if isinstance(i['A1'].value,str) else i['A1'].value
wb.save(DST); print('saved',last-2,'names')
wb.template = True
wb.save(DST.replace('.xlsx', '.xltx'))
print('テンプレート形式（.xltx）も作りました')
