# FILE: backends/java_backend.py
# Zuse → Java 11+ Transpiler (neu aufgebaut am 01.01.2027)
#
# Grundidee: Zuse ist dynamisch typisiert. Jeder Wert ist in Java ein Object;
# Rechnen, Vergleichen, Ausgabe, Indizes und Methodenaufrufe laufen ueber die
# eingebettete Laufzeit (backends/java_runtime.py), die Pythons Regeln
# nachbildet - so gibt das uebersetzte Programm dasselbe aus wie `zuse run`.
#
# Wichtige Entscheidungen:
#   * Variablen der obersten Ebene werden statische Felder (wie globale
#     Variablen in Zuse, lesbar aus allen Funktionen).
#   * Lokale Variablen werden am Anfang der Funktion deklariert, weil sie in
#     Zuse nach einem WENN/SOLANGE-Block weiter sichtbar sind.
#   * return/break/continue werden als `if (true) ...;` erzeugt, damit Java
#     nachfolgenden Code nicht als "unreachable" ablehnt.
#   * Lambdas bekommen ihre Parameter als Array. Verwendete lokale Variablen
#     werden beim Erzeugen kopiert (Java verlangt "effectively final").
#   * Eigene Klassen erben von _Obj; Attribute liegen in einer Map, Methoden
#     werden zur Laufzeit per Namen gefunden (Polymorphie wie in Zuse).
#
# Bekannte Grenzen: und/oder liefern wahr/falsch (nicht den Operanden);
# Grafik (Maler, Fenster, Spielfeld) wird nur protokolliert; Lambdas sehen
# spaetere Aenderungen lokaler Variablen nicht.

from backends.base_backend import (BaseBackend, TranspilerError, KONSTRUKTOR_NAMEN,
                                   ist_eltern_konstruktor_aufruf)
from backends.java_runtime import JAVA_LAUFZEIT
from builtin_i18n import (resolve_maler_method, resolve_color, resolve_fenster_method,
                          MALER_KLASSEN, FENSTER_KLASSEN, GLOBAL_FUNC_MAP,
                          get_builtin_aliases, get_methoden_map, get_module_aliases, LANG_TO_ISO)

JAVA_RESERVIERT = {
    'abstract', 'assert', 'boolean', 'break', 'byte', 'case', 'catch', 'char', 'class', 'const',
    'continue', 'default', 'do', 'double', 'else', 'enum', 'extends', 'final', 'finally', 'float',
    'for', 'goto', 'if', 'implements', 'import', 'instanceof', 'int', 'interface', 'long', 'native',
    'new', 'package', 'private', 'protected', 'public', 'return', 'short', 'static', 'strictfp',
    'super', 'switch', 'synchronized', 'this', 'throw', 'throws', 'transient', 'try', 'void',
    'volatile', 'while', 'true', 'false', 'null', 'var', 'record', 'yield', 'sealed', 'permits',
    # Namen, die in der erzeugten Datei schon belegt sind
    'args', 'main', 'System', 'Math', 'String', 'Object', 'List', 'Map', 'Set', 'Arrays', 'Objects',
    'Collections', 'Collection', 'ArrayList', 'HashMap', 'LinkedHashMap', 'HashSet', 'Random',
    'Scanner', 'StringJoiner', 'Locale', 'Long', 'Double', 'Boolean', 'Integer', 'Character',
    'Thread', 'Exception', 'RuntimeException', 'ZuseProgramm',
    # Methoden von java.lang.Object
    'toString', 'equals', 'hashCode', 'getClass', 'notify', 'notifyAll', 'wait', 'finalize', 'clone',
}

# Builtin-Namen aller Sprachen → deutscher Originalname
BUILTIN_ALIASES = {}
for _sprache in LANG_TO_ISO:
    BUILTIN_ALIASES.update(get_builtin_aliases(_sprache))

# Listen-/Textmethoden aller Sprachen → Python-Methodenname
METHODEN_ALIASES = {}
for _sprache in LANG_TO_ISO:
    METHODEN_ALIASES.update(get_methoden_map(_sprache))

# Modulnamen aller Sprachen → deutscher Modulname
MODUL_ALIASES = {}
for _sprache in LANG_TO_ISO:
    MODUL_ALIASES.update(get_module_aliases(_sprache))
MODUL_ALIASES.update({'math': 'mathe', 'random': 'zufall', 'time': 'zeit', 'datetime': 'datum'})

ZUSE_BIBLIOTHEKEN = {'deutsch', 'english', 'espaniol', 'espanol', 'francais', 'italiano',
                     'portugues', 'hindi', 'zhongwen'}

# Parameternamen der Builtins, damit Schluesselwort-Argumente an die richtige Stelle kommen
BUILTIN_PARAMETER = {
    'SORTIEREN': ['x', 'schluessel'], 'RUNDEN': ['x', 'n'], 'TEILE': ['x', 'trenner'],
    'VERBINDE': ['liste', 'trenner'], 'LOGARITHMUS': ['x', 'basis'],
    'LESE_DATEI': ['pfad', 'kodierung'], 'LESE_ZEILEN': ['pfad', 'kodierung'],
    'SCHREIBE_DATEI': ['pfad', 'inhalt', 'kodierung'], 'ERGAENZE_DATEI': ['pfad', 'inhalt', 'kodierung'],
}

