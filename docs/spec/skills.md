# Skills: clean-room mechanics spec

Status: draft 1 (2026-11-29). Written from reading the legacy skill data, the legacy server services and the decompiled legacy client, then restated in our own words. Implement from this text alone. Related specs: `combat.md` (damage pipeline, CP, cooldowns, skill types), `status-effects.md` (what each effect does), `stats-and-leveling.md` §3 (element slots, purchase checks), `talents.md` (talent and sage skills).

Conventions: `round` = half up, `floor`. `roll()` = uniform integer 1..100; a chance succeeds when `chance ≥ roll()`. **[unverified]** marks anything not confirmed. **GT-Kxx** are golden-test examples. Skills are referred to by role or ID, never by their legacy names. Pick our own names and texts later.

---

## 1. Skill families

Every skill has a `type`. The type decides where the skill comes from, which bar it sits on and which rules apply.

| type | Family | Where it lives | Spec |
|---|---|---|---|
| 1–5 | Element skill (wind, fire, lightning, earth, water) | Equipped bar | this file + `combat.md` |
| 6 | Physical skill (costs HP too) | Equipped bar | this file + `combat.md` §5.1 |
| 7 | Illusion skill (mostly effects, can be reflected) | Equipped bar | this file + `status-effects.md` |
| 9 | Talent skill | Talent bar, unlocked through talents | `talents.md` |
| 10 | Class skill | One class slot | §6 |
| 11 | Sage skill (costs SP) | Sage bar, level 80+ | `talents.md` |

There is no type 8.

Legacy data size, for scale: about 1,165 skills. Roughly 440 illusion, 270 physical, about 65 per element (water about 75), 87 talent, 22 sage and 5 class skills. Only about 260 are sold in the shop. The rest come from events, clans, crews, packages, leaderboards, exams and upgrades (§4). We will ship a much smaller catalogue, but the rules must handle all families.

---

## 2. Skill data record

| Field | Meaning |
|---|---|
| `id` | Stable string ID |
| `type` | Family, §1 |
| `level` | Minimum character level to learn and to use |
| `damage` | Flat base damage before the pipeline in `combat.md` §6.3. 0 for pure effect skills |
| `cp_cost` | Base CP cost (`combat.md` §7.1) |
| `cooldown` | Own turns before it can be used again (`combat.md` §7.2). Very large values (99, 999, 9999) mean "once per battle" in practice |
| `target` | `Single`, `All` or `Self` (§3) |
| `multi_hit` | Optional flag. True = the skill's damage hits the whole side (§3) |
| `hit_chance` | Accuracy bonus that lowers the defender's dodge (`combat.md` §6.1) |
| `cannot_dodge` | **New flag (ours).** The legacy client kept a hard-coded list of about 20 skill IDs that can't be dodged. We store it in the data instead |
| `effects` | List of effect entries (§2.1) |
| `price_gold`, `price_premium` | Shop price. Either can be 0 |
| `buyable` | Sold in the normal shop |
| `premium_only` | Needs a premium account to buy (only one legacy skill uses it) |
| `source` | Where non-shop skills come from: event, clan, crew, package, leaderboard, exam, upgrade… (content only) |
| `pvp_price` | Optional price in the PvP shop (see `pvp.md`) |
| presentation | Animation ID, hit position (melee/ranged/stay in place), icon, name, description. No effect on mechanics |

Two legacy fields have no mechanical meaning that we could find. A per-skill `chance` appears on 7 skills; combat code only reads the chance on each effect, not this one **[unverified]**. A `na` flag appears on 49 skills and only reaches UI code **[unverified]**: probably "not available" or "new" labels. Don't implement either until we know what they did.

### 2.1 Effect entry

Each entry in `effects`:

