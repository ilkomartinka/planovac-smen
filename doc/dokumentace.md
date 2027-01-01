# Plánovač směn lékařů: dokumentace

| | |
|---|---|
| Autorka | Martina Ilko |
| Třída, předmět | C4c, PV |
| Škola | SPŠE Ječná |
| Kontakt | +420 773 089 899 |
| Datum | 1. 1. 2027 |

Toto je **školní projekt**. Kód a dokumentace vznikly s pomocí AI (Claude), za výsledek odpovídá Martina Ilko.
Pravidla plánování jsou modelová a nemusí odpovídat zdravotnickým ani pracovněprávním předpisům.

## 1. Požadavky

| Č. | Požadavek | Splnění |
|---|---|---|
| F1 | Zadat lékaře, atestace, potřebu služeb a pravidla bez zásahu do kódu | záložka Zadání, ukládá se do textového souboru ve `vstupy/` |
| F2 | Režimy bez omezení, LIMIT N, TIMEOUT X | volba „Co hledat“, příkaz `rezim` |
| F3 | Po spuštění čekat na pokyn uživatele | výpočet spustí až tlačítko Start nebo příkaz `start` |
| F4 | Za běhu stav, pauza, obnovení, restart, okamžité ukončení | `stav`, `pauza`, `resume`, `restart`, `konec` jako tlačítka i příkazy |
| F5 | Skutečně paralelní výpočet s volitelným počtem procesů | samostatné procesy, příkaz `procesy` |
| F6 | Záznam činnosti použitelný i po pádu počítače | `vystupy/zaznam_*.csv` |
| F7 | Výstup srozumitelný lékařům | záložka Rozpis, příkaz `ukaz`, soubor `vystupy/rozpisy_*.csv` pro Excel |
| F8 | Vysvětlit, proč rozpis neexistuje, a navrhnout změnu | tlačítko „Proč to nejde?“, příkaz `proc` |

```mermaid
flowchart LR
    U([Plánovač služeb])
    U --- A(Vybrat zadání a režim)
    U --- B(Spustit nebo restartovat výpočet)
    U --- C(Pozastavit a obnovit)
    U --- D(Zobrazit stav a rozpis)
    U --- E(Zjistit, proč rozpis neexistuje)
    U --- F(Ukončit aplikaci)
```

## 2. Architektura

```mermaid
classDiagram
    class Aplikace {
        nastaveni
        prikazy
        spust()
    }
    class Okno {
        tlacitka
        priprav()
        obnov()
    }
    class Vypocet {
        nalezeno
        rozpisy
        sbirej()
        pauza()
        pokracuj()
        zastav()
    }
    class Zadani {
        lekari
        potreba
        kandidati
        rozvin()
        hledej()
        rozdel()
        nedostatek()
    }
    class Zaznam {
        zapis()
        uloz_rozpis()
    }
    class pracovnik {
        <<proces>>
    }
    class diagnostikuj {
        <<funkce>>
    }
    Aplikace <|-- Okno
    Aplikace --> Vypocet
    Aplikace --> Zaznam
    Aplikace --> diagnostikuj
    Vypocet --> Zadani
    Vypocet --> Zaznam
    Vypocet --> pracovnik : spouští N procesů
    pracovnik --> Zadani
    diagnostikuj --> Zadani
```

| Soubor | Odpovědnost |
|---|---|
| `src/main.py` | řízení aplikace, ovládání příkazy |
| `src/okno.py` | okno s tlačítky, dědí řízení z `main.py` |
| `src/zadani.py` | čtení zadání, pravidla, hledání |
| `src/vypocet.py` | procesy, rozdělení práce, synchronizace, sběr výsledků |
| `src/diagnoza.py` | vysvětlení neřešitelného zadání |
| `src/zaznam.py` | záznam činnosti a uložení rozpisů |

Použité vzory:

- **Strategy:** každé pravidlo je funkce se stejným rozhraním, hledání neví, co kontroluje.
- **Command:** slovník `PRIKAZY` přiřazuje slovu v souboru funkci, slovník `prikazy` totéž pro konzoli. Nové pravidlo znamená napsat funkci a přidat ji do `PRIKAZY`.
- **Dědičnost:** třída `Okno` používá metody třídy `Aplikace` a přidává jen vzhled, řízení výpočtu je proto v kódu jen jednou.
- **Producent a konzument:** pracovníci posílají zprávy do fronty, čte je jedno sběrné vlákno.

### Hledání

Rozpis se staví po jedné službě. Metoda `rozvin` zkusí všechny týmy pro další službu a nechá jen ty, které neporušují pravidla. `hledej` takto prochází do hloubky (backtracking). Nejdřív se obsazují služby s nejmenším počtem možných týmů, aby se slepá ulička poznala brzy. Výsledek je úplný: vyřazují se jen rozpisy, které už pravidlo porušují a dalším obsazením se to nespraví.

