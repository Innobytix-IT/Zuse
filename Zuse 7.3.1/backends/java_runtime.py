# FILE: backends/java_runtime.py
# Eingebettete Laufzeit fuer das Java-Backend.
#
# Zuse ist dynamisch typisiert und folgt bei Zahlen, Vergleichen und der
# Textdarstellung den Regeln von Python (der Interpreter ist in Python
# geschrieben). Diese Laufzeit bildet genau das in Java nach, damit ein
# uebersetztes Programm dieselbe Ausgabe erzeugt wie `zuse run`.
#
# Alle Werte sind Object: Long (Ganzzahl), Double, String, Boolean, null,
# ArrayList (Liste), LinkedHashMap (Dict), _Tupel, _Fn (Funktion) und
# _Obj (Instanzen eigener Klassen, Attribute in einer Map).

JAVA_LAUFZEIT = r'''
// ════════════════════ Zuse-Laufzeit ════════════════════
interface _Fn { Object call(Object[] a); }
interface _FnFabrik { _Fn mache(Object[] c); }

static class _ZuseFehler extends RuntimeException {
    _ZuseFehler(String m) { super(m); }
}

static class _Obj {
    final LinkedHashMap<String, Object> _attrs = new LinkedHashMap<>();
    public String toString() { return "<" + getClass().getSimpleName() + " Objekt>"; }
}

static class _Tupel extends ArrayList<Object> {
    _Tupel(Collection<?> c) { super(c); }
}

static class _Modul extends _Obj {
    final String name;
    _Modul(String n) { name = n; }
    public String toString() { return "<Modul " + name + ">"; }
}

static final Scanner _scanner = new Scanner(System.in, "UTF-8");
static final Random _zufall = new Random();

static void _start() {
    try {
        System.setOut(new java.io.PrintStream(new java.io.FileOutputStream(java.io.FileDescriptor.out), true, "UTF-8"));
    } catch (java.io.UnsupportedEncodingException e) { /* bleibt beim Standard */ }
}

// ─── Typen ───
static boolean _istGanz(Object o) {
    return o instanceof Long || o instanceof Integer || o instanceof Short || o instanceof Byte || o instanceof Boolean;
}
static boolean _istZahl(Object o) { return o instanceof Number || o instanceof Boolean; }
static long _l(Object o) {
    if (o instanceof Boolean) return ((Boolean) o) ? 1 : 0;
    if (o instanceof Number) return ((Number) o).longValue();
    throw new _ZuseFehler("Zahl erwartet, gefunden: " + _typname(o));
}
static double _d(Object o) {
    if (o instanceof Boolean) return ((Boolean) o) ? 1 : 0;
    if (o instanceof Number) return ((Number) o).doubleValue();
    throw new _ZuseFehler("Zahl erwartet, gefunden: " + _typname(o));
}
static int _i(Object o) { return (int) _l(o); }
static String _typname(Object o) {
    if (o == null) return "NoneType";
    if (o instanceof Boolean) return "bool";
    if (_istGanz(o)) return "int";
    if (o instanceof Number) return "float";
    if (o instanceof String) return "str";
    if (o instanceof _Tupel) return "tuple";
    if (o instanceof List) return "list";
    if (o instanceof Map) return "dict";
    if (o instanceof _Fn) return "function";
    return o.getClass().getSimpleName();
}

// ─── Darstellung (wie Pythons str/repr) ───
static String _fmtD(double d) {
    if (Double.isNaN(d)) return "nan";
    if (Double.isInfinite(d)) return d > 0 ? "inf" : "-inf";
    if (d == 0) return (1 / d < 0) ? "-0.0" : "0.0";
    java.math.BigDecimal b = new java.math.BigDecimal(Double.toString(d)).stripTrailingZeros();
    int exp = b.precision() - b.scale() - 1;
    if (exp < -4 || exp >= 16) {
        String ziffern = b.unscaledValue().abs().toString();
        String m = ziffern.substring(0, 1) + (ziffern.length() > 1 ? "." + ziffern.substring(1) : "");
        return (d < 0 ? "-" : "") + m + "e" + (exp < 0 ? "-" : "+") + (Math.abs(exp) < 10 ? "0" : "") + Math.abs(exp);
    }
    String s = b.toPlainString();
    if (!s.contains(".")) s += ".0";
    return s;
}
static String _str(Object o) {
    if (o == null) return "None";
    if (o instanceof Boolean) return ((Boolean) o) ? "True" : "False";
    if (o instanceof Double || o instanceof Float) return _fmtD(((Number) o).doubleValue());
    if (o instanceof String) return (String) o;
    if (o instanceof List || o instanceof Map) return _repr(o);
    return String.valueOf(o);
}
static String _repr(Object o) {
    if (o instanceof String) {
        String s = (String) o;
        char q = (s.indexOf('\'') >= 0 && s.indexOf('"') < 0) ? '"' : '\'';
        StringBuilder sb = new StringBuilder().append(q);
        for (char c : s.toCharArray()) {
            if (c == '\\') sb.append("\\\\");
            else if (c == q) sb.append('\\').append(c);
            else if (c == '\n') sb.append("\\n");
            else if (c == '\t') sb.append("\\t");
            else sb.append(c);
        }
        return sb.append(q).toString();
    }
    if (o instanceof _Tupel) {
        List<Object> l = (List<Object>) o;
        StringJoiner j = new StringJoiner(", ", "(", l.size() == 1 ? ",)" : ")");
        for (Object e : l) j.add(_repr(e));
        return j.toString();
    }
    if (o instanceof List) {
        StringJoiner j = new StringJoiner(", ", "[", "]");
        for (Object e : (List<Object>) o) j.add(_repr(e));
        return j.toString();
    }
    if (o instanceof Map) {
        StringJoiner j = new StringJoiner(", ", "{", "}");
        for (Map.Entry<Object, Object> e : ((Map<Object, Object>) o).entrySet()) j.add(_repr(e.getKey()) + ": " + _repr(e.getValue()));
        return j.toString();
    }
    return _str(o);
}
static void _ausgabe(Object o) { System.out.println(_str(o)); }
static void _ignoriere(Object o) { }

// ─── Rechnen ───
static Object _add(Object a, Object b) {
    if (a instanceof String || b instanceof String) return _str(a) + _str(b);
    if (a instanceof List && b instanceof List) { List<Object> r = new ArrayList<>((List<Object>) a); r.addAll((List<Object>) b); return r; }
    if (_istGanz(a) && _istGanz(b)) return _l(a) + _l(b);
    return _d(a) + _d(b);
}
static Object _sub(Object a, Object b) {
    if (_istGanz(a) && _istGanz(b)) return _l(a) - _l(b);
    return _d(a) - _d(b);
}
static Object _mul(Object a, Object b) {
    if (a instanceof String && _istGanz(b)) return ((String) a).repeat((int) Math.max(0, _l(b)));
    if (b instanceof String && _istGanz(a)) return ((String) b).repeat((int) Math.max(0, _l(a)));
    if (a instanceof List && _istGanz(b)) { List<Object> r = new ArrayList<>(); for (long i = 0; i < _l(b); i++) r.addAll((List<Object>) a); return r; }
    if (_istGanz(a) && _istGanz(b)) return _l(a) * _l(b);
    return _d(a) * _d(b);
}
static Object _div(Object a, Object b) {
    if (_d(b) == 0) throw new _ZuseFehler("Division durch Null");
    return _d(a) / _d(b);
}
static Object _mod(Object a, Object b) {
    if (_d(b) == 0) throw new _ZuseFehler("Division durch Null");
    if (_istGanz(a) && _istGanz(b)) return Math.floorMod(_l(a), _l(b));
    double x = _d(a), y = _d(b);
    return x - y * Math.floor(x / y);
}
static Object _pow(Object a, Object b) {
    if (_istGanz(a) && _istGanz(b) && _l(b) >= 0) {
        long basis = _l(a), e = _l(b), r = 1;
        try {
            for (long i = 0; i < e; i++) r = Math.multiplyExact(r, basis);
            return r;
        } catch (ArithmeticException ueberlauf) { return Math.pow(basis, e); }
    }
    return Math.pow(_d(a), _d(b));
}
static Object _neg(Object a) { return _istGanz(a) ? (Object) (-_l(a)) : (Object) (-_d(a)); }

// ─── Vergleichen ───
static boolean _eq(Object a, Object b) {
    if (_istZahl(a) && _istZahl(b)) {
        if (_istGanz(a) && _istGanz(b)) return _l(a) == _l(b);
        return _d(a) == _d(b);
    }
    return Objects.equals(a, b);
}
static int _cmp(Object a, Object b) {
    if (_istZahl(a) && _istZahl(b)) {
        if (_istGanz(a) && _istGanz(b)) return Long.compare(_l(a), _l(b));
        return Double.compare(_d(a), _d(b));
    }
    if (a instanceof String && b instanceof String) return Integer.signum(((String) a).compareTo((String) b));
    if (a instanceof List && b instanceof List) {
        List<Object> x = (List<Object>) a, y = (List<Object>) b;
        for (int i = 0; i < Math.min(x.size(), y.size()); i++) { int c = _cmp(x.get(i), y.get(i)); if (c != 0) return c; }
        return Integer.compare(x.size(), y.size());
    }
    throw new _ZuseFehler("Vergleich nicht moeglich zwischen " + _typname(a) + " und " + _typname(b));
}
static boolean _truthy(Object v) {
    if (v == null) return false;
    if (v instanceof Boolean) return (Boolean) v;
    if (v instanceof Number) return ((Number) v).doubleValue() != 0;
    if (v instanceof String) return !((String) v).isEmpty();
    if (v instanceof Collection) return !((Collection<?>) v).isEmpty();
    if (v instanceof Map) return !((Map<?, ?>) v).isEmpty();
    return true;
}
static boolean _enthaelt(Object behaelter, Object x) {
    if (behaelter instanceof String) return ((String) behaelter).contains(_str(x));
    if (behaelter instanceof Map) return ((Map<?, ?>) behaelter).containsKey(x);
    for (Object e : _iter(behaelter)) if (_eq(e, x)) return true;
    return false;
}

// ─── Listen, Texte, Dicts ───
static List<Object> _liste(Object... e) { return new ArrayList<>(Arrays.asList(e)); }
static Map<Object, Object> _dict(Object... kv) {
    Map<Object, Object> m = new LinkedHashMap<>();
    for (int i = 0; i + 1 < kv.length; i += 2) m.put(kv[i], kv[i + 1]);
    return m;
}
static int _pos(long i, int n) {
    long p = i < 0 ? i + n : i;
    if (p < 0 || p >= n) throw new _ZuseFehler("Ungueltiger Index: " + i);
    return (int) p;
}
static Object _idx(Object o, Object i) {
    if (o instanceof List) { List<Object> l = (List<Object>) o; return l.get(_pos(_l(i), l.size())); }
    if (o instanceof String) { String s = (String) o; int p = _pos(_l(i), s.length()); return s.substring(p, p + 1); }
    if (o instanceof Map) {
        Map<Object, Object> m = (Map<Object, Object>) o;
        if (!m.containsKey(i)) throw new _ZuseFehler("Ungueltiger Index: " + _repr(i));
        return m.get(i);
    }
    throw new _ZuseFehler("Ungueltiger Index: " + _repr(i));
}
static void _setIdx(Object o, Object i, Object v) {
    if (o instanceof List) { List<Object> l = (List<Object>) o; l.set(_pos(_l(i), l.size()), v); return; }
    if (o instanceof Map) { ((Map<Object, Object>) o).put(i, v); return; }
    throw new _ZuseFehler("Zuweisung per Index nicht moeglich bei " + _typname(o));
}
static int[] _grenzen(Object start, Object ende, int n) {
    long s = start == null ? 0 : _l(start), e = ende == null ? n : _l(ende);
    if (s < 0) s += n; if (e < 0) e += n;
    s = Math.max(0, Math.min(s, n)); e = Math.max(0, Math.min(e, n));
    return new int[] { (int) s, (int) Math.max(s, e) };
}
static Object _slice(Object o, Object start, Object ende) {
    if (o instanceof String) { String s = (String) o; int[] g = _grenzen(start, ende, s.length()); return s.substring(g[0], g[1]); }
    if (o instanceof List) { List<Object> l = (List<Object>) o; int[] g = _grenzen(start, ende, l.size()); return new ArrayList<>(l.subList(g[0], g[1])); }
    throw new _ZuseFehler("Slicing nicht moeglich bei " + _typname(o));
}
static long _laenge(Object o) {
    if (o instanceof String) return ((String) o).codePointCount(0, ((String) o).length());
    if (o instanceof Collection) return ((Collection<?>) o).size();
    if (o instanceof Map) return ((Map<?, ?>) o).size();
    throw new _ZuseFehler("Objekt vom Typ '" + _typname(o) + "' hat keine Laenge");
}
static List<Object> _iter(Object o) {
    if (o instanceof List) return new ArrayList<>((List<Object>) o);
    if (o instanceof String) { List<Object> r = new ArrayList<>(); ((String) o).codePoints().forEach(c -> r.add(new String(Character.toChars(c)))); return r; }
    if (o instanceof Map) return new ArrayList<>(((Map<Object, Object>) o).keySet());
    if (o instanceof Collection) return new ArrayList<>((Collection<Object>) o);
    throw new _ZuseFehler("Objekt ist nicht iterierbar.");
}
static Object[] _entpacke(Object o, int n) {
    List<Object> l = _iter(o);
    if (l.size() != n) throw new _ZuseFehler("Mehrfachzuweisung: " + n + " Ziele, aber " + l.size() + " Werte");
    return l.toArray();
}
static List<Object> _teile(String s, String trenner) {
    List<Object> r = new ArrayList<>();
    if (trenner == null) { for (String t : s.trim().split("\\s+")) if (!t.isEmpty()) r.add(t); return r; }
    if (trenner.isEmpty()) throw new _ZuseFehler("Leerer Trenner");
    int von = 0, p;
    while ((p = s.indexOf(trenner, von)) >= 0) { r.add(s.substring(von, p)); von = p + trenner.length(); }
    r.add(s.substring(von));
    return r;
}

// ─── Attribute und Methoden ───
static String _jname(String n) { return _JAVA_RESERVIERT.contains(n) ? n + "_" : n; }
static final Set<String> _JAVA_RESERVIERT = new HashSet<>(Arrays.asList(__RESERVIERT__));
static final Map<String, String> _METHODEN = new HashMap<>();
static { __METHODEN__ }

static java.lang.reflect.Method _finde(Class<?> k, String name, int n) {
    String jn = _jname(name);
    for (java.lang.reflect.Method m : k.getMethods())
        if ((m.getName().equals(name) || m.getName().equals(jn)) && m.getParameterCount() == n && m.getDeclaringClass() != Object.class) return m;
    return null;
}
static Object _rufe(java.lang.reflect.Method m, Object o, Object[] a) {
    try { m.setAccessible(true); return m.invoke(o, a); }
    catch (java.lang.reflect.InvocationTargetException e) {
        Throwable u = e.getCause();
        if (u instanceof RuntimeException) throw (RuntimeException) u;
        if (u instanceof Error) throw (Error) u;
        throw new _ZuseFehler(String.valueOf(u));
    } catch (IllegalAccessException e) { throw new _ZuseFehler(e.toString()); }
}
static Object _get(Object o, String name) {
    if (o instanceof _Modul) return _modulWert((_Modul) o, name);
    if (o instanceof _Obj) {
        _Obj z = (_Obj) o;
        if (z._attrs.containsKey(name)) return z._attrs.get(name);
        for (java.lang.reflect.Method m : o.getClass().getMethods())
            if (m.getName().equals(_jname(name)) && m.getDeclaringClass() != Object.class) {
                final java.lang.reflect.Method mm = m;
                return (_Fn) (a) -> _rufe(mm, o, a);
            }
    }
    throw new _ZuseFehler("Attribut '" + name + "' nicht gefunden.");
}
static void _set(Object o, String name, Object v) {
    if (o instanceof _Obj) { ((_Obj) o)._attrs.put(name, v); return; }
    throw new _ZuseFehler("Attribut '" + name + "' kann nicht gesetzt werden.");
}
static Object _callFn(Object f, Object... a) {
    if (f instanceof _Fn) return ((_Fn) f).call(a);
    throw new _ZuseFehler("'" + _typname(f) + "' ist keine Funktion.");
}
static Object _undefiniert(String name) { throw new _ZuseFehler("Variable '" + name + "' ist nicht definiert."); }

static Object _call(Object o, String name, Object... a) {
    if (o instanceof _Modul) return _modulAufruf((_Modul) o, name, a);
    if (o instanceof _Obj) {
        _Obj z = (_Obj) o;
        if (z._attrs.get(name) instanceof _Fn) return ((_Fn) z._attrs.get(name)).call(a);
        java.lang.reflect.Method m = _finde(o.getClass(), name, a.length);
        if (m != null) return _rufe(m, o, a);
        throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
    }
    String py = _METHODEN.getOrDefault(name, name);
    if (o instanceof List) return _listenMethode((List<Object>) o, py, name, a);
    if (o instanceof String) return _textMethode((String) o, py, name, a);
    if (o instanceof Map) return _dictMethode((Map<Object, Object>) o, py, name, a);
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}
static Object _listenMethode(List<Object> l, String py, String name, Object[] a) {
    switch (py) {
        case "append": l.add(a[0]); return null;
        case "insert": l.add((int) Math.max(0, Math.min(_pos2(_l(a[0]), l.size()), l.size())), a[1]); return null;
        case "remove": for (int i = 0; i < l.size(); i++) if (_eq(l.get(i), a[0])) { l.remove(i); return null; } throw new _ZuseFehler("Element nicht in Liste");
        case "pop": return l.remove(a.length == 0 ? l.size() - 1 : _pos(_l(a[0]), l.size()));
        case "sort": l.sort((x, y) -> _cmp(x, y)); return null;
        case "reverse": Collections.reverse(l); return null;
        case "index": for (int i = 0; i < l.size(); i++) if (_eq(l.get(i), a[0])) return (long) i; throw new _ZuseFehler("Element nicht in Liste");
        case "count": { long n = 0; for (Object e : l) if (_eq(e, a[0])) n++; return n; }
        case "clear": l.clear(); return null;
        case "copy": return new ArrayList<>(l);
        case "extend": l.addAll(_iter(a[0])); return null;
        case "__len__": return (long) l.size();
        case "__contains__": return _enthaelt(l, a[0]);
    }
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}
static long _pos2(long i, int n) { return i < 0 ? i + n : i; }
static Object _textMethode(String s, String py, String name, Object[] a) {
    switch (py) {
        case "upper": return s.toUpperCase();
        case "lower": return s.toLowerCase();
        case "replace": return s.replace(_str(a[0]), _str(a[1]));
        case "split": return _teile(s, a.length == 0 || a[0] == null ? null : _str(a[0]));
        case "strip": return s.strip();
        case "startswith": return s.startsWith(_str(a[0]));
        case "endswith": return s.endsWith(_str(a[0]));
        case "find": return (long) s.indexOf(_str(a[0]));
        case "__contains__": return s.contains(_str(a[0]));
        case "__len__": return _laenge(s);
        case "count": { long n = 0; int p = 0; String t = _str(a[0]); if (t.isEmpty()) return (long) s.length() + 1; while ((p = s.indexOf(t, p)) >= 0) { n++; p += t.length(); } return n; }
        case "join": { StringJoiner j = new StringJoiner(s); for (Object e : _iter(a[0])) j.add(_str(e)); return j.toString(); }
        case "format": return _format(s, a);
        case "isdigit": return !s.isEmpty() && s.chars().allMatch(Character::isDigit);
        case "capitalize": return s.isEmpty() ? s : s.substring(0, 1).toUpperCase() + s.substring(1).toLowerCase();
    }
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}
static Object _dictMethode(Map<Object, Object> m, String py, String name, Object[] a) {
    switch (py) {
        case "keys": return new ArrayList<>(m.keySet());
        case "values": return new ArrayList<>(m.values());
        case "items": { List<Object> r = new ArrayList<>(); for (Map.Entry<Object, Object> e : m.entrySet()) r.add(new _Tupel(Arrays.asList(e.getKey(), e.getValue()))); return r; }
        case "get": return m.containsKey(a[0]) ? m.get(a[0]) : (a.length > 1 ? a[1] : null);
        case "pop": { if (!m.containsKey(a[0])) { if (a.length > 1) return a[1]; throw new _ZuseFehler("Schluessel nicht gefunden: " + _repr(a[0])); } return m.remove(a[0]); }
        case "update": m.putAll((Map<Object, Object>) a[0]); return null;
        case "clear": m.clear(); return null;
        case "copy": return new LinkedHashMap<>(m);
        case "__contains__": return m.containsKey(a[0]);
        case "__len__": return (long) m.size();
    }
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}

// ─── Module (BENUTZE mathe / zufall / zeit) ───
static _Modul _modul(String name) { return new _Modul(name); }
static Object _modulWert(_Modul m, String name) {
    if (m.name.equals("mathe") && name.equals("pi")) return Math.PI;
    if (m.name.equals("mathe") && name.equals("e")) return Math.E;
    if (m.name.equals("sys") && name.equals("platform")) {
        String os = System.getProperty("os.name", "").toLowerCase();
        return os.startsWith("windows") ? "win32" : os.startsWith("mac") ? "darwin" : "linux";
    }
    if (m.name.equals("datum") && name.equals("datetime")) return new _Modul("datum.datetime");
    final String n = name;
    return (_Fn) (a) -> _modulAufruf(m, n, a);
}
static Object _modulAufruf(_Modul m, String name, Object[] a) {
    switch (m.name + "." + name) {
        case "mathe.sqrt": return Math.sqrt(_d(a[0]));
        case "mathe.sin": return Math.sin(_d(a[0]));
        case "mathe.cos": return Math.cos(_d(a[0]));
        case "mathe.tan": return Math.tan(_d(a[0]));
        case "mathe.floor": return (long) Math.floor(_d(a[0]));
        case "mathe.ceil": return (long) Math.ceil(_d(a[0]));
        case "mathe.pow": return Math.pow(_d(a[0]), _d(a[1]));
        case "mathe.fabs": return Math.abs(_d(a[0]));
        case "mathe.log": return a.length > 1 ? Math.log(_d(a[0])) / Math.log(_d(a[1])) : Math.log(_d(a[0]));
        case "zufall.random": return _zufall.nextDouble();
        case "zufall.randint": return _l(a[0]) + (long) _zufall.nextInt((int) (_l(a[1]) - _l(a[0]) + 1));
        case "zufall.uniform": return _d(a[0]) + _zufall.nextDouble() * (_d(a[1]) - _d(a[0]));
        case "zufall.choice": { List<Object> l = _iter(a[0]); return l.get(_zufall.nextInt(l.size())); }
        case "zufall.shuffle": Collections.shuffle((List<Object>) a[0], _zufall); return null;
        case "zeit.time": return System.currentTimeMillis() / 1000.0;
        case "json.dumps": return _jsonSchreibe(a[0]);
        case "json.loads": { int[] pos = {0}; return _jsonLies(_str(a[0]), pos); }
        case "re.findall": {
            java.util.regex.Matcher t = java.util.regex.Pattern.compile(_str(a[0])).matcher(_str(a[1]));
            List<Object> r = new ArrayList<>();
            while (t.find()) {
                if (t.groupCount() == 0) r.add(t.group());
                else if (t.groupCount() == 1) r.add(t.group(1));
                else { List<Object> g = new ArrayList<>(); for (int i = 1; i <= t.groupCount(); i++) g.add(t.group(i)); r.add(new _Tupel(g)); }
            }
            return r;
        }
        case "datum.datetime.now": {
            java.time.LocalDateTime j = java.time.LocalDateTime.now();
            _Obj d = new _Obj();
            d._attrs.put("year", (long) j.getYear()); d._attrs.put("month", (long) j.getMonthValue()); d._attrs.put("day", (long) j.getDayOfMonth());
            d._attrs.put("hour", (long) j.getHour()); d._attrs.put("minute", (long) j.getMinute()); d._attrs.put("second", (long) j.getSecond());
            return d;
        }
        case "zeit.sleep": try { Thread.sleep((long) (_d(a[0]) * 1000)); } catch (InterruptedException e) { } return null;
    }
    throw new _ZuseFehler("Modul '" + m.name + "' hat keine Funktion '" + name + "' (im Java-Backend nicht verfuegbar).");
}

// ─── JSON (wie Pythons json.dumps/json.loads mit Standardeinstellungen) ───
static String _jsonSchreibe(Object o) {
    if (o == null) return "null";
    if (o instanceof Boolean) return ((Boolean) o) ? "true" : "false";
    if (o instanceof Double || o instanceof Float) return _fmtD(((Number) o).doubleValue());
    if (o instanceof Number) return String.valueOf(o);
    if (o instanceof String) {
        StringBuilder sb = new StringBuilder("\"");
        for (char c : ((String) o).toCharArray()) {
            if (c == '"') sb.append("\\\""); else if (c == '\\') sb.append("\\\\");
            else if (c == '\n') sb.append("\\n"); else if (c == '\t') sb.append("\\t");
            else if (c < 32 || c > 126) sb.append(String.format("\\u%04x", (int) c)); else sb.append(c);
        }
        return sb.append('"').toString();
    }
    if (o instanceof List) { StringJoiner j = new StringJoiner(", ", "[", "]"); for (Object e : (List<Object>) o) j.add(_jsonSchreibe(e)); return j.toString(); }
    if (o instanceof Map) { StringJoiner j = new StringJoiner(", ", "{", "}"); for (Map.Entry<Object, Object> e : ((Map<Object, Object>) o).entrySet()) j.add(_jsonSchreibe(_str(e.getKey())) + ": " + _jsonSchreibe(e.getValue())); return j.toString(); }
    throw new _ZuseFehler("Objekt vom Typ " + _typname(o) + " ist nicht JSON-faehig");
}
static void _jsonLeer(String s, int[] p) { while (p[0] < s.length() && Character.isWhitespace(s.charAt(p[0]))) p[0]++; }
static Object _jsonLies(String s, int[] p) {
    _jsonLeer(s, p);
    if (p[0] >= s.length()) throw new _ZuseFehler("JSON unvollstaendig");
    char c = s.charAt(p[0]);
    if (c == '{') {
        Map<Object, Object> m = new LinkedHashMap<>(); p[0]++; _jsonLeer(s, p);
        if (s.charAt(p[0]) == '}') { p[0]++; return m; }
        while (true) {
            Object k = _jsonLies(s, p); _jsonLeer(s, p); p[0]++;
            m.put(k, _jsonLies(s, p)); _jsonLeer(s, p);
            if (s.charAt(p[0]++) == '}') return m;
        }
    }
    if (c == '[') {
        List<Object> l = new ArrayList<>(); p[0]++; _jsonLeer(s, p);
        if (s.charAt(p[0]) == ']') { p[0]++; return l; }
        while (true) { l.add(_jsonLies(s, p)); _jsonLeer(s, p); if (s.charAt(p[0]++) == ']') return l; }
    }
    if (c == '"') {
        StringBuilder sb = new StringBuilder(); p[0]++;
        while (s.charAt(p[0]) != '"') {
            char z = s.charAt(p[0]++);
            if (z == '\\') {
                char e = s.charAt(p[0]++);
                if (e == 'n') sb.append('\n'); else if (e == 't') sb.append('\t');
                else if (e == 'u') { sb.append((char) Integer.parseInt(s.substring(p[0], p[0] + 4), 16)); p[0] += 4; }
                else sb.append(e);
            } else sb.append(z);
        }
        p[0]++;
        return sb.toString();
    }
    if (s.startsWith("true", p[0])) { p[0] += 4; return true; }
    if (s.startsWith("false", p[0])) { p[0] += 5; return false; }
    if (s.startsWith("null", p[0])) { p[0] += 4; return null; }
    int start = p[0];
    while (p[0] < s.length() && "+-0123456789.eE".indexOf(s.charAt(p[0])) >= 0) p[0]++;
    String zahl = s.substring(start, p[0]);
    if (zahl.isEmpty()) throw new _ZuseFehler("Ungueltiges JSON bei Position " + start);
    return (zahl.contains(".") || zahl.contains("e") || zahl.contains("E")) ? (Object) Double.parseDouble(zahl) : (Object) Long.parseLong(zahl);
}

// ─── Eingabe und Fehler ───
static Object _eingabe(Object prompt, boolean zahl) {
    System.out.print(_str(prompt));
    System.out.flush();
    if (!_scanner.hasNextLine()) throw new _ZuseFehler("Keine Eingabe mehr vorhanden (Ende der Eingabe).");
    String zeile = _scanner.nextLine();
    if (!zahl) return zeile;
    try {
        double d = Double.parseDouble(zeile.trim());
        if (!Double.isInfinite(d) && d == Math.rint(d)) return (long) d;
        return d;
    } catch (NumberFormatException e) { return 0L; }
}
static String _fehlertext(Throwable e) {
    if (e instanceof StackOverflowError) return "Maximale Rekursionstiefe ueberschritten.";
    if (e instanceof _ZuseFehler) return e.getMessage();
    return e.getMessage() != null ? e.getMessage() : e.getClass().getSimpleName();
}

// ─── FORMAT (Teilmenge von Pythons str.format) ───
static String _format(String t, Object... a) {
    StringBuilder sb = new StringBuilder();
    int auto = 0;
    for (int i = 0; i < t.length(); i++) {
        char c = t.charAt(i);
        if (c == '{' && i + 1 < t.length() && t.charAt(i + 1) == '{') { sb.append('{'); i++; continue; }
        if (c == '}' && i + 1 < t.length() && t.charAt(i + 1) == '}') { sb.append('}'); i++; continue; }
        if (c != '{') { sb.append(c); continue; }
        int ende = t.indexOf('}', i);
        if (ende < 0) throw new _ZuseFehler("FORMAT: '}' fehlt");
        String feld = t.substring(i + 1, ende), spec = "";
        int dp = feld.indexOf(':');
        if (dp >= 0) { spec = feld.substring(dp + 1); feld = feld.substring(0, dp); }
        Object wert = feld.isEmpty() ? a[auto++] : a[Integer.parseInt(feld.trim())];
        sb.append(_formatWert(wert, spec));
        i = ende;
    }
    return sb.toString();
}
static String _formatWert(Object w, String spec) {
    if (spec.isEmpty()) return _str(w);
    java.util.regex.Matcher m = java.util.regex.Pattern.compile("(?:(.)?([<>^]))?(0)?(\\d+)?(,)?(?:\\.(\\d+))?([dfe%s])?").matcher(spec);
    if (!m.matches()) return _str(w);
    String fill = m.group(1) != null ? m.group(1) : (m.group(3) != null ? "0" : " ");
    String align = m.group(2) != null ? m.group(2) : (w instanceof String ? "<" : ">");
    int breite = m.group(4) != null ? Integer.parseInt(m.group(4)) : 0;
    boolean komma = m.group(5) != null;
    Integer genau = m.group(6) != null ? Integer.parseInt(m.group(6)) : null;
    String typ = m.group(7);
    String s;
    if ("f".equals(typ) || ("%".equals(typ)) || (typ == null && genau != null && _istZahl(w))) {
        double d = _d(w) * ("%".equals(typ) ? 100 : 1);
        s = new java.math.BigDecimal(d).setScale(genau != null ? genau : 6, java.math.RoundingMode.HALF_EVEN).toPlainString();
        if (komma) { String[] teile = s.split("\\."); s = String.format(Locale.ROOT, "%,d", Long.parseLong(teile[0])) + (teile.length > 1 ? "." + teile[1] : ""); }
        if ("%".equals(typ)) s += "%";
    } else if ("e".equals(typ)) {
        s = String.format(Locale.ROOT, "%." + (genau != null ? genau : 6) + "e", _d(w));
    } else if ("d".equals(typ) || (komma && _istGanz(w))) {
        s = komma ? String.format(Locale.ROOT, "%,d", _l(w)) : String.valueOf(_l(w));
    } else {
        s = _str(w);
        if (genau != null && w instanceof String && s.length() > genau) s = s.substring(0, genau);
    }
    int fehlt = breite - s.length();
    if (fehlt <= 0) return s;
    String pad = fill.repeat(fehlt);
    if (align.equals("<")) return s + pad;
    if (align.equals("^")) return fill.repeat(fehlt / 2) + s + fill.repeat(fehlt - fehlt / 2);
    return pad + s;
}

// ─── Eingebaute Funktionen ───
static Object _arg(Object[] a, int i, Object standard) { return a.length > i ? a[i] : standard; }
static Object _b_str(Object... a) { return _str(a[0]); }
static Object _b_int(Object... a) { return a[0] instanceof String ? (long) Double.parseDouble(((String) a[0]).trim()) : (long) _d(a[0]); }
static Object _b_float(Object... a) { return a[0] instanceof String ? Double.parseDouble(((String) a[0]).trim()) : _d(a[0]); }
static Object _b_len(Object... a) { return _laenge(a[0]); }
static Object _b_typ(Object... a) { return _typname(a[0]); }
static Object _b_liste(Object... a) { return new ArrayList<Object>(); }
static Object _b_dict(Object... a) { return new LinkedHashMap<Object, Object>(); }
static Object _b_BEREICH(Object... a) {
    long start = a.length > 1 ? _l(a[0]) : 0, stop = a.length > 1 ? _l(a[1]) : _l(a[0]), schritt = a.length > 2 ? _l(a[2]) : 1;
    if (schritt == 0) throw new _ZuseFehler("BEREICH: Schrittweite darf nicht 0 sein");
    List<Object> r = new ArrayList<>();
    for (long i = start; schritt > 0 ? i < stop : i > stop; i += schritt) r.add(i);
    return r;
}
static Object _b_FORMAT(Object... a) { return _format(_str(a[0]), Arrays.copyOfRange(a, 1, a.length)); }
static Object _b_WURZEL(Object... a) { return Math.sqrt(_d(a[0])); }
static Object _b_SINUS(Object... a) { return Math.sin(_d(a[0])); }
static Object _b_COSINUS(Object... a) { return Math.cos(_d(a[0])); }
static Object _b_TANGENS(Object... a) { return Math.tan(_d(a[0])); }
static Object _b_RUNDEN(Object... a) {
    int n = a.length > 1 ? _i(a[1]) : 0;
    java.math.BigDecimal b = (_istGanz(a[0]) ? new java.math.BigDecimal(_l(a[0])) : new java.math.BigDecimal(_d(a[0]))).setScale(n, java.math.RoundingMode.HALF_EVEN);
    return _istGanz(a[0]) ? (Object) b.longValue() : (Object) b.doubleValue();
}
static Object _b_ABSOLUT(Object... a) { return _istGanz(a[0]) ? (Object) Math.abs(_l(a[0])) : (Object) Math.abs(_d(a[0])); }
static Object _b_POTENZ(Object... a) { return _pow(a[0], a[1]); }
static Object _b_LOGARITHMUS(Object... a) { return a.length > 1 && a[1] != null ? Math.log(_d(a[0])) / Math.log(_d(a[1])) : Math.log(_d(a[0])); }
static Object _b_MINIMUM(Object... a) { List<Object> l = a.length == 1 ? _iter(a[0]) : Arrays.asList(a); Object m = l.get(0); for (Object e : l) if (_cmp(e, m) < 0) m = e; return m; }
static Object _b_MAXIMUM(Object... a) { List<Object> l = a.length == 1 ? _iter(a[0]) : Arrays.asList(a); Object m = l.get(0); for (Object e : l) if (_cmp(e, m) > 0) m = e; return m; }
static Object _b_SUMME(Object... a) { Object s = 0L; for (Object e : _iter(a[0])) s = _add(s, e); return s; }
static Object _b_BODEN(Object... a) { return (long) Math.floor(_d(a[0])); }
static Object _b_DECKE(Object... a) { return (long) Math.ceil(_d(a[0])); }
static Object _b_ZUFALL(Object... a) { return _zufall.nextDouble(); }
static Object _b_ZUFALL_BEREICH(Object... a) { return _l(a[0]) + (long) _zufall.nextInt((int) (_l(a[1]) - _l(a[0]) + 1)); }
static Object _b_GROSSBUCHSTABEN(Object... a) { return _str(a[0]).toUpperCase(); }
static Object _b_KLEINBUCHSTABEN(Object... a) { return _str(a[0]).toLowerCase(); }
static Object _b_ERSETZE(Object... a) { return _str(a[0]).replace(_str(a[1]), _str(a[2])); }
static Object _b_TEILE(Object... a) { return _teile(_str(a[0]), a.length > 1 && a[1] != null ? _str(a[1]) : null); }
static Object _b_TRIMME(Object... a) { return _str(a[0]).strip(); }
static Object _b_ENTHAELT(Object... a) { return _str(a[0]).contains(_str(a[1])); }
static Object _b_LAENGE(Object... a) { return _laenge(a[0]); }
static Object _b_FINDE(Object... a) { return (long) _str(a[0]).indexOf(_str(a[1])); }
static Object _b_BEGINNT_MIT(Object... a) { return _str(a[0]).startsWith(_str(a[1])); }
static Object _b_ENDET_MIT(Object... a) { return _str(a[0]).endsWith(_str(a[1])); }
static Object _b_VERBINDE(Object... a) { StringJoiner j = new StringJoiner(a.length > 1 ? _str(a[1]) : ""); for (Object e : _iter(a[0])) j.add(_str(e)); return j.toString(); }
static Object _b_SORTIEREN(Object... a) {
    final Object schluessel = a.length > 1 ? a[1] : null;
    return _iter(a[0]).stream().sorted((x, y) -> schluessel == null ? _cmp(x, y) : _cmp(_callFn(schluessel, x), _callFn(schluessel, y))).collect(java.util.stream.Collectors.toCollection(ArrayList::new));
}
static Object _b_FILTERN(Object... a) { List<Object> r = new ArrayList<>(); for (Object e : _iter(a[0])) if (_truthy(_callFn(a[1], e))) r.add(e); return r; }
static Object _b_UMWANDELN(Object... a) { List<Object> r = new ArrayList<>(); for (Object e : _iter(a[0])) r.add(_callFn(a[1], e)); return r; }
static Object _b_UMKEHREN(Object... a) { List<Object> r = _iter(a[0]); Collections.reverse(r); return r; }
static Object _b_FLACH(Object... a) { List<Object> r = new ArrayList<>(); for (Object e : _iter(a[0])) { if (e instanceof List) r.addAll((List<Object>) e); else r.add(e); } return r; }
static Object _b_EINDEUTIG(Object... a) { List<Object> r = new ArrayList<>(); for (Object e : _iter(a[0])) if (!_enthaelt(r, e)) r.add(e); return r; }
static Object _b_AUFZAEHLEN(Object... a) { List<Object> r = new ArrayList<>(); long i = 0; for (Object e : _iter(a[0])) r.add(new _Tupel(Arrays.asList(i++, e))); return r; }
static Object _b_KOMBINIEREN(Object... a) {
    List<Object> r = new ArrayList<>();
    if (a.length == 0) return r;
    List<List<Object>> ls = new ArrayList<>(); int n = Integer.MAX_VALUE;
    for (Object x : a) { List<Object> l = _iter(x); ls.add(l); n = Math.min(n, l.size()); }
    for (int i = 0; i < n; i++) { List<Object> t = new ArrayList<>(); for (List<Object> l : ls) t.add(l.get(i)); r.add(new _Tupel(t)); }
    return r;
}
static Object _b_ANHAENGEN(Object... a) { List<Object> r = _iter(a[0]); r.addAll(Arrays.asList(a).subList(1, a.length)); return r; }
static Object _b_BEREICH_LISTE(Object... a) { return _b_BEREICH(a[0]); }
static java.nio.charset.Charset _kod(Object[] a, int i) { return java.nio.charset.Charset.forName(a.length > i ? _str(a[i]) : "UTF-8"); }
static Object _b_LESE_DATEI(Object... a) {
    try { return java.nio.file.Files.readString(java.nio.file.Path.of(_str(a[0])), _kod(a, 1)); }
    catch (java.io.IOException e) { throw new _ZuseFehler("Datei nicht lesbar: " + a[0]); }
}
static Object _b_SCHREIBE_DATEI(Object... a) {
    try { java.nio.file.Files.writeString(java.nio.file.Path.of(_str(a[0])), _str(a[1]), _kod(a, 2)); return null; }
    catch (java.io.IOException e) { throw new _ZuseFehler("Datei nicht schreibbar: " + a[0]); }
}
static Object _b_ERGAENZE_DATEI(Object... a) {
    try { java.nio.file.Files.writeString(java.nio.file.Path.of(_str(a[0])), _str(a[1]), _kod(a, 2), java.nio.file.StandardOpenOption.CREATE, java.nio.file.StandardOpenOption.APPEND); return null; }
    catch (java.io.IOException e) { throw new _ZuseFehler("Datei nicht schreibbar: " + a[0]); }
}
static Object _b_EXISTIERT(Object... a) { return java.nio.file.Files.exists(java.nio.file.Path.of(_str(a[0]))); }
static Object _b_LESE_ZEILEN(Object... a) { return _zeilen((String) _b_LESE_DATEI(a)); }
static List<Object> _zeilen(String s) { List<Object> r = new ArrayList<>(Arrays.asList(s.split("\\r\\n|\\n|\\r", -1))); if (!r.isEmpty() && "".equals(r.get(r.size() - 1))) r.remove(r.size() - 1); return r; }
static Object _b_LOESCHE_DATEI(Object... a) {
    try { java.nio.file.Files.delete(java.nio.file.Path.of(_str(a[0]))); return null; }
    catch (java.io.IOException e) { throw new _ZuseFehler("Datei nicht loeschbar: " + a[0]); }
}
static Object _b_IST_ZAHL(Object... a) { return a[0] instanceof Number; }
static Object _b_IST_TEXT(Object... a) { return a[0] instanceof String; }
static Object _b_IST_LISTE(Object... a) { return a[0] instanceof List && !(a[0] instanceof _Tupel); }
static Object _b_IST_DICT(Object... a) { return a[0] instanceof Map; }
static Object _b_IST_BOOL(Object... a) { return a[0] instanceof Boolean; }
static Object _b_IST_NICHTS(Object... a) { return a[0] == null; }
static Object _b_ALS_ZAHL(Object... a) {
    double d = a[0] instanceof String ? Double.parseDouble(((String) a[0]).trim()) : _d(a[0]);
    return d == Math.rint(d) && !Double.isInfinite(d) ? (Object) (long) d : (Object) d;
}
static Object _b_ALS_TEXT(Object... a) { return _str(a[0]); }
static Object _b_ALLE(Object... a) { for (Object e : _iter(a[0])) if (!_truthy(e)) return false; return true; }
static Object _b_IRGENDEIN(Object... a) { for (Object e : _iter(a[0])) if (_truthy(e)) return true; return false; }
static Object _b_ZEICHENCODE(Object... a) { return (long) _str(a[0]).codePointAt(0); }
static Object _b_ZEICHEN(Object... a) { return new String(Character.toChars(_i(a[0]))); }
static Object _b_HEX(Object... a) { long v = _l(a[0]); return (v < 0 ? "-0x" : "0x") + Long.toHexString(Math.abs(v)); }
static Object _b_BIN(Object... a) { long v = _l(a[0]); return (v < 0 ? "-0b" : "0b") + Long.toBinaryString(Math.abs(v)); }
static Object _b_OKT(Object... a) { long v = _l(a[0]); return (v < 0 ? "-0o" : "0o") + Long.toOctalString(Math.abs(v)); }
static Object _b_random_number(Object... a) { return _b_ZUFALL_BEREICH(a); }
static Object _b_wait(Object... a) { try { Thread.sleep((long) (_d(a[0]) * 1000)); } catch (InterruptedException e) { } return null; }

// ─── Stellvertreter fuer Grafik (Maler, Fenster, Spielfeld) ───
// Echte Grafik gibt es im Java-Backend nicht; die Aufrufe werden protokolliert.
static class _ZuseMaler extends _Obj {
    public Object forward(Object n)  { System.out.println("-> forward(" + _str(n) + ")"); return null; }
    public Object backward(Object n) { System.out.println("<- backward(" + _str(n) + ")"); return null; }
    public Object left(Object n)     { System.out.println("left(" + _str(n) + ")"); return null; }
    public Object right(Object n)    { System.out.println("right(" + _str(n) + ")"); return null; }
    public Object penup()            { System.out.println("penup"); return null; }
    public Object pendown()          { System.out.println("pendown"); return null; }
    public Object color(Object c)    { System.out.println("color: " + _str(c)); return null; }
    public Object pensize(Object d)  { System.out.println("pensize: " + _str(d)); return null; }
    public Object circle(Object r)   { System.out.println("circle: " + _str(r)); return null; }
    public Object speed(Object s)    { return null; }
    public Object goto_(Object x, Object y) { System.out.println("goto(" + _str(x) + ", " + _str(y) + ")"); return null; }
    public Object done()             { System.out.println("[Fertig]"); return null; }
}
static class _ZuseFenster extends _Obj {
    public _ZuseFenster() { }
    public _ZuseFenster(Object titel, Object b, Object h) { System.out.println("[Fenster] " + _str(titel)); }
    public Object new_canvas(Object farbe) { System.out.println("[Canvas] " + _str(farbe)); return null; }
    public Object press_key(Object taste, Object aktion) { System.out.println("[Taste] " + _str(taste)); return null; }
    public Object after_time(Object ms, Object fn) { System.out.println("[Timer] " + _str(ms) + "ms"); return null; }
    public Object set_title(Object t) { System.out.println("[Titel] " + _str(t)); return null; }
    public Object close() { System.out.println("[Fenster geschlossen]"); return null; }
    public Object run() { System.out.println("[Mainloop]"); return null; }
}
static class _Spielfeld extends _Obj {
    public _Spielfeld(Object... a) { System.out.println("[Spielfeld] Spiele werden im Java-Backend nicht unterstuetzt."); }
}
// ════════════════════ Ende der Laufzeit ════════════════════
'''
