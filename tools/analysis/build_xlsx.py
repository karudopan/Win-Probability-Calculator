"""検証ブック（あるけみすと_戦闘検証.xlsx）を作り直す"""
import json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as CL

OUT = '../out/あるけみすと_戦闘検証.xlsx'
F = lambda **k: Font(name='Arial', **k)
GRAY = PatternFill('solid', fgColor='F3F3F3')
BLUE = '0000FF'
NOTE = '666666'


def head(ws, r, vals):
    for i, v in enumerate(vals):
        c = ws.cell(r, i + 1, v)
        c.font = F(bold=True)
        c.fill = GRAY
        c.alignment = Alignment(wrap_text=True, vertical='top')


def note(ws, cell, text):
    ws[cell] = text
    ws[cell].font = F(italic=True, color=NOTE)


def finish_fonts(ws, r0, r1, c1):
    for row in ws.iter_rows(min_row=r0, max_row=r1, max_col=c1):
        for c in row:
            blue = c.font.color is not None and c.font.color.rgb == '000000FF'
            c.font = F(color=BLUE) if blue else F(bold=c.font.bold)


wb = Workbook()
M = wb.active; M.title = 'モデル式'
S = wb.create_sheet('比率別集計')
D = wb.create_sheet('ダメージ式')
V = wb.create_sheet('勝敗検証')
K = wb.create_sheet('スキル発動')
C = wb.create_sheet('キャラ')
L = wb.create_sheet('攻撃ログ')

# ---------------- 攻撃ログ
rows = json.load(open('../out/log_rows.json'))
head(L, 1, ['条件ID', '動画', '戦闘ID', 'ターン', '攻撃者', '対象', '種類', 'クリティカル', '結果', 'ダメージ', '対象撃破', 'HP検証', '動画内秒'])
for r in rows:
    L.append(r)
for row in L.iter_rows(min_row=2):
    for c in row:
        c.font = F()
L.freeze_panes = 'A2'
n = L.max_row
for col, w in zip('ABCDEFGHIJKLM', [7, 6, 8, 6, 12, 12, 15, 10, 14, 9, 9, 8, 8]):
    L.column_dimensions[col].width = w
rng = lambda col: f'攻撃ログ!${col}$2:${col}${n}'
A, AT, TG, KD, CR, RS, DM = rng('A'), rng('E'), rng('F'), rng('G'), rng('H'), rng('I'), rng('J')

# ---------------- キャラ
head(C, 1, ['キー', '条件ID', 'キャラ', 'HP', 'MP', 'STR', 'DEX', 'AGI', 'INT', 'VIT', 'LUK', 'スキル', '備考'])
chars = [
    ('C1', 'カルドパン', 120936, 2190, 1045, 4066, 15070, 4912, 3928, 5136, '双竜の躍動', '5万調整。ステ画面HP 120929、戦闘中 120936'),
    ('C2', 'カルドパン', 120936, 2190, 1045, 4066, 15070, 4912, 3928, 5136, '双竜の躍動', 'C1と同じ'),
    ('C2', 'アルミス', 7400, 5037, 4261, 7181, 10323, 13945, 7169, 4513, 'アースクエイク/メテオストライク/サガブレイズ/呪縛のオーラ/双竜の躍動', '5万調整'),
    ('C2', 'とりんご', 48, None, None, None, None, None, None, None, 'ペット', 'HP以外不明'),
    ('C3', 'カルドパン', 85263, 10303, 3748, 4500, 17142, 5516, 2192, 2812, '双竜の躍動', '装備変更後。戦闘中HP 85264'),
    ('C3', 'クマモコムシ', 80552, 2445, 14431, 3295, 13919, 3622, 1283, 2569, '双竜の躍動（通常攻撃2回を確認）', '回避・クリのメッセージがカスタム'),
    ('C3', 'べんべん', 104, None, None, None, None, None, None, None, 'ペット（クマモコムシ側）', '攻撃なし。HP以外不明'),
    ('C4', 'カルドパン', 85263, 10303, 3748, 4500, 17142, 5516, 2192, 2812, '双竜の躍動', 'C3と同じ装備。戦闘中HP 85264'),
    ('C4', 'ゆむにゃんい', 15584, 5844, 7575, 7359, 8441, 12770, 5411, 4545, '疾風迅雷（初行動のみ）', '通常攻撃は1回/ターン'),
    ('C5', 'カルドパン', 85263, 10303, 3748, 4500, 17142, 5516, 2192, 2812, '疾風迅雷→追撃の矢→フォーミュラーゼロ→ブレードジャグラー→ステラ・フィナーレ', 'スキル名は変更（アイシクルフェザー=追撃の矢、絢爛氷華=ステラ）'),
    ('C5', 'クマモコムシ', 80552, 2445, 14431, 3295, 13919, 3622, 1283, 2569, '疾風迅雷→追撃の矢→ステラ・フィナーレ→ブレードジャグラー→フォーミュラーゼロ', 'ぽよよんバウンド=追撃の矢、墜星のヒトデ=ステラ、カシャロットソナー=ブレード、クラーケンビート=FZ'),
]
for i, ch in enumerate(chars):
    r = i + 2
    C.cell(r, 1, f'=B{r}&"|"&C{r}').font = F()
    for j, v in enumerate(ch):
        C.cell(r, j + 2, v).font = F(color=BLUE) if j < 11 else F()
