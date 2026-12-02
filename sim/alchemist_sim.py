"""あるけみすと 個人戦 勝率シミュレーター（第5版・暫定モデル）

使い方:
    python alchemist_sim.py entrants.json [--n 20000] [--matrix] [--json out.json]
    entrants.json は出場者8人のリスト（番号順）。形式は data/tournaments/ のファイルを参照。

第5版の変更点（2026/12 個人戦の予想で追加）
- 100ターン経過時は番号が若い方（battle の f1）が負け（ユーザー確認）。PARAMS["timeout_rule"]
- ファイアボール・精神統一・バトルクライ・スピードブースト・射撃精度アップ・シャドウステップ・
  一騎当千・ラストスタンド・回復の風・シュートザダイスを追加（wiki の値のまま・動画未検証）
- 魔法スキルのランダムクリ（rand_crit）に対応、上位職の職業補正を追加、未実装スキルは警告して効果なし扱い

測定値（動画検証 C1〜C5、攻撃約16,300回）と wiki の値を組み合わせた暫定モデル。
不確かな前提は PARAMS にまとめてあり、検証が進んだら差し替える。

第4版の変更点（C5：スキルありのクマモコムシ戦で検証）
- ブレードジャグラーを追加：(STR×0.77×U(.66,1)+DEX×0.66)×(1−0.08×段)−VIT×U(.5,1)、3〜5回
- 魔法の命中係数 1.81（通常の1.5倍）、倍率つきスキルのクリ追加分の指数 0.32（117件）
- フォーミュラーゼロ（倍率1.6・物理と魔法の高い方・クリなし）、ステラ・フィナーレ（倍率1.9・回数）、
  追撃の矢（2.2×2）、疾風迅雷（2.0×2）の倍率と発動率がwikiどおりであることを確認
- スキルを使っても行動順は変わらない（スキルなしのC3と同じ割合）

第3版の変更点（C4：ゆむにゃんい戦で検証）
- LUK回避・VIT防御はAGI回避より先に（独立に）判定：2.35%×防御LUK/攻撃DEX、2.27%×防御VIT/攻撃DEX
- AGI回避を抜ける確率 = 1.21 × DEX/防御AGI（7条件で一致）、クリ時は 2.40
- クリ率 = 8.15% × (攻撃LUK/防御LUK)^0.84（LUK比 0.62〜1.62 の7条件）
- 行動ゲージ：AGI^0.6、満タン＝速い側の0.7倍、余りは持ち越し（AGI比 1.0〜2.03 の4条件）
- 倍率つきスキルのクリ追加分 = 攻撃ステ×2×倍率^0.36（疾風迅雷 16件のみ・暫定）

第2版（C3）で確定
- クリダメージ：攻撃値×(0.5〜1.0) + 攻撃値×2 − VIT×(0.325〜0.65)
"""
import math
import random
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# 調整用パラメータ（検証で更新していく）
# ---------------------------------------------------------------------------
PARAMS = {
    # 判定順：クリ判定 → LUK回避 → VIT防御 → AGI回避（LUK/VITはAGIより先に判定する方が7条件でよく合う）
    # AGI回避を通過する確率 = k × 攻撃DEX/防御AGI（上限1）
    "hit_k": 1.21,        # 通常（物理7条件）
    "hit_k_crit": 2.40,   # クリティカル時（7条件）
    "hit_k_magic": 1.81,  # 魔法（3条件。通常の1.5倍＝wikiの「DEX×1.5」と一致）
    # LUK回避 = k × 防御LUK/攻撃DEX、VIT防御 = k × 防御VIT/攻撃DEX（物理のみ。7条件）
    "luk_evade_k": 0.0235, "vit_block_k": 0.0227, "minor_evade_cap": 0.30,
    # クリ率 = base × (攻撃LUK/防御LUK)^exp（LUK比 0.62〜1.62 の7条件）
    "crit_base": 0.0815, "crit_exp": 0.84, "crit_cap": 0.50, "crit_cap_judge": 1.00,
    # クリダメージ：攻撃値×U(crit_atk_lo,1) + 攻撃ステ×crit_bonus×倍率^crit_skill_exp − VIT×U(crit_def_lo, crit_def_hi)
    "crit_atk_lo": 0.5, "crit_def_lo": 0.325, "crit_def_hi": 0.65,
    "crit_bonus": 2.0,
    "crit_skill_exp": 0.32,   # 倍率つきスキルのクリ117件（疾風迅雷・追撃の矢・ステラ）。倍率1なら影響なし
    # 行動ゲージ：毎ティック AGI^agi_exp × U(0,1) を加算、速い側の gauge_k 倍で行動・余りは持ち越し
    "agi_exp": 0.6, "gauge_k": 0.7,
    # 呪縛のオーラ：相手の発動率 -5%
    "aura": 0.05,
    # 吟遊詩人の職業補正（発動率 +5%弱）
    "bard_bonus": 0.045,
    # 毒：毒状態のキャラが行動するたびに現在HPの20%
    "poison_rate": 0.20,
    "max_turns": 100,
    # 100ターン経過時：番号が若い方（battle の f1）が負け（ユーザー確認 2026/12）。"hp_ratio" で旧仕様
    "timeout_rule": "lower_loses",
    # 僧侶の職業補正：スキルMP -5（wiki・未検証）
    "priest_mp_cut": 5,
}

