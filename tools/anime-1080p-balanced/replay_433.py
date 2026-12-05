#!/usr/bin/env python3
"""Replay Dictionarry schema + ops into SQLite (foreign keys on) with and without op 433; print checks.
Usage (in a database checkout): replay_433.py SCHEMA_OPS OPS_DIR"""
import glob, os, re, sqlite3, sys
num = lambda p: int(re.match(r"(\d+)\.", os.path.basename(p)).group(1))
def replay(upto):
    c = sqlite3.connect(":memory:"); c.execute("PRAGMA foreign_keys=ON"); n, last = 0, None
    for d in sys.argv[1:3]:
        for f in sorted(glob.glob(d + "/*.sql"), key=num):
            if d == sys.argv[2] and num(f) > upto: continue
            c.executescript(open(f).read()); n += 1; last = os.path.basename(f)
    return c, n, last
c, n, last = replay(10**9); c0, n0, last0 = replay(431)
P, B = "1080p Balanced (Anime)", "1080p Balanced"
qq = "select quality_name,quality_group_name,position,enabled,upgrade_until from quality_profile_qualities where quality_profile_name=? order by position"
print("applied %d files, last %s; control (to op 431): %d files, last %s" % (n, last, n0, last0))
print("FK violations:", c.execute("PRAGMA foreign_key_check").fetchall())
print("anime profile present:", bool(c.execute("select 1 from quality_profiles where name=?", (P,)).fetchall()), "| control:", bool(c0.execute("select 1 from quality_profiles where name=?", (P,)).fetchall()))
print("qualities identical to 1080p Balanced:", c.execute(qq, (P,)).fetchall() == c.execute(qq, (B,)).fetchall())
print("scores changed vs 1080p Balanced:", c.execute("select a.custom_format_name,a.arr_type,b.score,a.score from quality_profile_custom_formats a join quality_profile_custom_formats b on b.quality_profile_name=? and b.custom_format_name=a.custom_format_name and b.arr_type=a.arr_type where a.quality_profile_name=? and a.score<>b.score", (B, P)).fetchall())
print("added formats:", c.execute("select custom_format_name,score from quality_profile_custom_formats where quality_profile_name=? and custom_format_name not in (select custom_format_name from quality_profile_custom_formats where quality_profile_name=?) order by score desc", (P, B)).fetchall())
print("condition types per new format:", c.execute("select custom_format_name,group_concat(type||'x'||n) from (select custom_format_name,type,count(*) n from custom_format_conditions where custom_format_name like 'Anime%' or custom_format_name like 'x265 (Not%' group by 1,2) group by 1").fetchall())
sig = "select count(*),sum(score) from quality_profile_custom_formats where quality_profile_name=?"
print("1080p Balanced unchanged:", c.execute(sig, (B,)).fetchone() == c0.execute(sig, (B,)).fetchone())
before = dict(c0.execute("select name, pattern from regular_expressions").fetchall())
changed = [nm for nm, pat in c.execute("select name, pattern from regular_expressions") if nm in before and before[nm] != pat]
used_before = {nm for (nm,) in c0.execute("select distinct regular_expression_name from condition_patterns")}
print("existing regexes given a new pattern: %d; of those used by a format before op 433: %s" % (len(changed), [nm for nm in changed if nm in used_before]))
