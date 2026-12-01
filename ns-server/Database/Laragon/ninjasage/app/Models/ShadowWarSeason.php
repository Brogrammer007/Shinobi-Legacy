<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;

class ShadowWarSeason extends Model
{
    use HasFactory;

    protected $fillable = [
        'num',
        'start_at',
        'end_at',
        'active',
        'winner_squad',
        'squad_trophies',
        'settled_at',
    ];

    protected $casts = [
        'active' => 'boolean',
        'start_at' => 'datetime',
        'end_at' => 'datetime',
        'squad_trophies' => 'array',
        'settled_at' => 'datetime',
    ];
}