for col, w in zip('ABCDEFGHIJKLM', [18, 7, 12, 8, 7, 7, 7, 8, 8, 7, 7, 34, 40]):
    C.column_dimensions[col].width = w
note(C, 'A14', '青字はユーザー提供のステータス画面から入力。新しい対戦はこの表に行を追加し、「比率別集計」に組み合わせの行を追加します。')
st = lambda key, col: f'INDEX(キャラ!${col}:${col},MATCH({key},キャラ!$A:$A,0))'

# ---------------- モデル式（パラメータ）
M['A1'] = 'あるけみすと 戦闘モデル（暫定・第4版）'; M['A1'].font = F(bold=True, size=14)
note(M, 'A2', '青字の係数を変えると「比率別集計」「ダメージ式」の予測列が更新されます。シミュレーター（alchemist_sim.py）の PARAMS と同じ値です。')
head(M, 4, ['項目', '係数', '式', '根拠'])
params = [
    ('hit_k', 1.21, 'AGI回避を通過する確率 = hit_k × 攻撃DEX ÷ 防御AGI（上限100%）', '物理の非クリ7条件（C1〜C4）で当てはめ'),
    ('hit_k_crit', 2.40, 'クリティカル時の通過確率 = hit_k_crit × 攻撃DEX ÷ 防御AGI', 'クリ7条件で当てはめ（約2倍）'),
    ('hit_k_magic', 1.81, '魔法の通過確率 = hit_k_magic × 攻撃DEX ÷ 防御AGI', '3条件（メテオ/アース、フォーミュラーゼロ×2）。通常の1.5倍'),
    ('luk_evade_k', 0.0235, 'LUK回避 = k × 防御LUK ÷ 攻撃DEX（AGI判定より先に判定）', '7条件。AGIより先に判定する形の方が明確に合う'),
    ('vit_block_k', 0.0227, 'VIT防御 = k × 防御VIT ÷ 攻撃DEX（LUK回避の後、AGI判定より先）', '攻撃側STRとは無関係（C3で確認）'),
    ('crit_base', 0.0815, 'クリ率 = crit_base × (攻撃LUK ÷ 防御LUK)^crit_exp（上限50%）', 'LUK比0.62〜1.62の7条件'),
    ('crit_exp', 0.84, '（上の指数。1でもほぼ同じ当てはまり）', ''),
    ('crit_atk_lo', 0.5, 'クリダメージ = 攻撃値×倍率×U(crit_atk_lo,1) + 攻撃値×2×倍率^crit_skill_exp − VIT×U(crit_def_lo, crit_def_hi)', '通常攻撃のクリ7条件に一致'),
    ('crit_def_lo', 0.325, '（上の防御の乱数下限）', ''),
    ('crit_def_hi', 0.65, '（上の防御の乱数上限）', ''),
    ('crit_skill_exp', 0.32, '倍率つきスキルのクリ追加分の効き方', '疾風迅雷・追撃の矢・ステラのクリ117件'),
    ('agi_exp', 0.6, '行動ゲージ：毎回 AGI^agi_exp × U(0,1) を加算', 'AGI比1.0〜2.03の4条件'),
    ('gauge_k', 0.7, '行動するゲージ量 = 速い側の1回分 × gauge_k（余りは持ち越し）', '連続行動の頻度に合わせた値'),
]
for i, (k, v, f, why) in enumerate(params):
    r = 5 + i
    M.cell(r, 1, k); M.cell(r, 2, v).font = F(color=BLUE); M.cell(r, 3, f); M.cell(r, 4, why)
finish_fonts(M, 5, 4 + len(params), 4)
for col, w in zip('ABCD', [14, 8, 70, 42]):
    M.column_dimensions[col].width = w
