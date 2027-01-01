# FILE: backends/csharp_runtime.py
# Eingebettete Laufzeit fuer das C#-Backend (Gegenstueck zu java_runtime.py).
#
# Bildet Zuses Regeln (= Pythons Regeln) in C# nach: Ganzzahlen bleiben ganz,
# 1 == 1.0, Listen erscheinen als [1, 'a', True], Dicts behalten ihre
# Reihenfolge, Sortieren ist stabil, Textlaengen zaehlen Zeichen (Codepoints).
#
# Werte: long, double, string, bool, null, List<object>, _Dict, _Tupel,
# _Fn (Funktion), _Obj (eigene Klassen, Attribute in einem Dictionary).

CSHARP_LAUFZEIT = r'''
// ════════════════════ Zuse-Laufzeit ════════════════════
public delegate object _Fn(object[] a);

public class _ZuseFehler : Exception {
    public _ZuseFehler(string m) : base(m) { }
}

public class _Obj {
    public readonly Dictionary<string, object> _attrs = new Dictionary<string, object>();
    public override string ToString() { return "<" + GetType().Name + " Objekt>"; }
}

public class _Tupel : List<object> {
    public _Tupel(IEnumerable<object> c) : base(c) { }
}

public class _Modul : _Obj {
    public readonly string name;
    public _Modul(string n) { name = n; }
    public override string ToString() { return "<Modul " + name + ">"; }
}

class _GleichVergleich : IEqualityComparer<object> {
    public new bool Equals(object a, object b) { return _eq(_aus(a), _aus(b)); }
    public int GetHashCode(object o) {
        o = _aus(o);
        if (o == null) return 0;
        if (_istZahl(o)) return _d(o).GetHashCode();
        return o.GetHashCode();
    }
}
static readonly object _NULL_SCHLUESSEL = new object();
static object _ein(object k) { return k ?? _NULL_SCHLUESSEL; }
static object _aus(object k) { return ReferenceEquals(k, _NULL_SCHLUESSEL) ? null : k; }

/// Dict mit Einfuegereihenfolge (wie in Python).
public class _Dict {
    public readonly List<object> Schluessel = new List<object>();
    readonly Dictionary<object, object> werte = new Dictionary<object, object>(new _GleichVergleich());
    public int Count { get { return Schluessel.Count; } }
    public bool Hat(object k) { return werte.ContainsKey(_ein(k)); }
    public object Hole(object k) { return werte[_ein(k)]; }
    public void Setze(object k, object v) {
        if (!werte.ContainsKey(_ein(k))) Schluessel.Add(k);
        werte[_ein(k)] = v;
    }
    public object Entferne(object k) {
        object v = werte[_ein(k)];
        werte.Remove(_ein(k));
        for (int i = 0; i < Schluessel.Count; i++) if (_eq(Schluessel[i], k)) { Schluessel.RemoveAt(i); break; }
        return v;
    }
    public void Leeren() { Schluessel.Clear(); werte.Clear(); }
}

static readonly Random _zufall = new Random();

static void _start() {
    Console.OutputEncoding = new UTF8Encoding(false);
    Console.InputEncoding = new UTF8Encoding(false);
    CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;
    CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
}

// ─── Typen ───
static bool _istGanz(object o) { return o is long || o is int || o is short || o is byte || o is bool; }
static bool _istZahl(object o) { return o is long || o is int || o is short || o is byte || o is bool || o is double || o is float; }
static long _l(object o) {
    if (o is bool b) return b ? 1 : 0;
    if (o is long x) return x;
    if (o is int i) return i;
    if (o is double d) return (long) d;
    if (o is float f) return (long) f;
    if (o is short s) return s;
    if (o is byte y) return y;
    throw new _ZuseFehler("Zahl erwartet, gefunden: " + _typname(o));
}
static double _d(object o) {
    if (o is double d) return d;
    if (o is float f) return f;
    if (_istGanz(o)) return _l(o);
    throw new _ZuseFehler("Zahl erwartet, gefunden: " + _typname(o));
}
static int _i(object o) { return (int) _l(o); }
static string _typname(object o) {
    if (o == null) return "NoneType";
    if (o is bool) return "bool";
    if (_istGanz(o)) return "int";
    if (o is double || o is float) return "float";
    if (o is string) return "str";
    if (o is _Tupel) return "tuple";
    if (o is List<object>) return "list";
    if (o is _Dict) return "dict";
    if (o is _Fn) return "function";
    return o.GetType().Name;
}

// ─── Darstellung (wie Pythons str/repr) ───
static string _fmtD(double d) {
    if (double.IsNaN(d)) return "nan";
    if (double.IsInfinity(d)) return d > 0 ? "inf" : "-inf";
    if (d == 0) return (1 / d < 0) ? "-0.0" : "0.0";
    string r = Math.Abs(d).ToString("R", CultureInfo.InvariantCulture);
    int e = 0;
    int ei = r.IndexOfAny(new[] { 'E', 'e' });
    if (ei >= 0) { e = int.Parse(r.Substring(ei + 1), CultureInfo.InvariantCulture); r = r.Substring(0, ei); }
    int punkt = r.IndexOf('.');
    string ganz = punkt >= 0 ? r.Substring(0, punkt) : r, bruch = punkt >= 0 ? r.Substring(punkt + 1) : "";
    string alle = ganz + bruch, ziffern = alle.TrimStart('0');
    int exp = ganz.Length - 1 - (alle.Length - ziffern.Length) + e;
    ziffern = ziffern.TrimEnd('0');
    if (ziffern == "") ziffern = "0";
    string vz = d < 0 ? "-" : "";
    if (exp < -4 || exp >= 16) {
        string m = ziffern.Substring(0, 1) + (ziffern.Length > 1 ? "." + ziffern.Substring(1) : "");
        return vz + m + "e" + (exp < 0 ? "-" : "+") + Math.Abs(exp).ToString("00");
    }
    if (exp < 0) return vz + "0." + new string('0', -exp - 1) + ziffern;
    string vorne = ziffern.Length > exp + 1 ? ziffern.Substring(0, exp + 1) : ziffern.PadRight(exp + 1, '0');
    string hinten = ziffern.Length > exp + 1 ? ziffern.Substring(exp + 1) : "0";
    return vz + vorne + "." + hinten;
}
static string _str(object o) {
    if (o == null) return "None";
    if (o is bool b) return b ? "True" : "False";
    if (o is double || o is float) return _fmtD(_d(o));
    if (o is string s) return s;
    if (o is List<object> || o is _Dict) return _repr(o);
    if (_istGanz(o)) return _l(o).ToString(CultureInfo.InvariantCulture);
    return o.ToString();
}
static string _repr(object o) {
    if (o is string s) {
        char q = (s.IndexOf('\'') >= 0 && s.IndexOf('"') < 0) ? '"' : '\'';
        var sb = new StringBuilder().Append(q);
        foreach (char c in s) {
            if (c == '\\') sb.Append("\\\\");
            else if (c == q) sb.Append('\\').Append(c);
            else if (c == '\n') sb.Append("\\n");
            else if (c == '\t') sb.Append("\\t");
            else sb.Append(c);
        }
        return sb.Append(q).ToString();
    }
    if (o is _Tupel t) return "(" + string.Join(", ", t.Select(_repr)) + (t.Count == 1 ? ",)" : ")");
    if (o is List<object> l) return "[" + string.Join(", ", l.Select(_repr)) + "]";
    if (o is _Dict m) return "{" + string.Join(", ", m.Schluessel.Select(k => _repr(k) + ": " + _repr(m.Hole(k)))) + "}";
    return _str(o);
}
static void _ausgabe(object o) { Console.WriteLine(_str(o)); }
static void _ignoriere(object o) { }

// ─── Rechnen ───
static object _add(object a, object b) {
    if (a is string || b is string) return _str(a) + _str(b);
    if (a is List<object> x && b is List<object> y) { var r = new List<object>(x); r.AddRange(y); return r; }
    if (_istGanz(a) && _istGanz(b)) return _l(a) + _l(b);
    return _d(a) + _d(b);
}
static object _sub(object a, object b) {
    if (_istGanz(a) && _istGanz(b)) return _l(a) - _l(b);
    return _d(a) - _d(b);
}
static string _wiederhole(string s, long n) { return n <= 0 ? "" : new StringBuilder().Insert(0, s, (int) n).ToString(); }
static object _mul(object a, object b) {
    if (a is string s && _istGanz(b)) return _wiederhole(s, _l(b));
    if (b is string t && _istGanz(a)) return _wiederhole(t, _l(a));
    if (a is List<object> l && _istGanz(b)) { var r = new List<object>(); for (long i = 0; i < _l(b); i++) r.AddRange(l); return r; }
    if (_istGanz(a) && _istGanz(b)) return _l(a) * _l(b);
    return _d(a) * _d(b);
}
static object _div(object a, object b) {
    if (_d(b) == 0) throw new _ZuseFehler("Division durch Null");
    return _d(a) / _d(b);
}
static object _mod(object a, object b) {
    if (_d(b) == 0) throw new _ZuseFehler("Division durch Null");
    if (_istGanz(a) && _istGanz(b)) { long x = _l(a), y = _l(b), r = x % y; return (r != 0 && ((r < 0) != (y < 0))) ? r + y : r; }
    double p = _d(a), q = _d(b);
    return p - q * Math.Floor(p / q);
}
static object _pow(object a, object b) {
    if (_istGanz(a) && _istGanz(b) && _l(b) >= 0) {
        long basis = _l(a), e = _l(b), r = 1;
        try { checked { for (long i = 0; i < e; i++) r *= basis; } return r; }
        catch (OverflowException) { return Math.Pow(basis, e); }
    }
    return Math.Pow(_d(a), _d(b));
}
static object _neg(object a) { return _istGanz(a) ? (object) (-_l(a)) : (object) (-_d(a)); }

// ─── Vergleichen ───
static bool _eq(object a, object b) {
    if (_istZahl(a) && _istZahl(b)) {
        if (_istGanz(a) && _istGanz(b)) return _l(a) == _l(b);
        return _d(a) == _d(b);
    }
    if (a is List<object> x && b is List<object> y) {
        if (x.Count != y.Count) return false;
        for (int i = 0; i < x.Count; i++) if (!_eq(x[i], y[i])) return false;
        return true;
    }
    return Equals(a, b);
}
static int _cmp(object a, object b) {
    if (_istZahl(a) && _istZahl(b)) {
        if (_istGanz(a) && _istGanz(b)) return _l(a).CompareTo(_l(b));
        return _d(a).CompareTo(_d(b));
    }
    if (a is string s && b is string t) return Math.Sign(string.CompareOrdinal(s, t));
    if (a is List<object> x && b is List<object> y) {
        for (int i = 0; i < Math.Min(x.Count, y.Count); i++) { int c = _cmp(x[i], y[i]); if (c != 0) return c; }
        return x.Count.CompareTo(y.Count);
    }
    throw new _ZuseFehler("Vergleich nicht moeglich zwischen " + _typname(a) + " und " + _typname(b));
}
static bool _truthy(object v) {
    if (v == null) return false;
    if (v is bool b) return b;
    if (_istZahl(v)) return _d(v) != 0;
    if (v is string s) return s.Length > 0;
    if (v is List<object> l) return l.Count > 0;
    if (v is _Dict m) return m.Count > 0;
    return true;
}
static bool _enthaelt(object behaelter, object x) {
    if (behaelter is string s) return s.Contains(_str(x));
    if (behaelter is _Dict m) return m.Hat(x);
    foreach (object e in _iter(behaelter)) if (_eq(e, x)) return true;
    return false;
}

// ─── Texte als Folge von Zeichen (Codepoints, wie in Python) ───
static List<string> _zeichen(string s) {
    var r = new List<string>();
    for (int i = 0; i < s.Length; i++) {
        if (char.IsHighSurrogate(s[i]) && i + 1 < s.Length && char.IsLowSurrogate(s[i + 1])) { r.Add(s.Substring(i, 2)); i++; }
        else r.Add(s.Substring(i, 1));
    }
    return r;
}

// ─── Listen, Texte, Dicts ───
static List<object> _liste(params object[] e) { return new List<object>(e); }
static _Dict _dict(params object[] kv) {
    var m = new _Dict();
    for (int i = 0; i + 1 < kv.Length; i += 2) m.Setze(kv[i], kv[i + 1]);
    return m;
}
static int _pos(long i, int n) {
    long p = i < 0 ? i + n : i;
    if (p < 0 || p >= n) throw new _ZuseFehler("Ungueltiger Index: " + i);
    return (int) p;
}
static object _idx(object o, object i) {
    if (o is List<object> l) return l[_pos(_l(i), l.Count)];
    if (o is string s) { var z = _zeichen(s); return z[_pos(_l(i), z.Count)]; }
    if (o is _Dict m) {
        if (!m.Hat(i)) throw new _ZuseFehler("Ungueltiger Index: " + _repr(i));
        return m.Hole(i);
    }
    throw new _ZuseFehler("Ungueltiger Index: " + _repr(i));
}
static void _setIdx(object o, object i, object v) {
    if (o is List<object> l) { l[_pos(_l(i), l.Count)] = v; return; }
    if (o is _Dict m) { m.Setze(i, v); return; }
    throw new _ZuseFehler("Zuweisung per Index nicht moeglich bei " + _typname(o));
}
static int[] _grenzen(object start, object ende, int n) {
    long s = start == null ? 0 : _l(start), e = ende == null ? n : _l(ende);
    if (s < 0) s += n;
    if (e < 0) e += n;
    s = Math.Max(0, Math.Min(s, n));
    e = Math.Max(0, Math.Min(e, n));
    return new[] { (int) s, (int) Math.Max(s, e) };
}
static object _slice(object o, object start, object ende) {
    if (o is string s) { var z = _zeichen(s); int[] g = _grenzen(start, ende, z.Count); return string.Concat(z.GetRange(g[0], g[1] - g[0])); }
    if (o is List<object> l) { int[] g = _grenzen(start, ende, l.Count); return l.GetRange(g[0], g[1] - g[0]); }
    throw new _ZuseFehler("Slicing nicht moeglich bei " + _typname(o));
}
static long _laenge(object o) {
    if (o is string s) return _zeichen(s).Count;
    if (o is List<object> l) return l.Count;
    if (o is _Dict m) return m.Count;
    throw new _ZuseFehler("Objekt vom Typ '" + _typname(o) + "' hat keine Laenge");
}
static List<object> _iter(object o) {
    if (o is List<object> l) return new List<object>(l);
    if (o is string s) return _zeichen(s).Cast<object>().ToList();
    if (o is _Dict m) return new List<object>(m.Schluessel);
    throw new _ZuseFehler("Objekt ist nicht iterierbar.");
}
static object[] _entpacke(object o, int n) {
    var l = _iter(o);
    if (l.Count != n) throw new _ZuseFehler("Mehrfachzuweisung: " + n + " Ziele, aber " + l.Count + " Werte");
    return l.ToArray();
}
static List<object> _teile(string s, string trenner) {
    if (trenner == null) return s.Split((char[]) null, StringSplitOptions.RemoveEmptyEntries).Cast<object>().ToList();
    if (trenner.Length == 0) throw new _ZuseFehler("Leerer Trenner");
    return s.Split(new[] { trenner }, StringSplitOptions.None).Cast<object>().ToList();
}
static List<object> _stabilSortiert(IEnumerable<object> l, Func<object, object> schluessel) {
    // OrderBy ist stabil (wie Pythons sorted), List.Sort nicht
    return l.OrderBy(schluessel, Comparer<object>.Create(_cmp)).ToList();
}

// ─── Attribute und Methoden ───
static string _jname(string n) { return _RESERVIERT.Contains(n) ? n + "_" : n; }
static readonly HashSet<string> _RESERVIERT = new HashSet<string> { __RESERVIERT__ };
static readonly Dictionary<string, string> _METHODEN = _methodenTabelle();
static Dictionary<string, string> _methodenTabelle() { var _M = new Dictionary<string, string>(); __METHODEN__ return _M; }

static MethodInfo _finde(Type t, string name, int n) {
    string jn = _jname(name);
    MethodInfo beste = null;
    foreach (var m in t.GetMethods(BindingFlags.Public | BindingFlags.Instance))
        if ((m.Name == name || m.Name == jn) && m.GetParameters().Length == n && m.DeclaringType != typeof(object))
            // die am meisten abgeleitete Klasse gewinnt (Polymorphie wie in Zuse)
            if (beste == null || m.DeclaringType.IsSubclassOf(beste.DeclaringType)) beste = m;
    return beste;
}
static object _rufe(MethodInfo m, object o, object[] a) {
    try { return m.Invoke(o, a); }
    catch (TargetInvocationException e) { System.Runtime.ExceptionServices.ExceptionDispatchInfo.Capture(e.InnerException).Throw(); throw; }
}
static object _get(object o, string name) {
    if (o is _Modul mod) return _modulWert(mod, name);
    if (o is _Obj z) {
        if (z._attrs.ContainsKey(name)) return z._attrs[name];
        if (o.GetType().GetMethods().Any(m => m.Name == _jname(name) && m.DeclaringType != typeof(object)))
            return (_Fn) (a => _call(o, name, a));
    }
    throw new _ZuseFehler("Attribut '" + name + "' nicht gefunden.");
}
static void _set(object o, string name, object v) {
    if (o is _Obj z) { z._attrs[name] = v; return; }
    throw new _ZuseFehler("Attribut '" + name + "' kann nicht gesetzt werden.");
}
static object _callFn(object f, params object[] a) {
    if (f is _Fn fn) return fn(a);
    throw new _ZuseFehler("'" + _typname(f) + "' ist keine Funktion.");
}
static object _undefiniert(string name) { throw new _ZuseFehler("Variable '" + name + "' ist nicht definiert."); }

static object _call(object o, string name, params object[] a) {
    if (o is _Modul mod) return _modulAufruf(mod, name, a);
    if (o is _Obj z) {
        if (z._attrs.TryGetValue(name, out object f) && f is _Fn fn) return fn(a);
        var m = _finde(o.GetType(), name, a.Length);
        if (m != null) return _rufe(m, o, a);
        throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
    }
    string py = _METHODEN.TryGetValue(name, out string p) ? p : name;
    if (o is List<object> l) return _listenMethode(l, py, name, a);
    if (o is string s) return _textMethode(s, py, name, a);
    if (o is _Dict d) return _dictMethode(d, py, name, a);
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}
static object _listenMethode(List<object> l, string py, string name, object[] a) {
    switch (py) {
        case "append": l.Add(a[0]); return null;
        case "insert": { long i = _l(a[0]); if (i < 0) i += l.Count; l.Insert((int) Math.Max(0, Math.Min(i, l.Count)), a[1]); return null; }
        case "remove": for (int i = 0; i < l.Count; i++) if (_eq(l[i], a[0])) { l.RemoveAt(i); return null; } throw new _ZuseFehler("Element nicht in Liste");
        case "pop": { int i = a.Length == 0 ? l.Count - 1 : _pos(_l(a[0]), l.Count); object v = l[i]; l.RemoveAt(i); return v; }
        case "sort": { var s = _stabilSortiert(l, x => x); l.Clear(); l.AddRange(s); return null; }
        case "reverse": l.Reverse(); return null;
        case "index": for (int i = 0; i < l.Count; i++) if (_eq(l[i], a[0])) return (long) i; throw new _ZuseFehler("Element nicht in Liste");
        case "count": return (long) l.Count(e => _eq(e, a[0]));
        case "clear": l.Clear(); return null;
        case "copy": return new List<object>(l);
        case "extend": l.AddRange(_iter(a[0])); return null;
        case "__len__": return (long) l.Count;
        case "__contains__": return _enthaelt(l, a[0]);
    }
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}
static object _textMethode(string s, string py, string name, object[] a) {
    switch (py) {
        case "upper": return s.ToUpperInvariant();
        case "lower": return s.ToLowerInvariant();
        case "replace": return _str(a[0]).Length == 0 ? s : s.Replace(_str(a[0]), _str(a[1]));
        case "split": return _teile(s, a.Length == 0 || a[0] == null ? null : _str(a[0]));
        case "strip": return s.Trim();
        case "startswith": return s.StartsWith(_str(a[0]), StringComparison.Ordinal);
        case "endswith": return s.EndsWith(_str(a[0]), StringComparison.Ordinal);
        case "find": { int p = s.IndexOf(_str(a[0]), StringComparison.Ordinal); return p < 0 ? -1L : (long) _zeichen(s.Substring(0, p)).Count; }
        case "__contains__": return s.Contains(_str(a[0]));
        case "__len__": return _laenge(s);
        case "count": { string t = _str(a[0]); if (t.Length == 0) return _laenge(s) + 1; long n = 0; int p = 0; while ((p = s.IndexOf(t, p, StringComparison.Ordinal)) >= 0) { n++; p += t.Length; } return n; }
        case "join": return string.Join(s, _iter(a[0]).Select(_str));
        case "format": return _format(s, a);
        case "isdigit": return s.Length > 0 && s.All(char.IsDigit);
        case "capitalize": return s.Length == 0 ? s : s.Substring(0, 1).ToUpperInvariant() + s.Substring(1).ToLowerInvariant();
    }
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}
static object _dictMethode(_Dict m, string py, string name, object[] a) {
    switch (py) {
        case "keys": return new List<object>(m.Schluessel);
        case "values": return m.Schluessel.Select(m.Hole).ToList();
        case "items": return m.Schluessel.Select(k => (object) new _Tupel(new[] { k, m.Hole(k) })).ToList();
        case "get": return m.Hat(a[0]) ? m.Hole(a[0]) : (a.Length > 1 ? a[1] : null);
        case "pop": if (!m.Hat(a[0])) { if (a.Length > 1) return a[1]; throw new _ZuseFehler("Schluessel nicht gefunden: " + _repr(a[0])); } return m.Entferne(a[0]);
        case "update": { var o = (_Dict) a[0]; foreach (var k in o.Schluessel) m.Setze(k, o.Hole(k)); return null; }
        case "clear": m.Leeren(); return null;
        case "copy": { var c = new _Dict(); foreach (var k in m.Schluessel) c.Setze(k, m.Hole(k)); return c; }
        case "__contains__": return m.Hat(a[0]);
        case "__len__": return (long) m.Count;
    }
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}

// ─── Module (BENUTZE mathe / zufall / zeit / json / re / datetime / sys) ───
static _Modul _modul(string name) { return new _Modul(name); }
static object _modulWert(_Modul m, string name) {
    if (m.name == "mathe" && name == "pi") return Math.PI;
    if (m.name == "mathe" && name == "e") return Math.E;
    if (m.name == "sys" && name == "platform")
        return OperatingSystem.IsWindows() ? "win32" : OperatingSystem.IsMacOS() ? "darwin" : "linux";
    if (m.name == "datum" && name == "datetime") return new _Modul("datum.datetime");
    return (_Fn) (a => _modulAufruf(m, name, a));
}
static object _modulAufruf(_Modul m, string name, object[] a) {
    switch (m.name + "." + name) {
        case "mathe.sqrt": return Math.Sqrt(_d(a[0]));
        case "mathe.sin": return Math.Sin(_d(a[0]));
        case "mathe.cos": return Math.Cos(_d(a[0]));
        case "mathe.tan": return Math.Tan(_d(a[0]));
        case "mathe.floor": return (long) Math.Floor(_d(a[0]));
        case "mathe.ceil": return (long) Math.Ceiling(_d(a[0]));
        case "mathe.pow": return Math.Pow(_d(a[0]), _d(a[1]));
        case "mathe.fabs": return Math.Abs(_d(a[0]));
        case "mathe.log": return a.Length > 1 ? Math.Log(_d(a[0])) / Math.Log(_d(a[1])) : Math.Log(_d(a[0]));
        case "zufall.random": return _zufall.NextDouble();
        case "zufall.randint": return _l(a[0]) + _zufall.NextInt64(_l(a[1]) - _l(a[0]) + 1);
        case "zufall.uniform": return _d(a[0]) + _zufall.NextDouble() * (_d(a[1]) - _d(a[0]));
        case "zufall.choice": { var l = _iter(a[0]); return l[_zufall.Next(l.Count)]; }
        case "zufall.shuffle": { var l = (List<object>) a[0]; for (int i = l.Count - 1; i > 0; i--) { int j = _zufall.Next(i + 1); (l[i], l[j]) = (l[j], l[i]); } return null; }
        case "zeit.time": return DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() / 1000.0;
        case "zeit.sleep": System.Threading.Thread.Sleep((int) (_d(a[0]) * 1000)); return null;
        case "json.dumps": return _jsonSchreibe(a[0]);
        case "json.loads": { int pos = 0; return _jsonLies(_str(a[0]), ref pos); }
        case "re.findall": {
            var r = new List<object>();
            foreach (Match t in Regex.Matches(_str(a[1]), _str(a[0]))) {
                int g = t.Groups.Count - 1;
                if (g == 0) r.Add(t.Value);
                else if (g == 1) r.Add(t.Groups[1].Value);
                else r.Add(new _Tupel(Enumerable.Range(1, g).Select(i => (object) t.Groups[i].Value)));
            }
            return r;
        }
        case "datum.datetime.now": {
            var j = DateTime.Now; var d = new _Obj();
            d._attrs["year"] = (long) j.Year; d._attrs["month"] = (long) j.Month; d._attrs["day"] = (long) j.Day;
            d._attrs["hour"] = (long) j.Hour; d._attrs["minute"] = (long) j.Minute; d._attrs["second"] = (long) j.Second;
            return d;
        }
    }
    throw new _ZuseFehler("Modul '" + m.name + "' hat keine Funktion '" + name + "' (im C#-Backend nicht verfuegbar).");
}

// ─── JSON (wie Pythons json.dumps/json.loads mit Standardeinstellungen) ───
static string _jsonSchreibe(object o) {
    if (o == null) return "null";
    if (o is bool b) return b ? "true" : "false";
    if (o is double || o is float) return _fmtD(_d(o));
    if (_istGanz(o)) return _l(o).ToString(CultureInfo.InvariantCulture);
    if (o is string s) {
        var sb = new StringBuilder("\"");
        foreach (char c in s) {
            if (c == '"') sb.Append("\\\""); else if (c == '\\') sb.Append("\\\\");
            else if (c == '\n') sb.Append("\\n"); else if (c == '\t') sb.Append("\\t");
            else if (c < 32 || c > 126) sb.Append("\\u").Append(((int) c).ToString("x4")); else sb.Append(c);
        }
        return sb.Append('"').ToString();
    }
    if (o is List<object> l) return "[" + string.Join(", ", l.Select(_jsonSchreibe)) + "]";
    if (o is _Dict m) return "{" + string.Join(", ", m.Schluessel.Select(k => _jsonSchreibe(_str(k)) + ": " + _jsonSchreibe(m.Hole(k)))) + "}";
    throw new _ZuseFehler("Objekt vom Typ " + _typname(o) + " ist nicht JSON-faehig");
}
static void _jsonLeer(string s, ref int p) { while (p < s.Length && char.IsWhiteSpace(s[p])) p++; }
static object _jsonLies(string s, ref int p) {
    _jsonLeer(s, ref p);
    if (p >= s.Length) throw new _ZuseFehler("JSON unvollstaendig");
    char c = s[p];
    if (c == '{') {
        var m = new _Dict(); p++; _jsonLeer(s, ref p);
        if (s[p] == '}') { p++; return m; }
        while (true) {
            object k = _jsonLies(s, ref p); _jsonLeer(s, ref p); p++;
            m.Setze(k, _jsonLies(s, ref p)); _jsonLeer(s, ref p);
            if (s[p++] == '}') return m;
        }
    }
    if (c == '[') {
        var l = new List<object>(); p++; _jsonLeer(s, ref p);
        if (s[p] == ']') { p++; return l; }
        while (true) { l.Add(_jsonLies(s, ref p)); _jsonLeer(s, ref p); if (s[p++] == ']') return l; }
    }
    if (c == '"') {
        var sb = new StringBuilder(); p++;
        while (s[p] != '"') {
            char z = s[p++];
            if (z == '\\') {
                char e = s[p++];
                if (e == 'n') sb.Append('\n'); else if (e == 't') sb.Append('\t');
                else if (e == 'u') { sb.Append((char) Convert.ToInt32(s.Substring(p, 4), 16)); p += 4; }
                else sb.Append(e);
            } else sb.Append(z);
        }
        p++;
        return sb.ToString();
    }
    if (string.CompareOrdinal(s, p, "true", 0, 4) == 0) { p += 4; return true; }
    if (string.CompareOrdinal(s, p, "false", 0, 5) == 0) { p += 5; return false; }
    if (string.CompareOrdinal(s, p, "null", 0, 4) == 0) { p += 4; return null; }
    int start = p;
    while (p < s.Length && "+-0123456789.eE".IndexOf(s[p]) >= 0) p++;
    string zahl = s.Substring(start, p - start);
    if (zahl.Length == 0) throw new _ZuseFehler("Ungueltiges JSON bei Position " + start);
    return zahl.IndexOfAny(new[] { '.', 'e', 'E' }) >= 0 ? (object) double.Parse(zahl, CultureInfo.InvariantCulture) : (object) long.Parse(zahl, CultureInfo.InvariantCulture);
}

// ─── Eingabe und Fehler ───
static object _eingabe(object prompt, bool zahl) {
    Console.Write(_str(prompt));
    Console.Out.Flush();
    string zeile = Console.ReadLine();
    if (zeile == null) throw new _ZuseFehler("Keine Eingabe mehr vorhanden (Ende der Eingabe).");
    if (!zahl) return zeile;
    if (double.TryParse(zeile.Trim(), NumberStyles.Float, CultureInfo.InvariantCulture, out double d)) {
        if (!double.IsInfinity(d) && d == Math.Round(d)) return (long) d;
        return d;
    }
    return 0L;
}
static string _fehlertext(Exception e) { return e.Message; }

// ─── FORMAT (Teilmenge von Pythons str.format) ───
static string _format(string t, params object[] a) {
    var sb = new StringBuilder();
    int auto = 0;
    for (int i = 0; i < t.Length; i++) {
        char c = t[i];
        if (c == '{' && i + 1 < t.Length && t[i + 1] == '{') { sb.Append('{'); i++; continue; }
        if (c == '}' && i + 1 < t.Length && t[i + 1] == '}') { sb.Append('}'); i++; continue; }
        if (c != '{') { sb.Append(c); continue; }
        int ende = t.IndexOf('}', i);
        if (ende < 0) throw new _ZuseFehler("FORMAT: '}' fehlt");
        string feld = t.Substring(i + 1, ende - i - 1), spec = "";
        int dp = feld.IndexOf(':');
        if (dp >= 0) { spec = feld.Substring(dp + 1); feld = feld.Substring(0, dp); }
        object wert = feld.Length == 0 ? a[auto++] : a[int.Parse(feld.Trim())];
        sb.Append(_formatWert(wert, spec));
        i = ende;
    }
    return sb.ToString();
}
static string _formatWert(object w, string spec) {
    if (spec.Length == 0) return _str(w);
    var m = Regex.Match(spec, @"^(?:(.)?([<>^]))?(0)?(\d+)?(,)?(?:\.(\d+))?([dfe%s])?$");
    if (!m.Success) return _str(w);
    string fill = m.Groups[1].Success ? m.Groups[1].Value : (m.Groups[3].Success ? "0" : " ");
    string align = m.Groups[2].Success ? m.Groups[2].Value : (w is string ? "<" : ">");
    int breite = m.Groups[4].Success ? int.Parse(m.Groups[4].Value) : 0;
    bool komma = m.Groups[5].Success;
    int? genau = m.Groups[6].Success ? int.Parse(m.Groups[6].Value) : (int?) null;
    string typ = m.Groups[7].Success ? m.Groups[7].Value : null;
    string s;
    if (typ == "f" || typ == "%" || (typ == null && genau != null && _istZahl(w))) {
        double d = _d(w) * (typ == "%" ? 100 : 1);
        s = d.ToString((komma ? "N" : "F") + (genau ?? 6), CultureInfo.InvariantCulture);
        if (typ == "%") s += "%";
    } else if (typ == "e") {
        s = _d(w).ToString((genau ?? 6) == 0 ? "0e+00" : "0." + new string('0', genau ?? 6) + "e+00", CultureInfo.InvariantCulture);
    } else if (typ == "d" || (komma && _istGanz(w))) {
        s = komma ? _l(w).ToString("N0", CultureInfo.InvariantCulture) : _l(w).ToString(CultureInfo.InvariantCulture);
    } else {
        s = _str(w);
        if (genau != null && w is string && s.Length > genau) s = s.Substring(0, genau.Value);
    }
    int fehlt = breite - s.Length;
    if (fehlt <= 0) return s;
    string pad = string.Concat(Enumerable.Repeat(fill, fehlt));
    if (align == "<") return s + pad;
    if (align == "^") return string.Concat(Enumerable.Repeat(fill, fehlt / 2)) + s + string.Concat(Enumerable.Repeat(fill, fehlt - fehlt / 2));
    return pad + s;
}

// ─── Eingebaute Funktionen ───
static object _arg(object[] a, int i, object standard) { return a.Length > i ? a[i] : standard; }
static double _zahlAusText(object o) { return o is string s ? double.Parse(s.Trim(), CultureInfo.InvariantCulture) : _d(o); }
static object _b_str(params object[] a) { return _str(a[0]); }
static object _b_int(params object[] a) { return (long) _zahlAusText(a[0]); }
static object _b_float(params object[] a) { return _zahlAusText(a[0]); }
static object _b_len(params object[] a) { return _laenge(a[0]); }
static object _b_typ(params object[] a) { return _typname(a[0]); }
static object _b_liste(params object[] a) { return new List<object>(); }
static object _b_dict(params object[] a) { return new _Dict(); }
static object _b_BEREICH(params object[] a) {
    long start = a.Length > 1 ? _l(a[0]) : 0, stop = a.Length > 1 ? _l(a[1]) : _l(a[0]), schritt = a.Length > 2 ? _l(a[2]) : 1;
    if (schritt == 0) throw new _ZuseFehler("BEREICH: Schrittweite darf nicht 0 sein");
    var r = new List<object>();
    for (long i = start; schritt > 0 ? i < stop : i > stop; i += schritt) r.Add(i);
    return r;
}
static object _b_FORMAT(params object[] a) { return _format(_str(a[0]), a.Skip(1).ToArray()); }
static object _b_WURZEL(params object[] a) { return Math.Sqrt(_d(a[0])); }
static object _b_SINUS(params object[] a) { return Math.Sin(_d(a[0])); }
static object _b_COSINUS(params object[] a) { return Math.Cos(_d(a[0])); }
static object _b_TANGENS(params object[] a) { return Math.Tan(_d(a[0])); }
static object _b_RUNDEN(params object[] a) {
    int n = a.Length > 1 ? _i(a[1]) : 0;
    if (_istGanz(a[0])) {
        if (n >= 0) return _l(a[0]);
        double f = Math.Pow(10, -n);
        return (long) (Math.Round(_l(a[0]) / f, MidpointRounding.ToEven) * f);
    }
    if (n >= 0) return Math.Round(_d(a[0]), Math.Min(n, 15), MidpointRounding.ToEven);
    double g = Math.Pow(10, -n);
    return Math.Round(_d(a[0]) / g, MidpointRounding.ToEven) * g;
}
static object _b_ABSOLUT(params object[] a) { return _istGanz(a[0]) ? (object) Math.Abs(_l(a[0])) : (object) Math.Abs(_d(a[0])); }
static object _b_POTENZ(params object[] a) { return _pow(a[0], a[1]); }
static object _b_LOGARITHMUS(params object[] a) { return a.Length > 1 && a[1] != null ? Math.Log(_d(a[0])) / Math.Log(_d(a[1])) : Math.Log(_d(a[0])); }
static object _b_MINIMUM(params object[] a) { var l = a.Length == 1 ? _iter(a[0]) : a.ToList(); object m = l[0]; foreach (var e in l) if (_cmp(e, m) < 0) m = e; return m; }
static object _b_MAXIMUM(params object[] a) { var l = a.Length == 1 ? _iter(a[0]) : a.ToList(); object m = l[0]; foreach (var e in l) if (_cmp(e, m) > 0) m = e; return m; }
static object _b_SUMME(params object[] a) { object s = 0L; foreach (var e in _iter(a[0])) s = _add(s, e); return s; }
static object _b_BODEN(params object[] a) { return (long) Math.Floor(_d(a[0])); }
static object _b_DECKE(params object[] a) { return (long) Math.Ceiling(_d(a[0])); }
static object _b_ZUFALL(params object[] a) { return _zufall.NextDouble(); }
static object _b_ZUFALL_BEREICH(params object[] a) { return _l(a[0]) + _zufall.NextInt64(_l(a[1]) - _l(a[0]) + 1); }
static object _b_GROSSBUCHSTABEN(params object[] a) { return _str(a[0]).ToUpperInvariant(); }
static object _b_KLEINBUCHSTABEN(params object[] a) { return _str(a[0]).ToLowerInvariant(); }
static object _b_ERSETZE(params object[] a) { return _textMethode(_str(a[0]), "replace", "ERSETZE", new[] { a[1], a[2] }); }
static object _b_TEILE(params object[] a) { return _teile(_str(a[0]), a.Length > 1 && a[1] != null ? _str(a[1]) : null); }
static object _b_TRIMME(params object[] a) { return _str(a[0]).Trim(); }
static object _b_ENTHAELT(params object[] a) { return _str(a[0]).Contains(_str(a[1])); }
static object _b_LAENGE(params object[] a) { return _laenge(a[0]); }
static object _b_FINDE(params object[] a) { return _textMethode(_str(a[0]), "find", "FINDE", new[] { a[1] }); }
static object _b_BEGINNT_MIT(params object[] a) { return _str(a[0]).StartsWith(_str(a[1]), StringComparison.Ordinal); }
static object _b_ENDET_MIT(params object[] a) { return _str(a[0]).EndsWith(_str(a[1]), StringComparison.Ordinal); }
static object _b_VERBINDE(params object[] a) { return string.Join(a.Length > 1 ? _str(a[1]) : "", _iter(a[0]).Select(_str)); }
static object _b_SORTIEREN(params object[] a) {
    object schluessel = a.Length > 1 ? a[1] : null;
    return _stabilSortiert(_iter(a[0]), schluessel == null ? (Func<object, object>) (x => x) : (x => _callFn(schluessel, x)));
}
static object _b_FILTERN(params object[] a) { return _iter(a[0]).Where(e => _truthy(_callFn(a[1], e))).ToList(); }
static object _b_UMWANDELN(params object[] a) { return _iter(a[0]).Select(e => _callFn(a[1], e)).ToList(); }
static object _b_UMKEHREN(params object[] a) { var r = _iter(a[0]); r.Reverse(); return r; }
static object _b_FLACH(params object[] a) { var r = new List<object>(); foreach (var e in _iter(a[0])) { if (e is List<object> l) r.AddRange(l); else r.Add(e); } return r; }
static object _b_EINDEUTIG(params object[] a) { var r = new List<object>(); foreach (var e in _iter(a[0])) if (!_enthaelt(r, e)) r.Add(e); return r; }
static object _b_AUFZAEHLEN(params object[] a) { long i = 0; return _iter(a[0]).Select(e => (object) new _Tupel(new[] { (object) (i++), e })).ToList(); }
static object _b_KOMBINIEREN(params object[] a) {
    var r = new List<object>();
    if (a.Length == 0) return r;
    var ls = a.Select(_iter).ToList();
    int n = ls.Min(l => l.Count);
    for (int i = 0; i < n; i++) r.Add(new _Tupel(ls.Select(l => l[i])));
    return r;
}
static object _b_ANHAENGEN(params object[] a) { var r = _iter(a[0]); r.AddRange(a.Skip(1)); return r; }
static object _b_BEREICH_LISTE(params object[] a) { return _b_BEREICH(a[0]); }
static Encoding _kod(object[] a, int i) { return Encoding.GetEncoding(a.Length > i ? _str(a[i]) : "utf-8"); }
static object _b_LESE_DATEI(params object[] a) {
    try { return File.ReadAllText(_str(a[0]), _kod(a, 1)); }
    catch (IOException) { throw new _ZuseFehler("Datei nicht lesbar: " + a[0]); }
}
static object _b_SCHREIBE_DATEI(params object[] a) {
    try { File.WriteAllText(_str(a[0]), _str(a[1]), _kod(a, 2) is UTF8Encoding ? new UTF8Encoding(false) : _kod(a, 2)); return null; }
    catch (IOException) { throw new _ZuseFehler("Datei nicht schreibbar: " + a[0]); }
}
static object _b_ERGAENZE_DATEI(params object[] a) {
    try { File.AppendAllText(_str(a[0]), _str(a[1]), _kod(a, 2) is UTF8Encoding ? new UTF8Encoding(false) : _kod(a, 2)); return null; }
    catch (IOException) { throw new _ZuseFehler("Datei nicht schreibbar: " + a[0]); }
}
static object _b_EXISTIERT(params object[] a) { return File.Exists(_str(a[0])) || Directory.Exists(_str(a[0])); }
static object _b_LESE_ZEILEN(params object[] a) {
    var r = Regex.Split((string) _b_LESE_DATEI(a), "\r\n|\n|\r").Cast<object>().ToList();
    if (r.Count > 0 && (string) r[r.Count - 1] == "") r.RemoveAt(r.Count - 1);
    return r;
}
static object _b_LOESCHE_DATEI(params object[] a) {
    try { File.Delete(_str(a[0])); return null; }
    catch (IOException) { throw new _ZuseFehler("Datei nicht loeschbar: " + a[0]); }
}
static object _b_IST_ZAHL(params object[] a) { return _istZahl(a[0]) && !(a[0] is bool); }
static object _b_IST_TEXT(params object[] a) { return a[0] is string; }
static object _b_IST_LISTE(params object[] a) { return a[0] is List<object> && !(a[0] is _Tupel); }
static object _b_IST_DICT(params object[] a) { return a[0] is _Dict; }
static object _b_IST_BOOL(params object[] a) { return a[0] is bool; }
static object _b_IST_NICHTS(params object[] a) { return a[0] == null; }
static object _b_ALS_ZAHL(params object[] a) {
    double d = _zahlAusText(a[0]);
    return d == Math.Round(d) && !double.IsInfinity(d) ? (object) (long) d : (object) d;
}
static object _b_ALS_TEXT(params object[] a) { return _str(a[0]); }
static object _b_ALLE(params object[] a) { return _iter(a[0]).All(_truthy); }
static object _b_IRGENDEIN(params object[] a) { return _iter(a[0]).Any(_truthy); }
static object _b_ZEICHENCODE(params object[] a) { return (long) char.ConvertToUtf32(_str(a[0]), 0); }
static object _b_ZEICHEN(params object[] a) { return char.ConvertFromUtf32(_i(a[0])); }
static object _b_HEX(params object[] a) { long v = _l(a[0]); return (v < 0 ? "-0x" : "0x") + Convert.ToString(Math.Abs(v), 16); }
static object _b_BIN(params object[] a) { long v = _l(a[0]); return (v < 0 ? "-0b" : "0b") + Convert.ToString(Math.Abs(v), 2); }
static object _b_OKT(params object[] a) { long v = _l(a[0]); return (v < 0 ? "-0o" : "0o") + Convert.ToString(Math.Abs(v), 8); }
static object _b_random_number(params object[] a) { return _b_ZUFALL_BEREICH(a); }
static object _b_wait(params object[] a) { System.Threading.Thread.Sleep((int) (_d(a[0]) * 1000)); return null; }

// ─── Stellvertreter fuer Grafik (Maler, Fenster, Spielfeld) ───
// Echte Grafik gibt es im C#-Backend nicht; die Aufrufe werden protokolliert.
public class _ZuseMaler : _Obj {
    public object forward(object n)  { Console.WriteLine("-> forward(" + _str(n) + ")"); return null; }
    public object backward(object n) { Console.WriteLine("<- backward(" + _str(n) + ")"); return null; }
    public object left(object n)     { Console.WriteLine("left(" + _str(n) + ")"); return null; }
    public object right(object n)    { Console.WriteLine("right(" + _str(n) + ")"); return null; }
    public object penup()            { Console.WriteLine("penup"); return null; }
    public object pendown()          { Console.WriteLine("pendown"); return null; }
    public object color(object c)    { Console.WriteLine("color: " + _str(c)); return null; }
    public object pensize(object d)  { Console.WriteLine("pensize: " + _str(d)); return null; }
    public object circle(object r)   { Console.WriteLine("circle: " + _str(r)); return null; }
    public object speed(object s)    { return null; }
    public object goto_(object x, object y) { Console.WriteLine("goto(" + _str(x) + ", " + _str(y) + ")"); return null; }
    public object done()             { Console.WriteLine("[Fertig]"); return null; }
}
public class _ZuseFenster : _Obj {
    public _ZuseFenster() { }
    public _ZuseFenster(object titel, object b, object h) { Console.WriteLine("[Fenster] " + _str(titel)); }
    public object new_canvas(object farbe) { Console.WriteLine("[Canvas] " + _str(farbe)); return null; }
    public object press_key(object taste, object aktion) { Console.WriteLine("[Taste] " + _str(taste)); return null; }
    public object after_time(object ms, object fn) { Console.WriteLine("[Timer] " + _str(ms) + "ms"); return null; }
    public object set_title(object t) { Console.WriteLine("[Titel] " + _str(t)); return null; }
    public object close() { Console.WriteLine("[Fenster geschlossen]"); return null; }
    public object run() { Console.WriteLine("[Mainloop]"); return null; }
}
public class _Spielfeld : _Obj {
    public _Spielfeld(params object[] a) { Console.WriteLine("[Spielfeld] Spiele werden im C#-Backend nicht unterstuetzt."); }
}
// ════════════════════ Ende der Laufzeit ════════════════════
'''