# ---------------------------------------------------------------------------
# スキル定義（wiki「職業とスキル」2025/05/26 調整後の値）
#   kind: phys / magic / buff / heal / special / passive
#   uses: 使用回数（個人戦では非公開のため仮定。バフは1回、他は99回）
# ---------------------------------------------------------------------------
SKILLS = {
    "勇猛果敢":   dict(kind="buff", rate=85, mp=5, buff={"STR": 1.35, "DEX": 1.15}, uses=1),
    "旅人の知恵": dict(kind="buff", rate=85, mp=8, buff={s: 1.16 for s in ("STR", "DEX", "AGI", "INT", "VIT", "LUK")}, uses=1),
    "豪運の持ち主": dict(kind="buff", rate=100, mp=10, buff={"LUK": 1.50, "STR": 1.05, "DEX": 1.05}, uses=1),
    "フォーミュラーゼロ": dict(kind="formula", rate=75, mp=18, mult=1.6, hits=3, crit=False),
    "狂鬼乱武":   dict(kind="phys", rate=70, mp=25, mult=0.7, hits=5, crit=True, crit_x=2.6, self_para=True),
    "破魔の一撃": dict(kind="magic", rate=85, mp=20, mp_int=True, mult=1.2, hits=1, sure_crit=True),
    "メテオストライク": dict(kind="magic", rate=60, mp=25, mp_int=True, mult=2.05, hits=(3, 5)),
    "ハーモニーの調べ": dict(kind="heal_cur", rate=80, mp=8, ratio=0.42),
    "氷の嘲笑":   dict(kind="magic", rate=90, mp=18, mult=1.7, hits=1),
    "パラリシスフォグ": dict(kind="magic", rate=85, mp=30, mult=2.0, hits=1, para=0.10, sleep=0.05),
    "疾風迅雷":   dict(kind="phys", rate=95, mp=7, mult=2.0, hits=2, crit=True, charge=True),  # 倍率2.0×2回はC4で確認
    "追撃の矢":   dict(kind="phys", rate=90, mp=10, mult=2.2, hits=2, crit=True, charge=False),
    "ソニックバレット": dict(kind="phys", rate=90, mp=10, mult=0.7, hits=1, crit=True, charge=True, extra_action=True, uses=3),
    "ステラ・フィナーレ": dict(kind="stella", rate=80, mp=22, mult=1.9, crit=True),  # 倍率1.9・回数=使用済み攻撃スキル種類数+1（C5で確認）
    "ブレードジャグラー": dict(kind="blade", rate=80, mp=18, mult=0.77, mult_dex=0.66, decay=0.08, hits=(3, 5), crit=True),  # C5で確認
    "マグナムハーモニクス": dict(kind="magnum", rate=80, mp=20, mult=2.0, mult_int=1.2, crit=True, charge=True),
    "チャージ":   dict(kind="charge", rate=90, mp=15),
    "神水スプラッシュ": dict(kind="regen", rate=80, mp=30, uses=1),
    "アースクエイク": dict(kind="magic", rate=80, mp=20, mp_int=True, mult=2.9, hits=1),
    "ミラージュチェイン": dict(kind="magic", rate=90, mp=16, mult=(2.1, 2.6), hits=2),
    "癒しの鎖":   dict(kind="heal_int", rate=75, mp=10, mult=1.5),
    "毒矢":       dict(kind="phys", rate=100, mp=10, mult=1.0, hits=1, crit=False, charge=True, poison=True),
    "マナトリプラー": dict(kind="manatri", rate=100, mp=8, uses=1),
    "破壊の歌":   dict(kind="song", rate=80, mp=12, ratio=0.25),
    # --- 第5版で追加（wiki の値・未検証）
    "ファイアボール": dict(kind="magic", rate=95, mp=10, mult=2.6, hits=1, rand_crit=True, crit_x=1.9),
    "精神統一":   dict(kind="buff", rate=80, mp=5, buff={"INT": 1.30, "DEX": 1.05}, uses=1),
    "バトルクライ": dict(kind="buff", rate=85, mp=8, buff={"STR": 1.35, "DEX": 1.15}, uses=1),
    "スピードブースト": dict(kind="buff", rate=100, mp=0, buff={"AGI": 1.30}, uses=1),
    "射撃精度アップ": dict(kind="buff", rate=80, mp=7, buff={"DEX": 1.5, "STR": 1.1, "LUK": 1.1}, uses=1),
    "シャドウステップ": dict(kind="evade", rate=90, mp=5, bonus=0.05, uses=1),
    "一騎当千":   dict(kind="rateup", rate=80, mp=12, bonus=0.30, uses=1),
    "ラストスタンド": dict(kind="laststand", rate=80, mp=10, uses=1),
    "回復の風":   dict(kind="heal_max", rate=80, mp=10, ratio=0.15),
    "シュートザダイス": dict(kind="dice", rate=77, mp=7),
    # 1v1 では効果なし / 常時効果
    "ジャイアントキラー": dict(kind="passive"),
    "呪縛のオーラ": dict(kind="passive"),
    "双竜の躍動": dict(kind="passive"),
    "サガブレイズ": dict(kind="passive"),
    "鷹の目":     dict(kind="passive"),
    "幸運の裁定者": dict(kind="passive"),
    # 仕様不明（効果なしとして扱う）
    "アルカシェル": dict(kind="unknown"),
}
ATTACK_KINDS = {"phys", "magic", "formula", "stella", "magnum", "blade"}