P = {k: f'モデル式!$B${5 + i}' for i, (k, *_) in enumerate(params)}
r = 6 + len(params)
M.cell(r, 1, '確定している式（参考）').font = F(bold=True)
for j, t in enumerate([
    '通常ダメージ（物理）= 攻撃値×U(0.66,1) − 防御VIT×U(0.5,1)。0以下なら0〜2のランダム',
    '魔法ダメージ = INT×倍率×U(0.5,1) − (防御INT×U(0.5,1) + 防御VIT×0.15)（メテオ2.05・アース2.9で一致）',
    'サガブレイズ：通常攻撃の攻撃値がINTになる（通常・クリとも一致）',
    '判定の順番：クリティカル判定 → LUK回避 → VIT防御 → AGI回避 → ダメージ',
    '疾風迅雷：STR×2.0で2回攻撃（C4・C5）。追撃の矢：STR×2.2で2回（C5）',
    'ステラ・フィナーレ：STR×1.9、回数＝それまでに使った攻撃スキルの種類数＋1（2回目以降は自身も数える）（C5）',
    'フォーミュラーゼロ：倍率1.6で3回、毎回 物理（STR）と魔法（INT）の計算の高い方。命中は魔法、クリなし（C5）',
    'ブレードジャグラー：(STR×0.77×U(0.66,1) + DEX×0.66) × (1 − 0.08×(段−1)) − VIT×U(0.5,1)、3〜5回（C5）',
    'スキルを使っても行動順は変わらない（C5の行動割合52.7%＝スキルなしのC3 53.7%と同じ）',
    '「傷を与えられなかった」は回避ではなく命中（ダメージ0〜2）',
]):
    M.cell(r + 1 + j, 1, t).font = F()

# ---------------- 比率別集計
S['A1'] = '組み合わせ別の発生率（観測と予測）'; S['A1'].font = F(bold=True, size=14)
note(S, 'A2', 'A〜D列（青字）の組み合わせごとに「攻撃ログ」を数えます。［ ］は95%信頼区間（ウィルソン法）。予測はモデル式シートの係数から計算。')
S['A3'] = 'z（95%）'; S['B3'] = 1.96; S['B3'].font = F(color=BLUE)
hdr = ['条件ID', '攻撃者', '対象', '種類', '攻撃数', 'DEX÷AGI', 'LUK比（攻÷防）',
       'クリ率 観測', '［下限', '上限］', 'クリ率 予測',
       '非クリ数', 'AGI回避 観測', '［下限', '上限］', 'AGI回避 予測',
       'クリ時AGI回避 観測', '［下限', '上限］', 'クリ時AGI回避 予測',
       'LUK回避 観測', 'VIT防御 観測', 'クリ数', 'AGI回避数', 'LUK回避数', 'VIT防御数', 'クリ時AGI回避数', 'LUK回避 予測', 'VIT防御 予測']
head(S, 5, hdr)
combos = [('C1', 'カルドパン', 'カルドパン', '通常'), ('C2', 'カルドパン', 'アルミス', '通常'),
          ('C2', 'アルミス', 'カルドパン', '通常'), ('C2', 'アルミス', 'カルドパン', 'メテオストライク'),
          ('C2', 'アルミス', 'カルドパン', 'アースクエイク'), ('C3', 'カルドパン', 'クマモコムシ', '通常'),
          ('C3', 'クマモコムシ', 'カルドパン', '通常'), ('C4', 'カルドパン', 'ゆむにゃんい', '通常'),
          ('C4', 'ゆむにゃんい', 'カルドパン', '通常'), ('C4', 'ゆむにゃんい', 'カルドパン', '疾風迅雷'),
          ('C5', 'カルドパン', 'クマモコムシ', '疾風迅雷'), ('C5', 'カルドパン', 'クマモコムシ', '追撃の矢'),
          ('C5', 'カルドパン', 'クマモコムシ', 'フォーミュラーゼロ'), ('C5', 'カルドパン', 'クマモコムシ', 'ブレードジャグラー'),
          ('C5', 'カルドパン', 'クマモコムシ', 'ステラ・フィナーレ'), ('C5', 'カルドパン', 'クマモコムシ', '通常'),
          ('C5', 'クマモコムシ', 'カルドパン', '疾風迅雷'), ('C5', 'クマモコムシ', 'カルドパン', '追撃の矢'),
          ('C5', 'クマモコムシ', 'カルドパン', 'フォーミュラーゼロ'), ('C5', 'クマモコムシ', 'カルドパン', 'ブレードジャグラー'),
          ('C5', 'クマモコムシ', 'カルドパン', 'ステラ・フィナーレ'), ('C5', 'クマモコムシ', 'カルドパン', '通常'),
          ('C2', 'カルドパン', 'とりんご', '通常'), ('C3', 'カルドパン', 'べんべん', '通常')]


def wil(k, nn, c1, c2, r):
    S[f'{c1}{r}'] = f'=IF({nn}=0,"",({k}/{nn}+$B$3^2/(2*{nn})-$B$3*SQRT(({k}/{nn})*(1-{k}/{nn})/{nn}+$B$3^2/(4*{nn}^2)))/(1+$B$3^2/{nn}))'
    S[f'{c2}{r}'] = f'=IF({nn}=0,"",({k}/{nn}+$B$3^2/(2*{nn})+$B$3*SQRT(({k}/{nn})*(1-{k}/{nn})/{nn}+$B$3^2/(4*{nn}^2)))/(1+$B$3^2/{nn}))'


