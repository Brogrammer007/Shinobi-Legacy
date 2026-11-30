# Arhitektura

Ovaj dokument objašnjava kako se delovi uklapaju, zašto ispred Laravela stoji Node proxy
i šta je izmenjeno da bi Adobe AIR klijent iz 2016. radio u Ruffle-u.

---

## Opšti pregled

```
┌─────────────────────────────────────────────────────────────────────┐
│ Chrome / Edge (posebni profil runtime/chrome-profile)               │
│                                                                     │
│  https://shinobi.legacy/play        → početna strana + Ruffle       │
│  https://shinobi.legacy/client/...  → patch-ovan NinjaSage.swf      │
│  https://shinobi.legacy/amf         → AMF gateway                   │
│  https://shinobi.legacy/items/...   → asseti klijenta               │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ HTTPS 8443 (self-signed sertifikat)
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ runtime/proxy.js (Node.js)                                          │
│  • završava TLS                                                     │
│  • servira statičke assete iz public/ (items, skills, game_data…)   │
│  • dodaje CORS                                                      │
│  • ostalo prosleđuje na 127.0.0.1:8000                              │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ HTTP
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ PHP server (Laravel 12, 127.0.0.1:8000)                             │
│  • /amf → AmfController → servisi igre                              │
│  • /admin → admin panel (Filament)                                  │
│  • /skills, /enemy → SWF-ovi iz klijenta                            │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ PDO
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│ MariaDB 11.4 (127.0.0.1:3307)                                       │
│  podaci u runtime/mysql, seed-ovi u database/seeders                │
└─────────────────────────────────────────────────────────────────────┘
```

Flash klijent **ne razgovara direktno sa PHP-om**. On poziva
`https://shinobi.legacy/amf`, a Chrome to ime razrešava na `127.0.0.1:8443` preko
`--host-resolver-rules`. Proxy završava TLS i prosleđuje zahtev PHP-u.

Klijent i dalje traži i neke originalne domene (`ninjasage.id`,
`ns-assets.ninjasage.id`, `www.ninjasage.id`). Launcher i njih mapira na
`127.0.0.1:8443`, pa nijedan zahtev ne izlazi na Internet.

---

## Servisi i portovi

| Servis | Komanda | Port | Bind | Log |
|---|---|---|---|---|
| MariaDB | `runtime/bin/mariadb/bin/mariadbd` (Windows) ili `mariadbd` (macOS) | 3307 | 127.0.0.1 | `runtime/logs/mariadb.err` |
| Laravel | Windows: `php -S 127.0.0.1:8000 vendor/laravel/framework/src/Illuminate/Foundation/resources/server.php`; macOS: `php artisan serve --host=127.0.0.1 --port=8000` | 8000 | 127.0.0.1 | `runtime/logs/laravel-console.log` |
| HTTPS proxy | `node runtime/proxy.js` | 8443 | 127.0.0.1 | `runtime/logs/edge-console.log` |
| Igra | Chrome/Edge | — | — | DevTools |

Svi servisi mogu da se pokrenu i ručno. Launcher ih samo čini idempotentnim:
ako port već odgovara, servis se ne pokreće ponovo.

### Zašto MariaDB na 3307

Da se ne bi sudarao sa MySQL/MariaDB serverom koji korisnik možda već ima na
standardnom portu 3306. Baza živi unutar projekta (`runtime/mysql`), pa se ne meša sa
drugim instalacijama.

### Zašto Node proxy

Ugrađeni PHP server je na Windowsu jednonitni (ne podržava
`PHP_CLI_SERVER_WORKERS`). Klijent traži mnogo asseta (predmeti, veštine, neprijatelji,
zvukovi, `gamedata.bin`, fontovi, Ruffle WASM) i to bi blokiralo AMF pozive. Proxy
servira te fajlove direktno sa diska preko `fs.createReadStream`, sa podrškom za
`Range` i ispravnim MIME tipovima, a PHP ostavlja slobodnim za `/amf` i `/admin`.

Na macOS/Linuxu launcher podešava 4 PHP workera, ali je proxy i dalje koristan
za CORS, TLS i assete.

---

## Tok pokretanja

### Windows (`launch.bat` → `runtime/launch-windows.ps1`)

1. `Assert-Ready`: proverava PHP, Node, MariaDB, `.env`, `runtime/mysql` i
   `public/game_data`.
2. `Deploy-GameFiles`:
   - kopira `runtime/NinjaSage_patched3.swf` → `public/client/NinjaSage.swf`;
   - kopira `arcade/play.html`, `arcade/bg.png` i `arcade/logo.png`;
   - kopira fontove i placeholder-e;
   - kopira `tools/ruffle-web/` → `public/tools/ruffle-web/` ako nedostaje;
   - pravi **junction-e** (`mklink /J`) za `items`, `pets`, `materials`, `npcs`,
     `enemy`, `swfpanels`, `mission`, `essentials`, `consumables`, `sounds`;
   - pravi kompatibilni junction `storage/app/private/game_data` →
     `public/game_data`.
