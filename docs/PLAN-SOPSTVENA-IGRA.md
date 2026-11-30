# Shinobi Legacy: plan da igra postane tvoja

> **Cilj:** mehanika igre ostaje ista (borba, statistike, napredovanje, misije, klanovi, PvP, ekonomija).
> Menja se sve što je tuđi *izraz*: kod, grafika, zvuk, tekst, imena, fontovi.
> Mehanike i pravila igre se ne mogu zaštititi autorskim pravom. Konkretan kod, slike, zvuk i tekst mogu.
>
> Oznake: `[x]` urađeno, `[~]` delimično urađeno, `[ ]` nije počelo.
>
> Ovo je tehnički plan, ne pravni savet. Pre javne objave (naročito u Google Play / App Store) proveri sa pravnikom.

---

## 1. Šta je već tvoje ili smeš da zadržiš

| Deo | Status | Napomena |
|---|---|---|
| Server (`ns-server/Database/Laragon/ninjasage`: Laravel, AMF servisi, chat-server, pvp-server) | ✅ MIT licenca (autor "Aki") | Smeš da ga koristiš i menjaš. **Obavezno** zadrži `ns-server/LICENSE` u distribuciji. Podaci *unutar* njega (seeders, game_data) nisu pokriveni, vidi stavku F. |
| Launcheri, setup skripte, HTTPS proxy, patch-evi, dokumentacija | ✅ MIT (`LICENSE` u root-u) | Zadrži copyright notice. |
| Laravel, MariaDB, PHP, Node.js, Ruffle, FFDec | ✅ open source | Svaka biblioteka zadržava svoju licencu. |
| Ime **Shinobi Legacy**, logo `branding/logo.png`, Night & Gold tema, nova `/play` strana | ✅ tvoje | Pre objave proveri da ime nije registrovan žig (EUIPO / WIPO pretraga). |
| Mehanika (pravila, formule, sistemi) | ✅ smeš da zadržiš | Prenosi se kroz **specifikaciju**, ne kopiranjem koda (vidi 5.2). |

---

## 2. Šta mora da se promeni: spisak po stavkama

Brojke su iz trenutnog projekta (`public/` i `public/game_data`).

### A. Kod klijenta: mora se napisati iznova
- [ ] **A1.** `public/client/NinjaSage.swf` (14 MB, ~800 ActionScript klasa: `LoginManager`, borba, paneli, `id.ninjasage.*`) je originalni kod igre. Ne može da ostane u objavljenoj verziji.
- [ ] **A2.** 72 panel SWF-a u `public/swfpanels/` (npr. `Headquarter.swf`, `MissionRoom.swf`, `HuntingHouse.swf`, `EudemonGarden.swf`, `ChuninExam.swf`, `DragonGacha.swf`...). Svaki sadrži i kod i grafiku.
- [ ] **A3.** 136 SWF-ova misija u `public/mission/` (`mission_01.swf` ...). Sadrže kod, mape i scenarije.
- [ ] **A4.** Novi klijent se piše u **Godotu** (sekcija 5). Tako dobijaš i pravu mobilnu verziju, bez Flasha i Ruffle-a.

### B. Grafika: sve se crta iznova
| # | Šta | Gde | Količina |
|---|---|---|---|
| B1 | Kompleti odeće (set) | `public/items/set_*` | 1.898 |
| B2 | Oružja | `public/items/wpn_*` | 1.187 |
| B3 | Frizure | `public/items/hair_*` | 1.140 |
| B4 | Predmeti na leđima | `public/items/back_*` | 708 |
| B5 | Aksesoari | `public/items/accessory_*` | 160 |
| B6 | Lica | `public/items/face_*` | 4 |
| B7 | Neprijatelji (sa animacijama) | `public/enemy/`, `Custom Client/.../enemy` | 371 |
| B8 | Ljubimci | `public/pets/` | 145 |
| B9 | NPC likovi | `public/npcs/` | 17–18 |
| B10 | Animacije veština (jutsu efekti) | `Custom Client/NS Custom Client V1/skills` | 1.162 veštine (dosta deli iste SWF-ove) |
| B11 | Ikone materijala | `public/materials/` | 396 |
| B12 | Ikone potrošnih predmeta | `public/consumables/` | 58 |
| B13 | Mape i pozadine misija | unutar `public/mission/*.swf` | 89 misija |
| B14 | UI: prozori, dugmad, okviri, HUD, selo (village) | unutar klijenta i panela | sve |
| B15 | Efekti oružja, aksesoara, leđa, arene | `game_data/*-effect.json` + SWF-ovi | sve |
| B16 | Osnovni model ninje (telo, animacije hoda, napada, pogotka) | klijent | 1 rig, ~15 animacija (`animation.json`) |
| B17 | Ikonica aplikacije, splash, store screenshot-ovi | novo | ✅ logo već postoji |