for i, cb in enumerate(combos):
    r = 6 + i
    for j, v in enumerate(cb):
        S.cell(r, j + 1, v).font = F(color=BLUE)
    base = f'{A},$A{r},{AT},$B{r},{TG},$C{r},{KD},$D{r}'
    cnt = lambda *c: 'COUNTIFS(' + ','.join([base] + list(c)) + ')'
    ka, kd = f'$A{r}&"|"&$B{r}', f'$A{r}&"|"&$C{r}'
    magic = f'OR($D{r}="メテオストライク",$D{r}="アースクエイク",$D{r}="フォーミュラーゼロ")'
    pl = f'IF({magic},0,MIN(0.3,{P["luk_evade_k"]}*{st(kd, "K")}/{st(ka, "G")}))'
    pv = f'IF({magic},0,MIN(0.3,{P["vit_block_k"]}*{st(kd, "J")}/{st(ka, "G")}))'
    S[f'E{r}'] = '=' + cnt()
    S[f'F{r}'] = f'=IFERROR({st(ka, "G")}/{st(kd, "H")},"")'
    S[f'G{r}'] = f'=IFERROR({st(ka, "K")}/{st(kd, "K")},"")'
    S[f'W{r}'] = '=' + cnt(CR, 'TRUE')
    S[f'H{r}'] = f'=IF(E{r}=0,"",W{r}/E{r})'; wil(f'W{r}', f'E{r}', 'I', 'J', r)
    S[f'K{r}'] = f'=IF({magic},0,IFERROR(MIN(0.5,{P["crit_base"]}*G{r}^{P["crit_exp"]}),""))'
    S[f'L{r}'] = '=' + cnt(CR, 'FALSE')
    S[f'X{r}'] = '=' + cnt(CR, 'FALSE', RS, '"回避(AGI)"')
    S[f'Y{r}'] = '=' + cnt(CR, 'FALSE', RS, '"回避(LUK)"')
    S[f'Z{r}'] = '=' + cnt(CR, 'FALSE', RS, '"防御(VIT)"')
    S[f'AA{r}'] = '=' + cnt(CR, 'TRUE', RS, '"回避(AGI)"')
    S[f'M{r}'] = f'=IF(L{r}=0,"",X{r}/L{r})'; wil(f'X{r}', f'L{r}', 'N', 'O', r)
    S[f'P{r}'] = f'=IFERROR((1-{pl})*(1-{pv})*MAX(0,1-IF({magic},{P["hit_k_magic"]},{P["hit_k"]})*F{r}),"")'
    S[f'Q{r}'] = f'=IF(W{r}=0,"",AA{r}/W{r})'; wil(f'AA{r}', f'W{r}', 'R', 'S', r)
    S[f'T{r}'] = f'=IF({magic},"",IFERROR((1-{pl})*(1-{pv})*MAX(0,1-{P["hit_k_crit"]}*F{r}),""))'
    S[f'U{r}'] = f'=IFERROR(Y{r}/L{r},"")'
    S[f'V{r}'] = f'=IFERROR(Z{r}/L{r},"")'
    S[f'AB{r}'] = f'=IFERROR({pl},"")'
    S[f'AC{r}'] = f'=IFERROR((1-{pl})*{pv},"")'
    for col in ['H','I','J','K','M','N','O','P','Q','R','S','T','U','V','AB','AC']:
        S[f'{col}{r}'].number_format = '0.0%'
    for col in 'FG':
        S[f'{col}{r}'].number_format = '0.000'
finish_fonts(S, 6, 5 + len(combos), 29)
note(S, f'A{7 + len(combos)}', 'ペット（とりんご・べんべん）はステータス不明のため比率・予測は空欄。ペット相手のクリ率は約50%（上限）で一致。')
widths = [7, 12, 12, 15, 7, 8, 9, 8, 7, 7, 8, 7, 8, 7, 7, 8, 9, 7, 7, 9, 9, 9, 6, 7, 7, 7, 8, 9, 9]
for i, w in enumerate(widths):
    S.column_dimensions[CL(i + 1)].width = w
S.row_dimensions[5].height = 48
S.freeze_panes = 'E6'

