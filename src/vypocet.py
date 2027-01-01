"""Výpočet: rozdělí hledání mezi procesy, řídí je a sbírá od nich výsledky."""
import multiprocessing as mp
import os
import queue
import signal
import threading
import time

from zadani import Zadani

CASTI_NA_PROCES = 100  # víc menších částí = rychlý proces si vezme další a nikdo nezahálí
KROKU_MEZI_HLASENIMI = 500


def skonci_s_rodicem():
    """Čeká, až skončí hlavní proces, a pak ukončí i tento proces."""
    mp.parent_process().join()
    os._exit(1)


def hlidej_rodice():
    """Volá se na začátku každého nového procesu."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C řeší jen hlavní proces
    threading.Thread(target=skonci_s_rodicem, daemon=True).start()


def pracovnik(cislo, text, casti, ulozit, dalsi, zpravy, bezi, stop):
    """Běží v samostatném procesu: bere si části hledání, dokud nějaké zbývají."""
    hlidej_rodice()
    zadani = Zadani(text)
    while not stop.is_set():
        with dalsi.get_lock():  # kritická sekce: jednu část nesmí dostat dva pracovníci
            cast = dalsi.value
            dalsi.value += 1
        if cast >= len(casti):
            break
        zpravy.put((cislo, "zacal", cast, 0, 0, []))
        kroky, pocet, rozpisy = 0, 0, []
        for rozpis in zadani.hledej(casti[cast]):
            kroky += 1
            if len(rozpis) == len(zadani.poradi):
                pocet += 1
                if ulozit > 0:
                    ulozit -= 1
                    rozpisy.append(rozpis)
            if kroky == KROKU_MEZI_HLASENIMI:
                zpravy.put((cislo, "pocita", cast, kroky, pocet, rozpisy))
                kroky, pocet, rozpisy = 0, 0, []
                if not bezi.is_set():
                    zpravy.put((cislo, "pozastaven", cast, 0, 0, []))
                    bezi.wait()
                if stop.is_set():
                    break
        else:  # cyklus doběhl bez break, část je tedy prohledaná celá
            zpravy.put((cislo, "dokoncil", cast, kroky, pocet, rozpisy))
    zpravy.put((cislo, "skoncil", None, 0, 0, []))


class Vypocet:
    def __init__(self, text, nastaveni, zaznam, po_skonceni):
        self.nastaveni, self.zaznam, self.po_skonceni = nastaveni, zaznam, po_skonceni
        self.zadani = Zadani(text)
        self.casti = self.zadani.rozdel(nastaveni["procesy"] * CASTI_NA_PROCES)
        self.vysledek = "běží"
        self.nalezeno, self.hotovo, self.rozpisy = 0, 0, []
        self.odpracovano, self.zacatek = 0, time.monotonic()
        self.dalsi, self.zpravy = mp.Value("q", 0), mp.Queue()
        self.bezi, self.stop = mp.Event(), mp.Event()
        self.bezi.set()
        limit = nastaveni["hodnota"] if nastaveni["rezim"] == "limit" else nastaveni["ulozit"]
        self.ulozit = limit
        self.pracovnici = {c: {"stav": "startuje", "cast": None, "kroky": 0, "nalezeno": 0}
                           for c in range(1, nastaveni["procesy"] + 1)}
        self.procesy = [mp.Process(target=pracovnik, daemon=True, args=(
            c, text, self.casti, limit, self.dalsi, self.zpravy, self.bezi, self.stop))
            for c in self.pracovnici]
        for proces in self.procesy:
            proces.start()
        self.sberac = threading.Thread(target=self.sbirej, daemon=True)
        self.sberac.start()

    def cas(self):
        """Čistý čas výpočtu v sekundách, bez pauz."""
        return self.odpracovano + (time.monotonic() - self.zacatek if self.bezi.is_set() else 0)

    def sbirej(self):
        """Běží ve vlákně hlavního procesu; jako jediný mění počty a ukládá rozpisy."""
        while any(p["stav"] != "skoncil" for p in self.pracovnici.values()):
            try:
                self.zpracuj(*self.zpravy.get(timeout=0.2))
            except queue.Empty:
                pass
            except OSError as chyba:  # například plný disk
                self.selhani(f"nelze zapisovat výstupy ({chyba})")
                break
            if any(p.exitcode not in (None, 0) for p in self.procesy):
                self.selhani("pracovník nečekaně skončil")
                break
            rezim, hodnota = self.nastaveni["rezim"], self.nastaveni["hodnota"]
            if rezim == "limit" and self.nalezeno >= hodnota:
                self.zastav("dosažen limit")
            if rezim == "timeout" and self.cas() >= hodnota:
                self.zastav("vypršel čas")
        self.odpracovano, self.zacatek = self.cas(), time.monotonic()
        self.bezi.clear()
        if self.vysledek == "běží":
            self.vysledek = "prohledáno vše"
        self.zaznam.zapis("sberac", "konec vypoctu", f"{self.vysledek}, nalezeno {self.nalezeno}")
        self.po_skonceni(self)

    def zpracuj(self, cislo, stav, cast, kroky, pocet, rozpisy):
        pracovnik_ = self.pracovnici[cislo]
        pracovnik_.update(stav=stav, cast=cast)
        pracovnik_["kroky"] += kroky
        pracovnik_["nalezeno"] += pocet
        self.hotovo += stav == "dokoncil"
        if self.nastaveni["rezim"] == "limit":
            pocet = min(pocet, self.nastaveni["hodnota"] - self.nalezeno)
        self.nalezeno += pocet
        for rozpis in rozpisy[:self.ulozit - len(self.rozpisy)]:
            self.rozpisy.append(rozpis)
            self.zaznam.uloz_rozpis(self.zadani, len(self.rozpisy), rozpis)
        if stav != "pocita":
            self.zaznam.zapis(f"pracovnik {cislo}", stav, f"cast {cast}, nalezeno celkem {self.nalezeno}")

    def pauza(self):
        self.odpracovano = self.cas()
        self.bezi.clear()

    def pokracuj(self):
        self.zacatek = time.monotonic()
        self.bezi.set()

    def zastav(self, duvod):
        """Požádá pracovníky o konec; pozastavené nejdřív probudí."""
        if self.vysledek == "běží":
            self.vysledek = duvod
        self.stop.set()
        if not self.bezi.is_set():
            self.pokracuj()

    def selhani(self, duvod):
        self.vysledek = f"CHYBA: {duvod}, výsledek není úplný"
        self.ukonci_procesy()

    def ukonci_procesy(self):
        for proces in self.procesy:
            proces.terminate()
