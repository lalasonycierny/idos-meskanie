"""Opraveny parser meskania vlakov pre idos-meskanie.

Diagnostikovane chyby povodneho lokalneho zberu (z dat v
`data/databaza_meskani.csv`):

1. Suhrnne riadky snimky sa zapisovali ako vlaky, napr.
   `meska do 5 minut;83;58.04 %;58` - do stlpca Meskanie_Minuty
   sa dostalo percento (58.04 -> 58), nie meskanie.
2. Hodiny sa zapocitavali dvakrat. Text `+ 713 minut= 11 hod, 53 min.`
   uz obsahuje celkovy pocet minut (713), povodny parser k nemu este
   pripocital 11*60, takze ulozil 1373. Rovnako `+ 191 minut= 3 hod,
   11 min.` -> 371 namiesto 191 a `+ 1147 minut= 19 hod, 7 min.`
   -> 2287 namiesto 1147.

Pouzitie v lokalnom zbernom skripte:

    from parser_meskania import spracuj_riadok, denne_agregaty

    riadok = spracuj_riadok(riadok)  # dict so stlpcami databazy
    if riadok is None:
        continue  # suhrnny/neplatny riadok, dovod je v logu

Kontrola existujuceho suboru bez jeho zmeny:

    python parser_meskania.py --kontrola data/databaza_meskani.csv
"""

import argparse
import csv
import logging
import re
import statistics
from collections import defaultdict

log = logging.getLogger(__name__)

# Nad touto hranicou uz nejde o vierohodne meskanie vlaku v beznej
# prevadzke (v zdrojovych datach taketo hodnoty vznikali dvojitym
# zapocitanim hodin, resp. vlakmi z ineho dna). Riadok sa preskoci
# a zaloguje, aby sa nezmysel nedostal do databazy ani agregatov.
MAX_MESKANIE_MINUT = 600

# Vlak vzdy zacina kategoriou a cislom, napr. "Ex 613", "REx 7725",
# "Os 810", "RJ 1003". Suhrnne riadky zacinaju "meska ...".
VLAK_RE = re.compile(r"^[A-Za-z]{1,3}\s+\d+")
SUHRNNY_RE = re.compile(r"^me[sš]k[aá]\b", re.IGNORECASE)

CELKOVE_MINUTY_RE = re.compile(r"(\d+)\s*min[úu]t")
KRATKE_MINUTY_RE = re.compile(r"(\d+)\s*min\.")
HODINY_RE = re.compile(r"(\d+)\s*hod(?:,?\s*(\d+)\s*min)?")


def parse_meskanie_minuty(text):
    """Vrati meskanie v minutach z textu, alebo None.

    Ak text obsahuje celkovy pocet minut ("+ 191 minut= 3 hod, 11
    min."), je to uz vysledok - hodiny za znakom "=" sa NESMU
    pripocitavat znova. Percenta (suhrnne riadky) nie su meskanie.
    """
    if not text:
        return None
    text = str(text).replace("\u00a0", " ").strip()
    if "%" in text:
        return None
    zhoda = CELKOVE_MINUTY_RE.search(text)
    if zhoda:
        return int(zhoda.group(1))
    zhoda = KRATKE_MINUTY_RE.search(text)
    if zhoda:
        return int(zhoda.group(1))
    zhoda = HODINY_RE.search(text)
    if zhoda:
        hodiny = int(zhoda.group(1))
        minuty = int(zhoda.group(2) or 0)
        return hodiny * 60 + minuty
    return None


def je_vlak(vlak):
    """True len pre skutocny vlak, nie pre suhrnnu kategoriu."""
    if not vlak:
        return False
    vlak = str(vlak).strip()
    if SUHRNNY_RE.match(vlak):
        return False
    return bool(VLAK_RE.match(vlak))


