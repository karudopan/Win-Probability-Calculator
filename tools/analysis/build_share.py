"""共同作成者向けの共有パッケージ（share/）を作る

    python tools/analysis/build_share.py

出力：
  share/あるけみすと_戦闘モデルまとめ.md   … 式・ルール・検証結果・スキル表のすべて（本文は share_doc.md）
  share/data/攻撃ログ.csv                 … 動画 C1〜C5 の攻撃 16,320 回
  share/data/行動順.csv                   … ターンごとの手番と使ったスキル
  share/data/キャラ.csv                    … 検証に使ったキャラのステータス
  share/data/スキル一覧.csv                … wiki の全110スキル＋シミュレーターでの値・検証状況
  share/data/職業補正.csv
  share/data/大会_*.json                   … 過去の大会の出場者（シミュレーターにそのまま渡せる形）
  share/data/戦闘検証ブック.xlsx           … 集計表（係数を変えると予測列が更新される）
  share/あるけみすと_戦闘データ.zip         … 上をまとめたもの
"""
import csv
import json
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "sim"))
import alchemist_sim as S  # noqa: E402

VAL = os.path.join(ROOT, "data", "validation")
OUT = os.path.join(ROOT, "share")
DATA = os.path.join(OUT, "data")

RES = {"hit": "命中", "zero": "命中（0〜2ダメージ）", "evade_agi": "回避（AGI・ひらり）", "evade_luk": "回避（LUK・運良く）",
       "evade_vit": "防御（VIT・弾き返し）", "evade_phantom": "回避（ファントム）", None: "不明"}
VALS = {"ok": "一致", "ng": "不一致（ダメージ読み違いの可能性）", "nochk": "未確認"}
OPP = {"C1": "カルドパン（ミラー）", "C2": "アルミス", "C3": "クマモコムシ", "C4": "ゆむにゃんい", "C5": "クマモコムシ"}
PETS = {"とりんご", "べんべん"}


def side_of(name, cond):
    if name == "カルドパン":
        return "自分"
    if name in PETS:
        return "相手のペット"
    return "相手"


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def attack_log():
    rows = []
    for c in ("C1", "C2", "C3", "C4", "C5"):
        for x in json.load(open(os.path.join(VAL, f"events_{c}.json"), encoding="utf-8")):
            if c == "C1":
                # ミラー戦：両方カルドパンなので左右で区別（L＝自分）
                bid = f"C1-{x['tag']}-{x['cluster']:02d}"
                att_side = "自分" if x["att"] == "L" else "相手"
                att = "カルドパン" + ("" if x["att"] == "L" else "（ミラー）")
                tgt = "カルドパン（ミラー）" if x["att"] == "L" else "カルドパン"
                tgt_side = "相手" if x["att"] == "L" else "自分"
                kind, magic, dead, ctype = "通常", False, False, ""
            else:
                b = x["battle"]
                bid = f"C2-{b:03d}" if c == "C2" else f"{c}-{b}"
                att_side, tgt_side = side_of(x["att"], c), side_of(x["tgt"], c)
                att, tgt = x["att"], x["tgt"]
                kind = x["kind"]
                magic = bool(x.get("magic")) or kind in ("メテオストライク", "アースクエイク", "フォーミュラーゼロ")
                dead = x["dead"]
                ctype = x.get("crit_type") or ""
            rows.append([c, bid, x["turn"], att_side, att, tgt_side, tgt, kind, "魔法" if magic else "物理",
                         "クリ" if x["crit"] else "", ctype if x["crit"] else "", RES.get(x["res"], x["res"]),
                         "" if x["dmg"] is None else x["dmg"], "撃破" if dead else "", VALS.get(x["val"], x["val"])])
    write_csv(os.path.join(DATA, "攻撃ログ.csv"),
              ["条件", "戦闘ID", "ターン", "攻撃側", "攻撃者", "対象側", "対象", "攻撃の種類", "物理/魔法",
               "クリティカル", "クリ表示", "結果", "ダメージ", "対象撃破", "HP検証"], rows)
    return len(rows)


def turn_order():
    rows = []
    # C1：攻撃ログから手番を復元（各ターン最初の攻撃者）
    seen = {}
    for x in json.load(open(os.path.join(VAL, "events_C1.json"), encoding="utf-8")):
        key = (f"C1-{x['tag']}-{x['cluster']:02d}", x["turn"])
        seen.setdefault(key, x["att"])
    for (bid, t), a in sorted(seen.items()):
        rows.append(["C1", bid, t, "自分" if a == "L" else "相手", ""])
    for b, t, a, used, _kinds in json.load(open(os.path.join(VAL, "skills84.json"), encoding="utf-8")):
        rows.append(["C2", f"C2-{b:03d}", t, "自分" if a == "L" else "相手", "／".join(used)])
    for c in ("C3", "C4", "C5"):
        for r in json.load(open(os.path.join(VAL, f"order{c}.json"), encoding="utf-8")):
            used = r[3] if len(r) > 3 else []
            rows.append([c, f"{c}-{r[0]}", r[1], "自分" if r[2] == "L" else "相手", "／".join(used)])
    write_csv(os.path.join(DATA, "行動順.csv"), ["条件", "戦闘ID", "ターン", "行動した側", "成功したスキル（空欄＝通常攻撃）"], rows)
    return len(rows)