3. `Start-LocalMariaDb`: pokreće `mariadbd.exe` sa `--datadir`, `--port=3307`,
   `--bind-address=127.0.0.1`, `--pid-file`, `--log-error`. Čeka port.
4. `Start-LocalLaravel`: pokreće ugrađeni PHP server (`php -S` sa Laravelovim
   ruterom `server.php`) u pozadini, uz preusmeren stdout/stderr. Ne koristi se
   `artisan serve`, jer on uključuje `PHP_CLI_SERVER_WORKERS`, što PHP build za Windows
   ne podržava.
5. `Start-LocalEdge`: pokreće `node proxy.js` sa `EDGE_PORT` i `UPSTREAM_PORT`.
6. `Open-GameBrowser`: pronalazi Chrome/Edge i otvara `--app` prozor sa:
   - `--user-data-dir=runtime/chrome-profile`
   - `--ignore-certificate-errors`
   - `--host-resolver-rules=MAP shinobi.legacy 127.0.0.1:8443,MAP ninjasage.id 127.0.0.1:8443,...`
   - `--autoplay-policy=no-user-gesture-required`
   - `--window-size=1440,900`

### macOS/Linux (`launch.command` → `runtime/launch.py`)

Radi isto, ali:

- traži binarne fajlove u Homebrew-u (`/opt/homebrew/bin`, `/usr/local/bin`), PATH-u i
  `runtime/bin`;
- koristi simboličke linkove umesto junction-a;
- pokreće MariaDB sa `--socket=runtime/mysql.sock`;
- Laravel pokreće preko `php artisan serve` i prosleđuje mu `PHP_CLI_SERVER_WORKERS=4`;
- za zaustavljanje koristi `taskkill` na Windowsu i `killpg` na POSIX sistemima.

---

## Struktura foldera

```
<koren projekta>/
├── setup.bat / launch.bat / stop.bat       ← Windows
├── launch.command / stop.command           ← macOS/Linux
├── arcade/
│   ├── play.html                           ← početna strana + Ruffle
│   ├── bg.png
│   └── logo.png
├── branding/                               ← Shinobi Legacy logo, pozadine, alati za rebrending
├── runtime/
│   ├── launch.py                           ← višeplatformski launcher
│   ├── launch-windows.ps1                  ← Windows launcher
│   ├── setup-windows.ps1                   ← Windows instalater
│   ├── windows-common.ps1                  ← zajedničke pomoćne funkcije
│   ├── proxy.js                            ← HTTPS edge + asseti
│   ├── NinjaSage_patched3.swf              ← patch-ovan klijent
│   ├── tls/                                ← self-signed sertifikat (generiše se pri pokretanju)
│   ├── assets/                             ← fontovi i placeholder-i
│   ├── bin/                                ← portabl PHP/MariaDB/Node (ignorisano)
│   ├── downloads/                          ← instalacioni ZIP-ovi (ignorisano)
│   ├── mysql/                              ← baza podataka (ignorisano)
│   ├── chrome-profile/                     ← Chrome profil (ignorisano)
│   └── logs/                               ← logovi (ignorisano)
├── ns-server/
│   ├── Custom Client/NS Custom Client V1/  ← originalni klijent + asseti
│   └── Database/Laragon/ninjasage/         ← Laravel + game_data + vendor
├── patches/                                ← izvor za Util.url i FFDec skripta
├── tools/
│   ├── patch_air_stubs.py                  ← ABC patch za flash.filesystem
│   ├── ruffle-web/                         ← lokalni Ruffle
│   └── dev/                                ← alati za debagovanje
└── docs/
```

`repo/` (originalni dump) nije uključen u Git. Isto važi za `tools/ffdec/`,
`runtime/bin/`, `runtime/downloads/`, `runtime/mysql/`, logove i profile.

---

## Podaci igre

### `public/game_data`

Sadrži JSON/bin fajlove koje klijent traži pri pokretanju:

- `library.json` (predmeti), `skills.json`, `pet.json`, `mission.json`, `npc.json`,
  `enemy.json`, `talents.json`, `senjutsu.json` itd.
- `gamedata.bin`, `library.bin`, `skills.bin`, `pet.bin`, `enemy.bin`.
- Efekti (`weapon-effect.json`, `skill-effect.json`, …).

`GameDataSeeder` čita direktno `public/game_data` (sa rezervnom putanjom
`storage/app/private/game_data`). Ranije se oslanjao na simbolički link u `storage`;
sada radi isto i na Windowsu, bez posebnih privilegija.

### Seederi

`DatabaseSeeder` pokreće, redom:

1. `AdminUserSeeder` → `admin@admin.test` / `admin`.
2. `DemoUserSeeder` → `macninja` / `ninja1234`, Premium nalog (`account_type = 1`)
   sa 1.000.000 tokena (idempotentno; ne dira postojeće korisnike).
   Migracija `2026_10_22_000001_upgrade_demo_account_to_premium` ažurira
   instalacije napravljene sa v1.0.0.
