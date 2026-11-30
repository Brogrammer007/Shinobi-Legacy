# Zasluge i licence

Spisak komponenti trećih strana koje Shinobi Legacy koristi i licenci pod kojima su
objavljene. Opšte napomene o intelektualnoj svojini nalaze se u `NOTICE.md`.

Spisak je napravljen na osnovu onoga što se trenutno nalazi u projektu
(`LICENSE`, `ns-server/LICENSE`, `composer.json` / `composer.lock`, `tools/ruffle-web`,
`runtime/assets/fonts` i skripte u `runtime/`).

---

## Sopstveni kod

| Deo | Licenca | Napomena |
|---|---|---|
| Launcheri (`*.bat`, `*.command`, `runtime/*.ps1`, `runtime/launch.py`), HTTPS proxy (`runtime/proxy.js`), patch-evi i dokumentacija | MIT | `LICENSE` u korenu projekta, „Copyright (c) 2026 Ninja Saga Local preservation contributors”. Licenca **ne** pokriva originalnu igru, fontove ni biblioteke trećih strana. |

## Server

| Komponenta | Licenca | Napomena |
|---|---|---|
| Privatni server (`ns-server/`: Laravel aplikacija, AMF servisi, `chat-server`, `pvp-server`, prilagođeni klijent, QoL alati) | MIT | `ns-server/LICENSE`: „Copyright (c) 2026 Aki”. Ovu napomenu i tekst licence **obavezno** zadrži u svakoj distribuciji. Izvor: [`pseudownload/Ninja-Saga-Private-Server`](https://github.com/pseudownload/Ninja-Saga-Private-Server). Licenca pokriva kod servera, ne podatke igre unutar njega (seederi, `game_data`). |
| Laravel aplikacija (`ns-server/Database/Laragon/ninjasage/LICENSE`) | MIT | U tom fajlu piše „Copyright (c) 2026 mardhiahnetwork”. Zadrži i ovu napomenu. |
| [SabreAMF](https://github.com/evert/SabreAMF) (`app/ThirdParty/SabreAMF`) | BSD | Zaglavlja fajlova: „Copyright (C) 2006-2009 Rooftop Solutions”, BSD licenca. Koristi se za AMF serijalizaciju. |

## PHP biblioteke (`vendor/`)

| Komponenta | Verzija | Licenca | Namena |
|---|---|---|---|
| [Laravel Framework](https://laravel.com/) (`laravel/framework`) | 12.47.0 | MIT | Serverski framework i AMF gateway |
| [Filament](https://filamentphp.com/) (`filament/filament`) | 4.5.2 | MIT | Admin panel na `/admin` |
| [Livewire](https://livewire.laravel.com/) (`livewire/livewire`) | 3.7.3 | MIT | Zavisnost Filamenta |
| [Laravel Tinker](https://github.com/laravel/tinker) (`laravel/tinker`) | 2.11.0 | MIT | Konzola za održavanje |
| [Composer](https://getcomposer.org/) | najnovija stabilna | MIT | Koristi se samo ako `vendor/` nedostaje; `setup.bat` ga tada preuzima u `runtime\bin\` |

Svaki paket u `vendor/` zadržava sopstveni fajl licence i napomene o autorskim pravima;
one nisu menjane. Tačne verzije svih paketa su u `composer.lock`.

## Node.js zavisnosti chat i PvP servera

`chat-server/package.json` i `pvp-server/package.json` deklarišu `socket.io` (MIT),
`mysql2` (MIT), `dotenv` (BSD-2-Clause) i, za PvP, `uuid` (MIT). Ovi paketi nisu
uključeni u projekat (`node_modules` ne postoji); preuzimaju se tek pri `npm install`.

## Runtime (preuzima `setup.bat`)

Ovi programi nisu u repozitorijumu. `setup.bat` ih preuzima sa zvaničnih sajtova u
`runtime\bin\`.

| Komponenta | Verzija | Licenca | Namena |
|---|---|---|---|
| [PHP](https://www.php.net/) | 8.4 NTS x64 | PHP License 3.01 | Interpreter servera |
| [MariaDB](https://mariadb.org/) | 11.4.8 x64 | GPLv2 | Baza podataka |
| [Node.js](https://nodejs.org/) | 22.23.4 x64 | MIT | HTTPS proxy i asseti |

MariaDB se pokreće kao poseban program i ne linkuje se sa kodom projekta. Ako ga ipak
redistribuiraš zajedno sa projektom, moraš da poštuješ GPLv2 (uključujući dostupnost
izvornog koda).

## Klijent

| Komponenta | Verzija | Licenca | Napomena |
|---|---|---|---|
| [Ruffle](https://ruffle.rs/) (`tools/ruffle-web`) | 0.7.1 | MIT ili Apache-2.0 | Flash plejer u pregledaču. Licence su u `tools/ruffle-web/LICENSE_MIT` i `tools/ruffle-web/LICENSE_APACHE`. |

## Alati za build

| Komponenta | Licenca | Napomena |
|---|---|---|
| [JPEXS Free Flash Decompiler (FFDec)](https://github.com/jindrapetrik/jpexs-decompiler) | GPL-3.0 (aplikacija), LGPL-3.0 (biblioteka) | Koristi se samo kao alat pri izgradnji: `branding/build_client.py` i drugi skripti u `branding/` pozivaju `ffdec-cli.exe` (očekuje ga u `C:\Program Files (x86)\FFDec\`), a `patches/patch_client.sh` koristi FFDec za rekompajliranje `Util.url`. FFDec nije uključen u projekat. Proveri licencu na stranici projekta. |

## Fontovi (`runtime/assets/fonts`)

Launcher kopira ove fajlove u `public/fonts/`, a `arcade/play.html` ih učitava u Ruffle.
Svi sistemski fontovi koje klijent traži (Arial, Verdana, Franklin Gothic…) prikazuju se
ovim fontom.

| Fajl | Porodica (iz fajla) | Nosilac prava (iz fajla) | Licenca |
|---|---|---|---|
| `NotoSans.ttf` | Noto Sans (varijabilni) | The Noto Project Authors (2022) | SIL Open Font License 1.1 (`NotoSans-OFL.txt`) |

Ranije isporučeni Microsoft/Monotype fontovi (Arial, Arial Unicode, Verdana, Franklin
Gothic i dva lažno nazvana `NotoSans-*.ttf`) uklonjeni su iz isporuke 29.11.2026. i
čuvaju se samo lokalno u `branding/backup/fonts-microsoft/` (ne idu u javnu verziju).

**Napomena:** sam klijent (`NinjaSage.swf`) i paneli još imaju *ugrađene* oblike slova
Microsoftovih fontova (Franklin Gothic Demi, Verdana, Arial, Segoe UI, Times New Roman,
MS PGothic). Oni nestaju kada se klijent prepiše (plan, stavka A1).

---

## Grafika, zvuk i tekst

Originalni asseti igre Ninja Saga **i dalje su prisutni** u projektu: klijent i paneli
(SWF), grafika predmeta, neprijatelja, ljubimaca i NPC-ova, animacije veština, mape
misija, zvučni efekti u animacijama, kao i imena, opisi i priča u `game_data` i seederima. Deo njih
je preimenovan ili redizajniran za Shinobi Legacy (`branding/`), ali to ne menja njihovo
poreklo.

Ovi materijali pripadaju originalnim nosiocima prava, nisu pokriveni nijednom licencom iz
ovog fajla i **moraju da se zamene sopstvenim ili propisno licenciranim sadržajem pre bilo
kakve javne objave**. Spisak šta tačno treba zameniti nalazi se u
`docs/PLAN-SOPSTVENA-IGRA.md`, sekcije B (grafika), C (zvuk i muzika) i D (tekstovi,
imena i priča).

Za svaki novi asset (slika, zvuk, muzika, font) upiši ovde autora, izvor i licencu.

### Sopstveni asseti

| Asset | Autor i izvor | Licenca |
|---|---|---|
| Muzika `sounds/bgm.mp3`, `battle.mp3`, `xmas.mp3` i klik `click.mp3` | Shinobi Online, sintetizovano od nule skriptom `branding/audio/make_music.py` (bez semplova i tuđeg zvuka); MP3 pravi ugrađeni Windows enkoder (`branding/audio/to_mp3.ps1`) | Sopstveno delo projekta |
| Hibridne veštine (imena, opisi, balans) i priča „The Ashen Veil” (6 misija) | Shinobi Online, `database/data/hybrid_skills.json`, `branding/story/build_story.py` | Sopstveno delo projekta (animacije su i dalje originalne) |

Originalni zvučni fajlovi su sačuvani u `branding/backup/sounds/`.

