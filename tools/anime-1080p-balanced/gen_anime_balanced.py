#!/usr/bin/env python3
r"""Generate a Dictionarry op file that adds "1080p Balanced (Anime)" (towards Dictionarry-Hub/database#56).

Usage: gen_anime_balanced.py SCHEMA_OPS DB_OPS TRASH_DIR GROUPS_CSV > ops/<N>.<slug>.sql
  SCHEMA_OPS  Dictionarry-Hub/schema ops/ (1.1.0)          DB_OPS     Dictionarry-Hub/database ops/ (v2)
  TRASH_DIR   TRaSH-Guides docs/json/sonarr/cf anime-*.json (MIT), with a SHA file
  GROUPS_CSV  groups.csv from anime_group_sizes.py (SeaDex size per episode per group)
Python 3.8+, standard library only. Prints the slot of every group to stderr.

The rule (one place: SLOTS and slots() below):
  * Groups and their quality order come from TRaSH's anime tiers ("as per SeaDex"); this script never moves a
    group UP. Size per episode (SeaDex 1080p series packs, groups with >= 5 packs) only moves a BD group DOWN.
  * Size limits are relative to WEB = the median size per episode of the web-only TRaSH tier groups in
    groups.csv (1.45 GB on 2026-12-05): SMALL = 1.25 x WEB (1.81), LARGE = 1.75 x WEB (2.54). "Balanced" here means
    a Blu-ray encode at most a quarter larger than the web release comes first; up to 1.75x comes next.
  * BD tier 01-05: <= SMALL -> B1; SMALL-LARGE -> B2; no size data -> B3; > LARGE -> Large (below web).
    BD tier 06-08 -> B4, or Large when > LARGE.  Web tier 01-03 -> W1, 04-06 -> W2.
  * TRaSH "Anime LQ Groups" and "Anime Raws" -> banned (-999999).
Groups are matched with release group conditions on the WHOLE parsed group name, "^Name$" (the anime group regexes
already in the database, which no format uses yet, get that pattern; see group_regex()). Sonarr matches a format only if, for
EACH condition type, one of its non-required conditions matches, so a format must not mix group and title
conditions; TRaSH's one title-only entry ("Raw Files": M2TS/BDMV) gets its own format.
The profile is a copy of "1080p Balanced" (same qualities, languages and format scores) with:
  * the slot formats added; slots are 5000 apart, more than the largest bonus Balanced adds on top (streaming
    service + two audio formats + repack + season pack; computed below, the script stops if it reaches 5000);
  * web slots in two formats each: WEB-DL titles already get "1080p WEB-DL" (860000), so the slot adds a bonus;
    titles without a source tag (e.g. "[SubsPlease] Show - 01 (1080p)") parse as HDTV-1080p and get the full score;
  * x265 not banned for anime tier groups (most anime Blu-ray encodes are HEVC); a new format keeps x265 banned for
    every other group, so western x265 web re-encodes stay out; AV1 stays banned;
  * "Full Disc" not scored: its regex matches anime encode titles such as "(BD 1080p HEVC FLAC)". Blu-ray releases
    only score through the tier groups (encoders), and the BR-DISK quality stays disabled.
"""
import csv, glob, json, os, re, sqlite3, statistics as st, sys

