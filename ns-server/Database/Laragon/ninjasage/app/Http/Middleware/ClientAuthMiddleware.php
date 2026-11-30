<?php

namespace App\Http\Middleware;

use App\Models\ClientAuthToken;
use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

/**
 * Accepts "Authorization: Bearer <token>" issued by POST /api/auth/login.
 * On success the token and user are available as request attributes
 * 'client_token' and 'client_user'.
 */
class ClientAuthMiddleware
{
    public function handle(Request $request, Closure $next): Response
    {
        $plain = $request->bearerToken();
        $token = $plain ? ClientAuthToken::findValid($plain) : null;
        $user = $token?->user;

        if (!$token || !$user) {
            return response()->json([
                'ok'      => false,
                'message' => 'Your session has expired. Please log in again.',
            ], 401);
        }

        // Avoid a write on every request: refresh last_used_at at most once a minute.
        if (!$token->last_used_at || $token->last_used_at->lt(now()->subMinute())) {
            $token->forceFill(['last_used_at' => now()])->save();
        }

        $request->attributes->set('client_token', $token);
        $request->attributes->set('client_user', $user);

        return $next($request);
    }
}