STATS = ("HP", "MP", "STR", "DEX", "AGI", "INT", "VIT", "LUK")

# 出場者（個人戦 比較ページ：戦力50000調整後・装備込み）
ENTRANTS = [
    dict(name="ちゃんぐ", job="旅人", HP=61032, MP=15864, STR=6433, DEX=5005, AGI=12264, INT=4773, VIT=4313, LUK=4298,
         skills=["勇猛果敢", "フォーミュラーゼロ", "呪縛のオーラ", "双竜の躍動", "アルカシェル"]),
    dict(name="アンジェル", job="旅人", HP=49704, MP=1383, STR=7413, DEX=4801, AGI=16159, INT=4689, VIT=3201, LUK=7066,
         skills=["豪運の持ち主", "狂鬼乱武", "幸運の裁定者", "呪縛のオーラ", "双竜の躍動"]),
    dict(name="鹿嵐", job="レンジャー", HP=42928, MP=18420, STR=5786, DEX=6501, AGI=8830, INT=6493, VIT=6973, LUK=3907,
         skills=["破魔の一撃", "メテオストライク", "ハーモニーの調べ", "氷の嘲笑", "パラリシスフォグ"]),
    dict(name="ネリア", job="吟遊詩人", HP=86552, MP=6456, STR=11746, DEX=8511, AGI=12835, INT=1609, VIT=1602, LUK=722,
         skills=["双竜の躍動", "追撃の矢", "ソニックバレット", "ステラ・フィナーレ", "幸運の裁定者"]),
    dict(name="ヤドリ", job="旅人", HP=46712, MP=10989, STR=7284, DEX=6027, AGI=7880, INT=7813, VIT=2820, LUK=8670,
         skills=["旅人の知恵", "マグナムハーモニクス", "チャージ", "ジャイアントキラー", "幸運の裁定者"]),
    dict(name="ありあ", job="旅人", HP=73920, MP=9762, STR=1618, DEX=2614, AGI=6868, INT=8904, VIT=7720, LUK=9778,
         skills=["呪縛のオーラ", "幸運の裁定者", "神水スプラッシュ", "アースクエイク", "ミラージュチェイン"]),
    dict(name="サイユー", job="バーサーカー", HP=81296, MP=9960, STR=9761, DEX=8286, AGI=11231, INT=1393, VIT=3557, LUK=2287,
         skills=["呪縛のオーラ", "ジャイアントキラー", "追撃の矢", "ソニックバレット", "ステラ・フィナーレ"]),
    dict(name="楓総統", job="シーフ", HP=27160, MP=7011, STR=6280, DEX=3456, AGI=8922, INT=10391, VIT=7856, LUK=7361,
         skills=["癒しの鎖", "毒矢", "マナトリプラー", "破壊の歌", "豪運の持ち主"]),
]