SCHEMA, DBOPS, TRASH, GROUPS = sys.argv[1:5]
PROFILE, BASE = "1080p Balanced (Anime)", "1080p Balanced"
WEB_BASE = 860000                                   # "1080p WEB-DL" in 1080p Balanced (checked below)
WEB_SRC, TV_SRC, BD_SRC = ["web_dl", "webrip"], ["television"], ["bluray"]
SLOTS = [  # key, format name, score, required source(s) (any of), description
    ("B1", "Anime 1080p Balanced Tier 1", 900000, BD_SRC, "TRaSH Anime BD Tier 01-05 groups whose SeaDex 1080p series encodes are at most 1.25 times the size of a web release"),
    ("B2", "Anime 1080p Balanced Tier 2", 895000, BD_SRC, "TRaSH Anime BD Tier 01-05 groups at 1.25 to 1.75 times the size of a web release (SeaDex)"),
    ("B3", "Anime 1080p Balanced Tier 3", 890000, BD_SRC, "TRaSH Anime BD Tier 01-05 groups with fewer than 5 SeaDex 1080p series encodes (size unknown)"),
    ("B4", "Anime 1080p Balanced Tier 4", 885000, BD_SRC, "TRaSH Anime BD Tier 06-08 groups up to 1.75 times the size of a web release"),
    ("W1", "Anime 1080p Balanced Tier 5", 20000, WEB_SRC, "TRaSH Anime Web Tier 01-03 groups, WEB-DL titles (added to 1080p WEB-DL)"),
    ("W1", "Anime 1080p Balanced Tier 5 (No Source Tag)", WEB_BASE + 20000, TV_SRC, "TRaSH Anime Web Tier 01-03 groups, titles without a source tag (Sonarr parses them as HDTV)"),
    ("W2", "Anime 1080p Balanced Tier 6", 15000, WEB_SRC, "TRaSH Anime Web Tier 04-06 groups, WEB-DL titles (added to 1080p WEB-DL)"),
    ("W2", "Anime 1080p Balanced Tier 6 (No Source Tag)", WEB_BASE + 15000, TV_SRC, "TRaSH Anime Web Tier 04-06 groups, titles without a source tag (Sonarr parses them as HDTV)"),
    ("L", "Anime 1080p Large Encodes", 500000, BD_SRC, "TRaSH Anime BD tier groups above 1.75 times the size of a web release (SeaDex): taken only when no smaller release exists"),
    ("X", "Anime Banned Groups", -999999, [], "TRaSH Anime LQ Groups and Anime Raws"),
]
MIN_PACKS = 5
SMALL_X, LARGE_X = 1.25, 1.75
TITLE_ONLY = {"Raw Files"}       # TRaSH entries that describe the title, not a group
RAW_FILES_CF = "Anime Raw Files"
X265_CF = "x265 (Not an Anime Tier Group)"

q = lambda s: "NULL" if s is None else "'" + str(s).replace("'", "''") + "'"
num = lambda p: int(re.match(r"(\d+)\.", os.path.basename(p)).group(1))

# 1. the database as it is
db = sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys = ON")
for d in (SCHEMA, DBOPS):
    for f in sorted(glob.glob(os.path.join(d, "*.sql")), key=num):
        db.executescript(open(f).read())
one = lambda sql, *a: db.execute(sql, a).fetchall()
assert one("select score from quality_profile_custom_formats where quality_profile_name=? and custom_format_name='1080p WEB-DL' and arr_type='sonarr'", BASE) == [(WEB_BASE,)]
assert not one("select 1 from quality_profiles where name=?", PROFILE)
def tagged_scores(tag):
    return sorted((sc for (sc,) in one("select max(score) from quality_profile_custom_formats where quality_profile_name=? and arr_type in ('sonarr','all') and score > 0 and score < 10000 and custom_format_name in (select custom_format_name from custom_format_tags where tag_name=?) group by custom_format_name", BASE, tag)), reverse=True)
small = [sc for (sc,) in one("select score from quality_profile_custom_formats where quality_profile_name=? and arr_type in ('sonarr','all') and score > 0 and score < 10000", BASE)]
bonus = (tagged_scores("Streaming Service") or [0])[0] + sum(tagged_scores("Audio")[:2]) + 8 + 10
assert max(small) < 10000 and bonus < 5000, bonus
x265_rx = one("select regular_expression_name from condition_patterns where custom_format_name='x265' and condition_name='x265'")[0][0]

# 2. TRaSH groups -> tiers, and a release group regex per group
sha = open(os.path.join(TRASH, "SHA")).read().strip()
groups = {}   # TRaSH name -> {"trash": pattern, "bd": [tiers], "web": [tiers], "ban": bool}
for p in sorted(glob.glob(os.path.join(TRASH, "anime-*.json"))):
    d = json.load(open(p))
    m = re.match(r"Anime (BD|Web) Tier 0(\d)", d["name"])
    if not m and d["name"] not in ("Anime LQ Groups", "Anime Raws"):
        continue
    for s_ in d["specifications"]:
        if s_["implementation"] != "ReleaseTitleSpecification" or s_["negate"]:
            continue
        g = groups.setdefault(s_["name"], {"trash": [], "bd": [], "web": [], "ban": False})
        if s_["fields"]["value"] not in g["trash"]:
            g["trash"].append(s_["fields"]["value"])
        if not m: g["ban"] = True
        else: g["bd" if m.group(1) == "BD" else "web"].append(int(m.group(2)))

