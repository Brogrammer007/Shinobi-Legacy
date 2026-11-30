# Stats and leveling: clean-room mechanics spec

Status: draft 1 (2026-11-29). Written from reading the legacy server services and the decompiled legacy client, then restated in our own words. Implement from this text alone. Related specs: `combat.md` (how stats are used in battle), `missions.md` §6 (XP gain and the level-up loop, cumulative XP, decided), `status-effects.md` (temporary stat changes).

Conventions: `round` = half up, `floor`, `ceil`. **[unverified]** marks anything not confirmed. **GT-Lxx** are golden-test examples. Rank names are generic ("tier 1…5"). Pick our own names later.

---

## 1. Character record (progression fields)

| Field | Start value | Notes |
|---|---|---|
| `level` | 1 | |
| `xp` | 0 | Cumulative (see `missions.md` §6.1) |
| `rank` | tier 1 | Stored as a legacy code: 1, 3, 5, 7, 9 (and unused 8, 10). See §4 |
| `points_wind/fire/lightning/water/earth` | 0 | Assigned attribute points |
| `points_free` | 1 | Unassigned points |
| `element_1..3` | element chosen at creation, then empty | Element slots, §3 |
| `gold` | 1000 | |
| `tp` (talent currency), `ss` (sage currency) | 0 | Spent in `talents.md` |
| starter gear | basic weapon, back item, outfit, accessory | The weapon gives the weapon-attack damage |
| starter skill | the basic attack skill of the chosen element | |

---

## 2. Attribute points

### 2.1 Budget

- A character has **exactly `level` attribute points in total**: one per level, including level 1.
- `points_free = level − (wind + fire + lightning + water + earth)`.
- Points can be moved freely and as often as the player likes: add, remove, "all into one" and "reset all" are **free**. The legacy game charged nothing for re-spec.
- On level-up, the new points show up as free points.

**Server rule (new, fixes a legacy gap):** the legacy server stored whatever numbers the client sent. Our server must reject a point update unless every value is ≥ 0 and `wind + fire + lightning + water + earth + free == level`.

**GT-L01 Free points:** (L 10, assigned 3+2+2+2+1 = 10) → free 0. (L 10, assigned 7) → free 3. A new character (L 1, assigned 0) → free 1.
**GT-L02 Server validation:** (L 10, 5/3/0/0/2, free 0) → accept. (L 10, 5/3/0/0/2, free 1) → reject (sum 11). (L 10, −1/5/5/0/1, free 0) → reject (negative value).

### 2.2 What each attribute does

| Attribute | Per point |
|---|---|
| **Earth** | +30 max HP. +0.4% counter-damage chance (attacker takes 30% of the damage back). +1% damage on earth skills |
| **Water** | +30 max CP. +0.4% cleanse chance at turn start (`ceil`). +1% damage on water skills. +1% healing on the character's own heals |
| **Wind** | +1 agility. +0.4% dodge (`round`). +1% damage on wind skills |
| **Lightning** | +0.4% crit chance (`round`). +0.8% crit damage bonus (`round`). +1% damage on lightning skills |
| **Fire** | +0.4% damage on **every** attack. +0.4% overheat chance (`ceil`, +30% damage for that turn). +1% damage on fire skills |

### 2.3 Derived stats (base, before gear/talents/effects)

| Stat | Formula |
|---|---|
| Max HP | `60 + 40·L + 30·earth` |
| Max CP | `60 + 40·L + 30·water` |
| Agility | `9 + L + wind` |
| Max SP | `1000 + 40·(L − 80)` for L ≥ 80 (none below) |
| Dodge % | `5 + round(0.4·wind)` |
| Crit % | `5 + round(0.4·lightning)` |
| Crit damage bonus % | `50 + round(0.8·lightning)` |
| Cleanse % | `ceil(0.4·water)` |
| Overheat % | `ceil(0.4·fire)` |
| Counter % | `0.4·earth` (not rounded. A chance is compared against a whole-number roll, so fractions effectively round down) |
| Accuracy % | `0` |
| All-attack damage bonus % | `0.4·fire` |
| Element skill bonus % | points in that element |
| Healing bonus | `+round(heal · water / 100)` on the character's own heal effects **[unverified]**: legacy applies it to instant heals. Whether regen ticks get it too is unconfirmed |