> **Savet za obim:** ne crtaj svih ~5.000 predmeta za prvu verziju. Napravi MVP (npr. 30 setova, 30 oružja, 30 frizura, 40 neprijatelja, 15 ljubimaca), a ostale ID-jeve sakrij dok se ne nacrtaju. Mehanika ostaje ista, samo je katalog manji.

### C. Zvuk i muzika
- [~] **C1.** `public/sounds/` (4 fajla) i zvukovi ugrađeni u SWF-ove (BGM sela, borbe, misija; SFX udaraca, veština, UI klikova): sve se menja. *(2026-11-30: muzika sela, borbe i zimskog eventa i klik su sopstveni, `branding/audio/`. Ostaju zvuci ugrađeni u SWF-ove veština i misija.)*
- [x] **C2.** Izvori: sopstvena kompozicija ili licence koje dozvoljavaju komercijalnu upotrebu (CC0, kupljene licence). Vodi spisak licenci (`docs/CREDITS.md`). *(Sopstvena sintetizovana muzika, upisano u `CREDITS.md`.)*

### D. Tekstovi, imena i priča
- [ ] **D1.** Imena i opisi **1.162 veštine** (`game_data/skills.json`).
- [ ] **D2.** **870 talenata** (`talents.json`) i **202 senjutsu** veštine (`senjutsu.json`): novo ime sistema, nova imena i opisi.
- [ ] **D3.** **5.573 zapisa** u `library.json` (predmeti, oprema, materijali): sva imena i opisi.
- [ ] **D4.** Imena i opisi **371 neprijatelja**, **145 ljubimaca**, **18 NPC-ova**.
- [ ] **D5.** **89 misija** (`mission.json`): naslovi, opisi, dijalozi, priča.
- [x] **D6.** Imena sistema i događaja koji potiču iz originala ili iz Naruto univerzuma: "Chunin/Jounin/Special Jounin Exam", "Senjutsu", "Eudemon Garden", "Hunting House", "Tailed Beast", "Phantom Kyunoki", "Hanyaoni", "Ninja Tutor"... Smisli sopstvene nazive (npr. "Rank Trial I/II/III"), a mehanika ispita ostaje ista. *(Rangovi i sistemi preimenovani: `branding/names/ui_terms.json`, npr. Adept, Veteran, Spirit Art, Hunting Lodge, Mythbeast, Mentor.)*
- [ ] **D7.** Tutorijal, sistemske poruke, greške, tekst prodavnice, nazivi rangova i klasa.
- [ ] **D8.** Sela, frakcije, elementi. Elementi (vatra, voda, vetar, zemlja, munja) su generički i smeju da ostanu, ali ikone i nazivi sela moraju biti tvoji.
- [ ] **D9.** Lista događaja u `LoginService.php` (`'thanksgiving2025'`, `'dragon_hunt_2024'`...) i event servisi u `app/Services/Amf/*Event*Service.php`: preimenuj događaje i tekstove u njima.

### E. Podaci i balans (mehanika ostaje)
- [ ] **E1.** Zadrži **strukturu** podataka i **formule** (šteta, kritični udar, izbegavanje, chakra/energija, cooldown, efekti stanja, XP kriva, drop šanse, gacha verovatnoće, crafting recepti).
- [ ] **E2.** Konkretne brojke kopirane 1:1 iz celog originalnog kataloga nose rizik (zaštita baza podataka u EU i Srbiji). Preporuka: zadrži formule i opsege, a vrednosti po stavci generiši iz tvojih tabela. Na primer: "veština tier 3 = 120–140% osnovne štete" umesto preuzimanja svake vrednosti iz `skills.json`. Osećaj igre ostaje isti.
- [ ] **E3.** ID-jeve (`skill_59`, `wpn_1234`...) možeš zadržati interno. Igrač ih ne vidi.

