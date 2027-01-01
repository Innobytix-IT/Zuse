# FILE: backends/javascript_backend.py
# Zuse → JavaScript (ES2020, Node.js und Browser) Transpiler
# (neu aufgebaut am 01.01.2027 auf Grundlage des Java-Backends)
#
# Wie das C#-Backend erbt dieses Backend die Logik vom Java-Backend und
# tauscht nur Syntax und Laufzeit (backends/javascript_runtime.py) aus.
# Damit gelten dieselben Regeln wie im Interpreter:
#   * Variablen sind nach einem WENN/SOLANGE-Block weiter sichtbar
#     (vorher: `let` im Block → ReferenceError danach).
#   * Ganzzahlen sind BigInt (15n), Kommazahlen number: 15 erscheint als "15",
#     15.0 als "15.0"; Listen als [1, 'a', True] (vorher 1,a,true).
#   * Klassen, Vererbung, Standardwerte, Lambdas, Builtins aller Sprachen.
#
# JavaScript-Besonderheiten:
#   * Pro Klasse gibt es nur einen constructor. Ruft ein Unterklassen-
#     Konstruktor ELTERN.ERSTELLE nicht auf, darf der Elternkonstruktor
#     (wie in Zuse) nicht laufen: dafuer das Signal _OHNE.
#   * Globale Variablen, die wie eine Funktion oder Klasse heissen, bekommen
#     die Endung _v (in JS duerfen `let x` und `function x` nicht nebeneinander stehen).
#   * Klassen werden so sortiert, dass Elternklassen zuerst kommen.

from backends.java_backend import JavaBackend, METHODEN_ALIASES, java_text
from backends.javascript_runtime import JAVASCRIPT_LAUFZEIT

JS_RESERVIERT = {
    'break', 'case', 'catch', 'class', 'const', 'continue', 'debugger', 'default', 'delete', 'do',
    'else', 'export', 'extends', 'false', 'finally', 'for', 'function', 'if', 'import', 'in',
    'instanceof', 'new', 'null', 'return', 'super', 'switch', 'this', 'throw', 'true', 'try',
    'typeof', 'var', 'void', 'while', 'with', 'yield', 'let', 'static', 'enum', 'await',
    'implements', 'package', 'protected', 'interface', 'private', 'public', 'arguments', 'eval',
    'undefined', 'NaN', 'Infinity', 'async', 'of',
    # Namen, die in der erzeugten Datei oder der Umgebung schon belegt sind
    'console', 'Math', 'Object', 'Array', 'String', 'Number', 'BigInt', 'Boolean', 'Map', 'Set',
    'JSON', 'Date', 'RegExp', 'Error', 'RangeError', 'Symbol', 'Buffer', 'Atomics', 'require',
    'process', 'prompt', 'globalThis', 'window', 'document', 'module', 'exports',
    # Eigenschaften, die jedes Objekt hat
    'constructor', 'toString', 'valueOf', 'hasOwnProperty', 'isPrototypeOf', 'propertyIsEnumerable',
    'toLocaleString', '__proto__',
}


def jsname(name):
    return name + "_" if name in JS_RESERVIERT else name


