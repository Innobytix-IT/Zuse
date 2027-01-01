# FILE: backends/csharp_backend.py
# Zuse → C# (.NET 8+) Transpiler (neu aufgebaut am 01.01.2027)
#
# Das C#-Backend erbt die komplette Logik vom Java-Backend (Sichtbarkeit,
# Klassen, Konstruktoren, Standardwerte, Lambdas, Builtins aller Sprachen)
# und tauscht nur die Syntax und die Laufzeit aus (backends/csharp_runtime.py).
#
# Unterschiede zu Java, die hier behandelt werden:
#   * Lambdas duerfen in C# lokale Variablen direkt verwenden (auch veraenderte),
#     wie Python-Closures - keine Kopie noetig.
#   * Felder, Methoden und innere Klassen einer Klasse duerfen in C# nicht
#     gleich heissen. Eine globale Variable, die wie eine Funktion oder Klasse
#     heisst (z.B. `zufallszahl = ZUFALL()` neben der Bibliotheksfunktion
#     `zufallszahl`), bekommt deshalb die Endung `_v`.
#   * Konstruktoren rufen den Elternkonstruktor im Kopf auf: `: base(...)`.

from backends.java_backend import JavaBackend, METHODEN_ALIASES, java_text
from backends.csharp_runtime import CSHARP_LAUFZEIT

CSHARP_RESERVIERT = {
    'abstract', 'as', 'base', 'bool', 'break', 'byte', 'case', 'catch', 'char', 'checked', 'class',
    'const', 'continue', 'decimal', 'default', 'delegate', 'do', 'double', 'else', 'enum', 'event',
    'explicit', 'extern', 'false', 'finally', 'fixed', 'float', 'for', 'foreach', 'goto', 'if',
    'implicit', 'in', 'int', 'interface', 'internal', 'is', 'lock', 'long', 'namespace', 'new', 'null',
    'object', 'operator', 'out', 'override', 'params', 'private', 'protected', 'public', 'readonly',
    'ref', 'return', 'sbyte', 'sealed', 'short', 'sizeof', 'stackalloc', 'static', 'string', 'struct',
    'switch', 'this', 'throw', 'true', 'try', 'typeof', 'uint', 'ulong', 'unchecked', 'unsafe',
    'ushort', 'using', 'virtual', 'void', 'volatile', 'while', 'var', 'dynamic', 'async', 'await',
    'yield', 'record', 'value', 'nameof', 'when', 'where', 'select', 'from', 'let', 'global',
    # Namen, die in der erzeugten Datei schon belegt sind
    'args', 'Main', 'ZuseProgramm', 'Console', 'Math', 'List', 'Dictionary', 'HashSet', 'String',
    'Object', 'Exception', 'Type', 'Regex', 'File', 'Directory', 'Encoding', 'Random', 'Enumerable',
    'Comparer', 'Convert', 'DateTime', 'Match', 'Func', 'CultureInfo', 'StringBuilder',
    # Methoden von System.Object
    'ToString', 'Equals', 'GetHashCode', 'GetType', 'MemberwiseClone', 'Finalize', 'ReferenceEquals',
}


def csname(name):
    return name + "_" if name in CSHARP_RESERVIERT else name


class CSharpBackend(JavaBackend):
    LANGUAGE_NAME = "C# (.NET 8+)"
    FILE_EXTENSION = ".cs"

    OBJ = "object"
    SUPER = "base"
    LAMBDA_KOPIERT_LOKALE = False

    def _jn(self, name):
        return csname(name)

    def _feld(self, name):
        n = csname(name)
        if name in self._funktionen or name in self._klassen or n == self._class_name:
            return n + "_v"
        return n

    def _fn(self, param, rumpf):
        return f"(_Fn) (({param}) => {rumpf})"

    def _foreach(self, var, quelle):
        return f"foreach (object {var} in {quelle}) {{"

    def _println(self, code):
        return f"Console.WriteLine({code});"

    def _klassen_kopf(self, name, basis):
        return f"public class {name} : {basis} {{"

    def _ctor_oeffnen(self, sicht, name, params_code, init):
        self._emit(f"{sicht} {name}({params_code}){' : ' + init if init else ''} {{")

    def _ctor_einzeilig(self, sicht, name, params_code, init):
        return f"{sicht} {name}({params_code}) : {init} {{ }}"

    def _emit_laufzeit(self):
        reserviert = ", ".join(java_text(w) for w in sorted(CSHARP_RESERVIERT))
        methoden = " ".join(f"_M[{java_text(k)}] = {java_text(v)};" for k, v in sorted(METHODEN_ALIASES.items()))
        text = CSHARP_LAUFZEIT.replace("__RESERVIERT__", reserviert).replace("__METHODEN__", methoden)
        for zeile in text.strip("\n").split("\n"):
            if zeile:
                self._emit(zeile)
            else:
                self._emit_raw("")
        self._emit()

    def _emit_kopf(self):
        self._emit_raw("// Generiert von Zuse Transpiler")
        self._emit_raw("// C# (.NET 8+) - Ausführen ab .NET 10: dotnet run ZuseProgramm.cs")
        self._emit_raw("//                oder in einem Konsolenprojekt (dotnet new console) als Program.cs")
        self._emit_raw("")
        for ns in ("System", "System.Collections.Generic", "System.Globalization", "System.IO",
                   "System.Linq", "System.Reflection", "System.Text", "System.Text.RegularExpressions"):
            self._emit_raw(f"using {ns};")
        self._emit_raw("")
        self._emit_raw("#pragma warning disable  // erzeugter Code: Hinweise wie 'verdeckt geerbtes Mitglied' sind gewollt")
        self._emit_raw(f"public static class {self._class_name} {{")
        self._indent_level = 1
        self._emit_laufzeit()

    def _emit_main(self, body):
        self._emit("public static void Main(string[] args) {")
        self._indent_level += 1
        self._emit("_start();")
        self._emit("try {")
        self._indent_level += 1
        self._gen_block(body)
        self._indent_level -= 1
        self._emit("} catch (Exception _f) {")
        self._emit('    Console.WriteLine("Laufzeitfehler: " + _fehlertext(_f));')
        self._emit("}")
        self._indent_level -= 1
        self._emit("}")
        self._indent_level = 0
        self._emit_raw("}")
