# Uputstvo za Windows

Ovo uputstvo pokriva instalaciju, svakodnevno korišćenje i rešavanje problema na
**Windows 10/11, 64-bit**. Ideja je da prijatelj samo raspakuje folder i dvaput
klikne na `setup.bat`.

> **Provera:** pored testova na macOS-u, ceo Windows tok se pokreće na GitHub Actions
> (`windows-latest`) sa pravim binarnim fajlovima: instalacija od nule, `setup.bat`,
> `launch.bat`, HTTPS endpoint-i i brojanje zapisa u bazi. To ne zamenjuje fizički
> računar, ali hvata greške u putanjama, dozvolama i pokretanju. Ako nešto ne radi na
> tvom računaru, `runtime\logs\setup.log` pokazuje tačan korak.

---

## 1. Pre početka

| Zahtev | Detalj |
|---|---|
| Windows | 10 ili 11, 64-bit |
| Slobodan prostor | ~1,5 GB |
| Internet | Samo za `setup.bat` (preuzima ~160 MB) |
| Pregledač | Chrome ili Edge |
| Dozvole | Običan korisnik; administrator nije potreban |

**Ne instaliraj ništa globalno.** PHP, MariaDB i Node.js se preuzimaju kao portabl
binarni fajlovi unutar `runtime\bin\`. Ne prave se Windows servisi niti unosi u
`Program Files`.

### Gde staviti folder

- Preporuka: `C:\ShinobiLegacy` (kratka putanja, bez razmaka).
- Izbegavaj `C:\Program Files` (dozvole) i `OneDrive`/`Dropbox` (mogu da zaključaju ili
  sinhronizuju bazu dok je MariaDB koristi).
- Putanje sa razmacima rade, ali što kraće, to bolje. Windows ima istorijsko ograničenje
  od 260 znakova; ako je putanja predugačka, premesti projekat u `C:\ShinobiLegacy`.

---

## 2. Instalacija (prvi put)

1. Nabavi projekat (ZIP arhivu ili kopiju foldera).
2. Raspakuj ZIP. Treba da dobiješ folder sa `setup.bat`, `launch.bat`,
   `runtime\`, `ns-server\` itd. **Ne** pokreći fajlove iz unutrašnjosti ZIP-a.
3. Dvaput klikni na **`setup.bat`**.
4. Ako se pojavi **Windows SmartScreen**:
   - Klikni **More info** (Više informacija).
   - Klikni **Run anyway** (Ipak pokreni).
   - To je normalno: `.bat` fajlovi nisu digitalno potpisani. Kod je otvoren i možeš da
     ga pregledaš pre pokretanja.
5. Sačekaj. Konzola prikazuje napredak:
   - `1/5 · Portable tools` → preuzima i raspakuje PHP, MariaDB i Node.
   - `2/5 · Server and dependencies` → koristi uključeni `vendor/` (Composer nije potreban).
   - `3/5 · Game files` → kopira patch-ovan klijent i linkuje assete.
   - `4/5 · Database` → inicijalizuje MariaDB, pokreće migracije i učitava
     predmete/veštine/misije.
   - `5/5 · Verification` → proverava klijent, generiše lokalni TLS sertifikat i
     potvrđuje da je sve na mestu.
6. Na kraju `setup.bat` automatski otvara igru u Chrome-u/Edge-u.

**Procenjeno vreme:** 5–15 minuta, zavisno od veze i diska. Učitavanje podataka igre
(5.564 predmeta, 1.162 veštine, 371 neprijatelj, 89 misija) je najsporiji deo.

### Nalog

Na početnoj strani igre napravi svoj nalog dugmetom **Register**.

Instalacija pravi i **Premium** test nalog:

| Korisnik | Lozinka |
|---|---|
| `macninja` | `ninja1234` |

Nalog se pravi kao **Premium** (`account_type = 1`) i počinje sa **1.000.000
tokena**, dovoljno da isprobaš prodavnicu, ambleme i Premium funkcije bez
farmovanja. Ako dolaziš sa starije instalacije, ponovo pokreni `setup.bat`:
migracija `2026_10_22_000001_upgrade_demo_account_to_premium` ažurira nalog bez diranja
lozinke i likova.

Kada uđeš prvi put, napravi lika. Ako te klijent posle pravljenja vrati na login, uloguj
se ponovo: lik je već sačuvan.

### Admin panel

Otvori `https://shinobi.legacy/admin` u istom Chrome prozoru koji je otvorio launcher:

