# FILE: tests/test_lernmodus.py
# Regressionstests fuer die Lernmodus-Sandbox (safe_mode=True).
# Jeder Test in TestAusbrueche war vor 7.3.1 ein funktionierender Ausbruch
# oder ein naher Verwandter davon.

import os
import pytest

from tests.conftest import zuse_ausfuehren
from language_loader import lade_sprache
from lexer import tokenize
from parser import Parser
from interpreter import Interpreter
import lernmodus


def gesperrt(out):
    return any("Sicherheits" in s or "nicht erlaubt" in s for s in out)


def lern(code):
    return zuse_ausfuehren(code, safe_mode=True)


def mit_objekt(code, **objekte):
    """Fuehrt Code im Lernmodus aus, mit zusaetzlichen Python-Objekten im Scope."""
    ausgaben = []
    interp = Interpreter(output_callback=ausgaben.append, safe_mode=True)
    for name, wert in objekte.items():
        interp.global_env.define(name, wert)
    ast = Parser(tokenize(code, lade_sprache("deutsch"))).parse()
    interp.interpretiere(ast)
    return ausgaben


# ─── Attrappe eines tkinter-Widgets (ohne Bildschirm testbar) ─────────────

class FakeWidget:
    def __init__(self, *args, **kwargs):
        self.aufrufe = []
        self.optionen = {}
        self.tk = object()

    def bind(self, sequence=None, func=None, add=None):
        self.aufrufe.append(("bind", sequence, func))

    def protocol(self, name=None, func=None):
        self.aufrufe.append(("protocol", name, func))

    def configure(self, cnf=None, **kw):
        self.optionen.update(cnf or {})
        self.optionen.update(kw)

    def __setitem__(self, key, value):
        self.optionen[key] = value

    def __getitem__(self, key):
        return self.optionen[key]


FakeWidget.__module__ = "tkinter"
for _m in ("__init__", "bind", "protocol", "configure", "__setitem__", "__getitem__"):
    getattr(FakeWidget, _m).__module__ = "tkinter"


class TestAusbrueche:

    def test_modul_gesperrt(self):
        assert gesperrt(lern("BENUTZE os"))

    def test_unterstrich_attribut_eines_erlaubten_moduls(self):
        # Der urspruengliche Ausbruch: zufall._os ist das echte os-Modul.
        assert gesperrt(lern("BENUTZE zufall ALS z\nAUSGABE z._os.getcwd()"))

    def test_dunder_attribute(self):
        assert gesperrt(lern("BENUTZE zufall ALS z\nAUSGABE z.__dict__"))
        assert gesperrt(lern("BENUTZE zufall ALS z\nAUSGABE z.choice.__self__"))

    def test_mro_kette(self):
        assert gesperrt(lern("BENUTZE zufall ALS z\nAUSGABE z.Random.mro()[-1].__subclasses__()"))

    def test_fremdes_modul_als_attributwert(self):
        # tkinter importiert sys, re, enum - die duerfen nicht herausgereicht werden.
        assert gesperrt(lern("BENUTZE tkinter ALS tk\nAUSGABE tk.sys"))
        assert gesperrt(lern("BENUTZE tkinter ALS tk\nAUSGABE tk.re"))

    def test_tcl_interpreter_gesperrt(self):
        assert gesperrt(lern("BENUTZE tkinter ALS tk\nx = tk.Tcl"))

    def test_format_attribut(self):
        assert gesperrt(lern('AUSGABE FORMAT("{0.__class__}", 1)'))

    def test_format_verschachtelt(self):
        assert gesperrt(lern('AUSGABE FORMAT("{0:{1.__class__}}", 1, 2)'))

    def test_str_format_methode(self):
        assert gesperrt(lern('AUSGABE "{0.__class__}".format(1)'))
        assert gesperrt(lern('AUSGABE "{a.__class__}".format_map({"a": 1})'))

    def test_setattr_dunder(self):
        assert gesperrt(lern("BENUTZE zufall ALS z\nz.__class__ = 1"))


