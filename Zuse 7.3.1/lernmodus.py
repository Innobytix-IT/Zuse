# FILE: lernmodus.py
# Regeln der Lernmodus-Sandbox (safe_mode=True).
#
# Der Lernmodus soll Schueler-Code davon abhalten, aus den erlaubten Modulen
# heraus an das Betriebssystem zu gelangen. Vor Version 7.3.1 reichte dafuer
# z.B. `zufall._os` oder `FORMAT("{0.__class__...}")`.
#
# Die Regeln hier sind bewusst einfach und nachvollziehbar gehalten:
#   1. Namen, die mit "_" beginnen, sind bei Python-Objekten tabu.
#   2. Eine kleine Liste weiterer Namen ist tabu (Tcl-Zugriff, Frames, ...).
#   3. Ein Attribut, dessen Wert ein nicht erlaubtes Modul ist, wird verweigert
#      (z.B. `tkinter.sys`).
#   4. tkinter nimmt an vielen Stellen Text als Tcl-Skript an
#      (`command="..."`, `bind(..., "...")`). Dort sind im Lernmodus nur
#      Funktionen erlaubt, kein Text.
#   5. Formatstrings duerfen keine Attribute aufloesen ("{0.x}").
#
# Das ist eine Sperre fuer den Unterricht, keine Sicherheitsgrenze gegen
# entschlossene Angreifer. Wer fremden Code wirklich isolieren muss, fuehrt
# ihn in einem eigenen Prozess mit eingeschraenkten Rechten aus.

import string
import types
import _string

# Module, die im Lernmodus als Wert auftauchen duerfen.
ERLAUBTE_MODULNAMEN = frozenset({
    'math', 'random', 'time', 'datetime', 'tkinter', 'turtle',
})

# Namen, die auch ohne fuehrenden Unterstrich gefaehrlich sind.
GESPERRTE_NAMEN = frozenset({
    # tkinter: direkter Zugang zum Tcl-Interpreter (Tcl kann "exec")
    'tk', 'Tcl', 'eval', 'evalfile', 'call', 'createcommand', 'send',
    'exprstring', 'exprlong', 'exprdouble', 'exprboolean',
    'getvar', 'setvar', 'unsetvar', 'globalgetvar', 'globalsetvar',
    'globalunsetvar', 'loadtk', 'readprofile', 'createfilehandler',
    'option_add', 'option_readfile',
    # turtle: liest Konfigurationsdateien per eval() bzw. importiert Module
    'config_dict', 'readconfig', 'read_docstringdict', 'write_docstringdict',
    # Frames und Generatoren: Weg zu globals/builtins
    'gi_frame', 'gi_code', 'cr_frame', 'cr_code', 'ag_frame', 'ag_code',
    'f_globals', 'f_locals', 'f_builtins', 'f_back', 'f_code',
    'tb_frame', 'tb_next', 'func_globals',
})

# tkinter-Methoden, die an einer bestimmten Stelle ein Tcl-Skript als Text
# annehmen: Name -> Position des Callback-Arguments.
TK_SKRIPT_METHODEN = {
    'bind': 1, 'bind_all': 1, 'bind_class': 2, 'tag_bind': 2,
    'protocol': 1, 'wm_protocol': 1,
}


def ist_gesperrter_name(name):
    name = str(name)
    return name.startswith('_') or name in GESPERRTE_NAMEN


def ist_erlaubtes_modul(wert):
    if not isinstance(wert, types.ModuleType):
        return True
    name = getattr(wert, '__name__', '')
    return name in ERLAUBTE_MODULNAMEN or name.startswith('tkinter.')


def _ist_tk_aufruf(funktion):
    """True, wenn funktion zu tkinter oder turtle gehoert."""
    modul = getattr(funktion, '__module__', None)
    if modul is None:
        besitzer = getattr(funktion, '__self__', None)
        modul = type(besitzer).__module__ if besitzer is not None else ''
    modul = str(modul or '')
    return modul == 'tkinter' or modul.startswith('tkinter.') or modul == 'turtle'


def _finde_tcl_text(methoden_name, args, kwargs):
    """Gibt den Namen der Stelle zurueck, an der Text als Tcl-Skript landen
    wuerde, sonst None."""
    for key, wert in kwargs.items():
        if str(key).endswith('command') and isinstance(wert, str):
            return key
    for arg in args:
        if isinstance(arg, dict):
            for key, wert in arg.items():
                if str(key).endswith('command') and isinstance(wert, str):
                    return key
    pos = TK_SKRIPT_METHODEN.get(methoden_name)
    if pos is not None:
        if len(args) > pos and isinstance(args[pos], str):
            return methoden_name
        if isinstance(kwargs.get('func'), str):
            return methoden_name
    return None


