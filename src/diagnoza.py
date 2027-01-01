"""Diagnóza: vysvětlí, proč rozpis neexistuje, a ověří, co stačí uvolnit."""
import multiprocessing as mp
import time

from vypocet import hlidej_rodice
from zadani import Zadani

NEZKOUSET = ("obdobi", "lekar", "potreba", "preferuje")  # bez nich zadání nedává smysl
CHRANI_ODPOCINEK = ("jednadenne", "nenasleduje", "vkuse")


def ma_reseni(radky, limit):
    """True = rozpis existuje, False = neexistuje, None = nestihlo se zjistit do `limit` sekund."""
    zadani, konec = Zadani("\n".join(radky)), time.monotonic() + limit
    for cast in zadani.rozdel(1):
        for rozpis in zadani.hledej(cast):
            if len(rozpis) == len(zadani.poradi):
                return True
            if time.monotonic() > konec:
                return None
    return False


def zmirni(radek):
    """Vrátí mírnější verze řádku: číslo posunuté o jedna."""
    slova = radek.split("#")[0].split()
    if slova[0] in ("potreba", "atestace") and int(slova[-1]) > 1:
        return [" ".join(slova[:-1] + [str(int(slova[-1]) - 1)])]
    if slova[0] in ("pocet", "pocettydne"):
        minimum, maximum = int(slova[-2]), int(slova[-1])
        verze = [" ".join(slova[:-1] + [str(maximum + 1)])]
        if minimum > 0:
            verze.append(" ".join(slova[:-2] + [str(minimum - 1), str(maximum)]))
        return verze
    return []


def diagnostikuj(text, procesy, limit, vypis):
    radky = [r.strip() for r in text.splitlines() if r.split("#")[0].strip()]
    pravidla = [r for r in radky if r.split()[0] not in NEZKOUSET]
    with mp.Pool(procesy, initializer=hlidej_rodice) as pool:
        def zkus(varianty):
            """Každou variantu zadání ověří jeden proces; pořadí výsledků odpovídá variantám."""
            return pool.starmap(ma_reseni, [(v, limit) for v in varianty], chunksize=1)

        cele = zkus([radky])[0]
        if cele is not False:
            vypis("Rozpis existuje, není co vysvětlovat." if cele else
                  f"Do {limit} s se nepodařilo zjistit, jestli rozpis existuje.")
            return
        vypis("Přípustný rozpis neexistuje. Hledám příčinu...")
        for veta in Zadani(text).nedostatek():
            vypis("  " + veta)

        # 1. Co stačí uvolnit: celé pravidlo vynechat, nebo jen posunout číslo o jedna.
        bez = dict(zip(pravidla, zkus([[r for r in radky if r != p] for p in pravidla])))
        zmeny = [(r, m) for r in radky for m in zmirni(r)]
        funguje = zkus([[m if x == r else x for x in radky] for r, m in zmeny])

        # 2. Nejmenší skupina: pravidlo, bez kterého rozpis pořád neexistuje, vyřadíme.
        skupina, jiste = list(radky), True
        for p in pravidla:
            if not bez[p]:
                vysledek = zkus([[r for r in skupina if r != p]])[0]
                if vysledek is False:
                    skupina.remove(p)
                jiste = jiste and vysledek is not None

    vypis("Navzájem se vylučují tato pravidla:" if jiste else
          "Příčina je mezi těmito pravidly (na přesnější určení nestačil čas):")
    for p in pravidla:
        if p in skupina:
            vypis("  " + p)
    vypis("Rozpis bude existovat, když uděláš jednu z těchto změn (ověřeno):")
    navrhy = [f"místo '{r}' napíšeš '{m}'" for (r, m), jde in zip(zmeny, funguje) if jde]
    navrhy += [f"vynecháš '{p}'" + (" (POZOR: chrání odpočinek lékařů)"
                                    if p.split()[0] in CHRANI_ODPOCINEK else "")
               for p in pravidla if bez[p]]
    for navrh in navrhy or ["žádná jednotlivá změna nestačí, je potřeba uvolnit víc pravidel"]:
        vypis("  " + navrh)