### Rozdělení práce a synchronizace

Hlavní proces rozvine začátky rozpisů na asi 100 částí na jeden proces. Žádné dvě části nemají stejný začátek, proto se nic nepočítá dvakrát.

| Prostředek | Účel | Co by se stalo bez něj |
|---|---|---|
| `Value` a jeho zámek | číslo další volné části | dva procesy by vzaly stejnou část a rozpisy by byly dvakrát |
| `Queue` | zprávy a výsledky od pracovníků | procesy nesdílejí paměť, výsledky by se nedostaly zpět |
| `Event bezi` | pauza, procesy na něm čekají bez zatížení procesoru | nešlo by výpočet pozastavit |
| `Event stop` | žádost o ukončení výpočtu | limit, timeout a restart by musely procesy zabíjet |

Počty a uložené rozpisy mění jen sběrné vlákno, proto nepotřebují další zámek. Pracovník drží vždy jen jeden zámek a jen po dobu přečtení a zvýšení čísla, takže vlastní zámky programu nemohou způsobit uváznutí (deadlock). Vlákna by v Pythonu výpočet nezrychlila, protože GIL pouští vždy jen jedno, proto se počítá v procesech.

Okno smí měnit jen hlavní vlákno. Texty ze sběrného vlákna a z diagnózy proto jdou přes `queue.Queue` a metoda `obnov` je pětkrát za sekundu vypíše.

![Okno aplikace](okno.png)

## 3. Běh aplikace

```mermaid
stateDiagram-v2
    [*] --> Ceka
    Ceka --> Pocita : start
    Pocita --> Pozastaveno : pauza
    Pozastaveno --> Pocita : resume
    Pocita --> Pocita : restart
    Pozastaveno --> Pocita : restart
    Pocita --> Hotovo : vše prohledáno, limit, timeout, chyba
    Hotovo --> Pocita : start
    Hotovo --> [*] : konec
    Pocita --> [*] : konec
    Pozastaveno --> [*] : konec
    Ceka --> [*] : konec
```

```mermaid
sequenceDiagram
    actor U as Uživatel
    participant H as Hlavní vlákno
    participant S as Sběrné vlákno
    participant P as Pracovníci
    U->>H: start
    H->>H: rozdělí hledání na části
    H->>P: spustí procesy
    H->>S: spustí vlákno
    loop dokud zbývají části
        P->>P: pod zámkem si vezme další část
        P->>S: frontou pošle počty a rozpisy
        S->>S: uloží rozpisy a záznam
    end
    U->>H: pauza
    H->>P: bezi.clear()
    U->>H: resume
    H->>P: bezi.set()
    P->>S: skoncil
    S->>U: výsledek
```

## 4. Instalace a spuštění

Hotový program: zkopíruj celou složku `aplikace/Planovac` tam, kam lze zapisovat, a spusť `Planovac.exe`. Python není potřeba.

Vytvoření programu ve Windows: nainstaluj Python 3.8 nebo novější a spusť `bin/vytvor_exe.bat`. Skript stáhne nástroj PyInstaller.

Spuštění bez exe: `bin/spustit.bat` (okno) nebo `bin/konzole.bat` (příkazy), jinde `python3 src/okno.py` nebo `python3 src/main.py`.

Základní použití okna: vyber zadání a režim, klikni na Start, výsledek je na záložce Rozpis. Start, Restart a „Proč to nejde?“ nejdřív uloží text ze záložky Zadání. Nové zadání vznikne přepsáním názvu.

Základní použití konzole: `vstup VT2`, `rezim limit 10`, `start`, `ukaz 1`, `konec`. Příkaz `pomoc` vypíše všechny příkazy.

## 5. Konfigurace (`nastaveni.json`)

| Položka | Hodnoty | Význam |
|---|---|---|
| `vstup` | název souboru ve `vstupy/` bez `.txt` | výchozí zadání |
| `rezim` | `vse`, `limit`, `timeout` | režim hledání |
| `hodnota` | celé číslo od 1, u `vse` 0 | počet rozpisů nebo sekund |
| `procesy` | 1 až 60 | počet výpočetních procesů |
| `ulozit` | celé číslo od 0 | kolik rozpisů uložit v režimech `vse` a `timeout`; spočítají se všechny |
| `limit_diagnozy` | sekundy | nejdelší doba jednoho ověření v příkazu `proc` |

První čtyři položky lze změnit i příkazy. Do běžícího výpočtu se změna promítne příkazem `restart`. Čas pauzy se do timeoutu nepočítá.

## 6. Formát vstupu a výstupu

Pravidla zápisu zadání jsou v [README.md](../README.md). Povinné jsou řádky `lekar` a `potreba` pro každý den i noc, `obdobi` je výchozí 7 dní od pondělí. Ostatní řádky jsou nepovinné. Soubor je v kódování UTF-8.

