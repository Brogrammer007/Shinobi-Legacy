<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

/**
 * 1. Premium accounts are gone: every free account (0) becomes a full account
 *    (1) and new accounts default to 1. Admins (99) are untouched.
 * 2. loot_rolls keeps every boss drop and its NEED rolls, so the play page can
 *    show the roll window and the admin can see who won what.
 */
return new class extends Migration
{
    public function up(): void
    {
        DB::table('users')->where('account_type', 0)->update(['account_type' => 1]);
        DB::statement('ALTER TABLE users ALTER account_type SET DEFAULT 1');

        if (!Schema::hasTable('loot_rolls')) {
            Schema::create('loot_rolls', function (Blueprint $table) {
                $table->id();
                $table->string('source', 64);              // e.g. mission:msn_59, hunting:3
                $table->string('item_id', 64);
                $table->string('rarity', 16);
                $table->unsignedBigInteger('initiator_character_id'); // who fought the boss
                $table->unsignedBigInteger('winner_character_id')->nullable();
                $table->json('rolls');                     // [{character_id, name, roll}]
                $table->timestamps();
                $table->index(['initiator_character_id', 'id']);
                $table->index(['winner_character_id', 'id']);
            });
        }
    }

    public function down(): void
    {
        Schema::dropIfExists('loot_rolls');
        DB::statement('ALTER TABLE users ALTER account_type SET DEFAULT 0');
    }
};
