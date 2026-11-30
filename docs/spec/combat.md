# Combat: clean-room mechanics spec

Status: draft 1 (2026-11-29). Written from reading the legacy server and the decompiled legacy client, then restated in our own words. **Do not** use this file as a reason to open the legacy code. Implement from this text alone.

Conventions used below:

- `round(x)` means round half up (`floor(x + 0.5)`). This matches the legacy runtime. Godot's `round()` rounds half away from zero, which gives the same result for positive numbers. Use `floor(x + 0.5)` everywhere to be safe.
- `floor`, `ceil`: the usual meanings.
- `roll()`: a uniform random integer in **1..100** inclusive. A chance check with chance `c` (in percent) **succeeds when `c >= roll()`**. So `c <= 0` never succeeds and `c >= 100` always succeeds.
- `pick(n)`: a uniform random integer in `0..n-1`.
- "Unit" means any combatant: the player character, an ally character, an enemy, or a pet.
- Anything marked **[unverified]** was not confirmed with confidence. Treat it as a design decision for us, not a fact.
- Each formula has 3 numeric examples marked **GT-xx**. They can become golden tests directly.

---

## 1. Battle layout

- Two sides: `player` and `enemy`. Each side has up to 3 character/enemy slots (index 0..2) and up to 3 pet slots.
- Player slot 0 is the **main character** (the one the user controls). Slots 1–2 hold allies (recruited friends or NPC helpers). Allies and enemies are controlled by AI.
- A battle is "won" when every enemy is dead. It is "lost" when the main character (player slot 0) is dead. An ally dying does not end the battle. **[unverified]** Some special modes use a flag where any dead player unit loses, or where killing enemy slot 0 wins. That only matters for boss/event modes.
- Each player turn has a **20 second** timer. When it runs out, the unit does nothing that turn (the same as "skip").

---

## 2. Base stats (characters)

Characters have a level `L` and five attribute pools that the player assigns points to: **earth, water, wind, lightning, fire**. Each pool feeds specific stats:

| Stat | Formula (before gear/talent/buff modifiers) |
|---|---|
| Max HP | `60 + 40·L + 30·earth` |
| Max CP (energy for skills) | `60 + 40·L + 30·water` |
| Agility | `9 + L + wind` |
| Max SP (special resource, only meaningful at L ≥ 80) | `1000 + 40·(L − 80)` |
| Dodge chance % | `5 + round(0.4·wind)` |
| Critical chance % | `5 + round(0.4·lightning)` |
| Cleanse chance % ("purify") | `ceil(0.4·water)` |
| Overheat chance % ("combustion") | `ceil(0.4·fire)` |
| Accuracy % | `0` (only gear, buffs and talents add to it) |
| Counter-damage chance % ("reactive") | `0.4·earth` (see `status-effects.md` §5.7) |

Notes:
- The profile screen shows dodge and crit with one decimal (`5 + 0.4·points`, e.g. 7.8). Combat uses the integer versions above. Combat is authoritative.
- Gear and talents then modify these values. Some gear effects add a flat number (`calc_type = number`). Others add `floor(base · amount / 100)` (percent). See §9 for how buffs modify stats.

**GT-01 Max HP:** (L=1, earth=0) → 100. (L=20, earth=10) → 1160. (L=60, earth=40) → 3660.
**GT-02 Max CP:** (L=1, water=0) → 100. (L=20, water=5) → 1010. (L=60, water=20) → 3060.
**GT-03 Agility:** (L=1, wind=0) → 10. (L=20, wind=8) → 37. (L=60, wind=30) → 99.
**GT-04 Max SP:** L=80 → 1000. L=85 → 1200. L=100 → 1800.
**GT-05 Dodge/crit from points:** 0 points → 5. 7 points → 8. 33 points → 18. (50 points → 25.)
**GT-06 Cleanse/overheat from points:** 0 → 0. 7 → 3. 33 → 14.

### 2.1 Enemy stats

