#!/usr/bin/env python3
"""構造物 JSON（data/structures_*.json）に修正リスト（tools/corrections_damnet.json）を適用する。

使い方:
  python3 tools/apply_corrections.py tools/corrections_damnet.json data
修正リストの形式:
  remove: [{id, reason}]               … 該当 id を削除
  update: [{id, set: {...}, note, source}] … set の lat/lon は位置、それ以外は attributes を上書き。
                                         note は attributes["備考"]、source は attributes["出典"] に入れる
  add:    [{構造物}]                    … prefecture が一致するファイルに追加（同じ id があれば置き換え）
何度実行しても結果は同じ。標準ライブラリのみで動作。
"""
import json, sys
from pathlib import Path

def main():
    corr_path, data_dir = Path(sys.argv[1]), Path(sys.argv[2])
    corr = json.loads(corr_path.read_text(encoding="utf-8"))
    removes = {r["id"]: r for r in corr.get("remove", [])}
    updates = {u["id"]: u for u in corr.get("update", [])}
    adds = corr.get("add", [])
    seen = set()
    added = 0
    for f in sorted(data_dir.glob("structures_*.json")):
        doc = json.loads(f.read_text(encoding="utf-8"))
        items = doc["structures"]
        prefs = {s.get("prefecture") for s in items}
        out = []
        for s in items:
            if s["id"] in removes:
                seen.add(s["id"]); continue
            u = updates.get(s["id"])
            if u:
                seen.add(s["id"])
                a = s.setdefault("attributes", {})
                for k, v in u.get("set", {}).items():
                    if k in ("lat", "lon"): s[k] = v
                    else: a[k] = v
                if u.get("note"): a["備考"] = u["note"]
                if u.get("source"): a["出典"] = u["source"]
            out.append(s)
        ids = {s["id"] for s in out}
        for s in adds:
            if s["prefecture"] in prefs:
                if s["id"] in ids: out = [x for x in out if x["id"] != s["id"]]
                out.append(s); added += 1
        out.sort(key=lambda x: x["name"])
        doc["structures"] = out
        m = doc["meta"]
        m["count"] = len(out)
        m["corrections"] = ("ダム便覧（日本ダム協会）などとの照合により、竣工年度の修正・中止事業の削除・未収録ダムの追加を行った"
                            f"（{corr_path.name}、{corr['meta'].get('checked', '')} 確認）。修正した項目は attributes の「備考」「出典」を参照")
        f.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    removed = sum(1 for i in removes if i in seen)
    missing = [i for i in updates if i not in seen]   # 削除対象が無いのは適用済みとみなす
    print(f"削除 {removed} / 更新 {len(updates) - len(missing)} / 追加 {added} 件を適用しました")
    if missing:
        print("更新対象が見つからなかった id:", ", ".join(missing)); sys.exit(1)

if __name__ == "__main__":
    main()
