<?php

namespace App\Http\Controllers;

use App\Models\Character;
use App\Models\CharacterItem;
use App\Models\User;
use App\Services\GameDataJson;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

/**
 * Gear inventory for the Godot client (Bearer token, middleware client.auth).
 *
 *  GET  /api/v2/characters/{id}/inventory              -> {ok, gold, equipped{weapon,back,clothing,accessory}, items[...]}
 *  POST /api/v2/characters/{id}/equip  {slot, item_id} -> same payload
 *  POST /api/v2/characters/{id}/sell   {item_id, quantity} -> same payload
 *
 * Items come from character_items; their numbers from public/game_data/library.json.
 * Only mechanics fields are sent (id, slot, level, damage, sell price). Names, descriptions and
 * art stay on the server; the client shows its own names. Gear passive effects (gear "damage -5%"
 * and similar) are not part of this API yet: they need their own clean-room spec.
 */
class InventoryApiController extends Controller
{
    /** slot -> [character column, library type, character_items category] */
    private const SLOTS = [
        'weapon'    => ['equipment_weapon', 'wpn', 'weapon'],
        'back'      => ['equipment_back', 'back', 'back'],
        'clothing'  => ['equipment_clothing', 'set', 'set'],
        'accessory' => ['equipment_accessory', 'accessory', 'accessory'],
    ];

    /** Shown in the inventory; anything else (hair, essentials) is managed elsewhere. */
    private const LISTED_TYPES = ['wpn', 'back', 'set', 'accessory', 'item'];

    public function __construct(private GameDataJson $data)
    {
    }

    public function index(Request $request, int $id): JsonResponse
    {
        $c = $this->character($request, $id);
        if (!$c) {
            return $this->reply(false, 'Character not found.', 404);
        }
        return $this->reply(true, 'OK', 200, $this->payload($c));
    }

    public function equip(Request $request, int $id): JsonResponse
    {
        $c = $this->character($request, $id);
        if (!$c) {
            return $this->reply(false, 'Character not found.', 404);
        }
        $slot = (string) $request->input('slot', '');
        $itemId = (string) $request->input('item_id', '');
        if (!isset(self::SLOTS[$slot])) {
            return $this->reply(false, 'Unknown equipment slot.', 422);
        }
        [$column, $type] = self::SLOTS[$slot];
        $row = $this->data->row('library', $itemId);
        if (!$row || ($row['type'] ?? '') !== $type) {
            return $this->reply(false, 'That item does not fit this slot.', 422);
        }
        if (!CharacterItem::where('character_id', $c->id)->where('item_id', $itemId)->where('quantity', '>', 0)->exists()) {
            return $this->reply(false, 'You do not own that item.', 422);
        }
        if ((int) ($row['level'] ?? 1) > (int) $c->level) {
            return $this->reply(false, 'Requires level ' . (int) $row['level'] . '.', 422);
        }
        if ($slot === 'clothing' && !$this->fitsGender($itemId, (int) $c->gender)) {
            return $this->reply(false, 'This outfit is made for the other body type.', 422);
        }
        $c->update([$column => $itemId]);

        return $this->reply(true, 'Equipped.', 200, $this->payload($c->fresh()));
    }

    public function sell(Request $request, int $id): JsonResponse
    {
        $c = $this->character($request, $id);
        if (!$c) {
            return $this->reply(false, 'Character not found.', 404);
        }
        $itemId = (string) $request->input('item_id', '');
        $qty = max(1, (int) $request->input('quantity', 1));
        $row = $this->data->row('library', $itemId);
        if (!$row || empty($row['sellable'])) {
            return $this->reply(false, 'That item cannot be sold.', 422);
        }
        foreach (self::SLOTS as [$column]) {
            if ((string) $c->{$column} === $itemId) {
                return $this->reply(false, 'Take it off before selling it.', 422);
            }
        }

        $ok = DB::transaction(function () use ($c, $itemId, $qty, $row) {
            $stack = CharacterItem::where('character_id', $c->id)->where('item_id', $itemId)->lockForUpdate()->first();
            if (!$stack || (int) $stack->quantity < $qty) {
                return false;
            }
            if ((int) $stack->quantity === $qty) {
                $stack->delete();
            } else {
                $stack->decrement('quantity', $qty);
            }
            $c->increment('gold', (int) ($row['sell_price'] ?? 0) * $qty);
            return true;
        });
        if (!$ok) {
            return $this->reply(false, 'You do not have that many.', 422);
        }

        return $this->reply(true, 'Sold.', 200, $this->payload($c->fresh()));
    }

    // ------------------------------------------------------------------ helpers

    private function payload(Character $c): array
    {
        $equipped = [];
        foreach (self::SLOTS as $slot => [$column]) {
            $equipped[$slot] = (string) ($c->{$column} ?? '');
        }
        $items = [];
        foreach (CharacterItem::where('character_id', $c->id)->where('quantity', '>', 0)->orderBy('id')->get() as $ci) {
            $row = $this->data->row('library', (string) $ci->item_id);
            if (!$row || !in_array($row['type'] ?? '', self::LISTED_TYPES, true)) {
                continue;
            }
            $slot = $this->slotOf((string) $row['type']);
            $items[] = [
                'item_id'    => (string) $ci->item_id,
                'slot'       => $slot,            // weapon | back | clothing | accessory | "" (consumable)
                'quantity'   => (int) $ci->quantity,
                'level'      => (int) ($row['level'] ?? 1),
                'damage'     => (int) ($row['damage'] ?? 0),
                'sell_price' => (int) ($row['sell_price'] ?? 0),
                'sellable'   => !empty($row['sellable']),
                'premium'    => !empty($row['premium']),
                'equipped'   => $slot !== '' && $equipped[$slot] === (string) $ci->item_id,
                'fits'       => $slot !== 'clothing' || $this->fitsGender((string) $ci->item_id, (int) $c->gender),
            ];
        }

        return [
            'gold'     => (int) $c->gold,
            'level'    => (int) $c->level,
            'equipped' => $equipped,
            'items'    => $items,
        ];
    }

    private function slotOf(string $type): string
    {
        foreach (self::SLOTS as $slot => [, $t]) {
            if ($t === $type) {
                return $slot;
            }
        }
        return '';
    }

    /** Outfits end in _0 (body 0) or _1 (body 1); ids without a suffix fit both. */
    private function fitsGender(string $itemId, int $gender): bool
    {
        if (preg_match('/_([01])$/', $itemId, $m)) {
            return (int) $m[1] === $gender;
        }
        return true;
    }

    private function character(Request $request, int $id): ?Character
    {
        return Character::where('id', $id)->where('user_id', $this->user($request)->id)->first();
    }

    private function user(Request $request): User
    {
        return $request->attributes->get('client_user');
    }

    private function reply(bool $ok, string $message, int $status = 200, array $extra = []): JsonResponse
    {
        return response()->json(array_merge(['ok' => $ok, 'message' => $message], $extra), $status);
    }
}