Enemy data rows carry: level, hp, cp, dodge, critical, purify (cleanse), accuracy, agility, combustion, and a list of attacks. Enemies do **not** get the attribute bonuses above. Their chances come straight from the data row. Some enemies scale with the player instead:

1. Row has a `calculation` value (and optionally `calculation_agility`): enemy level = `playerLevel + 5`, hp = cp = `playerLevel · calculation`. If `calculation_agility` exists, agility = `10 + playerLevel + calculation_agility`.
2. Row has `hp = 0` and no `calculation`: hp = cp = `30 + 30·missionLevel`, agility = `11 + missionLevel`, enemy level = missionLevel.
3. A few boss rows use `hp = cp = base + (P − 1)·(a + b·P)` and agility `10 + a + b·P/20`, where P = player level. Their level is randomised as P ± 10. This is event-only and **[unverified]** whether we need it.

Enemy effective agility can never drop below `round(0.25 · baseAgility)`, whatever the debuffs.

**GT-07 Scaling rule 1:** (P=10, calc=450, calcAgi=80) → level 15, hp 4500, agility 100. (P=30, 350, 110) → level 35, hp 10500, agility 150. (P=60, 750, 20) → level 65, hp 45000, agility 90.
**GT-08 Scaling rule 2:** missionLevel 1 → hp 60, agility 12. missionLevel 10 → hp 330, agility 21. missionLevel 25 → hp 780, agility 36.
**GT-09 Enemy agility floor:** (base 40, after debuffs 5) → 10. (base 40, after debuffs 30) → 30. (base 9, after debuffs 1) → 2.

---

## 3. Turn order (agility gauge)

Combat uses an "active time" gauge rather than fixed rounds.

- Every living unit has a gauge position `x` (starts at 0) and a carry value `c` (starts at 0). The gauge is full at `W = 600`.
- At the start of each scheduling pass, recompute every unit's current agility (buffs may have changed it). Let `Amax` be the highest agility of all units and `R = floor(Amax / 20)`.
- Step size per tick for a unit with agility `a`:
  - if `R ≤ 2`: `step = a`
  - else: `step = a / R`, rounded to 1 decimal.
- **One tick:** for every unit, in fixed slot order (see below):
  - If this unit acted on the previous tick: set `x = c` and `c = 0` first.
  - `candidate = x + step + c`, then set `c = 0`. A dead unit's candidate is 0.
  - Remember the unit with the **largest** candidate. On ties, the first one in slot order wins.
- After the loop, for every unit: if `candidate ≥ W`, set `c = candidate − W` and `x = W`. Otherwise set `x = candidate`.
- If at least one unit reached `W`, the unit with the largest candidate takes a turn. Otherwise run another tick.
- Units that also reached `W` but did not win the tie keep `x = W` and their overflow, so they almost always act on the very next tick.

**Slot order [unverified]:** the legacy client iterated an unordered map, so the tie order was effectively undefined. We fix it as: player_0, player_1, player_2, enemy_0, enemy_1, enemy_2, player_pet_0..2, enemy_pet_0..2.

**GT-10 Turn order** (all start at 0, listed as tick → acting unit index (candidate)):
- Agilities [30, 20] (R=1, step = agility): t20 → 0 (600), t30 → 1 (600), t40 → 0, t60 → 0 (600, tie with unit 1 at 600, unit 0 wins), t61 → 1 (620), t80 → 0, t90 → 1, t100 → 0.
- Agilities [100, 61, 45] (R=5, steps 20.0 / 12.2 / 9.0): t30 → 0, t50 → 1 (610.0), t60 → 0, t67 → 2 (603.0), t90 → 0, t99 → 1 (607.8), t120 → 0, t134 → 2 (606.0).
- Agilities [25, 25, 50] (R=2, step = agility): t12 → 2, t24 → 0, t25 → 2 (650), t26 → 1 (650), t36 → 2, t48 → 0, t49 → 2, t50 → 1.

