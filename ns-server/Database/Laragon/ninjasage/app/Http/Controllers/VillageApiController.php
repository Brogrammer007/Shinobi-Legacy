<?php

namespace App\Http\Controllers;

use App\Models\Character;
use App\Models\User;
use App\Services\VillageService;
use App\Support\Villages;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

/**
 * Villages for the web shell (play.html) and the Godot client (Bearer token, client.auth).
 *
 *  GET  /api/v2/villages                 -> {ok, villages, population, characters, active}
 *  POST /api/v2/characters/{id}/village  {village} -> {ok, message, character}
 *
 * A character chooses its village once; afterwards only an admin can move it.
 */
class VillageApiController extends Controller
{
    public function index(Request $request): JsonResponse
    {
        $user = $this->user($request);
        $characters = Character::where('user_id', $user->id)->orderBy('id')
            ->get(['id', 'name', 'level', 'village']);

        $activeId = Villages::activeCharacterId($user->id);
        $active = $activeId ? $characters->firstWhere('id', $activeId) : null;

        return $this->reply(true, 'OK', 200, [
            'villages'   => Villages::publicList(),
            'population' => Villages::population(),
            'characters' => $characters->map(fn (Character $c) => $this->row($c))->values(),
            'active'     => $active ? $this->row($active) : null,
        ]);
    }

    public function choose(Request $request, int $id, VillageService $villages): JsonResponse
    {
        $user = $this->user($request);
        $character = Character::where('id', $id)->where('user_id', $user->id)->first();
        if (!$character) {
            return $this->reply(false, 'Character not found.', 404);
        }

        $village = $request->input('village');
        if (!Villages::exists($village)) {
            return $this->reply(false, 'Please choose one of the five villages.', 422);
        }
        if ($character->village !== null) {
            return $this->reply(false, $character->name . ' already belongs to the ' . Villages::name((int) $character->village) . '.', 409);
        }

        $villages->assign($character, (int) $village);

        return $this->reply(true, 'Welcome to the ' . Villages::name((int) $village) . '! The village banner is in your inventory.', 200, [
            'character' => $this->row($character->fresh()),
        ]);
    }

    private function row(Character $c): array
    {
        $v = Villages::get($c->village === null ? null : (int) $c->village);
        return [
            'id'      => $c->id,
            'name'    => $c->name,
            'level'   => (int) $c->level,
            'village' => $c->village === null ? null : (int) $c->village,
            'village_name' => $v['name'] ?? null,
        ];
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
