# esp32_water_level_tl136 - czujnik poziomu szamba / deszczówki

Bateryjny **czujnik poziomu napełnienia szamba lub zbiornika na deszczówkę**
oparty na ESP32-C6 i **sondzie hydrostatycznej TL-136 (4-20 mA)**. Urządzenie
budzi się co 30 minut, na ok. 1,5 s zasila sondę, mierzy wysokość słupa
cieczy i wysyła poziom, procent napełnienia, objętość oraz stan baterii do
brokera MQTT (z automatycznym wykrywaniem w Home Assistant).

![Schemat poglądowy](img/system_overview.svg)

| | |
|---|---|
| MCU | ESP32-C6-WROOM-1-N8 (WiFi 2,4 GHz) |
| Sonda | TL-136, przetwornik hydrostatyczny, 2-przewodowy 4-20 mA |
| Zasilanie pętli | 24 V (MT3608), włączane tylko na czas pomiaru |
| Zasilanie | 1× ogniwo 18650, ładowanie z USB (TP4056), zabezpieczenie DW01A |
| Komunikacja | MQTT (JSON), Home Assistant discovery, portal konfiguracyjny, OTA po HTTPS |
| Obudowa | drukowana 3D, uszczelka TPU, dławnica PG9 i gniazdo USB na lewej ściance, uszy montażowe, 4 słupki M3 + 3 podpory pod płytkę |
| Firmware | ESP-IDF v5.5 |

> **Status: prototyp.** Firmware się kompiluje i powstał na bazie działającego
> firmware'u czujnika; płytka w rewizji A **nie** była jeszcze produkowana ani
> weryfikowana (otwarte punkty: [hardware/README.md](../hardware/README.md)),
> obudowa nie była jeszcze drukowana.

## Struktura repozytorium

```
firmware/        projekt ESP-IDF (C)
hardware/pcb/    projekt KiCad 10, pliki produkcyjne JLCPCB (fab/)
hardware/case/   obudowa OpenSCAD + STL (korpus, pokrywa, uszczelka)
docs/            dokumentacja i rysunki
LICENSES/        pełne teksty licencji
```

## Zasada działania

![Schemat blokowy](img/block_diagram.svg)

TL-136 mierzy ciśnienie hydrostatyczne cieczy nad membraną (względem
atmosfery) i zamienia je na prąd pętli: 4 mA = 0, 20 mA = pełny zakres
(np. 5 m słupa wody). Pętla jest zasilana z przetwornicy 24 V włączanej przez
IO7 wyłącznie na czas pomiaru. Prąd wraca przez bocznik 100 Ω 0,1 %, więc na
wejściu ADC (IO0) pojawia się 0,4-2,0 V.

![Zasada pomiaru](img/measurement.svg)

```
poziom_mm = (I - 4 mA) / 16 mA × sensor_range_mm + sensor_ofs_mm
procent   = poziom_mm / tank_full_mm × 100
litry     = procent × tank_capacity_l        (liniowo: zbiorniki o pionowych ścianach)
```

Prąd < 3,5 mA → `no_sensor` (przerwa w obwodzie), > 21 mA → `overrange`
(przekroczenie zakresu lub zwarcie).

### Cykl pracy

![Cykl pracy](img/wake_cycle.svg)

1. Pomiar baterii i pętli **przy wyłączonym radiu** (mniej zakłóceń ADC, brak
   szczytów prądu nadawania).
2. Połączenie z WiFi i MQTT, odbiór zapamiętanej (retained) konfiguracji.
3. Publikacja `level`, `battery`, `rssi`, `version`, konfiguracji i komunikatów
   Home Assistant.
4. Głęboki sen na `report_interval` sekund; pin przetwornicy jest trzymany
   w stanie wyłączonym. Przycisk BOOT budzi urządzenie wcześniej.

### Czas pracy na baterii (szacunek)

| Interwał wysyłania | 15 min | 30 min (domyślnie) | 1 h | 2 h | 4 h | 12 h |
|---|---|---|---|---|---|---|
| Jedno ogniwo 18650 3000 mAh | ~5 mies. | ~8 mies. | ~12 mies. | ~16 mies. | ~19 mies. | ~21 mies. |

![Czas pracy na baterii](img/battery_life.svg)