---

## 4. Start of a unit's turn

When a unit gets its turn, do these steps in order:

1. **Cleanse check:** if `cleanseChance ≥ roll()`, remove the unit's removable debuffs.
2. If the unit has the "skip turn" effect and that effect's own chance succeeds, lower its duration by 1 and end the turn now.
3. Tick status effects: apply per-turn effects (damage over time etc.), then lower durations by 1 (§8).
4. **Overheat check:** if `overheatChance ≥ roll()`, this turn's attacks get the overheat bonus (§6.3).
5. Gain SP: `+round(0.1 · maxSP)` (capped at max). This does not happen in "sage mode", see §7.3.
6. Lower all of the unit's skill cooldowns by 1 (never below 0) (§7.2).
7. If the unit is under a "lose turn" effect (stun, freeze, sleep, fear, petrify, prison-type, time stop, lock), end the turn without acting. If it is under "chaos", it acts randomly. If it is under "barrier/restriction/seal"-type effects, it can act but with limited options (§8).
8. Otherwise the unit chooses an action (§5).

---

## 5. Actions

A character may do exactly one of these per turn:

| Action | Effect |
|---|---|
| **Weapon attack** | Deals the weapon's base damage (the item's damage value) to the target. Weapon effects may trigger. Afterwards the attacker gains `round(maxCP · 5 / 100)` CP. |
| **Charge** | Gains `round(maxCP · p / 100)` CP, where `p = 25 + 25·bonus/100` and `bonus` is the sum of charge-boosting percentages from talents, gear and buffs, minus charge-reducing debuffs. Some effects disable charge. |
| **Use skill** | Needs cooldown = 0 and enough CP (and SP for SP skills). Pays the cost, starts the cooldown, then resolves the hit (§6). |
| **Skip** | Does nothing. |
| **Run** | Leaves the battle. This counts as a loss with no rewards. **[unverified]** |

If a weapon attack is not allowed (disarmed), the AI falls back to charge, then to skip. If charge is not allowed, it falls back to a weapon attack, then to skip.

**GT-11 Charge CP gain (bonus 0):** maxCP 100 → +25. maxCP 1310 → +328. maxCP 2470 → +618. (With bonus 20%: maxCP 1310 → +393.)
**GT-12 Weapon attack CP gain:** maxCP 100 → +5. 1310 → +66. 2470 → +124.

### 5.1 Skill categories (by `type` in the skill data)

| type | Category | Notes |
|---|---|---|
| 1 | Wind element | |
| 2 | Fire element | |
| 3 | Lightning element | |
| 4 | Earth element | |
| 5 | Water element | |
| 6 | Physical (close combat) | Also costs HP: `floor(maxHP · 5 / 100)` per use. Talents can reduce the 5%. |
| 7 | Illusion | Usually 0 damage and status effects only. Can be reflected back at the caster. |
| 9 | Bloodline/innate (passive or self) | **[unverified]** exact rules belong in `skills.md` |
| 10 | Class skill | One per character, see `skills.md` |
| 11 | Sage skill (costs SP) | See §7.3 |

A skill's data gives: `damage` (flat base damage), `cp_cost`, `cooldown`, `target` (`Single` / `All` / `Self`), `hit_chance` (bonus that lowers the defender's dodge, see §6.1), optional `multi_hit` (hits the whole enemy side), and a list of status effects.

**GT-13 Physical skill HP cost:** maxHP 100 → 5. 1310 → 65. 3260 → 163.

### 5.2 Enemy AI

- Each enemy has an ordered list of attacks: base `dmg`, `cooldown`, `multi_hit`, `is_self_skill`, optional `is_static`, and effects.
- On its turn, the enemy first lowers all its attack cooldowns by 1. Then it picks an attack:
  - Default: uniform random pick among all attacks.
  - If the enemy has a priority table: try the first priority group in random order and take the first attack whose cooldown is 0. If none is ready, try the next group. If no group has a ready attack, use attack 0.
  - Combo: if the last attack named a follow-up attack and that one is ready, use it.
  - If the picked attack is still on cooldown, pick again, up to 15 tries. After that, use attack 0.
