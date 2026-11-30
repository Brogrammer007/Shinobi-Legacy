# Napomene i zasluge

**Shinobi Legacy** je lokalni, **nekomercijalni** projekat izgrađen na klijentu i podacima
igre Ninja Saga. Nije povezan sa originalnim autorima ni nosiocima prava igre, niti ga
oni sponzorišu ili odobravaju.

Spisak komponenti trećih strana i njihovih licenci nalazi se u `CREDITS.md`.

## Intelektualna svojina

- **Ninja Saga** i svi njeni elementi (Flash klijent, SWF-ovi, grafika, zvukovi, tekstovi,
  podaci igre, imena i logotipi) pripadaju svojim originalnim autorima i nosiocima prava.
- Klijent i podaci su uključeni isključivo da bi igra mogla da se pokrene lokalno, radi
  preservacije i proučavanja. Delimično su preimenovani i redizajnirani za Shinobi Legacy
  (vidi `branding/`), ali originalni asseti su i dalje prisutni.
- Na te materijale se ne daje nikakva licenca. Ne redistribuiraj ih kao svoje i ne koristi
  ih komercijalno.
- Ako si nosilac prava i želiš da se neki sadržaj ukloni, otvori issue u repozitorijumu i
  zahtev će biti obrađen što pre.

## Privatni server i originalni dump

- [`pseudownload/Ninja-Saga-Private-Server`](https://github.com/pseudownload/Ninja-Saga-Private-Server):
  framework privatnog servera, prilagođeni klijent i osnovni podaci.
- [`online-9/ninja-saga-code-dumps`](https://github.com/online-9/ninja-saga-code-dumps):
  originalni dump SWF-ova i panela. Nije uključen u ovaj repozitorijum; čuva se
  lokalno u `repo/` i može se preuzeti iz originalnog projekta.

## Alati i biblioteke

| Komponenta | Namena | Licenca / link |
|---|---|---|
| [Ruffle](https://ruffle.rs/) | Flash plejer u pregledaču | MIT / Apache-2.0 |
| [JPEXS FFDec](https://www.free-decompiler.com/flash/) | Dekompajliranje/rekompajliranje SWF-ova | Vidi projekat |
| [Laravel](https://laravel.com/) | Server i AMF gateway | MIT |
| [Filament](https://filamentphp.com/) | Admin panel (`/admin`) | MIT |
| [MariaDB](https://mariadb.org/) | Baza podataka | GPLv2 |
| [PHP](https://www.php.net/) | Interpreter servera | PHP License 3.01 |
| [Node.js](https://nodejs.org/) | HTTPS proxy i asseti | MIT |
| [Composer](https://getcomposer.org/) | PHP zavisnosti (`vendor` je uključen) | MIT |

Zavisnosti u `vendor/` zadržavaju sopstvene fajlove licenci. Njihove napomene o
autorskim pravima nisu menjane.

## Fontovi

Originalni klijent koristi sistemske fontove koje Ruffle nema. Umesto njih igra sada
isporučuje samo **Noto Sans** (The Noto Project Authors, SIL Open Font License 1.1,
`runtime/assets/fonts/NotoSans.ttf` + `NotoSans-OFL.txt`), a Ruffle njime prikazuje sve
zahteve za Arial, Verdana, Franklin Gothic i slično.

Raniji Microsoft/Monotype fontovi (među njima i dva fajla lažno nazvana `NotoSans-*.ttf`)
više nisu u isporuci; čuvaju se samo lokalno u `branding/backup/fonts-microsoft/`.
Klijent i paneli još sadrže ugrađene oblike slova tih fontova; oni nestaju kada se
klijent prepiše (vidi `docs/PLAN-SOPSTVENA-IGRA.md`, stavke A i G).

## Sopstveni kod

Launcheri, Windows instalater, HTTPS proxy, patch-evi i originalna dokumentacija ovog
paketa objavljeni su pod MIT licencom iz fajla `LICENSE`. Server u
`ns-server/` ima sopstvenu MIT licencu (`ns-server/LICENSE`, autor „Aki”).

## Žigovi

Imena Ninja Saga, Facebook, Adobe, AIR, Flash, Chrome, Edge, Windows, macOS, PHP,
MariaDB, Node.js, Laravel, Filament i Ruffle koriste se samo da bi se opisao projekat
ili njegova kompatibilnost. Ne podrazumevaju sponzorstvo ni povezanost.