# 職業補正（表示値に含まれていない前提。上位職は下位職と同じ）
# 上位職 → 下位職：バーサーカー←ソルジャー、侍←モンク、ピエロ←遊び人、アークメイジ←ウィザード、忍者←シーフ、
#   ドクター←僧侶（MP-5）、ダンサー←吟遊詩人（発動率+）、レイス←ネクロマンサー、テイマー←レンジャー、ラッキースター←ドラグーン
JOB_BONUS = {"ソルジャー": {"STR": 1.05}, "バーサーカー": {"STR": 1.05}, "シーフ": {"AGI": 1.05}, "忍者": {"AGI": 1.05},
             "ウィザード": {"INT": 1.05}, "アークメイジ": {"INT": 1.05}, "モンク": {"VIT": 1.05}, "侍": {"VIT": 1.05},
             "遊び人": {"LUK": 1.05}, "ピエロ": {"LUK": 1.05}, "ガンナー": {"DEX": 1.05}}
BARD_JOBS = ("吟遊詩人", "ダンサー")
PRIEST_JOBS = ("僧侶", "ドクター")


@dataclass
class Fighter:
    name: str
    base: dict
    skills: list
    job: str
    hp: float = 0
    mp: float = 0
    mult: dict = field(default_factory=dict)
    uses: list = field(default_factory=list)
    ptr: int = 0
    gauge: float = 0.0
    charge: bool = False
    regen: bool = False
    poison: bool = False
    skip: int = 0
    sleep: bool = False
    mp_mult: float = 1.0
    attack_types: set = field(default_factory=set)
    evade_bonus: float = 0.0
    last_stand: bool = False
    no_skill: bool = False
    rate_bonus: float = 0.0

    def stat(self, s):
        return self.base[s] * self.mult.get(s, 1.0)

    def has(self, sk):
        return sk in self.skills


_WARNED = set()


def make_fighter(e):
    for sk in e["skills"]:
        if sk not in SKILLS and sk not in _WARNED:
            _WARNED.add(sk)
            import sys
            print(f"[警告] 未実装スキル「{sk}」（{e['name']}）→ 効果なしとして計算", file=sys.stderr)
            SKILLS[sk] = dict(kind="unknown")
    base = {s: e[s] for s in STATS}
    for s, m in JOB_BONUS.get(e["job"], {}).items():
        base[s] *= m
    f = Fighter(e["name"], base, list(e["skills"]), e["job"])
    f.hp, f.mp = base["HP"], base["MP"]
    return f


def reset_battle(f):
    """戦闘ごとにリセットする状態（HP/MPは持ち越し）"""
    f.mult = {}
    f.uses = [SKILLS[s].get("uses", 99) for s in f.skills]
    f.ptr = 0
    f.gauge = 0.0
    f.charge = f.regen = f.poison = f.sleep = False
    f.skip = 0
    f.mp_mult = 1.0
    f.attack_types = set()
    f.evade_bonus = f.rate_bonus = 0.0
    f.last_stand = f.no_skill = False


# ---------------------------------------------------------------------------
# 判定
# ---------------------------------------------------------------------------
def crit_rate(a, d, P, x=1.0):
    r = (a.stat("LUK") / max(d.stat("LUK"), 1)) ** P["crit_exp"]
    cap = P["crit_cap_judge"] if a.has("幸運の裁定者") else P["crit_cap"]
    return min(cap, P["crit_base"] * r * x)


def hit_check(a, d, magic, crit, P, rng):
    """True なら命中。LUK回避 → VIT防御 → AGI回避 の順（魔法は LUK/VIT がほぼ起きない：実測 0.2%）"""
    if d.evade_bonus and rng.random() < d.evade_bonus:
        return False  # シャドウステップ（確定回避 +5%、仮定）
    if not magic:
        if rng.random() < min(P["minor_evade_cap"], P["luk_evade_k"] * d.stat("LUK") / max(a.stat("DEX"), 1)):
            return False
        if rng.random() < min(P["minor_evade_cap"], P["vit_block_k"] * d.stat("VIT") / max(a.stat("DEX"), 1)):
            return False
    k = P["hit_k_crit"] if crit else (P["hit_k_magic"] if magic else P["hit_k"])
    p_pass = min(1.0, k * a.stat("DEX") / max(d.stat("AGI"), 1))
    return rng.random() < p_pass