class JavaScriptBackend(JavaBackend):
    LANGUAGE_NAME = "JavaScript (ES2020)"
    FILE_EXTENSION = ".js"

    OBJ = "let"
    SUPER = "super"
    LAMBDA_KOPIERT_LOKALE = False
    UEBERLADUNGEN = False

    # ─── Namen ──────────────────────────────────────────────────────────────

    def _jn(self, name):
        return jsname(name)

    def _feld(self, name):
        n = jsname(name)
        if name in self._funktionen or name in self._klassen:
            return n + "_v"
        return n

    # ─── Syntax ─────────────────────────────────────────────────────────────

    def _ganzzahl(self, v):
        return f"{v}n"

    def _null(self):
        return "null"

    def _param_liste(self, params, defaults=None):
        defaults = defaults or {}
        teile = []
        for p in params:
            if p in defaults:
                teile.append(f"{jsname(p)} = {self._gen_expr(defaults[p])}")
            else:
                teile.append(jsname(p))
        return ", ".join(teile)

    def _lokal_decl(self, typ, name):
        return f"let {name} = null;"

    def _feld_decl(self, typ, name):
        return f"let {name} = null;"

    def _funktions_kopf(self, name, params_code):
        return f"function {name}({params_code}) {{"

    def _methoden_kopf(self, name, params_code):
        return f"{name}({params_code}) {{"

    def _wert_decl(self, name, code):
        return f"const {name} = {code};"

    def _array_decl(self, name, quelle):
        return f"const {name} = {quelle};"

    def _array(self, teile):
        return "[" + ", ".join(teile) + "]"

    def _catch(self, var):
        return f"}} catch ({var}) {{"

    def _cast(self, typ, code):
        return code

    def _fn(self, param, rumpf):
        return f"({param}) => {rumpf}"

    def _foreach(self, var, quelle):
        return f"for (const {var} of {quelle}) {{"

    def _println(self, code):
        return f"console.log({code});"

    def _klassen_kopf(self, name, basis):
        return f"class {name} extends {basis} {{"

    def _ctor_oeffnen(self, sicht, name, params_code, init):
        # Ruft eine Unterklasse ELTERN.ERSTELLE nicht auf, darf der Elternkonstruktor
        # nicht laufen. JS verlangt aber immer super(): deshalb das Signal _OHNE.
        self._emit(f"constructor({params_code}) {{")
        self._emit("    if (arguments[0] === _OHNE) { super(_OHNE); return; }")
        self._emit(f"    {init or 'super(_OHNE)'};")

    def _ctor_einzeilig(self, sicht, name, params_code, init):
        return None   # JS erbt Konstruktoren automatisch; Ueberladungen gibt es nicht

    def _klassen_reihenfolge(self):
        """Elternklassen vor Kindklassen (JS-Klassen werden nicht vorgezogen)."""
        fertig, reihe = set(), []

        def besuche(k, tiefe=0):
            if k['name'] in fertig or tiefe > 50:
                return
            eltern = self._eltern(k)
            if eltern:
                besuche(eltern, tiefe + 1)
            fertig.add(k['name'])
            reihe.append(k)
        for k in self._klassen.values():
            besuche(k)
        return reihe

    # ─── Rahmen der Datei ───────────────────────────────────────────────────

    def _emit_laufzeit(self):
        reserviert = ", ".join(java_text(w) for w in sorted(JS_RESERVIERT))
        methoden = " ".join(f"_M.set({java_text(k)}, {java_text(v)});" for k, v in sorted(METHODEN_ALIASES.items()))
        text = JAVASCRIPT_LAUFZEIT.replace("__RESERVIERT__", reserviert).replace("__METHODEN__", methoden)
        for zeile in text.strip("\n").split("\n"):
            if zeile:
                self._emit(zeile)
            else:
                self._emit_raw("")
        self._emit()

    def _emit_kopf(self):
        self._emit_raw("// Generiert von Zuse Transpiler")
        self._emit_raw("// JavaScript (ES2020) - Läuft in Node.js (node programm.js) oder im Browser")
        self._emit_raw('"use strict";')
        self._emit_raw("")
        self._indent_level = 0
        self._emit_laufzeit()

    def _emit_main(self, body):
        # In eine Funktion gepackt, damit ERGEBNIS IST auf oberster Ebene erlaubt ist
        self._emit("(function () {")
        self._indent_level += 1
        self._emit("try {")
        self._indent_level += 1
        self._gen_block(body)
        self._indent_level -= 1
        self._emit("} catch (_f) {")
        self._emit('    console.log("Laufzeitfehler: " + _fehlertext(_f));')
        self._emit("}")
        self._indent_level -= 1
        self._emit("})();")
