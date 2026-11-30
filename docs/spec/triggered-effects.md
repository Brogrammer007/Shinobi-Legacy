# Triggered effects: clean-room mechanics spec

Status: draft 1 (2026-11-29). Written from reading the decompiled legacy client's hit, crit, dodge and gear code, then restated in our own words. Implement from this text alone. It extends `status-effects.md` §6.7 and the trigger-type extras in `effect-map.json`. Conventions are as in `combat.md`: `round` = half up, `roll()` = 1..100, success when `chance ≥ roll()`. **[unverified]** marks anything not confirmed. Golden tests here are **GT-Rxx**; `talents.md` already uses GT-Txx.

A **trigger** is a rule sitting on a unit (from an active status effect, a gear item, or a talent passive) that does something when a battle **event** happens. Counter-damage (`status-effects.md` §5.7) is the oldest trigger. It is already implemented and is used here only as an anchor in the order.

---

## 1. Trigger data model

Every trigger, whatever its source, is described by:

| Field | Meaning |
|---|---|
| `id` | Generic trigger ID (§4 catalogue) |
| `event` | When it is checked (§2) |
| `owner` | Who carries it: the unit with the status effect, the gear, or the talent |
| `chance` | Percent. Missing = 100. Rolled once per firing, with the usual `≥` rule |
| `filter` | Optional conditions: `attack_types` (`weapon`, `skill`, `talent`, `sage`, `class`), `skill_types` (1–11), `needs_crit`, `needs_hp_loss` |
| `to` | Who receives the result: `attacker` (the unit that hit the owner), `owner`, `target` (the unit the owner hit) |
| `action` | What happens: `apply` a status family (with amount, calc type and duration), or an instant (`heal`, `cp_restore`, `hp_cut`, `cp_burn`, `execute`, `cooldown_down`) |
| `amount_from` | Where the number comes from: the trigger's own `amount`, a percent of `damage` (the HP damage of this hit), or a percent of the receiver's `max_hp` / `max_cp` |
| `duration_field` | For `apply`: where the duration lives. Status-effect triggers usually use `amount_duration`; gear uses `duration` |

Rules that hold for every trigger:
- A trigger fires **at most once per event per owner**. A multi-hit attack is several events (one per unit hit), so a defender-side trigger can fire on each defender, but each defender fires its own triggers only once.
- A debuff produced by a trigger goes through the normal apply rules (`status-effects.md` §2): debuff immunity, the specific immunities, and refresh = fresh application. It does **not** roll a second chance unless the trigger says so.
- A trigger never fires on a dead unit, and a dead owner's triggers don't fire.
- Triggers don't trigger other triggers in the same event. Example: burn applied by a trigger doesn't fire the receiver's "when debuffed" rules until the next event. **[unverified]** The legacy client had no such chains that we could find.

---

## 2. Events and their place in the attack order

The order below slots into `combat.md` §9 and `skills.md` §3.2. Events 2–8 run **per unit that takes damage**, in target order. Events 9–10 run once per attack.

| # | Event | When | Typical triggers |
|---|---|---|---|
| 1 | `on_dodge` | A unit dodges an attack (after the dodge roll) | dodger heals; dodger gets damage up |
| 2 | `on_hit_received` | The hit is about to be calculated (damage before the pipeline > 0, not blocked, not a self skill). Skipped for hits from pets | random control on the attacker (`random_debuff`) |
| 3 | `on_hit_resolved` | After the damage pipeline (`combat.md` §6.3), before HP changes | attacker gets burn / bleed / disorient / slow / HP loss / stun from the defender's status effects |
| 4 | `on_crit_dealt` | Only if this hit is a critical and its damage > 0 | attacker heals, gets crit up; defender gets stun or burn from the **attacker's** gear |
| 5 | `on_type_hit` | After crit triggers, if the skill type matches the filter | talent procs: weaken on wind/lightning hits, freeze on wind/water hits |
| 6 | `on_hp_lost` | HP actually went down (after shields). If a shield absorbs the whole hit, this and later per-hit events don't fire | attacker loses CP, attacker loses HP, lifesteal, lifesteal mark, own cooldown cut, HP/CP loss on the owner (weapon hits only), heal when attacked |
| 7 | `counter` | Counter-damage roll (already implemented), right after `on_hp_lost` | — |
| 8 | `on_hit_after` | After counter. The defender's **gear** "when hit" triggers | attacker gets stun, freeze, chaos, silence, petrify, fear, blind, poison, slow, burn, bleed, numb or weaken; owner gets crit up; HP drain from the attacker |
| 9 | `on_own_attack` | Once per attack, after all per-unit events, if the attack was not a self skill | **gear on-attack** effects of the attacker (§3) |
| 10 | `on_own_hit` | Each time the owner's hit takes HP from a target | theft (owner pays HP, target gains it) |