- Korisnik: `admin@admin.test`
- Lozinka: `admin`

---

## 3. Svakodnevno korišćenje

| Radnja | Fajl |
|---|---|
| Igraj | `launch.bat` |
| Zaustavi servise | `stop.bat` |
| Ponovo instaliraj/ažuriraj alate | `setup.bat` (bez brisanja baze) |
| Instaliraj bez otvaranja igre | `setup.bat --NoLaunch` |
| Obriši napredak i počni od nule | `setup.bat --ResetDatabase` |
| Prisilno ponovo preuzmi alate | `setup.bat --ForceTools` |

`setup.bat` je idempotentan: ako je sve već instalirano, ne preuzima ništa ponovo i
čuva bazu. `--ResetDatabase` **briše** `runtime\mysql` (pre nastavka automatski pravi
rezervnu kopiju ako otkrije prethodnu bazu).

### Šta radi `launch.bat`

1. Proverava da postoje alati i baza.
2. Po potrebi kopira patch-ovan klijent i assete u `public/`.
3. Pokreće MariaDB na `127.0.0.1:3307`.
4. Pokreće Laravel/PHP na `127.0.0.1:8000`.
5. Pokreće HTTPS proxy na `127.0.0.1:8443`.
6. Otvara Chrome/Edge sa posebnim profilom (`runtime\chrome-profile`), mapira
   `shinobi.legacy` (i originalne domene `ninjasage.id` koje klijent još traži) na
   `127.0.0.1:8443` i prihvata lokalni sertifikat.

Servisi ostaju da rade u pozadini. Možeš da zatvoriš prozor konzole; igra
nastavlja da radi. Za zaustavljanje koristi `stop.bat`.

---

## 4. Šta preuzima `setup.bat`

URL-ovi su provereni u vreme pisanja. Svi su zvanični:

| Alat | Verzija | Izvor |
|---|---|---|
| PHP | 8.4 NTS x64 | `windows.php.net` |
| MariaDB | 11.4.8 x64 | `archive.mariadb.org` |
| Node.js | 22.23.4 x64 | `nodejs.org` |

- MariaDB i Node.js se proveravaju SHA-256 sumom prema zvaničnim fajlovima.
- PHP se preuzima preko HTTPS-a sa zvaničnog sajta.
- ZIP-ovi se čuvaju u `runtime\downloads\`; možeš da ih iskoristiš ponovo pri reinstalaciji.
- Raspakovani alati se nalaze u `runtime\bin\` i izuzeti su iz Gita.

### Ako preuzimanje ne uspe

ZIP-ove možeš da preuzmeš ručno i rasporediš ovako:

```
runtime\
  bin\
    php\php.exe                 ← sadržaj PHP ZIP-a
    mariadb\bin\mariadbd.exe    ← folder mariadb-11.4.8-winx64 preimenovan u mariadb
    node.exe                    ← node.exe izvučen iz Node ZIP-a
  downloads\                    ← opciono; ovde možeš da ostaviš ZIP-ove
