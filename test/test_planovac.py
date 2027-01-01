"""Testy: porovnávají program s nezávislým výpočtem hrubou silou. Spuštění: python test/test_planovac.py"""
import json
import sys
import time
import unittest
from itertools import product
from pathlib import Path

KOREN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOREN / "src"))
from diagnoza import diagnostikuj
from vypocet import Vypocet
from zadani import Zadani


class NicNezapisuj:
    def zapis(self, *_): pass
    def uloz_rozpis(self, *_): pass


def nacti(nazev):
    return (KOREN / "vstupy" / f"{nazev}.txt").read_text(encoding="utf-8")


def spocitej(text, rezim="vse", hodnota=0, procesy=3):
    v = Vypocet(text, {"rezim": rezim, "hodnota": hodnota, "procesy": procesy, "ulozit": 10**6},
                NicNezapisuj(), lambda v: None)
    v.sberac.join()
    return v


def klice(rozpisy):
    return {tuple(sorted(r.items())) for r in rozpisy}


class Testy(unittest.TestCase):
    def test_vo1_vsechna_reseni(self):
        ocekavane = {tuple(sorted({(1, "den"): (a,), (1, "noc"): (b,), (2, "den"): (c,), (2, "noc"): (d,)}.items()))
                     for a, b, c, d in product(["Adam", "Barbora"], repeat=4) if a != b and c != d}
        v = spocitej(nacti("VO1"))
        self.assertEqual(v.nalezeno, 4)
        self.assertEqual(klice(v.rozpisy), ocekavane)

    def test_vt2_zkracene_na_4_dny(self):
        """Pravidla VT2 zapsaná podruhé a jinak, vyzkouší se všech 5**8 obsazení."""
        pocet = 0
        for t in product("ABCDE", repeat=8):
            den, noc = t[::2], t[1::2]
            pocet += (all(d != n for d, n in zip(den, noc)) and "C" not in den
                      and "A" not in (den[0], noc[0], den[2], noc[2])
                      and all(noc[i] != den[i + 1] for i in range(3))
                      and t.count("D") >= 2 and t.count("E") <= 3)
        text = nacti("VT2").replace("obdobi 7", "obdobi 4").replace("zakaz Barbora vikend", "")
        v = spocitej(text)
        self.assertEqual(v.nalezeno, pocet)
        self.assertEqual(len(klice(v.rozpisy)), pocet)  # nic není dvakrát

    def test_vu3_deset_ruznych(self):
        v = spocitej(nacti("VU3"), "limit", 10)
        self.assertEqual((v.nalezeno, len(klice(v.rozpisy))), (10, 10))
        for r in v.rozpisy:
            for d in range(1, 8):
                den, noc = r[d, "den"], r[d, "noc"]
                self.assertEqual(len(set(den + noc)), 4)
                self.assertNotIn("Hana", noc)
                for tym in (den, noc):
                    self.assertTrue(set(tym) & {"Adam", "Barbora", "Cyril", "Gabriela"})
                    self.assertFalse({"Barbora", "Cyril"} <= set(tym))
                    self.assertTrue("David" not in tym or set(tym) & {"Adam", "Gabriela"})
                    self.assertFalse("Eva" in tym and d in (2, 4))
                    self.assertFalse("Filip" in tym and d in (6, 7))
                self.assertFalse(d < 7 and "Gabriela" in noc and "Gabriela" in r[d + 1, "noc"])

    def test_o4v_jeden_rozpis(self):
        v = spocitej(nacti("O4V"), "limit", 1)
        self.assertEqual(v.nalezeno, 1)
        r = v.rozpisy[0]
        prace = {j: [d for d in range(1, 29) if j in r[d, "den"] + r[d, "noc"]] for j in v.zadani.lekari}
        for d in range(1, 29):
            vikend = d % 7 in (6, 0)
            self.assertEqual((len(r[d, "den"]), len(r[d, "noc"])), (2 if vikend else 3, 2))
            self.assertEqual(len(set(r[d, "den"] + r[d, "noc"])), len(r[d, "den"]) + 2)
            for tym in (r[d, "den"], r[d, "noc"]):
                self.assertTrue(vikend or not {"Eva", "Filip"} <= set(tym))
            self.assertFalse(d <= 14 and "Cyril" in r[d, "noc"])
        self.assertFalse(set(prace["Adam"]) & set(range(8, 15)))
        self.assertFalse(set(prace["Barbora"]) & {1, 8, 15})
        self.assertLessEqual(len(prace["David"]), 8)
        self.assertFalse(any({d, d + 1, d + 2, d + 3} <= set(prace["Gabriela"]) for d in range(1, 26)))
        for od in (1, 8, 15, 22):
            self.assertTrue(any("Hana" in r[d, "den"] for d in range(od, od + 7)))

    def test_r5x_neexistuje(self):
        v = spocitej(nacti("R5X"))
        self.assertEqual((v.vysledek, v.nalezeno), ("prohledáno vše", 0))

    def diagnoza(self, text):
        vety = []
        diagnostikuj(text, 3, 5, vety.append)
        pricina = vety.index("Navzájem se vylučují tato pravidla:")
        navrhy = vety.index("Rozpis bude existovat, když uděláš jednu z těchto změn (ověřeno):")
        return vety[pricina + 1:navrhy], "\n".join(vety[navrhy:])

    def test_diagnoza_r5x(self):
        """Na vině je konference, dovolená Davida sama nevadí."""
        skupina, navrhy = self.diagnoza(nacti("R5X"))
        self.assertEqual(len(skupina), 2)
        self.assertIn("jednadenne", skupina[0])
        self.assertIn("konference", skupina[1])
        self.assertIn("konference", navrhy)
        self.assertNotIn("dovolená", navrhy)

    def test_diagnoza_konflikt_atestaci(self):
        skupina, navrhy = self.diagnoza(nacti("KONFLIKT"))
        self.assertEqual([r.split()[0] for r in skupina], ["jednadenne", "atestace", "zakaz"])
        self.assertIn("svatba", navrhy)

    def test_diagnoza_tydenni_maximum(self):
        skupina, navrhy = self.diagnoza(nacti("TYDEN"))
        self.assertEqual(skupina, ["  pocettydne vsichni obe 0 4"])
        self.assertIn("pocettydne vsichni obe 0 5", navrhy)

    def test_diagnoza_resitelne_zadani(self):
        vety = []
        diagnostikuj(nacti("VT2"), 2, 5, vety.append)
        self.assertEqual(vety, ["Rozpis existuje, není co vysvětlovat."])

    def test_limit_vetsi_nez_pocet_reseni(self):
        self.assertEqual(spocitej(nacti("VO1"), "limit", 100).nalezeno, 4)

    def test_timeout_a_pauza(self):
        v = Vypocet(nacti("VT2"), {"rezim": "timeout", "hodnota": 1, "procesy": 2, "ulozit": 0},
                    NicNezapisuj(), lambda v: None)
        time.sleep(0.5)
        v.pauza()
        time.sleep(0.5)
        pred = v.nalezeno
        time.sleep(1)
        self.assertEqual(v.nalezeno, pred)  # při pauze se nepočítá
        self.assertTrue(v.sberac.is_alive())
        v.pokracuj()
        v.sberac.join(5)
        self.assertEqual(v.vysledek, "vypršel čas")
        self.assertGreater(v.nalezeno, pred)

    def test_zabity_pracovnik_se_ohlasi(self):
        v = Vypocet(nacti("VT2"), {"rezim": "vse", "hodnota": 0, "procesy": 2, "ulozit": 0},
                    NicNezapisuj(), lambda v: None)
        time.sleep(0.5)
        v.procesy[0].terminate()
        v.sberac.join(5)
        self.assertIn("CHYBA", v.vysledek)

    def test_chyby_ve_vstupu(self):
        for radek, cast in [("zakazz Adam po", "neznámé pravidlo"), ("zakaz Adma po", "neznámý lékař"),
                            ("zakaz Adam 9", "období"), ("pocet Adam", "počet údajů")]:
            with self.assertRaises(ValueError) as chyba:
                Zadani(nacti("VO1") + radek)
            self.assertIn(cast, str(chyba.exception))


if __name__ == "__main__":
    unittest.main()