# ---------------- ダメージ式
D['A1'] = 'ダメージ式の検証（予測と観測）'; D['A1'].font = F(bold=True, size=14)
note(D, 'A2', '予測の最小・平均・最大はモデル式とキャラ表から計算（乱数の両端・平均）。観測は攻撃ログから集計（3以上のダメージのみ）。')
head(D, 4, ['ケース', '式', '倍率', '種類', '攻撃側キー', '防御側キー', '予測 最小', '予測 平均', '予測 最大', '観測 件数', '観測 最小', '観測 平均', '観測 最大', '判定'])
cases = [
    ('通常 C1 自→ミラー', '攻撃STR×U(.66,1) − VIT×U(.5,1)', 1.0, '物理', 'C1|カルドパン', 'C1|カルドパン', 'カルドパン', 'カルドパン', '通常', 'FALSE', '計算値はほぼ0以下（0〜2）'),
    ('通常 C3 自→クマモコムシ', '攻撃STR×U(.66,1) − VIT×U(.5,1)', 1.0, '物理', 'C3|カルドパン', 'C3|クマモコムシ', 'カルドパン', 'クマモコムシ', '通常', 'FALSE', '一致'),
    ('通常 C3 クマモコムシ→自', '攻撃STR×U(.66,1) − VIT×U(.5,1)', 1.0, '物理', 'C3|クマモコムシ', 'C3|カルドパン', 'クマモコムシ', 'カルドパン', '通常', 'FALSE', '一致'),
    ('通常 C2 アルミス→自（サガブレイズ）', '攻撃INT×U(.66,1) − VIT×U(.5,1)', 1.0, '物理INT', 'C2|アルミス', 'C2|カルドパン', 'アルミス', 'カルドパン', '通常', 'FALSE', '一致'),
    ('メテオストライク C2', 'INT×倍率×U(.5,1) − (防御INT×U(.5,1)+防御VIT×0.15)', 2.05, '魔法', 'C2|アルミス', 'C2|カルドパン', 'アルミス', 'カルドパン', 'メテオストライク', 'FALSE', 'wikiの2.05と一致'),
    ('アースクエイク C2', 'INT×倍率×U(.5,1) − (防御INT×U(.5,1)+防御VIT×0.15)', 2.9, '魔法', 'C2|アルミス', 'C2|カルドパン', 'アルミス', 'カルドパン', 'アースクエイク', 'FALSE', 'wikiの2.9と一致'),
    ('クリ C1 自→ミラー', '攻撃値×U(.5,1) + 攻撃値×2 − VIT×U(.325,.65)', 1.0, 'クリ', 'C1|カルドパン', 'C1|カルドパン', 'カルドパン', 'カルドパン', '通常', 'TRUE', '一致'),
    ('クリ C3 自→クマモコムシ', '同上', 1.0, 'クリ', 'C3|カルドパン', 'C3|クマモコムシ', 'カルドパン', 'クマモコムシ', '通常', 'TRUE', '一致'),
    ('クリ C3 クマモコムシ→自', '同上', 1.0, 'クリ', 'C3|クマモコムシ', 'C3|カルドパン', 'クマモコムシ', 'カルドパン', '通常', 'TRUE', '一致'),
    ('クリ C2 アルミス→自（サガブレイズ）', '同上（攻撃値=INT）', 1.0, 'クリINT', 'C2|アルミス', 'C2|カルドパン', 'アルミス', 'カルドパン', '通常', 'TRUE', '一致'),
    ('通常 C4 ゆむにゃんい→自', '攻撃STR×U(.66,1) − VIT×U(.5,1)', 1.0, '物理', 'C4|ゆむにゃんい', 'C4|カルドパン', 'ゆむにゃんい', 'カルドパン', '通常', 'FALSE', '一致'),
    ('通常 C4 自→ゆむにゃんい', '攻撃STR×U(.66,1) − VIT×U(.5,1)', 1.0, '物理', 'C4|カルドパン', 'C4|ゆむにゃんい', 'カルドパン', 'ゆむにゃんい', '通常', 'FALSE', '大半は0〜2（3以上のみ集計）'),
    ('クリ C4 自→ゆむにゃんい', '攻撃値×U(.5,1) + 攻撃値×2 − VIT×U(.325,.65)', 1.0, 'クリ', 'C4|カルドパン', 'C4|ゆむにゃんい', 'カルドパン', 'ゆむにゃんい', '通常', 'TRUE', '一致'),
    ('クリ C4 ゆむにゃんい→自', '同上', 1.0, 'クリ', 'C4|ゆむにゃんい', 'C4|カルドパン', 'ゆむにゃんい', 'カルドパン', '通常', 'TRUE', '一致'),
    ('疾風迅雷 C4（非クリ）', '攻撃STR×倍率×U(.66,1) − VIT×U(.5,1)', 2.0, '物理', 'C4|ゆむにゃんい', 'C4|カルドパン', 'ゆむにゃんい', 'カルドパン', '疾風迅雷', 'FALSE', 'wikiの2.0と一致'),
    ('疾風迅雷 C4（クリ）', '攻撃値×倍率×U(.5,1) + 攻撃値×2×倍率^0.32 − VIT×U(.325,.65)', 2.0, 'クリ', 'C4|ゆむにゃんい', 'C4|カルドパン', 'ゆむにゃんい', 'カルドパン', '疾風迅雷', 'TRUE', '一致'),
    ('追撃の矢 C5 自→クマモ', '攻撃STR×倍率×U(.66,1) − VIT×U(.5,1)', 2.2, '物理', 'C5|カルドパン', 'C5|クマモコムシ', 'カルドパン', 'クマモコムシ', '追撃の矢', 'FALSE', 'wikiの2.2と一致'),
    ('追撃の矢 C5 クマモ→自', '同上', 2.2, '物理', 'C5|クマモコムシ', 'C5|カルドパン', 'クマモコムシ', 'カルドパン', '追撃の矢', 'FALSE', '一致'),
    ('疾風迅雷 C5 自→クマモ', '同上', 2.0, '物理', 'C5|カルドパン', 'C5|クマモコムシ', 'カルドパン', 'クマモコムシ', '疾風迅雷', 'FALSE', '一致'),
    ('疾風迅雷 C5 クマモ→自', '同上', 2.0, '物理', 'C5|クマモコムシ', 'C5|カルドパン', 'クマモコムシ', 'カルドパン', '疾風迅雷', 'FALSE', '一致'),
    ('ステラ・フィナーレ C5 自→クマモ', '同上', 1.9, '物理', 'C5|カルドパン', 'C5|クマモコムシ', 'カルドパン', 'クマモコムシ', 'ステラ・フィナーレ', 'FALSE', 'wikiの1.9と一致'),
    ('ステラ・フィナーレ C5 クマモ→自', '同上', 1.9, '物理', 'C5|クマモコムシ', 'C5|カルドパン', 'クマモコムシ', 'カルドパン', 'ステラ・フィナーレ', 'FALSE', '一致'),
    ('フォーミュラーゼロ C5 クマモ→自', '物理側：攻撃STR×倍率×U(.66,1) − VIT×U(.5,1)（魔法側より大きい）', 1.6, '物理', 'C5|クマモコムシ', 'C5|カルドパン', 'クマモコムシ', 'カルドパン', 'フォーミュラーゼロ', 'FALSE', '一致。自分側は物理と魔法の高い方（予測平均4,497／観測4,564）'),
    ('追撃の矢 C5 クマモ→自（クリ）', '攻撃値×倍率×U(.5,1) + 攻撃値×2×倍率^0.32 − VIT×U(.325,.65)', 2.2, 'クリ', 'C5|クマモコムシ', 'C5|カルドパン', 'クマモコムシ', 'カルドパン', '追撃の矢', 'TRUE', '一致'),
    ('疾風迅雷 C5 自→クマモ（クリ）', '同上', 2.0, 'クリ', 'C5|カルドパン', 'C5|クマモコムシ', 'カルドパン', 'クマモコムシ', '疾風迅雷', 'TRUE', '一致'),
    ('ステラ・フィナーレ C5 自→クマモ（クリ）', '同上', 1.9, 'クリ', 'C5|カルドパン', 'C5|クマモコムシ', 'カルドパン', 'クマモコムシ', 'ステラ・フィナーレ', 'TRUE', '一致'),
]
for i, cs in enumerate(cases):
    r = 5 + i
    name, frm, k, kind, ka, kd, att, tgt, kd2, crit, memo = cs
    D[f'A{r}'] = name; D[f'B{r}'] = frm; D[f'C{r}'] = k; D[f'D{r}'] = kind; D[f'E{r}'] = ka; D[f'F{r}'] = kd; D[f'N{r}'] = memo
    D[f'C{r}'].font = F(color=BLUE)
    a = lambda col: st(f'$E{r}', col)
    d = lambda col: st(f'$F{r}', col)
    atk = a('I') if 'INT' in kind or kind == '魔法' else a('F')
    if kind == '魔法':
        D[f'G{r}'] = f'={atk}*C{r}*0.5-({d("I")}+{d("J")}*0.15)'
        D[f'H{r}'] = f'={atk}*C{r}*0.75-({d("I")}*0.75+{d("J")}*0.15)'
        D[f'I{r}'] = f'={atk}*C{r}-({d("I")}*0.5+{d("J")}*0.15)'
    elif kind.startswith('物理'):
        D[f'G{r}'] = f'={atk}*C{r}*0.66-{d("J")}'
        D[f'H{r}'] = f'={atk}*C{r}*0.83-{d("J")}*0.75'
        D[f'I{r}'] = f'={atk}*C{r}-{d("J")}*0.5'
    else:
        lo, dlo, dhi, ce = P['crit_atk_lo'], P['crit_def_lo'], P['crit_def_hi'], P['crit_skill_exp']
        bonus = f'{atk}*2*C{r}^{ce}'
        D[f'G{r}'] = f'={atk}*C{r}*{lo}+{bonus}-{d("J")}*{dhi}'
        D[f'H{r}'] = f'={atk}*C{r}*({lo}+1)/2+{bonus}-{d("J")}*({dlo}+{dhi})/2'
        D[f'I{r}'] = f'={atk}*C{r}+{bonus}-{d("J")}*{dlo}'
    cond = f'{A},LEFT($E{r},2),{AT},"{att}",{TG},"{tgt}",{KD},"{kd2}",{CR},{crit},{RS},"命中"'
    D[f'J{r}'] = f'=COUNTIFS({cond},{DM},">2")'
    D[f'K{r}'] = f'=IFERROR(_xlfn.MINIFS({DM},{cond},{DM},">2"),"")'
    D[f'L{r}'] = f'=IFERROR(AVERAGEIFS({DM},{cond},{DM},">2"),"")'
    D[f'M{r}'] = f'=IFERROR(_xlfn.MAXIFS({DM},{cond},{DM},">2"),"")'
    for col in 'GHIKLM':
        D[f'{col}{r}'].number_format = '#,##0'
