<?php

namespace App\Services;

use Illuminate\Support\Facades\Cache;

/**
 * Reads public/game_data/<name>.json (mission, enemy, skills, library) and indexes rows by id.
 * Cached per file modification time, so editing a file is picked up automatically.
 *
 * Only mechanics fields leave the server through the v2 API; names, descriptions,
 * dialogs and art references stay here.
 */
class GameDataJson
{
    /** @var array<string, array<string, array>> */
    private array $memo = [];

    /** @return array<string, array> rows keyed by id */
    public function table(string $name): array
    {
        if (isset($this->memo[$name])) {
            return $this->memo[$name];
        }
        $path = public_path('game_data/' . $name . '.json');
        if (!is_file($path)) {
            return $this->memo[$name] = [];
        }
        $key = 'gamedata_json.' . $name . '.' . filemtime($path);
        $rows = Cache::remember($key, 86400, function () use ($path) {
            $data = json_decode((string) file_get_contents($path), true) ?: [];
            $out = [];
            foreach ($data as $row) {
                if (is_array($row) && isset($row['id'])) {
                    $out[(string) $row['id']] = $row;
                }
            }
            return $out;
        });

        return $this->memo[$name] = $rows;
    }

    public function row(string $name, string $id): ?array
    {
        return $this->table($name)[$id] ?? null;
    }

    /** "msn_7" and "msn_07" are the same mission. */
    public static function missionKey(string $id): string
    {
        return preg_match('/^msn_0*(\d+)$/', $id, $m) ? 'msn_' . $m[1] : $id;
    }

    public function mission(string $id): ?array
    {
        $key = self::missionKey($id);
        foreach ($this->table('mission') as $rowId => $row) {
            if (self::missionKey((string) $rowId) === $key) {
                return $row;
            }
        }
        return null;
    }
}
