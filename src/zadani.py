"""Zadání: načte textový soubor s pravidly a hledá podle nich přípustné rozpisy.

Služba je dvojice (číslo dne, "den"/"noc"). Tým je n-tice jmen lékařů.
Rozpis je slovník {služba: tým}. Služba, která v něm chybí, ještě není obsazená.
"""
from collections import Counter
from itertools import combinations

DNY = ["po", "ut", "st", "ct", "pa", "so", "ne"]
VAHA_PREFERENCE = 3  # splněné přání váží při řazení týmů stejně jako 3 služby


class Zadani:
    def __init__(self, text):
        self.dnu, self.prvni_den = 7, 0
        self.lekari = {}            # jméno -> množina atestací
        self.potreba = {}           # služba -> počet lékařů
        self.pravidla_tymu = []     # funkce (služba, tým) -> bool
        self.pravidla_rozpisu = []  # funkce (rozpis, právě obsazená služba) -> bool
        self.preference = []        # dvojice (jména, služby)
        # Údaje pro rychlou kontrolu, jestli je dost lidí (metoda nedostatek):
        self.jednou_denne = set()   # jména lékařů s nejvýš jednou službou denně
        self.maxima = []            # trojice (jména, služby, nejvyšší počet)
        self.minima_atestaci = []   # trojice (atestace, služby, nejnižší počet lékařů)
        self.nacti(text)
        self.sluzby = [(d, s) for d in range(1, self.dnu + 1) for s in ("den", "noc")]
        chybi = [s for s in self.sluzby if s not in self.potreba]
        if chybi:
            raise ValueError(f"Chybí řádek 'potreba' pro den {chybi[0][0]}, služba {chybi[0][1]}.")
        self.kandidati = {s: [tym for tym in combinations(self.lekari, self.potreba[s])
                              if all(ok(s, tym) for ok in self.pravidla_tymu)]
                          for s in self.sluzby}
        # Nejdřív služby, pro které je nejméně možných týmů: slepá ulička se pozná brzy.
        self.poradi = sorted(self.sluzby, key=lambda s: len(self.kandidati[s]))

    def nacti(self, text):
        radky = [(cislo, radek.split("#")[0].split())
                 for cislo, radek in enumerate(text.splitlines(), 1)]
        radky = [(cislo, slova) for cislo, slova in radky if slova]
        # Období a lékaři se musí zpracovat první, pravidla se na ně odkazují.
        radky.sort(key=lambda r: r[1][0] not in ("obdobi", "lekar"))
        for cislo, slova in radky:
            if slova[0] not in PRIKAZY:
                raise ValueError(f"Řádek {cislo}: neznámé pravidlo '{slova[0]}'.")
            try:
                PRIKAZY[slova[0]](self, *slova[1:])
            except TypeError:
                raise ValueError(f"Řádek {cislo}: špatný počet údajů u '{slova[0]}'.")
            except ValueError as chyba:
                raise ValueError(f"Řádek {cislo}: {chyba}")

    def den_v_tydnu(self, den):
        return DNY[(self.prvni_den + den - 1) % 7]

    def vyber_jmena(self, text):
        jmena = set(self.lekari) if text == "vsichni" else set(text.split(","))
        if not jmena <= set(self.lekari):
            raise ValueError(f"neznámý lékař {', '.join(jmena - set(self.lekari))}")
        return jmena

    def vyber_sluzby(self, dny, sluzba):
        """'po,st' nebo '1-7,15' nebo vse/vsedni/vikend a den/noc/obe -> množina služeb"""
        dny = {"vse": ",".join(DNY), "vsedni": "po,ut,st,ct,pa", "vikend": "so,ne"}.get(dny, dny)
        if sluzba not in ("den", "noc", "obe"):
            raise ValueError(f"služba musí být den, noc nebo obe, ne '{sluzba}'")
        vybrane = set()
        for cast in dny.split(","):
            if cast in DNY:
                vybrane |= {d for d in range(1, self.dnu + 1) if self.den_v_tydnu(d) == cast}
            else:
                od, _, do = cast.partition("-")
                vybrane |= set(range(int(od), int(do or od) + 1))
        if not vybrane or min(vybrane) < 1 or max(vybrane) > self.dnu:
            raise ValueError(f"dny '{dny}' nejsou v plánovaném období")
        return {(d, s) for d in vybrane for s in ("den", "noc") if sluzba in (s, "obe")}

    def rozvin(self, rozpis):
        """Vrátí všechny přípustné rozpisy, které mají o jednu obsazenou službu víc."""
        if len(rozpis) == len(self.poradi):
            return []
        sluzba = self.poradi[len(rozpis)]
        odslouzil = Counter(jmeno for tym in rozpis.values() for jmeno in tym)
        for jmena, sluzby in self.preference:
            if sluzba in sluzby:
                odslouzil.subtract({jmeno: VAHA_PREFERENCE for jmeno in jmena})
        # Nejdřív týmy s nejméně odslouženými službami, první nalezené rozpisy jsou pak férové.
        tymy = sorted(self.kandidati[sluzba], key=lambda tym: sum(odslouzil[j] for j in tym))
        nove = [{**rozpis, sluzba: tym} for tym in tymy]
        return [n for n in nove if all(ok(n, sluzba) for ok in self.pravidla_rozpisu)]

    def hledej(self, zacatek):
        """Projde do hloubky všechna pokračování; vydává i neúplné rozpisy (každý je 1 krok)."""
        zasobnik = [zacatek]
        while zasobnik:
            rozpis = zasobnik.pop()
            yield rozpis
            zasobnik.extend(reversed(self.rozvin(rozpis)))

    def kapacita(self, jmeno, sluzby):
        """Kolik z daných služeb může lékař nejvýš odsloužit (horní odhad)."""
        def nejvys(vybrane):
            return len({den for den, _ in vybrane}) if jmeno in self.jednou_denne else len(vybrane)

        muze = {s for s in sluzby if any(jmeno in tym for tym in self.kandidati[s])}
        return min([nejvys(muze)] + [min(maximum, nejvys(muze & kdy)) + nejvys(muze - kdy)
                                     for jmena, kdy, maximum in self.maxima if jmeno in jmena])

    def nedostatek(self):
        """Najde dny a týdny, kdy je potřeba víc služeb, než lékaři mohou odsloužit."""
        useky = [(f"{d}. den ({self.den_v_tydnu(d)})", {(d, "den"), (d, "noc")})
                 for d in range(1, self.dnu + 1)]
        useky += [(f"{od}. až {od + 6}. den", {s for s in self.sluzby if od <= s[0] <= od + 6})
                  for od in range(1, self.dnu + 1, 7)]
        useky += [("celé období", set(self.sluzby))]
        vety = []
        for nazev, usek in useky:
            skupiny = [("lékaři", self.lekari, sum(self.potreba[s] for s in usek))]
            skupiny += [(f"lékaři s atestací {a}", [j for j in self.lekari if a in self.lekari[j]],
                         minimum * len(usek & kdy)) for a, kdy, minimum in self.minima_atestaci]
            for kdo, jmena, treba in skupiny:
                zvladnou = sum(self.kapacita(j, usek) for j in jmena)
                if zvladnou < treba:
                    vety.append(f"{nazev}: {kdo} musí obsadit {treba} míst, zvládnou nejvýš {zvladnou}.")
        return vety

    def rozdel(self, pocet):
        """Rozdělí hledání na aspoň `pocet` částí (je-li to možné), které se nepřekrývají."""
        casti = [] if self.nedostatek() else [{}]  # chybí-li lidé, není co prohledávat
        while casti and len(casti) < pocet and len(casti[0]) < len(self.poradi):
            casti.extend(self.rozvin(casti.pop(0)))
        return casti