def floor_dmg(x, rng):
    return rng.randint(0, 2) if x <= 0 else int(x)


def phys_damage(atk_val, d, crit, P, rng, base=None):
    """atk_val = 攻撃ステ × 倍率。
    通常：atk×U(.66,1) − VIT×U(.5,1)
    クリ：atk×U(.5,1) + atk×2 − VIT×U(.325,.65)（C1〜C3 の5条件で一致）"""
    if not crit:
        return floor_dmg(atk_val * rng.uniform(0.66, 1.0) - d.stat("VIT") * rng.uniform(0.5, 1.0), rng)
    if base is None:
        base = atk_val
    mult = atk_val / base if base else 1.0
    bonus = base * P["crit_bonus"] * mult ** P["crit_skill_exp"]
    raw = atk_val * rng.uniform(P["crit_atk_lo"], 1.0) + bonus
    return floor_dmg(raw - d.stat("VIT") * rng.uniform(P["crit_def_lo"], P["crit_def_hi"]), rng)


def magic_damage(int_val, d, crit, P, rng, base=None):
    """通常：INT×倍率×U(.5,1) − (防御INT×U(.5,1) + 防御VIT×0.15)（メテオ・アースで一致）
    クリ（破魔の一撃など）：物理クリと同じ形と仮定（未検証）"""
    raw = int_val * rng.uniform(0.5, 1.0)
    dmul = 1.0
    if crit:
        b = base if base else int_val
        raw += b * P["crit_bonus"] * (int_val / b) ** P["crit_skill_exp"]
        dmul = P["crit_def_hi"]
    defense = (d.stat("INT") * rng.uniform(0.5, 1.0) + d.stat("VIT") * 0.15) * dmul
    return floor_dmg(raw - defense, rng)


def deal(d, dmg):
    d.hp = max(0, d.hp - dmg)
    if d.hp <= 0 and d.last_stand:
        # ラストスタンド：1度だけ最大HPの1/3で復活、以降スキル使用不可・毒（wiki・未検証）
        d.last_stand = False
        d.hp = d.base["HP"] / 3
        d.no_skill = True
        d.poison = True


# ---------------------------------------------------------------------------
# 行動
# ---------------------------------------------------------------------------
def normal_attack(a, d, P, rng):
    hits = 2 if a.has("双竜の躍動") else 1
    for _ in range(hits):
        if d.hp <= 0:
            return
        crit = rng.random() < crit_rate(a, d, P)
        if hit_check(a, d, False, crit, P, rng):
            # サガブレイズ：通常攻撃がINT参照（C2で確認）／鷹の目：DEX参照（wiki、未検証）
            atk = a.stat("INT") if a.has("サガブレイズ") else (a.stat("DEX") if a.has("鷹の目") else a.stat("STR"))
            deal(d, phys_damage(atk, d, crit, P, rng))


def phys_hits(a, d, sk, n, P, rng, mults=None):
    for i in range(n):
        if d.hp <= 0:
            return
        m = mults[i] if mults else sk["mult"]
        if sk.get("charge") and a.charge and i == 0:
            m *= 2.7
            a.charge = False
        x = sk.get("crit_x", 1.0)
        crit = sk.get("crit", True) and rng.random() < crit_rate(a, d, P, x)
        if hit_check(a, d, False, crit, P, rng):
            deal(d, phys_damage(a.stat("STR") * m, d, crit, P, rng, a.stat("STR")))
            if sk.get("poison"):
                d.poison = True
        elif sk.get("poison"):
            d.poison = True  # 付与判定は回避と無関係（wiki）