class TestTclSkripte:

    def test_tk_attribut(self):
        assert gesperrt(mit_objekt("AUSGABE w.tk", w=FakeWidget()))

    def test_bind_mit_text(self):
        w = FakeWidget()
        assert gesperrt(mit_objekt('w.bind("<a>", "exec calc")', w=w))
        assert w.aufrufe == []

    def test_bind_func_keyword(self):
        w = FakeWidget()
        assert gesperrt(mit_objekt('w.bind("<a>", func="exec calc")', w=w))
        assert w.aufrufe == []

    def test_protocol_mit_text(self):
        w = FakeWidget()
        assert gesperrt(mit_objekt('w.protocol("WM_DELETE_WINDOW", "exec calc")', w=w))

    def test_command_keyword(self):
        w = FakeWidget()
        assert gesperrt(mit_objekt('w.configure(command="exec calc")', w=w))
        assert gesperrt(mit_objekt('w.configure(xscrollcommand="exec calc")', w=w))
        assert "command" not in w.optionen

    def test_command_im_cnf_dict(self):
        w = FakeWidget()
        assert gesperrt(mit_objekt('w.configure({"command": "exec calc"})', w=w))

    def test_command_per_index(self):
        w = FakeWidget()
        assert gesperrt(mit_objekt('w["command"] = "exec calc"', w=w))
        assert "command" not in w.optionen

    def test_konstruktor_mit_command_text(self):
        assert gesperrt(mit_objekt('b = Knopf(command="exec calc")', Knopf=FakeWidget))

    def test_bind_mit_funktion_erlaubt(self):
        w = FakeWidget()
        out = mit_objekt('DEFINIERE f(e)\n    AUSGABE "x"\nENDE FUNKTION\nw.bind("<a>", f)\nAUSGABE "ok"', w=w)
        assert out == ["ok"]
        assert len(w.aufrufe) == 1

    def test_command_mit_funktion_erlaubt(self):
        w = FakeWidget()
        out = mit_objekt('DEFINIERE f()\n    AUSGABE "x"\nENDE FUNKTION\nw.configure(command=f, text="OK")\nAUSGABE "ok"', w=w)
        assert out == ["ok"]
        assert w.optionen["text"] == "OK"

    def test_normale_textoptionen_erlaubt(self):
        w = FakeWidget()
        out = mit_objekt('w.configure(text="Hallo", bg="red")\nw["text"] = "Neu"\nAUSGABE "ok"', w=w)
        assert out == ["ok"]
        assert w.optionen == {"text": "Neu", "bg": "red"}