# ---------- Pravidla: každá funkce zpracuje jeden druh řádku ve vstupním souboru ----------

def obdobi(z, dnu, prvni_den="po"):
    z.dnu, z.prvni_den = int(dnu), DNY.index(prvni_den)


def lekar(z, jmeno, atestace=""):
    if jmeno in z.lekari:
        raise ValueError(f"lékař {jmeno} je zadaný dvakrát")
    z.lekari[jmeno] = set(atestace.split(","))


def potreba(z, dny, sluzba, pocet):
    for s in z.vyber_sluzby(dny, sluzba):
        z.potreba[s] = int(pocet)


def atestace(z, dny, sluzba, nazev, minimum):
    kdy, minimum = z.vyber_sluzby(dny, sluzba), int(minimum)
    z.minima_atestaci.append((nazev, kdy, minimum))
    z.pravidla_tymu.append(
        lambda s, tym: s not in kdy or sum(nazev in z.lekari[j] for j in tym) >= minimum)


def zakaz(z, kdo, dny, sluzba="obe"):
    jmena, kdy = z.vyber_jmena(kdo), z.vyber_sluzby(dny, sluzba)
    z.pravidla_tymu.append(lambda s, tym: s not in kdy or not jmena & set(tym))


def nespolu(z, kdo, dny="vse"):
    jmena, kdy = z.vyber_jmena(kdo), z.vyber_sluzby(dny, "obe")
    z.pravidla_tymu.append(lambda s, tym: s not in kdy or len(jmena & set(tym)) <= 1)


