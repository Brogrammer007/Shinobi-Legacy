<?php

namespace App\Services;

/**
 * Turns legacy effect entries (skill-effect.json, enemy attacks) into the generic effect families
 * of docs/spec/status-effects.md, using the key -> family table in resources/game/effect-map.json
 * (a copy of docs/spec/effect-map.json from the clean-room spec work). Keys with no family are
 * dropped, so the client only ever sees our own family ids and numbers, never legacy names or texts.
 */
class EffectMapper
{
    /** Extra fields passed through to the client when the map sets them. */
    private const PASS = ['stats', 'skill_type', 'variant', 'flags', 'no_heal'];

    private ?array $map = null;
    /** @var array<string, array>|null skill id -> legacy effect list */
    private ?array $skillEffects = null;

    /** @return array<string, array> legacy key -> mapping entry */
    public function map(): array
    {
        if ($this->map !== null) {
            return $this->map;
        }
        $path = resource_path('game/effect-map.json');
        $raw = is_file($path) ? (json_decode((string) file_get_contents($path), true) ?: []) : [];
        foreach (['keys', 'effects'] as $wrap) {
            if (isset($raw[$wrap]) && is_array($raw[$wrap])) {
                $raw = $raw[$wrap];
                break;
            }
        }
        return $this->map = array_filter($raw, 'is_array');
    }

    /** Legacy effect list of a player skill, from public/game_data/skill-effect.json. */
    public function skillEffects(string $skillId): array
    {
        if ($this->skillEffects === null) {
            $this->skillEffects = [];
            $path = public_path('game_data/skill-effect.json');
            $rows = is_file($path) ? (json_decode((string) file_get_contents($path), true) ?: []) : [];
            foreach ($rows as $row) {
                if (isset($row['skill_id'])) {
                    $this->skillEffects[(string) $row['skill_id']] = $row['skill_effect'] ?? [];
                }
            }
        }
        return $this->skillEffects[$skillId] ?? [];
    }

    /** @param array<int, array> $legacy  @return array<int, array> generic effects */
    public function convert(array $legacy): array
    {
        $map = $this->map();
        $out = [];
        foreach ($legacy as $e) {
            if (!is_array($e) || !empty($e['passive'])) {
                continue;
            }
            $entry = $map[(string) ($e['effect'] ?? '')] ?? null;
            if (!$entry) {
                continue;
            }
            $triggers = $this->triggers($e, $entry);
            if (empty($entry['family'])) {
                if (!$triggers) {
                    continue;
                }
                // No status family, only triggers (docs/spec/triggered-effects.md): a carrier effect
                // named after its first trigger holds them for the effect's duration.
                $entry['family'] = $triggers[0]['id'];
            }
            $main = $this->part($e, $entry, $entry);
            if ($triggers) {
                $main['triggers'] = $triggers;
            }
            $out[] = $main;
            // "also": extra parts with the same duration and chance (rolled together with the main part).
            foreach ($entry['also'] ?? [] as $part) {
                if (!is_array($part) || empty($part['family']) || !empty($part['legacy_only'])
                    || isset($part['trigger']) || isset($part['condition']) || isset($part['on']) || !empty($part['first_hit_only'])) {
                    continue;  // not supported yet (needs triggers/conditions, S§6.7)
                }
                $g = $this->part($e, $part, $entry);
                $g['with_previous'] = true;
                $out[] = $g;
            }
        }
        return $out;
    }

    /** Trigger fields copied as they are (triggered-effects.md §1 and effect-map.json "triggers"). */
    private const TRIGGER_PASS = ['apply', 'apply_one_of', 'apply_timing', 'instant', 'percent_of', 'attack_types',
        'skill_type', 'skill_types', 'owner_role', 'once_per_attack', 'target_gains', 'redirect', 'consume_after_first',
        'skip_if', 'merge_with', 'threshold'];

    /** Triggers of one legacy entry with their numbers resolved from the data. */
    private function triggers(array $e, array $entry): array
    {
        $out = [];
        foreach ($entry['triggers'] ?? [] as $t) {
            if (!is_array($t) || empty($t['id'])) {
                continue;
            }
            if (array_key_exists('default_amount', $t)) {
                $amount = $t['default_amount'];
            } else {
                $amount = $e[(string) ($t['amount_field'] ?? 'amount')] ?? 0;
            }
            $duration = isset($t['duration_field']) ? ($e[(string) $t['duration_field']] ?? null) : null;
            $g = [
                'id'        => (string) $t['id'],
                'event'     => (string) ($t['event'] ?? ''),
                'to'        => (string) ($t['to'] ?? 'owner'),
                'chance'    => isset($t['chance_field']) ? (int) ($e[(string) $t['chance_field']] ?? 0) : (int) ($t['chance'] ?? 0),
                'amount'    => is_numeric($amount) ? (float) $amount : 0.0,
                'duration'  => (int) ($duration ?? $t['default_duration'] ?? 0),
                'calc_type' => (string) (($e['calc_type'] ?? '') ?: 'percent'),
            ];
            foreach (self::TRIGGER_PASS as $k) {
                if (isset($t[$k])) {
                    $g[$k] = $t[$k];
                }
            }
            $out[] = $g;
        }
        return $out;
    }

    /** One generic effect. $spec: the map entry or an "also" part; $entry: the key's map entry. */
    private function part(array $e, array $spec, array $entry): array
    {
        if (array_key_exists('default_amount', $spec)) {
            $amount = $spec['default_amount'];
        } else {
            $amount = $e[(string) ($spec['amount_field'] ?? 'amount')] ?? 0;
        }
        $kind = $entry['kind'] ?? strtolower((string) ($e['type'] ?? 'debuff'));
        $kind = $kind === 'buff' ? 'buff' : 'debuff';
        $target = $e['target'] ?? '';
        $g = [
            'id'        => (string) $spec['family'],
            'kind'      => $kind,
            'timing'    => (string) ($entry['timing'] ?? ''),
            'target'    => in_array($target, ['self', 'enemy', 'master'], true) ? $target : ($kind === 'buff' ? 'self' : 'enemy'),
            'multi_hit' => !empty($e['multi_hit']),
            'duration'  => (int) ($e['duration'] ?? 0),
            'chance'    => (int) ($e['chance'] ?? 0),
            'amount'    => is_numeric($amount) ? (float) $amount : 0.0,
            'calc_type' => (string) (($e['calc_type'] ?? '') ?: ($entry['calc_type'] ?? 'number')),
        ];
        $cpField = (string) ($spec['cp_field'] ?? $entry['cp_field'] ?? 'amount_cp');
        if (isset($e[$cpField]) && is_numeric($e[$cpField])) {
            $g['amount_cp'] = (float) $e[$cpField];
        }
        $rtField = (string) ($entry['reduce_type_field'] ?? 'reduce_type');
        if (!empty($e[$rtField])) {
            $g['reduce_type'] = strtoupper((string) $e[$rtField]);
        }
        if (isset($entry['default_ratio'])) {
            $g['ratio'] = (float) $entry['default_ratio'];
        }
        foreach (self::PASS as $k) {
            if (isset($spec[$k])) {
                $g[$k] = $spec[$k];
            } elseif ($k === 'flags' && isset($entry[$k])) {
                $g[$k] = $entry[$k];
            }
        }
        return $g;
    }
}
