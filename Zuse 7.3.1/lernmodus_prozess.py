# FILE: lernmodus_prozess.py
# Fuehrt ein Zuse-Programm im Lernmodus in einem eigenen Prozess aus.
#
# Warum ein eigener Prozess?
#   Die Sandbox-Regeln (lernmodus.py) sperren bekannte Wege aus dem Lernmodus,
#   laufen aber im selben Python wie das Studio. Ein eigener Prozess gibt
#   zusaetzlich harte Grenzen, die das Schuelerprogramm nicht aushebeln kann:
#     * Speicherlimit (Windows: Job-Objekt, Linux/macOS: RLIMIT_AS)
#     * keine weiteren Prozesse starten (Windows: Job-Objekt mit ActiveProcessLimit=1)
#     * Zeitwaechter von aussen: haengt das Kind, wird es beendet
#     * ein Absturz oder Haenger trifft nur das Kind, nie das Studio
#
# Protokoll (eine JSON-Zeile pro Nachricht, UTF-8):
#   Studio → Kind:  {"start": {...}}  einmal,  danach {"eingabe": "..."}
#   Kind → Studio:  {"aus": text} · {"ein": prompt, "modus": m} · {"gui": true} · {"ende": true}

import json
import os
import subprocess
import sys
import threading
import time

ZUSE_DIR = os.path.dirname(os.path.abspath(__file__))
KIND_SCHALTER = "--lernmodus-kind"
STANDARD_SPEICHER_MB = 512


# ═════════════════════════════ Studio-Seite ═════════════════════════════

class LernmodusProzess:
    """Startet und ueberwacht ein Kind. Die Rueckrufe laufen in einem
    Hintergrund-Thread."""

    def __init__(self, code, sprache, arbeitsordner, bei_ausgabe, bei_eingabe, bei_ende=None,
                 zeitlimit=None, speicher_mb=STANDARD_SPEICHER_MB, umgebung="STUDIO"):
        import lernmodus
        self.code = code
        self.sprache = sprache
        self.arbeitsordner = arbeitsordner
        self.bei_ausgabe = bei_ausgabe
        self.bei_eingabe = bei_eingabe
        self.bei_ende = bei_ende
        self.zeitlimit = lernmodus.STANDARD_ZEITLIMIT if zeitlimit is None else zeitlimit
        self.speicher_mb = speicher_mb
        self.umgebung = umgebung
        self._proc = None
        self._gestoppt = False
        self._gui = False
        self._warten_seit = None      # Zeitpunkt, seit dem auf eine Eingabe gewartet wird
        self._gewartet = 0.0
        self._start = None
        self._fertig = threading.Event()

    @staticmethod
    def befehl():
        if getattr(sys, 'frozen', False):       # gebuendelte EXE
            return [sys.executable, KIND_SCHALTER]
        return [sys.executable, "-I", os.path.join(ZUSE_DIR, "lernmodus_prozess.py"), KIND_SCHALTER]

    def starte(self):
        flags = {}
        if sys.platform == 'win32':
            flags['creationflags'] = 0x08000000   # CREATE_NO_WINDOW
        self._proc = subprocess.Popen(
            self.befehl(), cwd=self.arbeitsordner,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **flags)
        self._start = time.monotonic()
        import atexit
        atexit.register(self.stoppe)      # Studio geschlossen → Kind beenden
        self._senden({"start": {"code": self.code, "sprache": self.sprache, "zeitlimit": self.zeitlimit,
                                "speicher_mb": self.speicher_mb, "umgebung": self.umgebung}})
        threading.Thread(target=self._lesen, daemon=True).start()
        threading.Thread(target=self._waechter, daemon=True).start()
        threading.Thread(target=self._stderr_leeren, daemon=True).start()
        return self

    @property
    def laeuft(self):
        return self._proc is not None and self._proc.poll() is None

    def stoppe(self):
        self._gestoppt = True
        if self.laeuft:
            self._proc.kill()

    def warte(self, timeout=None):
        return self._fertig.wait(timeout)

    def _senden(self, nachricht):
        try:
            self._proc.stdin.write((json.dumps(nachricht, ensure_ascii=False) + "\n").encode("utf-8"))
            self._proc.stdin.flush()
        except (OSError, ValueError):
            pass  # Kind ist schon beendet

    def _stderr_leeren(self):
        # stderr muss gelesen werden, sonst blockiert das Kind bei vollem Puffer
        self._stderr = self._proc.stderr.read().decode("utf-8", "replace")

    def _lesen(self):
        from error_i18n import t
        try:
            for zeile in self._proc.stdout:
                try:
                    n = json.loads(zeile.decode("utf-8"))
                except ValueError:
                    continue
                if "aus" in n:
                    self.bei_ausgabe(n["aus"])
                elif "ein" in n:
                    self._warten_seit = time.monotonic()
                    antwort = self.bei_eingabe(n["ein"], n.get("modus", "text"))
                    self._gewartet += time.monotonic() - self._warten_seit
                    self._warten_seit = None
                    self._senden({"eingabe": "" if antwort is None else str(antwort)})
                elif n.get("gui"):
                    self._gui = True
        finally:
            rc = self._proc.wait()
            grund = None
            if self._gestoppt:
                grund = "gestoppt"
            elif rc != 0:
                # Vom Betriebssystem beendet: fast immer das Speicherlimit
                self.bei_ausgabe(t("ERR_RUNTIME_ERROR", error=t("ERR_SPEICHERLIMIT", mb=self.speicher_mb)))
                grund = "speicher"
            self._fertig.set()
            if self.bei_ende:
                self.bei_ende(grund)

    def _waechter(self):
        """Letzte Sicherung: rechnet das Kind deutlich laenger als erlaubt
        (z.B. eine einzelne, nicht unterbrechbare Operation), wird es beendet."""
        from error_i18n import t
        if not self.zeitlimit:
            return
        while not self._fertig.wait(0.25):
            if self._gui or self._warten_seit is not None:
                continue
            rechenzeit = time.monotonic() - self._start - self._gewartet
            if rechenzeit > self.zeitlimit + 5:
                self._gestoppt = True
                self.bei_ausgabe(t("ERR_RUNTIME_ERROR", error=t("ERR_ZEITLIMIT", sekunden=f"{self.zeitlimit:g}")))
                if self.laeuft:
                    self._proc.kill()
                return


