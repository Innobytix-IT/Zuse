# FILE: tests/test_transpiler_klassen.py
# Regressionstests fuer Klassen in den Transpiler-Backends und fuer die
# Standard-Eingabe des Interpreters (beides gefunden beim Gesamttest 01.01.2027).

import os
import subprocess
import sys

import pytest

from transpiler import transpile

ZUSE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TIERE = '''KLASSE Tier
    DEFINIERE ERSTELLE(name, stimme):
        MEIN.name = name
        MEIN.stimme = stimme
    ENDE FUNKTION
    DEFINIERE sprich():
        AUSGABE MEIN.name + " sagt " + MEIN.stimme
    ENDE FUNKTION
ENDE KLASSE

KLASSE Hund(Tier)
    DEFINIERE ERSTELLE(name):
        ELTERN.ERSTELLE(name, "Wuff")
    ENDE FUNKTION
ENDE KLASSE

h = Hund("Rex")
h.sprich()
'''


def code(ziel, quelle=TIERE, sprache="deutsch"):
    return transpile(quelle, sprache, ziel)["code"]


class TestElternKonstruktor:

    def test_python_super_init(self):
        c = code("python")
        assert 'super().__init__(name, "Wuff")' in c
        assert "super().ERSTELLE" not in c

    def test_python_laeuft(self):
        r = subprocess.run([sys.executable, "-c", code("python")],
                           capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr
        assert r.stdout.strip() == "Rex sagt Wuff"

    def test_javascript_super(self):
        c = code("javascript")
        assert 'super(name, "Wuff")' in c
        assert "super.ERSTELLE" not in c

    def test_java_super(self):
        c = code("java")
        assert 'super(name, "Wuff");' in c

    def test_csharp_base_im_kopf(self):
        c = code("csharp")
        assert ': base(name, "Wuff")' in c
        assert "base.ERSTELLE" not in c

    def test_csharp_eltern_nicht_am_anfang_ist_fehler(self):
        quelle = TIERE.replace('        ELTERN.ERSTELLE(name, "Wuff")',
                               '        AUSGABE "vorher"\n        ELTERN.ERSTELLE(name, "Wuff")')
        with pytest.raises(Exception, match="erste Anweisung"):
            code("csharp", quelle)


class TestInstanzErzeugen:

    @pytest.mark.parametrize("ziel", ["javascript", "java", "csharp"])
    def test_new_bei_klassenaufruf(self, ziel):
        assert 'new Hund("Rex")' in code(ziel)

    def test_python_ohne_new(self):
        c = code("python")
        assert 'Hund("Rex")' in c and "new Hund" not in c

    def test_klasse_punkt_erstelle(self):
        quelle = TIERE.replace('h = Hund("Rex")', 'h = Hund.ERSTELLE("Rex")')
        assert 'new Hund("Rex")' in code("javascript", quelle)
        assert 'Hund("Rex")' in code("python", quelle)

    def test_normale_funktion_ohne_new(self):
        c = code("javascript", 'DEFINIERE f(x):\n    ERGEBNIS IST x\nENDE FUNKTION\nAUSGABE f(1)\n')
        assert "new f" not in c

    def test_hindi_konstruktor(self):
        from backends.base_backend import KONSTRUKTOR_NAMEN
        assert "नया" in KONSTRUKTOR_NAMEN and "创建" in KONSTRUKTOR_NAMEN


class TestJsMehrfachzuweisung:

    def test_tausch_in_schleife_ohne_neues_let(self):
        quelle = '''a = 0
b = 1
FÜR i IN BEREICH(3) MACHE
    a, b = b, a + b
ENDE SCHLEIFE
AUSGABE a
'''
        c = code("javascript", quelle)
        assert "let [a, b]" not in c          # keine Neudeklaration in der Schleife
        assert "= [b, _add(a, b)];" in c
        assert "a = _t" in c and "b = _t" in c

    def test_tausch_mit_index_ohne_let(self):
        quelle = 'l = [1, 2]\nl[0], l[1] = l[1], l[0]\n'
        c = code("javascript", quelle)
        assert "let [l[" not in c

    def test_neue_variablen_mit_let(self):
        c = code("javascript", "x, y = 1, 2\n")
        assert "let x = null;" in c and "let y = null;" in c
        assert "= [1n, 2n];" in c


class TestStandardEingabe:
    """Pythons input() nimmt nur den Prompt - der Interpreter ruft den
    Callback aber mit (prompt, modus) auf."""

    def test_cli_eingabe_zahl(self, tmp_path):
        datei = tmp_path / "e.zuse"
        datei.write_text('x = EINGABE_ZAHL("Zahl? ")\nAUSGABE x * 2\n', encoding="utf-8")
        r = subprocess.run([sys.executable, os.path.join(ZUSE_DIR, "zuse_cli.py"), "run", str(datei)],
                           input="21\n", capture_output=True, text=True, encoding="utf-8", timeout=30)
        assert "42" in r.stdout, r.stdout + r.stderr
        assert "Systemfehler" not in r.stdout

    def test_standard_callback(self, monkeypatch):
        from interpreter import Interpreter
        from language_loader import lade_sprache
        from lexer import tokenize
        from parser import Parser
        monkeypatch.setattr("builtins.input", lambda prompt="": "Ada")
        out = []
        Interpreter(output_callback=out.append).interpretiere(
            Parser(tokenize('n = EINGABE_TEXT("Name? ")\nAUSGABE n', lade_sprache("deutsch"))).parse())
        assert out == ["Ada"]
