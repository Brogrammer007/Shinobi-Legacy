<?php

namespace App\Http\Controllers;

use App\Models\Character;
use App\Models\CharacterSkill;
use App\Models\User;
use App\Models\XP;
use App\Services\EffectMapper;
use App\Services\GameDataJson;
use Carbon\Carbon;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Str;

/**
 * Missions for the Godot client (Bearer token). Follows docs/spec/missions.md:
 *
 *  GET  /api/v2/missions?character_id=N
 *       -> {ok, level, missions: [{id, grade, level, enemies, rewards, premium, locked}]}
 *  POST /api/v2/missions/{id}/start   {character_id}
 *       -> {ok, token, mission, player: {...stat inputs, weapon_damage, skills}, enemies: [...]}
 *  POST /api/v2/missions/{id}/finish  {character_id, token, result: "win", score}
 *       -> {ok, xp_gained, gold_gained, level_up, character: {level, xp, xp_level_start, xp_next, gold}}
 *
 * The battle runs on the client (combat.md). Only wins are reported; a loss simply lets the
 * one-time token expire (30 minutes). Mission names/descriptions are never sent.
 */
class MissionApiController extends Controller
{
    private const TOKEN_TTL_MINUTES = 30;
    /** Grades shown on the mission board. "s" (staged map with energy) is listed but not startable yet. */
    private const BOARD_GRADES = ['c', 'b', 'a', 's', 'tp', 'ss', 'daily'];
    private const STARTABLE_GRADES = ['c', 'b', 'a', 'tp', 'ss', 'daily'];

    public function __construct(private GameDataJson $data, private EffectMapper $effects)
    {
    }

    public function index(Request $request): JsonResponse
    {
        $character = $this->character($request, (int) $request->query('character_id'));
        if (!$character) {
            return $this->reply(false, 'Character not found.', 404);
        }
        $user = $this->user($request);

        $missions = [];
        foreach ($this->data->table('mission') as $row) {
            $grade = (string) ($row['grade'] ?? '');
            if (empty($row['visible']) || !in_array($grade, self::BOARD_GRADES, true)) {
                continue;
            }
            $missions[] = $this->missionPayload($row, $character, $user);
        }

        return $this->reply(true, 'OK', 200, [
            'level'    => (int) $character->level,
            'missions' => $missions,
        ]);
    }

    public function start(Request $request, string $id): JsonResponse
    {
        $character = $this->character($request, (int) $request->input('character_id'));
        if (!$character) {
            return $this->reply(false, 'Character not found.', 404);
        }
        $user = $this->user($request);
        $row = $this->data->mission($id);
        if (!$row || empty($row['visible'])) {
            return $this->reply(false, 'Mission not found.', 404);
        }
        $mission = $this->missionPayload($row, $character, $user);
        if (!in_array($mission['grade'], self::STARTABLE_GRADES, true)) {
            return $this->reply(false, 'This mission type is not available yet.', 409);
        }
        if ($mission['locked']) {
            return $this->reply(false, $mission['locked_reason'], 403);
        }

        $enemies = [];
        foreach ($mission['enemies'] as $enemyId) {
            $enemy = $this->data->row('enemy', $enemyId);
            if (!$enemy) {
                return $this->reply(false, 'Mission data is incomplete.', 500);
            }
            $enemies[] = $this->enemyPayload($enemy);
        }

        $token = Str::random(48);
        Cache::put($this->tokenKey($token), [
            'user_id'      => $user->id,
            'character_id' => $character->id,
            'mission'      => GameDataJson::missionKey((string) $row['id']),
            'xp'           => (int) ($row['rewards']['xp'] ?? 20),
            'gold'         => (int) ($row['rewards']['gold'] ?? 20),
        ], now()->addMinutes(self::TOKEN_TTL_MINUTES));

        return $this->reply(true, 'OK', 200, [
            'token'   => $token,
            'mission' => $mission,
            'player'  => $this->playerPayload($character),
            'enemies' => $enemies,
        ]);
    }

    public function finish(Request $request, string $id): JsonResponse
    {
        $character = $this->character($request, (int) $request->input('character_id'));
        if (!$character) {
            return $this->reply(false, 'Character not found.', 404);
        }
        $user = $this->user($request);
        $tokenValue = (string) $request->input('token', '');
        $key = $this->tokenKey($tokenValue);
        $token = $tokenValue !== '' ? Cache::pull($key) : null; // one-time use

        if (!$token
            || (int) $token['user_id'] !== $user->id
            || (int) $token['character_id'] !== $character->id
            || $token['mission'] !== GameDataJson::missionKey($id)) {
            return $this->reply(false, 'This battle is no longer valid.', 409);
        }
        if ($request->input('result') !== 'win') {
            return $this->reply(true, 'No rewards for this battle.', 200, ['xp_gained' => 0, 'gold_gained' => 0, 'level_up' => false]);
        }

        // missions.md §5: gold, then XP with the active XP boost, then the leveling rule.
        $gold = (int) $token['gold'];
        $xp = (int) $token['xp'];
        $boostRate = (int) $character->xp_bonus_rate;
        $boostUntil = $character->double_xp_expire_at ? Carbon::parse($character->double_xp_expire_at) : null;
        if ($boostRate > 0 && $boostUntil && $boostUntil->isFuture()) {
            $xp = (int) floor($xp * (1 + $boostRate / 100));
        }

        $character->gold += $gold;
        $levelBefore = (int) $character->level;
        $levelUp = $character->isLevelCapped() ? false : $character->addXp($xp);
        if ($levelUp) {
            // One attribute point per level gained (missions.md §6.2, unverified rule kept as-is).
            $character->point_free += (int) $character->level - $levelBefore;
        }
        $character->save();

        return $this->reply(true, 'Mission complete!', 200, [
            'xp_gained'   => $xp,
            'gold_gained' => $gold,
            'level_up'    => (bool) $levelUp,
            'character'   => $this->progressPayload($character->fresh()),
        ]);
    }