finish_fonts(D, 5, 4 + len(cases), 14)
for row in D.iter_rows(min_row=5, max_row=4 + len(cases), max_col=14):
    for c in row:
        c.alignment = Alignment(wrap_text=True, vertical='top')
r = 6 + len(cases)
D.cell(r, 1, '補足').font = F(bold=True)
for j, t in enumerate([
    '予測の最小・最大が負のときは、実際のダメージは0〜2になります（C1通常、C2 自→アルミスのクリ）。',
    '倍率つきスキルのクリ（疾風迅雷）は、追加分が「攻撃値×2×倍率」ほどは増えず、倍率^0.36倍（倍率2.0で約1.29倍）で一致。件数が少なく暫定。',
    '旧モデル（クリ時の防御0.7倍）はC3で外れたため廃止。新しい式（防御×0.325〜0.65、攻撃の乱数0.5〜1）は5条件すべてに一致。',
    'クマモコムシのクリ表示は「テンタクリティカル」「遺物が赤く閃く」の2種類で、ダメージに差はありません（表示の違いのみ）。',
]):
    D.cell(r + 1 + j, 1, t).font = F(color=NOTE)
for col, w in zip('ABCDEFGHIJKLMN', [30, 44, 7, 8, 16, 16, 10, 10, 10, 8, 10, 10, 10, 26]):
    D.column_dimensions[col].width = w

