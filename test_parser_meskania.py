"""Testy parsera meskania. Spustenie: python -m unittest test_parser_meskania.py"""

import unittest

from parser_meskania import (
    denne_agregaty,
    filtruj_riadky,
    je_vlak,
    parse_meskanie_minuty,
    spracuj_riadok,
)


def riadok(vlak, text, minuty="0", datum="2026-12-18", timestamp="2026-12-18 12:50:31"):
    return {
        "Timestamp": timestamp,
        "Datum": datum,
        "Vlak": vlak,
        "Stanica_Poloha": "Kosice",
        "Meskanie_Text": text,
        "Meskanie_Minuty": minuty,
    }


class TestParseMeskanie(unittest.TestCase):
    def test_celkove_minuty_sa_nepripocitavaju_dvakrat(self):
        # Povodna chyba: 191 + 3*60 = 371, resp. 713 + 11*60 = 1373.
        self.assertEqual(parse_meskanie_minuty("+ 191 minut= 3 hod, 11 min."), 191)
        self.assertEqual(parse_meskanie_minuty("+ 713 minut= 11 hod, 53 min."), 713)
        self.assertEqual(parse_meskanie_minuty("+ 1147 minut= 19 hod, 7 min."), 1147)

    def test_bezne_texty(self):
        self.assertEqual(parse_meskanie_minuty("+ 44 minut"), 44)
        self.assertEqual(parse_meskanie_minuty("v cieli meskal 8 min."), 8)
        self.assertEqual(parse_meskanie_minuty("2 hod, 5 min"), 125)

    def test_percento_nie_je_meskanie(self):
        self.assertIsNone(parse_meskanie_minuty("58.04 %"))
        self.assertIsNone(parse_meskanie_minuty(""))
        self.assertIsNone(parse_meskanie_minuty(None))


class TestRiadky(unittest.TestCase):
    def test_suhrnne_riadky_nie_su_vlaky(self):
        self.assertFalse(je_vlak("meska do 5 minut"))
        self.assertFalse(je_vlak("meska 5-14 minut"))
        self.assertTrue(je_vlak("Ex 613 TATRANsmer Kosice"))
        self.assertTrue(je_vlak("REx 7725 smer Vranov nad Toplou"))
        suhrnny = riadok("meska do 5 minut", "58.04 %", "58")
        self.assertIsNone(spracuj_riadok(suhrnny))

    def test_hodnota_1373_sa_nezapise(self):
        # Text znamena 713 min, co je nad limitom 600 - riadok sa
        # preskoci, namiesto povodneho zapisu 1373.
        zly = riadok("EC 189 HORNAD smer Budapest", "+ 713 minut= 11 hod, 53 min.", "1373")
        self.assertIsNone(spracuj_riadok(zly))

    def test_spravny_riadok_prepocita_minuty_z_textu(self):
        dobry = riadok("Os 810 smer Poprad", "+ 191 minut= 3 hod, 11 min.", "371")
        cisty = spracuj_riadok(dobry)
        self.assertEqual(cisty["Meskanie_Minuty"], "191")

    def test_filtrovanie_a_agregaty_len_z_cistych(self):
        riadky = [
            riadok("Ex 613 TATRAN", "+ 20 minut", "20"),
            riadok("R 962 ZAKARPATIA", "+ 40 minut", "40"),
            riadok("meska do 5 minut", "73.76 %", "73"),
            riadok("EC 189 HORNAD", "+ 713 minut= 11 hod, 53 min.", "1373"),
        ]
        self.assertEqual(len(filtruj_riadky(riadky)), 2)
        agregaty = denne_agregaty(riadky)
        self.assertEqual(len(agregaty), 1)
        self.assertEqual(agregaty[0]["Zaznamov"], 2)
        self.assertEqual(agregaty[0]["Median"], 30.0)
        self.assertEqual(agregaty[0]["Max"], 40)
        self.assertEqual(agregaty[0]["Nad15_pct"], 100.0)


if __name__ == "__main__":
    unittest.main()