# Builtins, die die Laufzeit als _b_NAME anbietet
LAUFZEIT_BUILTINS = {
    'str', 'int', 'float', 'len', 'typ', 'liste', 'dict', 'BEREICH', 'FORMAT', 'WURZEL', 'SINUS',
    'COSINUS', 'TANGENS', 'RUNDEN', 'ABSOLUT', 'POTENZ', 'LOGARITHMUS', 'MINIMUM', 'MAXIMUM',
    'SUMME', 'BODEN', 'DECKE', 'ZUFALL', 'ZUFALL_BEREICH', 'GROSSBUCHSTABEN', 'KLEINBUCHSTABEN',
    'ERSETZE', 'TEILE', 'TRIMME', 'ENTHAELT', 'LAENGE', 'FINDE', 'BEGINNT_MIT', 'ENDET_MIT',
    'VERBINDE', 'SORTIEREN', 'FILTERN', 'UMWANDELN', 'UMKEHREN', 'FLACH', 'EINDEUTIG',
    'AUFZAEHLEN', 'KOMBINIEREN', 'ANHAENGEN', 'BEREICH_LISTE', 'LESE_DATEI', 'SCHREIBE_DATEI',
    'ERGAENZE_DATEI', 'EXISTIERT', 'LESE_ZEILEN', 'LOESCHE_DATEI', 'IST_ZAHL', 'IST_TEXT',
    'IST_LISTE', 'IST_DICT', 'IST_BOOL', 'IST_NICHTS', 'ALS_ZAHL', 'ALS_TEXT', 'ALLE',
    'IRGENDEIN', 'ZEICHENCODE', 'ZEICHEN', 'HEX', 'BIN', 'OKT',
}

MALER_STUB = {'forward', 'backward', 'left', 'right', 'penup', 'pendown', 'color', 'pensize',
              'circle', 'speed', 'done'}
FENSTER_STUB = {'new_canvas', 'press_key', 'after_time', 'set_title', 'close', 'run'}


def jname(name):
    """Zuse-Name → gueltiger Java-Bezeichner."""
    return name + "_" if name in JAVA_RESERVIERT else name


def java_text(s):
    """Python-String → Java-Stringliteral."""
    aus = ['"']
    for c in s:
        if c == '\\': aus.append('\\\\')
        elif c == '"': aus.append('\\"')
        elif c == '\n': aus.append('\\n')
        elif c == '\t': aus.append('\\t')
        elif c == '\r': aus.append('\\r')
        elif ord(c) < 32: aus.append('\\u%04x' % ord(c))
        else: aus.append(c)
    aus.append('"')
    return "".join(aus)


def zuse_text(raw):
    """Inhalt eines Zuse-Stringliterals (mit Anfuehrungszeichen) → Python-String.
    Erkannt werden \\n, \\t, \\" und \\\\; andere Backslashes bleiben stehen."""
    inhalt = raw[1:-1]
    aus, i = [], 0
    while i < len(inhalt):
        c = inhalt[i]
        if c == '\\' and i + 1 < len(inhalt):
            ersatz = {'n': '\n', 't': '\t', '"': '"', '\\': '\\'}.get(inhalt[i + 1])
            if ersatz is not None:
                aus.append(ersatz)
                i += 2
                continue
        aus.append(c)
        i += 1
    return "".join(aus)


def unterbloecke(stmt):
    """Alle Anweisungsbloecke innerhalb einer Kontrollstruktur."""
    t = stmt.get('type')
    if t == 'WENN_ANWEISUNG':
        for _, block in stmt['faelle']:
            yield block
        if stmt.get('sonst_koerper'):
            yield stmt['sonst_koerper']
    elif t in ('SCHLEIFE_SOLANGE', 'SCHLEIFE_FÜR'):
        yield stmt['koerper']
    elif t == 'VERSUCHE_ANWEISUNG':
        yield stmt['versuche_block']
        yield stmt['fange_block']
    elif t == 'WAEHLE_ANWEISUNG':
        for fall in stmt['faelle']:
            yield fall['block']
        if stmt.get('sonst_block'):
            yield stmt['sonst_block']


def alle_anweisungen(stmts):
    """Alle Anweisungen rekursiv, ohne in Funktions-/Klassendefinitionen abzusteigen."""
    for s in stmts:
        yield s
        if s.get('type') in ('FUNKTIONS_DEFINITION', 'KLASSEN_DEFINITION'):
            continue
        for block in unterbloecke(s):
            yield from alle_anweisungen(block)


def zugewiesene_namen(stmts):
    namen = []

    def neu(n):
        if n and n not in namen:
            namen.append(n)
    for s in alle_anweisungen(stmts):
        t = s.get('type')
        if t == 'ZUWEISUNG' and s['ziel']['type'] == 'VARIABLE':
            neu(s['ziel']['name'])
        elif t == 'MEHRFACH_ZUWEISUNG':
            for z in s['ziele']:
                if z['type'] == 'VARIABLE':
                    neu(z['name'])
        elif t == 'SCHLEIFE_FÜR':
            neu(s['variable'])
        elif t == 'VERSUCHE_ANWEISUNG':
            neu(s.get('fehler_var'))
        elif t == 'IMPORT_ANWEISUNG' and s['modul'] not in ZUSE_BIBLIOTHEKEN:
            neu(s['alias'])
    return namen


