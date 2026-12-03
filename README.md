# Shinobi Legacy

![Shinobi Legacy](branding/logo.png)

> **Based on Ninja Saga.** Shinobi Legacy is a fan-made, non-commercial private server
> and remake of the Flash game **Ninja Saga**. It is not a new original game: it runs the
> original Ninja Saga Flash client and uses its assets, game data and code, on top of the
> open-source [Ninja-Saga-Private-Server](https://github.com/pseudownload/Ninja-Saga-Private-Server)
> framework. Names, art and features have been partly reworked under the Shinobi Legacy name,
> but much of the original game is still inside. Ninja Saga and all of its content belong to
> their original creators and rights holders; this project is not affiliated with or endorsed
> by them. See [`NOTICE.md`](NOTICE.md) and [`CREDITS.md`](CREDITS.md) for details.

A turn-based ninja RPG that runs entirely on your own computer: a Flash client played
through Ruffle in Chrome or Edge, backed by a local Laravel + MariaDB game server.
After installation it works offline.

## Windows

1. Keep the project in a short path without OneDrive (for example `C:\ShinobiLegacy`).
2. Double-click **`setup.bat`** once.
   - Downloads portable PHP 8.4, MariaDB 11.4 and Node.js 22 (~160 MB).
   - Creates and seeds the local database.
3. Double-click **`launch.bat`** to play. Create an account with the **Register** button.
4. Double-click **`stop.bat`** to stop the server.

Requirements: Windows 10/11 64-bit, ~1.5 GB free disk space, Google Chrome or Microsoft
Edge, internet only during setup. No administrator rights needed.

## Addresses and ports

| Service | Address / port |
|---|---|
| Game | `https://shinobi.legacy/play` (opened by `launch.bat`) |
| Admin panel | `https://shinobi.legacy/admin` |
| MariaDB | `127.0.0.1:3307` |
| Laravel/PHP | `127.0.0.1:8000` |
| HTTPS edge | `127.0.0.1:8443` |

`shinobi.legacy` is resolved only inside the Chrome window that `launch.bat` opens, so
use that window rather than a normal browser tab. All services listen on `127.0.0.1`.

## Project layout

- `branding/`: Shinobi Legacy logo, background and the branded client build.
- `ns-server/`: game client assets and the Laravel server.
- `runtime/`: launcher scripts, HTTPS proxy, portable tools and logs.

## Rebranding tools

All Shinobi Legacy content changes are reproducible from `branding/`:

| Step | Command |
|---|---|
| Rename characters, items, skills (game_data json + bin) | `python -I branding/names/rename_tool.py apply` then `check` |
| Rename names hardcoded in PHP, seeders, admin | `python -I branding/names/php_rename.py` |
| Refresh the database catalogue | `php artisan db:seed --class=GameDataSeeder` and `--class=GameEventSeeder` |
| Recompose HUD medallion icons from the AI sheets | `python -I branding/icons/make_icons.py` |
| Rebuild the client (backgrounds, Night & Gold palette, night village, HUD icons, story text) | `python -I branding/build_client.py` |

Name sources live in `branding/names/out/` (`1_naruto_flavor.json` has top priority). Backgrounds are in
`branding/backgrounds/` (`ai/` originals, `graded/` final sizes). Pristine copies of everything that was
changed are kept in `branding/backup/`.

## Logs and troubleshooting

Logs are written to `runtime\logs\`. If the game does not start, run `stop.bat`, then
`launch.bat` again. To rebuild the database from scratch, run
`powershell -ExecutionPolicy Bypass -File runtime\setup-windows.ps1 -ResetDatabase`.

## Licenses

Third-party components and their licenses are listed in `NOTICE.md` and `LICENSE`.
