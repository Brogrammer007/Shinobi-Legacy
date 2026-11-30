<?php

namespace App\Services\Amf\SenjutsuService;

use App\Models\Character;
use App\Models\CharacterItem;
use App\Models\User;
use App\Services\Amf\Concerns\ValidatesSession;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;

/**
 * Spirit Art reset ("Secret Forbidden Art Ritual", client panel ResetSenjutsu):
 *   CharacterService.resetSenjutsu        [charId, sessionKey, [type]]
 *   CharacterService.buySenjutsuEssential [sessionKey, charId, quantity]
 * The reset costs Ninja Seal Gan (essential_11): 1 for normal accounts (type >= 1),
 * 5 for type 0, as the panel shows. The Spirit Art path, its skills and the
 * equipped Spirit Arts are cleared and every SS spent on upgrades is refunded,
 * so the player can pick the other path without losing progress.
 */
class ResetService
{
    use ValidatesSession;

    public const ESSENTIAL = 'essential_11';
    public const TOKENS_PER_ESSENTIAL = 200; // the price the panel shows

    public function resetSenjutsu($charId, $sessionKey, $selected = [])
    {
        $guard = $this->guardCharacterSession((int) $charId, $sessionKey);
        if ($guard) {
            return $guard;
        }

        Log::info("AMF Spirit Art.resetSenjutsu: Char $charId " . json_encode($selected));
        if (empty($selected)) {
            return ['status' => 0, 'error' => 'No Spirit Art selected'];
        }

        return DB::transaction(function () use ($charId) {
            $char = Character::lockForUpdate()->find($charId);
            if (!$char) {
                return ['status' => 0, 'error' => 'Character not found'];
            }
            if (!$char->senjutsu_type) {
                return ['status' => 0, 'error' => 'No Spirit Art learned'];
            }

            $user = User::find($char->user_id);
            $required = ($user && (int) $user->account_type >= 1) ? 1 : 5;
            $gan = CharacterItem::where('character_id', $charId)->where('item_id', self::ESSENTIAL)->lockForUpdate()->first();
            if (!$gan || $gan->quantity < $required) {
                return ['status' => 2, 'error' => 'Not enough Ninja Seal Gan!', 'result' => 'Not enough Ninja Seal Gan!'];
            }

            $refund = 0;
            foreach (UpgradeService::parse($char->senjutsu_skills) as $id => $level) {
                if (in_array($id, UpgradeService::BASIC_SKILLS, true)) {
                    continue; // free basics, nothing was spent
                }
                for ($lv = 1; $lv <= min(10, $level); $lv++) {
                    $refund += UpgradeService::SS_COSTS[$lv] ?? 0;
                }
            }

            $gan->quantity -= $required;
            $gan->quantity > 0 ? $gan->save() : $gan->delete();

            $char->senjutsu_type = null;
            $char->senjutsu_skills = null;
            $char->senjutsu_equipped_skills = '';
            $char->ss += $refund;
            $char->save();

            Log::info("Spirit Art reset: Char $charId refunded $refund SS");
            return ['status' => 1, 'ss' => (int) $char->ss, 'refund_ss' => $refund];
        });
    }

    public function buySenjutsuEssential($sessionKey, $charId, $quantity)
    {
        $guard = $this->guardCharacterSession((int) $charId, $sessionKey);
        if ($guard) {
            return $guard;
        }

        $quantity = max(1, min(99, (int) $quantity));
        $cost = self::TOKENS_PER_ESSENTIAL * $quantity;
        Log::info("AMF Spirit Art.buySenjutsuEssential: Char $charId Qty $quantity ($cost tokens)");

        return DB::transaction(function () use ($charId, $quantity, $cost) {
            $char = Character::find($charId);
            $user = $char ? User::lockForUpdate()->find($char->user_id) : null;
            if (!$char || !$user) {
                return ['status' => 0, 'error' => 'Character not found'];
            }
            if ($user->tokens < $cost) {
                return ['status' => 2, 'result' => 'Not enough tokens!'];
            }

            $user->tokens -= $cost;
            $user->save();

            $item = CharacterItem::firstOrNew(['character_id' => $charId, 'item_id' => self::ESSENTIAL]);
            $item->quantity = (int) $item->quantity + $quantity;
            $item->category = $item->category ?: 'essential';
            $item->save();

            return [
                'status' => 1,
                'result' => "Bought $quantity Ninja Seal Gan!",
                'tokens' => (int) $user->tokens,
                'essential' => (int) $item->quantity,
            ];
        });
    }
}