```

Direktni linkovi:

- PHP: <https://windows.php.net/downloads/releases/latest/php-8.4-nts-Win32-vs17-x64-latest.zip>
- MariaDB: <https://archive.mariadb.org/mariadb-11.4.8/winx64-packages/mariadb-11.4.8-winx64.zip>
- MariaDB checksum: <https://archive.mariadb.org/mariadb-11.4.8/winx64-packages/sha256sums.txt>
- Node: <https://nodejs.org/dist/v22.23.4/node-v22.23.4-win-x64.zip>
- Node checksum: <https://nodejs.org/dist/v22.23.4/SHASUMS256.txt>

Zatim ponovo pokreni `setup.bat`: prepoznaće binarne fajlove i neće ih preuzimati.

> **PHP i Visual C++:** zvanični PHP build za Windows traži
> *Microsoft Visual C++ Redistributable 2015–2022 x64*. Windows 10/11 ga obično ima, ali
> ako se `php.exe` ne pokreće, instaliraj ga sa
> <https://aka.ms/vs/17/release/vc_redist.x64.exe> i pokušaj ponovo.

---

## 5. Provere i portovi

Tri servisa slušaju samo na `127.0.0.1`:

| Servis | Port | Kako proveriti |
|---|---|---|
| MariaDB | 3307 | `netstat -ano | findstr :3307` |
| Laravel | 8000 | `netstat -ano | findstr :8000` |
| HTTPS proxy | 8443 | `netstat -ano | findstr :8443` |

Ako je port zauzet, `launch.bat` prikazuje grešku. Da ga oslobodiš:

```bat
netstat -ano | findstr :3307
taskkill /PID <PID> /F
```

Ne koristi port 3306: on je rezervisan za MySQL/MariaDB instalaciju koju korisnik
možda već ima. Projekat namerno koristi 3307.

### Provera da server odgovara

Dok `launch.bat` radi, otvori u Chrome prozoru launchera:

- `https://shinobi.legacy/play` → početna strana igre.
- `https://shinobi.legacy/amf` → odgovor gateway-a (može biti prazan; ne sme da bude
  greška u povezivanju).
- `https://shinobi.legacy/admin` → admin panel.

Ako Chrome kaže „This site can't be reached”, skoro uvek je razlog to što si URL otvorio u
običnom Chrome-u, bez flagova launchera. Zatvori tu karticu i koristi `launch.bat`.

---

## 6. Logovi i dijagnostika

| Log | Šta sadrži |
|---|---|
| `runtime\logs\setup.log` | Ceo proces instalacije; prvo mesto gde treba pogledati |
| `runtime\logs\mariadb.err` | Greške MariaDB-a (pokretanje, port, podaci) |
| `runtime\logs\laravel-console.log` | Zahtevi i greške Laravel servera |
| `runtime\logs\edge-console.log` | Pokretanje HTTPS proxy-ja |
| `ns-server\Database\Laragon\ninjasage\storage\logs\laravel.log` | Detaljni Laravel izuzeci |

Za praćenje uživo (PowerShell):

```powershell
Get-Content runtime\logs\laravel-console.log -Wait
Get-Content runtime\logs\mariadb.err -Wait
```

### Direktan pristup bazi

```bat
runtime\bin\mariadb\bin\mariadb.exe -h127.0.0.1 -P3307 -uroot ninjasage
```

Unutar MariaDB-a:

```sql
SHOW TABLES;
SELECT COUNT(*) FROM items;
SELECT username FROM users;
```

### Promena lozinke test naloga

Najjednostavnije je da napraviš drugi nalog iz igre. Ako treba da popraviš
`macninja`, možeš da koristiš Laravel:

```bat
cd ns-server\Database\Laragon\ninjasage
..\..\..\..\runtime\bin\php\php.exe artisan tinker
```

I unutar Tinker-a:

```php
$u = App\Models\User::where('username', 'macninja')->first();
$u->password = 'ninja1234'; // model sam hešira lozinku
$u->save();
```

(Relativna putanja do portabl PHP-a je nezgodna; možeš i direktno da koristiš
`C:\ShinobiLegacy\runtime\bin\php\php.exe`, uz stvarnu putanju projekta.)

---

## 7. Deinstalacija ili premeštanje projekta

### Deinstalacija

1. Pokreni `stop.bat`.
2. Obriši folder projekta.
3. Ne postoje servisi, ključevi u registry-ju ni fajlovi van foldera.

