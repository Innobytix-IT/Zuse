# FILE: tests/test_versuche_kontrollfluss.py
# Regressionstests: ABBRUCH, WEITER und ERGEBNIS innerhalb von VERSUCHE/FANGE.
# Vor 7.3.1 wurden ABBRUCH/WEITER als Fehler abgefangen und ERGEBNIS ging verloren.

from tests.conftest import zuse_ausfuehren


class TestAbbruchInVersuche:

    def test_abbruch_beendet_schleife(self):
        code = '''x = 0
SOLANGE x < 5 MACHE
    x = x + 1
    VERSUCHE
        WENN x == 2 DANN
            ABBRUCH
        ENDE WENN
    FANGE f
        AUSGABE "gefangen"
    ENDE VERSUCHE
ENDE SCHLEIFE
AUSGABE x'''
        assert zuse_ausfuehren(code) == ["2"]

    def test_abbruch_in_fuer_schleife(self):
        code = '''FÜR i IN [1, 2, 3, 4] MACHE
    VERSUCHE
        WENN i == 3 DANN
            ABBRUCH
        ENDE WENN
        AUSGABE i
    FANGE f
        AUSGABE "gefangen"
    ENDE VERSUCHE
ENDE SCHLEIFE'''
        assert zuse_ausfuehren(code) == ["1", "2"]

    def test_weiter_ueberspringt(self):
        code = '''FÜR i IN [1, 2, 3] MACHE
    VERSUCHE
        WENN i == 2 DANN
            WEITER
        ENDE WENN
        AUSGABE i
    FANGE f
        AUSGABE "gefangen"
    ENDE VERSUCHE
ENDE SCHLEIFE'''
        assert zuse_ausfuehren(code) == ["1", "3"]

    def test_abbruch_im_fange_block(self):
        code = '''FÜR i IN [1, 2, 3] MACHE
    VERSUCHE
        x = 1 / 0
    FANGE f
        AUSGABE "fehler " + ALS_TEXT(i)
        ABBRUCH
    ENDE VERSUCHE
ENDE SCHLEIFE
AUSGABE "fertig"'''
        assert zuse_ausfuehren(code) == ["fehler 1", "fertig"]

    def test_echte_fehler_werden_weiter_gefangen(self):
        code = '''VERSUCHE
    x = 1 / 0
FANGE f
    AUSGABE "gefangen"
ENDE VERSUCHE'''
        assert zuse_ausfuehren(code) == ["gefangen"]

    def test_abbruch_ausserhalb_schleife_meldet_fehler(self):
        out = zuse_ausfuehren("ABBRUCH")
        assert len(out) == 1
        assert "Schleife" in out[0]


class TestErgebnisInVersuche:

    def test_ergebnis_aus_versuche(self):
        code = '''DEFINIERE f()
    VERSUCHE
        ERGEBNIS IST 42
    FANGE e
        AUSGABE "x"
    ENDE VERSUCHE
    ERGEBNIS IST 0
ENDE FUNKTION
AUSGABE f()'''
        assert zuse_ausfuehren(code) == ["42"]

    def test_ergebnis_aus_fange(self):
        code = '''DEFINIERE teile(a, b)
    VERSUCHE
        ERGEBNIS IST a / b
    FANGE e
        ERGEBNIS IST -1
    ENDE VERSUCHE
    ERGEBNIS IST 0
ENDE FUNKTION
AUSGABE teile(1, 0)
AUSGABE teile(6, 3)'''
        assert zuse_ausfuehren(code) == ["-1", "2.0"]

    def test_code_nach_ergebnis_laeuft_nicht(self):
        code = '''DEFINIERE f()
    VERSUCHE
        ERGEBNIS IST 1
        AUSGABE "darf nicht erscheinen"
    FANGE e
        AUSGABE "x"
    ENDE VERSUCHE
ENDE FUNKTION
AUSGABE f()'''
        assert zuse_ausfuehren(code) == ["1"]


class TestMehrsprachig:

    def test_english_break_in_try(self):
        code = '''FOR i IN [1, 2, 3] DO
    TRY
        IF i == 2 THEN
            BREAK
        END IF
        PRINT i
    CATCH e
        PRINT "caught"
    END TRY
END LOOP'''
        assert zuse_ausfuehren(code, sprache="english") == ["1"]
