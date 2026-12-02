import json, re, collections
def make_nm(names):
    def nm(s):
        best=None;bs=0
        for n in names:
            sc=sum(ch in s for ch in n)/len(n)
            if sc>bs: best,bs=n,sc
        return best if bs>=0.6 else None
    return nm
# 防御側メッセージ（既定＋クマモコムシのカスタム）
EV_AGI=('ひらり','ひれ','当たり判定')
EV_LUK=('運良','触手で','受け止め')
EV_VIT=('肉体','弾き返','泡を','纏い','防いだ')
EV_PH=('クローン',)
CRIT1=('クリティ','リティカ','急所')      # 既定・テンタクリティカル
CRIT2=('遺物','閃く','赤く')             # クマモコムシの2種類目
SKILLNAMES={'疾風':'疾風迅雷','迅雷':'疾風迅雷','メテオ':'メテオストライク','アース':'アースクエイク','追撃':'追撃の矢','ステラ':'ステラ・フィナーレ','狂鬼':'狂鬼乱武',
  # C5 のリネーム（ユーザー提供：（）内が実スキル）
  'フォーミュ':'フォーミュラーゼロ','ミュラー':'フォーミュラーゼロ','ブレード':'ブレードジャグラー','ジャグラ':'ブレードジャグラー',
  'アイシクル':'追撃の矢','フェザー':'追撃の矢','よよん':'追撃の矢','バウンド':'追撃の矢','パウンド':'追撃の矢',
  'クラーケン':'フォーミュラーゼロ','ヒトデ':'ステラ・フィナーレ','絢':'ステラ・フィナーレ','氷華':'ステラ・フィナーレ','水華':'ステラ・フィナーレ',
  'カシャロ':'ブレードジャグラー','ソナー':'ブレードジャグラー'}
def parse(T,names):
    nm=make_nm(names); evs=[]; cur=None; unk=[]; skill=None; skills=[]
    actor=names[0] if T.get('actor')=='L' else names[1]; other=names[1] if T.get('actor')=='L' else names[0]
    for l in T['lines']:
        s=l['t']; red=l['red']
        if '発動' in s:
            m3=re.search(r'「(.+?)」',s)
            sk=next((v for k,v in SKILLNAMES.items() if k in s),None) or (m3.group(1) if m3 else '不明スキル')
            skill=sk; skills.append(sk); cur=None; continue
        if '魔法で攻' in s or ('魔法' in s and '攻撃した' in s):
            t=nm(s.split('に魔法')[0]) or other
            cur={'att':actor,'tgt':t,'kind':skill or '魔法?','magic':True,'crit':False,'crit_type':None,'res':None,'dmg':None,'dead':False}; evs.append(cur); continue
        mm=re.search(r'(.+?)は(.+?)を攻',s)
        if mm and 'しかし' not in s:
            a=nm(mm.group(1)); t=nm(mm.group(2))
            cur={'att':a,'tgt':t,'kind':skill or '通常','crit':False,'crit_type':None,'res':None,'dmg':None,'dead':False}; evs.append(cur); continue
        if cur is None and skill: continue  # スキルの演出文
        if cur is None: unk.append(s); continue
        if '倒れ' in s: cur['dead']=True
        c2=any(w in s for w in CRIT2); c1=any(w in s for w in CRIT1)
        if c1 or c2:
            cur['crit']=True; cur['crit_type']='遺物' if c2 else ('テンタ' if 'テンタ' in s else '通常表記')
            if isinstance(red,int): cur['dmg']=red; cur['res']='hit'
        if any(w in s for w in EV_AGI): cur['res']='evade_agi'
        elif any(w in s for w in EV_LUK): cur['res']='evade_luk'
        elif any(w in s for w in EV_VIT): cur['res']='evade_vit'
        elif any(w in s for w in EV_PH): cur['res']='evade_phantom'
        elif '傷を与え' in s or '与えられ' in s: cur['res']='zero'; cur['dmg']=0
        elif 'メージ' in s or 'ダメ' in s or 'タメ' in s:
            if isinstance(red,int): cur['dmg']=red
            elif cur['dmg'] is None:
                m2=re.match(r'(\d+)',s); cur['dmg']=int(m2.group(1)) if m2 else None
            if cur['res'] is None: cur['res']='hit'
        elif not (c1 or c2) and not cur['dead'] and not any(w in s for w in ('もう一度','敗北','勝利','タコパンチ','えいっ')): unk.append(s)
    return evs,unk,skills
