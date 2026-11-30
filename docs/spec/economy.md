# Economy: clean-room mechanics spec

Status: draft 1 (2026-11-29). Written from reading the legacy shop, daily-reward, forge, market and pet services, the legacy item library, and the decompiled legacy client, then restated in our own words. Implement from this text alone. Related specs: `missions.md` (mission rewards, the reward-string grammar, Grade-S energy), `skills.md` §4 (skill shop), `talents.md` (TP, SS), `pets.md` (pet shop, villa, combination), `gacha.md`, `clan-crew.md`, `pvp.md` (their own currencies).

Conventions: `round` = half up, `floor`, `ceil`. **[unverified]** marks anything not confirmed. **GT-Exx** are golden-test examples. Items are referred to by category or generic ID, never by legacy names. All amounts here are **content values from the legacy game**. Re-tune them freely; only the rules are fixed.

---

## 1. Currencies

| Currency | Scope | Main sources | Main sinks |
|---|---|---|---|
| `gold` | character | missions, hunting, selling, daily rewards | item and skill shop, forging, talents, villa, pet combination |
| `premium` (legacy "tokens") | **account** (shared by all characters) | purchases, daily claim, events, rewards | premium items, skips, boosts, packages, re-rolls |
| `tp` | character | missions, packages | talent upgrades (`talents.md`) |
| `ss` | character | packages | sage upgrades (`talents.md`) |
| `prestige` | character | clan activities | clan shop (`clan-crew.md`) |
| `merit` | character | crew activities | crew shop (`clan-crew.md`) **[unverified: which mode pays it]** |
| `pvp_points` | character | PvP | PvP shop (`pvp.md`) |
| materials | character, as inventory items | hunting, missions, events, daily claims | forging, recipes |

- A currency never goes below 0. Every spend checks the full amount first and fails with no partial payment.
- An item can have prices in several currencies at once (gold **and** premium, and so on). Buying pays **all** of them.

---

## 2. Account type (premium)

- `account_type`: `free` or `premium`. Premium can be permanent or time-limited (`premium_until`).
- In the legacy server nothing could buy premium; only admins could set it. Open question 1.
- Premium advantages are listed where they apply. Collected here for balance work:

| Area | Free | Premium | Spec |
|---|---|---|---|
| Element slots | 2 | 3 | `stats-and-leveling.md` §3 |
| Skill presets | none | up to 4 | `skills.md` §5 |
| Premium-only items, skills, talents, pets | no | yes | each spec |
| Talent reset cost (reset items) | 5 | 1 | `talents.md` §3.2 |
| Pet rename cost (rename items) | 3 | 1 | `pets.md` §4.3 |
| Class change price | 3,000 | 2,000 | `skills.md` §6.1 |
| Daily roulette spins | 1 | 2 | §6.3 |
| Daily scratch tickets | 1 | 1 + streak | §6.4 |
| Hunting material daily claim | 5 | 10 | §7.1 |
| Market price tier | full price | member price | §8.2 |

---

## 3. Inventory and item catalogue

### 3.1 Item record

| Field | Meaning |
|---|---|
| `id`, `type` | Type: `weapon`, `back`, `accessory`, `outfit`, `hair`, `consumable` (battle item), `material`, `essential` (service items such as reset or rename items) |
| `level` | Level needed to buy, equip or use |
| `price_gold`, `price_premium`, `price_prestige`, `price_merit`, `price_pvp` | Prices. 0 = not paid in that currency |
| `buyable` | Sold in the normal shop |
| `buyable_clan` | Sold in the clan shop |
| `premium_only` | Needs a premium account to buy |
| `sellable`, `sell_price` | Can be sold, and the explicit sell price (§4.2) |
| `damage` | Weapons only: weapon-attack base damage (`combat.md` §5) |
| `effects` | Gear passives and battle-item recovery (§5, `triggered-effects.md` §3) |

Legacy library size, for scale: about 5,600 items (1,890 outfits, 1,190 hair, 1,180 weapons, 720 back items, 400 materials, 165 accessories, 58 battle items, 15 service items).

### 3.2 Inventory

- Stackable entries: `(item_id, quantity)`. Gear items stack too. Owning two copies of a weapon is two in one stack.
- **Equipped** gear sits in the character's equipment slots, not in the inventory stack.
- No inventory size limit in legacy **[unverified]**. Keep it unlimited unless we need a cap.

---

## 4. Shops

### 4.1 Buying

Checks, in order:
1. Quantity ≥ 1.
2. Item is on sale in this shop: `buyable` for the normal shop, `buyable_clan` for the clan shop.
3. Premium-only → needs premium.
4. Level ≥ item `level`.
5. Has `quantity ×` every price.

Then pay everything and add `quantity` to the stack.

