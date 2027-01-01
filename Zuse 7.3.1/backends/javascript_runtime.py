# FILE: backends/javascript_runtime.py
# Eingebettete Laufzeit fuer das JavaScript-Backend (Gegenstueck zu java_runtime.py).
#
# Laeuft in Node.js und im Browser. Zuses Regeln (= Pythons Regeln) werden
# nachgebildet. Der wichtigste Unterschied zu Java/C#: JavaScript kennt keinen
# Unterschied zwischen 15 und 15.0. Deshalb sind Ganzzahlen BigInt (15n) und
# Kommazahlen normale Zahlen - so erscheint 15 als "15" und 15.0 als "15.0",
# und Ganzzahlen sind wie in Python beliebig gross.
#
# Werte: bigint (Ganzzahl), number (Kommazahl), string, boolean, null,
# Array (Liste), Map (Dict), _Tupel, Funktion (erhaelt ein Array), _Obj.

JAVASCRIPT_LAUFZEIT = r'''
// ════════════════════ Zuse-Laufzeit ════════════════════
class _ZuseFehler extends Error {}
const _OHNE = Symbol("ohne ELTERN-Konstruktor");

class _Obj {
    constructor() { this._attrs = new Map(); }
    toString() { return "<" + this.constructor.name + " Objekt>"; }
}
class _Tupel extends Array {}
function _tupel(werte) { const t = new _Tupel(); t.push(...werte); return t; }
class _Modul extends _Obj {
    constructor(n) { super(); this.name = n; }
    toString() { return "<Modul " + this.name + ">"; }
}
const _istNode = typeof process !== "undefined" && process.versions != null && process.versions.node != null;

// ─── Typen ───
function _istGanz(o) { return typeof o === "bigint" || typeof o === "boolean"; }
function _istZahl(o) { return typeof o === "bigint" || typeof o === "number" || typeof o === "boolean"; }
function _l(o) {
    if (typeof o === "bigint") return o;
    if (typeof o === "boolean") return o ? 1n : 0n;
    if (typeof o === "number") return BigInt(Math.trunc(o));
    throw new _ZuseFehler("Zahl erwartet, gefunden: " + _typname(o));
}
function _d(o) {
    if (typeof o === "number") return o;
    if (typeof o === "bigint") return Number(o);
    if (typeof o === "boolean") return o ? 1 : 0;
    throw new _ZuseFehler("Zahl erwartet, gefunden: " + _typname(o));
}
function _i(o) { return Number(_l(o)); }
function _typname(o) {
    if (o === null || o === undefined) return "NoneType";
    if (typeof o === "boolean") return "bool";
    if (typeof o === "bigint") return "int";
    if (typeof o === "number") return "float";
    if (typeof o === "string") return "str";
    if (o instanceof _Tupel) return "tuple";
    if (Array.isArray(o)) return "list";
    if (o instanceof Map) return "dict";
    if (typeof o === "function") return "function";
    return o.constructor ? o.constructor.name : "object";
}

// ─── Darstellung (wie Pythons str/repr) ───
function _fmtD(d) {
    if (Number.isNaN(d)) return "nan";
    if (!Number.isFinite(d)) return d > 0 ? "inf" : "-inf";
    if (d === 0) return Object.is(d, -0) ? "-0.0" : "0.0";
    const teile = Math.abs(d).toExponential().split("e");   // kuerzeste Darstellung
    const ziffern = teile[0].replace(".", "").replace(/0+$/, "") || "0";
    const exp = parseInt(teile[1], 10);
    const vz = d < 0 ? "-" : "";
    if (exp < -4 || exp >= 16) {
        const m = ziffern[0] + (ziffern.length > 1 ? "." + ziffern.slice(1) : "");
        return vz + m + "e" + (exp < 0 ? "-" : "+") + String(Math.abs(exp)).padStart(2, "0");
    }
    if (exp < 0) return vz + "0." + "0".repeat(-exp - 1) + ziffern;
    const vorne = ziffern.length > exp + 1 ? ziffern.slice(0, exp + 1) : ziffern.padEnd(exp + 1, "0");
    const hinten = ziffern.length > exp + 1 ? ziffern.slice(exp + 1) : "0";
    return vz + vorne + "." + hinten;
}
function _str(o) {
    if (o === null || o === undefined) return "None";
    if (typeof o === "boolean") return o ? "True" : "False";
    if (typeof o === "number") return _fmtD(o);
    if (typeof o === "bigint") return o.toString();
    if (typeof o === "string") return o;
    if (Array.isArray(o) || o instanceof Map) return _repr(o);
    if (typeof o === "function") return "<function>";
    return String(o);
}
function _repr(o) {
    if (typeof o === "string") {
        const q = (o.includes("'") && !o.includes('"')) ? '"' : "'";
        let s = q;
        for (const c of o) {
            if (c === "\\") s += "\\\\";
            else if (c === q) s += "\\" + c;
            else if (c === "\n") s += "\\n";
            else if (c === "\t") s += "\\t";
            else s += c;
        }
        return s + q;
    }
    if (o instanceof _Tupel) return "(" + o.map(_repr).join(", ") + (o.length === 1 ? ",)" : ")");
    if (Array.isArray(o)) return "[" + o.map(_repr).join(", ") + "]";
    if (o instanceof Map) return "{" + [...o.entries()].map(([k, v]) => _repr(k) + ": " + _repr(v)).join(", ") + "}";
    return _str(o);
}
function _ausgabe(o) { console.log(_str(o)); }
function _ignoriere(o) { }

// ─── Rechnen ───
function _add(a, b) {
    if (typeof a === "string" || typeof b === "string") return _str(a) + _str(b);
    if (Array.isArray(a) && Array.isArray(b)) return [...a, ...b];
    if (_istGanz(a) && _istGanz(b)) return _l(a) + _l(b);
    return _d(a) + _d(b);
}
function _sub(a, b) { return (_istGanz(a) && _istGanz(b)) ? _l(a) - _l(b) : _d(a) - _d(b); }
function _mul(a, b) {
    if (typeof a === "string" && _istGanz(b)) return a.repeat(Math.max(0, _i(b)));
    if (typeof b === "string" && _istGanz(a)) return b.repeat(Math.max(0, _i(a)));
    if (Array.isArray(a) && _istGanz(b)) { let r = []; for (let i = 0n; i < _l(b); i++) r = r.concat(a); return r; }
    if (_istGanz(a) && _istGanz(b)) return _l(a) * _l(b);
    return _d(a) * _d(b);
}
function _div(a, b) {
    if (_d(b) === 0) throw new _ZuseFehler("Division durch Null");
    return _d(a) / _d(b);
}
function _mod(a, b) {
    if (_d(b) === 0) throw new _ZuseFehler("Division durch Null");
    if (_istGanz(a) && _istGanz(b)) { const x = _l(a), y = _l(b); const r = x % y; return (r !== 0n && ((r < 0n) !== (y < 0n))) ? r + y : r; }
    const p = _d(a), q = _d(b);
    return p - q * Math.floor(p / q);
}
function _pow(a, b) {
    if (_istGanz(a) && _istGanz(b) && _l(b) >= 0n) return _l(a) ** _l(b);
    return Math.pow(_d(a), _d(b));
}
function _neg(a) { return _istGanz(a) ? -_l(a) : -_d(a); }

// ─── Vergleichen ───
function _eq(a, b) {
    if (_istZahl(a) && _istZahl(b)) {
        if (_istGanz(a) && _istGanz(b)) return _l(a) === _l(b);
        return _d(a) === _d(b);
    }
    if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((x, i) => _eq(x, b[i]));
    if ((a === null || a === undefined) && (b === null || b === undefined)) return true;
    return a === b;
}
function _cmp(a, b) {
    if (_istZahl(a) && _istZahl(b)) {
        const x = typeof a === "boolean" ? Number(a) : a, y = typeof b === "boolean" ? Number(b) : b;
        return x < y ? -1 : (x > y ? 1 : 0);     // bigint und number sind in JS direkt vergleichbar
    }
    if (typeof a === "string" && typeof b === "string") return a < b ? -1 : (a > b ? 1 : 0);
    if (Array.isArray(a) && Array.isArray(b)) {
        for (let i = 0; i < Math.min(a.length, b.length); i++) { const c = _cmp(a[i], b[i]); if (c !== 0) return c; }
        return a.length < b.length ? -1 : (a.length > b.length ? 1 : 0);
    }
    throw new _ZuseFehler("Vergleich nicht moeglich zwischen " + _typname(a) + " und " + _typname(b));
}
function _truthy(v) {
    if (v === null || v === undefined) return false;
    if (typeof v === "boolean") return v;
    if (typeof v === "bigint") return v !== 0n;
    if (typeof v === "number") return v !== 0 && !Number.isNaN(v);
    if (typeof v === "string") return v.length > 0;
    if (Array.isArray(v)) return v.length > 0;
    if (v instanceof Map) return v.size > 0;
    return true;
}
function _enthaelt(behaelter, x) {
    if (typeof behaelter === "string") return behaelter.includes(_str(x));
    if (behaelter instanceof Map) return _mapHat(behaelter, x);
    return _iter(behaelter).some(e => _eq(e, x));
}

// ─── Listen, Texte, Dicts ───
function _liste(...e) { return e; }
function _dict(...kv) { const m = new Map(); for (let i = 0; i + 1 < kv.length; i += 2) m.set(kv[i], kv[i + 1]); return m; }
function _mapHat(m, k) { return m.has(k); }
function _pos(i, n) {
    let p = _i(i); if (p < 0) p += n;
    if (p < 0 || p >= n) throw new _ZuseFehler("Ungueltiger Index: " + _str(i));
    return p;
}
function _idx(o, i) {
    if (Array.isArray(o)) return o[_pos(i, o.length)];
    if (typeof o === "string") { const z = Array.from(o); return z[_pos(i, z.length)]; }
    if (o instanceof Map) {
        if (!o.has(i)) throw new _ZuseFehler("Ungueltiger Index: " + _repr(i));
        return o.get(i);
    }
    throw new _ZuseFehler("Ungueltiger Index: " + _repr(i));
}
function _setIdx(o, i, v) {
    if (Array.isArray(o)) { o[_pos(i, o.length)] = v; return; }
    if (o instanceof Map) { o.set(i, v); return; }
    throw new _ZuseFehler("Zuweisung per Index nicht moeglich bei " + _typname(o));
}
function _grenzen(start, ende, n) {
    let s = (start === null || start === undefined) ? 0 : _i(start), e = (ende === null || ende === undefined) ? n : _i(ende);
    if (s < 0) s += n; if (e < 0) e += n;
    s = Math.max(0, Math.min(s, n)); e = Math.max(0, Math.min(e, n));
    return [s, Math.max(s, e)];
}
function _slice(o, start, ende) {
    if (typeof o === "string") { const z = Array.from(o); const [s, e] = _grenzen(start, ende, z.length); return z.slice(s, e).join(""); }
    if (Array.isArray(o)) { const [s, e] = _grenzen(start, ende, o.length); return o.slice(s, e); }
    throw new _ZuseFehler("Slicing nicht moeglich bei " + _typname(o));
}
function _laenge(o) {
    if (typeof o === "string") return BigInt(Array.from(o).length);
    if (Array.isArray(o)) return BigInt(o.length);
    if (o instanceof Map) return BigInt(o.size);
    throw new _ZuseFehler("Objekt vom Typ '" + _typname(o) + "' hat keine Laenge");
}
function _iter(o) {
    if (Array.isArray(o)) return [...o];
    if (typeof o === "string") return Array.from(o);
    if (o instanceof Map) return [...o.keys()];
    throw new _ZuseFehler("Objekt ist nicht iterierbar.");
}
function _entpacke(o, n) {
    const l = _iter(o);
    if (l.length !== n) throw new _ZuseFehler("Mehrfachzuweisung: " + n + " Ziele, aber " + l.length + " Werte");
    return l;
}
function _teile(s, trenner) {
    if (trenner === null || trenner === undefined) return s.trim().split(/\s+/).filter(t => t.length > 0);
    if (trenner.length === 0) throw new _ZuseFehler("Leerer Trenner");
    return s.split(trenner);
}

// ─── Attribute und Methoden ───
const _RESERVIERT = new Set([__RESERVIERT__]);
function _jname(n) { return _RESERVIERT.has(n) ? n + "_" : n; }
const _METHODEN = new Map();
(function (_M) { __METHODEN__ })(_METHODEN);

function _methode(o, name) {
    const f = o[_jname(name)];
    return (typeof f === "function" && !(name in Object.prototype) && name !== "constructor") ? f : null;
}
function _get(o, name) {
    if (o instanceof _Modul) return _modulWert(o, name);
    if (o instanceof _Obj) {
        if (o._attrs.has(name)) return o._attrs.get(name);
        if (_methode(o, name)) return (a) => _call(o, name, ...a);
    }
    throw new _ZuseFehler("Attribut '" + name + "' nicht gefunden.");
}
function _set(o, name, v) {
    if (o instanceof _Obj) { o._attrs.set(name, v); return; }
    throw new _ZuseFehler("Attribut '" + name + "' kann nicht gesetzt werden.");
}
function _callFn(f, ...a) {
    if (typeof f === "function") return f(a);
    throw new _ZuseFehler("'" + _typname(f) + "' ist keine Funktion.");
}
function _arg(a, i, standard) { return a.length > i ? a[i] : standard; }
function _undefiniert(name) { throw new _ZuseFehler("Variable '" + name + "' ist nicht definiert."); }

function _call(o, name, ...a) {
    if (o instanceof _Modul) return _modulAufruf(o, name, a);
    if (o instanceof _Obj) {
        const f = o._attrs.get(name);
        if (typeof f === "function") return f(a);
        const m = _methode(o, name);
        if (m) return m.apply(o, a);
        throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
    }
    const py = _METHODEN.has(name) ? _METHODEN.get(name) : name;
    if (Array.isArray(o)) return _listenMethode(o, py, name, a);
    if (typeof o === "string") return _textMethode(o, py, name, a);
    if (o instanceof Map) return _dictMethode(o, py, name, a);
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}
function _listenMethode(l, py, name, a) {
    switch (py) {
        case "append": l.push(a[0]); return null;
        case "insert": { let i = _i(a[0]); if (i < 0) i += l.length; l.splice(Math.max(0, Math.min(i, l.length)), 0, a[1]); return null; }
        case "remove": { const i = l.findIndex(e => _eq(e, a[0])); if (i < 0) throw new _ZuseFehler("Element nicht in Liste"); l.splice(i, 1); return null; }
        case "pop": { const i = a.length === 0 ? l.length - 1 : _pos(a[0], l.length); return l.splice(i, 1)[0]; }
        case "sort": l.sort(_cmp); return null;            // Array.sort ist stabil (wie Python)
        case "reverse": l.reverse(); return null;
        case "index": { const i = l.findIndex(e => _eq(e, a[0])); if (i < 0) throw new _ZuseFehler("Element nicht in Liste"); return BigInt(i); }
        case "count": return BigInt(l.filter(e => _eq(e, a[0])).length);
        case "clear": l.length = 0; return null;
        case "copy": return [...l];
        case "extend": l.push(..._iter(a[0])); return null;
        case "__len__": return BigInt(l.length);
        case "__contains__": return _enthaelt(l, a[0]);
    }
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}
function _textMethode(s, py, name, a) {
    switch (py) {
        case "upper": return s.toUpperCase();
        case "lower": return s.toLowerCase();
        case "replace": return _str(a[0]).length === 0 ? s : s.split(_str(a[0])).join(_str(a[1]));
        case "split": return _teile(s, a.length === 0 || a[0] === null ? null : _str(a[0]));
        case "strip": return s.trim();
        case "startswith": return s.startsWith(_str(a[0]));
        case "endswith": return s.endsWith(_str(a[0]));
        case "find": { const p = s.indexOf(_str(a[0])); return p < 0 ? -1n : BigInt(Array.from(s.slice(0, p)).length); }
        case "__contains__": return s.includes(_str(a[0]));
        case "__len__": return _laenge(s);
        case "count": { const t = _str(a[0]); if (t.length === 0) return _laenge(s) + 1n; return BigInt(s.split(t).length - 1); }
        case "join": return _iter(a[0]).map(_str).join(s);
        case "format": return _format(s, ...a);
        case "isdigit": return s.length > 0 && /^\d+$/.test(s);
        case "capitalize": return s.length === 0 ? s : s[0].toUpperCase() + s.slice(1).toLowerCase();
    }
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}
function _dictMethode(m, py, name, a) {
    switch (py) {
        case "keys": return [...m.keys()];
        case "values": return [...m.values()];
        case "items": return [...m.entries()].map(([k, v]) => _tupel([k, v]));
        case "get": return m.has(a[0]) ? m.get(a[0]) : (a.length > 1 ? a[1] : null);
        case "pop": { if (!m.has(a[0])) { if (a.length > 1) return a[1]; throw new _ZuseFehler("Schluessel nicht gefunden: " + _repr(a[0])); } const v = m.get(a[0]); m.delete(a[0]); return v; }
        case "update": for (const [k, v] of a[0]) m.set(k, v); return null;
        case "clear": m.clear(); return null;
        case "copy": return new Map(m);
        case "__contains__": return m.has(a[0]);
        case "__len__": return BigInt(m.size);
    }
    throw new _ZuseFehler("Methode '" + name + "' existiert nicht.");
}

// ─── Module (BENUTZE mathe / zufall / zeit / json / re / datetime / sys) ───
function _modul(name) { return new _Modul(name); }
function _modulWert(m, name) {
    if (m.name === "mathe" && name === "pi") return Math.PI;
    if (m.name === "mathe" && name === "e") return Math.E;
    if (m.name === "sys" && name === "platform") return _istNode ? process.platform : "browser";
    if (m.name === "datum" && name === "datetime") return new _Modul("datum.datetime");
    return (a) => _modulAufruf(m, name, a);
}
function _schlafe(sekunden) {
    const ms = Math.max(0, sekunden * 1000);
    try { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms); }
    catch (e) { const ende = Date.now() + ms; while (Date.now() < ende) { } }
}
function _zufallGanz(a, b) { return _l(a) + BigInt(Math.floor(Math.random() * (Number(_l(b) - _l(a)) + 1))); }
function _modulAufruf(m, name, a) {
    switch (m.name + "." + name) {
        case "mathe.sqrt": return Math.sqrt(_d(a[0]));
        case "mathe.sin": return Math.sin(_d(a[0]));
        case "mathe.cos": return Math.cos(_d(a[0]));
        case "mathe.tan": return Math.tan(_d(a[0]));
        case "mathe.floor": return BigInt(Math.floor(_d(a[0])));
        case "mathe.ceil": return BigInt(Math.ceil(_d(a[0])));
        case "mathe.pow": return Math.pow(_d(a[0]), _d(a[1]));
        case "mathe.fabs": return Math.abs(_d(a[0]));
        case "mathe.log": return a.length > 1 ? Math.log(_d(a[0])) / Math.log(_d(a[1])) : Math.log(_d(a[0]));
        case "zufall.random": return Math.random();
        case "zufall.randint": return _zufallGanz(a[0], a[1]);
        case "zufall.uniform": return _d(a[0]) + Math.random() * (_d(a[1]) - _d(a[0]));
        case "zufall.choice": { const l = _iter(a[0]); return l[Math.floor(Math.random() * l.length)]; }
        case "zufall.shuffle": { const l = a[0]; for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; } return null; }
        case "zeit.time": return Date.now() / 1000;
        case "zeit.sleep": _schlafe(_d(a[0])); return null;
        case "json.dumps": return _jsonSchreibe(a[0]);
        case "json.loads": return _jsonLies(_str(a[0]), { p: 0 });
        case "re.findall": {
            const r = [];
            for (const t of _str(a[1]).matchAll(new RegExp(_str(a[0]), "g"))) {
                const g = t.length - 1;
                r.push(g === 0 ? t[0] : (g === 1 ? t[1] : _tupel(t.slice(1))));
            }
            return r;
        }
        case "datum.datetime.now": {
            const j = new Date(), d = new _Obj();
            d._attrs.set("year", BigInt(j.getFullYear())); d._attrs.set("month", BigInt(j.getMonth() + 1)); d._attrs.set("day", BigInt(j.getDate()));
            d._attrs.set("hour", BigInt(j.getHours())); d._attrs.set("minute", BigInt(j.getMinutes())); d._attrs.set("second", BigInt(j.getSeconds()));
            return d;
        }
    }
    throw new _ZuseFehler("Modul '" + m.name + "' hat keine Funktion '" + name + "' (im JavaScript-Backend nicht verfuegbar).");
}

// ─── JSON (wie Pythons json.dumps/json.loads mit Standardeinstellungen) ───
function _jsonSchreibe(o) {
    if (o === null || o === undefined) return "null";
    if (typeof o === "boolean") return o ? "true" : "false";
    if (typeof o === "number") return _fmtD(o);
    if (typeof o === "bigint") return o.toString();
    if (typeof o === "string") {
        let s = '"';
        for (const c of o) {
            const n = c.codePointAt(0);
            if (c === '"') s += '\\"'; else if (c === "\\") s += "\\\\";
            else if (c === "\n") s += "\\n"; else if (c === "\t") s += "\\t";
            else if (n < 32 || n > 126) { for (let k = 0; k < c.length; k++) s += "\\u" + c.charCodeAt(k).toString(16).padStart(4, "0"); }
            else s += c;
        }
        return s + '"';
    }
    if (Array.isArray(o)) return "[" + o.map(_jsonSchreibe).join(", ") + "]";
    if (o instanceof Map) return "{" + [...o.entries()].map(([k, v]) => _jsonSchreibe(_str(k)) + ": " + _jsonSchreibe(v)).join(", ") + "}";
    throw new _ZuseFehler("Objekt vom Typ " + _typname(o) + " ist nicht JSON-faehig");
}
function _jsonLies(s, z) {
    const leer = () => { while (z.p < s.length && /\s/.test(s[z.p])) z.p++; };
    leer();
    if (z.p >= s.length) throw new _ZuseFehler("JSON unvollstaendig");
    const c = s[z.p];
    if (c === "{") {
        const m = new Map(); z.p++; leer();
        if (s[z.p] === "}") { z.p++; return m; }
        while (true) {
            const k = _jsonLies(s, z); leer(); z.p++;
            m.set(k, _jsonLies(s, z)); leer();
            if (s[z.p++] === "}") return m;
        }
    }
    if (c === "[") {
        const l = []; z.p++; leer();
        if (s[z.p] === "]") { z.p++; return l; }
        while (true) { l.push(_jsonLies(s, z)); leer(); if (s[z.p++] === "]") return l; }
    }
    if (c === '"') {
        let r = ""; z.p++;
        while (s[z.p] !== '"') {
            const zc = s[z.p++];
            if (zc === "\\") {
                const e = s[z.p++];
                if (e === "n") r += "\n"; else if (e === "t") r += "\t";
                else if (e === "u") { r += String.fromCharCode(parseInt(s.substr(z.p, 4), 16)); z.p += 4; }
                else r += e;
            } else r += zc;
        }
        z.p++;
        return r;
    }
    if (s.startsWith("true", z.p)) { z.p += 4; return true; }
    if (s.startsWith("false", z.p)) { z.p += 5; return false; }
    if (s.startsWith("null", z.p)) { z.p += 4; return null; }
    const start = z.p;
    while (z.p < s.length && "+-0123456789.eE".includes(s[z.p])) z.p++;
    const zahl = s.slice(start, z.p);
    if (zahl.length === 0) throw new _ZuseFehler("Ungueltiges JSON bei Position " + start);
    return /[.eE]/.test(zahl) ? parseFloat(zahl) : BigInt(zahl);
}

// ─── Eingabe und Fehler ───
let _eingabePuffer = "";
function _zeileLesen() {
    if (!_istNode) {
        const r = (typeof prompt === "function") ? prompt(_letzterPrompt) : null;
        return r;
    }
    const fs = require("fs");
    const puffer = Buffer.alloc(1);
    while (true) {
        const nl = _eingabePuffer.indexOf("\n");
        if (nl >= 0) { const z = _eingabePuffer.slice(0, nl).replace(/\r$/, ""); _eingabePuffer = _eingabePuffer.slice(nl + 1); return z; }
        let n = 0;
        try { n = fs.readSync(0, puffer, 0, 1, null); } catch (e) { if (e.code === "EAGAIN") continue; if (e.code === "EOF") n = 0; else throw e; }
        if (n === 0) { if (_eingabePuffer.length) { const z = _eingabePuffer; _eingabePuffer = ""; return z; } return null; }
        _eingabePuffer += puffer.toString("utf8", 0, n);
    }
}
let _letzterPrompt = "";
function _eingabe(p, zahl) {
    _letzterPrompt = _str(p);
    if (_istNode) process.stdout.write(_letzterPrompt);
    const zeile = _zeileLesen();
    if (zeile === null) throw new _ZuseFehler("Keine Eingabe mehr vorhanden (Ende der Eingabe).");
    if (!zahl) return zeile;
    const t = zeile.trim();
    if (t === "" || Number.isNaN(Number(t))) return 0n;
    const d = Number(t);
    return (Number.isFinite(d) && Number.isInteger(d)) ? BigInt(d) : d;
}
function _fehlertext(e) {
    if (e instanceof RangeError && /call stack/i.test(e.message)) return "Maximale Rekursionstiefe ueberschritten.";
    return e && e.message !== undefined ? e.message : String(e);
}

// ─── FORMAT (Teilmenge von Pythons str.format) ───
function _format(t, ...a) {
    let r = "", auto = 0;
    for (let i = 0; i < t.length; i++) {
        const c = t[i];
        if (c === "{" && t[i + 1] === "{") { r += "{"; i++; continue; }
        if (c === "}" && t[i + 1] === "}") { r += "}"; i++; continue; }
        if (c !== "{") { r += c; continue; }
        const ende = t.indexOf("}", i);
        if (ende < 0) throw new _ZuseFehler("FORMAT: '}' fehlt");
        let feld = t.slice(i + 1, ende), spec = "";
        const dp = feld.indexOf(":");
        if (dp >= 0) { spec = feld.slice(dp + 1); feld = feld.slice(0, dp); }
        const wert = feld === "" ? a[auto++] : a[parseInt(feld, 10)];
        r += _formatWert(wert, spec);
        i = ende;
    }
    return r;
}
function _tausender(s) { const [g, b] = s.split("."); return g.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + (b !== undefined ? "." + b : ""); }
function _formatWert(w, spec) {
    if (spec === "") return _str(w);
    const m = /^(?:(.)?([<>^]))?(0)?(\d+)?(,)?(?:\.(\d+))?([dfe%s])?$/.exec(spec);
    if (!m) return _str(w);
    const fill = m[1] !== undefined ? m[1] : (m[3] !== undefined ? "0" : " ");
    const align = m[2] !== undefined ? m[2] : (typeof w === "string" ? "<" : ">");
    const breite = m[4] !== undefined ? parseInt(m[4], 10) : 0;
    const komma = m[5] !== undefined;
    const genau = m[6] !== undefined ? parseInt(m[6], 10) : null;
    const typ = m[7];
    let s;
    if (typ === "f" || typ === "%" || (typ === undefined && genau !== null && _istZahl(w))) {
        s = (_d(w) * (typ === "%" ? 100 : 1)).toFixed(genau !== null ? genau : 6);
        if (komma) s = _tausender(s);
        if (typ === "%") s += "%";
    } else if (typ === "e") {
        s = _d(w).toExponential(genau !== null ? genau : 6).replace(/e([+-])(\d)$/, "e$10$2");
    } else if (typ === "d" || (komma && _istGanz(w))) {
        s = _l(w).toString();
        if (komma) s = _tausender(s);
    } else {
        s = _str(w);
        if (genau !== null && typeof w === "string" && s.length > genau) s = s.slice(0, genau);
    }
    const fehlt = breite - s.length;
    if (fehlt <= 0) return s;
    if (align === "<") return s + fill.repeat(fehlt);
    if (align === "^") return fill.repeat(Math.floor(fehlt / 2)) + s + fill.repeat(fehlt - Math.floor(fehlt / 2));
    return fill.repeat(fehlt) + s;
}

// ─── Eingebaute Funktionen ───
function _zahlAusText(o) { return typeof o === "string" ? parseFloat(o.trim()) : _d(o); }
function _b_str(...a) { return _str(a[0]); }
function _b_int(...a) {
    if (typeof a[0] === "string" && /^\s*[-+]?\d+\s*$/.test(a[0])) return BigInt(a[0].trim());
    return BigInt(Math.trunc(_zahlAusText(a[0])));
}
function _b_float(...a) { return _zahlAusText(a[0]); }
function _b_len(...a) { return _laenge(a[0]); }
function _b_typ(...a) { return _typname(a[0]); }
function _b_liste(...a) { return []; }
function _b_dict(...a) { return new Map(); }
function _b_BEREICH(...a) {
    const start = a.length > 1 ? _l(a[0]) : 0n, stop = a.length > 1 ? _l(a[1]) : _l(a[0]), schritt = a.length > 2 ? _l(a[2]) : 1n;
    if (schritt === 0n) throw new _ZuseFehler("BEREICH: Schrittweite darf nicht 0 sein");
    const r = [];
    for (let i = start; schritt > 0n ? i < stop : i > stop; i += schritt) r.push(i);
    return r;
}
function _b_FORMAT(...a) { return _format(_str(a[0]), ...a.slice(1)); }
function _b_WURZEL(...a) { return Math.sqrt(_d(a[0])); }
function _b_SINUS(...a) { return Math.sin(_d(a[0])); }
function _b_COSINUS(...a) { return Math.cos(_d(a[0])); }
function _b_TANGENS(...a) { return Math.tan(_d(a[0])); }
function _rundeGerade(y) {
    const u = Math.floor(y), rest = y - u;
    if (rest > 0.5) return u + 1;
    if (rest < 0.5) return u;
    return (u % 2 === 0) ? u : u + 1;            // genau .5: zur geraden Zahl (wie Python)
}
function _b_RUNDEN(...a) {
    const n = a.length > 1 ? _i(a[1]) : 0;
    if (_istGanz(a[0])) {
        if (n >= 0) return _l(a[0]);
        const f = 10n ** BigInt(-n);
        return BigInt(_rundeGerade(Number(_l(a[0])) / Number(f))) * f;
    }
    const d = _d(a[0]);
    if (n >= 0) {
        const y = d * Math.pow(10, n);
        if (Math.abs(y - Math.trunc(y)) === 0.5) return _rundeGerade(y) / Math.pow(10, n);
        return parseFloat(d.toFixed(Math.min(n, 100)));
    }
    const g = Math.pow(10, -n);
    return _rundeGerade(d / g) * g;
}
function _b_ABSOLUT(...a) { return _istGanz(a[0]) ? (_l(a[0]) < 0n ? -_l(a[0]) : _l(a[0])) : Math.abs(_d(a[0])); }
function _b_POTENZ(...a) { return _pow(a[0], a[1]); }
function _b_LOGARITHMUS(...a) { return (a.length > 1 && a[1] !== null) ? Math.log(_d(a[0])) / Math.log(_d(a[1])) : Math.log(_d(a[0])); }
function _b_MINIMUM(...a) { const l = a.length === 1 ? _iter(a[0]) : a; let m = l[0]; for (const e of l) if (_cmp(e, m) < 0) m = e; return m; }
function _b_MAXIMUM(...a) { const l = a.length === 1 ? _iter(a[0]) : a; let m = l[0]; for (const e of l) if (_cmp(e, m) > 0) m = e; return m; }
function _b_SUMME(...a) { let s = 0n; for (const e of _iter(a[0])) s = _add(s, e); return s; }
function _b_BODEN(...a) { return BigInt(Math.floor(_d(a[0]))); }
function _b_DECKE(...a) { return BigInt(Math.ceil(_d(a[0]))); }
function _b_ZUFALL(...a) { return Math.random(); }
function _b_ZUFALL_BEREICH(...a) { return _zufallGanz(a[0], a[1]); }
function _b_GROSSBUCHSTABEN(...a) { return _str(a[0]).toUpperCase(); }
function _b_KLEINBUCHSTABEN(...a) { return _str(a[0]).toLowerCase(); }
function _b_ERSETZE(...a) { return _textMethode(_str(a[0]), "replace", "ERSETZE", [a[1], a[2]]); }
function _b_TEILE(...a) { return _teile(_str(a[0]), (a.length > 1 && a[1] !== null) ? _str(a[1]) : null); }
function _b_TRIMME(...a) { return _str(a[0]).trim(); }
function _b_ENTHAELT(...a) { return _str(a[0]).includes(_str(a[1])); }
function _b_LAENGE(...a) { return _laenge(a[0]); }
function _b_FINDE(...a) { return _textMethode(_str(a[0]), "find", "FINDE", [a[1]]); }
function _b_BEGINNT_MIT(...a) { return _str(a[0]).startsWith(_str(a[1])); }
function _b_ENDET_MIT(...a) { return _str(a[0]).endsWith(_str(a[1])); }
function _b_VERBINDE(...a) { return _iter(a[0]).map(_str).join(a.length > 1 ? _str(a[1]) : ""); }
function _b_SORTIEREN(...a) {
    const schluessel = a.length > 1 ? a[1] : null;
    const l = _iter(a[0]);
    if (schluessel === null) return l.sort(_cmp);
    return l.map(e => [_callFn(schluessel, e), e]).sort((x, y) => _cmp(x[0], y[0])).map(p => p[1]);
}
function _b_FILTERN(...a) { return _iter(a[0]).filter(e => _truthy(_callFn(a[1], e))); }
function _b_UMWANDELN(...a) { return _iter(a[0]).map(e => _callFn(a[1], e)); }
function _b_UMKEHREN(...a) { return _iter(a[0]).reverse(); }
function _b_FLACH(...a) { const r = []; for (const e of _iter(a[0])) { if (Array.isArray(e)) r.push(...e); else r.push(e); } return r; }
function _b_EINDEUTIG(...a) { const r = []; for (const e of _iter(a[0])) if (!_enthaelt(r, e)) r.push(e); return r; }
function _b_AUFZAEHLEN(...a) { return _iter(a[0]).map((e, i) => _tupel([BigInt(i), e])); }
function _b_KOMBINIEREN(...a) {
    if (a.length === 0) return [];
    const ls = a.map(_iter), n = Math.min(...ls.map(l => l.length)), r = [];
    for (let i = 0; i < n; i++) r.push(_tupel(ls.map(l => l[i])));
    return r;
}
function _b_ANHAENGEN(...a) { return [..._iter(a[0]), ...a.slice(1)]; }
function _b_BEREICH_LISTE(...a) { return _b_BEREICH(a[0]); }
function _fs() {
    if (!_istNode) throw new _ZuseFehler("Dateizugriff gibt es im Browser nicht.");
    return require("fs");
}
function _kod(a, i) { const k = (a.length > i ? _str(a[i]) : "utf-8").toLowerCase().replace("-", ""); return k === "utf8" ? "utf8" : k; }
function _b_LESE_DATEI(...a) {
    try { return _fs().readFileSync(_str(a[0]), _kod(a, 1)); }
    catch (e) { if (e instanceof _ZuseFehler) throw e; throw new _ZuseFehler("Datei nicht lesbar: " + _str(a[0])); }
}
function _b_SCHREIBE_DATEI(...a) {
    try { _fs().writeFileSync(_str(a[0]), _str(a[1]), _kod(a, 2)); return null; }
    catch (e) { if (e instanceof _ZuseFehler) throw e; throw new _ZuseFehler("Datei nicht schreibbar: " + _str(a[0])); }
}
function _b_ERGAENZE_DATEI(...a) {
    try { _fs().appendFileSync(_str(a[0]), _str(a[1]), _kod(a, 2)); return null; }
    catch (e) { if (e instanceof _ZuseFehler) throw e; throw new _ZuseFehler("Datei nicht schreibbar: " + _str(a[0])); }
}
function _b_EXISTIERT(...a) { return _fs().existsSync(_str(a[0])); }
function _b_LESE_ZEILEN(...a) {
    const r = _b_LESE_DATEI(...a).split(/\r\n|\n|\r/);
    if (r.length > 0 && r[r.length - 1] === "") r.pop();
    return r;
}
function _b_LOESCHE_DATEI(...a) {
    try { _fs().unlinkSync(_str(a[0])); return null; }
    catch (e) { if (e instanceof _ZuseFehler) throw e; throw new _ZuseFehler("Datei nicht loeschbar: " + _str(a[0])); }
}
function _b_IST_ZAHL(...a) { return typeof a[0] === "bigint" || typeof a[0] === "number"; }
function _b_IST_TEXT(...a) { return typeof a[0] === "string"; }
function _b_IST_LISTE(...a) { return Array.isArray(a[0]) && !(a[0] instanceof _Tupel); }
function _b_IST_DICT(...a) { return a[0] instanceof Map; }
function _b_IST_BOOL(...a) { return typeof a[0] === "boolean"; }
function _b_IST_NICHTS(...a) { return a[0] === null || a[0] === undefined; }
function _b_ALS_ZAHL(...a) {
    const d = _zahlAusText(a[0]);
    if (Number.isNaN(d)) throw new _ZuseFehler("Keine Zahl: " + _repr(a[0]));
    return (Number.isFinite(d) && Number.isInteger(d)) ? BigInt(d) : d;
}
function _b_ALS_TEXT(...a) { return _str(a[0]); }
function _b_ALLE(...a) { return _iter(a[0]).every(_truthy); }
function _b_IRGENDEIN(...a) { return _iter(a[0]).some(_truthy); }
function _b_ZEICHENCODE(...a) { return BigInt(_str(a[0]).codePointAt(0)); }
function _b_ZEICHEN(...a) { return String.fromCodePoint(_i(a[0])); }
function _b_HEX(...a) { const v = _l(a[0]); return (v < 0n ? "-0x" : "0x") + (v < 0n ? -v : v).toString(16); }
function _b_BIN(...a) { const v = _l(a[0]); return (v < 0n ? "-0b" : "0b") + (v < 0n ? -v : v).toString(2); }
function _b_OKT(...a) { const v = _l(a[0]); return (v < 0n ? "-0o" : "0o") + (v < 0n ? -v : v).toString(8); }
function _b_random_number(...a) { return _zufallGanz(a[0], a[1]); }
function _b_wait(...a) { _schlafe(_d(a[0])); return null; }

// ─── Stellvertreter fuer Grafik (Maler, Fenster, Spielfeld) ───
// Echte Grafik gibt es in diesem Backend nicht; die Aufrufe werden protokolliert.
class _ZuseMaler extends _Obj {
    forward(n)  { console.log("-> forward(" + _str(n) + ")"); return null; }
    backward(n) { console.log("<- backward(" + _str(n) + ")"); return null; }
    left(n)     { console.log("left(" + _str(n) + ")"); return null; }
    right(n)    { console.log("right(" + _str(n) + ")"); return null; }
    penup()     { console.log("penup"); return null; }
    pendown()   { console.log("pendown"); return null; }
    color(c)    { console.log("color: " + _str(c)); return null; }
    pensize(d)  { console.log("pensize: " + _str(d)); return null; }
    circle(r)   { console.log("circle: " + _str(r)); return null; }
    speed(s)    { return null; }
    goto_(x, y) { console.log("goto(" + _str(x) + ", " + _str(y) + ")"); return null; }
    done()      { console.log("[Fertig]"); return null; }
}
class _ZuseFenster extends _Obj {
    constructor(titel, b, h) { super(); if (titel !== undefined) console.log("[Fenster] " + _str(titel)); }
    new_canvas(farbe) { console.log("[Canvas] " + _str(farbe)); return null; }
    press_key(taste, aktion) { console.log("[Taste] " + _str(taste)); return null; }
    after_time(ms, fn) { console.log("[Timer] " + _str(ms) + "ms"); return null; }
    set_title(t) { console.log("[Titel] " + _str(t)); return null; }
    close() { console.log("[Fenster geschlossen]"); return null; }
    run() { console.log("[Mainloop]"); return null; }
}
class _Spielfeld extends _Obj {
    constructor(...a) { super(); console.log("[Spielfeld] Spiele werden im JavaScript-Backend nicht unterstuetzt."); }
}
// ════════════════════ Ende der Laufzeit ════════════════════
'''
