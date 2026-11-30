<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;
use Illuminate\Support\Str;

/**
 * Bearer token of the Godot game client. Not related to users.tokens (the in-game currency).
 */
class ClientAuthToken extends Model
{
    protected $fillable = ['user_id', 'token_hash', 'device', 'last_used_at', 'expires_at'];

    protected function casts(): array
    {
        return [
            'last_used_at' => 'datetime',
            'expires_at'   => 'datetime',
        ];
    }

    public function user(): BelongsTo
    {
        return $this->belongsTo(User::class);
    }

    public static function hash(string $plain): string
    {
        return hash('sha256', $plain);
    }

    /**
     * Creates a token for the user and returns [model, plainToken].
     *
     * @return array{0: self, 1: string}
     */
    public static function issue(User $user, ?string $device = null): array
    {
        $plain = Str::random(64);
        $days = max(1, (int) env('CLIENT_TOKEN_TTL_DAYS', 30));

        // Housekeeping: drop this user's expired tokens.
        static::where('user_id', $user->id)->where('expires_at', '<=', now())->delete();

        $token = static::create([
            'user_id'    => $user->id,
            'token_hash' => static::hash($plain),
            'device'     => $device !== null ? Str::limit($device, 100, '') : null,
            'expires_at' => now()->addDays($days),
        ]);

        return [$token, $plain];
    }

    public static function findValid(string $plain): ?self
    {
        return static::where('token_hash', static::hash($plain))
            ->where('expires_at', '>', now())
            ->first();
    }
}
