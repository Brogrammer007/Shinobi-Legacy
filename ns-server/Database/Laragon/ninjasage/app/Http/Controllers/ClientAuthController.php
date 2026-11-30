<?php

namespace App\Http\Controllers;

use App\Models\ClientAuthToken;
use App\Models\User;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Hash;

/**
 * Token auth for the Godot game client.
 *
 *  POST /api/auth/login   {username, password, device?} -> {ok, message, token, token_type, expires_at, user}
 *  GET  /api/auth/me      (Bearer)                      -> {ok, user}
 *  POST /api/auth/logout  (Bearer)                      -> {ok, message}   revokes the token used
 *
 * Credential check is the same as AuthPageController::check (and the AMF LoginService).
 */
class ClientAuthController extends Controller
{
    public function login(Request $request): JsonResponse
    {
        $username = trim((string) $request->input('username', ''));
        $password = (string) $request->input('password', '');

        $errors = [];
        if ($username === '') {
            $errors['username'] = ["Username can't be empty!"];
        }
        if ($password === '') {
            $errors['password'] = ["Password can't be empty!"];
        }
        if ($errors) {
            return $this->reply(false, reset($errors)[0], 422, ['errors' => $errors]);
        }

        $user = User::where('username', $username)->first();
        if (!$user || !Hash::check($password, $user->password)) {
            return $this->reply(false, "You've entered the wrong username or password!", 401);
        }

        $device = $request->input('device');
        [$token, $plain] = ClientAuthToken::issue($user, is_string($device) ? $device : null);

        return $this->reply(true, 'Welcome back, ' . $user->username . '!', 200, [
            'token'      => $plain,
            'token_type' => 'Bearer',
            'expires_at' => $token->expires_at->toIso8601String(),
            'user'       => $this->userPayload($user),
        ]);
    }

    public function me(Request $request): JsonResponse
    {
        /** @var User $user */
        $user = $request->attributes->get('client_user');

        return $this->reply(true, 'OK', 200, ['user' => $this->userPayload($user)]);
    }

    public function logout(Request $request): JsonResponse
    {
        /** @var ClientAuthToken $token */
        $token = $request->attributes->get('client_token');
        $token->delete();

        return $this->reply(true, 'Logged out.');
    }

    private function userPayload(User $user): array
    {
        return [
            'id'       => $user->id,
            'username' => $user->username,
            'email'    => $user->email,
        ];
    }

    private function reply(bool $ok, string $message, int $status = 200, array $extra = []): JsonResponse
    {
        return response()->json(array_merge(['ok' => $ok, 'message' => $message], $extra), $status);
    }
}
