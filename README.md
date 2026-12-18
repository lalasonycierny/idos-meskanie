# idos-meskanie
idos-meskanie

## Opravený parser meškania (`parser_meskania.py`)

Zber dát beží lokálne, nie v GitHub Actions, a zberný skript nie je v tomto repozitári. Oprava je preto v samostatnom module `parser_meskania.py` — po `git pull` ju treba zapojiť do lokálneho skriptu, inak sa neprejaví (a lokálny push môže dovtedy zlyhávať, kým sa repozitár nestiahne).

Opravené chyby:

1. Súhrnné riadky snímky (napr. `mešká do 5 minút;83;58.04 %;58`) sa zapisovali ako vlaky a do `Meskanie_Minuty` išlo percento. `spracuj_riadok()` také riadky preskočí.
2. Hodiny sa započítavali dvakrát: text `+ 713 minút= 11 hod, 53 min.` už obsahuje celkových 713 minút, pôvodný parser uložil 713 + 11×60 = 1373. Rovnako `+ 191 minút= 3 hod, 11 min.` dalo 371 namiesto 191. `parse_meskanie_minuty()` berie celkový počet minút a hodiny za `=` už nepripočítava.
3. Hodnoty nad 600 minút sa preskočia a zalogujú, aby sa nedostali do databázy ani do `denne_agregaty.csv`. Funkcia `denne_agregaty()` počíta agregáty len z vyčistených riadkov vlakov.

Zapojenie do lokálneho zberu:

```python
from parser_meskania import spracuj_riadok, denne_agregaty

riadok = spracuj_riadok(riadok)  # dict so stĺpcami databázy
if riadok is None:
    continue  # súhrnný/neplatný riadok, dôvod je v logu
```

Ak lokálny skript beží mimo tohto repozitára, skopíruj k nemu `parser_meskania.py`.

Overenie:

```
python -m unittest test_parser_meskania.py
python parser_meskania.py --kontrola data/databaza_meskani.csv
```

Historické dáta sa týmto nemenia. Jednorazové vyčistenie histórie (odstránenie súhrnných riadkov, prepočet minút z `Meskanie_Text`, vynechanie hodnôt nad 600 a prepočet `denne_agregaty.csv`) je možné tým istým modulom, ale vyžaduje samostatné schválenie.
