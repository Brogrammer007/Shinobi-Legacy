<?php

namespace App\Http\Controllers;

use App\Models\Character;
use App\Models\User;
use App\Models\XP;
use App\Services\Amf\CharacterService\RegistrationService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\Validator;

/**
 * Character list / create / delete for the Godot client (Bearer token, middleware client.auth).
 *
 *  GET    /api/v2/characters        -> {ok, account_type, max_slots, characters: [...]}
 *  GET    /api/v2/characters/{id}   -> {ok, character: {... xp_next, point_free}, account: {tokens, account_type}}
 *  POST   /api/v2/characters        {name, gender, element, hair_style, hair_color, village?} -> {ok, message, character}
 *  DELETE /api/v2/characters/{id}   {password} -> {ok, message}
 *
 * Creation goes through the same RegistrationService as the AMF gateway, so slot limits
 * (free: 1, premium: 6), unique names and starting gear are identical.
 */
class CharacterApiController extends Controller
{
    public const HAIR_STYLES = 6;

    public function index(Request $request): JsonResponse
    {
        $user = $this->user($request);
        $characters = Character::where('user_id', $user->id)->orderBy('id')->get();

        return $this->reply(true, 'OK', 200, [
            'account_type' => (int) $user->account_type,
            'max_slots'    => $this->maxSlots($user),
            'characters'   => $characters->map(fn (Character $c) => $this->payload($c))->values(),
        ]);
    }

    /**
     * One character with what the village HUD needs: XP needed for the next level
     * (same table the reward services use) and the account's tokens.
     */
    public function show(Request $request, int $id): JsonResponse
    {
        $user = $this->user($request);
        $character = Character::where('id', $id)->where('user_id', $user->id)->first();
        if (!$character) {
            return $this->reply(false, 'Character not found.', 404);
        }

        // xp is the character's running total. The table gives, per level, the total needed to
        // leave that level, so the current level spans [req(level-1), req(level)).
        $xpNext = (int) (XP::where('level', $character->level)->value('character_xp') ?: 0);
        $xpLevelStart = $character->level > 1
            ? (int) (XP::where('level', $character->level - 1)->value('character_xp') ?: 0)
            : 0;

        return $this->reply(true, 'OK', 200, [
            'character' => $this->payload($character) + [
                'xp_level_start' => $xpLevelStart,
                'xp_next'    => $xpNext,
                'point_free' => (int) $character->point_free,
            ],
            'account' => [
                'tokens'       => (int) $user->tokens,
                'account_type' => (int) $user->account_type,
            ],
        ]);
    }

    public function store(Request $request, RegistrationService $registration): JsonResponse
    {
        $user = $this->user($request);

        $validator = Validator::make($request->all(), [
            'name'       => ['required', 'string', 'min:2', 'max:20', 'regex:/^[A-Za-z0-9 _\-]+$/'],
            'gender'     => ['required', 'integer', 'in:0,1'],
            'element'    => ['required', 'integer', 'between:1,5'],
            'hair_style' => ['required', 'integer', 'between:1,' . self::HAIR_STYLES],
            'hair_color' => ['required', 'string', 'regex:/^\d{1,8}\|\d{1,8}$/'],
            'village'    => ['nullable', 'integer', 'between:0,4'],
        ], [
            'name.required'    => 'Please enter a name.',
            'name.min'         => 'The name needs at least 2 characters.',
            'name.max'         => 'The name can have at most 20 characters.',
            'name.regex'       => 'Use only letters, numbers, spaces, _ and -.',
            'gender.*'         => 'Please choose a body type.',
            'element.*'        => 'Please choose an element.',
            'hair_style.*'     => 'Please choose a hair style.',
            'hair_color.*'     => 'Please choose a hair color.',
            'village.*'        => 'Please choose one of the five villages.',
        ]);

        if ($validator->fails()) {
            return $this->reply(false, $validator->errors()->first(), 422, [
                'errors' => $validator->errors()->toArray(),
            ]);
        }

        $name = trim(preg_replace('/\s+/', ' ', (string) $request->input('name')));

        $result = $registration->characterRegister([
            $user->id,
            null, // AMF session key: not used, the Bearer token already identified the user
            $name,
            (int) $request->input('gender'),
            (int) $request->input('element'),
            (string) $request->input('hair_color'),
            (int) $request->input('hair_style'),
        ]);

        $status = (int) ($result['status'] ?? 0);
        if ($status === 1) {
            $character = Character::where('user_id', $user->id)->where('name', $name)->latest('id')->first();
            if ($character && $request->filled('village') && \App\Support\Villages::exists($request->input('village'))) {
                app(\App\Services\VillageService::class)->assign($character, (int) $request->input('village'));
                $character->refresh();
            }
            return $this->reply(true, 'Character created!', 201, [
                'character' => $character ? $this->payload($character) : null,
            ]);
        }

        $message = (string) ($result['error'] ?? $result['result'] ?? 'Could not create the character.');
        if ($status === 2) {
            if (stripos($message, 'name') !== false) {
                $message = stripos($message, 'taken') !== false
                    ? 'That name is already taken.'
                    : $message;
                return $this->reply(false, $message, 409, ['errors' => ['name' => [$message]]]);
            }
            // Slot limit reached.
            $message = $this->maxSlots($user) > 1
                ? 'All character slots are in use.'
                : 'Free accounts have 1 character slot. Premium accounts get 6.';
            return $this->reply(false, $message, 409);
        }

        return $this->reply(false, 'Something went wrong on the server. Please try again.', 500);
    }

    public function destroy(Request $request, int $id): JsonResponse
    {
        $user = $this->user($request);
        $password = (string) $request->input('password', '');

        if ($password === '') {
            return $this->reply(false, 'Enter your password to confirm.', 422, [
                'errors' => ['password' => ['Enter your password to confirm.']],
            ]);
        }
        if (!Hash::check($password, $user->password)) {
            return $this->reply(false, 'Wrong password.', 403, ['errors' => ['password' => ['Wrong password.']]]);
        }

        $character = Character::where('id', $id)->where('user_id', $user->id)->first();
        if (!$character) {
            return $this->reply(false, 'Character not found.', 404);
        }

        $character->delete();

        return $this->reply(true, 'Character deleted.');
    }

    private function payload(Character $c): array
    {
        $elements = array_values(array_filter([
            (int) $c->element_1, (int) $c->element_2, (int) $c->element_3,
        ]));

        // hair_style is stored as "hair_XX_G"; the client only needs the style number.
        $hairStyle = 1;
        if (preg_match('/^hair_(\d+)_/', (string) $c->hair_style, $m)) {
            $hairStyle = (int) $m[1];
        }

        return [
            'id'         => $c->id,
            'name'       => $c->name,
            'level'      => (int) $c->level,
            'xp'         => (int) $c->xp,
            'gender'     => (int) $c->gender,
            'rank'       => (int) $c->rank,
            'prestige'   => (int) $c->prestige,
            'elements'   => $elements,
            'gold'       => (int) $c->gold,
            'tp'         => (int) $c->tp,
            'hair_style' => $hairStyle,
            'hair_color' => (string) ($c->hair_color ?: '0|0'),
            'village'    => $c->village === null ? null : (int) $c->village,
            'village_name' => $c->village === null ? null : \App\Support\Villages::name((int) $c->village),
        ];
    }

    private function maxSlots(User $user): int
    {
        // Same rule as CharacterService\RegistrationService.
        return ((int) $user->account_type >= 1) ? 6 : 1;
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
