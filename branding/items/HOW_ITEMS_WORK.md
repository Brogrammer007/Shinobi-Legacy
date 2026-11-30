# How equipment items work (Shinobi Legacy)

Based on the decompiled client (`Managers/OutfitManager.as`, `id/ninjasage/features/BaseShop.as`,
`Storage/StorageLoader.as`), a scan of all 5 088 item SWFs, and the Laravel server.

## 1. Item SWFs

The client loads an item SWF from `items/<id>.swf`, which the server serves from
`ns-server/Database/Laragon/ninjasage/public/items/` (a second copy is in
`ns-server/Custom Client/NS Custom Client V1/items/`). For gendered items, the id is
written as `set_12_%s` / `hair_12_%s`, and the client replaces `%s` with
`Character.character_gender` (0 = male, 1 = female).

Item SWFs **contain no classes and no exports**: 99% have no SymbolClass and no ABC code, and
nothing is linked by class name. After loading, the client reads **named instances on the root
timeline** (`loader.content.<name>`) and reparents them into the character rig:

| type | file name | root instance names the client reads | notes |
|---|---|---|---|
| weapon | `wpn_<n>.swf` | `weapon`, `icon` | `weapon` goes into `char_mc.weapon` (the hand holder). Its origin is the grip, and the blade points up (negative Y). It is usually 100-160 px long and often animated (shine via mask). |
| back item | `back_<n>.swf` | `back_item`, `icon` | goes into `char_mc.back` |
| accessory | `accessory_<n>.swf` | `accessory`, `icon` | shown as an icon only, not worn |
| clothing set | `set_<n>_0.swf` (male), `set_<n>_1.swf` (female) | `upper_body`, `lower_body`, `left_upper_arm`, `left_lower_arm`, `left_hand`, `left_upper_leg`, `left_lower_leg`, `left_shoe`, the same 6 `right_*` parts, optional `skirt`, `icon` | each part is placed into the same-named holder of the body rig, so the part's origin must equal the rig joint. Inside a part, a child named `skin_color` gets `ColorTransform.color` = the player's skin colour. |
| hair | `hair_<n>_0/1.swf` | `hair`, optional `back_hair`, `icon` | children `hair_color_1` / `hair_color_2` are flat-tinted with the player's hair colours. Masks and helmets are "hair" items. |
| face | `face_<n>_0/1.swf` | `face` (+ `skin_color`) | not sold in shops |

`icon` is a separate sprite, usually about 200x200 px, sometimes with a background. The shop and
inventory load it with `NinjaSage.loadItemIcon(holder, id, "icon")`. The icon often reuses the
worn parts' symbols and adds its own drawing on top, such as a face.

Art is almost always vector (DefineShape 1-4). About 64 files contain bitmaps
(`wpn_113`, `wpn_2051`, `back_57`, `set_84_0`, ...), which proves that bitmaps render fine
inside items. 66 newer sets carry a tiny ABC block with class names like
`set_186_0_fla.Symbol56_25`. These are timeline symbols. Each SWF is loaded into its own child
ApplicationDomain, so a duplicate name would not clash. Our pipeline renames
`<base>_fla` to `<new>_fla` anyway.

## 2. Catalogue: `public/game_data/*.json|bin`

The client downloads `https://shinobi.legacy/game_data/<name>.bin` (zlib of compact JSON):
`library`, `gamedata`, `weapon-effect`, `back_item-effect`, `accessory-effect`, and others.

`library.json` is a flat list with one entry per file id (sets and hair have separate `_0` and `_1` entries):

```json
{"id":"wpn_49","type":"wpn","name":"Katana","description":"...","level":22,"damage":154,
 "attack_type":"attack_06","price_gold":0,"price_tokens":100,"price_prestige":0,"price_pvp":0,
 "price_merit":0,"sell_price":10000,"premium":true,"buyable":true,"sellable":true,"buyable_clan":false}
```

* `type`: one of `wpn`, `set`, `hair`, `back`, `accessory`, `item`, `essential`
* `attack_type` (weapons): the weapon attack animation (`attack_01` kunai, `attack_05`, `attack_06` sword, `attack_07`, ...)
* `damage`: weapon damage. `premium`: emblem-only. `level`: the required level.
* Stats and effects are not in library. They live in `weapon-effect.json`,
  `back_item-effect.json` and `accessory-effect.json`, as `[{"id":"back_08","effects":[{"passive":true,
  "type":"Buff","target":"self","effect":"cp_recover","effect_name":"Recover CP","duration":0,
  "calc_type":"percent","amount":2,"chance":100}]}]`. The description text is written by hand
  and is not generated from the effects.
* Sets and hair have no effects.

**Regeneration warning:** `branding/names/rename_tool.py apply` rewrites `library.*` and
`gamedata.*` (and others) from `branding/backup/game_data_v2/`. The effect files are **not**
regenerated.

## 3. Shops