**Server rule (fixes a legacy gap):** the legacy buy service never checked `buyable`, so any item, including event-only and gacha-only gear, could be bought by sending its ID. Ours checks it (the same fix as for skills in `skills.md` §4.1).

### 4.2 Selling

- Only items with `sellable = true`, only from the inventory stack (never equipped gear), quantity ≤ owned.
- Price per unit: `floor(price_gold / 2)` if the item has a gold price. Otherwise it is the item's `sell_price`. If that comes out as 0, the item can't be sold.
- Selling pays gold only. Premium and other currencies are never refunded.

**GT-E01 Sell price:** gold price 10 → 5 each. Gold price 36 → 18. No gold price, `sell_price` 7 → 7. `sellable = false` → refused. Selling 3 of a gold-price-36 item → 54.

### 4.3 Service items (bought with premium)

The reset item (talents), rename item (pets), a talent essence and a hunting material can be bought directly at a fixed premium price per unit (from the item's `price_premium`). Same rules as §4.1.

### 4.4 Packages and deals

- **Special deals:** fixed bundles with a premium price and a reward list in reward-string format (`missions.md`).
- **TP / SS packages:** fixed premium → TP or SS rates (`talents.md`).
- Bundles are content. The only rules are "pay, then grant every reward in the list, all in one transaction" and an optional per-character purchase limit **[unverified: legacy had none]**.

---

## 5. Battle items (consumables)

- Using a battle item **takes the character's turn** and removes one from the stack. Allowed only on the player's own controlled character.
- Recovery types: `hp_flat`, `hp_percent` (of max HP), `cp_flat`, `cp_percent`, `sp_flat`, `sp_percent`. An item may have several (HP and CP together).
- Amount: flat = `recover`. Percent = `floor(max · recover / 100)`. Then gear "item recovery bonus" effects raise it. Capped at max, and HP gain respects heal block.
- **Escape item:** ends the battle as a run (loss, no rewards; `combat.md` §5).
- **Mode-locked items** (capture items for special hunts, event items) only work in their mode. Using one elsewhere is refused and doesn't use the turn.

**GT-E02 Battle item recovery:** `hp_percent` 30 with max HP 1,310 → 393. `hp_flat` 45 at 1,290/1,310 → +20 (capped). `cp_percent` 75 with max CP 2,470 → 1,852. An item with HP 50% and CP 70% on max 2,000 / 1,000 → +1,000 HP, +700 CP.

---

## 6. Daily and login rewards

All "daily" resets happen at **server midnight**. **[unverified: time zone]** Pick one (UTC) and show a countdown.

### 6.1 Attendance (monthly)

- A login day is recorded once per calendar day. All days reset when a new month starts.
- 6 milestone rewards, unlocked at 1, 5, 10, 15, 20 and 25 login days this month. Each can be claimed once per month.

**GT-E03 Attendance:** 15 days logged → milestones 1–4 claimable, 5–6 locked. Claiming milestone 2 twice → the second claim is refused. On the 1st of the next month → count 1, all milestones unclaimed.

### 6.2 Daily claims

| Claim | Rule |
|---|---|
| Daily premium currency | Once per day: +25 premium |
| Daily XP | Once per day. Roll 1..100: if ≤ 20, the character gets an **XP bonus** of +r% (r uniform 10..30) on mission and hunting XP for 1 hour. Otherwise gain `L · m` XP, with m uniform 50..100. 0 XP if level-capped |
| Daily scroll (level 80+) | One special scroll item. **[unverified]** Legacy marked it claimed forever. We make it daily |

**Decided (fixes a legacy gap):** the legacy server also had a "take the 1-hour XP bonus" call that skipped the roll, so anyone could pick the bonus every day. Ours has only the rolled claim; a premium-only direct claim can be added later as a design choice.

**GT-E04 Daily XP:** L 40, roll 21, m 75 → +3,000 XP. L 40, roll 20 → no XP now, bonus r% for 1 hour. The XP range at L 40 is 2,000–4,000. At the level cap → 0 XP (the bonus can still roll).

### 6.3 Daily roulette

- Spins per day: 1 (free), 2 (premium).
- 10 segments, each a gold, premium or XP reward, picked **uniformly**.
- **Streak multiplier** `s`: 1 on the first day; +1 for each consecutive day the roulette is opened; after 7 it wraps to 1; a missed day resets it to 1. The prize amount is multiplied by `s`.
- XP is 0 if level-capped.

**Decided (fixes a legacy bug):** a character who had never opened the roulette panel got streak 0, and so ×0 prizes. Ours never uses a streak below 1.

**GT-E05 Roulette streak:** day 1 → ×1. Days 1, 2, 3 in a row → ×3 on day 3, so a 500-gold segment pays 1,500. Day 8 in a row → ×1. Days 1–4, skip day 5, day 6 → ×1.

### 6.4 Daily scratch

- Tickets per day: free 1; premium `1 + scratch_streak`.
- Each ticket gives one reward from a pool of **common**, **rare** (pets and skills) and **grand** prizes. Rare and grand prizes the character already owns are removed from the pool.
- **Pity counters** (per character): `rare_progress` and `grand_progress` go up by 1 per ticket.
  - **Grand:** below 100 → never. 100..499 → chance `(progress − 100) / 400`. 500 or more → guaranteed. Getting one resets `grand_progress` to 0.
  - **Rare:** below 50 → never. 50..199 → chance `(progress − 50) / 150`. 200 or more → guaranteed. Resets `rare_progress`.
  - Grand is checked first, then rare, then a common prize is drawn uniformly.

**GT-E06 Scratch pity:** rare progress 49 → 0%. 125 → 50%. 200 → 100%. Grand progress 300 → 50%. 500 → 100%.

### 6.5 Welcome (new player) rewards

- 7 rewards for a new character's first 7 login days.
- **Decided (fixes a legacy gap):** legacy let all 7 be claimed on day 1. Ours makes reward n claimable from the character's n-th distinct login day, each once.

**GT-E07 Welcome:** 3 login days → rewards 1–3 claimable, 4–7 locked. Claiming reward 2 again → refused (nothing granted twice).

---

## 7. Gathering and forging

### 7.1 Hunting grounds (material farming)

- A hunting battle (one of 5 zones) uses the normal battle engine (`missions.md` flow with start and finish tokens).
- Rewards on a win: `100 · L` XP (raised by the daily XP bonus, §6.2), `200 · L` gold, and 1–4 hunting materials depending on the zone. The equipped pet gets the same XP (`pets.md` §7).
- Hunting materials: daily claim of 5 (free) or 10 (premium), or buy for 5 premium each.
- **[unverified]** Legacy had no entry cost or daily limit for hunts. Consider one, since this is a gold and XP faucet.

**GT-E08 Hunting reward:** L 40 → 4,000 XP and 8,000 gold. L 40 with a +20% XP bonus → 4,800 XP.

### 7.2 Forging (blacksmith and recipe forges)

A **recipe**: `output_item`, `base_item` (optional; a lower weapon that is consumed), `materials` (item → quantity), `price_gold`, `price_premium`.
- **Gold route:** pay `price_gold` + all materials + the base item.
- **Premium route:** pay `price_premium` + the base item, with **no materials**.
- If the base item is the equipped weapon, it is consumed and the character falls back to the starter weapon.
- Recipe forges in the hunting and material markets work the same way, but are material-only (no premium route).

**GT-E09 Forge** (recipe: base weapon W1, 3 of material M, 1,000 gold or 100 premium):
- Gold route with W1, 3 M and 1,000 gold → output added. W1 and 3 M are gone, −1,000 gold.
- Premium route with W1 and 100 premium (no M needed) → output added, W1 gone.
- Gold route with 2 M → refused, nothing taken.

---

## 8. Markets

### 8.1 Mail

- Mail can carry rewards in reward-string format. Claiming grants everything once and marks the mail claimed. A second claim is refused.
- Mail also carries invitations (clan, crew). Accepting goes through the normal join rules (`clan-crew.md`).

### 8.2 Rotating skill market

- A time-limited market offering a few skills from a larger pool.
- Each offer has two prices: free-account and member (premium). Some offers are ordered: offer n needs offer n−1 bought first.
- Owning the skill → refused.
- **Refresh:** a paid re-roll of the offers (premium cost per refresh, limited refreshes per period).

### 8.3 Material and creature markets

- Exchange materials for items through recipes (§7.2).
- A creature-garden mode sells entry with its own currency and rewards. That is content for a later spec **[unverified]**.

---

## Summary of new server rules in this file

1. Shops check `buyable` / `buyable_clan` (§4.1).
2. Daily XP has no bonus-picking bypass (§6.2).
3. The roulette streak is never below 1 (§6.3).
4. Welcome rewards are gated by login days (§6.5).
5. Every multi-reward grant (deal, mail, package) is one transaction (§4.4, §8.1).

---

## Open questions

1. **Monetization:** how players get premium currency and premium account time (store? none?). Legacy had no purchase flow.
2. **Daily reset time zone:** UTC or a fixed regional time?
3. **Hunting limits:** entry cost or daily cap for the hunting XP and gold faucet?
4. **Daily scroll:** daily (our choice) or once ever (legacy)?
5. **Package purchase limits:** per character, per account, or unlimited?
6. **Merit currency:** confirm the source mode, then move the details into `clan-crew.md`.
7. **Inventory cap:** keep it unlimited?