**Weapon hits only, or every hit?** It depends on the trigger. Each catalogue entry (§4) says so:
- Counter (event 7) and almost all `on_hit_*` / `on_hp_lost` triggers fire on **every** damaging hit: weapon, skill, talent, sage and class attacks.
- The HP/CP loss on the owner (`on_hit_self_loss`) fires on **weapon hits only**.
- Gear on-attack effects (§3) fire on **weapon attacks only** (decided, see §3).

**GT-R01 Event order** (attacker A weapon-hits defender D. D has a retaliate-burn status, 25 earth points and a gear "stun the attacker 10%" item):
pipeline → A gets the burn (event 3) → D loses HP → A's lifesteal, if any (6) → D's counter roll at 10% (7) → D's gear rolls 10% stun on A (8) → A's weapon on-attack effects (9).

---

## 3. Gear on-attack effects (weapon, back item, accessory)

- Gear effects are stored **passive** (`passive: true`) on the item. A defined set of them **turn active on attack**: when the wearer attacks, each one rolls its `chance` and, on success, is applied as a normal effect.
- They come from **all three stat slots** (weapon, back item, accessory). A "disable weapon effects" debuff on the wearer removes only the weapon's part.
- **Debuff** results go to the **chosen target** and are skipped if that target dodged. **Buff** and heal results go to the wearer.
- The legacy key renames that happen on activation (for example "inflict bleed" → the bleed key) are covered by `effect-map.json`; each gear key gets a `triggers` entry there.

Common on-attack actions found in the legacy gear data (generic):
- inflict a status: bleed, burn, poison, blind, numb, slow, weaken, silence, petrify, stun, freeze;
- instant: cut HP or CP by a percent of max; heal a flat amount or restore CP on attack; drain HP or CP;
- execute a target whose HP is at or below X% of max;
- cut own cooldowns; lifesteal a percent of the damage dealt (weapon only, with its own chance).

**Decided (fixes legacy bugs):**
1. The legacy client fired chance-less on-attack effects on **every** attack type, and chanced ones only on weapon attacks. We fire **all** gear on-attack effects on **weapon attacks only**, whether or not they have a chance.
2. For area attacks, the legacy client put on-attack debuffs on whichever defender was processed **last**. Ours uses the chosen target.
3. The legacy client overwrote the gear data when it renamed a key on activation. Ours never changes the item's stored effect.

**GT-R02 Weapon on-attack bleed** (chance 60, amount 5%, duration 2):
- Weapon attack, roll 60 → the target gets `dmg_taken_up` 5% for 2. Roll 61 → nothing.
- Skill attack → never checked.
- Target dodged → nothing, even on roll 1.

**GT-R03 Execute under threshold** (weapon effect, threshold 10%): target HP 290/3,000 (≤ 300) → executed. HP 300/3,000 → executed. HP 301/3,000 → nothing.

---

## 4. Trigger catalogue (generic IDs)

`owner` is the unit carrying the trigger. Status-effect triggers last as long as their status effect; gear and talent triggers last the whole battle.

### 4.1 Retaliation (owner is hit → attacker gets something)

| id | Event | Attack types | Chance | Result on the attacker |
|---|---|---|---|---|
| `retaliate_burn` | 3 | all | none (always) | `dot_burn`, `amount`% of max HP per tick, duration `amount_duration` |
| `retaliate_bleed` | 3 | all | none (always) | `dmg_taken_up` `amount`%, duration `amount_duration` |
| `retaliate_disorient` | 3 | all | `chance` (default 100) | `all_chances_down` `amount`, duration `amount_duration` |
| `retaliate_slow` | 3 | all | `chance` (default 100) | `slow` `amount` (percent or flat), duration `amount_duration`, timing `turn_start` |
| `retaliate_hp_tick` | 3 | all | `chance` (default 100) | `dot_bleed_hp` `amount`, duration `amount_duration` |
| `retaliate_stun` | 3 | all | none (always) | `stun` 1 turn |
| `retaliate_random_control` | 2 | all except pet hits and self skills | none | one of `stun`, `silence_elements`, `seal`, `sleep`, picked uniformly, for `amount` turns. Blocked by debuff immunity |
| `retaliate_cp_loss` | 6 | all | none | instant `cp_burn` `floor(attacker max CP · amount / 100)` |
| `retaliate_hp_loss` | 6 | all | none | instant `hp_cut`: flat `amount`, or `floor(attacker max HP · amount / 100)` when percent |
| `gear_retaliate_<family>` | 8 | all | item `chance` | apply `<family>` (stun, freeze 80, chaos, silence_elements, petrify, fear, accuracy_down, dot_poison, slow, dot_burn, dmg_taken_up, dodge_down, dmg_dealt_down) for the item's `duration` and `amount` |
| `gear_drain_attacker` | 8 | all | item `chance` | `hp_cut` drain on the attacker by `amount`% of max HP; the owner gains it |

