<?php

namespace App\Services;

use App\Models\Character;
use App\Models\CharacterMail;
use App\Models\ShadowWarSeason;
use App\Models\ShadowWarSquad;
use App\Support\Villages;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;

/**
 * Village War: the Arena (Shadow War) played village against village.
 *
 * Seasons run by themselves: the first call after a season ended settles it
 * (winning village, rewards mailed) and opens the next one, starting on a
 * Monday and lasting "season_days" (database/data/villages.json, "war").
 * A character's squad is its village (characters.village).
 */
class VillageWarService
{
    /** Squad brackets as the ArenaRewards panel names them. */
    private const SQUAD_BRACKETS = [[1, 10], [11, 20], [21, 50], [51, 75], [76, 100]];
    private const TOP_BRACKETS = [[1, 5], [6, 10]];

    public function minLevel(): int
    {
        return (int) (Villages::war()['min_level'] ?? 20);
    }

    /** The running season; settles an ended one and opens the next if needed. */
    public function currentSeason(): ShadowWarSeason
    {
        return Cache::lock('village_war_season', 10)->block(10, function () {
            $now = Carbon::now();
            $active = ShadowWarSeason::where('active', true)->orderByDesc('num')->first();
            if ($active && $active->end_at->lte($now)) {
                $this->settle($active);
                $active = null;
            }
            if ($active) {
                return $active;
            }

            $days = max(1, (int) (Villages::war()['season_days'] ?? 7));
            $start = $now->copy()->startOfWeek(Carbon::MONDAY);
            $end = $start->copy()->addDays($days)->subSecond();
            while ($end->lte($now)) {
                $start->addDays($days);
                $end->addDays($days);
            }
            $num = (int) ShadowWarSeason::max('num') + 1;
            $season = ShadowWarSeason::create([
                'num' => $num,
                'start_at' => $start,
                'end_at' => $end,
                'active' => true,
            ]);
            Log::info("Village War: season $num opened ({$start} - {$end})");
            return $season;
        });
    }

    /**
     * Status check before a character may fight: level and village.
     * Returns null when allowed, else the client notice array.
     */
    public function deny(Character $char): ?array
    {
        if ((int) $char->level < $this->minLevel()) {
            return ['status' => 2, 'result' => 'Reach level ' . $this->minLevel() . ' to fight in the Village War.'];
        }
        if ($char->village === null) {
            return ['status' => 2, 'result' => 'Choose your village first. The village picker opens on the game page after you sign in there.'];
        }
        return null;
    }

    /** The character's assignment for the season, always in its own village. */
    public function assignment(Character $char, ShadowWarSeason $season): ShadowWarSquad
    {
        $assignment = ShadowWarSquad::firstOrCreate(
            ['character_id' => $char->id, 'season_id' => $season->id],
            [
                'squad' => (int) $char->village,
                'rank' => 0,
                'trophy' => 0,
                'energy' => 100,
                'energy_last_reset' => Carbon::now()->toDateString(),
                'energy_refills_today' => 0,
            ]
        );
        if ((int) $assignment->squad !== (int) $char->village) {
            $assignment->squad = (int) $char->village;
            $assignment->save();
        }
        return $assignment;
    }

    /** Total trophies per village for a season. */
    public function villageTrophies(int $seasonId): array
    {
        $totals = array_fill_keys(array_keys(Villages::all()), 0);
        $rows = ShadowWarSquad::where('season_id', $seasonId)
            ->selectRaw('squad, sum(trophy) as t')->groupBy('squad')->pluck('t', 'squad');
        foreach ($rows as $squad => $t) {
            if (isset($totals[(int) $squad])) {
                $totals[(int) $squad] = (int) $t;
            }
        }
        return $totals;
    }

    /** Ends a season: pick the winning village and mail the rewards. */
    public function settle(ShadowWarSeason $season): void
    {
        if ($season->settled_at) {
            $season->active = false;
            $season->save();
            return;
        }

        $totals = $this->villageTrophies($season->id);
        $winner = null;
        if (array_sum($totals) > 0) {
            arsort($totals);
            $winner = (int) array_key_first($totals);
            ksort($totals);
        }

        $rewards = Villages::war()['rewards'] ?? [];
        $players = ShadowWarSquad::where('season_id', $season->id)->where('trophy', '>', 0)
            ->orderByDesc('trophy')->orderBy('updated_at')->get(['character_id', 'squad', 'trophy']);

        $mails = [];   // character_id => [lines[], rewards[]]
        $add = function (int $charId, string $line, array $items) use (&$mails) {
            $mails[$charId][0][] = $line;
            foreach ($items as $i) {
                $mails[$charId][1][] = $i;
            }
        };

        foreach ($players->values() as $i => $p) {
            $place = $i + 1;
            if ($items = $this->bracket($rewards['top_global'] ?? [], self::TOP_BRACKETS, $place)) {
                $add($p->character_id, "Top players of all villages: #$place", $items);
            }
        }
        foreach ($players->groupBy('squad') as $squad => $members) {
            foreach ($members->values() as $i => $p) {
                $place = $i + 1;
                if ($items = $this->bracket($rewards['squad'] ?? [], self::SQUAD_BRACKETS, $place)) {
                    $add($p->character_id, '#' . $place . ' in the ' . Villages::name((int) $squad), $items);
                }
                if ($winner !== null && (int) $squad === $winner
                    && ($items = $this->bracket($rewards['winner_squad'] ?? [], self::TOP_BRACKETS, $place))) {
                    $add($p->character_id, 'Winning village bonus', $items);
                }
            }
        }

        DB::transaction(function () use ($season, $winner, $totals, $mails) {
            $result = $winner === null
                ? 'No village scored this season.'
                : 'The ' . Villages::name($winner) . ' won with ' . number_format($totals[$winner]) . ' trophies.';
            foreach ($mails as $charId => [$lines, $items]) {
                CharacterMail::create([
                    'character_id' => $charId,
                    'type'         => 'system',
                    'title'        => "Village War Season {$season->num} rewards",
                    'sender'       => 'Village War',
                    'body'         => $result . "\n\n" . implode("\n", $lines),
                    'rewards'      => array_values($items),
                    'claimed'      => false,
                    'viewed'       => false,
                ]);
            }
            $season->winner_squad = $winner;
            $season->squad_trophies = $totals;
            $season->settled_at = Carbon::now();
            $season->active = false;
            $season->save();
        });

        Log::info("Village War: season {$season->num} settled, winner " . ($winner === null ? 'none' : Villages::name($winner)) . ', ' . count($mails) . ' reward mails');
    }

    /** Rewards for a place, e.g. place 14 -> the "11-20" bracket. */
    private function bracket(array $table, array $brackets, int $place): array
    {
        foreach ($brackets as [$from, $to]) {
            if ($place >= $from && $place <= $to) {
                return array_values($table["$from-$to"] ?? []);
            }
        }
        return [];
    }

    /** Data for the ArenaRewards panel (/api/event/sw). */
    public function rewardsForPanel(): array
    {
        $r = Villages::war()['rewards'] ?? [];
        $strip = fn ($group) => array_map(
            fn ($items) => array_map(fn ($i) => explode(':', $i)[0], $items),
            $group ?: []
        );
        return [
            'squad'        => (object) $strip($r['squad'] ?? []),
            'winner_squad' => (object) $strip($r['winner_squad'] ?? []),
            'top_global'   => (object) $strip($r['top_global'] ?? []),
            'league'       => (object) $strip($r['league'] ?? []),
        ];
    }
}