- Set the chosen attack's cooldown to its `cooldown` value.
- Target: a random living opponent. Prefer opponents that are **not** asleep. Only target a sleeping one if nobody else is left. An attack that would hit a sleeping target is re-picked (sleep is broken by damage, so the AI avoids wasting it). **[unverified]** whether we keep this.
- **Enemy attack damage:** `M = round(20 + (level/2) · (1 + 0.06·level))`. Damage = `floor(dmg · M)`. If `is_static` is set, damage = `floor(dmg)`.

**GT-14 Enemy attack damage:** (level 1, dmg 1) → M 21, damage 21. (level 10, dmg 1.5) → M 28, damage 42. (level 50, dmg 2) → M 120, damage 240.

### 5.3 Ally AI (AI-controlled characters)

A random choice weighted like this: if the character has no skills → weapon attack. If it has normal skills only → a random normal skill. If it has both normal and special (talent) skills → a random category among normal / talent / sage / class. If the chosen skill can't be used (cooldown or CP), try again. After 10 failed tries, use a weapon attack. Without enough CP, the AI charges. **[unverified]** We may replace this with a simpler AI.

---

## 6. Resolving a hit

For each target of an attack (one target, or the whole side for `multi_hit` / `All`), in this order:

### 6.1 Dodge

```
dodgeChance = defender.dodge − skill.hit_chance − attacker.accuracy
dodged      = dodgeChance ≥ roll()
```
A self-targeted skill can't be dodged. A dodged target takes no damage and gets none of the attack's debuffs. Some effects trigger "on dodge" instead (heal or buff on dodge).

**GT-15 Dodge chance after accuracy:** (dodge 18, hit_chance 0, accuracy 0) → 18% (dodged when roll ≤ 18). (dodge 25, hit 10, acc 5) → 10%. (dodge 5, hit 0, acc 10) → −5% (never dodges).

### 6.2 Critical

The crit roll is made once per attack, when the defender is chosen: `crit = attacker.critChance ≥ roll()`. (Two legacy skills had a minimum crit chance. That is data, not a rule.)

### 6.3 Damage pipeline

Start with `D = base damage` (skill `damage`, weapon damage, or the enemy attack value from §5.2). Then:

1. **Per-enemy weakness/resistance** (data-driven, optional): some enemies take ×2 or ×0.5 from certain skill categories. Default is ×1. There is **no** general element-versus-element advantage wheel in this game. **[unverified]** We may add one as our own design.
2. If `D ≤ 0`, stop: the attack only applies effects.
3. **Damage increase** (attacker side):
   1. `D += A1`, where `A1` = the attacker's flat passive bonuses (gear "damage +N", talents). Characters only.
   2. Apply each percent `p` in the attacker's passive list one after another: `D += round(D · p / 100)`. For characters the list is, in order:
      - `0.4 · fire` (every attack gets this)
      - the attacker's points in the skill's element (type 1 → wind, 2 → fire, 3 → lightning, 4 → earth, 5 → water; physical/illusion/weapon get none), **as a whole percent per point**
      - gear percent bonuses, talent percent bonuses, sage passives
      - `30` if this turn rolled **overheat**
   3. `D += A2`, where `A2` = the flat amounts of the active buffs on the attacker plus the active debuffs on the defender that raise damage taken.
   4. Apply those buffs' and debuffs' percents one after another: `D += round(D · p / 100)`.
4. **Critical:** if crit, `D = round(D · (1 + K/100) + F)`, where `K = 50 + round(0.8 · lightning)` (characters only) + crit-damage modifiers from effects, and `F` = flat crit bonuses from passives.
5. **Damage decrease** (defender side):
   1. `D −= B1`, the defender's flat passive reductions (gear "damage −N").
   2. Apply each defender passive reduction percent one after another: `D −= round(D · p / 100)`.
   3. `D −= B2`, the flat amounts of active damage-reducing buffs/debuffs.
   4. Apply those percents one after another: `D −= round(D · p / 100)`.
