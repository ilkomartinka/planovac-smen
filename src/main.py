"""Plánovač směn lékařů: ovládání z příkazové řádky."""
import json
import multiprocessing
import os
import threading
from collections import Counter
from pathlib import Path

from diagnoza import diagnostikuj
from vypocet import Vypocet
from zadani import Zadani
from zaznam import Zaznam

KOREN = Path(__file__).resolve().parent.parent
NAPOVEDA = """
  vstup SOUBOR             vybere zadání ze složky vstupy (např. vstup VO1)
  rezim vse                najde všechna řešení
  rezim limit N            najde N různých řešení
  rezim timeout X          hledá nejvýš X sekund
  procesy N                počet výpočetních procesů
  start                    zahájí výpočet
  stav                     stav výpočtu a jednotlivých pracovníků
  pauza / resume           pozastaví / obnoví výpočet
  restart                  znovu načte zadání a začne od začátku
  ukaz N                   vypíše N-tý nalezený rozpis
  proc                     vysvětlí, proč rozpis neexistuje a co stačí uvolnit
  konec                    okamžitě ukončí aplikaci
"""


class Aplikace:
    def __init__(self):
        self.nastaveni = json.loads((KOREN / "nastaveni.json").read_text(encoding="utf-8"))
        self.zaznam = Zaznam(KOREN / "vystupy")
        self.vypocet = None
        self.diagnoza = None
        self.prikazy = {"pomoc": self.pomoc, "vstup": self.vstup, "rezim": self.rezim,
                        "procesy": self.procesy, "start": self.start, "stav": self.stav,
                        "pauza": self.pauza, "resume": self.resume, "restart": self.restart,
                        "ukaz": self.ukaz, "proc": self.proc,
                        "konec": self.konec}

    def spust(self):
        print("PLÁNOVAČ SMĚN LÉKAŘŮ (příkaz 'pomoc' vypíše nápovědu)")
        self.vypis_nastaveni()
        while True:
            try:
                slova = input("> ").split()
                if slova:
                    self.zaznam.zapis("uzivatel", " ".join(slova))
                    self.prikazy[slova[0].lower()](*slova[1:])
            except (KeyboardInterrupt, EOFError):
                self.konec()
            except KeyError:
                print("Neznámý příkaz, zkus 'pomoc'.")
            except TypeError:
                print("Špatný počet údajů za příkazem, zkus 'pomoc'.")
            except (ValueError, OSError) as chyba:
                print("Chyba:", chyba)

    def bezi(self):
        return self.vypocet is not None and self.vypocet.sberac.is_alive()

    def nacti_vstup(self):
        return (KOREN / "vstupy" / f"{self.nastaveni['vstup']}.txt").read_text(encoding="utf-8-sig")

    def vypis_nastaveni(self):
        print("Nastavení:", ", ".join(f"{k} = {h}" for k, h in self.nastaveni.items()))

    def pomoc(self):
        print(NAPOVEDA)
        self.vypis_nastaveni()

    def vstup(self, soubor):
        puvodni = self.nastaveni["vstup"]
        self.nastaveni["vstup"] = soubor
        try:
            zadani = Zadani(self.nacti_vstup())
        except (ValueError, OSError):
            self.nastaveni["vstup"] = puvodni
            raise
        print(f"Zadání {soubor}: {len(zadani.lekari)} lékařů, {zadani.dnu} dní.")
        if zadani.jednou_denne != set(zadani.lekari):
            print("Pozor: někteří lékaři mohou sloužit 24 hodin v kuse (chybí 'jednadenne vsichni').")

    def rezim(self, nazev, hodnota="0"):
        if nazev not in ("vse", "limit", "timeout") or nazev != "vse" and int(hodnota) < 1:
            raise ValueError("použij 'rezim vse', 'rezim limit N' nebo 'rezim timeout X'")
        self.nastaveni.update(rezim=nazev, hodnota=int(hodnota))
        self.vypis_nastaveni()

    def procesy(self, pocet):
        if not 1 <= int(pocet) <= 60:
            raise ValueError("počet procesů musí být 1 až 60")
        self.nastaveni["procesy"] = int(pocet)
        self.vypis_nastaveni()

    def start(self):
        if self.bezi():
            print("Výpočet už běží, použij 'restart'.")
            return
        # Kopie nastavení: změna během výpočtu platí až od příštího startu.
        self.vypocet = Vypocet(self.nacti_vstup(), dict(self.nastaveni), self.zaznam, self.oznam_konec)
        print(f"Výpočet běží: {len(self.vypocet.casti)} částí, {self.nastaveni['procesy']} procesů.")

    def restart(self):
        Zadani(self.nacti_vstup())  # je-li v souboru chyba, běžící výpočet se nezruší
        if self.bezi():
            self.vypocet.zastav("přerušeno restartem")
            self.vypocet.sberac.join()
        self.start()

    def stav(self):
        if self.vypocet is None:
            print("Výpočet ještě nebyl spuštěn.")
            return
        v = self.vypocet
        stav = "pozastaveno" if self.bezi() and not v.bezi.is_set() else v.vysledek
        print(f"Stav: {stav} | čas {v.cas():.1f} s | nalezeno {v.nalezeno} | "
              f"prohledáno {v.hotovo} z {len(v.casti)} částí")
        for cislo, p in v.pracovnici.items():
            print(f"  pracovník {cislo}: {p['stav']}, část {p['cast']}, "
                  f"{p['kroky']} kroků, nalezl {p['nalezeno']}")

    def pauza(self):
        if self.bezi() and self.vypocet.bezi.is_set():
            self.vypocet.pauza()
            print("Pozastaveno, pokračuj přes 'resume'.")
        else:
            print("Není co pozastavit.")

    def resume(self):
        if self.bezi() and not self.vypocet.bezi.is_set():
            self.vypocet.pokracuj()
            print("Výpočet pokračuje.")
        else:
            print("Výpočet není pozastavený.")

    def oznam_konec(self, v):
        print(f"\nKonec výpočtu: {v.vysledek}. Nalezeno {v.nalezeno} rozpisů za {v.cas():.1f} s.")
        if v.vysledek == "prohledáno vše" and v.nalezeno == 0:
            print("Přípustný rozpis neexistuje. Příkaz 'proc' vysvětlí proč.")
        if v.rozpisy:
            print(f"Uloženo {len(v.rozpisy)} rozpisů: {self.zaznam.cesta_rozpisu} (nebo 'ukaz 1')")
        print("> ", end="", flush=True)

    def ukaz(self, cislo="1"):
        if self.vypocet is None or not 1 <= int(cislo) <= len(self.vypocet.rozpisy):
            print("Takový rozpis není uložený.")
            return
        z, rozpis = self.vypocet.zadani, self.vypocet.rozpisy[int(cislo) - 1]
        print(f"{'Den':8}{'Denní':30}Noční")
        for den in range(1, z.dnu + 1):
            print(f"{den:>2}. {z.den_v_tydnu(den):4}{', '.join(rozpis[den, 'den']):30}"
                  f"{', '.join(rozpis[den, 'noc'])}")
        pocty = Counter(jmeno for tym in rozpis.values() for jmeno in tym)
        print("Počet služeb:", ", ".join(f"{jmeno} {pocty[jmeno]}" for jmeno in z.lekari))

    def proc(self):
        if self.bezi() or self.diagnoza and self.diagnoza.is_alive():
            print("Nejdřív nech doběhnout výpočet, který právě běží.")
            return
        text = self.nacti_vstup()
        Zadani(text)  # chyba v zadání se ohlásí hned
        # Samostatné vlákno, aby šlo aplikaci dál ovládat.
        self.diagnoza = threading.Thread(daemon=True, target=diagnostikuj, args=(
            text, self.nastaveni["procesy"], self.nastaveni["limit_diagnozy"], self.vypis))
        self.diagnoza.start()

    def vypis(self, veta):
        print(veta, flush=True)
        self.zaznam.zapis("diagnoza", veta)

    def konec(self):
        if self.vypocet:
            self.vypocet.ukonci_procesy()
        os._exit(0)  # ukončí hned i vlákna


if __name__ == "__main__":  # ve Windows nutné: nový proces tento soubor znovu importuje
    # Procesy vznikají na každém systému stejně jako ve Windows (nepřebírají zámky hlavního procesu).
    multiprocessing.set_start_method("spawn")
    Aplikace().spust()
