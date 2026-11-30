<?php

namespace App\Services\Amf\SenjutsuService;

use App\Models\Character;
use App\Services\Amf\Concerns\ValidatesSession;
use Illuminate\Support\Facades\Log;

class UpgradeService
{
    use ValidatesSession;

    /** SS needed to reach each level (also used for the refund on reset). */
    public const SS_COSTS = [
        1 => 5, 2 => 10, 3 => 25, 4 => 50, 5 => 100,
        6 => 200, 7 => 300, 8 => 450, 9 => 600, 10 => 800,
    ];

    /** Basic Spirit Arts every Spirit Art user has (type "other", one level, not upgradable). */
    public const BASIC_SKILLS = ['skill_3000', 'skill_3500'];

    /** Adds the basic Spirit Arts to a character that has learned a path. Returns true if changed. */
    public static function grantBasics(\App\Models\Character $char): bool
    {
        if (!$char->senjutsu_type) {
            return false;
        }
        $skills = self::parse($char->senjutsu_skills);
        $changed = false;
        foreach (self::BASIC_SKILLS as $id) {
            if (!isset($skills[$id])) {
                $skills[$id] = 1;
                $changed = true;
            }
        }
        if ($changed) {
            $char->senjutsu_skills = implode(',', array_map(fn ($id, $lv) => "$id:$lv", array_keys($skills), $skills));
        }
        return $changed;
    }

    /** "skill_3101:3,skill_3102:1" -> [id => level] */
    public static function parse($skillStr): array
    {
        $skills = [];
        foreach (array_filter(explode(',', (string) $skillStr)) as $p) {
            [$id, $lv] = array_pad(explode(':', $p, 2), 2, 1);
            $skills[$id] = (int) $lv;
        }
        return $skills;
    }

    /**
     * upgradeSkill
     * Params: [charId, sessionKey, baseSkillId, isMax]
     */
    public function upgradeSkill($charId, $sessionKey, $baseSkillId, $isMax = false)
    {
        $guard = $this->guardCharacterSession((int)$charId, $sessionKey);
        if ($guard) {
            return $guard;
        }

        Log::info("AMF Spirit Art.upgradeSkill: Char $charId skill $baseSkillId isMax $isMax");

        $char = Character::find($charId);
        if (!$char) return ['status' => 0, 'error' => 'Character not found'];

        // 1. Determine current level
        // Senjutsu skills are usually stored in 'senjutsu_skills' field as 'id:lv,id:lv'
        $ownedSenjutsu = $this->parseSkills($char->senjutsu_skills);
        $currentLevel = $ownedSenjutsu[$baseSkillId] ?? 0;

        if (in_array($baseSkillId, self::BASIC_SKILLS, true)) {
            return ['status' => 2, 'result' => 'This Spirit Art cannot be upgraded.'];
        }
        if ($currentLevel >= 10) {
            return ['status' => 2, 'result' => 'Already at maximum level!'];
        }

        $nextLevel = $currentLevel + 1;
        $totalSpentSs = 0;

        if ($isMax) {
            while ($nextLevel <= 10) {
                $cost = $this->getSsCost($nextLevel);
                if ($char->ss >= $totalSpentSs + $cost) {
                    $totalSpentSs += $cost;
                    $nextLevel++;
                } else {
                    break;
                }
            }
            $nextLevel--;
            if ($nextLevel <= $currentLevel) {
                return ['status' => 2, 'result' => 'Not enough SS to upgrade!'];
            }
        } else {
            $totalSpentSs = $this->getSsCost($nextLevel);
            if ($char->ss < $totalSpentSs) {
                return ['status' => 2, 'result' => 'Not enough SS!'];
            }
        }

        // 2. Execute Upgrade
        $char->ss -= $totalSpentSs;
        $ownedSenjutsu[$baseSkillId] = $nextLevel;
        $char->senjutsu_skills = $this->formatSkills($ownedSenjutsu);
        $char->save();

        return [
            'status' => 1,
            'spent_ss' => $totalSpentSs,
            'result' => 'Spirit Art upgraded successfully!'
        ];
    }

    private function getSsCost($level)
    {
        return self::SS_COSTS[$level] ?? 999999;
    }

    private function parseSkills($skillStr)
    {
        if (!$skillStr) return [];
        $skills = [];
        $parts = explode(',', $skillStr);
        foreach ($parts as $p) {
            if (strpos($p, ':') !== false) {
                list($id, $lv) = explode(':', $p);
                $skills[$id] = (int)$lv;
            } else {
                $skills[$p] = 1;
            }
        }
        return $skills;
    }

    private function formatSkills($skills)
    {
        $parts = [];
        foreach ($skills as $id => $lv) {
            $parts[] = "$id:$lv";
        }
        return implode(',', $parts);
    }
}
