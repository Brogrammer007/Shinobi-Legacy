# Pets: clean-room mechanics spec

Status: draft 1 (2026-11-29). Written from reading the legacy pet services, the legacy pet data and the decompiled legacy client, then restated in our own words. Implement from this text alone. Related specs: `combat.md` (turn order, damage pipeline), `missions.md` §6.3 (pet XP and leveling), `status-effects.md` and `effect-map.json` (pet attack effects; the 23 pet-only keys are now mapped there with source `pet`), `triggered-effects.md`.

Conventions: `round` = half up, `floor`, `ceil`. `roll()` = 1..100, success when `chance ≥ roll()`. **[unverified]** marks anything not confirmed. **GT-Pxx** are golden-test examples. Pets are referred to by ID or role, never by legacy names.

---

## 1. Pet data

### 1.1 Pet type (catalogue)

| Field | Meaning |
|---|---|
| `id` | Stable ID |
| `dodge`, `crit`, `accuracy` | Fixed chance stats in %. Legacy: dodge 5–7, crit 5–7 (one at 15), accuracy 0, 10 or 20 |
| `cleanse` | Always 0 in legacy data |
| `price_gold`, `price_premium`, `premium_only` | Shop price |
| `combinable`, `combine_gold` | Can be used in pet combination (§6), and its gold share |
| `attacks` | 1–6 attack slots (§1.2) |
| presentation | Size, animations, name, description. No effect on mechanics |

The legacy data also has `hp`, `cp` and `agility` columns per pet. They are **ignored**: battle stats come from the pet's level only (§2).

Legacy catalogue size, for scale: 145 pet types. Most have 6 attacks unlocked at levels 1/5/10/15/20/25 or 1/10/20/30/40/50.

### 1.2 Attack slot

| Field | Meaning |
|---|---|
| `unlock_level` | Pet level needed for this slot |
| `cooldown` | Own turns, counted as in §3.2 |
| `dmg` | Damage coefficient (§2.2). 0 = no damage |
| `static_damage` | Optional. True = `dmg` is flat damage, not scaled by level |
| `self_skill` | True = no enemy target (buffs, heals) |
| `multi_hit` | Damage hits the whole enemy side |
| `effects` | Effect entries as in `skills.md` §2.1. Pets add a third target, `master` = the pet's owner character |

Slot 1 is always the basic attack (coefficient 1, cooldown 0, unlocked at level 1).

### 1.3 Owned pet (per character)

`instance_id`, `pet_type`, `name`, `level` (1–85), `xp` (cumulative, `missions.md` §6.3), `maturity` (MP, §6). A character may own **several pets of the same type**.

---

## 2. Battle stats

### 2.1 HP, CP, agility

With pet level `P`:
- max HP = `60 + 40·P`
- max CP = `60 + 40·P`
- agility = `9 + P`

These are the character formulas with no attribute points. Pets have no gear, no attributes, no talents and **no counter-damage** (counter chance 0).

**GT-P01 Pet stats:** P 1 → HP 100, CP 100, agility 10. P 30 → 1,260 / 1,260 / 39. P 85 → 3,460 / 3,460 / 94.

### 2.2 Attack damage

`damage = floor(dmg · round(3·P))`, or `floor(dmg)` for `static_damage` attacks. Use exact decimal maths, as in `talents.md` §4. After that the hit goes through the normal pipeline (`combat.md` §6.3): dodge, crit, damage modifiers, shields.

**GT-P02 Pet damage:** (dmg 1.2, P 30) → floor(1.2 · 90) = 108. (0.85, P 50) → floor(127.5) = 127. (2, P 85) → 510. (1, P 1) → 3.

### 2.3 Costs

Pet attacks cost **no CP**. Pets never charge, never use weapon attacks, and have no SP. The pet's CP bar exists only as a target for CP effects.

---

## 3. Pets in battle

### 3.1 Presence

- Only the **equipped** pet comes into battle (one per character). Allies' and enemies' pets come with their owners. Each side has up to 3 pet slots (`combat.md` §1).
- A pet has its own place on the agility gauge (`combat.md` §3). On ties it comes after all characters (slot order there).
- A dead pet stays dead for the rest of the battle. A pet's death never decides the battle.
- **[unverified]** Whether a pet keeps acting after its master dies. Legacy shows no check, so it keeps acting. That is our default.

### 3.2 Pet AI (each pet turn)

1. Lower every attack slot's remaining cooldown by 1 (minimum 0).
2. Pick a slot uniformly at random from the 6 slots. Re-pick if the slot is locked (`unlock_level` > P), empty, or on cooldown. The basic attack (slot 1, cooldown 0) is always valid, so this ends.
3. Pick a random living enemy as the target.
4. If the target is **asleep** and the attack is not a self skill, put that slot's cooldown back to 0 and go to step 2. After 20 re-picks in one turn, the pet skips the turn.
5. Set the chosen slot's cooldown to its `cooldown` value and resolve the attack like a skill (`skills.md` §3.2).

Status effects on the pet work as on any unit: stun loses the turn, chaos randomises, and so on. Pet attacks are blocked only by lose-turn effects, because pets have no skill types for silences to block **[unverified]**.

**GT-P03 Cooldowns:** a slot with cooldown 4 used on pet turn T → its remaining values at turn start are 3, 2, 1, and it can be picked again on T+4. That is one turn later than a character's cooldown of the same number, because the pet lowers its cooldowns before choosing.

### 3.3 Pet attacks and triggers