6. If the defender has a "block" effect → 0 damage. If it has a "shed" (full negate) effect → 0 damage.
7. **Shield:** if the defender has shield points `S`: when `D ≤ S`, the shield absorbs everything (`S −= D`, no HP loss). Otherwise HP loss is `D − S` and the shield is gone.
8. `HP = max(0, HP − D)`. The defender gains SP `round(0.3 · D)`.

**There is no base defense stat.** Damage only goes down through effects, gear and talents.

**Negative damage:** clamp the final value to 0. (Decided: the legacy code flipped a negative value into positive damage. That was a bug.)

**GT-25 Clamp:** (D 20, flat reduction 30) → 0. (D 5, flat reduction 5) → 0. (D 50, flat reduction 10) → 40.

**GT-16 Element bonuses (step 3.2):**
- Wind skill, base 32, fire 0, wind 0 → 32.
- Wind skill, base 32, fire 10, wind 25: 32 + round(32·4/100)=33, then 33 + round(33·25/100)=41 → **41**.
- Wind skill, base 60, fire 30, wind 30: 60 + round(60·12/100)=67, then 67 + round(67·30/100)=87 → **87**.

**GT-17 Overheat (+30% step):** 50 → 65. 77 → 100. 100 → 130.

**GT-18 Critical (character, no extra modifiers):** (D 40, lightning 0) → K=50 → 60. (D 40, lightning 25) → K=70 → 68. (D 117, lightning 50) → K=90 → 222.

**GT-19 Damage decrease:** (D 100, flat 10, then 20%) → 90 − 18 = 72. (D 250, two 10% reductions) → 225, then 225 − round(22.5)=202. (D 80, 50%) → 40.

**GT-20 SP gained when hit:** damage 55 → +17. 101 → +30. 1000 → +300.

---

## 7. Resources and cooldowns

### 7.1 CP (skill energy)

- Starts the battle full (or at the HP/CP carried over between linked battles, see `missions.md`).
- Skill cost = `cp_cost`, adjusted in this order: CP-cost buffs (lower it), CP-cost debuffs (raise it), gear "CP cost" effects (lower it), then a sage passive `−floor(cost · pct / 100)`. Never below 0.
- Some effects make skills free for their duration.
- CP never goes above max. Some debuffs block CP gain completely.

### 7.2 Cooldowns

- Using a skill sets its remaining cooldown to its `cooldown` value.
- At the start of each of the owner's turns, all remaining cooldowns go down by 1 (minimum 0).
- A skill can be used when its remaining cooldown is 0.
- So a skill with cooldown N, used on turn T, can be used again on the owner's turn T+N. Cooldown 0 or 1 means it is usable every turn.
- Effects can cut cooldowns (by a number, or halve them) or lengthen them. Those belong to `status-effects.md`.

**GT-21 Cooldown availability** (own turns after use, listed as remaining cooldown at turn start):
- cd 3: T+1 → 2, T+2 → 1, T+3 → 0 (usable on T+3).
- cd 1: T+1 → 0 (usable).
- cd 7: usable again on T+7 (6 own turns locked).

### 7.3 SP (sage resource, level 80+)

- Max SP from §2. Gain +10% of max at each own turn start and +30% of damage taken.
- Sage skills cost SP. A "sage mode" effect makes SP skills free and stops SP gain while active.

**GT-22 SP per turn:** maxSP 1000 → +100. 1200 → +120. 1805 → +181 (round(180.5)).

---

## 8. Status effects (as far as they touch combat)

The full catalog goes in `status-effects.md`. The rules shared by all effects:

