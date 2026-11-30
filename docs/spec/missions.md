# Missions, rewards and leveling: clean-room mechanics spec

Status: draft 1 (2026-11-29). Written from reading the legacy server services, the legacy mission/XP data and the decompiled legacy client, then restated in our own words. Implement from this text alone. Combat rules are in `combat.md`.

Conventions: `floor`, `round` (half up), and `roll()` (random integer 1..100) have the same meaning as in `combat.md`. **[unverified]** marks anything not confirmed. **GT-xx** examples are meant to become golden tests.

---

## 1. Mission data

Each mission row has:

| Field | Meaning |
|---|---|
| `id` | Stable key (legacy keys look like `msn_<n>`. Lookups must treat `msn_7` and `msn_07` as the same mission.) |
| `grade` | Category, see §2 |
| `level` | Minimum character level to start |
| `enemies` | Ordered list of enemy IDs fought (0–3) |
| `rewards` | `{ xp, gold, tp, ss, materials? }` |
| `premium` | Only for paying accounts **[unverified]** whether we keep this |
| `visible` | Shown in the mission list (hidden rows are used by exams/special flows) |
| `bg`, `dialogs` | Presentation only (we replace all text and art) |

The legacy data has 89 rows: 60 of the main grades, 17 special-currency/daily rows, and 12 hidden rows used by rank exams and friend duels.

## 2. Mission types (grades)

| Grade (our generic name) | Legacy count | Level range | Rewards pattern |
|---|---|---|---|
| Grade C | 20 | 1–20 (one mission per level) | XP and gold rise with level (20 → 660 XP) |
| Grade B | 20 | 21–40 | 720 → 1580 XP |
| Grade A | 20 | 41–60 | 1660 → 3200 XP |
| Grade S | 5 | 80–84 | very high XP (≈83k–100k), small gold. Played as a staged map that costs energy (§4) |
| Currency-1 missions ("tp") | 6 | 10–20 | give the talent currency (20–30) plus gold or XP |
| Currency-2 missions ("ss") | 5 | 80 | give the sage currency (30) plus 10k XP and 10k gold |
| Daily | 1 | 1 | material drops only. Limited number of runs per day **[unverified]**: the server currently sends an empty "remaining today" list |
| Hidden: rank-exam stages | 11 | 20 / 40 | no rewards through the normal finish flow (exams grant rank, see `stats-and-leveling.md`) |
| Hidden: friend duel | 1 | 1 | no rewards |

The UI lists missions by grade. A mission above the character's level is shown but locked.

## 3. Mission flow