- Hits by pets **don't** fire the defender's random-control trigger (`triggered-effects.md` event 2). All other hit events fire normally.
- Effects with target `master` go to the pet's owner. Pet drain effects (HP or CP) give the drained amount to the **master**, not the pet.
- The legacy "pet_*" effect keys are variants of normal effects with pet art. `effect-map.json` maps them to the same families.

---

## 4. Getting, equipping and managing pets

### 4.1 Buying

- From the pet shop: pay gold and/or premium currency. Premium-only pets need a premium account.
- Duplicates are allowed. A new pet starts at level 1 with 0 XP and 0 MP.
- Other sources: rewards (`missions.md` reward strings), events, gacha.

### 4.2 Equipping

- Needs **tier 2** or higher (legacy: refused at tier code 1).
- Exactly one equipped pet, or none. Equipping replaces the current one.
- If a character owns exactly one pet and none is equipped, it is equipped automatically when the pet list is loaded.

### 4.3 Release and rename

- **Release** deletes the pet for good. It is refused for the equipped pet and for a pet in villa training (§5).
- **Rename** costs **1** rename item (premium account) or **3** (free account).

**Server rule (fixes a legacy gap):** the legacy release didn't check villa training, so a pet in training could be deleted. Ours refuses that.

---

## 5. Pet villa (training by time)

The villa raises a pet **one level** for gold and waiting time, as an alternative to XP.

- **Slots:** 4 training slots. 2 are open from the start. Each of the other 2 is unlocked for **400 premium currency** or **300 of a friendship material**.
- **Start training** a pet at level P (the pet must not be in a slot already):
  - cost `2,000 · P` gold;
  - duration `1,440 · P` seconds (24 minutes per level);
  - the slot becomes `training` until the end time.
- When the time is up, the slot becomes `ready`. **Checkout** raises the pet to P+1 and frees the slot.
- **Skip:** pay `max(1, ceil(remaining_seconds / 60))` premium currency, and the slot becomes `ready` at once.
- **Cancel:** frees the slot. The gold is **not** refunded **[unverified: legacy client may have refunded]**.
- A pet in training can't be equipped and doesn't gain mission XP **[unverified]**.

**Decided (fixes legacy bugs):**
- **Level cap:** training is refused at level 85. Legacy had no check.
- **XP on checkout:** XP is cumulative (`missions.md` §6.3), but the legacy checkout set XP to 0, which threw away progress and broke the table. Ours sets `xp = max(xp, petReq(P))` (the minimum XP for the new level), so XP never goes down.

**GT-P04 Villa cost:** P 10 → 20,000 gold, 14,400 s (4 h). P 1 → 2,000 gold, 1,440 s. P 84 → 168,000 gold, 120,960 s (33.6 h). P 85 → refused.
**GT-P05 Skip price:** 3,601 s left → 61. 60 s → 1. 1 s → 1. 14,400 s → 240.
**GT-P06 Checkout XP:** (P 10, xp 520) → P 11, xp 569 (= petReq(10)). (P 10, xp 600) → P 11, xp 600 (already past 569). (P 4, xp 100) → P 5, xp 142.

---

## 6. Pet combination

Two strong pets can be fused for a chance at a reward.

- Requirements: two **different** owned pets, both **level ≥ 30**, both with **MP ≥ 100**, both `combinable`.
- Cost: `combine_gold(left) + combine_gold(right)` gold (default 5,000 each). It is paid whether the fusion succeeds or fails.
- Success chance: **50%**, or **80%** while a boost is active. The boost costs 500 premium currency and lasts 3 hours.
- **Success:** both pets are consumed and the reward is granted.
- **Failure:** both pets stay, and each loses half its MP (`floor(MP / 2)`).
- **[unverified]** What the reward is. The legacy server granted a placeholder item, and the pet data only marks which pets are combinable. Design our own reward table in `economy.md`.
- **[unverified]** How MP is earned. The legacy server never increased it, so combination was unreachable without admin edits. Proposal: +1 MP per battle won with the pet equipped.

**GT-P07 Combination:** (both P 30, MP 100 and 150, gold shares 5,000 + 100,000, 120,000 gold) → pays 105,000. Roll 50 without boost → success. Roll 51 → failure, MP 50 and 75. With boost, roll 80 → success.
**GT-P08 Combination refused:** one pet P 29 → refused. One pet MP 99 → refused. The same pet picked twice → refused. 100,000 gold for a 105,000 cost → refused.

---

## 7. Pet leveling (pointer)

Pets gain XP on every mission finish, the same `xpGain` as the character, using the pet XP table, with a hard cap at 85 and no clamp (`missions.md` §6.3). Each level-up can unlock attack slots (§1.2): a slot is usable when `P ≥ unlock_level`.

**GT-P09 Slot unlock:** slots at levels [1, 5, 10, 15, 20, 25]. P 12 → slots 1–3. P 25 → all 6. P 4 → only slot 1.

---

## Summary of new server rules in this file

1. A pet in villa training can't be released or equipped (§4.3, §5).
2. Villa training stops at level 85, and checkout never lowers XP (§5).
3. Combination stays server-side (rolls and costs). MP needs a defined source (§6).

---

## Open questions

1. **Pets after the master dies:** keep acting (legacy) or leave the battle?
2. **Maturity points:** what earns MP, and what does combination give?
3. **Villa cancel refund:** full, partial or none?
4. **Pet catalogue size and the 6-slot unlock patterns** for the first version.
5. **Pet cooldown off-by-one** (GT-P03): keep it (legacy feel), or lower cooldowns after choosing, like characters do?
6. **Duplicate pets:** allowed (legacy). Keep, or limit to one per type?
