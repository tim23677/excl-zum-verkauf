/* ZIP and workbook access for the Import Assistant: read tables, append rows, fill input cells, verify files.
 * A workbook is never changed in place: every operation returns the bytes of a new file.
 * Limits protect against oversized and manipulated archives (ZIP bombs, unsafe paths, XML entities). */
(function (root) {
  "use strict";

  const LIMIT = { entries: 2000, total: 1500 * 1024 * 1024, part: 1200 * 1024 * 1024, ratio: 400 };
  class FileProblem extends Error {
    constructor(code, detail) { super(code + (detail ? ": " + detail : "")); this.code = code; this.detail = detail || ""; }
  }
  const enc = new TextEncoder();
  const dec = (b) => new TextDecoder("utf-8").decode(b);

  /* ---------------------------------------------------------------- ZIP */
  const CRC = (() => {
    const t = Array.from({ length: 8 }, () => new Uint32Array(256));
    for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[0][n] = c >>> 0; }
    for (let n = 0; n < 256; n++) for (let k = 1; k < 8; k++) t[k][n] = (t[k - 1][n] >>> 8) ^ t[0][t[k - 1][n] & 255];
    return t;
  })();
  /* CRC-32, eight bytes per step; crc is the running value of earlier chunks */
  function crc32(b, crc) {
    let c = ~(crc || 0), i = 0;
    const n = b.length, end = n - 7;
    for (; i < end; i += 8) {
      const a = c ^ (b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24));
      c = CRC[7][a & 255] ^ CRC[6][(a >>> 8) & 255] ^ CRC[5][(a >>> 16) & 255] ^ CRC[4][a >>> 24] ^ CRC[3][b[i + 4]] ^ CRC[2][b[i + 5]] ^ CRC[1][b[i + 6]] ^ CRC[0][b[i + 7]];
    }
    for (; i < n; i++) c = CRC[0][(c ^ b[i]) & 255] ^ (c >>> 8);
    return ~c >>> 0;
  }

  function join(chunks) {
    let n = 0;
    for (const c of chunks) n += c.length;
    const out = new Uint8Array(n);
    let p = 0;
    for (const c of chunks) { out.set(c, p); p += c.length; }
    return out;
  }

  /* Unpacks a ZIP part piece by piece; more bytes than the archive states end the work at once */
  async function inflateTo(data, expected, onChunk) {
    const ds = new DecompressionStream("deflate-raw");
    const writer = ds.writable.getWriter();
    writer.write(data).catch(() => {});
    writer.close().catch(() => {});
    const reader = ds.readable.getReader();
    let n = 0;
    try {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        n += value.length;
        if (n > expected) { await reader.cancel(); throw new FileProblem("zip_bomb"); }
        try { onChunk(value); } catch (e) { reader.cancel().catch(() => {}); throw e instanceof FileProblem ? e : Object.assign(new FileProblem("unexpected", String(e.message || e)), { cause: e }); }
      }
    } catch (e) { throw e instanceof FileProblem ? e : new FileProblem("zip_damaged"); }
    return n;
  }
  async function inflate(data, expected) {
    const out = new Uint8Array(expected);
    let p = 0;
    const n = await inflateTo(data, expected, (c) => { out.set(c, p); p += c.length; });
    return n === expected ? out : out.subarray(0, n);
  }

  function safeName(n) {
    return n !== "" && !n.startsWith("/") && !n.includes("\\") && !n.includes("\0") && !/^[a-z]:/i.test(n) && !n.split("/").includes("..");
  }

  /* -> Map name -> {data() : Promise<Uint8Array>}; entries are unpacked only when needed */
  function openZip(bytes) {
    const d = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    let e = bytes.length - 22;
    const stop = Math.max(0, e - 65535);
    while (e >= stop && e >= 0 && d.getUint32(e, true) !== 0x06054b50) e--;
    if (e < stop || e < 0) throw new FileProblem("not_a_zip");
    const end = e;
    const count = d.getUint16(e + 10, true);
    let p = d.getUint32(e + 16, true);
    if (count > LIMIT.entries || count === 0xffff || p === 0xffffffff) throw new FileProblem("zip_too_big");
    const map = new Map();
    let total = 0;
    try {
      for (let i = 0; i < count; i++) {
        if (d.getUint32(p, true) !== 0x02014b50) throw new FileProblem("zip_damaged");
        const flags = d.getUint16(p + 8, true), method = d.getUint16(p + 10, true), crc = d.getUint32(p + 16, true);
        const csize = d.getUint32(p + 20, true), size = d.getUint32(p + 24, true), nl = d.getUint16(p + 28, true), xl = d.getUint16(p + 30, true), cl = d.getUint16(p + 32, true);
        const off = d.getUint32(p + 42, true), name = dec(bytes.subarray(p + 46, p + 46 + nl));
        p += 46 + nl + xl + cl;
        if (flags & 1) throw new FileProblem("zip_encrypted");
        if (!safeName(name) || map.has(name)) throw new FileProblem("zip_unsafe", name.slice(0, 80));
        total += size;
        if (size > LIMIT.part || total > LIMIT.total || (size > 10485760 && size > csize * LIMIT.ratio)) throw new FileProblem("zip_bomb");
        if (method !== 0 && method !== 8) throw new FileProblem("zip_method");
        const start = off + 30 + d.getUint16(off + 26, true) + d.getUint16(off + 28, true);
        if (d.getUint32(off, true) !== 0x04034b50 || start + csize > bytes.length) throw new FileProblem("zip_damaged");
        const packed = bytes.subarray(start, start + csize);
        let cache = null;
        map.set(name, { packed, method, crc, size, async data() {
          if (cache) return cache;
          const raw = method === 8 ? await inflate(packed, size) : packed;
          if (raw.length !== size || crc32(raw) !== crc) throw new FileProblem("zip_damaged", name);
          cache = raw;
          return raw;
        },
        /* the content in pieces, without keeping it; the checksum is known only at the end */
        async each(onChunk) {
          if (cache || method === 0) { onChunk(await this.data()); return; }
          let sum = 0;
          const n = await inflateTo(packed, size, (c) => { sum = crc32(c, sum); onChunk(c); });
          if (n !== size || sum !== crc) throw new FileProblem("zip_damaged", name);
        } });
      }
      if (p !== end && d.getUint32(p, true) === 0x02014b50) throw new FileProblem("zip_damaged");       // more entries than stated
    } catch (x) { throw x instanceof RangeError ? new FileProblem("zip_damaged") : x; }
    return map;
  }

  /* files: iterable of [name, content]; content = string | Uint8Array | iterable of strings/arrays | function returning such an iterable | entry of openZip (copied unchanged) */
  async function writeZip(files) {
    const parts = [], central = [];
    let off = 0, count = 0;
    const header = (size, fill) => { const b = new Uint8Array(size), v = new DataView(b.buffer); fill((o, x) => v.setUint16(o, x, true), (o, x) => v.setUint32(o, x, true)); return b; };
    for (const [name, content] of files) {
      const nb = enc.encode(name);
      let crc = 0, size = 0, method = 8, packed;
      if (content && content.packed) { ({ crc, size, method } = content); packed = [content.packed]; } else {
        const list = typeof content === "function" ? content() : typeof content === "string" || content instanceof Uint8Array ? [content] : content;
        const cs = new CompressionStream("deflate-raw");
        const reading = (async () => { const out = [], r = cs.readable.getReader(); for (;;) { const { done, value } = await r.read(); if (done) return out; out.push(value); } })();
        const w = cs.writable.getWriter();
        for (const piece of list) {
          const raw = typeof piece === "string" ? enc.encode(piece) : piece;
          if (!raw.length) continue;
          crc = crc32(raw, crc);
          size += raw.length;
          await w.write(raw);
        }
        await w.close();
        packed = await reading;
      }
      let csize = 0;
      for (const c of packed) csize += c.length;
      if (size > 0xfffffffe || off > 0xfffffffe) throw new FileProblem("zip_too_big");
      parts.push(header(30, (s, l) => { l(0, 0x04034b50); s(4, 20); s(6, 0x800); s(8, method); s(12, 0x21); l(14, crc); l(18, csize); l(22, size); s(26, nb.length); }), nb, ...packed);
      central.push(header(46, (s, l) => { l(0, 0x02014b50); s(4, 20); s(6, 20); s(8, 0x800); s(10, method); s(14, 0x21); l(16, crc); l(20, csize); l(24, size); s(28, nb.length); l(42, off); }), nb);
      off += 30 + nb.length + csize;
      count++;
    }
    let cd = 0;
    for (const c of central) cd += c.length;
    const end = header(22, (s, l) => { l(0, 0x06054b50); s(8, count); s(10, count); l(12, cd); l(16, off); });
    return join([...parts, ...central, end]);
  }

  /* ---------------------------------------------------------------- XML text helpers */
  // eslint-disable-next-line no-control-regex
  const BAD_CHARS = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]|[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g;
  const NEEDS_ESC = /[&<>"\u0000-\u0008\u000b\u000c\u000e-\u001f\ud800-\udfff\ufffe\uffff]/;
  function esc(s) {
    s = String(s);
    if (!NEEDS_ESC.test(s)) return s;
    return s.replace(BAD_CHARS, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  /* "_x0041_" in a cell text means the character A in this file format, so an underscore that only looks like it is written as a code itself */
  const LOOKS_LIKE_CODE = /_(?=x[0-9a-fA-F]{4}_)/g, CODE = /_x([0-9a-fA-F]{4})_/g;
  const escText = (s) => (s.indexOf("_x") < 0 ? esc(s) : esc(s.replace(LOOKS_LIKE_CODE, "_x005F_")));
  const unescText = (s) => (s.indexOf("_x") < 0 ? unesc(s) : unesc(s).replace(CODE, (m, h) => String.fromCharCode(parseInt(h, 16))));
  const EDGE_SPACE = /^\s|\s$|\s\s|[\t\r\n]/;        // only then white space needs protection
  const ENT = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" };
  function unesc(s) {
    if (s.indexOf("&") < 0) return s;
    return s.replace(/&(#x[0-9a-fA-F]{1,6}|#\d{1,7}|\w+);/g, (m, e) => (e[0] === "#" ? String.fromCodePoint(Math.min(0x10ffff, e[1] === "x" ? parseInt(e.slice(2), 16) : +e.slice(1))) : ENT[e] !== undefined ? ENT[e] : m));
  }
  /* Elements with one name in document order as [whole, attributes, content]. Linear: a missing end tag is an error instead of a new search from every start */
  function* elements(s, tag) {
    const open = "<" + tag, close = "</" + tag + ">";
    for (let p = s.indexOf(open); p >= 0; p = s.indexOf(open, p)) {
      const at = p + open.length, c = s.charCodeAt(at);
      if (c !== 62 && c !== 32 && c !== 47 && c !== 9 && c !== 10 && c !== 13) { p = at; continue; }             // a longer name
      const z = s.indexOf(">", at);
      if (z < 0) throw new FileProblem("zip_damaged", tag);
      if (s.charCodeAt(z - 1) === 47) { yield [s.slice(p, z + 1), s.slice(at, z - 1), undefined]; p = z + 1; continue; }
      const end = s.indexOf(close, z);
      if (end < 0) throw new FileProblem("zip_damaged", tag);
      p = [p, end + close.length];
      yield [s.slice(p[0], p[1]), s.slice(at, z), s.slice(z + 1, end)];
      p = p[1];
    }
  }
  const contentOf = (s, tag) => { for (const m of elements(s, tag)) return m[2] || ""; return null; };
  /* text of <is> or <si> without the reading aids of Asian scripts */
  function richText(s) {
    if (s.indexOf("<rPh") >= 0) { let out = ""; let p = 0; for (const m of elements(s, "rPh")) { const at = s.indexOf(m[0], p); out += s.slice(p, at); p = at + m[0].length; } s = out + s.slice(p); }
    let x = "";
    for (const m of elements(s, "t")) x += unescText(m[2] || "");
    return x;
  }
  const ATTR = new Map();                       // attribute name -> expression; called several times per cell
  function attr(tag, name) {
    let re = ATTR.get(name);
    if (!re) ATTR.set(name, (re = new RegExp("(?:^|\\s)" + name + '="([^"]*)"')));
    const m = re.exec(tag);
    return m ? unesc(m[1]) : null;
  }
  const colNo = (s) => { let n = 0; for (let i = 0; i < s.length; i++) n = n * 26 + s.charCodeAt(i) - 64; return n; };
  const colName = (n) => { let s = ""; while (n > 0) { const r = (n - 1) % 26; s = String.fromCharCode(65 + r) + s; n = (n - 1 - r) / 26; } return s; };
  const parseRef = (r) => { const m = /^\$?([A-Z]+)\$?(\d+)(?::\$?([A-Z]+)\$?(\d+))?$/.exec(r); return m ? { c1: colNo(m[1]), r1: +m[2], c2: colNo(m[3] || m[1]), r2: +(m[4] || m[2]) } : null; };
  const MAX_COL = 16384;
  const makeRef = (x) => colName(x.c1) + x.r1 + ":" + colName(x.c2) + x.r2;
  const serial = (iso) => (Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)) - Date.UTC(1899, 11, 30)) / 86400000;
  const isoOf = (n) => new Date(Date.UTC(1899, 11, 30) + Math.floor(n) * 86400000).toISOString().slice(0, 10);

  /* 1 column, 2 "s" for a shared text, 3 number or index, 4 text */
  const PLAIN_CELL = /^<c r="([A-Z]+)\d+"(?: s="\d+")?(?:(?: t="(s)")?><v>(-?\d+(?:\.\d+)?)<\/v>| t="inlineStr"><is><t(?: xml:space="preserve")?>([^<]*)<\/t><\/is>)<\/c>$/;

  /* cell XML -> {ref, s, v, f}; v is number | string | boolean | null */
  function readCell(attrs, inner, shared) {
    const t = attr(attrs, "t"), out = { ref: attr(attrs, "r"), s: attr(attrs, "s"), v: null, f: false, err: t === "e" };
    if (!inner) return out;
    out.f = /<f[\s>/]/.test(inner);
    if (t === "inlineStr") { out.v = richText(inner); return out; }
    if (out.f) out.fx = contentOf(inner, "f");
    const v = contentOf(inner, "v");
    if (v === null) return out;
    if (t === "s") out.v = shared[+v] === undefined ? "" : shared[+v];
    else if (t === "str" || t === "e" || t === "d") out.v = unescText(v);
    else if (t === "b") out.v = v === "1";
    else { const n = v.trim() === "" ? NaN : Number(v); out.v = Number.isFinite(n) ? n : null; }          // an empty <v> is no result, not 0
    return out;
  }

  /* Rows of a sheet in pieces, so that very large sheets never become one string. onRow(rowNumber, rowTag, inner) */
  function rowReader(onRow) {
    const td = new TextDecoder("utf-8"), STEP = 1 << 20;
    let rest = "";
    const work = (last) => {
      const cut = last ? rest.length : rest.lastIndexOf("<row");
      if (cut < 0) rest = rest.slice(-4);                                              // nothing of interest so far
      if (rest.length > 1 << 26) throw new FileProblem("zip_damaged", "row");              // no real row is that long
      if (cut <= 0) return;
      const part = rest.slice(0, cut);
      for (let p = part.indexOf("<row"); p >= 0; p = part.indexOf("<row", p)) {
        const c = part.charCodeAt(p + 4), z = part.indexOf(">", p);
        if (c !== 32 && c !== 62 && c !== 47 && c !== 9 && c !== 10 && c !== 13) { p += 4; continue; }            // <rowBreaks>
        const closed = z > 0 && part.charCodeAt(z - 1) === 47, end = closed ? z : part.indexOf("</row>", z);
        if (z < 0 || end < 0) throw new FileProblem("zip_damaged", "row");                // ends at once instead of searching again from every row
        const tag = part.slice(p + 4, closed ? z - 1 : z);
        onRow(+attr(tag, "r"), tag, closed ? "" : part.slice(z + 1, end));
        p = end + 1;
      }
      rest = rest.slice(cut);
    };
    let waiting = 0;
    return {
      push(bytes) { rest += td.decode(bytes, { stream: true }); waiting += bytes.length; if (waiting >= STEP) { waiting = 0; work(false); } },
      end() { rest += td.decode(); work(true); },
    };
  }
  function eachRow(bytes, onRow) {
    const r = rowReader(onRow), STEP = 8 * 1024 * 1024;
    for (let p = 0; p < bytes.length; p += STEP) r.push(bytes.subarray(p, p + STEP));
    r.end();
  }

  const dirOf = (p) => p.slice(0, p.lastIndexOf("/") + 1);
  function resolvePath(base, target) {
    if (target.startsWith("/")) return target.slice(1);
    const out = dirOf(base).split("/").slice(0, -1);
    for (const seg of target.split("/")) { if (seg === "..") out.pop(); else if (seg !== ".") out.push(seg); }
    return out.join("/");
  }

  /* ---------------------------------------------------------------- workbook */
  class Workbook {
    /* schema: tells which table columns are calculated. Without it only the file itself is trusted.
     * uncalculated: accept input formulas without a stored result (only for reading back a file that was just written) */
    static async open(bytes, schema, uncalculated) {
      const wb = new Workbook();
      wb.uncalculated = !!uncalculated;
      wb.zip = openZip(bytes);
      wb.edits = new Map();             // part name -> new content (string or list of chunks); null = removed
      if (!wb.zip.has("xl/workbook.xml")) throw new FileProblem("not_a_workbook");
      if ([...wb.zip.keys()].some((n) => /vbaProject/i.test(n))) throw new FileProblem("has_macros");
      wb.main = await wb.text("xl/workbook.xml");
      const rels = await wb.rels("xl/workbook.xml");
      wb.sheets = new Map();
      for (const m of wb.main.matchAll(/<sheet\b([^>]*?)\/?>/g)) {
        const rid = attr(m[1], "r:id"), rel = rels.get(rid);
        if (rel) wb.sheets.set(attr(m[1], "name"), rel.target);
      }
      if (/<workbookPr\b[^>]*\sdate1904="(?:1|true)"/.test(wb.main)) throw new FileProblem("date1904");
      if (!wb.sheets.size) throw new FileProblem("not_a_workbook");
      wb.shared = [];
      if (wb.zip.has("xl/sharedStrings.xml")) {
        const s = await wb.text("xl/sharedStrings.xml");
        for (const m of elements(s, "si")) wb.shared.push(richText(m[2] || ""));
      }
      wb.tables = new Map();
      for (const [sheet, path] of wb.sheets) {
        for (const rel of (await wb.rels(path)).values()) {
          if (!rel.type.endsWith("/table")) continue;
          const xml = await wb.text(rel.target), head = /<table\b([^>]*)>/.exec(xml);
          if (!head) throw new FileProblem("not_a_workbook", rel.target);
          const columns = [];
          for (const c of elements(xml, "tableColumn")) {
            const f = c[2] ? contentOf(c[2], "calculatedColumnFormula") : null;
            columns.push({ name: attr(c[1], "name").replace(/_x000a_/gi, "\n"), formula: f });
          }
          const table = attr(head[1], "displayName") || attr(head[1], "name"), known = schema && Object.hasOwn(schema.tables, table) ? Object.values(schema.tables[table].cols) : [];
          for (const c of columns) {
            const k = known.find((x) => x.de === c.name || x.en === c.name);
            c.calc = k ? k.calc : undefined;
            if (c.calc === false) c.formula = null;       // =119/1.19 typed into an input column: Excel then lists the column as calculated, it stays an input
          }
          wb.tables.set(table, { path: rel.target, sheet, ref: parseRef(attr(head[1], "ref")), columns });
        }
      }
      return wb;
    }

    async text(name) {
      const s = this.edits.has(name) ? this.edits.get(name) : dec(await this.need(name));
      if (typeof s === "string" && /<!(DOCTYPE|ENTITY)/i.test(s)) throw new FileProblem("xml_forbidden", name);
      return s;
    }
    async need(name) {
      const e = this.zip.get(name);
      if (!e) throw new FileProblem("zip_damaged", name);
      return e.data();
    }
    async rels(part) {
      const name = dirOf(part) + "_rels/" + part.slice(dirOf(part).length) + ".rels", out = new Map();
      if (!this.zip.has(name)) return out;
      for (const m of (await this.text(name)).matchAll(/<Relationship\b([^>]*?)\/?>/g)) {
        if (attr(m[1], "TargetMode") === "External") continue;
        out.set(attr(m[1], "Id"), { type: attr(m[1], "Type") || "", target: resolvePath(part, attr(m[1], "Target")) });
      }
      return out;
    }

    /* All cells of a small sheet: Map "A1" -> cell */
    async cells(sheet) {
      const path = this.sheets.get(sheet), out = new Map();
      if (!path) return out;
      const src = this.edits.get(path);
      eachRow(src === undefined ? await this.need(path) : enc.encode(src), (r, tag, inner) => {
        for (const m of elements(inner, "c")) { const c = readCell(m[1], m[2], this.shared); if (c.ref) out.set(c.ref, c); }
      });
      return out;
    }

    /* Input values of a table as objects {header: value}; rows without any input are left out. row = sheet row */
    async tableRows(name) {
      const t = this.tables.get(name);
      if (!t) return [];
      const rows = new Map(), path = this.sheets.get(t.sheet), src = this.edits.get(path);
      eachRow(src === undefined ? await this.need(path) : enc.encode(src), (r, tag, inner) => {
        if (r <= t.ref.r1 || r > t.ref.r2) return;
        const rec = { row: r, values: Object.create(null), styles: Object.create(null), formulas: Object.create(null), empty: true };
        for (const m of elements(inner, "c")) {
          const c = readCell(m[1], m[2], this.shared), a = parseRef(c.ref);
          const col = t.columns[a.c1 - t.ref.c1];
          if (a.c1 < t.ref.c1 || !col) continue;
          rec.styles[col.name] = c.s;
          if (c.f) { rec.formulas[col.name] = c.fx; if (col.formula === null) {
            if (c.err && col.calc === false) throw new FileProblem("cell_error", t.sheet + "!" + c.ref);
            if (col.calc === false && c.v === null && !this.uncalculated) throw new FileProblem("not_calculated", t.sheet + "!" + c.ref);
            rec.values[col.name] = c.v; if (col.calc !== true) rec.empty = false;
          } continue; }
          if (c.err && col.calc === false) throw new FileProblem("cell_error", t.sheet + "!" + c.ref);
          if (c.v !== null && c.v !== "") { rec.values[col.name] = c.v; if (col.formula === null) rec.empty = false; }
        }
        rows.set(r, rec);
      });
      /* LibreOffice does not save the formula of a table column, only the formulas in the cells */
      const list = [...rows.values()].reverse();
      for (const c of t.columns) if (c.calc === true && c.formula === null) { const r = list.find((x) => x.formulas[c.name]); if (r) c.formula = r.formulas[c.name]; }
      return [...rows.values()];
    }

    /* styles.xml: index -> cell is an input (unlocked) */
    async unlockedStyles() {
      const s = await this.text("xl/styles.xml"), xfs = contentOf(s, "cellXfs"), out = new Set();
      if (xfs === null) return out;
      let i = 0;
      for (const m of elements(xfs, "xf")) { if (m[2] && /<protection\b[^>]*locked="(0|false)"/.test(m[2])) out.add(String(i)); i++; }
      return out;
    }

    /* Write cells into a small sheet. changes: Map row -> Map columnNumber -> {xml body creator}. Existing cells keep their style unless one is given. */
    async setCells(sheet, changes) {
      const path = this.sheets.get(sheet);
      let xml = await this.text(path);
      const a = xml.indexOf("<sheetData"), selfClosed = /<sheetData\s*\/>/.exec(xml);
      if (a < 0) throw new FileProblem("not_a_workbook", sheet);
      if (selfClosed) xml = xml.replace(selfClosed[0], "<sheetData></sheetData>");
      const from = xml.indexOf(">", a) + 1, to = xml.indexOf("</sheetData>");
      const rowsOut = [], body = xml.slice(from, to), todo = [...changes.keys()].sort((x, y) => x - y);
      let k = 0;
      const build = (r, tag, inner) => {
        const cells = new Map();
        for (const m of elements(inner, "c")) cells.set(parseRef(attr(m[1], "r")).c1, { xml: m[0], s: attr(m[1], "s") });
        for (const [c, val] of changes.get(r)) {
          const s = val.s !== undefined && val.s !== null ? val.s : cells.has(c) ? cells.get(c).s : null;
          cells.set(c, { xml: cellXml(colName(c) + r, val, s) });
        }
        const list = [...cells.keys()].sort((x, y) => x - y).map((c) => cells.get(c).xml).join("");
        return `<row r="${r}"${tag.replace(/\s(?:r|spans)="[^"]*"/g, "").replace(/\s+$/, "")}>${list}</row>`;
      };
      for (const m of elements(body, "row")) {
        const r = +attr(m[1], "r");
        while (k < todo.length && todo[k] < r) rowsOut.push(build(todo[k++], "", ""));
        if (k < todo.length && todo[k] === r) { rowsOut.push(build(r, m[1], m[2] || "")); k++; } else rowsOut.push(m[0]);
      }
      while (k < todo.length) rowsOut.push(build(todo[k++], "", ""));
      this.edits.set(path, xml.slice(0, from) + rowsOut.join("") + xml.slice(to));
    }

    /* Append records {header: value} to a table; formula columns are filled from the table definition.
     * Empty rows at the end of the table are used first. Returns {first, count}. */
    async appendRows(name, records) {
      const t = this.tables.get(name);
      if (!t) throw new FileProblem("table_missing", name);
      if (!records.length) return { first: 0, count: 0 };
      const rows = await this.tableRows(name);
      let lastUsed = t.ref.r1;
      for (const r of rows) if (!r.empty) lastUsed = Math.max(lastUsed, r.row);
      const model = rows.length ? rows[rows.length - 1] : null;
      if (!model) throw new FileProblem("table_missing", name);
      const formulas = t.columns.map((c) => {
        if (c.formula === null) { if (c.calc === true) throw new FileProblem("formula_relative", name + "/" + c.name); return null; }
        const f = model.formulas[c.name];
        const use = f === undefined || f === null || f === "" ? c.formula : f;
        if (!isRowIndependent(use)) { if (isRowIndependent(c.formula)) return c.formula; throw new FileProblem("formula_relative", name + "/" + c.name); }
        return use;
      });
      const known = new Set(t.columns.map((c) => c.name));
      const changes = new Map(), first = lastUsed + 1, end = lastUsed + records.length;
      if (end > 1048576) throw new FileProblem("sheet_full", t.sheet);
      if (end > t.ref.r2) await this.freeBelow(name, t, end);
      records.forEach((rec, i) => {
        for (const key of Object.keys(rec)) if (!known.has(key)) throw new FileProblem("column_missing", name + "/" + key);
        const m = new Map();
        t.columns.forEach((c, j) => {
          const s = model.styles[c.name];
          m.set(t.ref.c1 + j, formulas[j] !== null ? { f: formulas[j], s } : { v: rec[c.name] === undefined ? null : rec[c.name], s });
        });
        changes.set(first + i, m);
      });
      await this.setCells(t.sheet, changes);
      if (end > t.ref.r2) await this.growTable(t, end);
      return { first, count: records.length };
    }

    /* A table may only grow over empty cells: notes or a total row below it must not be overwritten */
    async freeBelow(name, t, last) {
      if (/<table\b[^>]*\stotalsRowCount="[1-9]/.test(await this.text(t.path))) throw new FileProblem("table_blocked", t.sheet + ", " + name);
      for (const [ref, c] of await this.cells(t.sheet)) {
        const a = parseRef(ref);
        if (a.r1 > t.ref.r2 && a.r1 <= last && a.c1 >= t.ref.c1 && a.c1 <= t.ref.c2 && (c.f || (c.v !== null && c.v !== ""))) throw new FileProblem("table_blocked", t.sheet + "!" + ref);
      }
    }

    async growTable(t, newLast) {
      const old = { ...t.ref }, path = this.sheets.get(t.sheet);
      t.ref.r2 = newLast;
      let xml = await this.text(t.path);
      xml = xml.replace(/(<(?:table|autoFilter)\b[^>]*?\sref=")([^"]*)(")/g, (m, a, ref, z) => { const r = parseRef(ref); return r && r.r1 === old.r1 && r.r2 === old.r2 ? a + makeRef({ ...r, r2: newLast }) + z : m; });
      this.edits.set(t.path, xml);
      let sheet = await this.text(path);
      /* validations and conditional formats that covered the whole data range keep covering it */
      const tail = sheet.indexOf("</sheetData>");
      const grow = (list) => list.split(" ").map((ref) => {
        const r = parseRef(ref);
        return r && r.r2 === old.r2 && r.r1 === old.r1 + 1 && r.c1 >= old.c1 && r.c2 <= old.c2 ? (r.c1 === r.c2 && r.r1 === newLast ? ref : makeRef({ ...r, r2: newLast })) : ref;
      }).join(" ");
      sheet = sheet.slice(0, tail) + sheet.slice(tail).replace(/(<(?:conditionalFormatting|dataValidation)\b[^>]*?\ssqref=")([^"]*)(")/g, (m, a, ref, z) => a + grow(ref) + z);
      sheet = growDimension(sheet, newLast);
      this.edits.set(path, sheet);
    }

    /* Change single input cells of existing table rows: list of {row, values: {header: value}} */
    async updateRows(name, updates) {
      const t = this.tables.get(name), changes = new Map();
      for (const u of updates) {
        const m = new Map();
        for (const [key, v] of Object.entries(u.values)) {
          const j = t.columns.findIndex((c) => c.name === key);
          if (j < 0 || t.columns[j].formula !== null) throw new FileProblem("column_missing", name + "/" + key);
          m.set(t.ref.c1 + j, { v });
        }
        changes.set(u.row, m);
      }
      if (changes.size) await this.setCells(t.sheet, changes);
    }

    /* Header row + value rows of a plain sheet (bank data): {headers: [names], rows: iterator callback} */
    async readList(sheet, headerRow, onRecord, onHeaders) {
      const path = this.sheets.get(sheet);
      if (!path) return { headers: [], last: headerRow };
      let headers = [], last = headerRow;
      const place = (ref) => { const a = parseRef(ref || ""); if (!a || a.c1 > MAX_COL) throw new FileProblem("zip_damaged", sheet); return a.c1; };          // no such column exists
      const reader = rowReader((r, tag, inner) => {
        if (r < headerRow) return;
        const vals = [];
        for (const m of elements(inner, "c")) {
          const quick = PLAIN_CELL.exec(m[0]);                    // the form this program writes; every other form goes through the full reader
          if (quick && quick[1].length > 3) throw new FileProblem("zip_damaged", sheet);
          if (quick && quick[3] !== undefined) { vals[colNo(quick[1]) - 1] = quick[2] === undefined ? +quick[3] : this.shared[+quick[3]]; continue; }
          if (quick) { const t = unescText(quick[4]); if (t !== "") vals[colNo(quick[1]) - 1] = t; continue; }
          const c = readCell(m[1], m[2], this.shared);
          if (c.v !== null && c.v !== "") vals[place(c.ref) - 1] = c.v;
        }
        if (r === headerRow) { headers = Array.from(vals, (v) => (v === undefined ? "" : String(v))); if (onHeaders) onHeaders(headers); return; }
        if (vals.length) { last = r; onRecord(vals, r); }
      });
      const entry = this.zip.get(path);
      if (!entry) throw new FileProblem("zip_damaged", path);
      await entry.each((chunk) => reader.push(chunk));
      reader.end();
      return { headers, last };
    }

    /* Number of a text in the shared text table; new texts are added. For texts that repeat in many rows: smaller files, faster to open. */
    shareText(text) {
      if (!this.shareIndex) { this.shareIndex = new Map(); this.shared.forEach((t, i) => { if (!this.shareIndex.has(t)) this.shareIndex.set(t, i); }); this.newShared = []; }
      const t = storedText(text);
      let i = this.shareIndex.get(t);
      if (i === undefined) { i = this.shared.length; this.shared.push(t); this.shareIndex.set(t, i); this.newShared.push(t); }
      return i;
    }

    /* Append value rows below the last used row of a plain sheet. rows: function that returns an iterable of `count` arrays; it is called
     * when the file is written, so neither the rows nor the sheet are ever held completely in memory. A value {share: n} is a shared text. */
    async appendList(sheet, headerRow, lastUsed, rows, count) {
      const path = this.sheets.get(sheet), bytes = await this.need(path);
      if (lastUsed + count > 1048576) throw new FileProblem("sheet_full", sheet);
      const mark = enc.encode("</sheetData>");
      let p = bytes.length - mark.length;
      outer: for (; p >= 0; p--) { for (let i = 0; i < mark.length; i++) if (bytes[p + i] !== mark[i]) continue outer; break; }
      let a = 0;
      const headText = dec(bytes.subarray(0, Math.min(bytes.length, 65536)));
      a = headText.indexOf("<sheetData");
      if (p < 0 || a < 0) throw new FileProblem("not_a_workbook", sheet);
      /* rows below the last used one are empty (only formats); they are replaced, so every row number occurs once */
      const stop = p;
      for (;;) {
        let q = p - 1;
        while (q > 0 && !(bytes[q] === 60 && bytes[q + 1] === 114 && bytes[q + 2] === 111 && bytes[q + 3] === 119 && bytes[q + 4] <= 32)) q--;     // "<row "
        if (q <= 0 || +attr(dec(bytes.subarray(q + 4, Math.min(q + 400, stop))).split(">")[0], "r") <= lastUsed) break;
        p = q;
      }
      const styles = [];
      for (const m of headText.slice(0, a).matchAll(/<col\b([^>]*?)\/?>/g)) for (let c = +attr(m[1], "min"); c <= Math.min(+attr(m[1], "max"), 64); c++) styles[c - 1] = attr(m[1], "style");
      const total = lastUsed + count;
      let head = growDimension(headText.slice(0, a), total);
      const headBytes = enc.encode(headText.slice(0, a)).length;
      let tail = dec(bytes.subarray(stop));
      let filterRef = "";
      tail = tail.replace(/(<autoFilter\b[^>]*?ref=")([^"]*)(")/, (m, x, ref, z) => { const r = parseRef(ref); filterRef = makeRef({ ...r, r2: Math.max(r.r2, total) }); return x + filterRef + z; });
      const letters = Array.from({ length: 64 }, (_, j) => colName(j + 1));
      this.edits.set(path, function* () {
        yield head;
        yield bytes.subarray(headBytes, p);
        let buf = "", r = lastUsed;
        for (const vals of rows()) {
          r++;
          buf += `<row r="${r}">`;
          for (let j = 0; j < vals.length; j++) if (vals[j] !== null && vals[j] !== undefined && vals[j] !== "") buf += cellXml(letters[j] + r, { v: vals[j] }, styles[j] || null);
          buf += "</row>";
          if (buf.length > 1 << 18) { yield buf; buf = ""; }
        }
        if (r !== total) throw new FileProblem("control_total", sheet);
        yield buf + tail;
      });
      if (filterRef) this.main = this.main.replace(/(<definedName\b[^>]*name="_xlnm\._FilterDatabase"[^>]*>)([^<]*)(<)/g, (m, x, body, z) => {
        const bang = body.lastIndexOf("!"), name = unesc(body.slice(0, bang)).replace(/^'|'$/g, "").replace(/''/g, "'");
        const r = parseRef(filterRef);
        return name === sheet ? x + body.slice(0, bang + 1) + `$${colName(r.c1)}$${r.r1}:$${colName(r.c2)}$${r.r2}` + z : m;
      });
    }

    /* New file. Stored results of formulas are removed, so no program can show outdated figures: every value is calculated when the file is opened. */
    async save() {
      if (this.newShared && this.newShared.length) {
        const name = "xl/sharedStrings.xml", old = await this.text(name), at = old.lastIndexOf("</sst>");
        if (at < 0) throw new FileProblem("not_a_workbook", name);
        const head = old.slice(0, at).replace(/(<sst\b[^>]*?)\s(?:count|uniqueCount)="\d+"/, "$1").replace(/(<sst\b[^>]*?)\s(?:count|uniqueCount)="\d+"/, "$1");      // both counts are optional
        this.edits.set(name, head + this.newShared.map((t) => `<si><t xml:space="preserve">${escText(t)}</t></si>`).join("") + "</sst>");
      }
      const inputs = await this.unlockedStyles();
      for (const path of this.sheets.values()) {
        const now = this.edits.get(path);
        if (typeof now === "function" || (now === undefined && (await this.need(path)).length > 50e6)) continue;      // bank data: values only
        const xml = await this.text(path), next = dropResults(xml, inputs);
        if (next !== xml) this.edits.set(path, next);
      }
      let main = this.main;
      if (/<calcPr\b/.test(main)) main = main.replace(/<calcPr\b([^>]*?)\/>/, (m, a) => `<calcPr${a.replace(/\s(?:fullCalcOnLoad|forceFullCalc)="[^"]*"/g, "")} fullCalcOnLoad="1"/>`);
      else main = main.replace("</workbook>", '<calcPr calcId="0" fullCalcOnLoad="1"/></workbook>');
      const files = [];
      const drop = this.zip.has("xl/calcChain.xml");
      for (const [name, entry] of this.zip) {
        if (name === "xl/calcChain.xml") continue;
        if (name === "xl/workbook.xml") files.push([name, main]);
        else if (drop && name === "[Content_Types].xml") files.push([name, (await this.text(name)).replace(/<Override\b[^>]*calcChain[^>]*\/>/, "")]);
        else if (drop && name === "xl/_rels/workbook.xml.rels") files.push([name, (await this.text(name)).replace(/<Relationship\b[^>]*calcChain[^>]*\/>/, "")]);
        else if (this.edits.has(name)) files.push([name, this.edits.get(name)]);
        else { await entry.data(); files.push([name, entry]); }          // copied parts are checked as well
      }
      return writeZip(files);
    }
  }

  /* results of formulas typed into input cells stay: they are needed to read the file again before a program has calculated it */
  function dropResults(xml, inputs) {
    return xml.replace(/<c\b([^>]*)>(<f\b[^>]*?(?:\/>|>[^<]*<\/f>))<v[^>]*?(?:\/>|>[^<]*<\/v>)<\/c>/g, (m, a, f) => inputs.has(attr(a, "s")) ? m : `<c${a.replace(/\st="[^"]*"/, "")}>${f}</c>`);
  }

  function growDimension(xml, last) {
    return xml.replace(/(<dimension\b[^>]*ref=")([^"]*)(")/, (m, a, ref, z) => { const r = parseRef(ref); return r ? a + makeRef({ ...r, r2: Math.max(r.r2, last) }) + z : m; });
  }

  /* A formula can be copied to another row when it contains no relative cell address */
  function isRowIndependent(f) {
    const s = unesc(f).replace(/"[^"]*"/g, "").replace(/\[[^\]]*\]/g, "").replace(/\]/g, "").replace(/'[^']*'!/g, "");
    return !/(?:^|[^A-Za-z0-9_.$])\$?[A-Z]{1,3}\d+(?![A-Za-z0-9_(.])/.test(s);
  }

  /* A text as it can be stored in a cell: without characters that XML forbids and within the length limit */
  const storedText = (s) => { const t = s.length > 32000 ? s.slice(0, 32000) : s; return NEEDS_ESC.test(t) ? t.replace(BAD_CHARS, "") : t; };

  /* A value as it must be found when the file is read again */
  function storedValue(v) {
    if (v === null || v === undefined || v === "") return undefined;
    if (typeof v === "object") return v.date === undefined ? v.text : serial(v.date);
    const t = typeof v === "string" ? storedText(v) : v;
    return t === "" ? undefined : t;
  }

  /* val: {f} formula or {v}; v = null | number | string | boolean | {date: "YYYY-MM-DD"} | {share: number of a shared text, text} */
  function cellXml(ref, val, s) {
    const st = s !== null && s !== undefined ? ` s="${s}"` : "";
    if (val.f !== undefined) return `<c r="${ref}"${st}><f>${val.f}</f></c>`;
    const v = val.v;
    if (v === null || v === undefined || v === "") return `<c r="${ref}"${st}/>`;
    if (typeof v === "number") { if (!Number.isFinite(v)) throw new FileProblem("bad_number", ref); return `<c r="${ref}"${st}><v>${v}</v></c>`; }
    if (typeof v === "boolean") return `<c r="${ref}"${st} t="b"><v>${v ? 1 : 0}</v></c>`;
    if (typeof v === "object") return v.date === undefined ? `<c r="${ref}"${st} t="s"><v>${v.share}</v></c>` : `<c r="${ref}"${st}><v>${serial(v.date)}</v></c>`;
    return `<c r="${ref}"${st} t="inlineStr"><is><t${EDGE_SPACE.test(v) ? ' xml:space="preserve"' : ""}>${escText(v.length > 32000 ? v.slice(0, 32000) : v)}</t></is></c>`;
  }

  const Z = { storedValue, join, FileProblem, Workbook, openZip, writeZip, crc32, esc, unesc, colName, colNo, parseRef, serial, isoOf, cellXml, isRowIndependent, LIMIT };
  if (typeof module !== "undefined" && module.exports) module.exports = Z;
  else root.OptiXlsx = Z;
})(typeof self !== "undefined" ? self : this);