def globale_deklarationen(stmts):
    return {s['name'] for s in alle_anweisungen(stmts) if s.get('type') == 'GLOBAL_ANWEISUNG'}


def typen_fuer(stmts, namen):
    """Variablen, denen nur Maler()/Fenster() zugewiesen wird, bekommen den
    passenden Java-Typ; dann laufen ihre Methoden direkt statt ueber die Laufzeitsuche."""
    arten = {}
    for s in alle_anweisungen(stmts):
        ziele = []
        if s.get('type') == 'ZUWEISUNG' and s['ziel']['type'] == 'VARIABLE':
            ziele = [(s['ziel']['name'], s['wert'])]
        elif s.get('type') == 'MEHRFACH_ZUWEISUNG':
            ziele = [(z['name'], None) for z in s['ziele'] if z['type'] == 'VARIABLE']
        elif s.get('type') == 'SCHLEIFE_FÜR':
            ziele = [(s['variable'], None)]
        elif s.get('type') == 'VERSUCHE_ANWEISUNG' and s.get('fehler_var'):
            ziele = [(s['fehler_var'], None)]
        elif s.get('type') == 'IMPORT_ANWEISUNG':
            ziele = [(s['alias'], None)]
        for name, wert in ziele:
            art = None
            if wert and wert.get('type') == 'FUNKTIONS_AUFRUF':
                if wert['name'] in MALER_KLASSEN:
                    art = '_ZuseMaler'
                elif wert['name'] in FENSTER_KLASSEN:
                    art = '_ZuseFenster'
            arten.setdefault(name, set()).add(art)
    return {n: next(iter(a)) for n, a in arten.items() if n in namen and len(a) == 1 and None not in a}


class _Bereich:
    """Sichtbarkeitsbereich beim Erzeugen: main, Funktion, Methode oder Konstruktor."""
    def __init__(self, art, lokale=(), parameter=(), klasse=None, typen=None):
        self.art = art
        self.lokale = set(lokale)
        self.parameter = list(parameter)
        self.klasse = klasse
        self.typen = typen or {}

    def ist_lokal(self, name):
        return name in self.lokale or name in self.parameter


