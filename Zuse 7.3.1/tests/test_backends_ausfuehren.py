# FILE: tests/test_backends_ausfuehren.py
# Echte Ausfuehrungstests fuer die Backends Java, JavaScript und C#:
# Jedes Beispiel und jeder Sprachtest wird uebersetzt, kompiliert, ausgefuehrt
# und seine Ausgabe Zeile fuer Zeile mit `zuse run` verglichen.
#
# Erlaubte Unterschiede: der Wortlaut abgefangener Fehlermeldungen (der
# Interpreter nennt Zeilennummer und Sprache) und Zufallszahlen.
#
# Werkzeuge: javac/java, node, dotnet (SDK). Fehlt eines, werden seine Tests
# uebersprungen. Unter Windows mit eingeschaltetem Smart App Control werden
# C#-Programme nur kompiliert: Windows blockiert das Starten frisch erzeugter,
# unsignierter .dll-Dateien (das ist gewollt und wird nicht umgangen).

import functools
import glob
import os
import re
import shutil
import subprocess
import sys

import pytest

from transpiler import transpile
from builtin_i18n import BUILTIN_TRANSLATIONS

ZUSE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EINGABE = "5\n3\n50\n1\n2\n3\n4\n5\n1\n1\n1\n1\n"
SPRACHE = {"de": "deutsch", "en": "english", "es": "espaniol", "fr": "francais",
           "it": "italiano", "pt": "portugues", "hi": "hindi", "zh": "zhongwen"}
ZUFALLSNAMEN = set(BUILTIN_TRANSLATIONS["ZUFALL"].values()) | set(BUILTIN_TRANSLATIONS["ZUFALL_BEREICH"].values())
ZEILE = re.compile(r"(Zeile|Line|Linea|Ligne|Riga|Linha|पंक्ति|第)\s*\d+")
ZAHL = re.compile(r"-?\d+(\.\d+)?")


# ─── Werkzeuge finden ────────────────────────────────────────────────────

def _finde(name, *kandidaten):
    pfad = shutil.which(name)
    if pfad:
        return pfad
    for k in kandidaten:
        if os.path.exists(k):
            return k
    return None


JAVAC, JAVA = _finde("javac"), _finde("java")
NODE = _finde("node", r"C:\Program Files\nodejs\node.exe")
DOTNET = _finde("dotnet", r"C:\Program Files\dotnet\dotnet.exe")


