<?php

namespace App\Console\Commands;

use App\Models\GameEvent;
use Illuminate\Console\Command;

/**
 * Weekly Boss Hunt (Shinobi Online): the Monster Hunter panel fights whatever
 * boss_id its event row holds, so a new boss and reward set is picked from the
 * rotation every ISO week. Run at every launch (runtime/launch-windows.ps1) and
 * by the scheduler; it only writes when the week's boss changes.
 */
class RotateWeeklyBoss extends Command
{
    protected $signature = 'events:weekly-boss {--show : Print the rotation without changing anything}';

    protected $description = 'Rotate the Weekly Boss Hunt (Monster Hunter panel) boss and rewards by ISO week';

    /** One entry per week; the bonus reward is added to the base rewards. */
    private const ROTATION = [
        ['boss' => 'ene_469', 'name' => 'War Seraph',          'bonus' => 'ss_10'],
        ['boss' => 'ene_470', 'name' => 'Hellfire Chimera',    'bonus' => 'tokens_25'],
        ['boss' => 'ene_180', 'name' => 'Horned Mask',         'bonus' => 'tp_15'],
        ['boss' => 'ene_189', 'name' => 'Vadaro',              'bonus' => 'gold_50000'],
        ['boss' => 'ene_155', 'name' => 'Soul General Zankuro', 'bonus' => 'ss_10'],
        ['boss' => 'ene_363', 'name' => 'Chantbound Monk',     'bonus' => 'tokens_25'],
        ['boss' => 'ene_361', 'name' => 'Path of Torment',     'bonus' => 'tp_15'],
        ['boss' => 'ene_185', 'name' => 'Moth-Wing Mystic',    'bonus' => 'gold_50000'],
    ];

    private const BASE_REWARDS = ['material_mh_1:3', 'gold_15000', 'xp_percent_5'];

    public function handle(): int
    {
        $week = (int) now()->isoWeek();
        $pick = self::ROTATION[$week % count(self::ROTATION)];

        if ($this->option('show')) {
            foreach (self::ROTATION as $i => $r) {
                $this->line(($i === $week % count(self::ROTATION) ? '> ' : '  ') . "{$r['name']} ({$r['boss']}) + {$r['bonus']}");
            }
            return self::SUCCESS;
        }

        $event = GameEvent::where('panel', 'MonsterHunter')->first();
        if (!$event) {
            $this->error('No Monster Hunter event row.');
            return self::FAILURE;
        }

        $data = $event->data ?? [];
        $rewards = array_merge(self::BASE_REWARDS, [$pick['bonus']]);
        if (($data['boss_id'] ?? null) === $pick['boss'] && ($data['rewards'] ?? null) === $rewards
            && $event->title === 'Weekly Boss Hunt') {
            $this->info("Weekly boss unchanged: {$pick['name']}");
            return self::SUCCESS;
        }

        $data['boss_id'] = $pick['boss'];
        $data['rewards'] = $rewards;
        $data['end'] = now()->endOfWeek()->format('M d, Y');
        $event->data = $data;
        $event->title = 'Weekly Boss Hunt';
        $event->save();

        $this->info("Weekly boss: {$pick['name']} ({$pick['boss']}), bonus {$pick['bonus']}");
        return self::SUCCESS;
    }
}