def pruefe_aufruf(funktion, methoden_name, args, kwargs):
    """Gibt einen Grund zurueck, warum der Aufruf gesperrt ist, sonst None."""
    if not _ist_tk_aufruf(funktion):
        return None
    if methoden_name is None:
        methoden_name = getattr(funktion, '__name__', '')
    return _finde_tcl_text(methoden_name, args, kwargs)


def pruefe_index_zuweisung(objekt, schluessel, wert):
    """widget["command"] = "..." ist ebenfalls ein Tcl-Skript."""
    if not isinstance(wert, str):
        return None
    if str(schluessel).endswith('command') and _ist_tk_aufruf(type(objekt)):
        return str(schluessel)
    return None


class SichererFormatter(string.Formatter):
    """str.format ohne Attributzugriff: "{0}" und "{0[1]}" gehen,
    "{0.__class__}" nicht."""

    def __init__(self, fehler_fabrik):
        super().__init__()
        self._fehler = fehler_fabrik

    def get_field(self, field_name, args, kwargs):
        _erstes, rest = _string.formatter_field_name_split(field_name)
        for ist_attribut, schluessel in rest:
            if ist_attribut or ist_gesperrter_name(schluessel):
                raise self._fehler(str(schluessel))
        return super().get_field(field_name, args, kwargs)


# ─── Zeit- und Groessengrenzen ───────────────────────────────────────────
#
# Drei Arten, ein Programm zum Haengen zu bringen, die Schueler leicht
# (auch versehentlich) schreiben:
#   * Endlosschleifen              → Zeitlimit fuer reine Rechenzeit
#   * 9^9^9, 10^1000000            → Obergrenze fuer die Groesse von Ganzzahlen
#   * [0] * 1000000000, BEREICH(…) → Obergrenze fuer Listen- und Textlaengen
# Die Pruefungen laufen vor der eigentlichen Rechnung, denn eine einzelne
# riesige Python-Operation laesst sich nicht unterbrechen.

import time as _time

STANDARD_ZEITLIMIT = 10.0          # Sekunden Rechenzeit im Lernmodus
MAX_ELEMENTE = 10_000_000          # Laenge von Listen und Texten
MAX_BITS = 1_000_000               # Groesse von Ganzzahlen (~300.000 Ziffern)


def ist_gui_aufruf(funktion):
    """True, wenn ein Aufruf ein Fenster oeffnen oder betreiben kann."""
    if _ist_tk_aufruf(funktion):
        return True
    modul = getattr(funktion, '__module__', None) or type(getattr(funktion, '__self__', None)).__module__
    return str(modul) in ('spielfeld', 'spielfeld_web', 'maler_web')


class Grenzen:
    def __init__(self, zeitlimit, zeit_fehler, groessen_fehler):
        self.zeitlimit = zeitlimit
        self._zeit_fehler = zeit_fehler
        self._groessen_fehler = groessen_fehler
        self.frist = None
        self.gui = False
        self._schritte = 0

    def starte(self):
        self.frist = _time.monotonic() + self.zeitlimit if self.zeitlimit and not self.gui else None

    def schritt(self):
        if self.frist is None:
            return
        self._schritte += 1
        if self._schritte & 0x3F:   # Uhr nur alle 64 Schritte lesen
            return
        if _time.monotonic() > self.frist:
            raise self._zeit_fehler(self.zeitlimit)   # nicht abfangbar, siehe ZuseZeitlimit

    def pausiere(self, dauer):
        """Wartezeit (Eingabe, Debugger) zaehlt nicht als Rechenzeit."""
        if self.frist is not None:
            self.frist += dauer

    def gui_gestartet(self):
        self.gui = True
        self.frist = None

    # Groessen
    def laenge(self, n):
        if n > MAX_ELEMENTE:
            raise self._groessen_fehler(f"{n:,}".replace(",", ".") + " Elemente (erlaubt: 10.000.000)")

    def potenz(self, basis, exponent):
        if (isinstance(basis, int) and isinstance(exponent, int) and not isinstance(basis, bool)
                and exponent > 0 and abs(basis) > 1):
            if abs(basis).bit_length() * exponent > MAX_BITS:
                raise self._groessen_fehler("Zahl mit mehr als 300.000 Stellen")

    def mal(self, a, b):
        if isinstance(a, (str, list)) and isinstance(b, int):
            self.laenge(len(a) * max(b, 0))
        elif isinstance(b, (str, list)) and isinstance(a, int):
            self.laenge(len(b) * max(a, 0))
        elif isinstance(a, int) and isinstance(b, int) and a.bit_length() + b.bit_length() > MAX_BITS:
            raise self._groessen_fehler("Zahl mit mehr als 300.000 Stellen")

    def plus(self, a, b):
        if isinstance(a, (str, list)) and isinstance(b, (str, list)):
            self.laenge(len(a) + len(b))

    def bereich(self, *args):
        try:
            self.laenge(len(range(*[int(a) for a in args])))
        except (TypeError, ValueError, OverflowError):
            pass  # Fehlerhafte Argumente meldet BEREICH selbst
