<?php

namespace App\Http\Controllers;

use App\Models\Character;
use App\Models\Item;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

/**
 * Boss loot feed for the roll window on the play page (Bearer token,
 * client.auth). Returns drops where one of the user's characters fought the
 * boss or won the roll. ?after=<id> returns only newer drops; without it only
 * the newest id is returned, so old drops are not replayed on page load.
 */
class LootApiController extends Controller
{
    public function feed(Request $request): JsonResponse
    {
        $user = $request->attributes->get('client_user');
        $charIds = Character::where('user_id', $user->id)->pluck('id')->all();
        $base = DB::table('loot_rolls')->where(function ($q) use ($charIds) {
            $q->whereIn('initiator_character_id', $charIds)->orWhereIn('winner_character_id', $charIds);
        });

        if (!$request->has('after')) {
            return response()->json(['ok' => true, 'last' => (int) ($base->max('id') ?? 0), 'drops' => []]);
        }

        $rows = $base->where('id', '>', (int) $request->query('after'))->orderBy('id')->limit(10)->get();
        $names = Item::whereIn('item_id', $rows->pluck('item_id'))->pluck('name', 'item_id');
        $tables = \App\Services\LootService::tables();

        $drops = $rows->map(function ($r) use ($names, $charIds, $tables) {
            return [
                'id' => (int) $r->id,
                'item' => $r->item_id,
                'name' => $names[$r->item_id] ?? $r->item_id,
                'rarity' => $r->rarity,
                'boss' => $tables[$r->source]['name'] ?? $r->source,
                'winner' => (int) $r->winner_character_id,
                'mine' => in_array((int) $r->winner_character_id, $charIds, true),
                'rolls' => json_decode($r->rolls, true) ?: [],
            ];
        })->values();

        return response()->json(['ok' => true, 'last' => (int) ($rows->max('id') ?? $request->query('after')), 'drops' => $drops]);
    }
}
