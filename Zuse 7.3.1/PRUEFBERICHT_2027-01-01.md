# Prüfbericht Zuse 7.3 — Reparatur und Gesamttest

**Datum:** 01.01.2027
**Grundlage:** `github.com/Innobytix-IT/Zuse`, Stand 12.04.2026, Ordner `Zuse 7.3`
**Ergebnis:** veröffentlicht als eigener Ordner `Zuse 7.3.1` (Version 7.3.1); der Ordner `Zuse 7.3` bleibt unverändert

> **Nachträge:** Zweite Runde (die vier wichtigsten offenen Punkte) in **Abschnitt 8**, dritte Runde (C#- und JavaScript-Backend) in **Abschnitt 9**. Die Abschnitte 1–7 beschreiben die erste Runde und bleiben als Verlauf stehen.

---

## 1. Kurzfassung

Die drei beauftragten Fehler sind behoben. Dazu kommen die Regressionstests und die Prüfung in der echten Umgebung (CLI, Studio, Browser-Playground, Java-Compiler, Sprachserver).

Beim Gesamttest kamen **sieben neue Fehler** ans Licht, die im ersten Bericht nicht standen. Fünf davon habe ich gleich mit behoben, weil sie klein und klar abgegrenzt waren. Die zwei größten neuen Befunde sind bewusst offen: Das **Java-Backend** übersetzt nur 5 von 15 Beispielen in kompilierbaren Code, und das **WASM-Backend** unterstützt nur 4 von 15.

| | Vorher | Nachher |
|---|---|---|
| Tests gesamt | 1.102 (8 rot, 22 nicht lauffähig) | **1.171, alle grün** |
| Lernmodus-Ausbrüche (47 Angriffsproben) | offen, z. B. `zufall._os` | **alle gesperrt**, Erlaubtes läuft weiter |
| Beispiele über die CLI | 12 / 15 (EINGABE stürzte ab) | **15 / 15** |
| JS-Ausgabe der Beispiele lauffähig | 9 / 14 (5 Abstürze) | **14 / 14** (10 davon mit identischer Ausgabe) |
| Python-Ausgabe identisch zum Interpreter | 12 / 14 (Tierwelt stürzte ab) | **13 / 14** (Rest: `8.0` statt `8`) |
| Sprachserver sendet Fehlerdiagnosen | nie | **ja** |

---

## 2. Was geändert wurde

### 2.1 Die drei beauftragten Fehler

| Fehler | Ursache | Lösung |
|---|---|---|
| **Lernmodus-Sandbox umgehbar** | `getattr` ohne Einschränkung: `zufall._os`, `tkinter.sys`, `FORMAT("{0.__class__}")`, Tcl-Skripte über `command="…"` / `bind(…, "…")` / `f.eval(…)` | Neues Modul `lernmodus.py` mit fünf nachvollziehbaren Regeln: keine `_`-Namen, eine kurze Sperrliste (Tcl-Zugang, Frames, turtle-`eval`), keine fremden Module als Attributwert, in tkinter nur Funktionen statt Text als Callback, Formatstrings ohne Attributzugriff |
| ↳ Debugger ignorierte den Lernmodus | `safe_mode=False` fest im Studio | Lernmodus wird an den Debugger durchgereicht |
| ↳ Pfadschutz global und lückenhaft | globale Variable; `EXISTIERT` ungeprüft; `abspath` statt `realpath`; Präfixvergleich | Schutz pro Interpreter-Instanz, `realpath` + `commonpath`, `EXISTIERT` wird geprüft |
| **`VERSUCHE` verschluckt `ABBRUCH`/`WEITER`** | Signale erbten von `Exception` | Sie erben jetzt von `BaseException`, sind also Kontrollfluss und kein Fehler. `ABBRUCH` außerhalb einer Schleife gibt eine klare Meldung in allen 8 Sprachen. |
| **`ERGEBNIS` in `VERSUCHE`/`FANGE` ging verloren** | Rückgabewert verworfen | Wird weitergereicht |
| **8 rote Tests / Backends doppelt** | Reparierte Java- und C#-Backends lagen im Hauptordner, geladen wurden die alten aus `backends/` | Reparierte Fassung nach `backends/` verschoben, Duplikate entfernt |

Dazu gehören: Der Playground lädt `lernmodus.py` mit, `zuse.spec` und `pyproject.toml` kennen das Modul, die CI führt `pytest` **vor** dem Build aus, und die LSP-Tests werden übersprungen, wenn `pygls` fehlt.

### 2.2 Beim Gesamttest gefunden und gleich behoben

| Fehler | Auswirkung | Lösung |
|---|---|---|
| **`EINGABE_TEXT`/`EINGABE_ZAHL` stürzt ab** | In CLI, `zuse debug` und Playground führte jede Eingabe zu „Systemfehler: input expected at most 1 argument“ | Standard-Callback nimmt jetzt `(prompt, modus)` an |
| **`ELTERN.ERSTELLE(…)` falsch übersetzt** | Alle 4 Backends erzeugten `super().ERSTELLE(…)`, jedes übersetzte Programm mit Vererbung stürzte ab | Python `super().__init__`, JS/Java `super(…)`, C# `: base(…)` im Konstruktorkopf |
| **Klassen ohne `new`** | JS, Java und C# riefen `Hund("Rex")` auf, jedes übersetzte Programm mit Klassen war kaputt | Basis-Backend merkt sich die Klassennamen, JS/Java/C# erzeugen `new Hund(…)`, auch für `Hund.ERSTELLE(…)` |
| **JS-Mehrfachzuweisung** | `a, b = b, a+b` in einer Schleife wurde zu `let [a, b] = …` (Neudeklaration), `l[i], l[j] = …` zu einem Syntaxfehler | `let` nur, wenn alle Ziele neu sind |
| **Hindi-/Chinesisch-Konstruktor in Backends** | `नया`/`创建` wurden in keinem Backend als Konstruktor erkannt | Eine gemeinsame Liste `KONSTRUKTOR_NAMEN` für alle |
| **Sprachserver sendete nie Diagnosen** | Aufruf der in pygls 2.0 entfernten `publish_diagnostics`, im Editor erschienen nie Fehlermarkierungen | Neuer API-Aufruf (Rückfall auf die alte API bleibt), Abhängigkeit auf `pygls>=2.0` |
| Keine `.gitignore` | `__pycache__` wäre mit committet worden | `.gitignore` angelegt |

### 2.3 Neue Tests

| Datei | Tests | Prüft |
|---|---|---|
| `tests/test_lernmodus.py` | 40 | Jeden bekannten Ausbruch, Tcl-Skripte mit einer tkinter-Attrappe (läuft ohne Bildschirm), Dateipfade, Unabhängigkeit der Instanzen, und dass Erlaubtes weiter geht |
| `tests/test_versuche_kontrollfluss.py` | 10 | `ABBRUCH`/`WEITER`/`ERGEBNIS` in `VERSUCHE` und `FANGE`, auch auf Englisch |
| `tests/test_transpiler_klassen.py` | 18 | Eltern-Konstruktor, `new`, JS-Mehrfachzuweisung, CLI-Eingabe |
| `tests/test_lsp.py` (ergänzt) | 1 | Dass `did_open` wirklich Diagnosen sendet |

Gegenprobe: Auf dem **Originalcode** schlagen 30 der ersten 50 neuen Tests fehl. Die übrigen 20 prüfen Dinge, die weiter funktionieren sollen. Die Tests erkennen die alten Fehler also wirklich.

---

## 3. Was getestet wurde

| Bereich | Methode | Ergebnis |
|---|---|---|
| Testsuite | pytest, System-Python 3.12 und venv mit pygls 3.0, 6 Wiederholungen | 1.171 grün. In über 10 Gesamtläufen ist einmal ein einzelner Test ausgefallen, danach nie wieder; vermutlich dieselbe Tk-Instabilität wie unten, nicht bestätigt |
| Testabdeckung | coverage.py | 80 % der geladenen Module. Studio, CLI, `zpkg.py`, `zuse_debug.py`, Web-Module: **0 %** |
| Statische Prüfung | pyflakes | keine undefinierten Namen; 26 kosmetische Hinweise |
| Sprachtests | `sprach_tests/run_all.py` | 16 / 16 in allen 8 Sprachen |
| Beispiele | 15 Programme über `zuse run`, mit vorgegebenen Eingaben | 15 / 15 |
| Lernmodus | 47 Angriffs- und Funktionsproben mit echtem tkinter | alle Ausbrüche gesperrt; GUI-Knöpfe mit Funktionen, Spielfeld, FORMAT und Dateien im Ordner gehen |
| Ressourcen | `9^9^9`, Endlosschleife, Riesenliste, tiefe Rekursion | Rekursion sauber abgefangen; **die drei anderen hängen** (siehe offen) |
| Fuzzing | 3.000 zufällig verstümmelte Programme im Lernmodus | **kein Absturz**; 3 zeigen interne Python-Meldungen statt Zuse-Meldungen |
| Transpiler → Python | 15 Beispiele übersetzt und ausgeführt, Ausgabe verglichen | 13 / 14 identisch (Zahlenraten ausgelassen: Zufall) |
| Transpiler → JavaScript | im Browser ausgeführt (Node fehlt), Ausgabe verglichen | 14 / 14 lauffähig, 10 identisch, 4 nur mit anderer Darstellung |
| Transpiler → Java | mit `javac` 21 kompiliert und ausgeführt | **5 / 15 kompilieren** |
| Transpiler → C# | nur Textprüfung (.NET fehlt) | nicht kompiliert |
| Transpiler → WASM | übersetzt | **4 / 15**, die übrigen mit klarer Fehlermeldung |
| Playground | im Browser: Start, Ausführen, Reparaturen in Pyodide | läuft; Reparaturen wirken auch dort |
| Studio | automatisiert: Lernmodus-Lauf und Debugger-Lauf | beide korrekt, Sandbox greift in beiden |
| Sprachserver | echter LSP-Handshake über stdio | Vervollständigung, Hover und jetzt auch Diagnosen |
| Paketmanager | install / list / entfernen, Pfad-Angriffe | funktioniert; Angriffe abgewiesen |
| `zuse check`, `zuse debug` | alle Programme in „Zuse Programme“ | `debug` in Ordnung; `check` mit Fehlalarmen |
| EXE | mit PyInstaller gebaut wie in der CI | Build erfolgreich (12 MB); **Start von Windows blockiert** (nicht signiert) |

---

## 4. Abgleich mit dem ersten Bericht

✅ behoben · 🔁 bestätigt, noch offen · ✏️ korrigiert

| # | Punkt aus dem ersten Bericht | Status |
|---|---|---|
| 1.1 | Sandbox über erlaubte Module umgehbar (`zufall._os`) | ✅ behoben, auch `tkinter.sys`, Tcl-Skripte und `eval`/`call` |
| 1.2 | Ausbruch über `FORMAT` | ✅ behoben, auch `"…".format()` und `format_map` |
| 1.3 | Debug-Modus ignoriert Lernmodus | ✅ behoben, im Studio geprüft |
| 1.4 | Pfadschutz global, `EXISTIERT` ungeprüft, `abspath` | ✅ behoben |
| 1.5 | Keine Laufzeitgrenzen | 🔁 bestätigt: `9^9^9`, Endlosschleife und `[0] * 1000000000` hängen länger als 8 s |
| 2.1 | `ABBRUCH`/`WEITER` in `VERSUCHE` | ✅ behoben |
| 2.2 | `ERGEBNIS` in `VERSUCHE` | ✅ behoben |
| 2.3 | Escape-Reihenfolge bei Texten | 🔁 bestätigt: `"C:\\neu"` ergibt `C:\` + Zeilenumbruch + `eu` |
| 2.4 | Pakete immer als Deutsch eingelesen | 🔁 offen (nicht erneut geprüft, Code unverändert) |
| 3.1 | 8 rote Tests, Backends doppelt | ✅ behoben |
| 3.2 | CI testet nicht | ✅ in `build.yml` ergänzt; **auf GitHub noch nicht gelaufen** |
| 3.3 | `lsprotocol` fehlt in Tests | ✅ Tests überspringen sauber; mit Paketen alle grün |
| 4.1 | Python 3.10 ohne Sicherheitsupdates | 🔁 offen |
| 4.2 | Platzhalter-E-Mail und falsche URLs in `pyproject.toml` | 🔁 offen |
| 4.3 | Playground: CodeMirror 5, kein SRI, Pyodide 0.27.4, Server auf allen Schnittstellen | 🔁 offen (für den Test habe ich einen eigenen Server nur auf 127.0.0.1 benutzt) |
| 4.4 | EXE bindet fremdes System-Python ein | 🔁 offen |
| 4.5 | Lexer mit festen Zeichenbereichen | 🔁 offen |
| 4.6 | Paketmanager prüft Abhängigkeitsnamen nicht | ✏️ **Korrektur: kein Problem.** Jede Abhängigkeit läuft bei der Installation durch dieselbe Namensprüfung. Im Test abgewiesen. |
| 5 | Repository-Hygiene (Binärdateien, Kopien, alte Versionen) | 🔁 offen; `.gitignore` neu angelegt |

---

## 5. Neue offene Befunde (nicht im ersten Bericht)

Nach Wichtigkeit geordnet:

1. **Java-Backend: nur 5 von 15 Beispielen kompilieren.** Drei Muster sind schuld:
   - Eingaben als Komma-Ausdruck `(System.out.print(…), Double.parseDouble(…))`, den es in Java nicht gibt.
   - `ANHAENGEN` als Block-Ausdruck `{ List _l = …; _l; }`.
   - Listen-Index auf `Object` (`liste[j]`).

   Der Umbau über Hilfsfunktionen (`_eingabeZahl`, `_anhaengen`, `_idx`) ist größer als die Reparaturen hier. Das README verspricht „Java für Android und Enterprise“.
2. **Unsignierte EXE wird von Windows blockiert.** Unter Smart App Control / WDAC (typisch auf Schulrechnern) startet sie nicht. Abhilfe ist Code-Signierung, z. B. über Azure Trusted Signing oder ein Zertifikat.
3. **JS-Backend: Variablen aus Blöcken sind außerhalb unsichtbar.** Eine Variable, die in `WENN`/`SOLANGE` entsteht, wird zu einem `let` im Block, danach folgt ein ReferenceError. In Zuse (wie in Python) ist sie danach sichtbar.
4. **WASM-Backend: 4 von 15 Beispielen.** Keine Listen, keine Texteingabe, keine Klassen. Es meldet das sauber, das README verspricht aber mehr.
5. **Transpilierte Programme verhalten sich an Rändern anders:**
   - Eine ungültige Zahl bei `EINGABE_ZAHL` ergibt im Interpreter `0`, im übersetzten Python einen Absturz.
   - `8` erscheint als `8.0`.
   - JavaScript gibt Listen als `1,2,3` statt `[1, 2, 3]` aus.
6. **`zuse check` meldet Fehlalarme**, weil die Standardbibliothek nicht mitgeladen wird. Bei allen 9 Malprogrammen heißt es, `Maler` sei „vor Definition verwendet“, bei Snake dasselbe für `zufallszahl`.
7. **Versionsnummern uneinheitlich:** Studio-Titel 7.0, CLI 7.1.0, Paket 7.3.0.
8. **Playground:** Nur 6 von 8 Sprachen sind eingebunden (Hindi und Chinesisch fehlen), und es gibt keine eigene Behandlung für `EINGABE`.
9. **Interne Python-Meldungen für Schüler:** Bei falsch benutzten eingebauten Funktionen erscheint z. B. „object of type 'function' has no len()“. Das betraf 3 von 3.000 Fuzz-Fällen.
10. **Doppelte Dateien:** `Zuse Programme/#U753b#U7b14.zuse` und `#U091a…zuse` sind byte-identische Kopien der chinesischen und der Hindi-Datei (ein Kodierungsartefakt beim Packen).
11. **Keine Tests für Studio, CLI, `zpkg.py`, `zuse_debug.py` und Web-Module.** Die CLI-Eingabe- und die LSP-Diagnose-Fehler wären mit solchen Tests früh aufgefallen.

---

## 6. Empfohlene Reihenfolge

1. Die Änderungen dieses Berichts prüfen, committen und pushen. Die CI läuft danach zum ersten Mal mit Tests.
2. **Laufzeitgrenzen im Lernmodus:** Ausführung in einem eigenen Prozess mit Zeit- und Speicherlimit. Das schließt auch die verbleibende Restunsicherheit der Sandbox (siehe unten).
3. **Java-Backend** über Hilfsfunktionen überarbeiten, mit einem `javac`-Test in der CI. Dasselbe für C# mit `dotnet build`.
4. EXE signieren.
5. JS-Blockgültigkeit, Escape-Reihenfolge und `zuse check` mit Standardbibliothek.
6. Aufräumen: Versionen vereinheitlichen, Binärdateien in Releases, Python-Mindestversion 3.11, Playground-Abhängigkeiten aktualisieren.

---

## 7. Grenzen dieses Tests

- **Die Sandbox ist eine Unterrichtssperre, keine Sicherheitsgrenze.** Sie schließt alle gefundenen und naheliegenden Wege. Python-Sandboxes im selben Prozess gelten aber grundsätzlich als nicht lückenlos. Für echte Isolation ist Punkt 6.2 nötig.
- Node.js und .NET sind auf dem Testrechner nicht installiert. JavaScript lief im Browser mit nachgebildetem `require`/`console`, C# wurde nicht kompiliert.
- Die EXE wurde gebaut, konnte aber wegen der Windows-Richtlinie nicht gestartet werden. Das Studio wurde stattdessen direkt über Python getestet.
- Das Studio wurde automatisiert bedient (Lernmodus-Lauf, Debugger). Die übrigen Menüs und Dialoge wurden nicht von Hand durchgeklickt.
- Die CI-Änderung ist nur lokal. Ob `xvfb-run` und die Tk-Tests auf den GitHub-Runnern laufen, zeigt erst der erste Lauf.
- Unter Windows schlägt `tk.Tk()` gelegentlich mit „Can't find a usable tk.tcl“ fehl, wenn viele Fenster in einem Prozess entstehen. Die betroffenen Tests überspringen in diesem Fall.

---

## 8. Zweite Runde: die vier wichtigsten offenen Punkte

### 8.1 Übersicht

| Punkt | Vorher | Jetzt |
|---|---|---|
| **Java-Backend** | 5 von 15 Beispielen kompilierbar | **33 von 33 Programmen** (15 Beispiele, 16 Sprachtests, 2 Sondertests) kompilieren mit `javac` 21 und laufen. Die 15 Beispiele geben **zeilengenau dasselbe** aus wie `zuse run`, die übrigen bis auf den Wortlaut abgefangener Fehlermeldungen und Zufallszahlen. |
| **Laufzeitgrenzen** | `9^9^9`, Endlosschleife, `[0] * 10^9` hängen | Endlosschleife stoppt nach **10 s Rechenzeit**, die übrigen beiden in **unter 1 s** mit verständlicher Meldung – im Studio, in der CLI, im Debugger und im Browser-Playground |
| **Isolation** | Lernmodus im selben Prozess wie das Studio | Lernmodus im **eigenen Prozess** mit **Speicherlimit** (Standard 512 MB) und unter Windows ohne Erlaubnis, weitere Prozesse zu starten; Stopp-Knopf beendet den Prozess |
| **EXE-Signierung** | EXE wird von Smart App Control blockiert | Signierung in der CI **vorbereitet**, aber **abgeschaltet**, bis du ein Signierkonto einrichtest (Anleitung: `Zuse 7.3/SIGNIEREN.md`). Die EXE enthält jetzt Herausgeber- und Versionsangaben, UPX ist abgeschaltet. |

### 8.2 Java-Backend: neu aufgebaut

Die drei Fehlermuster aus dem ersten Bericht waren nur die ersten, bei denen `javac` abbrach. Dahinter lagen weitere: Methodenaufrufe auf `Object`, nach einem Block unsichtbare Variablen, `FILTERN`/`UMWANDELN` ohne die übergebene Funktion, nicht zuweisbare Lambdas, doppelt deklarierte Hilfsvariablen. Deshalb habe ich das Backend neu aufgebaut, statt es zu flicken:

- **Eingebettete Laufzeit** (`backends/java_runtime.py`): Sie bildet die Regeln des Interpreters nach. Ganzzahlen bleiben ganz, es gilt `1 == 1.0`, Listen erscheinen als `[1, 'a', True]`, negative Indizes und Slicing funktionieren, und `EINGABE_ZAHL` liefert bei ungültiger Eingabe 0.
- **Variablen:** Globale Variablen werden statische Felder. Lokale Variablen werden vorab deklariert, damit sie wie in Zuse nach einem `WENN`-Block sichtbar bleiben.
- **Klassen:** Eigene Klassen erben von einer gemeinsamen Basisklasse. Methoden werden zur Laufzeit per Namen gefunden (Polymorphie), und ein geerbter Konstruktor läuft wie im Interpreter.
- **Funktionen:** Standardwerte und Schlüsselwort-Argumente werden unterstützt. Lambdas dürfen lokale Variablen verwenden.
- **Sprachen:** Builtin-, Methoden- und Modulnamen aller 8 Sprachen werden erkannt.
- **Python-Brücke:** Eine kleine, tatsächlich genutzte Teilmenge läuft: `json.dumps/loads`, `re.findall`, `datetime.now`, `sys.platform`, `math.*`, `random.*`.

**Neuer fester Test:** `tests/test_java_kompilieren.py` mit 44 Fällen kompiliert und vergleicht jedes Programm. Ohne `javac` wird er übersprungen.

**Grenzen:**
- `und`/`oder` liefern wahr/falsch, nicht den Operanden.
- Grafik (Maler, Fenster, Spielfeld) wird nur protokolliert.
- Lambdas sehen spätere Änderungen lokaler Variablen nicht.
- Weitere Python-Module über die genannte Teilmenge hinaus gibt es nicht.

### 8.3 Laufzeitgrenzen und eigener Prozess

**Im Interpreter** (`lernmodus.Grenzen`), im Lernmodus automatisch aktiv:

| Grenze | Wert | Anmerkung |
|---|---|---|
| Rechenzeit | 10 s | Wartezeit auf Eingaben und Debugger-Pausen zählt nicht mit. Das Limit ist **nicht abfangbar**: Ein erster Entwurf ließ sich mit `VERSUCHE` umgehen, die Lücke ist geschlossen und getestet. |
| Fenster-Programme | kein Zeitlimit | Sobald tkinter, turtle oder Spielfeld ein Fenster öffnen, denn Spiele laufen absichtlich lange. Das Speicherlimit gilt weiter. |
| Ganzzahlen | 1.000.000 Bit (~300.000 Stellen) | wird **vor** der Rechnung geprüft, weil sich eine einzelne Python-Operation nicht unterbrechen lässt |
| Listen und Texte | 10 Mio. Elemente | für `*`, `+` und `BEREICH` |

**Eigener Prozess** (`lernmodus_prozess.py`). Im Studio laufen alle Lernmodus-Programme jetzt so, auch GUI-Programme; das Studio bleibt dabei bedienbar.

| Schutz | Windows | Linux/macOS |
|---|---|---|
| Speicherlimit | Job-Objekt (geprüft: 400 MB bei Limit 256 MB verweigert) | `RLIMIT_AS` (in Runde 3 unter Ubuntu 26.04 in WSL geprüft: greift) |
| Keine weiteren Prozesse | Job-Objekt, `ActiveProcessLimit=1` (geprüft: `cmd` wird verweigert) | **nicht vorhanden** |
| Zeitwächter von außen | ja | ja |
| Absturz trifft nur das Kind | ja | ja |

**Ehrliche Einordnung:**
- Der Prozess läuft mit den **Rechten des angemeldeten Benutzers**. Dateien außerhalb des Arbeitsordners schützt weiterhin die Sandbox-Regel, nicht das Betriebssystem.
- Für eine vollständige Betriebssystem-Isolation bräuchte es zusätzlich ein eingeschränktes Token oder einen AppContainer. Das wäre ein eigener, größerer Schritt.
- Der **Debugger** läuft weiter im Studio-Prozess, mit Sandbox-Regeln und Zeit-/Größengrenzen, aber ohne Prozess-Isolation.

### 8.4 EXE und Signierung

Der blockierte Start ließ sich genau zuordnen. Auf diesem Rechner ist **Smart App Control eingeschaltet**. Die Ereignisanzeige (CodeIntegrity, Ereignis 3077) nennt als Grund, dass die Datei „did not meet the Enterprise signing level“.

Die Signatur selbst kann ich nicht erzeugen: Dafür braucht es ein Konto und eine Identitätsprüfung auf deinen Namen oder den von InnoBytix-IT.

Vorbereitet ist:
- **CI:** Drei Schritte in `build.yml` (Azure-Anmeldung per OIDC, Signieren mit `azure/artifact-signing-action@v2`, Signatur prüfen). Sie laufen nur, wenn die Repository-Variable `ZUSE_SIGNIEREN` den Wert `ja` hat. Bis dahin baut die CI wie bisher.
- **Windows-Runner:** fest auf `windows-2025`, weil die Action nur dort läuft.
- **Versionsangaben in der EXE:** Herausgeber „Innobytix-IT“, Version 7.3.0, Beschreibung. Geprüft in der neu gebauten EXE.
- **UPX abgeschaltet:** Es löst häufig Virenscanner-Fehlalarme aus.
- **Anleitung** `SIGNIEREN.md` mit allen Schritten, dazu die Warnung, Smart App Control **nicht** zum Testen abzuschalten: Es lässt sich danach nur durch eine Neuinstallation von Windows wieder einschalten.

**Nicht geprüft:**
- ob die signierte EXE unter Smart App Control startet;
- ob der Lernmodus-Kindprozess in der gepackten EXE startet (`Zuse.exe --lernmodus-kind`).

Beides geht erst mit einer echten Signatur.

### 8.5 Dabei zusätzlich gefunden und behoben

| Fehler | Auswirkung | Lösung |
|---|---|---|
| **Konstruktor-Namen unvollständig** | Auf Englisch, Italienisch und Hindi lief der im Handbuch und in den Sprachtests verwendete Konstruktor (`CREATE`, `CREA`, `बनाओ`) **nie**. Objekte blieben leer, Programme brachen mit „Attribut nicht gefunden“ ab. | Eine gemeinsame Liste für Interpreter und alle Backends; beide Varianten gelten |
| **Sprachtests zeigten drei Fehlschläge als „OK“** | `run_all.py` erkannte nur deutsche und romanische Fehlerwörter | erkennt jetzt Laufzeitfehler in allen 8 Sprachen aus dem Fehlerkatalog. Vorher „16/16“ mit drei verdeckten Fehlern, jetzt **echte 16/16**. |
| **Escape-Reihenfolge** (Punkt 2.3 aus dem ersten Bericht) | `"C:\\neu"` wurde zu `C:\` + Zeilenumbruch + `eu` | Der Interpreter verarbeitet Escapes jetzt in einem Durchgang, genauso wie das Java-Backend |
| Speicherlimit als „Rechenfehler“ getarnt | Die Meldung war leer | eigene Meldung „Speicherlimit …“ in 8 Sprachen, auch nicht per `VERSUCHE` abfangbar |
| Versionsnummern uneinheitlich | Studio 7.0, CLI 7.1.0 | überall 7.3.0 |
| Playground ohne Java-Laufzeit und ohne Grenzen | Java-Übersetzung und Endlosschleifen im Browser | beides ergänzt, im Browser geprüft |

### 8.6 Tests der zweiten Runde

| Prüfung | Ergebnis |
|---|---|
| Testsuite (venv mit LSP, inkl. Java-Compiler) | **1.240 grün** (vorher 1.171) |
| Testsuite ohne LSP-Pakete und ohne Java-Tests | 1.184 grün, 12 übersprungen |
| Neue Tests | `test_java_kompilieren.py` (44), `test_grenzen.py` (25), dazu angepasste Java- und WÄHLE-Tests |
| Sprachtests | 16/16, jetzt mit Fehlererkennung in allen Sprachen |
| Studio automatisiert | Lernmodus im Prozess, Sandbox greift, Studio bleibt während einer Endlosschleife bedienbar, Stopp beendet den Prozess |
| Playground im Browser | `9^9^9` stoppt nach 0,4 s mit Meldung; Endlosschleife stoppt; Java-Übersetzung in Pyodide geht |
| Angriffsprobe Lernmodus | unverändert: alle Ausbrüche gesperrt |
| Fuzzing (3.000 Programme) | kein Absturz, wie zuvor |
| EXE-Build | erfolgreich, Versionsangaben enthalten; Start weiter blockiert (Signatur fehlt) |

Angepasst habe ich 13 alte Java-Tests und einen WÄHLE-Test. Sie haben genau die Struktur festgeschrieben, die nachweislich nicht kompilierte (z. B. `Object x = 42;`, `Objects.equals`, `switch` mit `case 1:` auf `Object`). Die neuen Prüfungen sind strenger, weil sie den Code tatsächlich kompilieren und ausführen.

### 8.7 Was noch offen ist

1. **Signierkonto einrichten** (nur durch dich möglich), danach die EXE auf einem Rechner mit Smart App Control prüfen.
2. **C#-Backend:** Es hat dieselben strukturellen Schwächen wie das alte Java-Backend und ist mangels .NET nicht kompiliert worden. Das neue Java-Backend ist die Vorlage dafür.
3. **JS-Backend:** Variablen aus Blöcken sind außerhalb nicht sichtbar. Das ist im Java-Backend gelöst, im JS-Backend noch nicht.
4. **Isolation unter Linux/macOS:** Dort fehlt eine Sperre gegen neue Prozesse. Für echte Betriebssystem-Isolation unter Windows bräuchte es ein eingeschränktes Token oder einen AppContainer.
5. **Debugger in eigenem Prozess:** Er braucht ein Protokoll für Haltepunkte.
6. **Aus Abschnitt 5/6, weiter offen:** WASM-Backend, `zuse check` mit Standardbibliothek, Python-Mindestversion, Playground-Abhängigkeiten, Hindi/Chinesisch im Playground, Repository-Hygiene.

---

## 9. Dritte Runde: C#- und JavaScript-Backend

### 9.1 Übersicht

| Backend | Vorher | Jetzt |
|---|---|---|
| **C#** | mit `dynamic` gebaut, nie kompiliert; Zuse-Regeln (Ganzzahlen, `1 == 1.0`, Listenausgabe, negative Indizes) nicht eingehalten | **33 von 33 Programmen** kompilieren und laufen mit derselben Ausgabe wie `zuse run` (unter Ubuntu in WSL mit .NET 10.0.116 ausgeführt, siehe 9.3) |
| **JavaScript** | 14 von 14 lauffähig, aber nur 10 mit gleicher Ausgabe; Variablen aus Blöcken danach unsichtbar; `15.0` erschien als `15`, Listen als `1,2,3` | **33 von 33 Programmen** laufen in Node.js 26 mit derselben Ausgabe wie `zuse run` (bis auf Fehlertexte in `FANGE` und Zufallszahlen). Auch im Browser geprüft. |

### 9.2 Aufbau

**Beide Backends erben die gesamte Logik vom Java-Backend** und tauschen nur die Syntax und die eingebettete Laufzeit aus (`backends/csharp_runtime.py`, `backends/javascript_runtime.py`). Damit gelten in allen drei Backends dieselben Regeln, und ein Fehler muss nur an einer Stelle behoben werden. Das Java-Backend hat dafür Einhängepunkte bekommen, bleibt aber unverändert grün.

Besonderheiten:
- **JavaScript kennt keinen Unterschied zwischen 15 und 15.0.** Ganzzahlen sind deshalb `BigInt` (`15n`), Kommazahlen normale Zahlen. So erscheint `15.0` als `15.0`, und Ganzzahlen sind wie in Zuse beliebig groß (`2 ^ 100` ist exakt).
- **JavaScript** erlaubt nur einen Konstruktor pro Klasse, Standardwerte stehen deshalb in der Signatur. Ruft eine Unterklasse `ELTERN.ERSTELLE` nicht auf, läuft der Elternkonstruktor wie in Zuse nicht. Elternklassen werden automatisch vor Kindklassen gestellt.
- **C#:** Sortieren ist stabil wie in Python (`List.Sort` wäre es nicht), Dicts behalten ihre Einfügereihenfolge, Textlängen zählen Zeichen statt UTF-16-Einheiten.
- **C# und JavaScript:** Eine globale Variable, die wie eine Funktion heißt, bekommt die Endung `_v`, weil beide Sprachen gleiche Namen nicht erlauben. Das betrifft zum Beispiel `zufallszahl = ZUFALL()` neben der Bibliotheksfunktion `zufallszahl`.

### 9.3 Smart App Control und der C#-Vergleich

Beim ersten C#-Lauf blockierte **Smart App Control** das Starten der frisch kompilierten `ZuseProgramm.dll`. Windows zeigte dazu die Meldung „Ein Teil dieser App wurde blockiert“. Das ist dieselbe Ursache wie bei der EXE.

- Bei Java tritt das nicht auf, weil die JVM Bytecode lädt und keine Windows-Programmdatei.
- Bei JavaScript tritt es ebenfalls nicht auf, weil Node.js signiert ist und nur Skripte liest.
- Die Sperre habe ich **nicht umgangen**. Das Kompilieren selbst ist erlaubt, denn der Compiler ist von Microsoft signiert.

**Ausgabevergleich unter Ubuntu (WSL):** Du hast WSL 3.0.5 mit Ubuntu 26.04.1 LTS installiert. Darin habe ich .NET 10.0.116 und `python3-tk` aus den Ubuntu-Paketquellen eingerichtet und den festen Test direkt auf den Projektordner angewandt. Ergebnis: **alle 49 C#-Tests grün**, also 33 Programme und 16 Sonderfälle, **diesmal wirklich ausgeführt** und mit `zuse run` verglichen.

Bei der Gelegenheit lief auch der Rest der Suite unter Linux:
- 1.183 grün, nachdem ich eine Kleinigkeit behoben hatte: 7 ältere Tests starteten Python fest als `python`, unter Ubuntu heißt es `python3`. Jetzt nutzen sie `sys.executable`.
- Dabei lief auch der Speicherlimit-Test des Lernmodus-Prozesses unter Linux, der vorher ungeprüft war.

**Der feste Test** `tests/test_backends_ausfuehren.py` (früher `test_java_kompilieren.py`) prüft alle drei Backends, je 33 Programme und 16 Sonderfälle. Bei eingeschaltetem Smart App Control **kompiliert er C# nur**; ohne die Sperre, z. B. in der CI, führt er auch aus und vergleicht.

### 9.4 Neu installiert

| Werkzeug | Version | Herkunft | Zweck |
|---|---|---|---|
| .NET SDK | 10.0.405 | Microsoft, winget `Microsoft.DotNet.SDK.10` | C# kompilieren |
| Node.js LTS | 26.15.1 | OpenJS Foundation, winget `OpenJS.NodeJS.LTS` | JavaScript ausführen |
| WSL + Ubuntu | 3.0.5 / 26.04.1 LTS | Microsoft/Canonical, von dir als Administrator installiert | C# ohne Smart App Control ausführen |
| .NET SDK (in Ubuntu) | 10.0.116 | Ubuntu-Paket `dotnet-sdk-10.0` | C# in Ubuntu |
| python3-tk, python3-pytest (in Ubuntu) | aus Ubuntu 26.04 | Ubuntu-Pakete | Interpreter und Tests in Ubuntu |

Beide lassen sich über *Einstellungen → Apps* wieder entfernen. Der Versuch, WSL per winget zu installieren, scheiterte an fehlenden Administratorrechten; am System wurde dabei nichts verändert.

### 9.5 Tests

| Prüfung | Ergebnis |
|---|---|
| Gesamtsuite (venv mit LSP, Java, Node.js, .NET) | **1.343 grün** (nach Runde 2: 1.240) |
| `test_backends_ausfuehren.py` | 3 Backends × (33 Programme + 16 Sonderfälle) = 147 Tests; C# hier nur kompiliert (Smart App Control) |
| JavaScript in Node.js | 16 Programme zeilengenau gleich, 16 bis auf Fehlertext/Zufall gleich, Zahlenraten läuft durch |
| JavaScript im Browser (Playground, Pyodide) | Klasse, Block-Sichtbarkeit, `15.0`, Listenausgabe und Eingabe über `prompt()` geprüft; C#-Übersetzung in Pyodide geht |
| Java nach dem Umbau der Basis | unverändert grün |
| Sprachtests | 16/16 |

**Angepasste alte Tests:** 30 JS- und C#-Tests. Sie haben die alte, nachweislich fehlerhafte Struktur festgeschrieben, etwa `Math.pow(2, 3)` (in JS ohne Unterschied zwischen Ganz- und Kommazahl), `dynamic x = 42;`, `Equals(x, y)` (dort gilt `1 == 1.0` nicht) oder `switch` mit `case 1:`. Alte Tests mit undefinierten Variablen bekamen eine Definition, weil undefinierte Namen jetzt eine Laufzeitmeldung erzeugen statt Code, der nicht kompiliert. Die Syntaxprüfung akzeptiert jetzt Präprozessor-Zeilen (`#pragma`).

### 9.6 Noch offen

1. ~~C#-Ausgabevergleich~~: erledigt unter Ubuntu in WSL (siehe 9.3).
2. `und`/`oder` liefern in allen drei Backends wahr/falsch statt des Operanden. Grafik wird nur protokolliert. Von der Python-Brücke gibt es nur die genutzte Teilmenge.
3. Alles aus 8.7, was nicht die Backends betrifft, ist weiter offen: Signierkonto, Isolation unter Linux/macOS, Debugger im eigenen Prozess, WASM.
4. **Veröffentlichung:** laut deiner Vorgabe als eigener Ordner im Zuse-Repo unter **v7.3.1**. Beim Commit sind die Versionsnummern und die Pfade in der CI umzustellen.