class JavaBackend(BaseBackend):
    LANGUAGE_NAME = "Java 11+"
    FILE_EXTENSION = ".java"

    def __init__(self):
        super().__init__()
        self._class_name = "ZuseProgramm"

    # ─── Syntax-Haken: das C#-Backend erbt alles und ueberschreibt nur diese ──

    OBJ = "Object"
    SUPER = "super"
    LAMBDA_KOPIERT_LOKALE = True    # Java: erfasste lokale Variablen muessen kopiert werden

    def _jn(self, name):
        return jname(name)

    def _feld(self, name):
        """Java-Name einer globalen Variable (statisches Feld)."""
        return self._jn(name)

    def _vname(self, name):
        return self._jn(name) if self._bereich.ist_lokal(name) else self._feld(name)

    def _null(self):
        return f"({self.OBJ}) null"

    def _fn(self, param, rumpf):
        return f"(_Fn) ({param}) -> {rumpf}"

    def _foreach(self, var, quelle):
        return f"for ({self.OBJ} {var} : {quelle}) {{"

    def _println(self, code):
        return f"System.out.println({code});"

    def _klassen_kopf(self, name, basis):
        return f"static class {name} extends {basis} {{"

    def _ctor_oeffnen(self, sicht, name, params_code, init):
        self._emit(f"{sicht} {name}({params_code}) {{")
        if init:
            self._emit(f"    {init};")

    def _ctor_einzeilig(self, sicht, name, params_code, init):
        return f"{sicht} {name}({params_code}) {{ {init}; }}"

    UEBERLADUNGEN = True            # JS: nur ein Konstruktor/eine Funktion je Name

    def _ganzzahl(self, v):
        return f"{v}L"

    def _param_liste(self, params, defaults=None):
        return ", ".join(f"{self.OBJ} {self._jn(p)}" for p in params)

    def _lokal_decl(self, typ, name):
        return f"{typ} {name} = null;"

    def _feld_decl(self, typ, name):
        return f"static {typ} {name} = null;"

    def _funktions_kopf(self, name, params_code):
        return f"static {self.OBJ} {name}({params_code}) {{"

    def _methoden_kopf(self, name, params_code):
        return f"public {self.OBJ} {name}({params_code}) {{"

    def _wert_decl(self, name, code):
        return f"{self.OBJ} {name} = {code};"

    def _array_decl(self, name, quelle):
        return f"{self.OBJ}[] {name} = {quelle};"

    def _array(self, teile):
        return f"new {self.OBJ}[]{{" + ", ".join(teile) + "}"

    def _catch(self, var):
        return f"}} catch (Exception {var}) {{"

    def _cast(self, typ, code):
        return f"({typ}) {code}"

    def _klassen_reihenfolge(self):
        return list(self._klassen.values())

    def _emit_kopf(self):
        self._emit_raw("// Generiert von Zuse Transpiler")
        self._emit_raw("// Java 11+ - Kompilieren mit: javac ZuseProgramm.java")
        self._emit_raw("// Ausführen mit: java ZuseProgramm")
        self._emit_raw("")
        self._emit_raw("import java.util.*;")
        self._emit_raw("")
        self._emit_raw('@SuppressWarnings({"unchecked", "rawtypes"})')
        self._emit_raw(f"public class {self._class_name} {{")
        self._indent_level = 1
        self._emit_laufzeit()

    def _emit_main(self, body):
        self._emit("public static void main(String[] args) {")
        self._indent_level += 1
        self._emit("_start();")
        self._emit("try {")
        self._indent_level += 1
        self._gen_block(body)
        self._indent_level -= 1
        self._emit("} catch (StackOverflowError _f) {")
        self._emit('    System.out.println("Laufzeitfehler: " + _fehlertext(_f));')
        self._emit("} catch (RuntimeException _f) {")
        self._emit('    System.out.println("Laufzeitfehler: " + _fehlertext(_f));')
        self._emit("}")
        self._indent_level -= 1
        self._emit("}")
        self._indent_level = 0
        self._emit_raw("}")

    # ─── Einstieg ───────────────────────────────────────────────────────────

    def generate(self, ast):
        self._indent_level = 0
        self._lines = []
        self._klassen_namen = self._sammle_klassen(ast)
        self._zaehler = 0
        self._lambdas = []          # Stapel offener Lambdas
        self._try_tiefe = 0

        body = ast['body']
        self._klassen = {}
        self._funktionen = {}
        for s in alle_anweisungen(body):
            if s.get('type') == 'KLASSEN_DEFINITION':
                self._klassen[s['name']] = s
            elif s.get('type') == 'FUNKTIONS_DEFINITION':
                self._funktionen[s['name']] = s
        koerper = [f['body'] for f in self._funktionen.values()]
        koerper += [m['body'] for k in self._klassen.values() for m in k['methoden']]
        for b in koerper:
            for s in alle_anweisungen(b):
                if s.get('type') in ('FUNKTIONS_DEFINITION', 'KLASSEN_DEFINITION'):
                    raise TranspilerError("Java-Backend: Funktionen oder Klassen innerhalb von "
                                          "Funktionen werden nicht unterstuetzt.")

        # Globale Variablen: oben zugewiesen oder per GLOBAL in Funktionen/Methoden deklariert
        self._globale = list(zugewiesene_namen(body))
        for b in koerper:
            for n in sorted(globale_deklarationen(b)):
                if n not in self._globale:
                    self._globale.append(n)
        self._haupt_typen = typen_fuer(body, self._globale)
        self._bereich = _Bereich('main', typen=self._haupt_typen)

        self._emit_kopf()

        if self._globale:
            self._emit("// Globale Variablen")
            for n in self._globale:
                self._emit(self._feld_decl(self._haupt_typen.get(n, self.OBJ), self._feld(n)))
            self._emit()

        for k in self._klassen_reihenfolge():
            self._gen_klasse(k)
        for f in self._funktionen.values():
            self._gen_funktion(f)

        self._emit_main(body)
        return "\n".join(self._lines)

    def _emit_laufzeit(self):
        reserviert = ", ".join(java_text(w) for w in sorted(JAVA_RESERVIERT))
        methoden = " ".join(f"_METHODEN.put({java_text(k)}, {java_text(v)});"
                            for k, v in sorted(METHODEN_ALIASES.items()))
        text = JAVA_LAUFZEIT.replace("__RESERVIERT__", reserviert).replace("__METHODEN__", methoden)
        for zeile in text.strip("\n").split("\n"):
            if zeile:
                self._emit(zeile)
            else:
                self._emit_raw("")
        self._emit()

    def _neu(self, praefix):
        self._zaehler += 1
        return f"{praefix}{self._zaehler}"

    # ─── Funktionen ─────────────────────────────────────────────────────────

    def _lokale_fuer(self, body, parameter):
        glob = globale_deklarationen(body)
        return [n for n in zugewiesene_namen(body) if n not in parameter and n not in glob]

    def _deklariere_lokale(self, lokale):
        for n in lokale:
            self._emit(self._lokal_decl(self._bereich.typen.get(n, self.OBJ), self._jn(n)))

    def _mit_bereich(self, bereich, erzeuge):
        alt = self._bereich
        self._bereich = bereich
        try:
            erzeuge()
        finally:
            self._bereich = alt

    def _standard_ueberladungen(self, kopf, params, defaults, aufruf, zeile=None):
        """Fuer Parameter mit Standardwert: kuerzere Signaturen, die die volle aufrufen."""
        if not self.UEBERLADUNGEN:
            return
        for k in range(1, len(params) + 1):
            weg = params[len(params) - k:]
            if not all(p in defaults for p in weg):
                break
            kurz = params[:len(params) - k]
            werte = []
            self._mit_bereich(_Bereich('function', parameter=kurz),
                              lambda: werte.extend(self._gen_expr(defaults[p]) for p in weg))
            argumente = ", ".join([self._jn(p) for p in kurz] + werte)
            if zeile:
                self._emit(zeile(self._param_liste(kurz), argumente))
            else:
                self._emit(f"{kopf}({self._param_liste(kurz)}) {{ {aufruf(argumente)} }}")

    def _gen_rumpf(self, bereich, body, lokale, vorspann=None):
        def erzeuge():
            if vorspann:
                vorspann()
            self._deklariere_lokale(lokale)
            self._gen_block(body)
        self._mit_bereich(bereich, erzeuge)

    def _gen_funktion(self, node):
        name, params = self._jn(node['name']), node['parameter']
        lokale = self._lokale_fuer(node['body'], params)
        bereich = _Bereich('function', lokale, params, typen=typen_fuer(node['body'], lokale))
        self._emit(self._funktions_kopf(name, self._param_liste(params, node.get('defaults'))))
        self._indent_level += 1
        self._gen_rumpf(bereich, node['body'], lokale)
        self._emit("return null;")
        self._indent_level -= 1
        self._emit("}")
        self._standard_ueberladungen(f"static {self.OBJ} {name}", params, node.get('defaults') or {},
                                     lambda a: f"return {name}({a});")
        self._emit()

    # ─── Klassen ────────────────────────────────────────────────────────────

    @staticmethod
    def _konstruktor(klasse):
        for m in klasse['methoden']:
            if m['name'] in KONSTRUKTOR_NAMEN:
                return m
        return None

    def _eltern(self, klasse):
        p = klasse.get('elternklasse')
        return self._klassen.get(p) if p else None

    def _wirksamer_konstruktor(self, klasse, tiefe=0):
        """(parameter, defaults) des Konstruktors, der bei Klasse(...) laeuft."""
        if tiefe > 50:
            raise TranspilerError(f"Zirkulaere Vererbung bei Klasse '{klasse['name']}'")
        k = self._konstruktor(klasse)
        if k:
            return k['parameter'], k.get('defaults') or {}
        eltern = self._eltern(klasse)
        return self._wirksamer_konstruktor(eltern, tiefe + 1) if eltern else ([], {})

    def _gen_klasse(self, node):
        name = self._jn(node['name'])
        eltern = self._eltern(node)
        self._klasse_aktuell = node
        basis = self._jn(eltern['name']) if eltern else "_Obj"
        self._emit(self._klassen_kopf(name, basis))
        self._indent_level += 1

        k = self._konstruktor(node)
        params, defaults = self._wirksamer_konstruktor(node)
        if k:
            self._gen_konstruktor(node, k)
            self._standard_ueberladungen(None, params, defaults, None,
                                         lambda p, a: self._ctor_einzeilig("public", name, p, f"this({a})"))
        elif params:
            # Keine eigene ERSTELLE-Methode: die der Elternklasse gilt (wie im Interpreter)
            weiter = ", ".join(self._jn(p) for p in params)
            zeile = self._ctor_einzeilig("public", name, self._param_liste(params, defaults), f"{self.SUPER}({weiter})")
            if zeile:
                self._emit(zeile)
            self._standard_ueberladungen(None, params, defaults, None,
                                         lambda p, a: self._ctor_einzeilig("public", name, p, f"{self.SUPER}({a})"))
        if any(p not in defaults for p in params):
            # Damit Unterklassen ohne ELTERN.ERSTELLE(...) kompilieren
            zeile = self._ctor_einzeilig("protected", name, "", f"{self.SUPER}()")
            if zeile:
                self._emit(zeile)

        for m in node['methoden']:
            if m['name'] not in KONSTRUKTOR_NAMEN:
                self._gen_methode(node, m)
        self._indent_level -= 1
        self._emit("}")
        self._emit()

    def _gen_konstruktor(self, klasse, k):
        name, params = self._jn(klasse['name']), k['parameter']
        body = list(k['body'] or [])
        lokale = self._lokale_fuer(body, params)
        bereich = _Bereich('ctor', lokale, params, klasse, typen_fuer(body, lokale))
        init = None
        if body and ist_eltern_konstruktor_aufruf(body[0]):
            erster = body.pop(0)
            eltern = self._eltern(klasse)
            ep, ed = self._wirksamer_konstruktor(eltern) if eltern else (None, None)
            argumente = []
            self._mit_bereich(bereich, lambda: argumente.append(self._argumente(erster, ep, ed, 'ELTERN.ERSTELLE')))
            init = f"{self.SUPER}({argumente[0]})"
        self._ctor_oeffnen("public", name, self._param_liste(params, k.get('defaults')), init)
        self._indent_level += 1
        self._gen_rumpf(bereich, body, lokale)
        self._indent_level -= 1
        self._emit("}")

    def _gen_methode(self, klasse, m):
        name, params = self._jn(m['name']), m['parameter']
        lokale = self._lokale_fuer(m['body'], params)
        bereich = _Bereich('method', lokale, params, klasse, typen_fuer(m['body'], lokale))
        self._emit(self._methoden_kopf(name, self._param_liste(params, m.get('defaults'))))
        self._indent_level += 1
        self._gen_rumpf(bereich, m['body'], lokale)
        self._emit("return null;")
        self._indent_level -= 1
        self._emit("}")
        self._standard_ueberladungen(f"public {self.OBJ} {name}", params, m.get('defaults') or {},
                                     lambda a: f"return {name}({a});")

    # ─── Anweisungen ────────────────────────────────────────────────────────

    def visit_FUNKTIONS_DEFINITION(self, node):
        pass  # bereits als statische Methode erzeugt

    def visit_KLASSEN_DEFINITION(self, node):
        pass  # bereits als innere Klasse erzeugt

    def generic_visit(self, node):
        t = node.get('type')
        if t == 'VARIABLE' and node.get('name') == 'PASS':
            return
        code = self._gen_expr(node)
        if t in ('FUNKTIONS_AUFRUF', 'METHODEN_AUFRUF', 'EINGABE_AUFRUF'):
            self._emit(code + ";")
        else:
            self._emit(f"_ignoriere({code});")

    def _typ_von(self, name):
        if self._bereich.ist_lokal(name):
            return self._bereich.typen.get(name)
        if name in self._globale:
            return self._haupt_typen.get(name)
        return None

    def _zuweisen(self, ziel, wert_code):
        t = ziel['type']
        if t == 'VARIABLE':
            name = ziel['name']
            if any(name in r['parameter'] for r in self._lambdas) or (self._lambdas and self._bereich.ist_lokal(name)):
                raise TranspilerError("Java-Backend: Zuweisung innerhalb eines Lambdas nicht moeglich.")
            typ = self._typ_von(name)
            if typ and not wert_code.startswith(f"new {typ}"):
                wert_code = self._cast(typ, wert_code)
            self._emit(f"{self._vname(name)} = {wert_code};")
        elif t == 'ATTRIBUT_ZUGRIFF':
            self._emit(f"_set({self._gen_expr(ziel['objekt'])}, {java_text(ziel['attribut'])}, {wert_code});")
        elif t == 'INDEX_ZUGRIFF':
            self._emit(f"_setIdx({self._gen_expr(ziel['objekt'])}, {self._gen_expr(ziel['index'])}, {wert_code});")
        else:
            raise TranspilerError(f"Java-Backend: Zuweisung an '{t}' nicht moeglich.")

    def _gen_assignment(self, node):
        self._zuweisen(node['ziel'], self._gen_expr(node['wert']))

    def _gen_multi_assignment(self, node):
        ziele, werte = node['ziele'], node['werte']
        tmp = self._neu("_t")
        if len(werte) == 1 and len(ziele) > 1:
            quelle = f"_entpacke({self._gen_expr(werte[0])}, {len(ziele)})"
        elif len(werte) == len(ziele):
            quelle = self._array([self._gen_expr(w) for w in werte])
        else:
            raise TranspilerError(f"Mehrfachzuweisung: {len(ziele)} Ziele, aber {len(werte)} Werte")
        self._emit("{")
        self._indent_level += 1
        self._emit(self._array_decl(tmp, quelle))
        for i, z in enumerate(ziele):
            self._zuweisen(z, f"{tmp}[{i}]")
        self._indent_level -= 1
        self._emit("}")

    def _gen_print(self, node):
        w = node['wert']
        if w.get('type') == 'STRING_LITERAL':
            self._emit(self._println(self._gen_expr(w)))
        else:
            self._emit(f"_ausgabe({self._gen_expr(w)});")

    def _gen_return(self, node):
        if self._bereich.art in ('main', 'ctor'):
            self._emit("if (true) return;")
        else:
            self._emit(f"if (true) return {self._gen_expr(node['wert'])};")

    def _gen_block_eingerueckt(self, block):
        self._indent_level += 1
        self._gen_block(block)
        self._indent_level -= 1

    def _gen_if(self, node):
        for i, (bedingung, block) in enumerate(node['faelle']):
            kw = "if" if i == 0 else "} else if"
            self._emit(f"{kw} (_truthy({self._gen_expr(bedingung)})) {{")
            self._gen_block_eingerueckt(block)
        if node.get('sonst_koerper'):
            self._emit("} else {")
            self._gen_block_eingerueckt(node['sonst_koerper'])
        self._emit("}")

    def _gen_while(self, node):
        self._emit(f"while (_truthy({self._gen_expr(node['bedingung'])})) {{")
        self._gen_block_eingerueckt(node['koerper'])
        self._emit("}")

    def _gen_for(self, node):
        e = self._neu("_e")
        self._emit(self._foreach(e, f"_iter({self._gen_expr(node['liste'])})"))
        self._indent_level += 1
        self._zuweisen({'type': 'VARIABLE', 'name': node['variable']}, e)
        self._gen_block(node['koerper'])
        self._indent_level -= 1
        self._emit("}")

    def _gen_break(self, node):
        self._emit("if (true) break;")

    def _gen_continue(self, node):
        self._emit("if (true) continue;")

    def _gen_try(self, node):
        var = "_e" if self._try_tiefe == 0 else f"_ex{self._try_tiefe + 1}"
        self._try_tiefe += 1
        self._emit("try {")
        self._gen_block_eingerueckt(node['versuche_block'])
        self._emit(self._catch(var))
        self._indent_level += 1
        if node.get('fehler_var'):
            self._zuweisen({'type': 'VARIABLE', 'name': node['fehler_var']}, f"_fehlertext({var})")
        self._gen_block(node['fange_block'])
        self._indent_level -= 1
        self._emit("}")
        self._try_tiefe -= 1

    def _gen_switch(self, node):
        w = self._neu("_w")
        self._emit("{")
        self._indent_level += 1
        self._emit(self._wert_decl(w, self._gen_expr(node['ausdruck'])))
        erster = True
        for fall in node['faelle']:
            kw = "if" if erster else "} else if"
            self._emit(f"{kw} (_eq({w}, {self._gen_expr(fall['wert'])})) {{")
            self._gen_block_eingerueckt(fall['block'])
            erster = False
        if node.get('sonst_block'):
            self._emit("{" if erster else "} else {")
            self._gen_block_eingerueckt(node['sonst_block'])
            self._emit("}")
        elif not erster:
            self._emit("}")
        self._indent_level -= 1
        self._emit("}")

    def _gen_import(self, node):
        modul = node['modul']
        if modul in ZUSE_BIBLIOTHEKEN:
            self._emit(f"// BENUTZE {modul}: Sprachbibliothek, nichts zu tun")
            return
        kanonisch = MODUL_ALIASES.get(modul, modul)
        self._zuweisen({'type': 'VARIABLE', 'name': node['alias']}, f"_modul({java_text(kanonisch)})")

    def _gen_global(self, node):
        pass  # globale Variablen sind statische Felder

    # ─── Ausdruecke ─────────────────────────────────────────────────────────

    def expr_ZAHL_LITERAL(self, node):
        v = node['wert']
        if '.' in v:
            return repr(float(v))
        return self._ganzzahl(int(v))

    def expr_STRING_LITERAL(self, node):
        return java_text(zuse_text(node['wert']))

    def expr_VARIABLE(self, node):
        return self._name(node['name'])

    def _name(self, name):
        if name == 'SELBST':
            return 'this'
        if name == 'wahr':
            return 'true'
        if name == 'falsch':
            return 'false'
        if name == 'NICHTS':
            return self._null()
        # Parameter offener Lambdas
        for tiefe in range(len(self._lambdas) - 1, -1, -1):
            rahmen = self._lambdas[tiefe]
            if name in rahmen['parameter']:
                return f"_a{tiefe + 1}[{rahmen['parameter'].index(name)}]"
        if self._bereich.ist_lokal(name):
            if self._lambdas and self.LAMBDA_KOPIERT_LOKALE:
                erfasst = self._lambdas[0]['erfasst']
                if name not in erfasst:
                    erfasst.append(name)
                return f"_c1[{erfasst.index(name)}]"
            return self._jn(name)
        if name in self._globale:
            return self._feld(name)
        if name in self._funktionen:
            return self._funktion_als_wert(name)
        if name == 'PI':
            return 'Math.PI'
        if name == 'E':
            return 'Math.E'
        return f"_undefiniert({java_text(name)})"

    def _funktion_als_wert(self, name):
        f = self._funktionen[name]
        a = f"_a{len(self._lambdas) + 1}"
        defaults = f.get('defaults') or {}
        teile = []
        for i, p in enumerate(f['parameter']):
            standard = self._gen_expr(defaults[p]) if p in defaults else self._null()
            teile.append(f"_arg({a}, {i}, {standard})")
        return f"({self._fn(a, self._jn(name) + '(' + ', '.join(teile) + ')')})"

    def expr_LAMBDA_ERSTELLUNG(self, node):
        tiefe = len(self._lambdas) + 1
        rahmen = {'parameter': list(node['params']), 'erfasst': []}
        self._lambdas.append(rahmen)
        try:
            rumpf = self._gen_expr(node['body'])
        finally:
            self._lambdas.pop()
        fn = self._fn(f"_a{tiefe}", rumpf)
        if tiefe == 1 and rahmen['erfasst']:
            kopien = ", ".join(self._jn(n) for n in rahmen['erfasst'])
            return f"((_FnFabrik) (_c1) -> {fn}).mache(new Object[]{{{kopien}}})"
        return f"({fn})"

    def expr_BINÄRER_AUSDRUCK(self, node):
        l = self._gen_expr(node['links'])
        r = self._gen_expr(node['rechts'])
        op = node['operator']
        tabelle = {
            '+': f"_add({l}, {r})", '-': f"_sub({l}, {r})", '*': f"_mul({l}, {r})",
            '/': f"_div({l}, {r})", '^': f"_pow({l}, {r})", '%': f"_mod({l}, {r})",
            '==': f"_eq({l}, {r})", '!=': f"!_eq({l}, {r})",
            '>': f"(_cmp({l}, {r}) > 0)", '<': f"(_cmp({l}, {r}) < 0)",
            '>=': f"(_cmp({l}, {r}) >= 0)", '<=': f"(_cmp({l}, {r}) <= 0)",
            'und': f"(_truthy({l}) && _truthy({r}))", 'oder': f"(_truthy({l}) || _truthy({r}))",
        }
        if op not in tabelle:
            raise TranspilerError(f"Java-Backend: Operator '{op}' unbekannt.")
        return tabelle[op]

    def expr_UNAER_MINUS(self, node):
        return f"_neg({self._gen_expr(node['wert'])})"

    def expr_UNAER_NICHT(self, node):
        return f"!_truthy({self._gen_expr(node['wert'])})"

    def expr_LISTEN_LITERAL(self, node):
        return "_liste(" + ", ".join(self._gen_expr(e) for e in node['elemente']) + ")"

    def expr_DICT_LITERAL(self, node):
        teile = []
        for k, v in node['paare']:
            teile += [self._gen_expr(k), self._gen_expr(v)]
        return "_dict(" + ", ".join(teile) + ")"

    def expr_INDEX_ZUGRIFF(self, node):
        return f"_idx({self._gen_expr(node['objekt'])}, {self._gen_expr(node['index'])})"

    def expr_SLICING(self, node):
        start = self._gen_expr(node['start']) if node['start'] else self._null()
        ende = self._gen_expr(node['ende']) if node['ende'] else self._null()
        return f"_slice({self._gen_expr(node['objekt'])}, {start}, {ende})"

    def expr_ATTRIBUT_ZUGRIFF(self, node):
        return f"_get({self._gen_expr(node['objekt'])}, {java_text(node['attribut'])})"

    def expr_EINGABE_AUFRUF(self, node):
        zahl = "true" if node['modus'] == 'zahl' else "false"
        return f"_eingabe({self._gen_expr(node['prompt'])}, {zahl})"

    def expr_ELTERN_ZUGRIFF(self, node):
        return "this"

    # ─── Aufrufe ────────────────────────────────────────────────────────────

    def _argumente(self, node, parameter=None, defaults=None, ziel="Funktion"):
        """Argumente als Java-Liste. Sind die Parameter bekannt, werden
        Schluesselwort-Argumente und Standardwerte an die richtige Stelle gesetzt."""
        args = [self._gen_expr(a) for a in node['args']]
        kwargs = list(node.get('kwargs') or [])
        if parameter is None:
            return ", ".join(args + [self._gen_expr(v) for _, v in kwargs])
        defaults = defaults or {}
        if len(args) > len(parameter):
            raise TranspilerError(f"{ziel}: zu viele Argumente ({len(args)} statt hoechstens {len(parameter)})")
        kw = dict(kwargs)
        for k in kw:
            if k not in parameter:
                raise TranspilerError(f"{ziel}: unbekannter Parameter '{k}'")
        werte = list(args)
        for p in parameter[len(args):]:
            if p in kw:
                werte.append(self._gen_expr(kw[p]))
            elif p in defaults:
                werte.append(self._gen_expr(defaults[p]))
            else:
                raise TranspilerError(f"{ziel}: Argument '{p}' fehlt")
        return ", ".join(werte)

    @staticmethod
    def _komma(args):
        return ", " + args if args else ""

    def expr_FUNKTIONS_AUFRUF(self, node):
        name = node['name']
        # Eine Variable dieses Namens hat Vorrang (z.B. ein Parameter, der eine Funktion enthaelt)
        ist_builtin = BUILTIN_ALIASES.get(name, name) in LAUFZEIT_BUILTINS
        if (self._bereich.ist_lokal(name) or any(name in r['parameter'] for r in self._lambdas)
                or (name in self._globale and name not in self._funktionen and not ist_builtin)):
            return f"_callFn({self._name(name)}{self._komma(self._argumente(node))})"
        if name in self._klassen:
            params, defaults = self._wirksamer_konstruktor(self._klassen[name])
            return f"new {self._jn(name)}({self._argumente(node, params, defaults, name)})"
        if name in self._funktionen:
            f = self._funktionen[name]
            return f"{self._jn(name)}({self._argumente(node, f['parameter'], f.get('defaults'), name)})"
        if name in MALER_KLASSEN:
            return "new _ZuseMaler()"
        if name in FENSTER_KLASSEN:
            return f"new _ZuseFenster({self._argumente(node)})"
        if name == 'Spielfeld':
            return f"new _Spielfeld({self._argumente(node)})"
        kanonisch = BUILTIN_ALIASES.get(name, name)
        if kanonisch in LAUFZEIT_BUILTINS:
            return f"_b_{kanonisch}({self._builtin_argumente(kanonisch, node)})"
        if name in GLOBAL_FUNC_MAP:
            return f"_b_{GLOBAL_FUNC_MAP[name]}({self._argumente(node)})"
        return f"_callFn({self._name(name)}{self._komma(self._argumente(node))})"

    def _builtin_argumente(self, name, node):
        params = BUILTIN_PARAMETER.get(name)
        if not params or not node.get('kwargs'):
            return self._argumente(node)
        args = [self._gen_expr(a) for a in node['args']]
        kw = {k: v for k, v in node['kwargs']}
        for p in params[len(args):]:
            if not kw:
                break
            args.append(self._gen_expr(kw.pop(p)) if p in kw else self._null())
        return ", ".join(args + [self._gen_expr(v) for v in kw.values()])

    def expr_METHODEN_AUFRUF(self, node):
        obj = node['objekt']
        methode = node['methode']

        if ist_eltern_konstruktor_aufruf(node):
            raise TranspilerError("Java-Backend: ELTERN.ERSTELLE(...) muss die erste Anweisung im Konstruktor sein.")
        if obj.get('type') == 'ELTERN_ZUGRIFF':
            return f"{self.SUPER}.{self._jn(methode)}({self._argumente(node)})"
        if obj.get('type') == 'VARIABLE' and obj['name'] in self._klassen and methode in KONSTRUKTOR_NAMEN:
            params, defaults = self._wirksamer_konstruktor(self._klassen[obj['name']])
            return f"new {self._jn(obj['name'])}({self._argumente(node, params, defaults, obj['name'])})"

        args = self._argumente(node)
        ziel = self._gen_expr(obj)
        typ = self._typ_von(obj['name']) if obj.get('type') == 'VARIABLE' else None
        if typ == '_ZuseMaler':
            tm = resolve_maler_method(methode)
            if tm == 'color' and node['args'] and node['args'][0].get('type') == 'STRING_LITERAL':
                args = java_text(resolve_color(zuse_text(node['args'][0]['wert'])))
            if tm in MALER_STUB:
                return f"{ziel}.{tm}({args})"
            if tm:
                methode = tm
        elif typ == '_ZuseFenster':
            fm = resolve_fenster_method(methode)
            if fm in FENSTER_STUB:
                return f"{ziel}.{fm}({args})"
        return f"_call({ziel}, {java_text(methode)}{self._komma(args)})"
