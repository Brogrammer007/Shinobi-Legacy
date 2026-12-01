<?php

namespace App\Services;

use App\Models\Character;
use App\Models\CharacterItem;
use App\Models\CharacterMail;
use App\Models\CharacterRecruit;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;

/**
 * Boss loot, World of Warcraft style.
 *
 * Tables live in database/data/boss_loot.json (built by
 * branding/loot/build_loot.py). Every entry of a table is rolled on its own
 * ("chance" is percent per kill), at most "max_drops" items drop per kill.
 *
 * Who can get a drop: the player who fought the boss plus every recruited
 * friend character in the team (NPC teammates do not roll). Nobody can own two
 * of the same item, so characters who already have it are skipped; if nobody
 * is left, the item does not drop. When more than one character is eligible,
 * each rolls NEED 1-100 and the highest roll wins (ties roll again).
 * The winner gets the item straight into the inventory. A friend who wins gets
 * a mail about it. Every drop is stored in loot_rolls for the roll window on
 * the play page.
 */
class LootService
{
    private const TYPE_CATEGORY = ['wpn' => 'weapon', 'set' => 'set', 'back' => 'back', 'accessory' => 'accessory'];

    private static ?array $tables = null;

    public static function tables(): array
    {
        if (self::$tables === null) {
            $path = database_path('data/boss_loot.json');
            self::$tables = is_file($path) ? (json_decode(file_get_contents($path), true) ?: []) : [];
        }
        return self::$tables;
    }

    /** Friend character ids recruited into this character's team (char_<id>). */
    public static function recruitedFriendIds(int $charId): array
    {
        return CharacterRecruit::where('character_id', $charId)->pluck('recruit_id')
            ->map(fn ($r) => (string) $r)
            ->filter(fn ($r) => str_starts_with($r, 'char_'))
            ->map(fn ($r) => (int) substr($r, 5))
            ->filter(fn ($id) => $id > 0 && $id !== $charId)
            ->unique()->values()->all();
    }

    /**
     * Roll the loot of $source for a won fight.
     *
     * @return array{items: string[], drops: array} items = what the initiator
     *         won (for the battle result screen), drops = every roll made
     */
    public function rollFor(string $source, Character $initiator, array $friendIds = []): array
    {
        $table = self::tables()[$source] ?? null;
        if (!is_array($table) || empty($table['loot'])) {
            return ['items' => [], 'drops' => []];
        }

        $maxDrops = (int) (self::tables()['max_drops'] ?? 2);
        $entries = $table['loot'];
        shuffle($entries);

        $participants = Character::whereIn('id', array_merge([$initiator->id], $friendIds))->get()->keyBy('id');
        $order = array_merge([$initiator->id], array_values(array_filter($friendIds, fn ($id) => $participants->has($id))));

        $won = [];
        $drops = [];
        foreach ($entries as $entry) {
            if (count($drops) >= $maxDrops) {
                break;
            }
            $chance = (float) ($entry['chance'] ?? 0);
            if (mt_rand(1, 10000) > (int) round($chance * 100)) {
                continue;
            }
            $itemId = (string) $entry['item'];

            $owners = CharacterItem::whereIn('character_id', $order)->where('item_id', $itemId)
                ->where('quantity', '>', 0)->pluck('character_id')->map(fn ($v) => (int) $v)->all();
            $eligible = array_values(array_diff($order, $owners));
            if (!$eligible) {
                continue; // everyone already has it
            }

            [$winnerId, $rolls] = $this->needRoll($eligible);
            $category = self::TYPE_CATEGORY[$entry['type'] ?? ''] ?? 'item';

            DB::transaction(function () use ($winnerId, $itemId, $category) {
                $inv = CharacterItem::lockForUpdate()->firstOrNew(['character_id' => $winnerId, 'item_id' => $itemId]);
                $inv->category = $inv->category ?: $category;
                $inv->quantity = 1; // never two of the same item
                $inv->save();
            });

            $rollRows = array_map(fn ($cid, $roll) => [
                'character_id' => $cid,
                'name' => (string) ($participants[$cid]->name ?? ('#' . $cid)),
                'roll' => $roll,
            ], array_keys($rolls), $rolls);

            DB::table('loot_rolls')->insert([
                'source' => $source,
                'item_id' => $itemId,
                'rarity' => (string) ($entry['rarity'] ?? 'common'),
                'initiator_character_id' => $initiator->id,
                'winner_character_id' => $winnerId,
                'rolls' => json_encode($rollRows),
                'created_at' => now(),
                'updated_at' => now(),
            ]);

            if ($winnerId === $initiator->id) {
                $won[] = $itemId;
            } else {
                $this->mailWinner($winnerId, $initiator, $entry, $table, $rollRows);
            }

            $drops[] = ['item' => $itemId, 'winner' => $winnerId, 'rolls' => $rollRows];
            Log::info("Loot [$source] {$itemId} ({$entry['rarity']}) -> char {$winnerId}", ['rolls' => $rollRows]);
        }

        return ['items' => $won, 'drops' => $drops];
    }

    /** @return array{0:int, 1:array<int,int>} winner id and every character's (final) roll */
    private function needRoll(array $eligible): array
    {
        $rolls = [];
        foreach ($eligible as $cid) {
            $rolls[$cid] = random_int(1, 100);
        }
        $contenders = $eligible;
        while (true) {
            $best = max(array_map(fn ($c) => $rolls[$c], $contenders));
            $top = array_values(array_filter($contenders, fn ($c) => $rolls[$c] === $best));
            if (count($top) === 1) {
                return [$top[0], $rolls];
            }
            foreach ($top as $cid) { // tie: only the tied characters roll again
                $rolls[$cid] = random_int(1, 100);
            }
            $contenders = $top;
        }
    }

    private function mailWinner(int $winnerId, Character $initiator, array $entry, array $table, array $rollRows): void
    {
        $lines = array_map(fn ($r) => "{$r['name']}: {$r['roll']}", $rollRows);
        CharacterMail::create([
            'character_id' => $winnerId,
            'title' => 'Loot won: ' . ($entry['name'] ?? $entry['item']),
            'sender' => 'Loot Master',
            'body' => sprintf(
                "Your team (led by %s) defeated %s.\n%s [%s] dropped and you won the NEED roll!\n\nRolls:\n%s\n\nThe item is already in your inventory.",
                $initiator->name,
                $table['name'] ?? 'a boss',
                $entry['name'] ?? $entry['item'],
                ucfirst((string) ($entry['rarity'] ?? 'common')),
                implode("\n", $lines)
            ),
            'type' => 'system',
            'rewards' => [(string) $entry['item']], // shown as an icon; claimed = no claim button (already granted)
            'claimed' => true,
            'viewed' => false,
        ]);
    }
}