Výstupy vznikají ve složce `vystupy/`, v kódování UTF-8, oddělovač je středník:

- `zaznam_DATUM_PID.csv`: čas, kdo, událost, podrobnosti
- `rozpisy_DATUM_PID.csv`: pro každý rozpis tabulka den, denní, noční

PID je číslo procesu, takže dvě spuštěné aplikace si soubory nepřepíšou. Na disk se záznam vynucuje nejvýš jednou za sekundu, po pádu počítače proto může chybět přibližně poslední sekunda, případně události po posledním vynuceném zápisu.

## 7. Závislosti a licence

Program používá jen standardní knihovnu Pythonu včetně Tkinteru (licence PSF) a žádné externí služby, databázi ani síť. Zdrojové kódy neobsahují převzatý kód třetích stran. `Planovac.exe` se vytváří nástrojem PyInstaller (GPL s výjimkou, která dovoluje libovolnou licenci výsledného programu). Ikona a obrázky ve složce `vzhled/` vznikly pro tento projekt pomocí AI (Claude), nejsou převzaté. Projekt je určený pro výuku.

## 8. Chybové stavy

| Hlášení | Příčina a řešení |
|---|---|
| `Řádek N: neznámé pravidlo` | překlep v prvním slově, oprav řádek |
| `Řádek N: neznámý lékař` | jméno není na řádku `lekar`, nebo je za čárkou mezera |
| `Řádek N: špatný počet údajů` | chybí nebo přebývá údaj, viz README |
| `Řádek N: dny ... nejsou v plánovaném období` | den je mimo `obdobi` |
| `Chybí řádek 'potreba'` | není určeno, kolik lékařů má služba mít |
| `No such file or directory` | zadání s tímto názvem ve `vstupy/` není |
| `CHYBA: pracovník nečekaně skončil` | proces někdo ukončil nebo spadl, použij `start` |
| `CHYBA: nelze zapisovat výstupy` | plný disk nebo chybějící oprávnění |

## 9. Testování

Spuštění: `python test/test_planovac.py`. Všech 13 testů prošlo 1. 1. 2027 v Linuxu. Pokrývají výpočet, okno se zkouší klikáním.

| Ukázka | Výsledek | Jak je ověřený |
|---|---|---|
| VO1 | 4 rozpisy | porovnání s hrubou silou, všech 16 možností |
| VT2 | 4 066 278 rozpisů | jednorázový druhý výpočet jiným postupem (po dnech), v testech zkrácená verze na 4 dny proti hrubé síle |
| VU3 | 10 různých rozpisů | test kontroluje pravidla na výsledku |
| O4V | 1 rozpis | test kontroluje pravidla na výsledku |
| R5X | neexistuje | vyplývá i z počtu: v pátek 4 místa, 2 dostupní lékaři |

Testy dále ověřují limit větší než počet řešení, timeout, pauzu, násilně ukončeného pracovníka, chyby ve vstupu a diagnózu. Rychlá kontrola počtu lidí byla navíc porovnaná s úplným hledáním na 3000 náhodných zadáních a řešitelné zadání nikdy neodmítla.

Požadavky F1 až F8 jsou splněné. Ruční zkouška ukázek VO1, VT2 a R5X v konzoli, stavu, pauzy a příkazu `proc` ve Windows na domácím PC prošla 29. 12. 2026. Okno a jeho zabalená podoba byly 1. 1. 2027 vyzkoušené v Linuxu. `Planovac.exe` spočítal 1. 1. 2027 ukázku VO1 správně i ve Windows na domácím PC. Zbývá ověření na školním PC.

## 10. Verze, známé chyby a omezení

| Verze | Změna |
|---|---|
| 0.1 | prototyp, pět ukázek |
| 0.2 | příkaz `proc`, rychlá kontrola počtu lidí, dokumentace |
| 0.3 | okno s tlačítky, vytvoření `Planovac.exe` |
| 0.4 | kulatá tlačítka a karty, vzhled se přizpůsobí zvětšení obrazovky ve Windows |

- Program nezná služby před začátkem období, první den tedy neví, kdo měl předtím noční.
- Kontrola počtu lidí zachytí nedostatek po dnech, týdnech a za celé období. Složitější kombinace, například nejvýš 2 noční a 3 denní týdně, může hledání řešit velmi dlouho.
- Týmy se připravují předem. U velkých oddělení (30 lékařů, 5 na službu) je jich přes 140 000 na službu a program bude pomalý.
- Příkaz `proc` nejde pozastavit, jen ukončit s celou aplikací.
- Když někdo násilně ukončí pracovníka přesně při zápisu do fronty, nemusí se chyba ohlásit. Pomůže `konec`.
- Služby jsou jen denní a noční po 12 hodinách.