@functools.lru_cache(maxsize=None)
def _csharp_compiler():
    """(csc.dll, Referenz-DLLs, Laufzeitversion, TFM) des neuesten installierten SDKs oder None."""
    if not DOTNET:
        return None
    try:
        sdks = subprocess.run([DOTNET, "--list-sdks"], capture_output=True, text=True, timeout=60).stdout
        laufzeiten = subprocess.run([DOTNET, "--list-runtimes"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.findall(r"^(\d+)\.(\d+)\.(\d+)\s+\[(.+)\]", sdks, re.M)
    if not m:
        return None
    major, minor, patch, ordner = m[-1]
    csc = os.path.join(ordner, f"{major}.{minor}.{patch}", "Roslyn", "bincore", "csc.dll")
    wurzel = os.path.dirname(ordner)
    refs = sorted(glob.glob(os.path.join(wurzel, "packs", "Microsoft.NETCore.App.Ref", f"{major}.*",
                                         "ref", f"net{major}.0", "*.dll")))
    rt = re.findall(r"^Microsoft\.NETCore\.App (%s\.\d+\.\d+)" % major, laufzeiten, re.M)
    if not (os.path.exists(csc) and refs and rt):
        return None
    return csc, tuple(refs), rt[-1], f"net{major}.0"


def _smart_app_control_an():
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\CI\Policy") as k:
            return winreg.QueryValueEx(k, "VerifiedAndReputablePolicyState")[0] == 1
    except OSError:
        return False


# ─── Uebersetzen, kompilieren, ausfuehren ────────────────────────────────

def _baue(backend, zuse_code, sprache, ordner, mit_bibliothek=True):
    """Gibt den Befehl zum Ausfuehren zurueck (oder None, wenn nur kompiliert werden darf)."""
    code = transpile(zuse_code, sprache, backend, include_stdlib=mit_bibliothek, base_dir=ZUSE_DIR)["code"]
    if backend == "java":
        quelle = os.path.join(ordner, "ZuseProgramm.java")
        open(quelle, "w", encoding="utf-8").write(code)
        c = subprocess.run([JAVAC, "-encoding", "UTF-8", "-nowarn", "-d", ordner, quelle],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert c.returncode == 0, "javac-Fehler:\n" + c.stderr[:3000]
        return [JAVA, "-Dfile.encoding=UTF-8", "-cp", ordner, "ZuseProgramm"]
    if backend == "javascript":
        quelle = os.path.join(ordner, "programm.js")
        open(quelle, "w", encoding="utf-8").write(code)
        c = subprocess.run([NODE, "--check", quelle], capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert c.returncode == 0, "Syntaxfehler:\n" + c.stderr[:3000]
        return [NODE, quelle]
    if backend == "csharp":
        csc, refs, laufzeit, tfm = _csharp_compiler()
        quelle = os.path.join(ordner, "ZuseProgramm.cs")
        dll = os.path.join(ordner, "ZuseProgramm.dll")
        open(quelle, "w", encoding="utf-8").write(code)
        c = subprocess.run([DOTNET, csc, "-nologo", "-langversion:latest", "-target:exe", "-out:" + dll]
                           + ["-r:" + r for r in refs] + [quelle],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert c.returncode == 0, "csc-Fehler:\n" + (c.stdout + c.stderr)[:3000]
        with open(os.path.join(ordner, "ZuseProgramm.runtimeconfig.json"), "w") as f:
            f.write('{"runtimeOptions":{"tfm":"%s","framework":{"name":"Microsoft.NETCore.App","version":"%s"}}}'
                    % (tfm, laufzeit))
        if _smart_app_control_an():
            return None
        return [DOTNET, dll]
    raise ValueError(backend)


def _verfuegbar(backend):
    if backend == "java":
        return JAVAC is not None and JAVA is not None
    if backend == "javascript":
        return NODE is not None
    if backend == "csharp":
        return _csharp_compiler() is not None
    return False


BACKENDS = ["java", "javascript", "csharp"]
GRUND = {"java": "javac/java nicht installiert", "javascript": "node nicht installiert",
         "csharp": ".NET-SDK nicht installiert"}


def _programme():
    progs = [(f, "deutsch") for f in sorted(glob.glob(os.path.join(ZUSE_DIR, "beispiele", "*.zuse")))]
    progs += [(f, SPRACHE[os.path.basename(f)[:2]])
              for f in sorted(glob.glob(os.path.join(ZUSE_DIR, "sprach_tests", "*.zuse")))]
    return progs


def _gleich(soll, ist, nutzt_zufall):
    if soll == ist:
        return True
    if ZEILE.search(soll) and soll.split(":")[0] == ist.split(":")[0]:
        return True  # abgefangene Fehlermeldung, anders formuliert
    return nutzt_zufall and ZAHL.sub("#", soll) == ZAHL.sub("#", ist)


@functools.lru_cache(maxsize=None)
def _soll_ausgabe(datei, sprache):
    r = subprocess.run([sys.executable, os.path.join(ZUSE_DIR, "zuse_cli.py"), "run", datei, "--sprache", sprache],
                       input=EINGABE, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=60, cwd=ZUSE_DIR)
    return r.stdout


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("datei,sprache", _programme(), ids=lambda x: os.path.basename(str(x)))
def test_programm_gibt_dasselbe_aus(backend, datei, sprache, tmp_path):
    if not _verfuegbar(backend):
        pytest.skip(GRUND[backend])
    code = open(datei, encoding="utf-8").read()
    lauf = _baue(backend, code, sprache, str(tmp_path))
    if lauf is None:
        return  # kompiliert; Starten verhindert Smart App Control
    ist = subprocess.run(lauf, input=EINGABE, capture_output=True, text=True, encoding="utf-8",
                         errors="replace", timeout=60, cwd=str(tmp_path))
    assert ist.returncode == 0, ist.stderr[-2000:]
    if "zahlenraten" in datei:
        return  # Zufallszahl bestimmt den Ablauf; Kompilieren und Durchlaufen genuegt

    a, b = _soll_ausgabe(datei, sprache).splitlines(), ist.stdout.splitlines()
    nutzt_zufall = any(n in code for n in ZUFALLSNAMEN)
    assert len(a) == len(b), f"Zeilenzahl: soll {len(a)}, ist {len(b)}\n--- ist ---\n" + ist.stdout[-1500:]
    for nr, (x, y) in enumerate(zip(a, b), 1):
        assert _gleich(x, y, nutzt_zufall), f"Zeile {nr}:\n  soll: {x!r}\n  ist : {y!r}"


SONDERFAELLE = [
    # (Name, Zuse-Code, erwartete Ausgabe)
    ("ganzzahl_bleibt_ganz", "AUSGABE 2 + 3\nAUSGABE 7 / 2\nAUSGABE 2 ^ 10\nAUSGABE -7 % 3\nAUSGABE 15.0",
     ["5", "3.5", "1024", "2", "15.0"]),
    ("eins_gleich_eins_komma_null", "AUSGABE 1 == 1.0", ["True"]),
    ("listen_darstellung", 'AUSGABE [1, "a", wahr, NICHTS, 2.5]', ["[1, 'a', True, None, 2.5]"]),
    ("dict_reihenfolge", 'd = {"z": 1, "a": 2}\nd["m"] = 3\nAUSGABE d', ["{'z': 1, 'a': 2, 'm': 3}"]),
    ("negativer_index", "l = [1, 2, 3]\nAUSGABE l[-1]\nAUSGABE l[1:]", ["3", "[2, 3]"]),
    ("variable_nach_block_sichtbar", "WENN wahr DANN\n    y = 5\nENDE WENN\nAUSGABE y", ["5"]),
    ("lambda_mit_lokaler_variable",
     "DEFINIERE mal(f):\n    ERGEBNIS IST UMWANDELN([1, 2], AKTION(x): x * f)\nENDE FUNKTION\nAUSGABE mal(3)", ["[3, 6]"]),
    ("standardwerte_und_schluesselwort",
     'DEFINIERE g(n, gruss="Hallo"):\n    ERGEBNIS IST gruss + " " + n\nENDE FUNKTION\nAUSGABE g("A")\nAUSGABE g("B", gruss="Hi")',
     ["Hallo A", "Hi B"]),
    ("versuche_abbruch",
     "FÜR i IN [1, 2, 3] MACHE\n    VERSUCHE\n        WENN i == 2 DANN\n            ABBRUCH\n        ENDE WENN\n        AUSGABE i\n    FANGE f\n        AUSGABE 0\n    ENDE VERSUCHE\nENDE SCHLEIFE",
     ["1"]),
    ("escape", 'AUSGABE "C:\\\\neu"', ["C:\\neu"]),
    ("format", 'AUSGABE FORMAT("{:.2f} | {:>4} | {}", 3.14159, 7, "x")', ["3.14 |    7 | x"]),
    ("schluesselwoerter_als_namen", "new = 1\nclass = 2\nlet = 3\nAUSGABE new + class + let", ["6"]),
    ("sortieren_stabil",
     'l = [[2, "b"], [1, "x"], [2, "a"], [1, "y"]]\nAUSGABE SORTIEREN(l, schluessel=AKTION(e): e[0])',
     ["[[1, 'x'], [1, 'y'], [2, 'b'], [2, 'a']]"]),
    ("unterklasse_ohne_eltern_aufruf",
     'KLASSE A\n    DEFINIERE ERSTELLE(x)\n        MEIN.x = x\n    ENDE FUNKTION\nENDE KLASSE\n'
     'KLASSE B(A)\n    DEFINIERE ERSTELLE()\n        MEIN.y = 1\n    ENDE FUNKTION\nENDE KLASSE\n'
     'b = B()\nAUSGABE b.y\nVERSUCHE\n    AUSGABE b.x\nFANGE f\n    AUSGABE "kein x"\nENDE VERSUCHE',
     ["1", "kein x"]),
    ("grosse_ganzzahl", "AUSGABE 2 ^ 40 + 1", ["1099511627777"]),
    ("text_mit_umlauten", 'AUSGABE LAENGE("Grüße")\nAUSGABE "Grüße"[2]', ["5", "ü"]),
]


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("name,code,erwartet", SONDERFAELLE, ids=[f[0] for f in SONDERFAELLE])
def test_sonderfaelle(backend, name, code, erwartet, tmp_path):
    if not _verfuegbar(backend):
        pytest.skip(GRUND[backend])
    from tests.conftest import zuse_ausfuehren
    assert zuse_ausfuehren(code) == erwartet, "Interpreter weicht ab - Testfall pruefen"
    lauf = _baue(backend, code, "deutsch", str(tmp_path), mit_bibliothek=False)
    if lauf is None:
        return
    r = subprocess.run(lauf, capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=str(tmp_path))
    assert r.stdout.splitlines() == erwartet, r.stderr[-1500:]