| Field | Meaning |
|---|---|
| `effect` | Which effect (see the family catalogue in `status-effects.md`) |
| `kind` | `buff` or `debuff` |
| `target` | `self` (the caster's side), `enemy` (the defending side), or `owner` (the master of a summon/pet) |
| `multi_hit` | Optional. True = applies to every unit on that side. False or missing = only the one unit |
| `amount`, `calc_type` | Strength; `percent` or `number` |
| `duration` | Turns (timing rules in `status-effects.md` §3) |
| `chance` | Percent chance. Missing = 100 |
| `passive` | True = not applied on cast. Used by gear and talents, ignored when a skill is cast |

**The effect's own `target` and `multi_hit` decide who it reaches. The skill's `target` and `multi_hit` don't.** Example: an area attack (skill `multi_hit` = true) whose stun entry has no `multi_hit` stuns only the chosen target, while its damage hits everyone.

---

## 3. Targets and resolving a cast

### 3.1 Who gets hit by the damage

| Skill `target` | Skill `multi_hit` | Damage goes to |
|---|---|---|
| `Single` | false / missing | The selected enemy |
| `Single` | true | Every living enemy |
| `All` | (always true in data) | Every living enemy |
| `Self` | false / missing | Nobody (pure self/buff skill) |
| `Self` | true | The caster's whole side (used by team heals and team buffs) |

Data rule for our catalogue: `target = All` always comes with `multi_hit = true`. The legacy data already did this (111 of 111).

### 3.2 Order of one cast

1. Check that the skill can be used (§3.3). Pay CP (and HP for physical skills, SP for sage skills) and start the cooldown (`combat.md` §5, §7).
2. Apply the caster's own instant cleanse effects first, if the skill has any.
3. If the skill is not `Self`, roll dodge **separately for each unit that would take damage** (`combat.md` §6.1). Skip the roll for `cannot_dodge` skills.
4. For each unit that did not dodge: run the damage pipeline (`combat.md` §6.3). Dodged units take nothing and show a dodge.
5. Apply the weapon's on-hit effects if this was a weapon attack (not for skills).
6. Apply each effect entry, in data order, to the units picked by §2.1:
   - Debuffs skip units that are dead or that dodged this cast.
   - Roll the effect's `chance` separately for each unit.
   - Illusion debuffs can be reflected onto the caster (`status-effects.md`).
7. End-of-action checks (deaths, counters, after-action effects).

**Legacy bug (do not copy):** for an area skill with a single-target debuff, the legacy client put that debuff on whichever enemy was processed **last**, not on the chosen target. Ours always uses the chosen target. If the chosen target dodged, the debuff is lost.

**GT-K01 Who gets the effects** (3 enemies E1–E3, E2 chosen):
- Area attack, stun entry without `multi_hit`. E1 dodges, others hit → damage to E2 and E3. Stun is rolled for E2 only.
- Same, but E2 dodges → damage to E1 and E3. No stun.
- Single-target attack with a burn entry marked `multi_hit` → damage to E2 only. Burn is rolled for E1, E2 and E3 (each one that did not dodge). There was only one dodge roll, for E2, because only E2 takes damage. **[unverified]** In legacy, non-damaged units never roll dodge, so they can't dodge the effect.

### 3.3 Can this skill be used now?

A skill on the equipped bar is usable when all of these hold:
- remaining cooldown is 0;
- the caster has enough CP for the adjusted cost (`combat.md` §7.1); physical skills also need the HP cost to be payable **[unverified]**: legacy takes the HP even if it kills;
- no effect blocks it:
  - "element lock" effects block types 1–5 only;
  - "full silence" style effects block every skill;
  - a "talent lock" effect blocks talent and sage skills (types 9 and 11).

  The exact family list is in `status-effects.md` §4.
- the character is at least the skill's `level` (checked when learning; we check at battle start too).

If an AI unit picks a skill it can't pay for, it charges instead (`combat.md` §5.2).

**Legacy bug (do not copy):** the "talent lock" check was written so that talent skills were refused whether or not the lock was active, and sage skills always looked locked on the cooldown display. Talent skills never sat on the equipped bar, so players didn't notice. Ours: types 9 and 11 are blocked **only** while the lock effect is active.

---

## 4. Owning skills

### 4.1 Ways to get a skill

1. **Shop purchase**: only skills with `buyable = true`. Checks, in order:
   - not already owned;
   - premium-only skills need a premium account;
   - level ≥ skill `level`;
   - element slot free or already holding that element (`stats-and-leveling.md` §3);
   - enough gold **and** premium currency;
   - then pay both and add the skill.
2. **Upgrade** of an owned skill along an upgrade chain (§4.2).
3. **Reward**: missions, exams, events, packages, gacha, mail (`missions.md` reward strings).
4. **Starter skill**: the basic skill of the element picked at creation.

**Server rule (fixes a legacy gap):** the legacy buy service never checked `buyable`, so a client could buy event-only skills by sending their ID. Ours refuses any shop purchase of a skill with `buyable = false`.

**Reward skills and element slots:** the legacy reward code gives a skill without touching element slots. An element skill from a reward can then be owned in an element the character has no slot for. **[unverified]** We could not find any battle rule that stops it being used. Our default, until decided: rewards ignore slots, and the skill works normally. See open question 2.

A character never loses a skill, except when an upgrade replaces it (§4.2). There is no "forget skill".

**GT-K02 Shop purchase** (free account, L 25, slots {fire, –}, 5,000 gold, 50 premium):
- Buyable water skill, level 20, 3,000 gold → OK. Slots become {fire, water}; 2,000 gold left.
- Then a buyable earth skill, level 10, 500 gold → refused: no free element slot.
- A fire skill with `buyable = false` → refused, even though level and price are fine.

### 4.2 Upgrade chains

Some skills are steps in an **upgrade chain**: an ordered list `[step 1, step 2, …, step n]`, typically 2–6 steps.
- Step 1 is an ordinary skill (usually buyable).
- Upgrading to step k (k ≥ 2) needs:
  - owning step k−1;
  - level ≥ step k's `level`;
  - enough gold and premium currency for step k's price.
- On success, step k−1 is **removed** and step k is added. Every equipped slot and every saved preset (§5) that held step k−1 now holds step k.
- Upgrades don't claim an element slot. Owning step 1 already did.
- The legacy chains rose by about +10 required level per step, with growing damage, CP cost and effect strength, and were paid in premium currency. That is content, so we set our own numbers.

**Server rule (fixes a legacy gap):** the legacy upgrade service also accepted step 1 as an "upgrade". That gave the skill with no element-slot check and no `buyable` check. Ours only accepts k ≥ 2. Step 1 must come from the shop or a reward.

**Legacy gap:** the legacy upgrade replaced the skill on the current bar only, not inside saved presets. Ours updates presets too.

**GT-K03 Upgrade** (chain [S1, S2, S3]):
- Owns S1 (equipped in slot 4 and in preset 2), L meets S2 → S1 removed, S2 added. Slot 4 and preset 2 now hold S2.
- Owns S1 only, asks for S3 → refused (S2 not owned).
- Asks for S1 through the upgrade call → refused (step 1 is not an upgrade).

---

## 5. Equipped bar and presets

- A character equips **1 to 8** skills from owned skills of types 1–7 for battle. Talent, sage and class skills have their own bars.
- Order on the bar is the player's choice and has no effect on mechanics.
- **Presets** (saved bars): premium accounts only. Up to **4** presets. Creating preset n costs `100 · (n − 1)` premium currency (0, 100, 200, 300). A new preset starts as a copy of the current bar. Loading a preset makes it the current bar. Saving a preset also sets the current bar.

**Server rule (fixes a legacy gap):** the legacy server stored any skill list the client sent. Ours rejects an equip or preset save unless:
- the list has 1–8 entries;
- there are no duplicates;
- every skill is owned;
- every skill is of type 1–7;
- the character meets each skill's `level`.

**GT-K04 Equip validation:** 8 owned element/physical/illusion skills → OK. 9 skills → refused. 0 skills → refused. 3 skills with one listed twice → refused. A talent skill in the list → refused. A skill not owned → refused.
**GT-K05 Preset cost** (premium account): 1st preset → 0. 2nd → 100. 4th → 300. A 5th → refused (limit 4). Any preset on a free account → refused.

---

## 6. Class skills

A character can choose one **class**, which gives one class skill on its own button.

### 6.1 Choosing a class

- Needs **tier 4** (legacy code 7) and **level ≥ 60**.
- The first choice is free. Changing later costs **2,000 premium currency** on a premium account and **3,000** on a free account.
- Choosing the class already held → refused.
- **[unverified]** The legacy rank check was "code ≥ 7", so the unused codes 8 and 10 also passed. Tier 5 (code 9) qualifies.

**GT-K06 Class change:** (tier 4, L 60, no class) → free. (tier 4, L 70, has class A, premium, picks B) → −2,000. (same, free account) → −3,000. (tier 3, L 75) → refused. (tier 4, L 59) → refused. (has A, picks A) → refused.

### 6.2 General class-skill rules

- **Once per battle**, unless stated otherwise below. Using it takes the character's action, except the scout class (C3), which is free.
- Costs no CP.
- Only the player's own main character has one. Allies and enemies don't.

### 6.3 The five classes (roles, our names to be chosen)

| ID | Role | What it does |
|---|---|---|
| C1 | Healer | Heals the **caster's whole side** by `70 · L − 3200` HP (instant heal, `status-effects.md` heal rules). |
| C2 | Cleanser | Removes **all** negative effects from the caster. **Can be used while stunned, frozen, silenced or confused**: if the caster would lose the turn to such an effect, they get a turn in which only this skill is allowed. It ignores "can't be cleansed" protection. |
| C3 | Scout | Triggers automatically on the caster's first turn and does **not** use the turn. Shows the selected enemy's HP, CP and 4 random skills from their bar. No combat effect. |
| C4 | Charger | Starts the battle on cooldown **8**. The cooldown goes down by 1 at each of the caster's turn starts, so the skill is first available on the caster's 8th turn **[unverified: off-by-one, the legacy tooltip says 7]**. When used, gives +150% damage for 1 turn ("strengthen" family). Once per battle. |
| C5 | Executioner | Deals `floor((64 · (L − 60) + 700) · targetHP / targetMaxHP)` to the selected enemy. Can't be dodged. It skips the fire bonus, crit and overheat steps (§6.4). |

`L` = caster level. `targetHP` = the target's current HP before the hit.

**GT-K07 Healer class heal:** L 60 → 1,000. L 80 → 2,400. L 85 → 2,750.
(The legacy data text gave the formula with −3210. The client code used −3200, which we follow.)

**GT-K08 Executioner class damage** (base, before shields and reductions):
- L 60, target at full HP → 700.
- L 80, target at full HP → 1,980.
- L 85, target at 1,500 / 3,000 → floor(2,300 · 0.5) = 1,150.
- L 70, target at 1,234 / 4,000 → floor(1,340 · 0.3085) = 413.

### 6.4 "Can't be dodged" damage

When a hit is undodgeable (C5 or any `cannot_dodge` skill), the legacy client skipped more than the dodge roll:
- no fire all-attack bonus, no crit, no overheat;
- the defender's damage-reduction and absorb effects were skipped.

**[unverified]** This came from a shared "cannot dodge" switch. It may only have been meant for C5. **Our default:** C5 and the `cannot_dodge` flag skip dodge, fire bonus, crit and overheat. Defender reductions and shields **still apply**. Open question 4.

---

## 7. Summary of new server rules in this file

1. Shop purchase requires `buyable` (§4.1).
2. The upgrade call only accepts chain steps 2+ and also updates presets (§4.2).
3. Equip and preset lists are validated: 1–8 entries, owned, no duplicates, types 1–7, level met (§5).
4. Class change checks tier, level and price on the server. Legacy already did this; keep it (§6.1).

---

## Open questions

1. **Catalogue size:** how many skills per element and family do we ship in the first version? This decides how many upgrade chains we need.
2. **Reward skills and element slots:** should an element skill from a reward claim a slot, be refused when slots are full, or ignore slots (legacy)?
3. **Physical skill HP cost:** may it kill the caster (legacy) or should the skill be blocked when HP ≤ cost?
4. **Undodgeable scope:** keep the legacy behaviour (also skips defender reductions), or our default (§6.4)?
5. **Class tier 5+ codes and class balance:** C2 and C5 are very strong in PvP. Do classes work in PvP at all? Answer in `pvp.md`.
6. **Charger class first turn:** 7 or 8 turns? Decide by feel, then fix GT values.
7. **Legacy `chance` and `na` skill fields:** confirm they had no mechanical meaning (§2).