### F. Server: čišćenje i preimenovanje
- [ ] **F1.** Seeders (`database/seeders/GameDataSeeder.php`, `TalentSeeder.php`, `SpecialDealsSeeder.php`, `EudemonGardenSeeder.php`, `GameEventSeeder.php`, `XPSeeder.php`) popunjavaju bazu originalnim podacima. Treba ih prepisati na nove podatke iz stavki D i E.
- [~] **F2.** Ukloni ostatke originalnog brenda: folder i namespace `ninjasage`, ime baze `ninjasage`, domeni `ninjasage.id`, `ns-assets.ninjasage.id`, `crew.ninjasage.id` (u `routes/web.php`, launcherima, proxy-ju), admin email `admin@ninjasage.test` (u `User::canAccessPanel`). *(2026-11-30: domeni `ninjasage.id` uklonjeni iz klijenta (`branding/swf/domain_patch.py`), klijent se zove `ShinobiLegacy.swf`, admin email uklonjen, baneri eventa na `shinobi.legacy`. Ostaju ime baze i folder `ninjasage`.)*
- [ ] **F3.** `BlacksmithRecipes.php`, `MaterialMarketRecipes.php`: recepti ostaju kao mehanika, imena materijala se menjaju (stavka D3).
- [ ] **F4.** Dodaj **JSON API** za novi klijent (sekcija 5.4). AMF ostaje samo dok stari klijent radi.
- [ ] **F5.** Zadrži `ns-server/LICENSE` (MIT, Aki) i pomeni ga u `CREDITS.md`.

### G. Fontovi
- [x] **G1.** Ukloni Microsoft fontove iz `public/fonts/` i `runtime/assets/fonts/` (Arial, Arial Unicode, Verdana, Franklin Gothic). Ne smeju se redistribuirati. *(Microsoft fontovi premešteni u `branding/backup/fonts-microsoft/`. U SWF klijentu još postoje ugrađeni oblici slova, nestaju tek sa novim klijentom.)*
- [x] **G2.** Zameni ih fontovima sa OFL licencom (npr. Noto Sans, Inter, Cinzel ili Marcellus za naslove u Night & Gold stilu). Noto Sans je već OFL. *(Noto Sans, OFL.)*

### H. Ostalo za objavu
- [x] **H1.** `NOTICE.md` (sada na španskom, opisuje preservaciju tuđe igre) zameni sopstvenim `NOTICE.md` + `CREDITS.md`. *(`NOTICE.md` preveden, `CREDITS.md` napravljen.)*
- [ ] **H2.** Iz distribucije izbaci: `ninja-saga-code-dumps-master`, `data_library_en-master`, `extracted-assets`, `ninja-saga-js`, `runtime/ShinobiLegacy.swf`, `patches/`, `tools/patch_air_stubs.py`. Mogu ostati lokalno kao referenca, ali ne idu u objavljenu igru.
- [ ] **H3.** Politika privatnosti i uslovi korišćenja (obavezni za prodavnice; igra čuva email i lozinku).
- [ ] **H4.** Provera žiga za "Shinobi Legacy" i domen za server (pravi domen + pravi TLS sertifikat umesto `shinobi.legacy` + self-signed).

---

## 3. Šta se NE menja (mehanika koju čuvamo)

Ovo se prenosi u Godot kroz specifikaciju (sekcija 5.2) i mora da radi isto kao sada:

- Potezni sistem borbe: redosled poteza, agility/brzina, energija ili chakra, cooldown-ovi.
- Formule štete, odbrane, kritičnog udara, izbegavanja i elementalnih prednosti.
- Efekti stanja (stun, burn, poison, bleed, buff/debuff...) i njihovo trajanje.
- Veštine: tipovi, ciljanje, cena, cooldown, nivoi.
- Talenti i "senjutsu" sistem (pod novim imenom): drvo, cena, efekti.
- Napredovanje: XP kriva, nivoi, rangovi i ispiti za rang, kao gate-ovi.
- Oprema: slotovi (set, oružje, kosa, leđa, aksesoar), statistike, efekti opreme.
- Ljubimci: borba, nivoi, kombinovanje.
- Misije: tipovi, nagrade, energija ili stamina.
- Ekonomija: zlato, tokeni, materijali, crafting, prodavnice, gacha verovatnoće, dnevne nagrade i ruletovi.
- Društveno: prijatelji, pošta, klanovi i crew (sezone, zgrade, napadi), leaderboard.
- PvP (`pvp-server`) i chat (`chat-server`).

---