def spracuj_riadok(riadok):
    """Vycisti jeden riadok databazy, alebo vrati None (preskocit).

    Ocakava dict so stlpcami Vlak a Meskanie_Text. Meskanie_Minuty
    vzdy prepocita z textu, povodnej hodnote neveri.
    """
    vlak = riadok.get("Vlak", "")
    if not je_vlak(vlak):
        log.info("Preskakujem suhrnny riadok, nie vlak: %r", vlak)
        return None
    minuty = parse_meskanie_minuty(riadok.get("Meskanie_Text", ""))
    if minuty is None:
        log.warning("Nerozpoznane meskanie, preskakujem: %r", riadok)
        return None
    if minuty > MAX_MESKANIE_MINUT:
        log.warning(
            "Nezmyselne meskanie %s min (> %s), preskakujem: %r",
            minuty, MAX_MESKANIE_MINUT, riadok,
        )
        return None
    cisty = dict(riadok)
    cisty["Meskanie_Minuty"] = str(minuty)
    return cisty


def filtruj_riadky(riadky):
    """Vrati len ciste riadky vlakov (suhrnne/neplatne vynecha)."""
    ciste = []
    for riadok in riadky:
        cisty = spracuj_riadok(riadok)
        if cisty is not None:
            ciste.append(cisty)
    return ciste


def _percentil(utriedene, q):
    if not utriedene:
        return 0.0
    index = (len(utriedene) - 1) * q
    dolny = int(index)
    horny = min(dolny + 1, len(utriedene) - 1)
    return utriedene[dolny] + (utriedene[horny] - utriedene[dolny]) * (index - dolny)


def denne_agregaty(riadky):
    """Denne agregaty len z vycistenych riadkov vlakov.

    Stlpce zodpovedaju hlavicke data/denne_agregaty.csv. Vstup moze
    byt aj surovy - filtrovanie sa robi tu, aby sa suhrnne riadky
    a nezmyselne hodnoty do agregatov nikdy nedostali.
    """
    podla_dna = defaultdict(list)
    snimky = defaultdict(set)
    for riadok in filtruj_riadky(riadky):
        datum = riadok.get("Datum", "")
        podla_dna[datum].append(int(riadok["Meskanie_Minuty"]))
        snimky[datum].add(riadok.get("Timestamp", ""))
    vysledok = []
    for datum in sorted(podla_dna):
        hodnoty = sorted(podla_dna[datum])
        n = len(hodnoty)
        vysledok.append({
            "Datum": datum,
            "Zaznamov": n,
            "Priemer": round(statistics.fmean(hodnoty), 2),
            "Median": round(statistics.median(hodnoty), 2),
            "P90": round(_percentil(hodnoty, 0.9), 2),
            "Max": max(hodnoty),
            "Std": round(statistics.pstdev(hodnoty), 2) if n > 1 else 0.0,
            "Meskaju_pct": round(100 * sum(1 for v in hodnoty if v > 0) / n, 2),
            "Nad5_pct": round(100 * sum(1 for v in hodnoty if v > 5) / n, 2),
            "Nad15_pct": round(100 * sum(1 for v in hodnoty if v > 15) / n, 2),
            "Nad60_pct": round(100 * sum(1 for v in hodnoty if v > 60) / n, 2),
            "Snimkov": len(snimky[datum]),
        })
    return vysledok


def kontrola(cesta):
    """Len precita CSV a vypise, kolko riadkov by sa preskocilo."""
    with open(cesta, newline="", encoding="utf-8") as subor:
        riadky = list(csv.DictReader(subor, delimiter=";"))
    ciste = filtruj_riadky(riadky)
    print(f"Celkom riadkov: {len(riadky)}")
    print(f"Cistych riadkov vlakov: {len(ciste)}")
    print(f"Preskocenych (suhrnne/neplatne/nad {MAX_MESKANIE_MINUT} min): "
          f"{len(riadky) - len(ciste)}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kontrola", metavar="CSV",
                        help="skontroluj existujuce CSV bez jeho zmeny")
    argumenty = parser.parse_args()
    if argumenty.kontrola:
        kontrola(argumenty.kontrola)
    else:
        parser.print_help()
