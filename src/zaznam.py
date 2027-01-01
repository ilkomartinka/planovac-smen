"""Záznam činnosti a výstup rozpisů. Každé spuštění aplikace má vlastní soubory."""
import os
import time


class Zaznam:
    def __init__(self, slozka):
        slozka.mkdir(exist_ok=True)
        # Číslo procesu v názvu: dvě aplikace spuštěné zároveň si soubory nepřepíšou.
        nazev = f"{time.strftime('%Y-%m-%d_%H-%M-%S')}_{os.getpid()}"
        self.cesta = slozka / f"zaznam_{nazev}.csv"
        self.cesta_rozpisu = slozka / f"rozpisy_{nazev}.csv"
        # utf-8-sig: Excel pak správně zobrazí češtinu
        self.soubor = open(self.cesta, "w", encoding="utf-8-sig")
        self.soubor_rozpisu = open(self.cesta_rozpisu, "w", encoding="utf-8-sig")
        self.naposledy_na_disku = 0

    def zapis(self, kdo, udalost, podrobnosti=""):
        self.soubor.write(f"{time.strftime('%d.%m.%Y %H:%M:%S')};{kdo};{udalost};{podrobnosti}\n")
        self.soubor.flush()  # předá data systému, přežijí pád aplikace
        if time.monotonic() - self.naposledy_na_disku > 1:
            os.fsync(self.soubor.fileno())  # vynutí zápis na disk, přežijí i restart počítače
            self.naposledy_na_disku = time.monotonic()

    def uloz_rozpis(self, zadani, cislo, rozpis):
        self.soubor_rozpisu.write(f"Rozpis {cislo}\nDen;Denní;Noční\n")
        for den in range(1, zadani.dnu + 1):
            self.soubor_rozpisu.write(f"{den}. {zadani.den_v_tydnu(den)};{', '.join(rozpis[den, 'den'])};"
                                      f"{', '.join(rozpis[den, 'noc'])}\n")
        self.soubor_rozpisu.flush()
