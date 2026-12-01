<?php

namespace App\Services\Amf\ShadowWarService;

use App\Models\Character;
use App\Models\ShadowWarSeason;
use App\Models\ShadowWarSquad;
use App\Services\Amf\Concerns\ValidatesSession;
use Carbon\Carbon;
use Illuminate\Support\Facades\Log;

class DataService
{
    use ValidatesSession;

    /**
     * getSeason
     * Params: [charId, sessionKey]
     */
    public function getSeason($params)
    {
        $guard = $this->guardCharacterSessionFromParams($params);
        if ($guard) {
            return $guard;
        }

        $charId = $params[0] ?? null;
        Log::info("AMF ShadowWar.getSeason: Char $charId");

        // Village War seasons open and close by themselves (VillageWarService)
        $activeSeason = app(\App\Services\VillageWarService::class)->currentSeason();

        return [
            'status' => 1,
            'error' => 0,
            'active' => $activeSeason ? (bool)$activeSeason->active : false,
            'season' => [
                'num' => $activeSeason ? $activeSeason->num : 0,
                'date' => $activeSeason
                    ? Carbon::parse($activeSeason->start_at)->format('d/m/Y') . ' - ' . Carbon::parse($activeSeason->end_at)->format('d/m/Y')
                    : '',
                'time' => $activeSeason
                    ? max(0, (int)Carbon::now()->diffInSeconds(Carbon::parse($activeSeason->end_at), false))
                    : 0,
            ],
        ];
    }

    /**
     * getStatus
     * Params: [charId, sessionKey]
     */
    public function getStatus($params)
    {
        $guard = $this->guardCharacterSessionFromParams($params);
        if ($guard) {
            return $guard;
        }

        $charId = $params[0] ?? null;
        Log::info("AMF ShadowWar.getStatus: Char $charId");

        $char = $charId ? Character::find($charId) : null;
        if (!$char) {
            return ['status' => 0, 'error' => 'Character not found'];
        }

        $war = app(\App\Services\VillageWarService::class);
        if ($denied = $war->deny($char)) {
            return $denied;
        }

        $activeSeason = $war->currentSeason();
        // the squad is the character's village (characters.village)
        $assignment = $war->assignment($char, $activeSeason);

        $today = Carbon::now()->toDateString();
        if ($assignment->energy_last_reset !== $today) {
            $assignment->energy = 100;
            $assignment->energy_last_reset = $today;
            $assignment->energy_refills_today = 0;
            $assignment->save();
        }

        $squad = (int)$assignment->squad;
        $showProfile = $assignment->wasRecentlyCreated ?? false;

        $squads = [];
        for ($i = 0; $i < 5; $i++) {
            $sum = ShadowWarSquad::where('season_id', $activeSeason->id)
                ->where('squad', $i)
                ->sum('trophy');
            $squads[] = [
                'squad' => $i,
                'trophy' => $sum,
            ];
        }

        return [
            'status' => 1,
            'error' => 0,
            'show_profile' => $showProfile,
            'squad' => $squad,
            'trophy' => (int)$assignment->trophy,
            'rank' => (int)$assignment->rank,
            'energy' => (int)$assignment->energy,
            'squads' => $squads,
        ];
    }
}