When `retaliate_cp_loss` and the attacker's own `on_attack_cp_loss` (§4.4) are both active, add the two amounts and take CP once.

**Decided (fixes a legacy bug):** for the percent form of `retaliate_hp_loss`, the legacy client added the flat amount **and** the percent (amount + amount% of max HP). We use the percent only.

**GT-R04 Retaliate burn** (amount 5, amount_duration 3): attacker max HP 2,000 → 100 HP at each of its next 3 turn starts.
**GT-R05 CP loss** (defender `retaliate_cp_loss` 15, attacker has `on_attack_cp_loss` 8, attacker max CP 1,000): 150 + 80 = 230 CP lost once. Defender only, at 10% with max CP 1,310 → 131.
**GT-R06 HP loss:** flat 350 → 350. Percent 10 against max HP 3,000 → 300 (legacy gave 310).
**GT-R07 Random control:** defender has it with amount 2 → attacker gets one of the four controls for 2 turns. If the attacker is debuff-immune → "Resisted", nothing.

### 4.2 Lifesteal and healing on hits

| id | Event | Owner | Attack types | Result |
|---|---|---|---|---|
| `lifesteal` | 6 | attacker | all | owner heals `floor(damage · amount / 100)` |
| `lifesteal_mark` | 6 | defender (a debuff) | all | the **attacker** heals `floor(damage · amount / 100)` |
| `gear_lifesteal` | 6 | attacker gear | weapon | rolls item `chance`, then owner heals `floor(damage · amount / 100)` |
| `heal_when_hit` | 6 | defender gear | all | rolls `chance`; owner heals `amount`, or `round(max HP · amount / 100)` when percent |
| `cp_from_damage` | 6 | attacker talent | all | owner restores `floor(damage · pct / 100)` CP |
| `hp_from_damage` | 6 | attacker talent | all | rolls `chance`; owner heals `floor(damage · pct / 100)` |

`damage` = the HP actually removed by this hit, after shields. Several lifesteal sources add up before healing. Heals respect heal block (`status-effects.md` §5.5).

**Decided (fixes a legacy bug):** the legacy lifesteal read a battle-wide "total damage" value at a point where it still held the **previous** hit's number. Ours uses this hit's `damage`.

**GT-R08 Lifesteal:** `lifesteal` 50%, hit takes 300 HP → heal 150. With a second source at 20% → 150 + 60 = 210. The defender's shield absorbs the whole hit → 0 HP lost, no heal.

### 4.3 Crit and dodge triggers (from gear)

| id | Event | Owner | Result |
|---|---|---|---|
| `crit_stun` | 4 | attacker gear | defender gets `stun` 1 turn (no extra roll) |
| `crit_burn` | 4 | attacker gear | defender gets the item's burn-type debuff as stored |
| `crit_heal` | 4 | attacker gear | owner heals `amount`, or `floor(max HP · amount / 100)` when percent **[unverified: max HP as the base]** |
| `crit_focus` | 4 | attacker gear | owner gets `crit_up` `amount` for `duration` |
| `dodge_heal` | 1 | dodger gear | owner heals `amount`, or `floor(max HP · amount / 100)` when percent |
| `dodge_power` | 1 | dodger gear | owner gets `dmg_dealt_up` `amount`% for `duration` (after_action) |

Only one of each crit/dodge trigger fires per event, even if several items carry it (legacy took the first match).

**GT-R09 Crit heal:** `crit_heal` 5% with max HP 2,000 → +100 on every critical hit that deals damage. A crit that deals 0 → nothing.
**GT-R10 Dodge power:** `dodge_power` 20% for 2 → after dodging, the owner's next 2 actions deal +20%.

### 4.4 Owner-side triggers and conditions (the `effect-map.json` "also" parts)