1. **Select:** the player picks a mission and may bring **up to 2 helpers** (recruited friends' characters or NPC helpers) as allies in slots 1–2.
2. **Start request** (client → server): character, mission ID, the enemy IDs and stats the client will fight, a hash, and the session.
   Server checks:
   - the mission exists (with ID normalisation);
   - `character.level ≥ mission.level`, otherwise "level too low";
   - the enemy list matches the mission's list exactly (same count, same order);
   - each enemy's HP and agility match the enemy table (anti-tamper);
   - the hash matches, when one is sent.
   On success the server creates a one-time **battle token** (stored for 30 minutes) with the mission's XP and gold reward, and returns the token.
3. **Battle:** fought fully on the client using `combat.md`. Multi-battle missions (the staged Grade S map) carry each player unit's remaining HP/CP/SP into the next fight.
4. **Finish request** (only after a **win**): character, mission ID, token, a hash, and a "score" (total damage dealt to enemies).
   Server checks that the token and mission match and that the hash matches. Then it grants the rewards (§5), clears the token, and **removes all recruited helpers** (they are used up per mission).
5. **Loss or run:** no finish request and no rewards. The UI shows a "lost" screen. Helpers are not consumed in that case **[unverified]**.

Server response on finish: `{ xpGained, goldGained, items[] }`, the new level, the new XP, a `level_up` flag, and the account's premium-currency balance.

## 4. Energy

- **Normal missions (C/B/A, currency, daily) cost no energy.** Grind is limited only by time (and daily counters for the daily type).
- **Grade S staged map** uses its own energy pool:
  - max energy = **25**, starts full;
  - stage costs: stage 1 → 10, stage 2 → 12, stage 3 → 14, stage 4 → 16, stage 5 → 25;
  - stage 4 is a chain of 7 battles and stage 5 a chain of 4, with HP/CP carried between them;
  - energy is refilled with two refill items (small and full) **[unverified amounts]**;
  - the client blocks entry when `energy < cost`.
- **[unverified / server gap]:** the current server stores the energy value but never deducts it or regenerates it over time. We need to design deduction (on start), regeneration (e.g. +N per X minutes, or a daily reset), and refill amounts ourselves.

**GT-M01 Grade S energy check (max 25):** energy 25, stage 5 (cost 25) → allowed, 0 left. Energy 14, stage 3 (cost 14) → allowed, 0 left. Energy 15, stage 4 (cost 16) → blocked.

## 5. Rewards

On a successful finish:

1. `gold += mission.rewards.gold` (if the token has no stored value, the fallback is 20 gold).
2. `xpGain = mission.rewards.xp` (fallback 20). If the character has an **active XP boost** (it has an expiry time and a rate `r` in %, with `r > 0`):
   `xpGain = floor(xpGain · (1 + r/100))`.
3. Character XP: add `xpGain` using the leveling rule (§6).
4. Equipped pet XP: add the same `xpGain` using the pet leveling rule (§6.3).
5. Items: the response has an item list, but the current server always returns it empty. The data's `tp`, `ss` and `materials` rewards are **not granted** by the current finish flow **[unverified / server gap]**. Our implementation should grant them. Proposal: add `tp` and `ss` to the matching currencies and give each listed material ×1.

**GT-M02 XP boost:** (300 XP, r 20) → 360. (1040, r 50) → 1560. (7, r 15) → floor(8.05) = 8.

### 5.1 Generic reward strings (used by events, daily rewards, gifts)

Rewards elsewhere are written as `<id>[:qty]` (qty defaults to 1, and any value ≤ 0 counts as 1). If the ID contains a gender placeholder, replace it with the character's gender (0/1) first.

| ID pattern | Effect |
|---|---|
| `gold_<N>` | gold += N·qty |
| `tokens_<N>` | premium currency (on the account, not the character) += N·qty |
| `tp_<N>` | talent currency += N·qty |
| `ss_<N>` | sage currency += N·qty |
| `xp_<N>` | if not at the rank cap: add N·qty XP (§6) |
| `xp_percent_<P>` or `xp_<P>%` | if not at the rank cap: add `floor(req(level) · P/100) · qty` XP, where `req` is from §6 (fallback req = 1000 if the level is missing from the table) |
| `pet_<id>` | give that pet (level 1, 0 XP) if not already owned |
| `skill_<id>` | teach that skill if not already known |
| anything else | add `qty` of that item to the inventory. The category comes from the ID prefix (weapon/back/accessory/set/hair/material/essential), otherwise from the item table |

The number `N` is taken as the digits after the prefix.

**GT-M03 Percent XP at level 10 (req 2843):** 10% ×1 → 284. 10% ×2 → 568. 1% ×1 → 28.

## 6. XP and level-up

### 6.1 Storage model

**Important correction to the brief:** in the legacy server and client, `xp` is **cumulative** (total XP earned over the whole character). It is **not** progress within the current level. The XP table gives, for each level `L`, the **total XP needed to leave level L** (`req(L)`). The evidence:
- leveling only adds XP and compares it against `req(level)`. It never subtracts on level-up;
- the XP bar shows `xp / req(level)`, so a fresh level-up starts the bar partly filled (that matches cumulative totals);
- at the rank cap, XP is clamped to `req(level)`, the threshold of the current level.

Pets work the same way, with their own table.

If we want "progress within the level" in our game, we can convert for display: `progress = xp − req(L−1)` (with `req(0) = 0`), `needed = req(L) − req(L−1)`. Decide in the open questions.

### 6.2 Character leveling

```
xp += gain
while level < rankCap and xp ≥ req(level):
    level += 1
if level ≥ rankCap and xp > req(level):
    xp = req(level)               # overflow is lost at the cap
levelUp = (level went up at least once)
```
- Missing table entries count as "unreachable" (999,999,999).
- One attribute point per level gained **[unverified]** (the client sets free points equal to the number of levels gained. The rules belong in `stats-and-leveling.md`).

**Rank caps** (rank tiers are generic names. Rank exams move a character up a tier):

| Rank tier (legacy code) | Level cap |
|---|---|
| Tier 1 (1) | 20 |
| Tier 2 (3) | 40 |
| Tier 3 (5) | 60 |
| Tier 4 (7) | 80 |
| Tier 5+ (8, 10, …) | 85 |

The XP table has data up to level 120, but no tier currently goes above 85.

**XP table (character, `req(L)` = total XP to leave level L), levels 1–85:**

```
L : req          L : req          L : req          L : req
1 : 15           23: 18080        45: 197801       67: 1646789
2 : 304          24: 20401        46: 218652       68: 1807388
3 : 493          25: 22981        47: 241587       69: 1983211
4 : 711          26: 25845        48: 266806       70: 2175702
5 : 961          27: 29024        49: 294530       71: 3857490
6 : 1247         28: 32548        50: 325000       72: 5539279
7 : 1574         29: 36454        51: 358478       73: 7221067
8 : 1945         30: 40780        52: 395253       74: 8902856
9 : 2366         31: 45569        53: 435640       75: 10584644
10: 2843         32: 50867        54: 479982       76: 34958287
11: 3382         33: 56725        55: 528656       77: 38667739
12: 3989         34: 63201        56: 582073       78: 42377192
13: 4673         35: 70354        57: 640648       79: 46086644
14: 5542         36: 78254        58: 704980       80: 49796096
15: 6306         37: 86973        59: 775497       81: 69149957
16: 7273         38: 96593        60: 858822       82: 73172858
17: 8537         39: 107202       61: 973598       83: 77195758
18: 9569         40: 118899       62: 1030523      84: 81218659
19: 10922        41: 131790       63: 1132364      85: 85241560
20: 12433        42: 145991       64: 1243956
21: 14117        43: 161632       65: 1366211
22: 15992        44: 178850       66: 1500266
```
(Levels 86–120 continue from about 89.5M to 298.7M and are not needed while the cap is 85. These numbers are game-balance data. Re-tune them freely for our game.)

**GT-M04 Level-up** (start level, start xp, gain, cap → end level, end xp):
- (1, 0, +20, cap 20) → level 2, xp 20 (20 ≥ 15. 20 < 304).
- (5, 900, +300, cap 20) → level 6, xp 1200 (1200 ≥ 961. 1200 < 1247).
- (1, 0, +500, cap 20) → level 4, xp 500 (passes 15, 304, 493. Stops at 711).

**GT-M05 Rank cap clamp:**
- (20, 12000, +660, cap 20) → level 20, xp 12433 (clamped to req(20)).
- (19, 10900, +2000, cap 20) → level 20, xp 12433 (12900 ≥ 10922 → level 20 = cap. 12900 > 12433 → clamp).
- (20, 12433, +100, cap 40) → level 21, xp 12533 (once the tier is raised, leveling continues: 12533 ≥ 12433 → 21. 12533 < 14117).

### 6.3 Pet leveling

Same loop as §6.2, using the pet table (`petReq(L)`), with a hard cap at level **85** and **no clamp** at the cap. Pets earn the same `xpGain` as the character on every mission finish.

Pet table, first levels: 1:28, 2:61, 3:99, 4:142, 5:192, 6:249, 7:315, 8:389, 9:473, 10:569, … 40:23780, … 60:110291, … 80:1831845, 85:3541560 (full table in the legacy XP data, re-tune freely).

**GT-M06 Pet level-up:** (1, 0, +100) → level 4, xp 100 (≥28, ≥61, ≥99. <142). (4, 100, +50) → level 5, xp 150 (≥142. <192). (10, 500, +20) → level 10, xp 520 (<569).

---

## 7. Other battle modes that reuse this flow (pointer only)

Hunting grounds, a creature-garden hunt, friend battles, clan/crew battles, arena and seasonal events all use the same battle engine. They have their own start/finish rules and rewards (often with the XP boost from §5). They are out of scope here and belong in `economy.md`, `clan-crew.md` and `pvp.md`.

---

## Open questions

1. ~~**XP storage**~~ **Decided (2026-11-29): keep XP cumulative** as described in §6.1. Per-level progress is a display-only conversion.
2. **Grade S energy:** design regeneration, deduction timing (on start or on finish?), refunds on loss, and refill item amounts. The legacy server does none of this.
3. **Currency and material rewards** (`tp`, `ss`, `materials`) are in the data but not granted by the current finish flow. Confirm we grant them, and in what quantities for materials.
4. **Daily mission limit:** how many runs per day, and when the daily reset happens?
5. **Helpers on loss:** are recruited helpers kept or consumed when the player loses or runs?
6. **Rank cap above tier 5:** the table goes to 120 but the cap is 85. Do we plan higher tiers?
7. **Anti-cheat:** the legacy server trusts the client's battle result (it checks only the token, hash and enemy stats). Should our server re-simulate battles or cap rewards per time window?
8. **Premium-only missions:** keep the `premium` flag or drop it?
