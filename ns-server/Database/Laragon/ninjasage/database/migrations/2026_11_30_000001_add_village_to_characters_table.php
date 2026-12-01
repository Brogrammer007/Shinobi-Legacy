<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * The village a character belongs to (database/data/villages.json, 0-4).
 * NULL until the player chooses one; the value is also the character's
 * Shadow War squad, so village wars reuse the squad tables.
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('characters', function (Blueprint $table) {
            $table->unsignedTinyInteger('village')->nullable()->after('class')->index();
            $table->timestamp('village_chosen_at')->nullable()->after('village');
        });
    }

    public function down(): void
    {
        Schema::table('characters', function (Blueprint $table) {
            $table->dropIndex(['village']);
            $table->dropColumn(['village', 'village_chosen_at']);
        });
    }
};