# ---------------- 勝敗検証（シミュレーター結果は Python で計算した値）
V['A1'] = 'シミュレーターの検証（勝敗と決着ターン）'; V['A1'].font = F(bold=True, size=14)
note(V, 'A2', '観測は動画から読み取った戦闘、予測は alchemist_sim.py（第4版）で各数千回の対戦を計算した値。予測値は計算結果の転記です。')
head(V, 4, ['条件', '組み合わせ', '観測 戦闘数', '観測 自分の勝ち', '観測 勝率', '予測 勝率', '観測 決着ターン平均', '予測 決着ターン平均', '備考'])
VO = json.load(open('validate_out.json'))
vrows = [
    ('C1', 'カルドパン 対 カルドパン（ミラー）', 18, None, None, None, 100, round(VO['C1']['turns'], 1), f"全戦100ターン。100ターン時点のHP減少：観測 4,504／予測 {VO['C1']['hploss']:,.0f}"),
    ('C2', 'カルドパン 対 アルミス', 87, 0, None, VO['C2']['win'], 9.4, round(VO['C2']['turns'], 1), 'アルミス全勝'),
    ('C3', 'カルドパン 対 クマモコムシ', 68, 5, None, VO['C3']['win'], 29.4, round(VO['C3']['turns'], 1), '最後のターンを読めた68戦'),
    ('C4', 'カルドパン 対 ゆむにゃんい', 78, 55, None, VO['C4']['win'], 28.1, round(VO['C4']['turns'], 1), '最後のターンを読めた78戦。100ターン到達なし'),
    ('C5', 'カルドパン 対 クマモコムシ（スキルあり）', 97, 20, None, VO['C5']['win'], 14.5, round(VO['C5']['turns'], 1), '両者5スキル。最後のターンを読めた97戦'),
]
for i, vr in enumerate(vrows):
    r = 5 + i
    for j, v in enumerate(vr):
        V.cell(r, j + 1, v)
    if vr[3] is not None:
        V[f'E{r}'] = f'=D{r}/C{r}'
    for col in 'EF':
        V[f'{col}{r}'].number_format = '0.0%'
    for col in 'CDFGH':
        V[f'{col}{r}'].font = F(color=BLUE)
