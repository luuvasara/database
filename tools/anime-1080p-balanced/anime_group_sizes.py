#!/usr/bin/env python3
"""Size per episode of anime release groups, from SeaDex's public API, joined with TRaSH-Guides' anime tiers.

Usage:  python3 anime_group_sizes.py [OUTDIR]      (Python 3.8+, standard library only)

1. Reads SeaDex's torrents collection (https://seadex.moe/api/collections/torrents/records, documented at
   https://seadex.moe/about), 200 per request, one request every 3 s (about 50 requests).
2. Reads TRaSH-Guides' 17 Sonarr anime tier/list formats at a pinned commit (MIT licence).
3. Per torrent: video files (.mkv/.mp4/.avi) of at least 100 MB; size per episode = their median.
   Only 1080p, non-remux torrents with 3+ such files (series, not films) count. Resolution and remux are read
   from file names.
4. Per group: median, 25th and 75th percentile of that size. Writes OUTDIR/groups.csv and prints a summary
   per TRaSH tier for groups with at least 5 such torrents.
"""
import csv, json, os, re, statistics as st, sys, time, urllib.request

TRASH_SHA = "1a8f42d7ebc5e6e11a6fd0fb60470bb7bcf78906"
TRASH = ["anime-bd-tier-0%d" % i for i in range(1, 9)] + ["anime-web-tier-0%d" % i for i in range(1, 7)] + \
        ["anime-lq-groups", "anime-raws", "anime-dual-audio"]
UA = {"User-Agent": "anime-group-sizes/1 (read-only, slow)"}
MIN_PACKS = 5


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def seadex_torrents():
    rows, page = [], 1
    while True:
        d = get("https://seadex.moe/api/collections/torrents/records?perPage=200&page=%d&sort=created" % page)
        rows += d["items"]
        print("seadex page %d/%d" % (page, d["totalPages"]), file=sys.stderr)
        if page >= d["totalPages"]:
            break
        page += 1
        time.sleep(3)
    if len(rows) != d["totalItems"]:
        sys.exit("got %d of %d torrents" % (len(rows), d["totalItems"]))
    return rows


def trash_tiers():
    tiers = {}
    for name in TRASH:
        d = get("https://raw.githubusercontent.com/TRaSH-Guides/Guides/%s/docs/json/sonarr/cf/%s.json" % (TRASH_SHA, name))
        tiers[d["name"]] = [re.compile(s["fields"]["value"], re.I) for s in d["specifications"]
                            if s["implementation"] == "ReleaseTitleSpecification" and not s["negate"]]
    return tiers


VID, P1080, REMUX = re.compile(r"\.(mkv|mp4|avi)$", re.I), re.compile(r"1080p|1920x10[78]0|\b1080\b", re.I), re.compile(r"remux", re.I)
P2160, P720 = re.compile(r"2160p|3840x2160|\b4k\b", re.I), re.compile(r"720p|1280x720", re.I)

out = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(out, exist_ok=True)
tiers = trash_tiers()
sizes = {}
torrents = seadex_torrents()
for t in torrents:
    vids = [f for f in (t.get("files") or []) if VID.search(f.get("name", "")) and f.get("length", 0) >= 100e6]
    names = " ".join(f["name"] for f in vids[:3])
    if len(vids) < 3 or REMUX.search(names) or P2160.search(names) or not P1080.search(names):
        continue
    sizes.setdefault((t.get("releaseGroup") or "").strip() or "(none)", []).append(st.median(f["length"] for f in vids) / 1e9)

rows = []
for g, s in sizes.items():
    q = st.quantiles(s, n=4) if len(s) >= 4 else [None, None, None]
    tier = sorted(n for n, rxs in tiers.items() if any(rx.search("[%s]" % g) for rx in rxs))
    rows.append({"group": g, "packs": len(s), "median_gb_per_episode": round(st.median(s), 2),
                 "p25": q[0] and round(q[0], 2), "p75": q[2] and round(q[2], 2), "trash_tiers": "; ".join(tier)})
rows.sort(key=lambda r: (-r["packs"], r["group"]))
with open(os.path.join(out, "groups.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

big = [r for r in rows if r["packs"] >= MIN_PACKS]
print("SeaDex torrents: %d; groups with >= %d 1080p non-remux series packs: %d (in a TRaSH tier: %d)" % (
    len(torrents), MIN_PACKS, len(big), sum(bool(r["trash_tiers"]) for r in big)))
for k in range(1, 9):
    sel = [r for r in big if "Anime BD Tier 0%d" % k in r["trash_tiers"]]
    if sel:
        print("BD Tier 0%d: %d groups, median %.2f GB/episode, %d at or below 1.6" % (
            k, len(sel), st.median(r["median_gb_per_episode"] for r in sel), sum(r["median_gb_per_episode"] <= 1.6 for r in sel)))
web = [r for r in big if "Web Tier" in r["trash_tiers"] and "BD Tier" not in r["trash_tiers"]]
print("Web tiers, web-only groups: %d groups, median %.2f GB/episode" % (len(web), st.median(r["median_gb_per_episode"] for r in web)))
print("wrote", os.path.join(out, "groups.csv"))