To wyliczenia, nie pomiary (przypadek typowy). Na jedno wybudzenie przypada
ok. 0,14 mAh (zasilanie pętli 24 V ok. 1,5 s, połączenie WiFi i MQTT ok. 4 s),
a w uśpieniu płytka pobiera ok. 90 µA. Do interwału ok. 1 h decydują
wybudzenia WiFi; powyżej - prąd uśpienia (głównie LDO AP2112K 55 µA i dzielnik
baterii 100 k/100 k) oraz samorozładowanie ogniwa. Wymiana LDO na wersję
o małym prądzie spoczynkowym i dzielnik 1 MΩ/1 MΩ obniżyłyby uśpienie do
ok. 20 µA (np. 4 h: ~30 zamiast ~19 miesięcy). Zimą pojemność ogniwa spada
o 10-30 %. Szczegóły, założenia i skrypt modelu:
[battery.md](battery.md), [battery_model.py](battery_model.py).

Brak WiFi/MQTT → sen na `retry_interval` (domyślnie 10 min). Poniżej
`bat_cutoff_mv` (i bez ładowania) pętla 24 V nie jest zasilana, wysyłany jest
tylko stan baterii.

## Wyprowadzenia

| GPIO | Funkcja |
|---|---|
| IO0 | ADC1_CH0, bocznik pętli 4-20 mA (przez 1 k / 100 nF, BAT54S) |
| IO1 | ADC1_CH1, napięcie baterii / 2 |
| IO2 + IO9 | przycisk BOOT / konfiguracja (aktywny niski); IO2 budzi z głębokiego snu |
| IO6 | TP4056 CHRG, stan niski = ładowanie |
| IO7 | włączenie zasilania pętli 24 V (aktywny wysoki, R10 ściąga w dół) |
| IO10 | dioda statusu |
| IO12 / IO13 | USB D- / D+ (programowanie i konsola) |
| J1 | wejście USB, JST-PH 6 pin: 1 VBUS, 2 D-, 3 CC1, 4 CC2, 5 D+, 6 GND |
| J2 | pętla TL-136, złącze 5,08 mm: 1 = plus pętli (24 V), 2 = minus pętli (do bocznika) |

## Kompilacja i wgrywanie

Wymagane [ESP-IDF v5.5](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32c6/get-started/).

```bash
cd firmware
idf.py set-target esp32c6
idf.py build
idf.py -p /dev/ttyACM0 flash monitor      # macOS: /dev/cu.usbmodem*
```

Programowanie przez natywne USB na J1. Jeśli układ nie wejdzie sam w tryb
programowania, przytrzymaj **BOOT** podczas podłączania USB (bez ogniwa).
Domyślne wartości (WiFi, MQTT, piny, geometria zbiornika) można ustawić
w `idf.py menuconfig`, ale zwykle konfiguruje się urządzenie w trakcie pracy.

GitHub Actions kompiluje firmware przy każdym pushu, a po wypchnięciu taga
`v*` dołącza pliki binarne do release'u.

## Pierwsze uruchomienie

1. Włóż ogniwo lub podłącz USB. Bez konfiguracji WiFi/MQTT urządzenie samo
   uruchamia punkt dostępowy. Później wejdziesz do niego, **trzymając BOOT
   przez 5 s** (dioda miga szybko podczas trzymania, potem wolno).
2. Połącz się z otwartą siecią **`WaterLevel-Setup`** i otwórz
   <http://192.168.4.1>.
3. Wpisz dane WiFi, adres brokera (`mqtt://192.168.1.10` lub
   `mqtts://host:8883`), opcjonalnie login/hasło i prefiks tematu.
4. Zapisz - urządzenie się zrestartuje. Tryb konfiguracji kończy się po
   5 minutach bez zapisu.

**Krótkie** naciśnięcie BOOT budzi urządzenie i od razu wysyła pomiar - przydatne
przy kalibracji.

## MQTT

Temat bazowy: `<prefiks>-<MAC>`, np. `water_level-A1B2C3D4E5F6`.

| Temat | Treść |
|---|---|
| `<base>/level` | `{"mm":1260,"percent":63,"ma":8.03,"raw":1045,"status":"ok","liters":6300}` |
| `<base>/battery` | `{"voltage":3.912,"mv":3912,"percent":72,"charging":false}` |
| `<base>/rssi` | `-67` |
| `<base>/version` | `0.1.0` (retained) |
| `<base>/config/<klucz>/state` | aktualna wartość (retained) |
| `<base>/config/<klucz>/set` | **nowa** wartość (wysyłaj jako retained - urządzenie zwykle śpi) |