def use_skill(a, d, name, P, rng):
    sk = SKILLS[name]
    k = sk["kind"]
    if k == "buff":
        for s, m in sk["buff"].items():
            a.mult[s] = a.mult.get(s, 1.0) * m
    elif k == "charge":
        a.charge = True
    elif k == "phys":
        hits = sk["hits"]
        phys_hits(a, d, sk, hits, P, rng)
        a.attack_types.add(name)
        if sk.get("self_para"):
            a.skip += 1
    elif k == "stella":
        n = len(a.attack_types) + 1  # 使った攻撃スキルの種類数＋1（初回は自身を含まない）
        a.attack_types.add(name)
        phys_hits(a, d, sk, n, P, rng)
    elif k == "blade":
        # (STR×0.77×U(.66,1) + DEX×0.66) × (1 − 0.08×段) − VIT×U(.5,1)、3〜5回（C5で確認）
        a.attack_types.add(name)
        for i in range(rng.randint(*sk["hits"])):
            if d.hp <= 0:
                break
            decay = 1 - sk["decay"] * i
            base_val = (a.stat("STR") * sk["mult"] + a.stat("DEX") * sk["mult_dex"]) * decay
            crit = rng.random() < crit_rate(a, d, P)
            if not hit_check(a, d, False, crit, P, rng):
                continue
            if crit:
                deal(d, phys_damage(base_val, d, True, P, rng, a.stat("STR")))
            else:
                raw = (a.stat("STR") * sk["mult"] * rng.uniform(0.66, 1.0) + a.stat("DEX") * sk["mult_dex"]) * decay
                deal(d, floor_dmg(raw - d.stat("VIT") * rng.uniform(0.5, 1.0), rng))
    elif k == "magnum":
        a.attack_types.add(name)
        if d.hp > 0:
            m = sk["mult"]
            if a.charge:
                m *= 2.7
                a.charge = False
            crit = rng.random() < crit_rate(a, d, P)
            if hit_check(a, d, False, crit, P, rng):
                p = phys_damage(a.stat("STR") * m, d, crit, P, rng, a.stat("STR"))
                q = a.stat("INT") * sk["mult_int"] * rng.uniform(0.5, 1.0)
                deal(d, p + int(q))
    elif k == "formula":
        a.attack_types.add(name)
        for i in range(sk["hits"]):
            if d.hp <= 0:
                break
            if not hit_check(a, d, True, False, P, rng):
                continue
            p = a.stat("STR") * sk["mult"] * rng.uniform(0.66, 1.0) - d.stat("VIT") * rng.uniform(0.5, 1.0)
            q = a.stat("INT") * sk["mult"] * rng.uniform(0.5, 1.0) - (d.stat("INT") * rng.uniform(0.5, 1.0) + d.stat("VIT") * 0.15)
            deal(d, floor_dmg(max(p, q), rng))
    elif k == "magic":
        a.attack_types.add(name)
        h = sk["hits"]
        n = rng.randint(*h) if isinstance(h, tuple) else h
        mults = sk["mult"] if isinstance(sk["mult"], tuple) else (sk["mult"],) * n
        for i in range(n):
            if d.hp <= 0:
                break
            crit = bool(sk.get("sure_crit")) or (sk.get("rand_crit") and rng.random() < crit_rate(a, d, P, sk.get("crit_x", 1.0)))
            if not hit_check(a, d, True, crit, P, rng):
                continue
            deal(d, magic_damage(a.stat("INT") * mults[i], d, crit, P, rng, a.stat("INT")))
            if sk.get("para") and rng.random() < sk["para"]:
                d.skip += 1
            elif sk.get("sleep") and rng.random() < sk["sleep"]:
                d.sleep = True
    elif k == "heal_cur":
        a.hp = min(a.base["HP"], a.hp + a.hp * sk["ratio"])
    elif k == "heal_int":
        a.hp = min(a.base["HP"], a.hp + a.stat("INT") * sk["mult"] * rng.uniform(0.5, 1.0))
    elif k == "regen":
        a.regen = True
    elif k == "heal_max":
        a.hp = min(a.base["HP"], a.hp + a.base["HP"] * sk["ratio"])
    elif k == "evade":
        a.evade_bonus = sk["bonus"]
    elif k == "rateup":
        a.rate_bonus += sk["bonus"]
    elif k == "laststand":
        a.last_stand = True
    elif k == "dice":
        # サイコロ3個：100a+10b+c の固定ダメージ（物理の命中判定あり）。ゾロ目は 7777 確定命中（wiki・未検証）
        x, y, z = rng.randint(1, 6), rng.randint(1, 6), rng.randint(1, 6)
        if x == y == z:
            deal(d, 7777)
        elif hit_check(a, d, False, False, P, rng):
            deal(d, 100 * x + 10 * y + z)
    elif k == "manatri":
        d.mp_mult = 6.0
    elif k == "song":
        deal(d, int(d.hp * sk["ratio"]))
    return True


def mp_cost(a, name):
    sk = SKILLS[name]
    c = sk.get("mp", 0)
    if sk.get("mp_int"):
        c += a.stat("INT") / 50
    if a.job in PRIEST_JOBS:
        c = max(0, c - PARAMS["priest_mp_cut"])
    return c * a.mp_mult


