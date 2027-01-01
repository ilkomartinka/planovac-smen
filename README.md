# Plánovač směn lékařů (školní projekt)

Autorství: Martina Ilko. Vytvořeno s pomocí AI (Claude). Úplná dokumentace: [doc/dokumentace.md](doc/dokumentace.md)

Vytvoření programu `Planovac.exe`: dvojklik na `bin/vytvor_exe.bat` (potřebuje Python a internet). Hotový program je ve složce `aplikace/Planovac`, Python už nepotřebuje a přenáší se vždy celá složka.

Spuštění bez exe: `bin/spustit.bat` otevře okno, `bin/konzole.bat` ovládání příkazy. Potřebuje Python 3.8 nebo novější, žádné další knihovny.
V okně vyber zadání a klikni na Start. V konzoli příkaz `pomoc` vypíše ovládání. Výchozí nastavení je v `nastaveni.json`. Testy: `python test/test_planovac.py`.

## Zápis zadání (`vstupy/NAZEV.txt`)

Každý řádek je jedno pravidlo, text za `#` je poznámka.

- KDO: jméno, jména s čárkou bez mezer (`Adam,Eva`) nebo `vsichni`
- DNY: `po,st`, čísla dnů `1-7,15`, `vse`, `vsedni`, `vikend`
- SLUŽBA: `den`, `noc`, `obe`

| Řádek | Význam |
|---|---|
| `obdobi 28 po` | plánuje se 28 dní, první je pondělí |
| `lekar Adam chirurgie,interna` | lékař a jeho atestace (nepovinné) |
| `potreba DNY SLUŽBA 2` | přesný počet lékařů; pozdější řádek přepíše dřívější |
| `atestace DNY SLUŽBA chirurgie 1` | na službě aspoň 1 lékař s atestací |
| `zakaz KDO DNY SLUŽBA` | nesmí sloužit (bez SLUŽBY platí obě) |
| `jednadenne KDO` | nejvýš jedna služba denně |
| `nenasleduje KDO noc den` | po noční nesmí mít další den denní |
| `nespolu Eva,Filip DNY` | nesmějí být spolu na službě (bez DNŮ vždy) |
| `jens David Adam,Gabriela` | David slouží jen s aspoň jedním z nich |
| `pocet KDO DNY SLUŽBA 0 8` | každý z nich má v těchto dnech 0 až 8 služeb |
| `pocettydne KDO SLUŽBA 1 7` | totéž pro každý týden zvlášť |
| `vkuse KDO 3 SLUŽBA` | nejvýš 3 dny za sebou (bez SLUŽBY platí obě) |
| `preferuje KDO DNY SLUŽBA` | nezávazné přání, ovlivní jen pořadí hledání |

## Tlačítko „Proč to nejde?“ (příkaz `proc`): proč rozpis nejde sestavit

Najde dny a týdny, kde chybí lidé, nejmenší skupinu pravidel, která se navzájem vylučují, a změny, po kterých rozpis existuje.
Každou navrženou změnu program ověří novým hledáním. Počty lékařů (`potreba`) bere jako dané, do skupiny je nevypisuje, ale umí navrhnout jejich snížení.
Jedno ověření trvá nejvýš `limit_diagnozy` sekund (`nastaveni.json`). Když to nestačí, program napíše, že výsledek nezjistil.
