# Status effects: clean-room mechanics spec

Status: draft 1 (2026-11-29). Written from reading the decompiled legacy client's effect system, then restated in our own words. Implement from this text alone. It builds on `combat.md`, which has the conventions (`round` = half up, `roll()` = 1..100, success when `chance ≥ roll()`), the damage pipeline (§6.3) and the turn-start order (§4).

The legacy game has about 240 effect keys (≈123 buffs, ≈118 debuffs). Many are copies of each other: "pet" variants, renamed event variants, or the same mechanic with a different art. This spec groups them into **families** with our own generic IDs. Mapping the legacy keys to these families is part of the data export (plan §5.3) and is not repeated here. **[unverified]** marks anything not confirmed. **GT-Sxx** are golden-test examples.

---

## 1. Effect data model

Each active effect instance has:

| Field | Meaning |
|---|---|
| `id` | Family ID from §6 (e.g. `stun`, `dot_burn`, `dmg_taken_down`) |
| `kind` | `buff` or `debuff` |
| `duration` | Remaining duration counter (see §3 for how it counts) |
| `timing` | `turn_start`, `after_action` or `permanent` (§3) |
| `chance` | Optional. The effect is applied only if `chance ≥ roll()` (rolled separately per target) |
| `amount` | Main strength value |
| `calc_type` | `number` (flat) or `percent` |
| `reduce_type` | For one-off HP/CP reductions only: `MAX` = percent of max, otherwise percent of current |
| extra amounts | Some families carry a second value, e.g. `amount_cp` (CP part of an HP+CP drain), `amount_dodge`, `amount_protection` |
| `target` | On the skill definition: `self`, `enemy`, `master` (the side's main character) |
| `multi_hit` | On the skill definition: apply to the whole side instead of one unit |
| `passive` | Effects marked passive come from gear/talents. They are not applied by a hit |

A unit keeps two lists, active buffs and active debuffs. An effect counts as "active" while it is in a list with `duration ≥ 1` (permanent effects are always active).

---

## 2. Applying an effect

When an attack's effects are resolved (`combat.md` §9 step 5), for each effect and each of its targets:

1. A **debuff** is skipped if the target is dead or dodged the attack. Illusion-type debuffs can be **reflected**: if the defender has a reflect effect, the debuff goes onto the attacker instead.
2. If the effect has a `chance`, roll it. Each target rolls separately.
3. **Debuff blocks** (checked in this order). The debuff is discarded and "Resisted" is shown if:
   - the target has a *full debuff immunity* buff (`debuff_immune`, `last_stand`). The family `time_stop` ignores this;
   - the debuff is a burn and the target is burn-immune, a bleed and the target has `bleed_immune`, a poison and the target has a poison-immunity talent, or a heal-block and the target has `heal_block_immune`.
4. **Buff blocks:** a buff is discarded if the target has `buff_block` (a debuff that stops buffs) or `last_stand`.
5. **Instant families** (§6.8) resolve right now and are never stored.
6. Compute the stored duration: `duration` for `turn_start`, `duration + 1` for `after_action` (§3 explains why).
7. **Same family already present → refresh, do not stack.** The existing instance takes the new `amount` and `calc_type`, and its duration becomes the stored duration from step 6. A refresh behaves exactly like a fresh application.
8. Otherwise store a new instance with that duration.
9. Side effects on apply: max HP/CP/SP changes (§5.4) are applied immediately.

**Decided (fixes a legacy bug):** the legacy refresh always added +1, so re-stunning a stunned unit gave an extra lost turn. We use the same rule as a fresh application.

**GT-S14 Refresh:** a unit has stun at 1 and gets stun 1 again → stored 1 (one lost turn, not two). It has dmg_dealt_down at 1 and gets dmg_dealt_down 2 → stored 3. It has dot_burn 5% at 2 and gets dot_burn 8% for 3 → 8%, stored 3.

---

## 3. Durations and timing

Effects tick at the **start of the owner's turn** (`combat.md` §4, step 3), in this order:

1. **Process:** for every active effect with `duration ≥ 1`: apply its per-turn action (damage over time, regen, CP drain/restore, §5.1–5.2), and note whether it is a control effect (§4).
2. **Count down:** for every effect that is not permanent:
   - `after_action` with `duration == 1` → remove it;
   - else if `duration > 0` → `duration −= 1`;
   - else (`duration == 0`) → remove it.

What the counter means in practice:

| Timing | Used by | A duration of N means |
|---|---|---|
| `turn_start` | damage over time, regen, control (stun etc.), instant-style buffs | it acts at the owner's next **N** turn starts (N damage ticks, or N lost turns) |
| `after_action` | stat buffs/debuffs, damage up/down, heal block, restrictions on skill types | it stays active through the owner's next **N** actions and is removed at the start of the turn after that |
| `permanent` | gear-like passives, special modes | never counts down. It is removed only by its own logic or at battle end |

Per-turn effects always apply in step 1, even when the unit loses its turn. (Decided: the legacy client skipped HP ticks for units under "skip turn". We treat that as a bug and drop it.)

**GT-S01 turn_start duration** (dot_burn 3, applied on the enemy's turn):
- Own turn 1: tick, 3 → 2. Turn 2: tick, 2 → 1. Turn 3: tick, 1 → 0. Turn 4: no tick, removed. Total 3 ticks.
- stun 1: own turn 1 lost (1 → 0). Turn 2: acts normally (0 → removed).
- stun 2: own turns 1 and 2 lost. Turn 3: acts.

**GT-S02 after_action duration** (dmg_dealt_down 2, stored as 3):
- Own turn 1: active during the action (3 → 2 at turn start). Turn 2: active (2 → 1). Turn 3: removed at turn start, so the action is not affected. Affected actions: 2.
- Duration 1 (stored 2): only turn 1's action is affected.
- Duration 3 (stored 4): turns 1–3 are affected. Removed at the start of turn 4.

---

## 4. Control (lose-turn and limited actions)

After the turn-start ticking (§3), the unit's options depend on its active control effects. Priority order (the first match decides):

| Priority | Family | Effect on the turn |
|---|---|---|
| 1 | `stun`, `freeze`, `petrify`, `sleep`, `fear`, `confine`, `time_stop`, `lock` | **Lose the turn.** Freeze and petrify also cut damage taken (§5.3). Confine also drains HP/CP each turn. Sleep ends as soon as the unit takes damage (its duration is set to 0). |
| 2 | `chaos` | The unit acts by itself: 50% weapon attack, 50% charge |
| 3 | `barrier` | Can act, but no weapon attack and no skills (so charge or skip) |
| 4 | `seal` | No skills and no charge (weapon attack or skip) |
| — | `silence_elements` | Element skills (types 1–5) are unusable. Everything else is allowed |
| — | `taunt` | Forced to use a weapon attack |
| — | `disarm` | Weapon attack unusable |
| — | `no_charge` | Charge unusable |
| — | `silence_special` | Bloodline and sage skills (types 9, 11) unusable |
| — | `skip_turn` | Checked earlier (`combat.md` §4 step 2) with its own chance roll each turn. On success, duration −1 and the turn is lost |

- A character's **class skill** may be marked "usable under control". Then a lose-turn, chaos or barrier unit can still use that one skill. Details in `skills.md`.
- AI targeting prefers targets that are not asleep (`combat.md` §5.2).
- If a disabled action is chosen automatically (timer, AI), fall back as described in `combat.md` §5.

---

## 5. Numeric families

### 5.1 Damage over time and drains (`turn_start`)

At each tick, before durations count down:
- `calc_type = percent`: loss = `floor(amount · maxHP / 100)`. **Per-turn ticks always use max HP**, unlike the one-off reductions in §6.8.
- `calc_type = number`: loss = `amount`.
- HP+CP drains use `amount` for HP and `amount_cp` for CP, computed the same way against max CP.
- The loss goes straight to HP. It is **not** dodgeable and **not** changed by the damage pipeline. It **does** hit shields first (`combat.md` §6.3 step 7) **[unverified]**.
- A unit that dies from a tick dies at its turn start and does not act.

Families: `dot_burn`, `dot_poison`, `dot_bleed_hp` (plain HP loss), `dot_hp_cp` (HP and CP), `dot_cp` (CP only), `dot_sp`, `confine` (control plus HP/CP loss).

**GT-S03 Percent DoT tick:** 5% of max 1000 → 50 per tick (3 ticks → 150). 10% of max 1310 → 131. 3% of max 999 → 29.

### 5.2 Regeneration (`turn_start`)

Same maths as §5.1, but gains HP (`regen_hp`) or CP (`regen_cp`), capped at max. HP regen does nothing while the unit has a heal block (§5.5). CP regen does nothing while the unit has `no_cp_gain`.

**GT-S04 Regen:** 5% of max HP 1000 → +50 (capped at max). 10% of max CP 1310 → +131. 3% of max 999 → +29.

### 5.3 Damage dealt / damage taken modifiers (`after_action`)

These feed the "active" steps of the damage pipeline (`combat.md` §6.3 steps 3.3–3.4 and 5.3–5.4). Flat amounts are summed, then percents are applied one after another (`D ± round(D·p/100)` each).

| Family | Sits on | Pipeline step |
|---|---|---|
| `dmg_dealt_up` (several sources) | attacker | increase |
| `dmg_taken_up` (exposed, vulnerable, bleed-type debuffs, rage) | defender | increase |
| `dmg_dealt_down` (weaken and similar) | attacker | decrease |
| `dmg_taken_down` (protection, guard = 100%) | defender | decrease |
| `freeze` | defender | decrease by its `amount` (default 80%) |
| `petrify` | defender | decrease by 100% (no damage) |

Special variants: a sage-scaled buff adds a flat `round(maxSP · amount/100)`. A "physical only" buff applies only to physical skills (type 6).

**Decided (fixes legacy bugs):** every active effect is counted **exactly once**, in exactly one pipeline step. The legacy client counted most `dmg_taken_down` buffs twice (30% protection → 49% damage left). It also gave one freeze variant +80% taken followed by −80% taken. That variant is now just `freeze` with amount 80, plus whatever separate effects (bleed, HP cut) its skill lists.

**GT-S05 Protection (applied once):** (D 100, 30%) → 70. (D 250, 50%) → 125. (D 77, 20%) → 62.
**GT-S06 Weaken on attacker:** (120, 25%) → 90. (55, 50%) → 27 (55 − round(27.5) = 27). (1000, 10%) → 900.
**GT-S07 Damage taken up on defender:** (100, 20%) → 120. (73, 15%) → 84. (400, 50%) → 600.
**GT-S08 Freeze 80%:** 200 → 40. 77 → 15. 1000 → 200. Petrify: anything → 0.

### 5.4 Max HP / CP / SP changes (applied when added)

- **Increase**, percent `p`: `max += floor(max·p/100)` and `current += floor(current·p/100)`. Flat amount: add it to both.
- **Decrease**, percent `p`: `max −= floor(max·p/100)`, then clamp current to the new max.
- **Decrease**, flat: `max −= amount` (never below 1), then clamp current. (Decided: the legacy code removed `max − amount`, which set max to `amount`. That was a bug.)
- When the effect ends, max goes back to the original value and current is clamped.
- A special family `cp_cap` sets max CP to `floor(max·amount/100)` while active.

**GT-S09 Max HP up 20%:** (max 1000, current 600) → (1200, 720). (1160, 1160) with 10% → (1276, 1276). (333, 100) with 15% → (382, 115).
**GT-S10 Max HP down (percent):** (1160, 1160) with 10% → (1044, 1044). (1000, 500) with 30% → (700, 500). (3660, 3000) with 25% → (2745, 2745).
**GT-S15 Max HP down (flat):** (1160, 1160) − 200 → (960, 960). (1000, 500) − 300 → (700, 500). (150, 150) − 400 → (1, 1).

### 5.5 Healing rules

- A heal never brings a dead unit back (only revive effects do).
- **Heal block:** `heal_block`, `last_stand`, and the drain families `dot_hp_cp`/`confine` when marked "no heal" stop all HP gains while active.
- "Lifesteal" style heals (heal for a share of damage dealt) are halved by the generic absorb rule: heal = `damage_share / 2` **[unverified]**, details in `talents.md`.
- Healing is capped at max HP.
- A percent heal uses max HP: `floor(maxHP · amount / 100)`.

### 5.6 Stat buffs and debuffs (`after_action`)

These change a stat while active. Families: `dodge_up/down`, `crit_up/down`, `accuracy_up/down`, `cleanse_up/down`, `overheat_up/down`, `counter_up/down`, `agility_up`, `slow`, `cp_cost_up/down`, `charge_up/down`, and combined ones such as `all_chances_up/down` (crit, dodge, overheat, cleanse, counter together).

Rules (also in `combat.md` §8):
- **Chance stats** (dodge, crit, accuracy, cleanse, counter): add or subtract `amount` percentage points.
- **`slow`** (agility down): percent → `v − floor(v·amount/100)`. Flat → `v − amount`.
- **Other stats** (agility up, CP cost, overheat), increase: percent → `v + floor(v·amount/100)`, flat → `v + amount`. Decreases are the mirror. (Decided: the legacy "flat then percent of the same number" rule was a bug, see `combat.md` GT-23.)
- Enemy agility never drops below 25% of base (`combat.md` §2.1).

**GT-S11 Slow:** (agility 50, 20%) → 40. (99, 30%) → 70. (37, 10%) → 34. Flat slow 7 on 50 → 43.

### 5.7 Counter-damage ("reactive")

This is a passive chance stat, not a timed effect, but buffs modify it:
- Characters: `counterChance = 0.4 · earth` + gear + `counter_up/down`. Enemies: their data `reactive` value.
- When a unit takes hit damage `D`, roll. If `counterChance ≥ roll()` (the same rule as every other chance), the attacker loses `floor(P · D / 100)` HP, with `P = 30` by default (a special buff can raise P). (Decided: the legacy client used strict `>`. We align it with every other chance check.)
- **[unverified]** whether counters also trigger from weapon attacks only or from every hit. The legacy hook runs after every hit.

**GT-S12 Counter:** earth 0 → 0% chance, earth 25 → 10%, earth 60 → 24%. Counter damage at P=30: D 150 → 45. D 77 → 23. D 1000 → 300.

---

## 6. Family catalog (generic)

### 6.1 Control
`stun`, `lock` (same as stun, different source), `freeze` (stun + damage taken −amount%), `petrify` (stun + damage taken −100%), `sleep` (stun, breaks on damage), `fear` (stun), `confine` (stun + HP/CP drain), `time_stop` (stun that ignores debuff immunity), `chaos`, `taunt`, `barrier`, `seal`, `silence_elements`, `silence_special`, `disarm`, `no_charge`, `skip_turn`.

### 6.2 Damage over time / drains
`dot_burn`, `dot_poison`, `dot_bleed_hp`, `dot_hp_cp`, `dot_cp`, `dot_sp`.

### 6.3 Damage modifiers
`dmg_dealt_up`, `dmg_dealt_down`, `dmg_taken_up`, `dmg_taken_down`, `guard` (taken −100%), plus the combined `berserk` (dealt up and taken up) and `fortify` (dealt up and taken down).

### 6.4 Stat modifiers
See §5.6.

### 6.5 Resource rules
`no_cp_gain` (CP cannot rise), `cp_lock` (CP cannot be reduced or drained by enemies), `free_skills` (CP cost 0), `sage_mode` (SP skills free, no SP gain, see `combat.md` §7.3), `cp_cap`, `max_hp_up/down`, `max_cp_up/down`, `max_sp_up/down`.

### 6.6 Protection and immunity
`debuff_immune`, `buff_block`, `bleed_immune`, `heal_block_immune`, `burn_immune` (from talents/gear), `last_stand` (immune to damage, buffs, debuffs and heals while active, see `talents.md`), `damage_to_cp` (damage hits CP instead of HP at a ratio), `reflect_all` (full damage sent back to the attacker), `heal_block`.

### 6.7 Triggered (reactive) buffs
On being hit, the attacker gets something: a burn, slow, poison, bleed, a CP or HP reduction, or reduced crit/dodge ("disorient"). On dodge or on crit, the owner heals or gets a buff. These are triggers with their own chance. Their numbers live on the effect data.

### 6.8 Instant families (resolve on apply, never stored)
- `shield`: sets shield points to `amount`. This **replaces** any existing shield, it does not add to it.
- `heal`: `amount` HP, or `floor(maxHP·amount/100)` for percent. Respects heal block.
- `cp_restore` / `cp_burn`: instant CP up/down. Percent uses max or current per `reduce_type`.
- `hp_cut`: one-off HP loss, percent of max or current per `reduce_type` (`floor`).
- `execute`: sets HP to 0.
- `cleanse` (§7), `dispel` (§7), `dispel_all`.
- `cooldown_up`: all of the target's normal skills (not talent skills) get `+amount` cooldown. The legacy client added `amount + 1` to make up for the next turn-start decrement, so the target loses `amount` extra turns.
- `cooldown_down`: lower all of the target's normal skill cooldowns by `amount` (minimum 0).
- `extend_buffs` / `extend_debuffs`: add `amount` to the duration of all active buffs/debuffs (with its own chance).
- `revive_allies`, `steal_buff` (move one buff from the target to the caster), `sp_drain`.
- Conditional instant: `lock` checks the target's HP. At ≥ 50% max HP it becomes a weaken, below 50% it becomes a stun **[unverified]**.

---

## 7. Cleanse and dispel

- **Cleanse** (legacy "purify"): removes **all** debuffs from the unit except the "uncleansable" ones (special modes, some event curses, `time_stop`, `sage_mode`). Sources:
  - the passive cleanse chance at each turn start (`combat.md` §2 and §4 step 1);
  - cleanse skills/items;
  - a "clear next turn" buff that cleanses at the start of the owner's next turn.
  Some talents heal HP/CP when the unit is cleansed.
- **Dispel:** removes all buffs from the target except "undispellable" ones (`last_stand`-type and some special modes). An attack's effect list goes through a dispel check first: if the defender has a dispel-protection buff, the dispelling parts are dropped.

**GT-S13 Cleanse on turn start** (cleanse chance from water points, `ceil(0.4·water)`): water 0 → 0% (never). Water 25 → 10% (succeeds on roll ≤ 10). Water 50 → 20%.

---

## 8. Battle end

All effects are cleared when a unit dies and when the battle ends. Shields reset to 0 on death. In chained battles (`missions.md` §3) only HP, CP and SP carry over. Effects do not **[unverified]**.

---

## Open questions

Decided on 2026-11-29 (legacy bugs fixed): refresh = fresh application (§2). Every effect counted once (§5.3). Flat max decrease subtracts (§5.4). Per-turn ticks apply under skip-turn (§3). Counter uses `≥` (§5.7). **No extra stun-resist roll**: the legacy tooltips claimed a "50% resist", but the logic never had one. Only the effect's own `chance` applies.

Still open:
1. **Counter-damage trigger scope:** every hit, or weapon hits only?
2. **Do DoT ticks hit shields first?** Not confirmed.
3. **Effects in chained battles:** confirm effects reset between linked fights.
4. **Catalog size:** the legacy game has about 240 keys. For the MVP we suggest implementing the families in §6 (≈60 generic behaviours) and mapping every legacy key to one of them in the export script. Keys that don't fit get their own small spec when the skill that uses them is added.
