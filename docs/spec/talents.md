# Talents and sage arts: clean-room mechanics spec

Status: draft 1 (2026-11-29). Written from reading the legacy talent and sage services, the legacy talent and sage data, and the decompiled legacy client, then restated in our own words. Implement from this text alone. Related specs: `skills.md` (skill types 9 and 11, casting rules), `combat.md` (§7.1 CP, §7.3 SP), `status-effects.md` and `effect-map.json` (effects used by these skills), `stats-and-leveling.md` (tiers, §6.1 modifier order).

Conventions: `round` = half up, `floor`. `roll()` = uniform integer 1..100, success when `chance ≥ roll()`. **[unverified]** marks anything not confirmed. **GT-Txx** are golden-test examples. Talents, talent skills and sage paths are referred to by role or ID, never by their legacy names. Pick our own names later.

Two separate progression systems live here:
- **Talents** (§1–5): unlocked from tier 3, upgraded with **TP** (talent points).
- **Sage arts** (§6–8): unlocked at level 80, upgraded with **SS** (sage scrolls), and powered in battle by **SP**.

---

## 1. Talent structure

- A **talent** is a themed package of **talent skills** (skill type 9). In the legacy catalogue a talent has up to 6 skills.
- There are two talent kinds:
  - **Main talent** (legacy "extreme"): the character can hold **1**.
  - **Secondary talent** (legacy "secret"): the character can hold **2**, in slots A and B.
- Each talent skill has **levels 1–10**. Level 0 means "not learned yet". Every level is its own data row (`<skill_id>:<level>`).
- A talent skill can be **active** (cast from the talent bar) or **passive** (always on while the talent is held).
- A talent skill can name **prerequisites**: one or two other skills of the same talent that must be at **level ≥ 5** before this skill can be learned or upgraded.

Legacy catalogue size, for scale: 87 talent skills over about 19 talents. About 47 skills belong to main talents and 27 to secondary talents; the other 13 entries don't say which kind they are. Our first version needs only a few talents. The rules must handle any number.

### 1.1 Talent record

| Field | Meaning |
|---|---|
| `id` | Stable ID |
| `kind` | `main` or `secondary` |
| `price_gold`, `price_premium` | Cost to unlock ("discover") it. Either can be 0 |
| `premium_only` | Needs a premium account to unlock |
| `skills` | Ordered list of talent skill IDs (the panel shows them in this order), each with optional `prereq_1`, `prereq_2` |

### 1.2 Talent skill level row

| Field | Meaning |
|---|---|
| `damage_coef` | Active skills: damage = `floor(damage_coef · L)` (§4) |
| `cp_coef` | Active skills: CP cost = `round(cp_coef · L)` (§4) |
| `cooldown` | Own turns, as in `combat.md` §7.2 |
| `target` | `Target` (= single enemy), `All` or `Self` |
| `multi_hit` | As in `skills.md` §3.1. `target = All` forces it on |
| `effects` | Effect entries, same format as `skills.md` §2.1 |
| passive values | Passive skills only: named bonuses such as max HP up, damage up, max CP up, agility up, charge up, accuracy, dodge, cleanse chance, stun resist, damage taken down, revive chance, recover-HP triggers with a chance. They feed step 2 of the stat order (§5) |

`L` = the character's level.

---

## 2. Unlocking talents

### 2.1 Requirements

- The talent panel opens from **tier 3** (legacy: "level > 40 or tier code ≥ 4", which comes to the same thing because tier 2 caps at 40).
- **Main slot:** empty → the character may unlock any main talent.
- **Secondary slot A:** empty → any secondary talent.
- **Secondary slot B:** needs slot A filled **and tier 4** or higher.
- The same talent can't be held twice. A main talent can't go in a secondary slot, and a secondary talent can't go in the main slot.
- Pay `price_gold` **and** `price_premium`. Premium-only talents need a premium account.
- Unlocking gives the talent with all its skills at level 0.

**Server rule (fixes legacy gaps):** the legacy unlock service checked only price and premium. It didn't check tier, didn't check the tier-4 rule for slot B, didn't check that the talent's kind matched the slot, didn't stop the same talent being taken twice, and silently overwrote a filled main slot. Ours checks all of these and refuses to overwrite a filled slot. Freeing a slot is done by a reset (§3.2).

**GT-T01 Unlock:**
- (tier 3, no talents, main talent costing 500,000 gold, has 600,000) → OK, main slot filled, 100,000 gold left.
- (tier 3, slot A filled, asks for a secondary talent) → refused: slot B needs tier 4.
- (tier 4, slot A holds talent X, asks for X again) → refused (already held).
- (tier 2, L 40) → refused (panel locked).