3. `EudemonGardenSeeder`.
4. `GameDataSeeder` → predmeti, veštine, ljubimci, misije, NPC-ovi, neprijatelji,
   talenti, senjutsu, konfiguracija.
5. `XPSeeder`, `TalentSeeder`, `GameEventSeeder`, `SpecialDealsSeeder`.

U novoj bazi se učitava **5.564 predmeta, 1.162 veštine, 371 neprijatelj i 89 misija**.

### Baza podataka

- Engine: MariaDB 11.4 (Windows) / sistemski MariaDB (macOS).
- Datadir: `runtime/mysql`.
- Baza: `ninjasage`, charset `utf8mb4`, collation `utf8mb4_unicode_ci`.
- Korisnik: `root` bez lozinke, dostupan samo na `127.0.0.1`.
- `SESSION_VALIDATE_BYPASS=true` sprečava da Flash klijent izgubi sesiju pri ponovnom
  povezivanju (klijent ne rukuje kolačićima kao običan pregledač).

`runtime/mysql` ne treba kopirati između glavnih verzija MariaDB-a niti dok MariaDB
radi. Da sačuvaš napredak, zaustavi servise i kopiraj ceo folder.

---

## Patch-evi klijenta

Originalni klijent je **Adobe AIR** aplikacija. Ruffle ne implementira `flash.filesystem`,
pa se SWF patch-uje u dva koraka.

### 1. Stubovi za `flash.filesystem` (`tools/patch_air_stubs.py`)

Prepisuje QName unose za `File`, `FileStream` i `FileMode` u ABC delu SWF-a tako da
pokazuju na ekvivalentne Flash klase iste dužine, bez pomeranja offseta. Tako klijent
može da se učita u Ruffle-u bez `Error #1014`.

### 2. `Util.url` (`patches/Util_fixed.as` + `patch_client.sh`)

`id.ninjasage.Util.url()` je koristio `File.applicationDirectory`, koji Ruffle nema.
Rekompajliran je pomoću FFDec-a tako da koristi `Character.cdn`, uz rezervnu adresu
`https://ninjasage.test/` (ta adresa je ostala u izvornom kodu patch-a iz vremena pre
rebrendinga).

Taj kvar je izazivao **mrtva dugmad**: omotač za klik je pokušavao da pusti
`sfx:click` pre nego što pozove listener; ako zvuk nije uspeo, bacao je
`Error #1009` i listener se nikad nije izvršio. Kada je `Util.url` ispravljen,
`/sounds/click.mp3` se učitava i klikovi rade.

### 3. Fontovi

Ruffle nema sistemske fontove. `arcade/play.html` deklariše `fontSources` sa fajlovima
Arial, Arial Unicode, Verdana, Franklin Gothic i `NotoSans-*.ttf`, i `defaultFonts` sa
listama porodica. Launcher kopira `runtime/assets/fonts/*.ttf` u `public/fonts/`.
Licence ovih fontova su opisane u `CREDITS.md` (svi su Microsoft/Monotype fontovi i ne
smeju se redistribuirati).

### 4. Ruffle

`tools/ruffle-web/` sadrži Ruffle 0.7.1 sa heširanim `.wasm` fajlovima. Proxy servira
`application/wasm` da bi ga Chrome ispravno instancirao. Ništa se ne učitava sa CDN-ova.

---

## Bezbednost i obim

- Sve sluša na `127.0.0.1`; nema izlaganja lokalnoj mreži ni Internetu.
- TLS sertifikat je self-signed i nalazi se u `runtime/tls/`. Chrome ga ignoriše samo u
  posebnom profilu launchera.
- Admin koristi poznate lokalne pristupne podatke (`admin@admin.test` / `admin`).
  Promeni ih ako server ostavljaš da radi duže vreme.
- Originalna igra i njeni asseti i dalje su vlasništvo nosilaca prava. Shinobi Legacy je
  lokalni projekat, a ne zvanični servis.
- `setup.bat` ne traži administratora i ne instalira servise. Sve živi u folderu projekta.

---

## Pakovanje za Git

Uključeno je:

- Kod Laravel servera, migracije, seederi, rute i `vendor/` (da Windowsu ne bi trebao
  Composer).
- Originalni klijent i potrebni asseti (`items`, `skills`, `enemy`, `pets`, …).
- `public/game_data`.
- Patch-ovan klijent, Ruffle, fontovi, patch-evi, snimci ekrana i dokumentacija.

Izuzeto je:

- `repo/` (originalni dump od 118 MB).
- `runtime/mysql`, `runtime/bin`, `runtime/downloads`, `runtime/logs`,
  `runtime/chrome-profile`, `runtime/pids`.
- `tools/ffdec`, `tools/nsps`, ZIP-ovi alata.
- `.env`, privatni ključevi, logovi, sesije, keševi i rezervne kopije.
- Duplirani folderi asseta koje launcher linkuje ili kopira u `public/`.

Veliki fajlovi (.swf, .wasm, .ttf, .png) su u `.gitattributes` označeni kao binarni;
`.bat` i `.ps1` koriste CRLF, a `.command`/`.sh` LF.