CHARS = [
    ("C1・C2", "カルドパン（自分）", "旅人", 120936, 2190, 1045, 4066, 15070, 4912, 3928, 5136, "双竜の躍動", "戦力5万調整後。C1はミラー（同じステータス同士）"),
    ("C2", "アルミス", "レンジャー", 7400, 5037, 4261, 7181, 10323, 13945, 7169, 4513,
     "アースクエイク→メテオストライク→サガブレイズ→呪縛のオーラ→双竜の躍動", "戦力5万調整後。ペット「とりんご」（HP48）あり"),
    ("C3〜C5", "カルドパン（自分）", "旅人", 85263, 10303, 3748, 4500, 17142, 5516, 2192, 2812,
     "C3・C4：双竜の躍動／C5：疾風迅雷→追撃の矢→フォーミュラーゼロ→ブレードジャグラー→ステラ・フィナーレ", "戦闘中の最大HPは85264"),
    ("C3・C5", "クマモコムシ", "旅人", 80552, 2445, 14431, 3295, 13919, 3622, 1283, 2569,
     "C3：双竜の躍動／C5：疾風迅雷→追撃の矢→ステラ・フィナーレ→ブレードジャグラー→フォーミュラーゼロ", "C3はペット「べんべん」（HP104・攻撃なし）あり"),
    ("C4", "ゆむにゃんい", "旅人", 15584, 5844, 7575, 7359, 8441, 12770, 5411, 4545, "疾風迅雷（使用回数1回＝初行動のみ）", ""),
]


def chars():
    write_csv(os.path.join(DATA, "キャラ.csv"),
              ["条件", "キャラ", "職業", "HP", "MP", "STR", "DEX", "AGI", "INT", "VIT", "LUK", "スキル（上から順）", "備考"], CHARS)


def sim_params(name):
    sk = S.SKILLS.get(name)
    if not sk:
        return ""
    skip = {"kind", "rate", "mp"}
    parts = [f"{k}={v}" for k, v in sk.items() if k not in skip]
    return f"{sk['kind']}" + (f"（{', '.join(parts)}）" if parts else "")


def skills():
    with open(os.path.join(ROOT, "data", "wiki", "skills.csv"), encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        status = "動画で確認" if r["動画検証"] else ("1対1では効果なし" if "効果なし" in r["シミュレーター実装"] else "wiki の値（未検証）")
        out.append([r["職業"], r["スキル名"], r["分類"], r["発動率"], r["倍率・効果量"], r["消費MP"], r["クリティカル"],
                    r["チャージ"], r["効果"], status, r["動画検証"], sim_params(r["スキル名"])])
    write_csv(os.path.join(DATA, "スキル一覧.csv"),
              ["職業", "スキル名", "分類", "発動率(%)", "倍率・効果量（wiki）", "消費MP", "クリティカル", "チャージ", "効果（wiki）",
               "確かさ", "動画での確認内容", "シミュレーターでの設定"], out)
    return out


def md_skill_table(out):
    lines = ["| 職業 | スキル | 分類 | 発動率 | 倍率・効果量 | MP | クリ | チャージ | 確かさ |", "|---|---|---|---|---|---|---|---|---|"]
    for r in out:
        cell = lambda s: str(s).replace("|", "／")
        mark = {"動画で確認": "**動画で確認**", "1対1では効果なし": "効果なし（1対1）"}.get(r[9], "wiki")
        lines.append("| " + " | ".join(cell(v) for v in (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], mark)) + " |")
    return "\n".join(lines)


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(DATA)
    n_att = attack_log()
    n_turn = turn_order()
    chars()
    out = skills()
    shutil.copy(os.path.join(ROOT, "data", "wiki", "jobs.csv"), os.path.join(DATA, "職業補正.csv"))
    for fn in os.listdir(os.path.join(ROOT, "data", "tournaments")):
        shutil.copy(os.path.join(ROOT, "data", "tournaments", fn), os.path.join(DATA, "大会_" + fn))
    shutil.copy(os.path.join(VAL, "あるけみすと_戦闘検証.xlsx"), os.path.join(DATA, "戦闘検証ブック.xlsx"))

    doc = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "share_doc.md"), encoding="utf-8").read()
    doc = doc.replace("{{SKILL_TABLE}}", md_skill_table(out)).replace("{{N_ATTACK}}", f"{n_att:,}").replace("{{N_TURN}}", f"{n_turn:,}")
    md = os.path.join(OUT, "あるけみすと_戦闘モデルまとめ.md")
    open(md, "w", encoding="utf-8").write(doc)

    z = os.path.join(OUT, "あるけみすと_戦闘データ.zip")
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(md, "あるけみすと_戦闘データ/" + os.path.basename(md))
        for fn in sorted(os.listdir(DATA)):
            zf.write(os.path.join(DATA, fn), "あるけみすと_戦闘データ/data/" + fn)
    print(f"攻撃 {n_att} 件、行動 {n_turn} 件 → {z}")


if __name__ == "__main__":
    main()