WRAP = re.compile(r"\\b\((.+)\)\\b")    # \b(...)\b: a name, or several spellings of one group such as (Baked|Dead|Space)Fish
RAWS = re.compile(r"([\w$+&!'.-]+)\[ \._-\]\?\((Raws|raws)\)")            # Name[ ._-]?(Raws)
def group_regex(name, pats):
    r"""Whole-name match on Sonarr's parsed release group: "^(?:...)$". A prefix match such as Dictionarry's usual
    "(?<=^|[\s.-])Tsundere\b" also matched the different group "Tsundere-Raws" in a live search."""
    for rx in pats:
        m = WRAP.fullmatch(rx)
        if m and "(?" not in m.group(1) and "|" in m.group(1): return r"^(?:%s)$" % m.group(1)
        m = RAWS.fullmatch(rx)
        if m: return r"^%s[ ._-]?%s$" % (m.group(1), m.group(2))
    return r"^%s$" % re.sub(r"([.+$()\[\]{}?*^|\\])", r"\\\1", name)

# 3. SeaDex size per group
rows = list(csv.DictReader(open(GROUPS)))
size = {}
for name, g in groups.items():
    rxs = [re.compile(r, re.I) for r in g["trash"]]
    hits = [r for r in rows if any(x.search("[%s]" % r["group"]) for x in rxs) and int(r["packs"]) >= MIN_PACKS]
    if hits:
        b = max(hits, key=lambda r: int(r["packs"]))
        size[name] = (float(b["median_gb_per_episode"]), int(b["packs"]), b["group"])
web_only = [float(r["median_gb_per_episode"]) for r in rows if int(r["packs"]) >= MIN_PACKS
            and "Web Tier" in r["trash_tiers"] and "BD Tier" not in r["trash_tiers"]]
WEB_GB = st.median(web_only)
SMALL, LARGE = round(SMALL_X * WEB_GB, 2), round(LARGE_X * WEB_GB, 2)

# 4. slot rule
def slots(name, g):
    if name in TITLE_ONLY: return []
    if g["ban"]: return ["X"] if not (g["bd"] or g["web"]) else []
    out, gb = [], size.get(name, (None,))[0]
    if g["bd"]:
        t = min(g["bd"])
        if gb is not None and gb > LARGE: out.append("L")
        elif t <= 5: out.append("B3" if gb is None else "B1" if gb <= SMALL else "B2")
        else: out.append("B4")
    if g["web"]:
        out.append("W1" if min(g["web"]) <= 3 else "W2")
    return out
member = {}
for name in sorted(groups, key=str.lower):
    s = slots(name, groups[name])
    for k in s: member.setdefault(k, []).append(name)
    sz = size.get(name)
    print("%-22s %-6s bd=%-8s web=%-6s %-40s %s" % (name, ",".join(s) or "-", groups[name]["bd"], groups[name]["web"],
          group_regex(name, groups[name]["trash"]), "%.2f GB/ep (%d packs, SeaDex %s)" % sz if sz else "no size data"), file=sys.stderr)
tiered = sorted({n for k, v in member.items() if k != "X" for n in v}, key=str.lower)

# 5. SQL, in Profilarr's own statement shapes (compare ops/108, ops/119, ops/432)
blocks = []
op = lambda label, stmts: blocks.append((label, stmts))
tag = lambda t: """insert into "tags" ("name") values (%s) on conflict ("name") do nothing""" % q(t)

existing = {n.lower(): (n, p) for n, p in one("select name, pattern from regular_expressions")}
in_use = {n.lower() for (n,) in one("select distinct regular_expression_name from condition_patterns")}
rx_name, reused, updated, new_rx = {}, [], [], []
def ensure_regex(name, pattern, what, tags):
    hit = existing.get(name.lower())
    if hit and hit[1] == pattern:
        reused.append(hit[0]); return hit[0]
    if hit and hit[0].lower() not in in_use and "Anime" in [t for (t,) in one("select tag_name from regular_expression_tags where regular_expression_name=?", hit[0])]:
        # an anime group regex already in the database that no format uses yet: give it the whole-name pattern
        updated.append(hit[0])
        op('update regular_expression "%s"' % hit[0], ['update "regular_expressions" set "pattern" = %s where "name" = %s and "pattern" = %s' % (q(pattern), q(hit[0]), q(hit[1]))])
        existing[name.lower()] = (hit[0], pattern); return hit[0]
    nm = name if not hit else "%s (Anime)" % name
    assert nm.lower() not in existing, nm
    existing[nm.lower()] = (nm, pattern); new_rx.append(nm)
    st_ = ['insert into "regular_expressions" ("name", "pattern", "description", "regex101_id") values (%s, %s, %s, NULL)'
           % (q(nm), q(pattern), q("Matches %s. From TRaSH-Guides' anime tiers (MIT, %s)" % (what, sha[:7])))]
    for t in tags:
        st_ += [tag(t), "INSERT INTO regular_expression_tags (regular_expression_name, tag_name) VALUES (%s, %s)" % (q(nm), q(t))]
    op('create regular_expression "%s"' % nm, st_)
    return nm