## 4. Redosled rada (preporuka)

1. **Specifikacija mehanike** (5.2). Bez nje se ne prelazi u Godot.
2. **Novi podaci i imena** (D, E) u tabelama (CSV/Sheets), uz mapu `stari_id -> novo ime`.
3. **JSON API na serveru** (F4) uz postojeće servise.
4. **Godot klijent sa privremenom grafikom** (5.5): borba, selo, inventar, misije.
5. **Sopstvena grafika i zvuk** (B, C), postepeno, po MVP katalogu.
6. **Čišćenje servera** (F1–F3), fontovi (G), pravne stvari (H).
7. **Mobilni export** (Android, pa iOS) i beta test.

---

## 5. Prelazak u Godot uz Godot MCP

### 5.1 Šta Godot MCP radi, a šta ne
- **Radi:** Claude Code dobija alate da upravlja Godot projektom: kreira scene (`.tscn`), dodaje čvorove, piše GDScript, pokreće projekat i čita debug izlaz. Tako pravi ekrane, sisteme i testove umesto da ti radiš ručno u editoru.
- **Ne radi:** ne pretvara SWF u Godot. Godot ne učitava Flash. Mehanika se prenosi kroz specifikaciju i podatke, a grafika se ionako crta iznova (stavka B).

**Izbor MCP servera** (zajednica, nijedan nije zvaničan od Godota; pre izbora proveri aktivnost na GitHubu):
- [Coding-Solo/godot-mcp](https://github.com/Coding-Solo/godot-mcp): najjednostavniji. Ima alate za scene i čvorove (`create_scene`, `add_node`), pokretanje i zaustavljanje projekta i debug izlaz.
  ```powershell
  claude mcp add godot -- npx @coding-solo/godot-mcp
  ```
- [Claude-GoDot-MCP](https://github.com/DaRealDaHoodie/Claude-GoDot-MCP): mnogo više alata, ali traži instalaciju Godot plugina.
- Alternative: [hybridindie/godot-mcp](https://github.com/hybridindie/godot-mcp), [Godot MCP Pilot](https://pushks18.github.io/Godot-MCP-Pilot/).

Tačna imena alata se razlikuju od servera do servera, pa pogledaj README izabranog.

**Priprema:**
1. Instaliraj **Godot 4.x** (stabilna verzija) i za Coding-Solo server podesi putanju do `godot.exe` (env `GODOT_PATH`).
2. Napravi novi folder, npr. `shinobi-legacy-godot/`, pored ovog projekta, i u njemu prazan Godot projekat.
3. Dodaj MCP komandom iznad i pokreni `claude` iz tog foldera.
4. Za mobilni: instaliraj Android export template-e (Godot > Editor > Manage Export Templates) i Android SDK.

### 5.2 Faza 0: specifikacija mehanike ("clean room")
Prepisivanje ActionScript koda red po red u GDScript je i dalje **izvedeno delo** tuđeg koda. Zato:
1. Claude čita dekompajlirani klijent (FFDec export u scratchpad ili `extracted-assets`) i serverske servise (`BattleSystemService`, `CharacterService`, `PetService`...).
2. Iz njih piše **opis pravila svojim rečima i formulama** u `docs/spec/`:
   `combat.md`, `status-effects.md`, `stats-and-leveling.md`, `skills.md`, `talents.md`, `pets.md`, `missions.md`, `economy.md`, `gacha.md`, `clan-crew.md`, `pvp.md`.
3. Godot kod se piše **samo iz specifikacije**, ne iz ActionScript-a. Najbolje u posebnoj sesiji koja ne gleda originalni kod.

Primer zadatka za Claude:
> "Pročitaj borbeni deo dekompajliranog klijenta i `BattleSystemService.php`. Napiši `docs/spec/combat.md`: redosled poteza, formulu štete, krit, izbegavanje, elemente, cooldown, energiju. Bez citiranja koda, samo pravila, formule i 3 numerička primera za test."

### 5.3 Faza 1: podaci
1. Python skripta (`tools/export_data.py`) čita `game_data/*.json` i tvoje tabele sa novim imenima (stavke D, E) i pravi:
   - `res://data/skills.json`, `talents.json`, `items.json`, `enemies.json`, `pets.json`, `missions.json`, sa **novim** imenima i opisima;
   - ili Godot `Resource` fajlove (`.tres`), ako želiš uređivanje u editoru.
2. U Godotu: autoload `GameData.gd` učitava ove fajlove pri startu.
3. Kriterijum: nijedno originalno ime ili opis ne postoji u izvezenim fajlovima. Skripta to proverava i prijavljuje.

### 5.4 Faza 2: server API za Godot
Godot nema ugrađen AMF. Najčistije rešenje je dodati JSON rute u Laravel koje pozivaju **iste servise**:
- `POST /api/v2/auth/login` → token (umesto AMF `SystemLogin.loginUser` i AES lozinke)
- `GET /api/v2/characters`, `POST /api/v2/characters`
- `POST /api/v2/battle/start`, `POST /api/v2/battle/finish`
- `GET /api/v2/inventory`, `POST /api/v2/shop/buy`, `/missions/*`, `/pets/*`, `/clan/*`, `/crew/*` (clan i crew API je već JSON)

U Godotu `Api.gd` (autoload) koristi `HTTPRequest`. Za chat i PvP: `WebSocketPeer` prema postojećim `chat-server` i `pvp-server`.

### 5.5 Faza 3: scene preko MCP-a (privremena grafika)
Redosled ekrana; svaki ekran = jedan zadatak za Claude sa MCP-om:
1. `Login.tscn` (isti tok kao nova `/play` strana)
2. `CharacterSelect.tscn` / `CharacterCreate.tscn`
3. `Village.tscn` (hub sa zgradama koje otvaraju panele)
4. `Battle.tscn` + `BattleSystem.gd` (iz `docs/spec/combat.md`)
5. `MissionSelect.tscn`, `Inventory.tscn`, `Shop.tscn`, `Pets.tscn`, `Talents.tscn`
6. Paneli događaja i ostali sistemi iz liste u sekciji 3

Primer zadatka:
> "Koristi Godot MCP. Napravi `res://scenes/battle/Battle.tscn` sa root `Control`, dve `HBoxContainer` ekipe po 3 slota i trakom veština dole. Napiši `BattleSystem.gd` tačno po `docs/spec/combat.md`. Pokreni scenu i proveri debug izlaz da nema grešaka."

### 5.6 Faza 4: provera da je mehanika ista
- **Golden testovi:** za iste ulaze (statistike, veština, nasumični seed) uporedi rezultat starog sistema (Laravel servis ili zabeležena borba iz Ruffle verzije) i novog `BattleSystem.gd`.
- Testovi u Godotu: [GUT](https://github.com/bitwes/Gut) ili [gdUnit4](https://github.com/MikeSchulze/gdUnit4); pokreće ih Claude preko MCP-a ili komandne linije.
- Primeri iz `docs/spec/*.md` (stavka 5.2) postaju test slučajevi.

### 5.7 Faza 5: grafika
- Lokalno, samo kao **referenca za dimenzije i animacije**, FFDec može izvesti sprite-ove u PNG ili SVG. Oni se **nikad ne objavljuju**: drži ih u folderu van projekta i dodaj ga u `.gitignore`.
- Za svaki ID (`set_123`, `wpn_456`, `ene_12`...) vodi tabelu `assets.csv` sa kolonama ID, status, autor, licenca, putanja. Igra učitava `res://art/<tip>/<id>.png`, a za ID bez slike prikazuje placeholder.
- Rig ninje: `Skeleton2D` ili cutout animacija u Godotu (`AnimationPlayer`). Delovi opreme su zamenljivi sprite-ovi na kostima, isto kao sistem slojeva u originalu.

### 5.8 Faza 6: mobilni
- UI za dodir (veća dugmad, bez hover-a), landscape, skaliranje `canvas_items` sa `expand` aspect-om.
- Export: Android (APK/AAB), zatim iOS (traži Mac i Xcode).
- Server na pravom domenu sa pravim TLS sertifikatom.

---

## 6. Rizici i saveti
- **Obim** je najveći rizik: ~5.000 predmeta i ~370 neprijatelja je posao za tim. Kreni od MVP kataloga, a mehaniku zadrži celu.
- **Ne mešaj** originalne fajlove u novi Godot projekat. Drži ih odvojeno, da ne bi slučajno završili u build-u.
- **Kopiranje koda**: koristi pristup "spec, pa implementacija" (5.2), ne prevođenje AS3 u GDScript.
- **Pre objave:** pravnik (autorska prava, baze podataka, žig), politika privatnosti, licence za sav zvuk, fontove i grafiku.
