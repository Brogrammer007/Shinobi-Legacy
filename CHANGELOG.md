# Changelog

Sve značajne verzije ovog paketa. Projekat koristi jednostavnu šemu
`MAJOR.MINOR.PATCH`.

> **Napomena:** unosi ispod opisuju stanje u trenutku izdanja, kada je paket bio lokalna
> preservacija igre Ninja Saga. Igra se sada zove **Shinobi Legacy**, a lokalni host je
> `shinobi.legacy` (ranije `ninjasage.test`). Dokumentacija je prevedena na srpski:
> `docs/ARQUITECTURA.md` je sada `docs/ARHITEKTURA.md`, `docs/SOLUCION_DE_PROBLEMAS.md`
> je sada `docs/RESAVANJE-PROBLEMA.md`, a `README.en.md` više ne postoji (`README.md` je
> na engleskom).

## Shinobi Online — 2026-12-01

### Promenjeno

- **Posle borbe nazad na izbor protivnika**: kad se borba završi (pobeda, poraz ili
  bekstvo), igra ponovo otvara panel iz kog je borba počela — Hunting Lodge, Mission
  Room, Mythbeast Garden, boss eventi — umesto mape sela (`branding/swf/flow_patch.py`:
  `BattleManager.SL_RETURN` + `MissionReward.closePop`).
- **Hunting Lodge se brže otvara**: ikone bosova se čitaju iz malih SWF-ova
  `enemy/hh/<id>.swf` (samo glava i slika za detalje, ukupno 146 KB) umesto celih
  borbenih SWF-ova (4,3 MB). Pravi ih `branding/hunting/make_heads.py`.
- **Originalni zvukovi svuda**: vraćena originalna muzika (`sounds/bgm|battle|click|xmas.mp3`
  iz `branding/backup/sounds`) i originalni zvučni efekti u klijentu, panelima (gacha,
  ispiti, Elemental Ars) i hibridnim skillovima (`branding/sfx/restore_sfx.py`). Build
  skripte više ne ubacuju sopstvene efekte.

### Ispravljeno

- **"Reconnecting..." posle borbe**: klijent sada svaki pokušaj šalje novom vezom i
  pokušava 40 × 5 s (ranije 6), pa rezultat borbe preživi restart servera/edge proxy-ja;
  `HuntingHouse.finishHunting` na ponovljen zahtev vraća isti rezultat bez duple nagrade.

## Shinobi Online — 2026-11-30

Radna kopija u folderu `Shinobi Online`.

### Dodato

- **Sela**: pet sela (Hidden Ember / Gale / Tide / Thunder / Crag Village, po jedno za
  svaki element). Posle prijave na stranici igre (`/play`) lik bez sela dobija prozor
  za izbor; izbor je trajan, okvir stranice dobija boju sela, a lik dobija zastavu sela
  (`back_9601`–`back_9605`). Podaci: `database/data/villages.json`; API:
  `GET /api/v2/villages`, `POST /api/v2/characters/{id}/village` (i `village` pri
  pravljenju lika preko `/api/v2/characters`, za Godot klijent).
- **Rat sela (Village War)**: Arena (bivši Shadow War) se igra selo protiv sela. Odred
  lika je njegovo selo, protivnici su iz drugih sela i sličnog nivoa, ulaz od nivoa 20.
  Sezone traju nedelju dana i otvaraju se same; na kraju se računa pobedničko selo, a
  nagrade stižu poštom (tabele nagrada u `villages.json` › `war`).
- **Uklonjeni originalni logoi** iz klijenta, 11 panela i 2 misije (veliki „NINJA
  SAGE/SAGA”, logoi na posterima i u uglovima ilustracija). Alati:
  `branding/swf/logo_bitmap.py`, `branding/swf/image_patch.py`; spisak zamena:
  `branding/backgrounds/panels/_logo_replacements.json`.

### Popravljeno

- **Oružja sa novim crtežom** (`wpn_9201`–`wpn_9306`, `wpn_9501`) su bila prevelika, a
  lik ih je držao za kraj drške. `branding/items/weapon_fit.py` sada meri sečivo i
  štitnik originala i novog crteža: sečivo dobija dužinu originala, a štitnik je tik
  iznad ruke.

