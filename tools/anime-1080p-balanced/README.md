# 1080p Balanced (Anime): how op 433 is made and checked

This folder rebuilds `ops/433.create-1080p-balanced-anime-profile-and-anime-release-group-tiers.sql` from public data and checks it. Everything here uses the Python standard library only.

## Inputs
- SeaDex torrent records, from the public API documented at https://seadex.moe/about
- TRaSH-Guides anime tier formats (MIT), commit 1a8f42d7ebc5e6e11a6fd0fb60470bb7bcf78906: https://github.com/TRaSH-Guides/Guides/tree/1a8f42d7ebc5e6e11a6fd0fb60470bb7bcf78906/docs/json/sonarr/cf
- Dictionarry-Hub/schema 1.1.0 and this repository's `ops/`

## Steps
1. `python3 anime_group_sizes.py out/` reads SeaDex and the TRaSH formats and writes `out/groups.csv`, the median size per episode of each group's 1080p series encodes. `groups-20261205.csv` is the copy used for op 433.
2. `python3 gen_anime_balanced.py SCHEMA/ops ops TRASH_DIR groups-20261205.csv > ops/433.<name>.sql` writes the op file and lists every group's slot on stderr (`slots-20261205.txt`). The slot rule and the reason for each number are in the script's docstring.
3. `python3 replay_433.py SCHEMA/ops ops` replays the schema and all ops into SQLite with foreign keys on, as Profilarr does before an export, once with op 433 and once up to op 431.
4. After syncing the profile to Sonarr: `ARR_URL=... ARR_API_KEY=... python3 parse_check.py cases-sonarr.tsv` checks example titles against Sonarr's own parser and format matching.

## What the profile does
- It is a copy of 1080p Balanced: same qualities, languages and format scores.
- It adds anime release group tiers. The group order comes from TRaSH's tiers. SeaDex size per episode only moves a Blu-ray group down.
- It does not ban x265 for groups in an anime tier, but a new format still bans x265 for every other group.
- It does not score Full Disc, because that format's regex matches anime encode titles such as "(BD 1080p HEVC FLAC)".

## Known limits
- Radarr parses titles such as "[LostYears] Suzume (2022) (BD 1080p HEVC AAC)" as BR-DISK. That quality is disabled in the profile, so such anime films are rejected in Radarr. Sonarr parses the same shape as Bluray-1080p.
- Sonarr only counts a format when, for each condition type, one of its optional conditions matches. The tier formats therefore use release group conditions only.
- Web releases with no source tag from groups outside the TRaSH web tiers get no base score, only small bonuses, so they stay below the profile's minimum of 200000 and are rejected. 1080p Balanced does the same: it scores an untagged SubsPlease episode 400.