for name in sorted({n for v in member.values() for n in v}, key=str.lower):
    rx_name[name] = ensure_regex(name, group_regex(name, groups[name]["trash"]), "the release group %s (whole name)" % name, ("Release Group", "Anime"))

def cond(cf, cname, ctype, negate, required, extra):
    return ["INSERT INTO custom_format_conditions (custom_format_name, name, type, arr_type, negate, required) VALUES (%s, %s, %s, 'all', %d, %d)"
            % (q(cf), q(cname), q(ctype), negate, required)] + [extra]
def new_cf(cf, desc, tags):
    st_ = ['insert into "custom_formats" ("name", "description") values (%s, %s)' % (q(cf), q(desc))]
    for t in tags:
        st_ += [tag(t), "INSERT INTO custom_format_tags (custom_format_name, tag_name) VALUES (%s, %s)" % (q(cf), q(t))]
    return st_
SRC_NAME = {"bluray": "Bluray", "web_dl": "WEB-DL", "webrip": "WEBRip", "television": "HDTV"}
SOURCE_NOTE = " Group patterns from TRaSH-Guides (MIT) at %s; size per episode from SeaDex (seadex.moe) torrent file lists. Generated for %s." % (sha, PROFILE)
cf_scores = []
for key, cf, score, sources, desc in SLOTS:
    if not member.get(key): continue
    st_ = new_cf(cf, desc + "." + SOURCE_NOTE, ("1080p", "Anime", "Release Group Tier") if key != "X" else ("Anime", "Banned", "Release Group"))
    if key != "X":
        st_ += cond(cf, "1080p", "resolution", 0, 1, "INSERT INTO condition_resolutions (custom_format_name, condition_name, resolution) VALUES (%s, '1080p', '1080p')" % q(cf))
        for src in sources:
            st_ += cond(cf, SRC_NAME[src], "source", 0, int(len(sources) == 1),
                        "INSERT INTO condition_sources (custom_format_name, condition_name, source) VALUES (%s, %s, %s)" % (q(cf), q(SRC_NAME[src]), q(src)))
    for name in member[key]:
        st_ += cond(cf, rx_name[name], "release_group", 0, 0,
                    "INSERT INTO condition_patterns (custom_format_name, condition_name, regular_expression_name) VALUES (%s, %s, %s)" % (q(cf), q(rx_name[name]), q(rx_name[name])))
    op('create custom_format "%s"' % cf, st_)
    cf_scores.append((cf, "all", score))

for name in sorted(TITLE_ONLY):
    nm = ensure_regex(name, groups[name]["trash"][0], "%s in the release title" % name, ("Anime",))
    st_ = new_cf(RAW_FILES_CF, "TRaSH-Guides' anime raw-file entry (%s): untouched disc files (M2TS/BDMV) in the title." % sha[:7] + SOURCE_NOTE, ("Anime", "Banned"))
    st_ += cond(RAW_FILES_CF, nm, "release_title", 0, 1, "INSERT INTO condition_patterns (custom_format_name, condition_name, regular_expression_name) VALUES (%s, %s, %s)" % (q(RAW_FILES_CF), q(nm), q(nm)))
    op('create custom_format "%s"' % RAW_FILES_CF, st_)
    cf_scores.append((RAW_FILES_CF, "all", -999999))

st_ = new_cf(X265_CF, "x265/HEVC below 2160p from a group that is not in an anime tier format. Used by %s in place of x265, which it does not ban: most anime Blu-ray encodes are HEVC." % PROFILE, ("Anime", "Codec", "x265"))
st_ += cond(X265_CF, "x265", "release_title", 0, 1, "INSERT INTO condition_patterns (custom_format_name, condition_name, regular_expression_name) VALUES (%s, 'x265', %s)" % (q(X265_CF), q(x265_rx)))
st_ += cond(X265_CF, "Not 2160p", "resolution", 1, 1, "INSERT INTO condition_resolutions (custom_format_name, condition_name, resolution) VALUES (%s, 'Not 2160p', '2160p')" % q(X265_CF))
for name in tiered:
    st_ += cond(X265_CF, "Not " + rx_name[name], "release_group", 1, 1,
                "INSERT INTO condition_patterns (custom_format_name, condition_name, regular_expression_name) VALUES (%s, %s, %s)" % (q(X265_CF), q("Not " + rx_name[name]), q(rx_name[name])))
op('create custom_format "%s"' % X265_CF, st_)
cf_scores.append((X265_CF, "all", -999999))

