# Rešavanje problema

Počni od loga. Skoro svaki kvar ostavlja jasnu poruku u:

- `runtime\logs\setup.log` — instalacija.
- `runtime\logs\mariadb.err` — MariaDB.
- `runtime\logs\laravel-console.log` — Laravel/PHP.
- `runtime\logs\edge-console.log` — HTTPS proxy.
- `ns-server\Database\Laragon\ninjasage\storage\logs\laravel.log` — izuzeci (exceptions).

Na macOS-u su putanje iste, samo sa `/`.

---

## Brza tabela

| Simptom | Verovatan uzrok | Rešenje |
|---|---|---|
| `setup.bat` se odmah zatvori | Greška pre nego što se prikaže konzola | Otvori `cmd`, prevuci `setup.bat`, Enter; pogledaj `setup.log` |
| „PowerShell is not recognized” | Vrlo star Windows ili pokvaren PATH | Koristi Windows 10/11; pokreni `C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe` |
| Preuzimanje ne uspeva | Firewall, proxy, antivirus | Ručno preuzimanje (vidi niže) i postavi binarne fajlove |
| `php.exe` se ne pokreće | Nedostaje VC++ 2015–2022 | Instaliraj `vc_redist.x64.exe` |
| MariaDB se ne pokreće | Port 3307 zauzet, datadir zaključan | `netstat`, zatvori proces, pogledaj `mariadb.err` |
| Laravel 500 | `.env`, APP_KEY, dozvole, baza | Pogledaj `laravel.log`; pokreni `php artisan key:generate` |
| `ERR_CONNECTION_REFUSED` | Servisi zaustavljeni ili Chrome bez flagova | Koristi `launch.bat`; proveri portove |
| Upozorenje o sertifikatu | Self-signed sertifikat | Normalno je; koristi Chrome prozor koji otvara launcher |
| Crn ekran | Početno učitavanje Ruffle-a | Sačekaj 15–25 s; pritisni ↻ |
| Nema naloga `macninja` | Nepotpun seed ili stara baza | Pogledaj logove; ponovo pokreni `setup.bat` |
| Lik se ne pojavljuje posle pravljenja | Klijent se vraća na login | Ponovo se prijavi |
| Port 8443 zauzet | Drugi proxy/server | Promeni port ili zatvori proces |
| Admin vraća 403 | Sesija/kolačić drugog hosta | Otvori `/admin` u prozoru launchera |
| Sve je sporo | Prvo učitavanje, antivirus, disk | Sačekaj; dodaj izuzetak u antivirus; SSD |
| `Unsupported type: 0x0D` u logovima | AMF telemetrija | Ignoriši; ne utiče na igru |

---

## Windows

### `setup.bat` ne radi ništa ili se zatvara

Otvori **Command Prompt** (komandnu liniju) u folderu projekta i pokreni:

```bat
setup.bat
```

Tako ćeš videti grešku pre nego što se prozor zatvori. Možeš i direktno da pokreneš:

```bat
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File runtime\setup-windows.ps1
```

Ako je greška **onemogućeno izvršavanje skripti**, `-ExecutionPolicy Bypass` u
`.bat` fajlu to već zaobilazi. Ako tvoja firma blokira PowerShell grupnom polisom, to ne
može da se zaobiđe bez administratora; koristi drugi računar.

### SmartScreen / „Windows protected your PC”

Pojavljuje se zato što `.bat` nije potpisan:

1. **More info** (Više informacija).
2. **Run anyway** (Ipak pokreni).

Fajlove možeš i da odblokiraš unapred:

```powershell
Get-ChildItem -Recurse | Unblock-File
```

### Windows Defender / antivirus

Ako `php.exe`, `node.exe` ili `mariadbd.exe` nestanu ili se igra ne pokreće:

1. Otvori **Windows Security → Virus & threat protection → Manage settings**.
2. Dodaj izuzetak za folder projekta (ili za `runtime\bin`).
3. Vrati fajlove iz karantina.
4. Pokreni `setup.bat --ForceTools`.

Ovo nije redak lažni alarm: u pitanju su portabl binarni fajlovi bez potpisa.

### Nedostaje Visual C++

Simptom: `php.exe` se ne izvršava, greška `VCRUNTIME140.dll` ili `0xc000007b`.

Instaliraj zvanični x64 redistributable:

<https://aka.ms/vs/17/release/vc_redist.x64.exe>

Restartuj računar i ponovo pokreni `setup.bat`.

### Ručno preuzimanje alata

Ako `setup.bat` ne može da preuzme alate, treba da dobiješ:

```
runtime\bin\php\php.exe
runtime\bin\mariadb\bin\mariadbd.exe
runtime\bin\node.exe
```

Preuzmi:

- PHP: <https://windows.php.net/downloads/releases/latest/php-8.4-nts-Win32-vs17-x64-latest.zip>
- MariaDB: <https://archive.mariadb.org/mariadb-11.4.8/winx64-packages/mariadb-11.4.8-winx64.zip>
- Node: <https://nodejs.org/dist/v22.23.4/node-v22.23.4-win-x64.zip>