Shops are data-driven. The normal, PvP, clan and crew shops live in `gamedata.json`, in the entry
`{"id":"shop","data":{"normal":{"weapons":[...],"sets":["set_03_%s",...],"hairs":[...],
"backs":[...],"accs":[...],"items":[...],"essentials":[...],"skills":[...]},"pvp":{...},"clan":{...},"crew":{...}}}`.
The client builds the shop from `GameData.get("shop")` and shows the items in list order. Prices
and level come from `library`.

The server's `GameDataSeeder` copies each gamedata node into the `game_configs` table, so the `shop` key
holds the same JSON. The admin page `Filament/Pages/ShopManager.php` edits gamedata.json plus
library prices.

Buying (`CharacterService/ShopService::buyItem`) needs a row in the MariaDB **`items`** table
(`item_id, name, level, price_gold, price_tokens, category, premium`; category is `weapon`,
`set`, `hair`, `back` or `accessory`). The server checks level, premium, gold and tokens there,
reads `price_pvp` from library.json, and inserts into `character_items`. The `items` table is
filled by `GameDataSeeder` from library.json, and setup truncates and re-seeds it. The admin
pages `ItemCreator.php` and `WeaponCreator.php` only write library.json/.bin and the effect json.
They do not touch the DB.

## 4. Adding a new item: checklist

1. Put the SWF at `public/items/<id>.swf` (plus `_0` and `_1` for set and hair), with the
   root instance names from the table above. Copy it to the Custom Client items folder too.
2. Add a library entry for each file id, then rewrite json and bin.
3. For a weapon, back item or accessory, add its effects to the matching `*-effect.json` and `.bin`.
4. Add the shop listing to `gamedata.json` shop (use `_%s` for set and hair), rewrite the bin, and
   refresh `game_configs.shop`.
5. Upsert the `items` DB row or rows, or buying fails with "Item data not found!".

`make_items.py` does all of this for recolored variants.

## 5. Pipeline: `branding/items/make_items.py`

The spec lives in `branding/items/new_items.json`. Ids for set and hair are given without the gender suffix.

```
python -I branding/items/make_items.py build    # SWFs + everything below
python -I branding/items/make_items.py data     # library/shop/effects/DB only (run after rename_tool apply!)
python -I branding/items/make_items.py render   # PNG of every part + icon -> _work/render/<id>/
python -I branding/items/make_items.py check    # files, json/bin sync, shop, DB
python -I branding/items/make_items.py remove   # undo everything for the spec ids
```

* **Recolor.** The pipeline runs FFDec `-swf2xml`, rewrites every `<color type="RGB(A)">` in
  fills, lines and gradients through a theme (`gold`, `crimson`, `shadow`, `frost`, `jade`
  colorize, or `violet` hue shift), then runs `-xml2swf` and zlib-compresses the result. Black
  outlines are kept. Subtrees under `skin_color` and `hair_color_1/2` are kept because the
  client tints them. Skin tones in icon-only shapes are kept so the preview face is not dyed.
  `rename_instances` (for example `hair_color_1` to `hair_tone_1`) turns off runtime tinting,
  which bakes the recolored hair colour in.
* **Idempotent.** The script reads the *current* library.json and gamedata.json, removes its own
  ids, re-adds them, and rewrites json and bin in the same compact format that rename_tool uses.
  In the shop, an entry is inserted right after its base item.

## 6. Brand-new art instead of recolors

This is possible, because the format is simple (named sprites, no code):

* **Weapon or back item.** You need one sprite per item (`weapon` / `back_item`) plus an `icon`.
  There are no per-pose variants: the rig's holder sprite animates, and the item just rides on it.
  Requirements:
  * Get the registration point right. For a weapon it is the grip (the hand closes around
    (0,0), with the blade toward -Y). For a back item it is the attach point between the shoulders.
  * Match the scale of existing items. Katanas are about 1 300-3 200 twips (65-160 px) tall at 1x.
  * Make it about 200x200 px.
  
  The easiest route is to clone an existing SWF and replace its shape. You can do that with
  FFDec `-replace <swf> <out> <shapeId> image.png`, or `-importImages`/`-importShapes`, or by
  swapping the shape in XML. The new art then inherits the anchor and scale.
* **AI-generated bitmaps** work for weapons, back items, accessories and icons. The client
  accepts bitmap fills, as about 64 existing items show. Use a transparent PNG at 2x size, scaled
  0.5 in the matrix so it stays crisp. Bitmaps don't scale as cleanly as vectors in battle zoom,
  and the file is larger. You can also auto-trace the PNG to vector, with FFDec's SVG import or
  potrace, so it matches the game's flat cel style better.
* **Clothing sets** are much harder. You need 14 limb parts (plus a skirt), each drawn around the
  rig's joint origins and matching the body-shape silhouettes, with `skin_color` children where
  skin shows. You need both a male and a female file. The parts must also line up across every
  animation pose, since the rig rotates the limbs. Practical route: start from an existing set,
  keep its part sprites and origins, and redraw the shapes inside them (vector editor, or
  per-part bitmap overlays).
* **Hair** is one `hair` sprite, plus an optional `back_hair` behind the body, anchored on
  the head holder. Put the tintable areas in `hair_color_1` and `hair_color_2` children. This is
  moderate effort, and starting from an existing hair is again the easiest way.