finish_fonts(V, 5, 9, 9)
for col, w in zip('ABCDEFGHI', [6, 30, 10, 12, 10, 10, 14, 14, 52]):
    V.column_dimensions[col].width = w

# ---------------- スキル発動（C2）
K['A1'] = 'スキル発動率（C2・C4・C5）'; K['A1'].font = F(bold=True, size=14)
note(K, 'A2', '行動順から数えた件数（青字）。アースクエイクは1回成功するまで試行し、その後はメテオストライクを繰り返す流れで判定。')
head(K, 4, ['スキル', '成功', '試行', '発動率', '［下限', '上限］', 'wiki記載', '1回あたりの攻撃回数'])
for i, (s, k, nn, w, h) in enumerate([('アースクエイク', 87, 112, 0.80, '1'), ('メテオストライク', 159, 258, 0.60, '3回:40／4回:18／5回:24（平均3.8）'), ('疾風迅雷（C4・初行動）', 74, 77, 0.95, '2回（STR×2.0）'),
        ('疾風迅雷（C5）', 314, 327, 0.95, '2回（STR×2.0）'), ('追撃の矢（C5）', 276, 309, 0.90, '2回（STR×2.2）'),
        ('フォーミュラーゼロ（C5）', 194, 274, 0.75, '3回（倍率1.6・物理と魔法の高い方）'), ('ブレードジャグラー（C5）', 190, 246, 0.80, '3回:68／4回:46／5回:63'),
        ('ステラ・フィナーレ（C5）', 191, 236, 0.80, '使用済み攻撃スキル種類数＋1回')]):
    r = 5 + i
    K[f'A{r}'] = s; K[f'B{r}'] = k; K[f'C{r}'] = nn; K[f'G{r}'] = w; K[f'H{r}'] = h
    K[f'B{r}'].font = F(color=BLUE); K[f'C{r}'].font = F(color=BLUE)
    K[f'D{r}'] = f'=B{r}/C{r}'
    K[f'E{r}'] = f'=(D{r}+1.96^2/(2*C{r})-1.96*SQRT(D{r}*(1-D{r})/C{r}+1.96^2/(4*C{r}^2)))/(1+1.96^2/C{r})'
    K[f'F{r}'] = f'=(D{r}+1.96^2/(2*C{r})+1.96*SQRT(D{r}*(1-D{r})/C{r}+1.96^2/(4*C{r}^2)))/(1+1.96^2/C{r})'
    for col in 'DEFG':
        K[f'{col}{r}'].number_format = '0.0%'
finish_fonts(K, 5, 12, 8)
for col, w in zip('ABCDEFGH', [18, 7, 7, 9, 8, 8, 9, 40]):
    K.column_dimensions[col].width = w

T = wb.create_sheet('行動順', 4)
T['A1'] = '行動順（観測と予測）'; T['A1'].font = F(bold=True, size=14)
note(T, 'A2', '「自分」は各条件でAGIが高い側（カルドパン）。予測は alchemist_sim.py の行動ゲージ（AGI^0.6、閾値0.7）で計算した値の転記。')
head(T, 4, ['条件', 'AGI比', '自分の行動割合 観測', '予測', '自分→自分 観測', '予測', '相手→相手 観測', '予測', '初手が自分 観測', '予測', '初手の戦闘数'])
TP = json.load(open('turn_pred.json'))
TP['C5'] = dict(TP['C3'], obs=dict(share=0.527, LL=0.350, RR=0.274, first=0.635), nfirst=96)
for i, key in enumerate(['C1', 'C3', 'C5', 'C2', 'C4']):
    r = 5 + i; t = TP[key]; o = t['obs']; p = t['pred']
    vals = [key, round(t['ratio'], 3), o['share'], p['share'], o['LL'], p['LL'], o['RR'], p['RR'], o['first'], p['first'], t['nfirst']]
    for j, v in enumerate(vals):
        c = T.cell(r, j + 1, v); c.font = F(color=BLUE) if j >= 2 else F()
        if 2 <= j <= 9: c.number_format = '0.0%'
T['A11'] = 'C5はC3と同じステータスでスキルあり。行動割合・連続行動・初手ともC3（スキルなし）と差はなし。'
T['A11'].font = F(color=NOTE)
T['A12'] = 'スキル使用の影響：直後に同じ側が続けて動く確率は、C2 19.0%／19.3%、C4 14.3%／15.7%、C5 自分 35.1%／34.7%・相手 26.6%／31.3%（スキル後／通常攻撃後）。差は見られない。'
T['A12'].font = F(color=NOTE)
for col, w in zip('ABCDEFGHIJK', [6, 8, 12, 8, 12, 8, 12, 8, 12, 8, 10]):
    T.column_dimensions[col].width = w
T.row_dimensions[4].height = 32

wb.save(OUT)
print('saved', n - 1, 'log rows')
