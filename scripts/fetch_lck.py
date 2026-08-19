#!/usr/bin/env python3
"""
fetch_lck.py — Leaguepedia에서 LCK 2026 경기 지표를 가져와 lck-data.json 을 만든다.

계정 매칭이 필요 없다. 프로 경기 데이터는 소환사명이 아니라 선수 이름으로 저장돼 있다.

사용법
    python3 fetch_lck.py --inspect        먼저 이걸 실행해서 대회 이름과 필드를 확인
    python3 fetch_lck.py                  실제 수집 → lck-data.json 생성
    python3 fetch_lck.py --year 2026      다른 연도

필요한 것: requests (pip install requests)
"""

import argparse
import json
import sys
import time
from collections import defaultdict

try:
    import requests
except ImportError:
    sys.exit("requests가 필요하다:  pip install requests")

API = "https://lol.fandom.com/api.php"
UA = {"User-Agent": "lck-top-position/0.1 (personal fan project)"}

# Leaguepedia 팀 표기 → 사이트에서 쓰는 약자
# 스폰서명이 바뀌면 여기만 고치면 된다
TEAM_MAP = {
    "Gen.G": "GEN",
    "T1": "T1",
    "Hanwha Life Esports": "HLE",
    "kt Rolster": "KT",
    "KT Rolster": "KT",
    "Nongshim RedForce": "NS",
    "Nongshim Red Force": "NS",
    "Dplus KIA": "DK",
    "BNK FEARX": "BFX",
    "OKSavingsBank BRION": "BRO",
    "HANJIN BRION": "BRO",
    "BRION": "BRO",
    "DRX": "DRX",
    "KIWOOM DRX": "DRX",
    "DN Freecs": "DNF",
    "DN SOOPers": "DNF",
}

ROLE_MAP = {"Top": "TOP", "Jungle": "JGL", "Mid": "MID", "Bot": "ADC", "Support": "SUP"}


def cargo(tables, fields, where, limit=500, order_by=None):
    """Cargo API를 오프셋 페이징으로 전부 긁어온다."""
    rows, offset = [], 0
    while True:
        params = {
            "action": "cargoquery",
            "format": "json",
            "tables": tables,
            "fields": fields,
            "where": where,
            "limit": limit,
            "offset": offset,
        }
        if order_by:
            params["order_by"] = order_by
        r = requests.get(API, params=params, headers=UA, timeout=30)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            sys.exit(f"Cargo 오류: {data['error'].get('info', data['error'])}")
        batch = [item["title"] for item in data.get("cargoquery", [])]
        rows.extend(batch)
        if len(batch) < limit:
            return rows
        offset += limit
        time.sleep(0.4)  # 위키에 부담 주지 않기


def find_tournaments(year):
    """해당 연도 LCK 대회의 OverviewPage 목록을 찾는다."""
    rows = cargo(
        tables="Tournaments=T",
        fields="T.OverviewPage,T.Name,T.DateStart",
        where=f'T.League="League of Legends Champions Korea" AND T.Year="{year}"',
    )
    return rows