Ako želiš da sačuvaš napredak, pre brisanja kopiraj `runtime\mysql`.

### Premeštanje projekta na drugi disk

1. Zaustavi servise sa `stop.bat`.
2. Premesti ceo folder.
3. Ponovo pokreni `launch.bat`.

Ne kopiraj `runtime\bin` između različitih arhitektura niti `runtime\mysql` između
glavnih verzija MariaDB-a. Ako nešto ne radi, obriši `runtime\mysql` (uz kopiju) i pokreni
`setup.bat --ResetDatabase`.

---

## macOS i Linux

### macOS (projekat je već instaliran)

```bash
./launch.command      # igraj
./stop.command        # zaustavi
```

Ako Finder kaže da ne može da se otvori, desni klik → **Open**, ili:

```bash
chmod +x launch.command stop.command
```

### macOS od nule

```bash
brew install php mariadb node

cd "ns-server/Database/Laragon/ninjasage"
cp .env.example .env
# Izmeni .env: APP_URL=https://shinobi.legacy, DB_PORT=3307,
# SKILL_SWF_PATH i ENEMY_SWF_PATH sa apsolutnim putanjama.
php artisan key:generate

cd ../../../..
mariadb-install-db --datadir="$PWD/runtime/mysql" \
  --auth-root-authentication-method=normal --skip-test-db
mariadbd --datadir="$PWD/runtime/mysql" --port=3307 \
  --bind-address=127.0.0.1 --socket="$PWD/runtime/mysql.sock" &
mysql -h127.0.0.1 -P3307 -uroot -e \
  "CREATE DATABASE ninjasage CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

cd "ns-server/Database/Laragon/ninjasage"
php artisan migrate --seed

cd ../../../..
./launch.command
```

Na macOS-u `launch.command` koristi Homebrew (`/opt/homebrew/bin` ili `/usr/local/bin`).
Ako su PHP ili MariaDB na drugoj putanji, dodaj je u `PATH` pre pokretanja.

### Linux

`runtime/launch.py` je višeplatformski i trebalo bi da radi sa PHP 8.2+, MariaDB-om i
Node.js-om instaliranim kroz sistem. Nije temeljno testiran; koraci su isti kao na
macOS-u, uz menadžer paketa tvoje distribucije. Launcher pravi simboličke linkove u
`public/`, isto kao na macOS-u.

---

## Poznata ograničenja na Windowsu

- **Nema podrške za Windows 7/8.** Node.js 22 i PHP 8.4 traže Windows 10+.
- **Samo jedan PHP worker.** Ugrađeni PHP server na Windowsu ne može da koristi više
  workera. Zato Node proxy servira statičke assete; AMF pozivi i dalje idu kroz PHP.
  Za jednog lokalnog igrača to je dovoljno.
- **Antivirus.** Neki antivirusi skeniraju `php.exe`, `node.exe` i `mariadbd.exe` pri
  prvom pokretanju i to traje. Ako ih stave u karantin, vrati folder i dodaj izuzetak.
- **Firewall.** Ako Windows pita, dozvoli pristup privatnim mrežama. Servisi slušaju
  samo na `127.0.0.1`, pa nisu izloženi Internetu.
- **Sertifikat.** Pregledač upozorava na self-signed sertifikat. To je očekivano;
  launcher pokreće Chrome sa `--ignore-certificate-errors` da bi to izbegao.
- **SmartScreen.** `.bat` fajlovi nisu potpisani. „More info → Run anyway” je očekivano
  ponašanje.
- **Duge putanje.** Ako putanja pređe ~120 znakova, `setup.bat` upozorava (i predlaže
  `C:\NinjaSaga`). Premesti projekat u kratku putanju, npr. `C:\ShinobiLegacy`.

Za ostale simptome pogledaj
[`RESAVANJE-PROBLEMA.md`](RESAVANJE-PROBLEMA.md).