### Dodato (ranije)

- **Admin › Characters › lik › Gifts**: max nivo, zlato/tokeni/TP/SS, više itema,
  veština i ljubimaca odjednom (ljubimci odmah na izabranom nivou).
- **`backup.bat` / `restore.bat`**: dump baze u `backups/db/` (čuva poslednjih 30) i
  git commit izmenjenih fajlova; restore prvo napravi sigurnosni backup.
- **`online.bat`**: igra sa prijateljima u istoj mreži ili preko Tailscale-a. Prijatelji
  koriste `tools/join/Join Shinobi Legacy.bat` (uputstvo `tools/join/PROCITAJ.txt`).
  Admin panel ostaje dostupan samo sa računara domaćina.
- **10 hibridnih veština** (po jedna za svaki par elemenata, npr. Stormcrown Tempest =
  munja + vetar) u Akademiji; kupuju se samo kad lik ima oba elementa.
  Definicije: `database/data/hybrid_skills.json`, build: `branding/hybrid/build_hybrids.py`.
- **Priča „The Ashen Veil”**: 6 misija razreda A za nivoe 62–77 (popunjava prazninu
  između misija za nivo 60 i 80). Build: `branding/story/build_story.py`.
- **Weekly Boss Hunt** (Monster Hunter panel): boss i nagrade se menjaju svake nedelje
  (`php artisan events:weekly-boss`, pokreće se pri svakom startu).
- **Admin › Game Settings › Progression**: množioci iskustva i zlata za misije
  (podrazumevano 2× i 1.5×).
- **Sopstvena muzika** za selo, borbu i zimski event i novi zvuk klika.

### Promenjeno

- Test oprema (Flame Wyrm Star X, Trial Art, Custom Weapon) ne može da se kupi sa
  običnog naloga (`database/data/admin_only.json`); daje se preko admin panela.
- Admin rang „Sannin” je sada „Sage”, dodat je rang 9 „Mentor”.
- Klijent se zove `ShinobiLegacy.swf`; adrese originalne igre (`ninjasage.id`,
  `ns-assets.ninjasage.id`...) u klijentu su zamenjene sa `shinobi.legacy`
  (`branding/swf/domain_patch.py`, deo `build_client.py`). Baneri eventa su na `shinobi.legacy`.
- Neprijatelji Kankuza, Chojuza i Genjirobo su sada Kanrei, Ryozen i Genkaku.
- Panel Weekly Boss Hunt više ne prikazuje natpis „Monster Hunter”.
- `rename_tool.py apply` posle regenerisanja podataka ponovo pravi hibridne veštine i priču.

## v1.0.1 — 2026-10-22

Verzija u kojoj je test nalog spreman za igru bez ograničenja.

### Dodato

- **Premium** test nalog: `macninja` / `ninja1234` se pravi sa
  `account_type = 1` i **1.000.000 tokena**.
- Migracija `2026_10_22_000001_upgrade_demo_account_to_premium`: ažurira nalog
  `macninja` iz instalacije v1.0.0 bez menjanja lozinke i likova.
- Windows smoke test proverava tip naloga i tokene test igrača, pored broja
  predmeta, veština, neprijatelja i korisnika.

### Promenjeno

- `README.md`, `README.en.md`, `docs/WINDOWS.md` i `docs/ARHITEKTURA.md` dokumentuju
  Premium nalog i njegove pristupne podatke.
- Poruke u `setup.bat` i `launch.bat` prikazuju „Premium nalog”.

## v1.0.0 — 2026-10-22

Prva verzija objavljena kao samostalan paket za Windows i macOS.

### Dodato

- Instalater `setup.bat` za Windows 10/11 x64:
  - portabl PHP 8.4 NTS x64;
  - portabl MariaDB 11.4.8 x64;
  - portabl Node.js 22.23.4 x64;
  - SHA-256 provera za MariaDB i Node.js;
  - inicijalizacija baze, migracije i seederi;
  - instalacija bez administratora i bez Windows servisa.
