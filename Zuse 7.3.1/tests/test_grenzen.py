# FILE: tests/test_grenzen.py
# Zeit- und Groessengrenzen im Interpreter (lernmodus.Grenzen) und der
# Lernmodus-Prozess mit Speicherlimit (lernmodus_prozess.py).

import os
import sys
import time

import pytest

from language_loader import lade_sprache
from lexer import tokenize
from parser import Parser
from interpreter import Interpreter


def lauf(code, **kw):
    out = []
    kw.setdefault("safe_mode", True)
    interp = Interpreter(output_callback=out.append, **kw)
    interp.interpretiere(Parser(tokenize(code, lade_sprache("deutsch"))).parse())
    return out


ENDLOS = "SOLANGE wahr MACHE\n    x = 1\nENDE SCHLEIFE"


class TestZeitlimit:

    def test_endlosschleife_wird_gestoppt(self):
        t = time.monotonic()
        out = lauf(ENDLOS, zeitlimit=0.5)
        assert time.monotonic() - t < 5
        assert "Zeitlimit" in out[-1]

    def test_leere_schleife_wird_gestoppt(self):
        out = lauf("SOLANGE wahr MACHE\nENDE SCHLEIFE", zeitlimit=0.5)
        assert "Zeitlimit" in out[-1]

    def test_versuche_kann_zeitlimit_nicht_abfangen(self):
        code = ("VERSUCHE\n    SOLANGE wahr MACHE\n        x = 1\n    ENDE SCHLEIFE\n"
                "FANGE f\n    AUSGABE \"gefangen\"\nENDE VERSUCHE\n" + ENDLOS)
        t = time.monotonic()
        out = lauf(code, zeitlimit=0.5)
        assert time.monotonic() - t < 5
        assert "gefangen" not in out
        assert "Zeitlimit" in out[-1]

    def test_eingabe_zaehlt_nicht_als_rechenzeit(self):
        def langsame_eingabe(prompt, modus):
            time.sleep(0.8)
            return "1"
        out = lauf('a = EINGABE_TEXT("?")\nb = EINGABE_TEXT("?")\nAUSGABE "fertig"',
                   zeitlimit=0.5, input_callback=langsame_eingabe)
        assert out == ["fertig"]

    def test_gui_hebt_zeitlimit_auf(self):
        class FakeTk:
            pass
        FakeTk.__module__ = "tkinter"
        interp = Interpreter(output_callback=lambda s: None, safe_mode=True, zeitlimit=0.5)
        interp.global_env.define("Fenster", FakeTk)
        interp._grenzen.starte()
        interp._call_function(FakeTk, [], interp.global_env)
        assert interp._grenzen.gui and interp._grenzen.frist is None

    def test_profimodus_ohne_grenzen(self):
        interp = Interpreter(output_callback=lambda s: None)
        assert interp._grenzen is None

    def test_zeitlimit_auch_ausserhalb_des_lernmodus_moeglich(self):
        out = lauf(ENDLOS, safe_mode=False, zeitlimit=0.5)
        assert "Zeitlimit" in out[-1]


class TestGroessen:

    @pytest.mark.parametrize("code", [
        "AUSGABE 9^9^9",
        "AUSGABE POTENZ(10, 10000000)",
        "x = [0] * 1000000000",
        'x = "a" * 1000000000',
        "x = BEREICH(1000000000)",
    ])
    def test_zu_gross(self, code):
        t = time.monotonic()
        out = lauf(code)
        assert time.monotonic() - t < 3
        assert "Groessenlimit" in out[-1]

    @pytest.mark.parametrize("code,erwartet", [
        ("AUSGABE 2^100", str(2 ** 100)),
        ("AUSGABE LAENGE([0] * 1000)", "1000"),
        ("AUSGABE LAENGE(BEREICH(100000))", "100000"),
        ('AUSGABE "ab" * 3', "ababab"),
    ])
    def test_normale_groessen_gehen(self, code, erwartet):
        assert lauf(code) == [erwartet]


# ─── Lernmodus-Prozess ──────────────────────────────────────────────────

from lernmodus_prozess import LernmodusProzess


def prozess(code, tmp_path, eingaben=(), **kw):
    aus, rest = [], list(eingaben)
    p = LernmodusProzess(code, "deutsch", str(tmp_path), aus.append,
                         lambda prompt, modus: rest.pop(0) if rest else "", **kw).starte()
    assert p.warte(60), "Lernmodus-Prozess haengt"
    return aus


class TestLernmodusProzess:

    def test_ausgabe(self, tmp_path):
        assert prozess('AUSGABE "Hallo"\nAUSGABE 1 + 2', tmp_path) == ["Hallo", "3"]

    def test_eingabe(self, tmp_path):
        out = prozess('n = EINGABE_TEXT("Name? ")\nz = EINGABE_ZAHL("Zahl? ")\nAUSGABE n + ALS_TEXT(z * 2)',
                      tmp_path, ["Ada", "21"])
        assert out == ["Ada42"]

    def test_bibliothek_geladen(self, tmp_path):
        assert prozess("AUSGABE zufallszahl(4, 4)", tmp_path) == ["4"]

    def test_sandbox_gilt(self, tmp_path):
        out = prozess("BENUTZE zufall ALS z\nAUSGABE z._os.getcwd()", tmp_path)
        assert "Sicherheits-Sperre" in out[-1]

    def test_arbeitsordner(self, tmp_path):
        out = prozess('SCHREIBE_DATEI("a.txt", "ok")\nAUSGABE LESE_DATEI("a.txt")', tmp_path)
        assert out == ["ok"]
        assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "ok"

    def test_zeitlimit(self, tmp_path):
        out = prozess(ENDLOS, tmp_path, zeitlimit=1)
        assert "Zeitlimit" in out[-1]

    def test_speicherlimit(self, tmp_path):
        code = 'l = []\nSOLANGE wahr MACHE\n    l.hinzufuegen("x" * 1000000)\nENDE SCHLEIFE'
        out = prozess(code, tmp_path, zeitlimit=60, speicher_mb=200)
        assert "Speicherlimit" in out[-1]

    def test_stoppen(self, tmp_path):
        p = LernmodusProzess("SOLANGE wahr MACHE\nENDE SCHLEIFE", "deutsch", str(tmp_path),
                             lambda s: None, lambda a, b: "", zeitlimit=0).starte()
        time.sleep(1)
        assert p.laeuft
        p.stoppe()
        assert p.warte(10)
        assert not p.laeuft


@pytest.mark.skipif(sys.platform != "win32", reason="Job-Objekte gibt es nur unter Windows")
def test_job_objekt_sperrt_prozesse_und_speicher():
    import subprocess
    code = (
        "import sys, subprocess; sys.path.insert(0, sys.argv[1])\n"
        "import lernmodus_prozess as lp\n"
        "assert lp._windows_job_grenzen(200)\n"
        "try:\n"
        "    subprocess.run(['cmd', '/c', 'echo x'], capture_output=True, timeout=10); print('PROZESS')\n"
        "except OSError: print('KEIN-PROZESS')\n"
        "try:\n"
        "    b = bytearray(300 * 1024 * 1024); print('SPEICHER')\n"
        "except MemoryError: print('KEIN-SPEICHER')\n")
    zu = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([sys.executable, "-c", code, zu], capture_output=True, text=True, timeout=60)
    assert r.stdout.split() == ["KEIN-PROZESS", "KEIN-SPEICHER"], r.stdout + r.stderr