- Each effect has: `id` (generic key), `kind` (buff/debuff), `duration` (in the owner's turns), optional `chance` (apply only if `chance ≥ roll()`), `amount` with `calc_type` (`number` = flat, `percent`), and for HP/CP drains a `reduce_type` (`MAX` = percent of max, otherwise percent of current).
- **Applying:** a debuff is never applied to a dead target or one that dodged. Illusion debuffs may be reflected onto the caster.
- **Duration ticking:** at the start of the owner's turn, each effect with a numeric duration loses 1. An effect at 0 is removed. Some effects are marked "only expires after an attack". Those are removed when their duration is 1 at tick time. Some never expire on their own.
- **Lose-turn effects:** stun, freeze/chill, sleep, fear, petrify, prison, time stop, lock. The unit's turn is skipped. **Sleep** ends when the unit takes damage.
- **Restricting effects:** "barrier" (no weapon attack, no skills), "restriction" (no element skills, types 1–5), "seal" (no skills, no charge), "disarm" (no weapon attack), "charge disabled".
- **Chaos:** the unit acts on its own.
- **Damage over time** (burn, poison, bleed and similar): at turn start the unit loses `amount` HP, or `floor(amount · maxHP / 100)` for percent effects. Per-turn ticks always use **max** HP. Only one-off HP cuts use `reduce_type` to choose max or current. This is not dodgeable and not reduced by §6.3 step 5. Full rules are in `status-effects.md`.
- **Heal blocking:** some debuffs stop all HP healing while active.
- **Stat buffs/debuffs** (agility, dodge, crit, accuracy, cleanse): for chance stats (dodge/crit/accuracy/cleanse), add or subtract the amount as percentage points. For other stats (agility, CP cost, etc.): percent → `v ± floor(v · a / 100)`, flat → `v ± a`. (Decided 2026-11-29: the legacy rule "flat add, then a percent add of the same number" was a bug and is dropped.)

**GT-23 Non-chance stat buff:** (v 50, +10%) → 55. (v 30, +5 flat) → 35. (v 100, +20%) → 120.
**GT-24 Percent DoT tick (of max HP):** 5% of 1000 → 50. 10% of 730 → 73. 3% of 999 → 29.

---

## 9. Order of a full attack (summary)

1. Pay costs (CP, plus HP for physical skills). Start the cooldown.
2. Pick the target(s). Roll crit (once). Roll dodge per target.
3. Cleanse checks on attack-related effects.
4. For each target that did not dodge: run the damage pipeline (§6.3), apply on-hit triggers (burn/stun on hit, lifesteal, reflect, convert-damage-to-heal), and lower HP.
5. Apply the skill's effects to their targets (self, enemy, whole side, or the main character), each with its own chance roll.
6. Check for deaths and revive effects. Check win/loss. Hand control back to the gauge (§3).

---

## Open questions

1. **Tie order on the gauge** (§3): the legacy order was undefined. Confirm the fixed slot order we chose.
2. **Element advantage:** the legacy game has none (only per-enemy weakness lists). Do we keep it that way or design our own wheel?
3. ~~Legacy quirks~~ **Decided 2026-11-29:** the "flat + percent" buff rule is dropped (GT-23) and negative damage is clamped to 0 (GT-25).
4. **Overheat** is rolled once at turn start. The +30% applies to that turn's attacks only. Confirm it should not also hit pets/allies.
5. **Run/flee:** the exact penalty is not confirmed (assumed: loss, no rewards).
6. **Lose condition with allies:** confirm the main character's death alone loses, even when allies are still alive.
7. **Ally AI:** keep the random-category AI or design a smarter one?
8. **Crit cap / dodge cap:** none found. Chances above 100% simply always succeed. Do we want caps?
9. The client computed all combat **client-side**. The server only checked enemy IDs, enemy HP/agility and a hash. For our game we should decide whether the server re-simulates battles (anti-cheat).
10. Full status-effect catalog, talents, sage skills, pets and class skills are out of scope here. They go in `status-effects.md`, `talents.md`, `skills.md` and `pets.md`.