# ══════════════════════════════ Kind-Seite ══════════════════════════════

def _windows_job_grenzen(speicher_mb):
    """Legt das eigene Prozess in ein Job-Objekt: Speicherlimit, keine
    Kindprozesse, Beenden beim Schliessen. Gibt False zurueck, wenn es nicht ging."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [(n, ctypes.c_ulonglong) for n in ("ReadOperationCount", "WriteOperationCount",
                    "OtherOperationCount", "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class EXTENDED(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x0008
    JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x0100
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
    JobObjectExtendedLimitInformation = 9

    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    job = k32.CreateJobObjectW(None, None)
    if not job:
        return False
    info = EXTENDED()
    info.BasicLimitInformation.LimitFlags = (JOB_OBJECT_LIMIT_PROCESS_MEMORY | JOB_OBJECT_LIMIT_ACTIVE_PROCESS
                                             | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
    info.BasicLimitInformation.ActiveProcessLimit = 1
    info.ProcessMemoryLimit = speicher_mb * 1024 * 1024
    if not k32.SetInformationJobObject(wintypes.HANDLE(job), JobObjectExtendedLimitInformation,
                                       ctypes.byref(info), ctypes.sizeof(info)):
        return False
    if not k32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(k32.GetCurrentProcess())):
        return False
    _windows_job_grenzen.job = job   # Handle offen halten, solange der Prozess lebt
    return True


def _setze_grenzen(speicher_mb):
    if sys.platform == 'win32':
        try:
            return _windows_job_grenzen(speicher_mb)
        except Exception:
            return False
    try:
        import resource
        grenze = speicher_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (grenze, grenze))
        return True
    except Exception:
        return False


def kind_main():
    protokoll = sys.stdout
    sys.stdout = sys.stderr        # fremde print()-Ausgaben duerfen das Protokoll nicht stoeren
    eingang = sys.stdin.buffer
    schreib_sperre = threading.Lock()

    def senden(n):
        with schreib_sperre:
            protokoll.buffer.write((json.dumps(n, ensure_ascii=False) + "\n").encode("utf-8"))
            protokoll.buffer.flush()

    def lesen():
        zeile = eingang.readline()
        if not zeile:
            raise EOFError("Verbindung zum Studio beendet")
        return json.loads(zeile.decode("utf-8"))

    start = lesen()["start"]
    _setze_grenzen(int(start.get("speicher_mb") or STANDARD_SPEICHER_MB))

    sys.path.insert(0, ZUSE_DIR)
    from language_loader import lade_sprache
    from lexer import tokenize
    from parser import Parser
    from interpreter import Interpreter
    from error_i18n import set_language, t

    sprache = start["sprache"]
    set_language(sprache)
    conf = lade_sprache(sprache)

    def eingabe(prompt, modus):
        senden({"ein": str(prompt), "modus": modus})
        return lesen().get("eingabe", "")

    try:
        lib_body = []
        lib_pfad = os.path.join(ZUSE_DIR, "bibliothek", f"{sprache}.zuse")
        if os.path.exists(lib_pfad):
            with open(lib_pfad, encoding="utf-8") as f:
                lib_body = Parser(tokenize(f.read(), conf, start_line=1)).parse().get("body", [])
        user_body = Parser(tokenize(start["code"], conf, start_line=1)).parse().get("body", [])
        interp = Interpreter(output_callback=lambda s: senden({"aus": s}), input_callback=eingabe,
                             safe_mode=True, sprache=sprache, zeitlimit=start.get("zeitlimit"))
        interp.speicherlimit_mb = start.get("speicher_mb")
        if interp._grenzen:
            alt = interp._grenzen.gui_gestartet
            def gui():
                alt()
                senden({"gui": True})
            interp._grenzen.gui_gestartet = gui
        interp.global_env.set("__UMGEBUNG__", start.get("umgebung", "STUDIO"))
        interp.interpretiere({"type": "PROGRAMM", "body": lib_body + user_body})
    except MemoryError:
        senden({"aus": t("ERR_RUNTIME_ERROR", error=t("ERR_SPEICHERLIMIT", mb=start.get("speicher_mb")))})
    except Exception as e:
        try:
            from error_hints import format_error_with_hint
            senden({"aus": format_error_with_hint(e)})
        except Exception:
            senden({"aus": str(e)})
    senden({"ende": True})


if __name__ == "__main__" and KIND_SCHALTER in sys.argv:
    kind_main()