    // ------------------------------------------------------------------ payloads

    private function missionPayload(array $row, Character $character, User $user): array
    {
        $level = (int) ($row['level'] ?? 1);
        $premium = !empty($row['premium']);
        $grade = (string) ($row['grade'] ?? '');
        $reason = '';
        if ($character->level < $level) {
            $reason = "Requires level $level.";
        } elseif ($premium && (int) $user->account_type !== 1) {
            $reason = 'Premium accounts only.';
        } elseif (!in_array($grade, self::STARTABLE_GRADES, true)) {
            $reason = 'Coming in a later update.';
        }

        return [
            'id'            => GameDataJson::missionKey((string) $row['id']),
            'grade'         => $grade,
            'level'         => $level,
            'enemies'       => array_values(array_map('strval', $row['enemies'] ?? [])),
            'rewards'       => [
                'xp'   => (int) ($row['rewards']['xp'] ?? 0),
                'gold' => (int) ($row['rewards']['gold'] ?? 0),
                'tp'   => (int) ($row['rewards']['tp'] ?? 0),
                'ss'   => (int) ($row['rewards']['ss'] ?? 0),
            ],
            'premium'       => $premium,
            'locked'        => $reason !== '',
            'locked_reason' => $reason,
        ];
    }

    /** Mechanics fields only (combat.md §2.1 / §5.2). */
    private function enemyPayload(array $e): array
    {
        $out = [];
        foreach (['id', 'level', 'hp', 'cp', 'dodge', 'critical', 'purify', 'accuracy', 'agility', 'combustion',
                  'reactive', 'calculation', 'calculation_agility', 'priority', 'combo_skill'] as $k) {
            if (array_key_exists($k, $e)) {
                $out[$k] = $e[$k];
            }
        }
        $out['attacks'] = array_map(fn ($a) => [
            'dmg'           => (float) ($a['dmg'] ?? 0),
            'cooldown'      => (int) ($a['cooldown'] ?? 0),
            'multi_hit'     => !empty($a['multi_hit']),
            'is_self_skill' => !empty($a['is_self_skill']),
            'is_static'     => !empty($a['is_static']),
            'next_skill'    => $a['next_skill'] ?? null,
            'effects'       => $this->effects->convert($a['effects'] ?? []),
        ], $e['attacks'] ?? []);

        return $out;
    }

    /** Raw stat inputs; the client derives HP/CP/agility/etc. with combat.md §2. */
    private function playerPayload(Character $c): array
    {
        $weapon = $c->equipment_weapon ? $this->data->row('library', (string) $c->equipment_weapon) : null;

        $equipped = array_filter(array_map('trim', explode(',', (string) $c->equipment_skills)));
        if (!$equipped) {
            $equipped = CharacterSkill::where('character_id', $c->id)->pluck('skill_id')->all();
        }
        $skills = [];
        foreach ($equipped as $skillId) {
            $s = $this->data->row('skills', (string) $skillId);
            if (!$s) {
                continue;
            }
            $skills[] = [
                'id'         => (string) $s['id'],
                'type'       => (int) ($s['type'] ?? 0),
                'damage'     => (int) ($s['damage'] ?? 0),
                'cp_cost'    => (int) ($s['cp_cost'] ?? 0),
                'cooldown'   => (int) ($s['cooldown'] ?? 0),
                'target'     => (string) ($s['target'] ?? 'Single'),
                'hit_chance' => (int) ($s['hit_chance'] ?? 0),
                'effects'    => $this->effects->convert($this->effects->skillEffects((string) $s['id'])),
            ];
        }

        return [
            'id'            => $c->id,
            'level'         => (int) $c->level,
            'gender'        => (int) $c->gender,
            'elements'      => array_values(array_filter([(int) $c->element_1, (int) $c->element_2, (int) $c->element_3])),
            'hair_style'    => preg_match('/^hair_(\d+)_/', (string) $c->hair_style, $m) ? (int) $m[1] : 1,
            'hair_color'    => (string) ($c->hair_color ?: '0|0'),
            'points'        => [
                'wind'      => (int) $c->point_wind,
                'fire'      => (int) $c->point_fire,
                'lightning' => (int) $c->point_lightning,
                'water'     => (int) $c->point_water,
                'earth'     => (int) $c->point_earth,
            ],
            'weapon_damage' => (int) ($weapon['damage'] ?? 0),
            'skills'        => $skills,
        ];
    }

    private function progressPayload(Character $c): array
    {
        $xpNext = (int) (XP::where('level', $c->level)->value('character_xp') ?: 0);
        $start = $c->level > 1 ? (int) (XP::where('level', $c->level - 1)->value('character_xp') ?: 0) : 0;
        return [
            'id'             => $c->id,
            'level'          => (int) $c->level,
            'xp'             => (int) $c->xp,
            'xp_level_start' => $start,
            'xp_next'        => $xpNext,
            'gold'           => (int) $c->gold,
            'point_free'     => (int) $c->point_free,
        ];
    }

    // ------------------------------------------------------------------ helpers

    private function character(Request $request, int $id): ?Character
    {
        return Character::where('id', $id)->where('user_id', $this->user($request)->id)->first();
    }

    private function user(Request $request): User
    {
        return $request->attributes->get('client_user');
    }

    private function tokenKey(string $token): string
    {
        return 'v2_battle_token.' . hash('sha256', $token);
    }

    private function reply(bool $ok, string $message, int $status = 200, array $extra = []): JsonResponse
    {
        return response()->json(array_merge(['ok' => $ok, 'message' => $message], $extra), $status);
    }
}