def act(a, d, P, rng):
    """1行動。戻り値 True なら同じキャラがもう一度行動（ソニックバレット）"""
    if a.skip > 0:
        a.skip -= 1
        return False
    if a.sleep:
        if rng.random() < 0.5:
            a.sleep = False
        return False
    if a.regen:
        a.hp = min(a.base["HP"], a.hp + a.base["HP"] * 0.05)
    if a.poison:
        deal(a, int(a.hp * P["poison_rate"]))
        if a.hp <= 0:
            return False
    # 次に使うスキル（パッシブ・不明・使用回数切れは飛ばす）
    n = len(a.skills)
    name = None
    for _ in range(n):
        cand = a.skills[a.ptr % n]
        if SKILLS[cand]["kind"] not in ("passive", "unknown") and a.uses[a.ptr % n] > 0:
            name = cand
            break
        a.ptr += 1
    if name is None or a.no_skill:
        normal_attack(a, d, P, rng)
        return False
    sk = SKILLS[name]
    if sk["kind"] == "heal_max" and a.hp >= a.base["HP"]:
        normal_attack(a, d, P, rng)  # HP満タンなら回復せず通常攻撃（スキルは次回に持ち越し・仮定）
        return False
    rate = sk["rate"] / 100 + a.rate_bonus
    if a.job in BARD_JOBS:
        rate += P["bard_bonus"]
    if d.has("呪縛のオーラ"):
        rate -= P["aura"]
    cost = mp_cost(a, name)
    if a.mp < cost or rng.random() >= rate:
        normal_attack(a, d, P, rng)  # 不発・MP不足 → 通常攻撃、次も同じスキルを試行
        return False
    a.mp -= cost
    a.uses[a.ptr % n] -= 1
    a.ptr += 1
    use_skill(a, d, name, P, rng)
    return bool(sk.get("extra_action"))


def battle(f1, f2, P, rng):
    """1戦。勝者を返す（HP/MPは呼び出し側で持ち越し）"""
    for f in (f1, f2):
        reset_battle(f)
    fs = [f1, f2]
    turns = 0
    while turns < P["max_turns"]:
        # 行動ゲージ
        speeds = [f.stat("AGI") ** P["agi_exp"] for f in fs]
        T = max(speeds) * P["gauge_k"]
        while True:
            for i, f in enumerate(fs):
                f.gauge += speeds[i] * rng.random()
            ready = [i for i, f in enumerate(fs) if f.gauge >= T]
            if ready:
                i = max(ready, key=lambda j: fs[j].gauge)
                fs[i].gauge -= T
                break
        a, d = fs[i], fs[1 - i]
        again = True
        while again and turns < P["max_turns"]:
            turns += 1
            again = act(a, d, P, rng)
            if d.hp <= 0 or a.hp <= 0:
                break
        if d.hp <= 0:
            return a
        if a.hp <= 0:
            return d
    if P.get("timeout_rule") == "lower_loses":
        return f2  # f1 は常にトーナメント番号が若い側
    r1, r2 = f1.hp / f1.base["HP"], f2.hp / f2.base["HP"]
    if r1 == r2:
        return f1 if rng.random() < 0.5 else f2
    return f1 if r1 > r2 else f2


# 2026/12 個人戦（実ステータス・個人戦用装備込み。戦力調整なし）
ENTRANTS_2612 = [
    dict(name="あるけみすと1号", job="旅人", HP=1184, MP=690, STR=246, DEX=260, AGI=182, INT=283, VIT=417, LUK=176,
         skills=["メテオストライク", "ファイアボール"]),
    dict(name="ミラ", job="旅人", HP=448, MP=204, STR=180, DEX=151, AGI=88, INT=155, VIT=208, LUK=158,
         skills=["旅人の知恵", "疾風迅雷"]),
    dict(name="ヨヒラ", job="遊び人", HP=568, MP=333, STR=117, DEX=228, AGI=285, INT=343, VIT=260, LUK=138,
         skills=["豪運の持ち主", "ブレードジャグラー", "精神統一", "シュートザダイス", "回復の風"]),
    dict(name="ノイズ", job="シーフ", HP=544, MP=510, STR=212, DEX=201, AGI=163, INT=80, VIT=78, LUK=30,
         skills=["バトルクライ", "シャドウステップ", "スピードブースト", "射撃精度アップ", "ラストスタンド"]),
    dict(name="Altisia", job="ウィザード", HP=584, MP=132, STR=78, DEX=151, AGI=189, INT=400, VIT=192, LUK=115,
         skills=["豪運の持ち主", "メテオストライク"]),
    dict(name="UND", job="旅人", HP=1064, MP=294, STR=63, DEX=116, AGI=111, INT=107, VIT=191, LUK=102,
         skills=["一騎当千", "疾風迅雷", "回復の風", "疾風迅雷", "勇猛果敢"]),
    dict(name="rimu", job="僧侶", HP=72, MP=99, STR=182, DEX=125, AGI=205, INT=213, VIT=172, LUK=145,
         skills=["疾風迅雷", "疾風迅雷"]),
    dict(name="マヨれよソナタ", job="ドラグーン", HP=928, MP=228, STR=126, DEX=163, AGI=258, INT=156, VIT=115, LUK=79,
         skills=["双竜の躍動", "勇猛果敢", "神水スプラッシュ"]),
]


