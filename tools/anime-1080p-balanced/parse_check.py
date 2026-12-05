#!/usr/bin/env python3
"""Check release titles against an arr's own parser after syncing the profile: for each line of a TSV file
"expected format(s) <TAB> unexpected format(s) <TAB> title", call /api/v3/parse and compare the matched formats.
Usage: ARR_URL=http://host:8989 ARR_API_KEY=... parse_check.py cases.tsv     (standard library only)"""
import json, os, sys, urllib.parse, urllib.request
url, key = os.environ["ARR_URL"].rstrip("/"), os.environ["ARR_API_KEY"]
bad = 0
for line in open(sys.argv[1]):
    if not line.strip() or line.startswith("#"): continue
    want, dont, title = line.rstrip("\n").split("\t")
    req = urllib.request.Request("%s/api/v3/parse?%s" % (url, urllib.parse.urlencode({"title": title})), headers={"X-Api-Key": key})
    d = json.load(urllib.request.urlopen(req, timeout=30))
    got = {f["name"] for f in d.get("customFormats") or []}
    info = d.get("parsedEpisodeInfo") or d.get("parsedMovieInfo") or {}
    miss = [w for w in want.split(",") if w and w not in got]
    extra = [w for w in dont.split(",") if w and w in got]
    ok = not miss and not extra
    bad += not ok
    print("%s  group=%s quality=%s  %s%s" % ("ok  " if ok else "FAIL", info.get("releaseGroup"), (info.get("quality") or {}).get("quality", {}).get("name"),
          title, "" if ok else "  missing=%s unexpected=%s" % (miss, extra)))
sys.exit(1 if bad else 0)