class TestDateizugriff:

    def test_elternordner_gesperrt(self):
        assert gesperrt(lern('AUSGABE LESE_DATEI("../geheim.txt")'))

    def test_absoluter_pfad_gesperrt(self):
        fremd = os.path.abspath(os.path.join(os.getcwd(), "..", "x.txt"))
        assert gesperrt(lern(f'AUSGABE LESE_DATEI("{fremd.replace(os.sep, "/")}")'))

    def test_existiert_ebenfalls_geprueft(self):
        assert gesperrt(lern('AUSGABE EXISTIERT("../irgendwas")'))

    def test_schreiben_ausserhalb_gesperrt(self):
        assert gesperrt(lern('SCHREIBE_DATEI("../zuse_test_darf_nicht.txt", "x")'))
        assert not os.path.exists(os.path.join("..", "zuse_test_darf_nicht.txt"))

    def test_datei_im_arbeitsordner_erlaubt(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        out = lern('SCHREIBE_DATEI("a.txt", "hi")\nAUSGABE LESE_DATEI("a.txt")\nAUSGABE EXISTIERT("a.txt")')
        assert out == ["hi", "True"]

    def test_unterordner_erlaubt(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        os.mkdir("sub")
        assert lern('SCHREIBE_DATEI("sub/a.txt", "x")\nAUSGABE LESE_DATEI("sub/a.txt")') == ["x"]

    def test_ordner_mit_gleichem_praefix_gesperrt(self, tmp_path, monkeypatch):
        # /tmp/projekt darf nicht auf /tmp/projekt_fremd zugreifen
        (tmp_path / "projekt").mkdir()
        (tmp_path / "projekt_fremd").mkdir()
        monkeypatch.chdir(tmp_path / "projekt")
        assert gesperrt(lern('AUSGABE EXISTIERT("../projekt_fremd/x")'))

    def test_schutz_gilt_pro_instanz(self, tmp_path, monkeypatch):
        # Frueher schaltete ein zweiter Interpreter ohne Lernmodus den
        # (globalen) Pfadschutz fuer alle ab.
        monkeypatch.chdir(tmp_path)
        lern_interp = Interpreter(output_callback=lambda s: None, safe_mode=True)
        Interpreter(output_callback=lambda s: None, safe_mode=False)
        ausgaben = []
        lern_interp.output_callback = ausgaben.append
        ast = Parser(tokenize('AUSGABE LESE_DATEI("../x.txt")', lade_sprache("deutsch"))).parse()
        lern_interp.interpretiere(ast)
        assert gesperrt(ausgaben)


class TestErlaubtesBleibt:

    def test_format(self):
        assert lern('AUSGABE FORMAT("{} + {} = {}", 1, 2, 3)') == ["1 + 2 = 3"]
        assert lern('AUSGABE FORMAT("{0[1]}", [5, 6])') == ["6"]
        assert lern('AUSGABE FORMAT("{:.2f}", 3.14159)') == ["3.14"]

    def test_str_format(self):
        assert lern('AUSGABE "{}-{}".format("a", "b")') == ["a-b"]

    def test_erlaubte_module(self):
        assert lern("BENUTZE mathe ALS m\nAUSGABE m.sqrt(16)") == ["4.0"]
        assert lern("BENUTZE zufall ALS z\nAUSGABE z.randint(3, 3)") == ["3"]
        assert lern("BENUTZE datum ALS d\nAUSGABE d.date(2027, 1, 1).year") == ["2027"]

    def test_listen_und_textmethoden(self):
        assert lern("l = [3, 1, 2]\nl.sortieren()\nAUSGABE l") == ["[1, 2, 3]"]
        assert lern('AUSGABE "abc".gross()') == ["ABC"]

    def test_eigene_klassen_mit_unterstrich(self):
        # Die Sperre gilt nur fuer Python-Objekte, nicht fuer Zuse-Klassen.
        code = '''KLASSE Konto
    DEFINIERE ERSTELLE(betrag)
        MEIN._stand = betrag
    ENDE FUNKTION
ENDE KLASSE
k = Konto.ERSTELLE(5)
AUSGABE k._stand'''
        assert lern(code) == ["5"]

    def test_profimodus_unveraendert(self):
        # Ausserhalb des Lernmodus bleibt der volle Python-Zugriff ("God Mode").
        out = zuse_ausfuehren("BENUTZE zufall ALS z\nAUSGABE IST_TEXT(z._os.getcwd())")
        assert out == ["True"]


class TestRegelnDirekt:

    def test_gesperrte_namen(self):
        assert lernmodus.ist_gesperrter_name("_os")
        assert lernmodus.ist_gesperrter_name("__class__")
        assert lernmodus.ist_gesperrter_name("tk")
        assert not lernmodus.ist_gesperrter_name("sqrt")

    def test_module(self):
        import math, os as _os, tkinter
        assert lernmodus.ist_erlaubtes_modul(math)
        assert lernmodus.ist_erlaubtes_modul(tkinter)
        assert not lernmodus.ist_erlaubtes_modul(_os)
        assert lernmodus.ist_erlaubtes_modul(42)


def _tk_verfuegbar():
    try:
        import tkinter
        r = tkinter.Tk()
        r.withdraw()
        r.destroy()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _tk_verfuegbar(), reason="kein Bildschirm fuer tkinter")
class TestEchtesTkinter:

    KOPF = "BENUTZE tkinter ALS tk\nf = tk.Tk()\nf.withdraw()\n"

    @staticmethod
    def lern_tk(code):
        # Unter Windows schlaegt Tk() gelegentlich mit "Can't find a usable
        # tk.tcl" fehl, wenn viele Fenster in einem Prozess erzeugt wurden.
        # Das ist ein Umgebungsproblem, kein Sandbox-Ergebnis.
        out = lern(code)
        if any("tk.tcl" in s or "tcl_findLibrary" in s or ("'Tk'" in s and "fehlgeschlagen" in s) for s in out):
            pytest.skip("Tk-Initialisierung in dieser Umgebung instabil")
        return out

    def test_eval_und_call_gesperrt(self):
        assert gesperrt(self.lern_tk(self.KOPF + 'AUSGABE f.eval("info patchlevel")\nf.destroy()'))
        assert gesperrt(self.lern_tk(self.KOPF + 'AUSGABE f.call("info", "patchlevel")\nf.destroy()'))

    def test_button_mit_text_command_gesperrt(self):
        assert gesperrt(self.lern_tk(self.KOPF + 'b = tk.Button(f, command="set x 1")\nf.destroy()'))

    def test_button_mit_funktion_geht(self):
        code = self.KOPF + 'DEFINIERE k()\n    AUSGABE "x"\nENDE FUNKTION\nb = tk.Button(f, text="OK", command=k)\nb.pack()\nAUSGABE "ok"\nf.destroy()'
        assert self.lern_tk(code) == ["ok"]
