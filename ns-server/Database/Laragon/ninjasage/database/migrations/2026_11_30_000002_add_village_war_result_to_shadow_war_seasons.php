<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Village War result per season (VillageWarService::settle): the winning
 * village (squad index) and when the season rewards were mailed.
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('shadow_war_seasons', function (Blueprint $table) {
            $table->unsignedTinyInteger('winner_squad')->nullable()->after('active');
            $table->json('squad_trophies')->nullable()->after('winner_squad');
            $table->timestamp('settled_at')->nullable()->after('squad_trophies');
        });
    }

    public function down(): void
    {
        Schema::table('shadow_war_seasons', function (Blueprint $table) {
            $table->dropColumn(['winner_squad', 'squad_trophies', 'settled_at']);
        });
    }
};
