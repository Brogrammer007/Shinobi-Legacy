<?php

namespace App\Services;

use App\Models\Character;
use App\Models\ShadowWarSeason;
use App\Models\ShadowWarSquad;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;

/**
 * Puts a character into a village (database/data/villages.json).
 *
 * The village id doubles as the Shadow War squad, so an existing assignment
 * for the running season is moved to the new village as well. The character
 * also receives the village banner (back item back_9601..back_9605, made by
 * branding/items/make_items.py).
 */
class VillageService
{
    public static function bannerId(int $village): string
    {
        return 'back_' . (9601 + $village);
    }

    public function assign(Character $character, int $village): void
    {
        DB::transaction(function () use ($character, $village) {
            $character->village = $village;
            $character->village_chosen_at = Carbon::now();
            $character->save();

            $banner = self::bannerId($village);
            if (!\App\Models\CharacterItem::where('character_id', $character->id)->where('item_id', $banner)->exists()) {
                (new \App\Services\Amf\RewardGrantService())->grant($character, $banner);
            }

            $season = ShadowWarSeason::where('active', true)->orderByDesc('num')->first();
            if ($season) {
                ShadowWarSquad::where('character_id', $character->id)
                    ->where('season_id', $season->id)
                    ->update(['squad' => $village]);
            }
        });

        Log::info("Village: character {$character->id} joined village $village");
    }
}