- Launcher `launch.bat` i zaustavljanje `stop.bat` za Windows.
- `runtime/launch-windows.ps1`, `runtime/setup-windows.ps1`,
  `runtime/windows-common.ps1` i `runtime/stop-windows.ps1`.
- Test nalog `macninja` / `ninja1234` preko `DemoUserSeeder`.
- Self-signed TLS sertifikat koji se automatski generiše pri prvom pokretanju;
  repozitorijum ne sadrži nijedan privatni ključ.
- Dokumentacija na španskom (sada prevedena na srpski):
  - `README.md`
  - `docs/WINDOWS.md`
  - `docs/ARHITEKTURA.md`
  - `docs/RESAVANJE-PROBLEMA.md`
  - `NOTICE.md`
- Kratko uputstvo na engleskom: `README.en.md`.
- MIT licenca za sopstveni kod.

### Promenjeno

- `runtime/proxy.js` sada direktno servira statičke assete iz `public/` (predmeti,
  zvukovi, game_data, Ruffle, fontovi…) sa ispravnim MIME tipovima, CORS-om i
  podrškom za `Range`. PHP ostaje slobodan za `/amf`.
- `runtime/launch.py` je višeplatformski: pronalazi binarne fajlove, pravi junction-e na
  Windowsu, koristi Chrome/Edge, koristi `taskkill` i ne koristi socket na Windowsu.
- `GameDataSeeder` čita `public/game_data` direktno, bez oslanjanja na link u
  `storage/`.
- `.env.example` je portabl: prazan `APP_KEY`, `DB_PORT=3307`, prazne putanje za
  veštine/neprijatelje koje popunjava instalater.
- Windows instalater koristi ispravne opcije za `mariadb-install-db.exe`
  (`--datadir`, `--port`), a ne opcije Unix verzije.
- Uklonjeni su duplirani folderi `Items/` i `Skills/` iz Laravel servera; asseti
  se nalaze u `ns-server/Custom Client/NS Custom Client V1/` i linkuju se u
  `public/`.
- PHP server na Windowsu se pokreće direktno (`php -S`) umesto preko
  `artisan serve`, jer Laravel uključuje `PHP_CLI_SERVER_WORKERS`, što zvanični
  PHP build za Windows ne podržava.

### Ispravljeno

- Mrtva dugmad u klijentu: `Util.url` koristi `Character.cdn` i `/sounds/click.mp3`
  se ispravno učitava.
- Prazni tekstovi zbog sistemskih fontova koji nedostaju u Ruffle-u.
- `Error #1014` za `flash.filesystem` preko ABC stubova.
- Razrešavanje `ninjasage.test` bez diranja `/etc/hosts` i bez traženja `sudo`.
- CORS za endpoint-e `ninjasage.id` / `ns-assets.ninjasage.id`.
- Slike događaja sa mrtvog CDN-a zamenjene lokalnim placeholder-ima.
- `game_events.image_url` u migracijama.
- Ispravljen `launch.bat` u novom procesu (nedostajao je `Ensure-Directories` van
  instalatera), a `stop.bat` više ne pada zbog MariaDB upozorenja o nalogu bez lozinke.

### Poznato / ograničeno

- Telemetrija `Analytics.libraries` vraća AMF grešku 500 (`Unsupported type: 0x0D`).
  Ne utiče na igru.
- PvP, chat i klanovi nisu temeljno testirani.
- Ruffle ne reprodukuje Flash potpuno verno; moguće su vizuelne ili zvučne razlike.
- Windows tok se automatski testira na GitHub Actions (`windows-latest`):
  instalacija od nule, pokretanje, HTTPS endpoint-i i učitani podaci. Nije testiran na
  fizičkom računaru.
- Ne uključuje originalni dump `repo/` (118 MB) ni FFDec.

## Osnova

- Privatni server: `pseudownload/Ninja-Saga-Private-Server`.
- Klijent i podaci: uključeni u `ns-server/`.
- Ruffle 0.7.1.
