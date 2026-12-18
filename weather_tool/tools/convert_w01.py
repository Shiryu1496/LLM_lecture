#!/usr/bin/env python3
"""国土数値情報 ダムデータ(W01) の Shapefile を、天気取得ツール用の共通 JSON に変換する。

使い方:
  python3 convert_w01.py <W01のshpがあるフォルダ> <出力JSON> [都道府県名 ...]
  例) python3 convert_w01.py ~/Downloads/W01-14_GML data/structures_saga.json 佐賀県
都道府県を省略すると全国分を出力する。標準ライブラリのみで動作。
"""
import json, struct, sys, datetime
from pathlib import Path

TYPE = {1:"アーチダム",2:"バットレスダム",3:"アースダム",4:"アスファルトフェイシングダム",
        5:"アスファルトコアダム",6:"フローティングゲートダム（可動堰）",7:"重力式コンクリートダム",
        8:"重力式アーチダム",9:"重力式コンクリートダム・フィルダム複合ダム",10:"中空重力式コンクリートダム",
        11:"マルティプルアーチダム",12:"ロックフィルダム",13:"台形CSGダム"}
PURPOSE = {1:"洪水調節・農地防災",2:"不特定用水・河川維持用水",3:"灌漑・特定灌漑用水",4:"上水道用水",
           5:"工業用水道用水",6:"発電",7:"消流雪用水",8:"レクリエーション"}
INST = {1:"国土交通省",2:"沖縄開発庁",3:"農林水産省",4:"都道府県",5:"市区町村",6:"水資源開発公団",
        7:"その他の公共企業体",8:"土地改良区",9:"利水組合・用水組合",10:"電力会社・電源開発",
        11:"その他の企業",12:"個人",13:"その他"}
PRECISION = {1:"レベル1（最高）",2:"レベル2（高）",3:"レベル3（中）",4:"レベル4（低）",5:"レベル5（低・河川名不明）"}

def read_points(shp):
    b = shp.read_bytes(); pos = 100; pts = []
    while pos < len(b):
        _, clen = struct.unpack(">ii", b[pos:pos+8]); pos += 8
        st = struct.unpack("<i", b[pos:pos+4])[0]
        pts.append(struct.unpack("<dd", b[pos+4:pos+20]) if st == 1 else (None, None))
        pos += clen * 2
    return pts

def read_dbf(dbf):
    b = dbf.read_bytes()
    n, hl, rl = struct.unpack("<IHH", b[4:12]); fields = []; i = 32
    while b[i] != 0x0D:
        fields.append((b[i:i+11].split(b"\0")[0].decode(), b[i+16])); i += 32
    rows = []
    for k in range(n):
        r = b[hl+k*rl+1: hl+(k+1)*rl]; o = 0; d = {}
        for name, ln in fields:
            d[name] = r[o:o+ln].decode("cp932", "replace").strip(); o += ln
        rows.append(d)
    return rows

def num(s):
    """数値に変換する。W01 で「不明」を表す -9999 などの負値は None にする。"""
    try: v = float(s.replace(",", ""))
    except ValueError: return None
    return v if v >= 0 else None

def code(s):
    try: return int(s)
    except ValueError: return None

def main():
    src, out, prefs = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    shp = next(src.glob("*.shp"))
    pts, rows = read_points(shp), read_dbf(shp.with_suffix(".dbf"))
    items = []
    for (lon, lat), r in zip(pts, rows):
        addr = r["W01_013"]
        if lon is None or (prefs and not any(addr.startswith(p) for p in prefs)):
            continue
        name = r["W01_001"]
        disp = name if name.endswith(("ダム", "堰", "池", "堤")) else name + "ダム"
        year = code(r["W01_012"])
        items.append({
            "id": f"dam-{r['W01_002']}",
            "type": "dam",
            "name": disp,
            "aliases": [name],
            "prefecture": addr[:4] if addr[3:4] == "県" else addr[:3],
            "address": addr,
            "lat": round(lat, 6), "lon": round(lon, 6),
            "attributes": {
                "水系": r["W01_003"] or None,
                "河川": r["W01_004"] or None,
                "型式": TYPE.get(code(r["W01_005"])),
                "目的": [PURPOSE[c] for c in map(code, r["W01_006"].split(",")) if c in PURPOSE],
                "堤高[m]": num(r["W01_007"]),
                "堤頂長[m]": num(r["W01_008"]),
                "堤体積[千m3]": num(r["W01_009"]),
                "総貯水量[千m3]": num(r["W01_010"]),
                "事業者": INST.get(code(r["W01_011"])),
                "竣工年度": year if year and year > 0 else None,
                "位置精度": PRECISION.get(code(r["W01_014"])),
            },
        })
    items.sort(key=lambda x: x["name"])
    doc = {
        "meta": {
            "title": "構造物リスト（ダム）" + (f"：{'・'.join(prefs)}" if prefs else "：全国"),
            "source": "国土数値情報 ダムデータ（W01, 平成26年度/ダム年鑑2015）国土交通省",
            "source_url": "https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-W01.html",
            "license_note": "商用利用不可（国土数値情報 W01 の利用条件による）",
            "crs": "JGD2011 (経緯度)",
            "generated": datetime.date.today().isoformat(),
            "count": len(items),
        },
        "structures": items,
    }
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)} 件を書き出しました -> {out}")

if __name__ == "__main__":
    main()
