# -*- coding: utf-8 -*-
"""Supremacy 1914 — 多對局 / 多日戰況面板 (v9.5, 繁體中文, 作戰指揮室風格).

讀取 games/{gameID}/data/day_{N}.json（按「對局」分資料夾、按「遊戲日」儲存，非真實日），
將所有對局與天數內嵌進 JS，提供「對局切換器」+「遊戲日切換器」。
"""
import json
import os
import sys
import glob
import re

from config import load_config, ROOT, GAMES_DIR, HTML_PATH

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


_track = load_config().get("trackGameID")
TRACK_GAME_ID = str(_track) if _track is not None else None  # 面板預設開啟的對局；None = 取 gameID 最大者
TOP = 15
TOP_KDA = 10


def fix_alpha(c, a):
    if not c:
        return "rgba(150,150,150,1)"
    if "255)" in c:
        return c.replace("255)", f"{a})")
    if c.startswith("rgb(") and not c.startswith("rgba("):
        return c[:-1] + f",{a})"
    return c


def load_day(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_province_counts(day_data):
    """回傳 {str(playerID): 領地數}。被消滅（領地=0）的玩家不會出現在鍵中。"""
    return {str(k): v for k, v in day_data.get("provinceCounts", {}).items()}


def build_payload(day_data, prev_provinces=None, prev_relations=None):
    players = day_data.get("players", [])
    player_lookup = {p["id"]: p for p in players}
    stats_src = day_data.get("playerStats", {})
    relations = day_data.get("relations", {})
    coalitions = day_data.get("coalitions", [])
    scores = {str(k): v for k, v in day_data.get("scores", {}).items()}
    province_counts = get_province_counts(day_data)
    # 存活判斷：前一天領地數 > 0 才續留資料列表。
    # 無前一天（首份快照）時改以當日領地判斷。被消滅（領地=0）玩家直接剔除，
    # 不進任何統計（戰力排行、領土、趨勢、聯盟增幅、全部玩家表皆忽略該國）。
    prev_pc = prev_provinces if prev_provinces is not None else province_counts
    def is_alive(pid):
        return prev_pc.get(str(pid), 0) > 0

    team_to_name = {c["teamID"]: c["name"] for c in coalitions}
    team_to_score = {c["teamID"]: c["score"] for c in coalitions}
    team_to_members = {c["teamID"]: c["memberIDs"] for c in coalitions}
    team_to_color = {c["teamID"]: c["primaryColor"] for c in coalitions}

    def team_label(tid):
        if not tid:
            return None
        return team_to_name.get(tid, f"聯盟 #{tid}")

    def get_stats(pid):
        s = stats_src.get(str(pid), {})
        return {
            "kills": s.get("unit2killed", 0),
            "losses": s.get("unit2lost", 0),
            "captured": s.get("provincesCaptured", 0),
            "lost": s.get("provincesLost", 0),
        }

    def kda_val(pid):
        s = get_stats(pid)
        return round(s["kills"] / max(s["losses"], 1), 2)

    def get_provinces(pid):
        return province_counts.get(str(pid), 0)

    def get_score(pid):
        return scores.get(str(pid), 0)

    def player_row(p):
        s = get_stats(p["id"])
        enemies = []
        rels = relations.get("neighborRelations", {}).get(str(p["id"]), {})
        # 前一天外交關係：用於標註「本日新成為敵對」的玩家（上一天非敵對、本日敵對 → 粗體）
        prev_rels = {}
        if prev_relations:
            prev_rels = prev_relations.get("neighborRelations", {}).get(str(p["id"]), {})
        for trg, rt in rels.items():
            t = player_lookup.get(int(trg))
            if not t or int(trg) == p["id"]:
                continue
            if t.get("ai"):   # 跳過非人類（AI）玩家，外交關係只列人類
                continue
            # 去除已亡國玩家：當日領地數為 0 者不列於任何外交關係
            if province_counts.get(str(int(trg)), 0) <= 0:
                continue
            if rt == -2:
                was_enemy = prev_rels.get(str(trg)) == -2
                enemies.append({"id": t["id"], "nation": t["nation"], "name": t["name"], "isNew": not was_enemy})
        return {
            "id": p["id"], "name": p["name"], "nation": p["nation"], "team": p["team"],
            "score": get_score(p["id"]),
            "kills": s["kills"], "losses": s["losses"], "kda": kda_val(p["id"]),
            "captured": s["captured"], "lost": s["lost"], "provinces": get_provinces(p["id"]),
            "enemies": enemies,
        }

    all_human = [player_row(p) for p in players if not p["ai"] and p["id"] != 0 and is_alive(p["id"])]
    all_human.sort(key=lambda r: r["score"], reverse=True)

    # ── charts data ──
    # 名稱標籤不入 payload：僅附玩家 id，前端依「國家/玩家優先」設定動態格式化
    by_kda = sorted(all_human, key=lambda r: r["kda"], reverse=True)[:TOP_KDA]

    top5_kills = sorted(all_human, key=lambda r: r["kills"], reverse=True)[:5]
    top5_losses = sorted(all_human, key=lambda r: r["losses"], reverse=True)[:5]

    by_provinces = sorted([r for r in all_human if r["provinces"] > 0], key=lambda r: r["provinces"], reverse=True)[:TOP]
    prov_vals = [r["provinces"] for r in by_provinces]

    coal_sorted = sorted(coalitions, key=lambda c: c["score"], reverse=True)
    coal_labels = [c["name"] for c in coal_sorted]
    coal_scores = [c["score"] for c in coal_sorted]
    coal_colors = [fix_alpha(c["primaryColor"], 0.82) for c in coal_sorted]
    coal_solid = [fix_alpha(c["primaryColor"], 1) for c in coal_sorted]

    by_score = sorted(all_human, key=lambda r: r["score"], reverse=True)[:TOP]
    score_vals = [r["score"] for r in by_score]

    # ── coalition detail (for JS) ──
    # 「我的聯盟」標註由前端依使用者選擇的 myID 計算；成員名稱由前端依 roster 動態格式化
    coal_detail = []
    for c in coal_sorted:
        coal_detail.append({
            "name": c["name"], "score": c["score"], "teamID": c["teamID"],
            "solid": fix_alpha(c["primaryColor"], 1),
            "memberCount": len(c["memberIDs"]), "memberIDs": c["memberIDs"],
        })

    # ── full table rows (for JS sortable) ──
    def kda_cls(v):
        return "kda-g" if v >= 2 else ("kda-o" if v >= 1 else "kda-b")

    table_rows = []
    for r in all_human:
        table_rows.append({
            "id": r["id"], "name": r["name"], "nation": r["nation"], "team": r["team"],
            "teamLabel": team_label(r["team"]),
            "score": r["score"], "kills": r["kills"], "losses": r["losses"],
            "kda": r["kda"], "kdaCls": kda_cls(r["kda"]),
            "captured": r["captured"], "lost": r["lost"], "provinces": r["provinces"],
            "enemies": [{"id": e["id"], "nation": e["nation"], "name": e["name"], "isNew": e.get("isNew", False)} for e in r["enemies"]],
        })

    # ── 亡國名單：前一天領地 > 0，本日領地歸零（或已不在領地統計中）的人類玩家 ──
    defeated = []
    if prev_provinces is not None:
        for pid, cnt in prev_provinces.items():
            if cnt > 0 and province_counts.get(str(pid), 0) <= 0:
                p = player_lookup.get(int(pid))
                if p and not p.get("ai") and p["id"] != 0:
                    defeated.append({"id": p["id"], "name": p["name"], "nation": p["nation"]})

    payload = {
        "meta": {
            "day": day_data.get("day"),
            "vp": day_data.get("victoryPoints"),
            "playerCount": len(all_human),
            "reportedAt": day_data.get("reportedAt"),
        },
        "charts": {
            "kda": {"ids": [r["id"] for r in by_kda], "kills": [r["kills"] for r in by_kda], "losses": [r["losses"] for r in by_kda]},
            "prov": {"ids": [r["id"] for r in by_provinces], "vals": prov_vals},
            "coal": {"labels": coal_labels, "scores": coal_scores, "colors": coal_colors, "solid": coal_solid},
            "score": {"ids": [r["id"] for r in by_score], "vals": score_vals},
        },
        # 全員名冊（含 AI / 已亡國）：前端格式化聯盟成員等任意 id 的名稱
        "roster": {str(p["id"]): {"name": p["name"], "nation": p["nation"]} for p in players},
        "top5Kills": [{"id": r["id"], "name": r["name"], "nation": r["nation"], "val": r["kills"]} for r in top5_kills],
        "top5Losses": [{"id": r["id"], "name": r["name"], "nation": r["nation"], "val": r["losses"]} for r in top5_losses],
        "coalitions": coal_detail,
        "tableRows": table_rows,
        "defeated": defeated,
    }
    return payload


# ── 渲染模板（共用）──
TEMPLATE_PATH = os.path.join(ROOT, "dashboard_template.html")


def render_template(games, gorder, extra_json="null", default_game=None):
    """讀取外部 HTML 模板並注入資料；同時檢查是否有未替換的佔位符。"""
    with open(TEMPLATE_PATH, encoding="utf-8") as f:
        html = f.read()
    values = {
        "__GAMES_JSON__": json.dumps(games, ensure_ascii=False),
        "__GAME_ORDER_JSON__": json.dumps(gorder),
        "__DEFAULT_GAME_JSON__": json.dumps(default_game),
        "__EXTRA_JSON__": extra_json,
    }
    for key, value in values.items():
        html = html.replace(key, value)
    # 防止佔位符拼錯而靜默留在成品中
    leftover = re.findall(r"__[A-Z][A-Z_]*__", html)
    if leftover:
        raise RuntimeError(f"模板仍有未替換的佔位符：{sorted(set(leftover))}")
    return html


# ── 全量建構：讀取所有對局 / 遊戲日基準檔，產生主面板 ──
def build_all():
    GAMES = {}
    GAME_ORDER = []
    for game_dir in sorted(glob.glob(os.path.join(GAMES_DIR, "*"))):
        gid = os.path.basename(game_dir)
        # 僅納入「當日首次報告」的基準檔 day_{N}.json；
        # 同日額外報告 day_{N}_{時間戳}.json 不進趨勢/變化，故排除。
        day_files = sorted(
            (f for f in glob.glob(os.path.join(game_dir, "data", "day_*.json"))
             if re.match(r"day_\d+\.json$", os.path.basename(f))),
            # 關鍵：必須「按遊戲日數字」排序，不能按檔名字串排序！
            # 字串排序會把 day_2 排到 day_19 之後（"day_1" < "day_2"），
            # 使 day_20 的前一天（prev_pc）錯接成 day_2，導致領地/亡國比對全錯。
            key=lambda f: int(re.search(r"day_(\d+)", os.path.basename(f)).group(1))
        )
        if not day_files:
            continue
        days = {}
        order = []
        prev_pc = None
        prev_rel = None
        for df in day_files:
            dd = load_day(df)
            day_num = dd.get("day")
            if day_num is None:
                continue
            days[str(day_num)] = build_payload(dd, prev_provinces=prev_pc, prev_relations=prev_rel)
            prev_pc = get_province_counts(dd)
            prev_rel = dd.get("relations")
            order.append(day_num)
        if not order:
            continue
        order.sort()
        GAMES[gid] = {"gameID": gid, "days": days, "order": order}

    # 對局排序：依 gameID 數值升序（穩定、可預期）
    def _gid_key(g):
        return int(g) if g.isdigit() else g
    GAME_ORDER = sorted(GAMES.keys(), key=_gid_key)
    # 預設開啟的對局：config.json 的 trackGameID（存在於資料時），否則交給前端取最大 gameID
    default_game = TRACK_GAME_ID if TRACK_GAME_ID in GAMES else None

    out_path = HTML_PATH
    if not GAMES:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("<!DOCTYPE html><html lang='zh-Hant'><head><meta charset='UTF-8'>"
                    "<title>尚無資料</title></head><body style='background:#0c0f16;color:#e7e9ee;"
                    "font-family:sans-serif;padding:48px'><h1>尚無對局資料</h1>"
                    "<p>請先執行 <code>python extract_day.py</code> 擷取遊戲數據。</p></body></html>")
        print("[WARN] 找不到任何 games/*/data/day_*.json，僅輸出空白提示頁。")
        return

    html = render_template(GAMES, GAME_ORDER, "null", default_game=default_game)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[OK] {out_path} ({os.path.getsize(out_path)/1024:.1f} KB)")
    print(f"  Games available: {GAME_ORDER}")
    for gid in GAME_ORDER:
        g = GAMES[gid]
        print(f"   對局 {gid}: 天數={g['order']} · 最新日玩家數={g['days'][str(g['order'][-1])]['meta']['playerCount']}")


# ── 單檔建構：針對某一份快照（含額外報告）產生獨立可檢視 HTML ──
def build_single(path):
    if not os.path.exists(path):
        print(f"[ERR] 找不到資料檔：{path}")
        sys.exit(1)
    day_data = load_day(path)
    day = day_data.get("day")
    if day is None:
        print("[ERR] 資料檔缺少 day 欄位，無法渲染。")
        sys.exit(1)

    # 由路徑推導對局編號：games/<gid>/data/day_*.json
    data_dir = os.path.dirname(os.path.abspath(path))
    game_dir = os.path.dirname(data_dir)
    gid = os.path.basename(game_dir)
    # 單檔快照：嘗試載入同對局前一個基準日，套用「前一天領地=0 則移除」規則
    prev_pc = None
    prev_rel = None
    try:
        all_df = sorted(glob.glob(os.path.join(game_dir, "data", "day_*.json")),
                        key=lambda x: int(re.match(r"day_(\d+)", os.path.basename(x)).group(1)))
        for f in reversed(all_df):
            if not re.match(r"day_\d+\.json$", os.path.basename(f)):
                continue
            fd = load_day(f)
            if fd.get("day") == day - 1:
                prev_pc = get_province_counts(fd)
                prev_rel = fd.get("relations")
                break
    except Exception:
        prev_pc = None
        prev_rel = None
    payload = build_payload(day_data, prev_provinces=prev_pc, prev_relations=prev_rel)

    games = {gid: {"gameID": gid, "days": {str(day): payload}, "order": [day]}}
    gorder = [gid]

    # 額外報告（同日加時間戳者）標註資訊，改由前端 JS 依語言渲染（i18n）
    reported = day_data.get("reportedAt") or "時間未記錄"
    ts_disp = (reported.replace("T", " ").replace("+08:00", " (GMT+8)")
               if reported != "時間未記錄" else "時間未記錄")
    is_extra = re.match(r"day_\d+_\d{8}_\d{6}\.json$", os.path.basename(path)) is not None
    extra_json = json.dumps({"day": day, "ts": ts_disp}, ensure_ascii=False) if is_extra else "null"

    html = render_template(games, gorder, extra_json)
    out_path = re.sub(r"\.json$", ".html", path)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[OK] 獨立快照 {out_path} ({os.path.getsize(out_path)/1024:.1f} KB)  [對局 {gid} · 遊戲日 {day}]")


def main():
    if "--single" in sys.argv:
        idx = sys.argv.index("--single")
        if idx + 1 >= len(sys.argv):
            print("[ERR] --single 需要接一個資料檔路徑")
            sys.exit(1)
        build_single(sys.argv[idx + 1])
    else:
        build_all()



if __name__ == "__main__":
    main()