def jens(z, kdo, partneri):
    jmena, partneri = z.vyber_jmena(kdo), z.vyber_jmena(partneri)
    z.pravidla_tymu.append(lambda s, tym: not jmena & set(tym) or bool(partneri & set(tym)))


def nenasleduje(z, kdo, prvni, druha, posun=1):
    """Kdo má službu `prvni`, nesmí mít o `posun` dní později službu `druha`."""
    jmena = z.vyber_jmena(kdo)
    z.vyber_sluzby("vse", prvni), z.vyber_sluzby("vse", druha)  # jen kontrola překlepů

    def ok(rozpis, sluzba):
        den, typ = sluzba
        tym = jmena & set(rozpis[sluzba])
        return not (typ == prvni and tym & set(rozpis.get((den + posun, druha), ()))
                    or typ == druha and tym & set(rozpis.get((den - posun, prvni), ())))
    z.pravidla_rozpisu.append(ok)


def jednadenne(z, kdo):
    nenasleduje(z, kdo, "den", "noc", 0)
    z.jednou_denne |= z.vyber_jmena(kdo)


def pocet(z, kdo, dny, sluzba, minimum, maximum):
    jmena, kdy = z.vyber_jmena(kdo), z.vyber_sluzby(dny, sluzba)
    minimum, maximum = int(minimum), int(maximum)
    z.maxima.append((jmena, kdy, maximum))

    def ok(rozpis, sluzba):
        if sluzba not in kdy:
            return True
        tymy = [rozpis[s] for s in kdy if s in rozpis]
        volne = len(kdy) - len(tymy)
        return all(minimum - volne <= sum(j in tym for tym in tymy) <= maximum for j in jmena)
    z.pravidla_rozpisu.append(ok)


def pocettydne(z, kdo, sluzba, minimum, maximum):
    for od in range(1, z.dnu + 1, 7):
        pocet(z, kdo, f"{od}-{min(od + 6, z.dnu)}", sluzba, minimum, maximum)


def vkuse(z, kdo, maximum, sluzba="obe"):
    """Nejvýš `maximum` dní za sebou (případně jen nočních nebo jen denních)."""
    jmena, kdy, maximum = z.vyber_jmena(kdo), z.vyber_sluzby("vse", sluzba), int(maximum)

    def slouzi(rozpis, jmeno, den):
        return any(jmeno in rozpis.get((den, typ), ()) for typ in ("den", "noc") if (den, typ) in kdy)

    def ok(rozpis, sluzba):
        if sluzba not in kdy:
            return True
        for jmeno in jmena & set(rozpis[sluzba]):
            od = do = sluzba[0]
            while slouzi(rozpis, jmeno, od - 1):
                od -= 1
            while slouzi(rozpis, jmeno, do + 1):
                do += 1
            if do - od + 1 > maximum:
                return False
        return True
    z.pravidla_rozpisu.append(ok)


def preferuje(z, kdo, dny, sluzba):
    z.preference.append((z.vyber_jmena(kdo), z.vyber_sluzby(dny, sluzba)))


PRIKAZY = {f.__name__: f for f in (obdobi, lekar, potreba, atestace, zakaz, nespolu, jens,
                                   nenasleduje, jednadenne, pocet, pocettydne, vkuse, preferuje)}