Raspakuj PHP direktno u `runtime\bin\php` (tu mora da bude `php.exe`).
Raspakuj MariaDB i preimenuj folder `mariadb-11.4.8-winx64` u `runtime\bin\mariadb`.
Iz Node arhive izvuci samo `node.exe` u `runtime\bin\node.exe`.

Ponovo pokreni `setup.bat`.

### MariaDB se ne pokreće

Proveri port:

```bat
netstat -ano | findstr :3307
```

Ako postoji proces, zatvori ga ili promeni port. Ako log kaže `InnoDB: Unable to lock`,
druga instanca MariaDB-a koristi `runtime\mysql`:

```bat
tasklist | findstr /I mariadbd
taskkill /IM mariadbd.exe /F
```

Ako je datadir oštećen:

1. Kopiraj `runtime\mysql` na drugo mesto (za svaki slučaj).
2. `stop.bat`.
3. `setup.bat --ResetDatabase`.

Ovo briše likove i naloge. To je poslednja opcija.

### Laravel se ne pokreće ili vraća 500

- Proveri da postoji `ns-server\Database\Laragon\ninjasage\.env`.
- Proveri da `APP_KEY=` nije prazan. Ako jeste:

```bat
cd ns-server\Database\Laragon\ninjasage
..\..\..\..\runtime\bin\php\php.exe artisan key:generate
```

- Proveri da MariaDB odgovara na 3307.
- Pogledaj `storage\logs\laravel.log`.
- Ako je greška u dozvolama, pokreni konzolu kao svoj običan korisnik (ne kao
  administrator) i proveri da folder nije samo za čitanje.

### „This site can't be reached” u Chrome-u

Ne otvaraj `https://shinobi.legacy` u običnom Chrome-u. To ime se razrešava samo sa
flagovima launchera. Zatvori tu karticu i pokreni `launch.bat`.

Ako ni launcher ne otvori Chrome:

- Proveri da su Chrome ili Edge instalirani.
- Ručno otvori URL koji prikazuje konzola, ali sa posebnim profilom:

```bat
"C:\Program Files\Google\Chrome\Application\chrome.exe" ^
  --user-data-dir="C:\ShinobiLegacy\runtime\chrome-profile" ^
  --ignore-certificate-errors ^
  --host-resolver-rules="MAP shinobi.legacy 127.0.0.1:8443,MAP ninjasage.id 127.0.0.1:8443,MAP ns-assets.ninjasage.id 127.0.0.1:8443,MAP www.ninjasage.id 127.0.0.1:8443" ^
  --app="https://shinobi.legacy/play"
```

(`^` na kraju reda je nastavak komande u `cmd`-u; u PowerShell-u koristi jedan red ili
backtick. Zameni `C:\ShinobiLegacy` stvarnom putanjom projekta.)

### Port 8443 zauzet

```bat
netstat -ano | findstr :8443
taskkill /PID <PID> /F
```

Ako je u pitanju drugi program koji ne možeš da zatvoriš, promeni `$script:EdgePort` u
`runtime\windows-common.ps1` i `EDGE_PORT`/`launch.py` na macOS-u, kao i port u
`.env` ako je potrebno. Najlakše je zatvoriti drugi program.

### Igra se učita, ali dugmad ne reaguju

Mora da se učita `/sounds/click.mp3`. U DevTools → Network proveri da vraća 200. Ako ne:

- Pogledaj `runtime\logs\edge-console.log`.
- Proveri da postoje `runtime/assets` i `public/sounds`.
- Ponovo pokreni `launch.bat` (kopira assete koji nedostaju).
- Ako koristiš običan Chrome, flagovi/mapiranje možda nedostaju.

### Ostaje crno ili na ekranu za učitavanje

- Prvi put Ruffle preuzima 9 MB SWF-a i 14 MB WASM-a; sačekaj 15–25 s.
- Pritisni **↻** ili osveži sa F5.
- Otvori DevTools (F12) → Console i pogledaj grešku.
- Proveri da `https://shinobi.legacy/client/NinjaSage.swf` vraća 200.
- Proveri da `https://shinobi.legacy/tools/ruffle-web/ruffle.js` vraća 200.

### Nema zvuka

Chrome blokira zvuk dok ne postoji interakcija. Klikni na stranu i uđi ponovo.
Launcher već prosleđuje `--autoplay-policy=no-user-gesture-required`, ali neki
pregledači to ignorišu ako je kartica u pozadini.

### Test nalog ne postoji

Proveri bazu:

```bat
runtime\bin\mariadb\bin\mariadb.exe -h127.0.0.1 -P3307 -uroot ninjasage ^
  -e "SELECT id, username FROM users;"
```

Ako se `macninja` ne pojavljuje, ponovo pokreni seeder:

```bat
cd ns-server\Database\Laragon\ninjasage
..\..\..\..\runtime\bin\php\php.exe artisan db:seed --class=DemoUserSeeder
```

Ako tabela `users` ne postoji, migracija nije završena. Pogledaj
`runtime\logs\setup.log` i ponovo pokreni `setup.bat`.

Umesto test naloga možeš uvek da napraviš sopstveni nalog dugmetom **Register** na
početnoj strani.

### Želim da počnem od nule

```bat
stop.bat
setup.bat --ResetDatabase
```

Pre toga kopiraj `runtime\mysql` ako želiš da sačuvaš napredak. `--ResetDatabase`
premešta staru bazu u `runtime\mysql.legacy-<datum>` kada otkrije prethodnu
instalaciju, ali to nije potpuna rezervna kopija ako proces pukne na pola.

### Premeštanje projekta na drugi računar

Kopiraj folder **bez** `runtime\bin`, `runtime\mysql`, `runtime\chrome-profile` i
`runtime\logs` (ili ih kopiraj samo ako znaš šta radiš). Na novom računaru pokreni
`setup.bat`; preuzeće alate i napraviti čistu bazu.

Ne kopiraj `runtime\mysql` između Windowsa i macOS-a: binarni fajlovi i putanje nisu
kompatibilni.

---

## macOS / Linux

### `launch.command` se ne otvara

```bash
chmod +x launch.command stop.command
./launch.command
```

Ako ga Gatekeeper blokira: desni klik → **Open** → **Open**.

### Ne pronalazi PHP/MariaDB/Node

```bash
brew install php mariadb node
```

Launcher dodaje `/opt/homebrew/bin` i `/usr/local/bin` u PATH. Ako koristiš drugi
menadžer paketa, izvezi PATH pre pokretanja.

### MariaDB se ne pokreće

```bash
lsof -nP -iTCP:3307 -sTCP:LISTEN
tail -50 runtime/logs/mariadb.err
```

Ako je socket zastareo:

```bash
rm -f runtime/mysql.sock runtime/mysql.pid
./launch.command
```

Ako je datadir oštećen, sa zaustavljenim servisima:

```bash
mv runtime/mysql runtime/mysql.bak
mariadb-install-db --datadir="$PWD/runtime/mysql" \
  --auth-root-authentication-method=normal --skip-test-db
# ponovo napravi bazu i pokreni migrate --seed (vidi docs/WINDOWS.md, „macOS od nule”)
```

### Laravel se ne pokreće

```bash
cd ns-server/Database/Laragon/ninjasage
php artisan key:generate
php artisan migrate --seed
tail -50 storage/logs/laravel.log
```

Proveri da `.env` ima `DB_PORT=3307` i putanje `SKILL_SWF_PATH`/`ENEMY_SWF_PATH`
apsolutne i pod navodnicima.

### Chrome se ne otvara ili ne razrešava `shinobi.legacy`

Launcher mora da otvori Chrome sa `--host-resolver-rules`. Ako Chrome otvoriš ručno, neće
raditi. Zatvori Chrome i ponovo pokreni `./launch.command`. Ako koristiš drugi
pregledač, moraćeš da dodaš mapiranje u `/etc/hosts` i prihvatiš sertifikat, ali to nije
podržano.

---

## Poznate greške koje možeš da ignorišeš

### `Unsupported type: 0x0D` u Laravelu

Klijent šalje analytics događaj (`Analytics.libraries`) sa AMF tipom koji SabreAMF ne
ume da deserijalizuje. Laravel za taj poziv vraća 500. U pitanju je telemetrija; login,
misije i borba nisu pogođeni. Vidi se u `storage/logs/laravel.log` i u Chrome konzoli.
Ne mora da se popravlja da bi se igralo.

### Ruffle upozorenje o hardverskom ubrzanju

Ruffle prikazuje modal ako Chrome koristi softversko renderovanje. `arcade/play.html` ga
sakriva CSS-om unutar shadow DOM-a. Ako se ipak pojavi, možeš da ga zatvoriš ili
ignorišeš; ne blokira igru.

### Pokvarene slike događaja

Neki baneri sa originalnog CDN-a više ne postoje. Projekat koristi lokalne
placeholder-e u `runtime/assets/tmp/`. Ako vidiš generičku sliku, to je očekivano.

---

## Kako zatražiti pomoć

Uključi:

1. Operativni sistem i verziju (Windows 10/11, macOS).
2. Koji fajl si pokrenuo (`setup.bat`, `launch.bat`, `launch.command`).
3. Ceo tekst greške iz konzole.
4. Poslednjih 50 redova iz `runtime\logs\setup.log` i
   `runtime\logs\laravel-console.log`.
5. Ako je problem vizuelni, snimak ekrana DevTools → Console.

Ne prilaži `runtime\mysql` ni `.env` u javnom issue-u: mogu da sadrže lokalne podatke.