# profile: copy of 1080p Balanced
qp = one("select upgrades_allowed, minimum_custom_format_score, upgrade_until_score, upgrade_score_increment from quality_profiles where name=?", BASE)[0]
pdesc = ("1080p Balanced for anime: the same qualities and scores as 1080p Balanced, plus anime release group tiers. "
         "Group order comes from TRaSH-Guides' anime tiers (as per SeaDex); SeaDex size per episode only moves a Blu-ray group down: "
         "an encode at most 1.25 times the size of a web release comes first, up to 1.75 times next, larger ones below web. "
         "Web releases from TRaSH's anime web tiers come after the Blu-ray tiers.")
st_ = ['insert into "quality_profiles" ("name", "description", "upgrades_allowed", "minimum_custom_format_score", "upgrade_until_score", "upgrade_score_increment") values (%s, %s, %d, %d, %d, %d)' % ((q(PROFILE), q(pdesc)) + tuple(qp))]
for (t,) in one("select tag_name from quality_profile_tags where quality_profile_name=? order by rowid", BASE) + [("Anime",)]:
    st_ += [tag(t), "INSERT INTO quality_profile_tags (quality_profile_name, tag_name) VALUES (%s, %s)" % (q(PROFILE), q(t))]
for (g,) in one("select name from quality_groups where quality_profile_name=? order by id", BASE):
    st_.append("INSERT INTO quality_groups (quality_profile_name, name) VALUES (%s, %s)" % (q(PROFILE), q(g)))
    for qn, pos in one("select quality_name, position from quality_group_members where quality_profile_name=? and quality_group_name=? order by position", BASE, g):
        st_.append("INSERT INTO quality_group_members (quality_profile_name, quality_group_name, quality_name, position) VALUES (%s, %s, %s, %d)" % (q(PROFILE), q(g), q(qn), pos))
for qn, gn, pos, en, uu in one("select quality_name, quality_group_name, position, enabled, upgrade_until from quality_profile_qualities where quality_profile_name=? order by position", BASE):
    st_.append("INSERT INTO quality_profile_qualities (quality_profile_name, quality_name, quality_group_name, position, enabled, upgrade_until) VALUES (%s, %s, %s, %d, %d, %d)" % (q(PROFILE), q(qn), q(gn), pos, en, uu))
for ln, ty in one("select language_name, type from quality_profile_languages where quality_profile_name=?", BASE):
    st_.append("INSERT INTO quality_profile_languages (quality_profile_name, language_name, type) VALUES (%s, %s, %s)" % (q(PROFILE), q(ln), q(ty)))
op('create quality_profile "%s"' % PROFILE, st_)

CHANGED = {"x265": 0, "Full Disc": 0}
scores = [(cf, arr, CHANGED.get(cf, sc)) for cf, arr, sc in one("select custom_format_name, arr_type, score from quality_profile_custom_formats where quality_profile_name=? order by custom_format_name, arr_type", BASE)]
for cf, arr, sc in scores + cf_scores:
    op('update quality_profile "%s"' % PROFILE, ["""INSERT INTO quality_profile_custom_formats (quality_profile_name, custom_format_name, arr_type, score)
SELECT %s, %s, %s, %d
WHERE NOT EXISTS (
  SELECT 1 FROM quality_profile_custom_formats
  WHERE quality_profile_name = %s
    AND custom_format_name = %s
    AND arr_type = %s
)""" % (q(PROFILE), q(cf), q(arr), sc, q(PROFILE), q(cf), q(arr))])

# 6. the op file
out = ["-- @operation: export", "-- @entity: batch", "-- @name: Create 1080p Balanced (Anime) Profile and Anime Release Group Tiers",
       "-- @exportedAt: 2026-12-05T00:00:00.000Z", "-- @opIds: %s" % ", ".join(str(i + 1) for i in range(len(blocks))),
       "-- generated by gen_anime_balanced.py (TRaSH-Guides %s, SeaDex size table); not exported from a Profilarr instance" % sha]
for i, (label, stmts) in enumerate(blocks, 1):
    out += ["", "-- --- BEGIN op %d ( %s )" % (i, label), ";\n\n".join(stmts) + ";", "-- --- END op %d" % i]
print("\n".join(out))
print("web median GB/ep:", WEB_GB, "limits:", SMALL, LARGE, "groups per slot:", {k: len(v) for k, v in member.items()},
      "regexes reused:", len(reused), "updated (unused anime regexes):", len(updated), "new:", len(new_rx), "renamed for a name clash:", sorted(n for n in new_rx if n.endswith(" (Anime)")),
      "largest bonus:", bonus, file=sys.stderr)