def num(v, default=0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def collect(pages):
    """대회별 ScoreboardPlayers를 모아 선수 단위로 집계한다."""
    where = " OR ".join(f'SP.OverviewPage="{p}"' for p in pages)
    fields = ",".join([
        "SP.OverviewPage", "SP.Link", "SP.Team", "SP.Champion",
        "SP.Kills", "SP.Deaths", "SP.Assists", "SP.Gold", "SP.CS",
        "SP.DamageToChampions", "SP.VisionScore", "SP.IngameRole",
        "SP.PlayerWin", "SP.GameId",
    ])
    return cargo(tables="ScoreboardPlayers=SP", fields=fields, where=where)


def game_lengths(pages):
    """GameId → 경기 길이(분). 분당 지표 계산에 필요하다."""
    where = " OR ".join(f'SG.OverviewPage="{p}"' for p in pages)
    rows = cargo(
        tables="ScoreboardGames=SG",
        fields="SG.GameId,SG.Gamelength Number=Len",
        where=where,
    )
    out = {}
    for r in rows:
        gid = r.get("GameId")
        ln = num(r.get("Len"))
        if gid and ln:
            out[gid] = ln
    return out


def aggregate(rows, lengths):
    agg = defaultdict(lambda: {
        "games": 0, "wins": 0, "k": 0, "d": 0, "a": 0,
        "gold": 0, "cs": 0, "dmg": 0, "vs": 0, "mins": 0.0,
        "champs": defaultdict(lambda: [0, 0]),  # [판수, 승수]
        "team": None, "pos": None,
    })
    # 팀 단위 골드/딜 합계 → 점유율 계산용
    team_game = defaultdict(lambda: {"gold": 0, "dmg": 0})

    for r in rows:
        link = (r.get("Link") or "").strip()
        if not link:
            continue
        team = TEAM_MAP.get((r.get("Team") or "").strip())
        pos = ROLE_MAP.get((r.get("IngameRole") or "").strip())
        if not team or not pos:
            continue

        p = agg[link]
        p["team"], p["pos"] = team, pos
        win = str(r.get("PlayerWin", "")).lower() in ("yes", "1", "true")
        gid = r.get("GameId")
        mins = lengths.get(gid, 0)

        p["games"] += 1
        p["wins"] += 1 if win else 0
        p["k"] += num(r.get("Kills"))
        p["d"] += num(r.get("Deaths"))
        p["a"] += num(r.get("Assists"))
        p["gold"] += num(r.get("Gold"))
        p["cs"] += num(r.get("CS"))
        p["dmg"] += num(r.get("DamageToChampions"))
        p["vs"] += num(r.get("VisionScore"))
        p["mins"] += mins

        champ = (r.get("Champion") or "").strip()
        if champ:
            c = p["champs"][champ]
            c[0] += 1
            c[1] += 1 if win else 0

        if gid:
            tg = team_game[(gid, team)]
            tg["gold"] += num(r.get("Gold"))
            tg["dmg"] += num(r.get("DamageToChampions"))

    return agg, team_game


def build(agg, rows, team_game):
    """선수별 최종 지표를 만든다. 팀 점유율은 경기 단위로 다시 훑어 계산."""
    share = defaultdict(lambda: {"gold": 0.0, "dmg": 0.0, "n": 0})
    for r in rows:
        link = (r.get("Link") or "").strip()
        team = TEAM_MAP.get((r.get("Team") or "").strip())
        gid = r.get("GameId")
        if not (link and team and gid):
            continue
        tg = team_game.get((gid, team))
        if not tg:
            continue
        s = share[link]
        if tg["gold"]:
            s["gold"] += num(r.get("Gold")) / tg["gold"]
        if tg["dmg"]:
            s["dmg"] += num(r.get("DamageToChampions")) / tg["dmg"]
        s["n"] += 1

    out = {}
    for link, p in agg.items():
        g = p["games"]
        if g < 3:            # 표본이 너무 적으면 제외
            continue
        mins = p["mins"] or (g * 30)   # 길이를 못 받았으면 30분으로 근사
        s = share[link]
        n = s["n"] or 1
        champs = sorted(
            ([c, v[0], round(v[1] / v[0] * 100)] for c, v in p["champs"].items()),
            key=lambda x: -x[1],
        )[:6]
        out[link] = {
            "team": p["team"],
            "pos": p["pos"],
            "games": g,
            "winRate": round(p["wins"] / g * 100, 1),
            "kda": round((p["k"] + p["a"]) / max(p["d"], 1), 2),
            "killsPG": round(p["k"] / g, 2),
            "deathsPG": round(p["d"] / g, 2),
            "assistsPG": round(p["a"] / g, 2),
            "csPerMin": round(p["cs"] / mins, 2),
            "goldPerMin": round(p["gold"] / mins, 1),
            "dpm": round(p["dmg"] / mins, 1),
            "visionPerMin": round(p["vs"] / mins, 2),
            "goldShare": round(s["gold"] / n * 100, 1),
            "damageShare": round(s["dmg"] / n * 100, 1),
            "champions": champs,
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", default="2026")
    ap.add_argument("--inspect", action="store_true",
                    help="대회 목록과 원본 필드만 출력하고 종료")
    ap.add_argument("--out", default="lck-data.json")
    args = ap.parse_args()

    print(f"[1/4] {args.year} LCK 대회 검색 …")
    tours = find_tournaments(args.year)
    if not tours:
        sys.exit("대회를 못 찾았다. --year 를 확인하거나 Leaguepedia에서 League 표기를 확인해봐.")
    for t in tours:
        print(f"      · {t.get('OverviewPage')}   ({t.get('Name')})")
    pages = [t["OverviewPage"] for t in tours if t.get("OverviewPage")]

    print(f"[2/4] 경기 길이 수집 …")
    lengths = game_lengths(pages)
    print(f"      {len(lengths)}경기")

    print(f"[3/4] 선수 스코어보드 수집 …")
    rows = collect(pages)
    print(f"      {len(rows)}행")

    if args.inspect:
        print("\n--- 원본 첫 행의 전체 필드 ---")
        print(json.dumps(rows[0], ensure_ascii=False, indent=2))
        print("\n--- 팀 표기 목록 (TEAM_MAP에 없는 건 버려진다) ---")
        seen = sorted({(r.get("Team") or "").strip() for r in rows})
        for t in seen:
            mark = "OK " if t in TEAM_MAP else "MISS"
            print(f"      [{mark}] {t}")
        return

    print(f"[4/4] 집계 …")
    agg, team_game = aggregate(rows, lengths)
    data = build(agg, rows, team_game)

    payload = {
        "source": "Leaguepedia (lol.fandom.com) Cargo API",
        "year": args.year,
        "tournaments": pages,
        "fetchedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "players": data,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"\n완료 → {args.out}  (선수 {len(data)}명)")
    by_pos = defaultdict(int)
    for v in data.values():
        by_pos[v["pos"]] += 1
    print("      " + "  ".join(f"{k} {v}" for k, v in sorted(by_pos.items())))


if __name__ == "__main__":
    main()
