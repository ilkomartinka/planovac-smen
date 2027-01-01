"""Okno aplikace: tlačítka volají stejné metody, jaké v konzoli spouští příkazy."""
import ctypes
import multiprocessing
import queue
import sys
import tkinter as tk
from collections import Counter
from tkinter import messagebox, ttk

from main import KOREN, Aplikace

TMAVA, MODRA, SVETLA, POZADI = "#12396b", "#2f80ed", "#d6e8fc", "#eef6ff"
PISMO = "Segoe UI"
REZIMY = {"Všechny rozpisy": "vse", "Nejvýš N rozpisů": "limit", "Nejdéle N sekund": "timeout"}


class Okno(Aplikace):
    """Dědí z Aplikace start, pauzu, restart a další; přidává jen vzhled."""

    def __init__(self):
        super().__init__()
        self.texty = queue.Queue()
        sys.stdout = self  # všechno, co ostatní soubory vypisují přes print, půjde do okna
        self.okno = tk.Tk()
        self.okno.title("Plánovač směn lékařů")
        self.okno.iconphoto(True, tk.PhotoImage(file=KOREN / "vzhled" / "ikona.png"))
        self.okno.configure(bg=POZADI)
        self.okno.protocol("WM_DELETE_WINDOW", self.konec)  # křížek ukončí i procesy
        self.cislo, self.pocet_zobrazeny = 1, 0
        self.nastav_vzhled()
        self.vytvor_ovladani()
        self.vytvor_stav()
        self.vytvor_zalozky()
        self.nacti_zadani()
        self.obnov()

    # --- print z ostatních souborů: ukládá se do fronty, protože okno smí měnit jen hlavní vlákno
    def write(self, text):
        self.texty.put(text)

    def flush(self):
        pass

    # --- vzhled; rozměry jako "9p" jsou v tiskových bodech, takže se zvětší s obrazovkou
    def nastav_vzhled(self):
        bod = self.okno.winfo_fpixels("1p")  # kolik pixelů má tiskový bod, podle zvětšení ve Windows
        self.okno.geometry(f"{int(870 * bod)}x{int(540 * bod)}")
        self.okno.option_add("*Font", (PISMO, 10))
        styl = ttk.Style()
        styl.theme_use("clam")
        styl.configure(".", background=POZADI, foreground=TMAVA, font=(PISMO, 10), borderwidth=0,
                       bordercolor=SVETLA, lightcolor=SVETLA, darkcolor=SVETLA)
        # Kulaté rohy: pozadí prvku je obrázek, jeho rohy zůstanou a roztáhne se jen střed.
        # Pro každé zvětšení obrazovky je připravená vlastní velikost, vybere se nejbližší.
        sada = min((96, 120, 144, 192), key=lambda velikost: abs(velikost - 72 * bod))
        self.obrazky = {soubor.stem: tk.PhotoImage(file=soubor)
                        for soubor in (KOREN / "vzhled" / str(sada)).glob("*.png")}
        roh = 17 * sada // 96
        o = self.obrazky
        styl.element_create("Tlacitko", "image", o["tlacitko"], ("disabled", o["tlacitko_vypnute"]),
                            ("active", o["tlacitko_mys"]), border=roh, padding=0, width=2 * roh,
                            sticky="nsew")
        styl.element_create("Zalozka", "image", o["zalozka"], ("selected", o["zalozka_vybrana"]),
                            border=(roh, roh, roh + 4 * sada // 96, roh), padding=0, sticky="nsew")
        styl.element_create("Karta", "image", o["karta"], border=roh, padding=0, width=2 * roh, height=2 * roh,
                            sticky="nsew")
        styl.element_create("Pole", "image", o["pole"], border=roh * 10 // 17, padding=0, sticky="nsew")
        styl.element_create("Sipka", "image", o["sipka"], sticky="")
        # Layout říká, z čeho se prvek skládá: obrázek vespod, na něm text.
        styl.layout("TButton", [("Tlacitko", {"children": [("Button.padding", {"children": [
            ("Button.label", {})]})]})])
        styl.layout("TNotebook.Tab", [("Zalozka", {"children": [("Notebook.padding", {"children": [
            ("Notebook.label", {})]})]})])
        styl.layout("TNotebook", [("Karta", {"sticky": "nsew"})])
        styl.layout("Karta.TFrame", [("Karta", {"sticky": "nsew"})])
        styl.layout("TEntry", [("Pole", {"sticky": "nsew", "children": [("Entry.padding", {
            "sticky": "nsew", "children": [("Entry.textarea", {"sticky": "nsew"})]})]})])
        styl.layout("TCombobox", [("Pole", {"sticky": "nsew", "children": [
            ("Sipka", {"side": "right"}), ("Combobox.padding", {
                "sticky": "nsew", "children": [("Combobox.textarea", {"sticky": "nsew"})]})]})])
        styl.layout("Treeview", [("Treeview.treearea", {"sticky": "nsew"})])
        styl.configure("TButton", background=TMAVA, foreground="white", padding=("12p", 0),
                       font=(PISMO, 10, "bold"))
        styl.map("TButton", foreground=[("disabled", "#86a5cb")], background=[("", TMAVA)])
        styl.map("Bila.TButton", background=[("", "white")])  # barva za kulatými rohy
        styl.configure("TEntry", background=TMAVA, padding=("8p", "3p"))
        styl.configure("TCombobox", background=TMAVA, padding=("8p", "3p"))
        styl.configure("TNotebook", padding="9p", tabmargins=("0", "0", "0", "6p"))
        styl.configure("TNotebook.Tab", background="white")
        styl.map("TNotebook.Tab", foreground=[("selected", "white")], padding=[("", ("13p", 0))],
                 background=[("", "white")])
        styl.configure("Treeview", background="white", fieldbackground="white", rowheight=int(22 * bod))
        styl.configure("Treeview.Heading", background="white", foreground=MODRA, font=(PISMO, 10, "bold"))
        styl.configure("Horizontal.TProgressbar", background=MODRA, troughcolor=SVETLA, thickness="6p")

    def vytvor_ovladani(self):
        panel = tk.Frame(self.okno, bg=TMAVA, padx="13p", pady="12p")
        panel.pack(side="left", fill="y")
        tk.Label(panel, text="Plánovač\nsměn lékařů", bg=TMAVA, fg="white", justify="left",
                 font=(PISMO, 17, "bold")).pack(anchor="w", pady=(0, "6p"))
        self.zadani = ttk.Combobox(panel)
        self.zadani.set(self.nastaveni["vstup"])
        self.zadani.bind("<<ComboboxSelected>>", self.nacti_zadani)
        self.volba_rezimu = ttk.Combobox(panel, values=list(REZIMY), state="readonly")
        self.volba_rezimu.current(list(REZIMY.values()).index(self.nastaveni["rezim"]))
        self.hodnota = ttk.Entry(panel)
        self.hodnota.insert(0, self.nastaveni["hodnota"] or 10)
        self.pocet_procesu = ttk.Entry(panel)
        self.pocet_procesu.insert(0, self.nastaveni["procesy"])
        for popis, prvek in (("Zadání", self.zadani), ("Co hledat", self.volba_rezimu),
                             ("Kolik je N", self.hodnota), ("Počet procesů", self.pocet_procesu)):
            tk.Label(panel, text=popis, bg=TMAVA, fg=SVETLA).pack(anchor="w", pady=("4p", "1p"))
            prvek.pack(fill="x")
        tk.Frame(panel, bg=TMAVA, height="10p").pack()
        self.tlacitka = {}
        for nazev, kroky in (("Start", (self.priprav, self.start)), ("Pauza", (self.pauza,)),
                             ("Resume", (self.resume,)), ("Restart", (self.priprav, self.restart)),
                             ("Proč to nejde?", (self.priprav, self.proc)),
                             ("Uložit zadání", (self.priprav,)), ("Konec", (self.konec,))):
            # n=nazev, k=kroky: každé tlačítko si zapamatuje svoje hodnoty, ne ty poslední z cyklu
            self.tlacitka[nazev] = ttk.Button(panel, text=nazev,
                                              command=lambda n=nazev, k=kroky: self.proved(n, k))
            self.tlacitka[nazev].pack(fill="x", pady="1.5p")

    def vytvor_stav(self):
        karty = ttk.Frame(self.okno, padding=("10p", "10p", "10p", "7p"))
        karty.pack(fill="x")
        self.udaje = {}
        for popis in ("Stav", "Čas", "Nalezeno rozpisů", "Prohledané části"):
            karta = ttk.Frame(karty, style="Karta.TFrame", padding=("12p", "6p"))
            karta.pack(side="left", fill="x", expand=True, padx="3p")
            tk.Label(karta, text=popis, bg="white", fg=MODRA).pack(anchor="w")
            self.udaje[popis] = tk.Label(karta, text="-", bg="white", fg=TMAVA, font=(PISMO, 14, "bold"))
            self.udaje[popis].pack(anchor="w")
        self.prubeh = ttk.Progressbar(self.okno)
        self.prubeh.pack(fill="x", padx="13p")

    def vytvor_zalozky(self):
        dole = ttk.Frame(self.okno, style="Karta.TFrame", padding="9p")
        dole.pack(side="bottom", fill="x", padx="13p", pady=(0, "12p"))
        self.zpravy = tk.Text(dole, height=6, bg="white", fg=TMAVA, relief="flat", highlightthickness=0)
        self.zpravy.pack(fill="x")
        self.zpravy.insert("end", "Vyber zadání a klikni na Start.\n")
        zalozky = ttk.Notebook(self.okno)
        zalozky.pack(fill="both", expand=True, padx="13p", pady="9p")
        self.editor = tk.Text(zalozky, bg="white", fg=TMAVA, relief="flat", highlightthickness=0,
                              font=("Consolas", 11), undo=True)
        strana = tk.Frame(zalozky, bg="white", pady="5p")
        ttk.Button(strana, text="Další", style="Bila.TButton",
                   command=lambda: self.ukaz(self.cislo + 1)).grid(row=0, column=2)
        ttk.Button(strana, text="Předchozí", style="Bila.TButton",
                   command=lambda: self.ukaz(self.cislo - 1)).grid(row=0, column=1, padx="4p")
        self.popis_rozpisu = tk.Label(strana, text="Zatím žádný rozpis", bg="white", fg=TMAVA)
        self.popis_rozpisu.grid(row=0, column=0, sticky="w")
        self.rozpis = self.tabulka(strana, "Den", "Denní služba", "Noční služba")
        self.rozpis.grid(row=1, column=0, columnspan=3, sticky="nsew", pady=("6p", 0))
        self.pocty = tk.Label(strana, bg="white", fg=MODRA, anchor="w")
        self.pocty.grid(row=2, column=0, columnspan=3, sticky="ew")
        strana.columnconfigure(0, weight=1)  # popis a tabulka se roztáhnou s oknem
        strana.rowconfigure(1, weight=1)
        self.pracovnici = self.tabulka(zalozky, "Pracovník", "Stav", "Část", "Kroky", "Nalezl")
        napoveda = tk.Text(zalozky, bg="white", fg=TMAVA, relief="flat", highlightthickness=0,
                           font=("Consolas", 10))
        napoveda.insert("1.0", (KOREN / "napoveda.txt").read_text(encoding="utf-8"))
        napoveda.configure(state="disabled")
        for nazev, obsah in (("Zadání", self.editor), ("Rozpis", strana),
                             ("Pracovníci", self.pracovnici), ("Jak psát pravidla", napoveda)):
            zalozky.add(obsah, text=nazev)

    def tabulka(self, kam, *sloupce):
        tabulka = ttk.Treeview(kam, columns=sloupce, show="headings")
        for sloupec in sloupce:
            tabulka.heading(sloupec, text=sloupec, anchor="w")
            tabulka.column(sloupec, width=100)
        tabulka.tag_configure("pruh", background=POZADI)
        return tabulka

    def vypln(self, tabulka, radky):
        tabulka.delete(*tabulka.get_children())
        for i, radek in enumerate(radky):
            tabulka.insert("", "end", values=radek, tags=("pruh",) if i % 2 else ())

    # --- co se stane po kliknutí
    def proved(self, nazev, kroky):
        self.zaznam.zapis("uzivatel", nazev)
        try:
            for krok in kroky:
                krok()
        except (ValueError, OSError) as chyba:
            messagebox.showerror("Něco je špatně", str(chyba))

    def nacti_zadani(self, udalost=None):
        cesty = (KOREN / "vstupy").glob("*.txt")
        self.zadani["values"] = sorted(cesta.stem for cesta in cesty)
        soubor = KOREN / "vstupy" / f"{self.zadani.get()}.txt"
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", soubor.read_text(encoding="utf-8-sig"))

    def priprav(self):
        """Uloží text z okna do souboru a převezme nastavení. Chyba v zadání přeruší další kroky."""
        if not (self.hodnota.get() + self.pocet_procesu.get()).isdigit():
            raise ValueError("N a počet procesů musí být celá čísla.")
        nazev = self.zadani.get()
        (KOREN / "vstupy" / f"{nazev}.txt").write_text(self.editor.get("1.0", "end-1c"), encoding="utf-8")
        self.vstup(nazev)
        self.rezim(REZIMY[self.volba_rezimu.get()], self.hodnota.get())
        self.procesy(self.pocet_procesu.get())
        self.nacti_zadani()
        self.cislo, self.pocet_zobrazeny = 1, -1  # -1: tabulka rozpisu se musí překreslit

    def ukaz(self, cislo):
        rozpisy = self.vypocet.rozpisy if self.vypocet else []
        if not rozpisy:
            self.popis_rozpisu["text"], self.pocty["text"] = "Zatím žádný rozpis", ""
            self.vypln(self.rozpis, [])
            return
        self.cislo = max(1, min(cislo, len(rozpisy)))
        z, rozpis = self.vypocet.zadani, rozpisy[self.cislo - 1]
        pocty = Counter(jmeno for tym in rozpis.values() for jmeno in tym)
        self.popis_rozpisu["text"] = f"Rozpis {self.cislo} z {len(rozpisy)} uložených"
        self.pocty["text"] = "Počet služeb: " + ", ".join(f"{jmeno} {pocty[jmeno]}" for jmeno in z.lekari)
        self.vypln(self.rozpis, [(f"{den}. {z.den_v_tydnu(den)}", ", ".join(rozpis[den, "den"]),
                                  ", ".join(rozpis[den, "noc"])) for den in range(1, z.dnu + 1)])

    def vypis_nastaveni(self):
        pass  # nastavení je v okně pořád vidět

    def oznam_konec(self, v):
        print(f"Konec výpočtu: {v.vysledek}. Nalezeno {v.nalezeno} rozpisů za {v.cas():.1f} s.")
        if v.rozpisy:
            print(f"Uloženo {len(v.rozpisy)} rozpisů pro Excel: {self.zaznam.cesta_rozpisu}")
        elif v.vysledek == "prohledáno vše":
            print("Přípustný rozpis neexistuje. Klikni na 'Proč to nejde?'.")

    def obnov(self):
        """Pětkrát za sekundu překreslí stav; okno mezitím reaguje na kliknutí."""
        while not self.texty.empty():
            self.zpravy.insert("end", self.texty.get())
            self.zpravy.see("end")
        v, bezi = self.vypocet, self.bezi()
        pauza = bezi and not v.bezi.is_set()
        if v:
            hodnoty = ("pozastaveno" if pauza else v.vysledek, f"{v.cas():.1f} s",
                       f"{v.nalezeno:,}".replace(",", " "), f"{v.hotovo} z {len(v.casti)}")
            for popisek, hodnota in zip(self.udaje.values(), hodnoty):
                popisek["text"] = hodnota
            self.prubeh.configure(maximum=len(v.casti), value=v.hotovo)
            self.vypln(self.pracovnici, [(c, *p.values()) for c, p in v.pracovnici.items()])
            if len(v.rozpisy) != self.pocet_zobrazeny:
                self.pocet_zobrazeny = len(v.rozpisy)
                self.ukaz(self.cislo)
        for nazev, jde in (("Start", not bezi), ("Pauza", bezi and not pauza), ("Resume", pauza),
                           ("Restart", bezi), ("Proč to nejde?", not bezi)):
            stav = "normal" if jde else "disabled"
            if str(self.tlacitka[nazev]["state"]) != stav:  # překreslí se jen to, co se změnilo
                self.tlacitka[nazev]["state"] = stav
        self.okno.after(200, self.obnov)


if __name__ == "__main__":  # nový proces tento soubor znovu importuje, okno ale otevřít nesmí
    multiprocessing.freeze_support()  # nutné v exe: nový proces nespustí celou aplikaci znovu
    multiprocessing.set_start_method("spawn")
    if sys.platform == "win32":
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # ostré písmo při zvětšení obrazovky
    Okno().okno.mainloop()