| Klucz | Domyślnie | Znaczenie |
|---|---|---|
| `report_interval` | 1800 | odstęp między pomiarami [s] |
| `retry_interval` | 600 | sen po błędzie WiFi/MQTT [s] |
| `warmup_ms` | 1500 | czas stabilizacji pętli przed pomiarem |
| `sensor_range_mm` | 5000 | pełny zakres sondy (słup wody przy 20 mA) - z tabliczki sondy |
| `sensor_ofs_mm` | 0 | wysokość membrany nad dnem zbiornika |
| `tank_full_mm` | 2000 | poziom (od dna) odpowiadający 100 % |
| `tank_capacity_l` | 0 | pojemność przy 100 %, 0 = nie raportuj litrów |
| `battery_min_mv` / `battery_max_mv` | 3300 / 4150 | skala procentowa baterii |
| `bat_cutoff_mv` | 3200 | poniżej - bez zasilania pętli |

```bash
B=water_level-A1B2C3D4E5F6
mosquitto_pub -h broker -r -t $B/config/sensor_range_mm/set -m 3000
mosquitto_pub -h broker -r -t $B/config/tank_full_mm/set    -m 1800
```

**OTA:** wyślij adres `https://…/esp32_water_level_tl136.bin` na
`<base>/config/ota_url/set` (retained); przy najbliższym wybudzeniu urządzenie
skasuje wyzwalacz, pobierze obraz i się zrestartuje. Wynik trafia na `<base>/ota`.

**Home Assistant:** encje (poziom %, wysokość, objętość, bateria, napięcie,
prąd pętli, status sondy, sygnał WiFi) pojawiają się automatycznie.

## Montaż i kalibracja

Szczegóły: [installation.md](installation.md) (po angielsku). Najważniejsze:

- Do zbiornika trafia tylko sonda. Pudełko z elektroniką montujesz przy
  włazie: **na deklu** (kabel przez dławnicę w deklu) albo **z boku włazu**
  (kabel przez dławnicę w ściance komina włazu), zawsze poza wnętrzem
  zbiornika i dławnicą w dół. Przejście kabla musi być szczelne, żeby gazy
  i wilgoć ze zbiornika nie dostały się do pudełka (kończy się w nim kapilara
  sondy). Przy montażu na deklu zostaw zapas kabla, żeby dało się zdjąć dekiel.
  Pudełko jest nisko przy ziemi, więc sprawdź zasięg WiFi (`rssi`).
- Sonda wisi 5-10 cm nad dnem (z dala od osadu), najlepiej w perforowanej
  rurze PCV. Zmierz wysokość membrany nad dnem → `sensor_ofs_mm`.
- Przewód TL-136 ma **kapilarę odpowietrzającą** - nie zaklejaj jej i nie
  zaginaj, koniec trzymaj w suchej obudowie.
- Ścieki są nieco gęstsze od wody (1,0-1,05 kg/l), więc w szambie odczyt może
  być zawyżony o kilka procent; skoryguj `sensor_range_mm`.

## Montaż w obudowie

![Montaż - widok z góry](img/assembly_top.png)

Dławnica PG9 jest na środku lewej ścianki (od strony ESP32), a gniazdo USB
20 mm obok niej, przy module ESP32 - kabel do J1 jest krótki. Płytka leży
w obudowie obrócona o 180° względem widoku w KiCad (otwory są symetryczne
w osi X), więc J2 jest przy przeciwległej ściance: zostaw ok. 12 cm przewodu
w pudełku, poprowadź go przez płytkę, zdejmij izolację tuż przed J2, a koniec
kapilary zostaw otwarty wewnątrz. Metalowe gniazdo USB jest blisko końca
anteny - po montażu sprawdź `rssi`. Płytkę
trzymają 4 słupki z wkładkami M3 i 3 podpory pod częścią z ogniwem.

## Bezpieczeństwo

W szambie występują gazy toksyczne i wybuchowe (H₂S, metan). Nie wchodź ani
nie wychylaj się do zbiornika, pracuj z zewnątrz, przy wentylacji i nigdy
w pojedynkę. Urządzenie **nie** ma certyfikatu ATEX - elektronika i ogniwo
muszą być poza zbiornikiem.

## Licencja

Projekt jest udostępniony **wyłącznie do użytku niekomercyjnego** (nie jest to
open source w rozumieniu OSI).

| Część | Licencja |
|---|---|
| Firmware (`firmware/`) | [PolyForm Noncommercial 1.0.0](../LICENSES/PolyForm-Noncommercial-1.0.0.md) |
| Sprzęt (`hardware/`), dokumentacja i rysunki | [CC BY-NC-SA 4.0](../LICENSES/CC-BY-NC-SA-4.0.txt) |

Możesz budować, modyfikować i udostępniać projekt do celów prywatnych,
edukacyjnych, badawczych i innych niekomercyjnych. W sprawie użycia
komercyjnego (sprzedaż urządzeń, zestawów, PCB, płatne usługi) skontaktuj się
z autorem.

Copyright © 2026 Sebastian Mulewski, [Smart Prog](https://smart-prog.pl)