| id | Comes from (`effect-map.json`, see the key's `triggers`) | Rule |
|---|---|---|
| `on_attack_cp_loss` | a dodge-down debuff's `trigger: on_own_attack` part | each time the owner's hit takes HP from a target, the **owner** loses `floor(own max CP · amount / 100)` CP (merged with `retaliate_cp_loss`, §4.1) |
| `on_hit_self_loss` | a "hurt when struck" debuff | when the owner is hit by a **weapon** attack and loses HP, the owner also loses `floor(max HP · amount / 100)` HP and `floor(max CP · amount / 100)` CP |
| `on_hit_cooldown_down` | a wind cooldown buff | when the owner loses HP to a hit, its wind (type 1) skill cooldowns drop by `amount` (minimum 0) |
| `hp_tax_on_attack` | an HP-tax debuff | event 10: roll `chance`. The owner loses `amount` HP (or `floor(own max HP · amount / 100)`) **once per attack**, and every target hit gains that amount |
| `self_rebound` | a self-rebound debuff | not a trigger but a redirect: while active, the HP damage of the owner's hits is dealt to the owner instead of the target. Checked at event 6, after shields. The target loses nothing |
| `first_hit_shield` | a damage-up buff's `first_hit_only` part | the `dmg_taken_down` part applies to the **first** hit the owner takes while the effect is active, then switches off (the damage-up part stays) |
| `holder_tick` | a damage-up buff's `on: holder` part | a normal `dot_bleed_hp` on the owner itself (`amount_reduce`% of max HP per turn start) while the buff lasts |
| `conditional_cleanse_up` | a CP-shield buff's `condition` part | while the owner's current CP ≤ max CP / 2, its cleanse chance is +100 |
| `heal_received_up` | a heal-boost buff (proposed family) | not a trigger: heals the owner receives are raised by `floor(heal · amount / 100)` |
| `cleanse_block` | a cleanse-block debuff (proposed family) | not a trigger: the owner can't be cleansed, except by a full cleanse from a class skill (`skills.md` §6.3, C2) |

**GT-R11 Theft** (owner max HP 2,000, amount 10 percent, chance 100): the owner hits 3 enemies with an area skill → the owner loses 200 once, and each enemy that lost HP gains 200.
**GT-R12 Hurt when struck** (amount 3, owner max HP 2,000 / max CP 1,500): hit by a weapon attack → −60 HP and −45 CP on top of the hit. Hit by a skill → nothing extra.
**GT-R13 First-hit shield** (amount_protection 100): first hit 500 → 0 damage. Second hit 500 → 500 (unless other reductions apply).
**GT-R14 Conditional cleanse up:** max CP 1,000. At CP 500 → cleanse +100 (always cleanses at turn start). At CP 501 → no bonus.
**GT-R15 Self rebound:** owner deals a 400-damage hit → owner loses 400, target loses 0.

### 4.5 Talent type procs

| id | Event | Filter | Result |
|---|---|---|---|
| `type_proc_weaken` | 5 | owner's hits with skill types 1 or 3 | rolls talent `chance`; target gets `dmg_dealt_down` `amount` for `duration` |
| `type_proc_freeze` | 5 | owner's hits with skill types 1 or 5 | rolls talent `chance`; target gets `freeze` 80 for `duration` |

**Decided:** the legacy procs used strict `>` for the roll. We use `≥` like every other chance.

---

## 5. Summary for the client

- Implement events 1–10 as hook points in the attack order (§2), and run every trigger through the common model (§1).
- Each `effect-map.json` key that carries a trigger now has a `triggers` list: `[{ "id", "event", "to", "chance_field", "amount_field", "duration_field", "attack_types", ... }]`. The server can send gear and talent triggers in the same shape.
- Unknown trigger IDs should be logged and skipped, not guessed.

---

## Open questions

1. **Trigger chains:** confirm that a trigger's result never fires another trigger in the same event.
2. **Counter on weapon hits only?** (also open in `status-effects.md`). This spec keeps "every hit".
3. **Gear on-attack and skills:** we chose weapon attacks only. Should some items be allowed to fire on skill hits too (a per-item `attack_types`)?
4. **Crit-heal base:** max HP (our reading) or damage dealt?
5. **Theft on area attacks:** one HP payment for the whole attack (legacy) or one per target?
6. **Gear retaliation list:** the legacy data has about 15 gear "when hit" keys. Map each one to a `gear_retaliate_<family>` entry when we build the item export.
