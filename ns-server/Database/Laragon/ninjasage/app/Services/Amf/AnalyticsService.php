<?php

namespace App\Services\Amf;

/**
 * Client telemetry. Right after the version check the client reports which
 * libraries it loaded (Analytics.libraries). There is nothing to store
 * locally, so the call is just acknowledged.
 */
class AnalyticsService
{
    public function libraries(...$args): array
    {
        return ['status' => 1, 'error' => 0];
    }
}