### 2.2 TP: talent points

- `tp` is a per-character currency.
- Sources: mission rewards (`missions.md`; the legacy server never actually granted mission TP, which we fix there), events, and TP packages bought with premium currency.
- Legacy TP packages (premium → TP): 20 → 20, 100 → 125, 200 → 250, 400 → 600. These are content values.

---

## 3. Upgrading and resetting talents

### 3.1 Upgrade

- Upgrading a talent skill from level `n` to `n+1` costs `tp_cost(n+1)` TP:

| Level reached | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| TP cost | 5 | 10 | 25 | 50 | 100 | 200 | 300 | 450 | 600 | 800 |

  0 → 10 costs **2,540 TP** in total.
- **"Upgrade max"** option: keep buying levels in order while the remaining TP covers the next level. Stop at level 10 or when the next level is too expensive. If not even one level is affordable, refuse.
- Checks: the skill belongs to a talent the character holds, it is below level 10, and its prerequisites are at level ≥ 5.

**Server rule (fixes legacy gaps):** the legacy upgrade service accepted any skill ID. It didn't check that the skill belonged to a held talent or that prerequisites were met; only the client panel checked prerequisites. Ours checks both.

**GT-T02 Upgrade cost:** level 0 → 1 = 5 TP. Level 4 → 5 = 100. Level 9 → 10 = 800. Full 0 → 10 = 2,540.
**GT-T03 Upgrade max:**
- Level 0, 100 TP → level 4, 10 TP left (5+10+25+50 = 90; level 5 would need 100 more).
- Level 5, 1,000 TP → level 8, 50 TP left (200+300+450).
- Level 9, 799 TP → refused (needs 800).

**GT-T04 Prerequisites:** skill S3 needs S1 ≥ 5. (S1 at 4) → upgrading S3 refused. (S1 at 5) → allowed. A skill needing S2 and S3, with S2 at 7 and S3 at 3 → refused.

### 3.2 Reset (remove a talent)

- The player picks one or more held talents to remove.
- Cost per reset action: **1** reset item for premium accounts, **5** for free accounts. One action may remove several talents for that single price.
- For each removed talent:
  - its slot is emptied. If slot A is emptied while slot B is filled, B moves into A;
  - all its skills drop back to level 0, and every place they were equipped is cleared;
  - **spent TP is not refunded**, and the unlock price is not refunded either.
- **[unverified]** The legacy reset item came from shops and events; that belongs in `economy.md`.

**GT-T05 Reset:** (premium, holds main M and secondary A=X, B=Y, resets X, has 3 reset items) → 2 items left. Slot A = Y, slot B empty. X's skills are back to 0. (Free account, 4 reset items) → refused (needs 5).

---

## 4. Talent skills in battle

- Active talent skills sit on their own **talent bar**, not on the 8-slot equipped bar. Every active skill of every held talent with level ≥ 1 is on it.
- **Damage:** `floor(damage_coef · L)`. **CP cost:** `round(cp_coef · L)`. After that, everything works like a normal skill: CP cost adjustments (`combat.md` §7.1), cooldowns, dodge, damage pipeline, effects (`skills.md` §3.2).
- **Exact maths (decided):** compute `coef · L` exactly, for example with coefficients stored as integers × 100. The legacy client used floating point, so 11.2 × 85 came out as 951.999… and floored to **951**. We want **952**.
- Talent skills are blocked by the "talent lock" effect, by full-silence effects and by an "untouchable" self state (`status-effects.md` §4). They are **not** blocked by element locks.
- A few legacy talent skills had extra rules, such as only being usable with a teammate down, once per battle, or doing ×3 damage against a marked target. Those are per-skill content. Write them on the skill when we add one.
- **Passive talent skills** apply at battle start (stat bonuses, §5) or as triggers with their own chance (for example "heal X when HP drops below Y%").

**GT-T06 Talent skill numbers:**
- Damage: (coef 1.3, L 80) → 104. (coef 3.2, L 60) → 192. (coef 11.2, L 85) → 952 (legacy 951, see above).
- CP cost: (coef 10.09, L 85) → round(857.65) = 858. (coef 1.7, L 80) → 136. (coef 0.2, L 85) → 17.

---

## 5. Where talent and sage passives go in the stat order

`stats-and-leveling.md` §6.1 builds HP, CP and agility as: base → **talent modifiers** → **sage modifiers** → gear → battle effects.
- Talent passives with a percent apply as `v + floor(v · p / 100)`, flat ones as `v + amount`, on the running value, in the order the talent's skills are listed.
- Chance stats (dodge, crit, accuracy, cleanse) from passives add their points straight to the chance.
- Damage-up passives go into the damage pipeline as additive or percent increases (`combat.md` §6.3).

