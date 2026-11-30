<?php

namespace App\Http\Controllers;

use App\Models\User;
use App\Services\Amf\SystemLoginService\RegistrationService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\Validator;

/**
 * JSON endpoints behind the HTML login / registration page (/play).
 *
 * The rules mirror the Flash client's own login screen (LoginManager):
 *  - register: username, mail and password must be non-empty, the password
 *    needs at least 6 symbols and must match its repeat;
 *  - username / email uniqueness and password hashing are done by the very
 *    same RegistrationService the AMF gateway uses, so an account created
 *    here is identical to one created in game;
 *  - check: same lookup + Hash::check as LoginService::loginUser, without
 *    issuing a session key (the game does that when it logs in).
 */
class AuthPageController extends Controller
{
    public function register(Request $request, RegistrationService $registration): JsonResponse
    {
        $validator = Validator::make($request->all(), [
            'username' => ['required', 'string', 'max:255'],
            'email'    => ['required', 'string', 'email', 'max:255'],
            'password' => ['required', 'string', 'min:6', 'max:255', 'confirmed'],
        ], [
            'username.required'  => "Username can't be empty!",
            'email.required'     => "Email can't be empty!",
            'email.email'        => 'Please enter a valid email address.',
            'password.required'  => "Password can't be empty!",
            'password.min'       => 'Password should contain at least 6 symbols!',
            'password.confirmed' => "Passwords don't match!",
        ]);

        if ($validator->fails()) {
            return $this->reply(false, $validator->errors()->first(), 422, [
                'errors' => $validator->errors()->toArray(),
            ]);
        }

        $result = $registration->registerUser(
            (string) $request->input('username'),
            (string) $request->input('email'),
            (string) $request->input('password'),
            'web'
        );

        $status = (int) ($result['status'] ?? 0);

        if ($status === 1) {
            return $this->reply(true, 'Account created! You can now enter the game.');
        }

        if ($status > 1) {
            $message = (string) ($result['result'] ?? 'Registration failed.');
            $field = stripos($message, 'email') !== false ? 'email' : 'username';
            return $this->reply(false, $message, 409, ['errors' => [$field => [$message]]]);
        }

        return $this->reply(false, 'Something went wrong on the server. Please try again.', 500);
    }

    public function check(Request $request): JsonResponse
    {
        $username = (string) $request->input('username', '');
        $password = (string) $request->input('password', '');

        if ($username === '') {
            return $this->reply(false, "Username can't be empty!", 422, ['errors' => ['username' => ["Username can't be empty!"]]]);
        }
        if ($password === '') {
            return $this->reply(false, "Password can't be empty!", 422, ['errors' => ['password' => ["Password can't be empty!"]]]);
        }

        $user = User::where('username', $username)->first();

        if (!$user || !Hash::check($password, $user->password)) {
            return $this->reply(false, "You've entered the wrong username or password!", 401);
        }

        return $this->reply(true, 'Welcome back, ' . $user->username . '!');
    }

    private function reply(bool $ok, string $message, int $status = 200, array $extra = []): JsonResponse
    {
        return response()->json(array_merge(['ok' => $ok, 'message' => $message], $extra), $status);
    }
}