**GT-L03 Full stat sheet:**
- L 10, wind 3 / fire 2 / lightning 2 / water 2 / earth 1 → HP 490, CP 520, agility 22, dodge 6, crit 6, crit dmg 52, cleanse 1, overheat 1, counter 0.4 (effectively 0).
- L 40, wind 40, others 0 → HP 1660, CP 1660, agility 89, dodge 21, crit 5, crit dmg 50, cleanse 0, overheat 0.
- L 80, fire/lightning/water/earth 20 each → HP 3860, CP 3860, agility 89, dodge 5, crit 13, crit dmg 66, cleanse 8, overheat 8, counter 8, max SP 1000.

**GT-L04 Healing bonus:** (heal 200, water 25) → 250. (131, water 7) → 140 (131 + round(9.17)). (1000, water 50) → 1500.

---

## 3. Elements

- There are five elements (wind, fire, lightning, earth, water). Skill types 1–5 map to them (`combat.md` §5.1).
- A character has **element slots**: 2 for free accounts, 3 for premium accounts. Creation fills slot 1 and grants that element's basic skill.
- Learning a skill of an element the character does not have yet **claims a free slot**. With no free slot, the purchase is refused ("element limit").
- Element slots limit which element skills can be learned. They do **not** change damage. Damage scales only with attribute points (§2.2).
- **[unverified]** The legacy game had no visible way to clear a slot (re-spec of elements). Decide whether we offer one.

**GT-L05 Element slot check:** free account with slots {fire, –} learns a water skill → slots {fire, water}, allowed. The same account with {fire, water} learns an earth skill → refused. A premium account with {fire, water, –} learns an earth skill → {fire, water, earth}, allowed.

Skill purchase rules that belong here: the character's level must be ≥ the skill's `level`. Premium-only skills need a premium account. Price in gold and/or premium currency. Owning the skill already → refused.

---

## 4. Ranks (tiers) and the level cap

| Tier | Legacy code | Level cap | Promotion exam |
|---|---|---|---|
| 1 | 1 | 20 | — (start) |
| 2 | 3 | 40 | Exam A: needs tier 1 and level ≥ 20. 5 stages |
| 3 | 5 | 60 | Exam B: needs tier 2 and level ≥ 40. 5 stages |
| 4 | 7 | 80 | Exam C: needs tier 3 and level ≥ 60. 13 stages |
| 5 | 9 | 85 | Exam D: needs tier 4 and level ≥ 80. 12 stages |
| (unused) | 8, 10 | 85 | no exam exists. Reserved |

- The level cap (`missions.md` §6.2) is the **only** mechanical effect of a tier. XP above the cap is clamped to `req(cap)`, so it doesn't pile up. Once promoted, the stored XP immediately levels the character past the old cap if it is high enough.
- Tier also gates content: some missions, shops and features need a tier. Those requirements live with each feature.

**GT-L06 Exam eligibility:** (tier 1, L 20) → Exam A open. (tier 1, L 19) → closed. (tier 2, L 60) → Exam B open (being over the level is fine). (tier 3, L 59) → Exam C closed.

### 4.1 Exam structure

- An exam is a list of **stages** with a status each: `locked`, `open`, `done`. When the exam is first opened, stage 1 is `open` and the rest are `locked`.
- Starting a stage needs it to be `open` (or `done`, for a replay). Stages are battles, puzzles or timed challenges. Their content is per exam and out of scope here.
- Finishing a stage sets it to `done` and opens the next one.
- When every stage is `done`, the character is **promoted** to the next tier, either automatically on the last stage or through an explicit "claim promotion" call. Promotion grants one-time rewards:
  - Exam A: an outfit, a weapon, a skill, 200 premium currency.
  - Exam B: a skill, a material, 200 premium currency.
  - Exam C: a skill and an outfit.
  - Exam D: a weapon, an outfit and a back item.
  These are content data. Replace them with our own items.