**GT-T07 Passive max HP order:** base 3,860, talent passive +10% → 4,246, sage passive +5% → 4,458 (4,246 + floor(212.3)), then gear.

---

## 6. Sage arts: structure

- Unlocked at **level 80**. Each character picks **one sage path** (legacy: two paths, A and B, each 2,000,000 gold). The choice is **permanent**: there is no reset in the legacy game. See open question 3.
- Each path has **10 sage skills** (skill type 11) with levels 1–10. Some are passive. All characters with a path also get two **shared** sage skills: the mode skill (§8) and a self heal that restores 25% HP and CP for 600 SP, +15% while sage mode is active.
- Sage skills can name prerequisites (`prereq_1`, `prereq_2`) at level ≥ 5, the same as talent skills.
- **SS** (sage scrolls) is the upgrade currency, with the **same cost table** as TP (§3.1), including "upgrade max". Legacy SS packages (premium → SS): 20 → 100, 100 → 550, 200 → 1,200, 400 → 2,500. The legacy server boosted these ×10 over what the client showed; this is content, not a rule.

**Server rules (fix legacy gaps):** the legacy sage upgrade accepted any skill ID. It didn't check that the skill was on the character's path or that prerequisites were met. Ours checks both, plus level 80.

### 6.1 Sage skill level row

| Field | Meaning |
|---|---|
| `damage` | Flat damage (not scaled by level, unlike talents) |
| `sp_cost` | SP cost (`combat.md` §7.3) |
| `cooldown`, `target`, `multi_hit`, `effects` | As for normal skills |
| passive values | Passive skills: max HP up, damage up, crit and accuracy below an HP threshold, CP cost down plus cooldown cut, chance triggers that need SP above a threshold, and so on |

---

## 7. Sage skills in battle

- Active sage skills sit on the **sage bar**. The number of equippable sage skills is

  `sage_slots = min(8, floor((L − 80) / 10) + 4)` for L ≥ 80.

  With our cap of 85 that is always **4**. It grows only if we raise the cap.
- Using one needs: cooldown 0, `SP ≥ adjusted cost`, and no talent lock or full-silence effect.
- If an AI-controlled unit can't pay, it falls back to a weapon attack (charge is not used for SP).
- SP gain and max SP: `combat.md` §7.3 and `stats-and-leveling.md` §2.3.

**Server rule:** an equip list for the sage bar must have no duplicates, only owned sage skills of the character's path (active ones only), and at most `sage_slots` entries. The legacy server only checked ownership and a hard cap of 8.

**GT-T08 Sage slots:** L 80 → 4. L 85 → 4. L 90 → 5. L 100 → 6. L 120 → 8. L 125 → 8.

---

## 8. Sage mode

- Can be activated only when **SP is full**. Activating it:
  - sets SP to 0;
  - gives the character the `sage_mode` buff for **5** turns (`after_action` timing), worth **+5%** damage on all attacks (percent increase in the pipeline);
  - while active, **SP skills cost 0** and **SP does not regenerate**;
  - the buff can't be cleansed or dispelled.
- **[unverified]** Activation plays an animation and hides the action bar, so it appears to use the turn. Our default: it uses the turn.
- Not available while the character is in an "untouchable" self state.
- Some sage skills read "while in sage mode" for a bonus (for example the shared heal's +15%).

**GT-T09 Sage mode:** (max SP 1,000, SP 1,000) → activates, SP 0, 5 turns of +5%. (SP 999) → can't activate. A 600-SP sage skill used during sage mode → costs 0, and SP stays 0 at the next turn start.

---

## Summary of new server rules in this file

1. Talent unlock checks tier, slot kind, the slot-B tier-4 rule and duplicates, and never overwrites a filled slot (§2.1).
2. Talent and sage upgrades check ownership (held talent or own path) and prerequisites (§3.1, §6).
3. The sage bar is limited by `sage_slots` and to active, owned, own-path skills (§7).
4. Talent skill numbers use exact decimal maths (§4).

---

## Open questions

1. **Catalogue:** how many talents (main and secondary) and sage paths in the first version?
2. **TP refunds on reset:** keep "no refund" (legacy) or refund some share of spent TP?
3. **Sage path reset:** allow changing path, and at what cost?
4. **Sage mode and the turn:** does activating it use the action (our default) or is it free?
5. **Mission TP and SS rewards:** set the amounts in `missions.md` / `economy.md` (the legacy server never granted them).
6. **Unknown-kind talent skills:** 13 legacy entries have no main/secondary tag. Decide when we map content.
