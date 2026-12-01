<?php

namespace App\Support;

use App\Models\Character;
use Illuminate\Support\Facades\Cache;

/**
 * The five villages (database/data/villages.json).
 *
 * A village id (0-4) is stored in characters.village and is also the
 * character's Shadow War squad, so the Arena (village war) uses it directly.
 */
class Villages
{
    private static ?array $list = null;
    private static ?array $war = null;

    /** Village War settings ("war" in villages.json): min_level, season_days, rewards. */
    public static function war(): array
    {
        if (self::$war === null) {
            self::all();
        }
        return self::$war;
    }

    /** @return array<int, array> villages indexed by id */
    public static function all(): array
    {
        if (self::$list === null) {
            $data = json_decode((string) @file_get_contents(database_path('data/villages.json')), true);
            self::$war = ($data['war'] ?? []) + ['min_level' => 20, 'season_days' => 7, 'rewards' => []];
            self::$list = [];
            foreach (($data['villages'] ?? []) as $v) {
                self::$list[(int) $v['id']] = $v;
            }
            ksort(self::$list);
        }
        return self::$list;
    }

    public static function get(?int $id): ?array
    {
        return $id === null ? null : (self::all()[$id] ?? null);
    }

    public static function exists($id): bool
    {
        return is_numeric($id) && isset(self::all()[(int) $id]);
    }

    public static function name(?int $id): string
    {
        return self::get($id)['name'] ?? 'No Village';
    }

    /** Public fields for the web shell / Godot client. */
    public static function publicList(): array
    {
        return array_values(array_map(fn (array $v) => [
            'id'          => (int) $v['id'],
            'key'         => $v['key'],
            'name'        => $v['name'],
            'short'       => $v['short'],
            'element'     => $v['element'],
            'color'       => $v['color'],
            'color_dark'  => $v['color_dark'],
            'motto'       => $v['motto'],
            'description' => $v['description'],
        ], self::all()));
    }

    /** Number of characters per village, for the "balanced" hint in the picker. */
    public static function population(): array
    {
        $counts = array_fill_keys(array_keys(self::all()), 0);
        foreach (Character::whereNotNull('village')->selectRaw('village, count(*) as n')->groupBy('village')->pluck('n', 'village') as $id => $n) {
            if (isset($counts[(int) $id])) {
                $counts[(int) $id] = (int) $n;
            }
        }
        return $counts;
    }

    /**
     * Remember which character a user is playing right now (set when the game
     * client loads a character), so the web shell can show its village.
     */
    public static function rememberActive(int $userId, int $charId): void
    {
        Cache::put("active_character.$userId", $charId, now()->addHours(12));
    }

    public static function activeCharacterId(int $userId): ?int
    {
        $id = Cache::get("active_character.$userId");
        return $id ? (int) $id : null;
    }
}