- **Replay:** a character already at or above the exam's target tier can redo the exam. Progress resets and no rewards are given.
- **Extra time:** timed stages (exams C and D) can be extended for **30 premium currency** per purchase **[unverified: how much time it adds]**.
- **Server rule (fixes a legacy gap):** promotion must check tier, level and that all stages are done on the server. Rewards are granted at most once per character.

---

## 5. Level-up effects (summary)

Each level gained gives:
- +40 max HP and +40 max CP, through the formulas in §2.3;
- +1 agility;
- +1 attribute point (free);
- from level 80: +40 max SP per level (SP itself starts at 80);
- access to skills, gear and missions with a higher level requirement.

HP and CP are not stored between battles. Every battle starts at full HP/CP (except chained battles, `missions.md` §3).

**Legacy client bug (do not copy):** after a battle the client set free points to "levels gained this battle", overwriting any points the player had saved. In our version, free points always come from the formula in §2.1.

---

## 6. Gear and stats

- Equipment slots: **weapon, back item, accessory, outfit, hair** (plus face, hair colour and skin colour as cosmetics). Only **weapon, back item and accessory** carry stats/effects. Outfit and hair are cosmetic only.
- The **weapon** also sets the weapon-attack base damage (the item's `damage`, `combat.md` §5) and its attack animation type.
- Every item has a level requirement (`level`). The character must meet it to equip the item.
- Gear effects use the same effect format as `status-effects.md`, marked `passive`. The common stat effects are max HP/CP up/down, agility up/down, crit/dodge/accuracy/cleanse up/down, damage dealt up, and damage taken down. Combat triggers (burn, bleed, drain, lifesteal…) go through the damage pipeline in `combat.md`.

### 6.1 Order of stat modifiers

For HP, CP and agility, build the final value in this order. Each percent step uses the **running** value:

1. Base formula (§2.3).
2. Talent modifiers (`talents.md`).
3. Sage modifiers (`talents.md`).
4. Weapon effects, then back item, then accessory. Within each item, apply its effects in order: flat `+amount` / `−amount`, percent `±floor(amount · current / 100)`. A "disable weapon effects" debuff skips step 4's weapon part.
5. Temporary battle effects (`status-effects.md` §5.4 and §5.6).

For chance stats (dodge, crit, accuracy, cleanse): base + talent + gear `±amount` points, then battle effects.

**GT-L07 Gear stacking (HP):**
- Base 1160. Weapon +10% → 1276. Back +100 → 1376. Accessory +5% → 1376 + floor(68.8) = 1444.
- Base 100. Weapon +20% → 120.
- Base 3660. Weapon +500 → 4160. Back +15% → 4784. Accessory −200 → 4584.

**GT-L08 Gear stacking (agility):** base 37. Weapon +10% → 40, accessory +3 → 43. Base 99: +5 → 104, +8% → 112, +2% → 114.

---

## Open questions

1. **Element re-spec:** should players be able to clear or swap an element slot, and at what cost?
2. **Healing bonus scope:** does the water bonus apply to regen ticks and lifesteal, or only to direct heals?
3. **Exam extra time:** how many seconds per purchase, and do we keep paying with premium currency?
4. **Tier names and the unused codes 8 and 10:** do we plan tiers above 5 (and a cap above 85, since the XP table goes to 120)?
5. **Pet stats and pet leveling** go in `pets.md` (pet XP is in `missions.md` §6.3).
6. **Talent/sage stat modifiers** (step 2–3 in §6.1) are specified in `talents.md`.