def tournament(P, rng, entrants=ENTRANTS):
    fs = [make_fighter(e) for e in entrants]
    qf = [battle(fs[0], fs[1], P, rng), battle(fs[2], fs[3], P, rng),
          battle(fs[4], fs[5], P, rng), battle(fs[6], fs[7], P, rng)]
    sf = [battle(qf[0], qf[1], P, rng), battle(qf[2], qf[3], P, rng)]
    champ = battle(sf[0], sf[1], P, rng)
    return [f.name for f in qf], [f.name for f in sf], champ.name


def head_to_head(e1, e2, P, rng, n=2000):
    w = 0
    for _ in range(n):
        a, b = make_fighter(e1), make_fighter(e2)
        if battle(a, b, P, rng) is a:
            w += 1
    return w / n


def predict(entrants, n=20000, seed=7, P=None):
    """大会を n 回シミュレーションし、各出場者の 1回戦突破・決勝進出・優勝 の確率を返す"""
    import collections
    P = P or PARAMS
    rng = random.Random(seed)
    qf_c, sf_c, ch_c = collections.Counter(), collections.Counter(), collections.Counter()
    for _ in range(n):
        q, s, c = tournament(P, rng, entrants=entrants)
        qf_c.update(q)
        sf_c.update(s)
        ch_c[c] += 1
    return [dict(no=i + 1, name=e["name"], qf=qf_c[e["name"]] / n, sf=sf_c[e["name"]] / n, win=ch_c[e["name"]] / n)
            for i, e in enumerate(entrants)]


def matrix(entrants, n=1000, seed=3, P=None):
    """全快同士の1対1勝率（行が番号の若い側＝時間切れで負ける側）"""
    P = P or PARAMS
    rng = random.Random(seed)
    m = len(entrants)
    M = [[None] * m for _ in range(m)]
    for i in range(m):
        for j in range(i + 1, m):
            w = head_to_head(entrants[i], entrants[j], P, rng, n)
            M[i][j], M[j][i] = w, 1 - w
    return M


if __name__ == "__main__":
    import argparse
    import json
    ap = argparse.ArgumentParser(description="あるけみすと 個人戦 勝率予想")
    ap.add_argument("entrants", nargs="?", help="出場者8人のJSON（番号順）。省略時は ENTRANTS_2612")
    ap.add_argument("--n", type=int, default=20000, help="大会シミュレーション回数")
    ap.add_argument("--matrix", action="store_true", help="1対1の勝率表も出す")
    ap.add_argument("--json", help="結果をJSONで保存")
    args = ap.parse_args()
    ents = json.load(open(args.entrants, encoding="utf-8")) if args.entrants else ENTRANTS_2612
    if isinstance(ents, dict):
        ents = ents["entrants"]
    res = predict(ents, args.n)
    print(f"{'#':>2} {'名前':<12}{'1回戦突破':>9}{'決勝進出':>9}{'優勝':>8}")
    for r in res:
        print(f"{r['no']:>2} {r['name']:<12}{r['qf']:>9.1%}{r['sf']:>9.1%}{r['win']:>8.1%}")
    out = dict(result=res)
    if args.matrix:
        M = matrix(ents)
        print("\n1対1（全快、行が番号の若い側）")
        for i, e in enumerate(ents):
            print(f"{e['name']:<12}" + "".join("   -  " if v is None else f"{v:6.0%}" for v in M[i]))
        out["matrix"] = M
    if args.json:
        json.dump(out, open(args.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
