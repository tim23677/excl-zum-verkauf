/* Optivance import engine V6, part 2: CAMT.053/052, MT940 and OFX readers.
 * Each reader returns { records, balances, pending, warnings } or { error }. A record has:
 * { date, valueDate, amount (signed minor units or null), rawAmount, cur, text, purpose, id, e2e, ref, account, iban, reversal, batch } */
(function (root) {
  "use strict";
  const P = typeof module !== "undefined" && module.exports ? require("./parse.js") : root.OptiParse;

  /* ---------------------------------------------------------------- minimal XML reader (no DTD, no external entities) */
  const ENTITY = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" };
  function unescapeXml(s) {
    if (s.indexOf("&") < 0) return s;
    return s.replace(/&(#x[0-9a-fA-F]{1,6}|#\d{1,7}|\w+);|&/g, (m, e) => {
      if (!e) throw new Error("entity");
      if (e[0] === "#") {
        const code = e[1] === "x" ? parseInt(e.slice(2), 16) : +e.slice(1);
        if (code > 0x10ffff || (code < 32 && code !== 9 && code !== 10 && code !== 13) || (code >= 0xd800 && code <= 0xdfff) || code === 0xfffe || code === 0xffff) throw new Error("entity");
        return String.fromCodePoint(code);
      }
      if (!Object.prototype.hasOwnProperty.call(ENTITY, e)) throw new Error("entity");
      return ENTITY[e];
    });
  }
  const local = (n) => { const i = n.indexOf(":"); return i < 0 ? n : n.slice(i + 1); };

  /* Tree of {n: local name, a: attributes, c: children, t: text} */
  function parseXml(s) {
    const top = { n: "", a: null, c: [], t: "" };
    const stack = [top];
    const re = /<(?:\?[A-Za-z_\u00c0-\u02ff][\w.:\u00c0-\u02ff-]*(?:\s[\s\S]*?)?\?|!--[\s\S]*?--|!\[CDATA\[([\s\S]*?)\]\]|\/([^\s>]+)\s*|([A-Za-z_:\u00c0-\u02ff][\w.:\u00c0-\u02ff-]*)((?:\s+[A-Za-z_:\u00c0-\u02ff][\w.:\u00c0-\u02ff-]*\s*=\s*(?:"[^"<]*"|'[^'<]*'))*)\s*(\/?))>/y;           // sticky: a damaged file fails at once
    let pos = 0, m;
    if (/^\ufeff?<\?xml\s/.test(s) && !/^\ufeff?<\?xml\s+version\s*=\s*(["'])1\.\d\1(?:\s+encoding\s*=\s*(["'])[A-Za-z][\w.-]*\2)?(?:\s+standalone\s*=\s*(["'])(?:yes|no)\3)?\s*\?>/.test(s)) throw new Error("xml");
    for (;;) {
      const lt = s.indexOf("<", pos);
      if (lt < 0) break;
      re.lastIndex = lt;
      m = re.exec(s);
      if (!m) throw new Error("xml");
      const cur = stack[stack.length - 1];
      const between = s.slice(pos, m.index);
      if (between) {
        if (between.indexOf("<") >= 0) throw new Error("xml");
        if (stack.length === 1) { if (between.trim() !== "" && between.trim() !== "\ufeff") throw new Error("xml"); }
        else cur.t += unescapeXml(between);
      }
      pos = re.lastIndex;
      if (m[1] !== undefined) cur.t += m[1];
      else if (m[2] !== undefined) {
        if (stack.length < 2 || cur.q !== m[2]) throw new Error("xml");
        stack.pop();
      } else if (m[3] !== undefined) {
        if (stack.length === 1 && top.c.length) throw new Error("xml");
        const node = { n: local(m[3]), q: m[3], a: null, c: [], t: "" };
        if (m[4]) {
          node.a = {};
          const names = new Set();
          for (const at of m[4].matchAll(/([^\s=]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g)) if (names.size === names.add(at[1]).size) throw new Error("xml"); else { const v = unescapeXml(at[2] !== undefined ? at[2] : at[3]); if (at[1].indexOf(":") < 0) node.a[at[1]] = v; }          // attributes of other namespaces are not ours
        }
        cur.c.push(node);
        if (!m[5]) { if (stack.length > 60) throw new Error("xml"); stack.push(node); }
      }
    }
    if (stack.length !== 1 || s.slice(pos).trim() !== "" || !top.c.length) throw new Error("xml");
    return top.c[0];
  }
  const kid = (n, name) => { if (n) for (const c of n.c) if (c.n === name) return c; return null; };
  const path = (n, ...names) => { for (const x of names) n = kid(n, x); return n; };
  const text = (n) => (n ? n.t.trim() : "");
  const kids = (n, name) => (n ? n.c.filter((c) => c.n === name) : []);

  /* Amount of a machine format: digits, one decimal character, no grouping. More than two decimals only when they are zeros. */
  function minor(raw, signed, mark) {
    const m = /^([+-]?)(\d*)(?:([.,])(\d{1,2})0{0,3})?$/.exec(raw);
    if (!m || (m[1] && !signed) || (m[2] === "" && !m[4]) || (m[3] && m[3] !== "." && !mark)) return null;
    const v = P.toMinor((m[2] || "0") + (m[4] ? "." + m[4] : ""), ".");
    return m[1] === "-" && v ? -v : v;
  }

  function party(node, name) {
    const p = kid(node, name);
    return text(path(p, "Pty", "Nm")) || text(kid(p, "Nm"));
  }
  function isoDate(node) {
    const v = text(kid(node, "Dt")) || text(kid(node, "DtTm"));
    return P.parseIso(v) || "";
  }

  // Purpose as free text, then numbers of documents and the structured reference (RF…) unless they are already there
  function remittance(rmt) {
    const words = kids(rmt, "Ustrd").map(text).filter(Boolean), known = new Set(words.join(" ").split(/\s+/));
    for (const st of kids(rmt, "Strd"))
      for (const v of [...kids(st, "RfrdDocInf").map((d) => text(kid(d, "Nb"))), text(path(st, "CdtrRefInf", "Ref"))])
        if (v && !known.has(v)) { words.push(v); for (const w of v.split(/\s+/)) known.add(w); }
    return words.join(" ");
  }
  // eslint-disable-next-line no-control-regex
  const XML_CONTROL = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/;
  function readCamt(s) {
    if (/<!(DOCTYPE|ENTITY)/i.test(s)) return { error: "xml_forbidden" };
    let doc;
    if (XML_CONTROL.test(s)) return { error: "xml_invalid" };                    // not permitted in XML: the file is damaged
    try { doc = parseXml(s); } catch { return { error: "xml_invalid" }; }
    const records = [], balances = [], warnings = new Set();
    let pending = 0;
    const msg = kid(doc, "BkToCstmrStmt") || kid(doc, "BkToCstmrAcctRpt");
    if (!msg) return { error: "xml_invalid" };
    for (const st of msg.c) {
      if (st.n !== "Stmt" && st.n !== "Rpt") continue;
      const idn = path(st, "Acct", "Id");
      const account = text(kid(idn, "IBAN")) || text(path(idn, "Othr", "Id"));
      let open = null, opened = "", close = null, sum = 0, readable = true;
      for (const b of kids(st, "Bal")) {
        const code = text(path(b, "Tp", "CdOrPrtry", "Cd"));
        const v = minor(text(kid(b, "Amt")));
        const side = text(kid(b, "CdtDbtInd"));
        if (code !== "OPBD" && code !== "PRCD" && code !== "CLBD") continue;
        if (v === null || (side !== "CRDT" && side !== "DBIT")) { warnings.add("balance_unreadable"); continue; }
        const signed = side === "DBIT" ? -v : v;
        if (code !== "CLBD") { if (!opened || (code === "OPBD" && opened === "PRCD")) { open = signed; opened = code; } }          // several balances: the first opening and the last closing one
        else close = signed;
      }
      for (const e of kids(st, "Ntry")) {
        const sts = kid(e, "Sts");
        const code = sts ? text(kid(sts, "Cd")) || text(sts) : "BOOK";
        if (code !== "BOOK" && code !== "") { pending++; continue; }
        const amtN = kid(e, "Amt");
        const dir = text(kid(e, "CdtDbtInd"));
        const v = minor(text(amtN));
        const cur = amtN && amtN.a && amtN.a.Ccy ? amtN.a.Ccy.toUpperCase() : "";
        const signOf = (x, d) => (x === null || (d !== "CRDT" && d !== "DBIT") ? null : d === "DBIT" ? (x ? -x : 0) : x);
        const cents = signOf(v, dir);
        if (cents !== null) sum += cents; else readable = false;
        const base = { date: isoDate(kid(e, "BookgDt")) || null, rawDate: text(kid(kid(e, "BookgDt"), "Dt")) || text(kid(kid(e, "BookgDt"), "DtTm")), valueDate: isoDate(kid(e, "ValDt")), account,
          reversal: text(kid(e, "RvslInd")) === "true" };
        const entryRef = text(kid(e, "AcctSvcrRef"));
        const txs = [];
        for (const nd of kids(e, "NtryDtls")) for (const t of kids(nd, "TxDtls")) txs.push(t);
        const info = (t, d) => {
          const rp = kid(t, "RltdPties");
          const inc = d === "CRDT";
          const acct = path(rp, inc ? "DbtrAcct" : "CdtrAcct", "Id");
          return { text: party(rp, inc ? "Dbtr" : "Cdtr"), purpose: remittance(kid(t, "RmtInf")) || text(kid(e, "AddtlNtryInf")),
            e2e: text(path(t, "Refs", "EndToEndId")), ref: text(path(t, "Refs", "AcctSvcrRef")) || entryRef, iban: text(kid(acct, "IBAN")) || text(path(acct, "Othr", "Id")) };
        };
        if (txs.length > 1) {
          const parts = txs.map((t) => {
            const a = kid(t, "Amt") || path(t, "AmtDtls", "TxAmt", "Amt");
            const d = text(kid(t, "CdtDbtInd")) || dir;
            return { t, d, v: a ? signOf(minor(text(a)), d) : null, cur: a && a.a && a.a.Ccy ? a.a.Ccy.toUpperCase() : cur };
          });
          if (cents !== null && parts.every((p) => p.v !== null && p.cur === cur) && parts.reduce((x, p) => x + p.v, 0) === cents) {
            parts.forEach((p, i) => {
              const f = info(p.t, p.d);
              records.push({ ...base, ...f, ref: f.ref ? f.ref + "/" + (i + 1) : "", amount: p.v, rawAmount: text(amtN), cur, id: "", batch: txs.length });
            });
            continue;
          }
        }
        records.push({ ...base, ...info(txs[0] || null, dir), noSign: v !== null && cents === null, amount: cents, rawAmount: text(amtN), cur, id: "", batch: txs.length });
      }
      if (open !== null && close !== null) balances.push({ account, open, close, sum, ok: readable && open + sum === close });
    }
    return { records, balances, pending, warnings: [...warnings] };
  }

  /* ---------------------------------------------------------------- MT940 */
  // Slash codes (Netherlands, Belgium, SWIFT): /NAME/Muster/REMI/USTD//Rechnung 5. Each code separates once; a second one is text.
  const SLASH = /\/(TRTP|TRCD|IBAN|BIC|NAME|REMI|EREF|MARF|CSID|CNTP|ORDP|BENM|RTRN|PREF|IREF|KREF|ULTB|ULTD|ULTC|ADDR|PURP|ISDT|OCMT|EXCH)(?=\/)/g;
  function slashCodes(s) {
    const cuts = [], seen = new Set();
    for (const m of s.matchAll(SLASH)) if (!seen.has(m[1])) { seen.add(m[1]); cuts.push([m[1], m.index, m.index + m[0].length + 1]); }
    if (!cuts.length || cuts[0][1] !== 0) return null;
    return Object.fromEntries(cuts.map(([k, , from], i) => [k, s.slice(from, i + 1 < cuts.length ? cuts[i + 1][1] : s.length)]));
  }
  const unslashed = (v) => { let n = (v || "").length; while (n > 0 && (v[n - 1] === "/" || v[n - 1].trim() === "")) n--; return (v || "").slice(0, n).trim(); };        // from the end: an expression would search again from every slash
  const SEPA = /(EREF|KREF|MREF|CRED|DEBT|SVWZ|ABWA|ABWE|IBAN|BIC|COAM|OAMT)\+/g;
  const CUT = /^(?:[CD](?:\d{0,5}|\d{6}(?:[A-Z]{0,2}|[A-Z]{3}\d*)))?$/;                  // beginning of a balance that lacks its end
  function readMt940(s) {
    const records = [], balances = [], warnings = new Set();
    const fields = [];
    let ended = false;                                                       // the last thing in the file is the end mark of a message
    for (const ln of s.split(/\r\n|\n|\r/)) {
      const m = /^:(\d{2}[A-Z]?):(.*)$/.exec(ln);
      if (m) { fields.push({ tag: m[1], lines: [m[2]] }); ended = false; }
      else if (/^-(?:\}.*|\s*)$/.test(ln) || /^\{\d:/.test(ln)) ended = true;
      else if (fields.length) fields[fields.length - 1].lines.push(ln);
    }
    let account = "", cur = "", open = null, sum = 0, readable = true, last = null, unfinished = false, begun = false;
    const bal = (v) => {
      const m = /^([CD])(\d{6})([A-Z]{3})(\d+,\d{0,2})$/.exec(v.trim());
      if (!m) return null;
      const a = P.toMinor(m[4].replace(/,$/, ""), ",");
      return a === null ? null : { cur: m[3], v: m[1] === "D" ? -a : a };
    };
    const d6 = (v) => P.mkDate(2000 + +v.slice(0, 2), +v.slice(2, 4), +v.slice(4, 6));
    for (const f of fields) {
      const v = f.lines[0];
      if (!/^(?:2|13|34)/.test(f.tag)) begun = false;                        // more than the head of a message
      if (f.tag === "20") {
        if (unfinished) return { error: "file_incomplete" };
        begun = true; account = cur = ""; open = null; last = null;          // a new message names its own account and currency
      }
      else if (f.tag === "25") { account = v.trim(); }
      else if (f.tag === "60F" || f.tag === "60M") {
        const b = bal(v);
        if (unfinished) return { error: "file_incomplete" };
        unfinished = true;
        if (!b) warnings.add("balance_unreadable");
        cur = b ? b.cur : ""; open = b ? b.v : null; sum = 0; readable = true; last = null;
      } else if (f.tag === "61") {
        const m = /^(\d{6})(\d{4})?(RC|RD|C|D)([A-Z])?([\d.,]*)/.exec(v);
        last = { date: null, rawDate: v.slice(0, 6), valueDate: "", amount: null, rawAmount: v, cur, text: "", purpose: "", id: "", e2e: "", ref: "", account, iban: "", reversal: false, batch: 0 };
        records.push(last);
        if (m) {
          const val = d6(m[1]);
          last.valueDate = val || "";
          last.date = val;
          if (m[2] && val) {                       // entry date without a year: the year nearest to the value date
            const y = +val.slice(0, 4), mm = +m[2].slice(0, 2), vm = +val.slice(5, 7);
            last.date = P.mkDate(mm - vm > 6 ? y - 1 : vm - mm > 6 ? y + 1 : y, mm, +m[2].slice(2, 4));
          }
          const a = !/^\d+,\d{0,2}$/.test(m[5]) ? null : P.toMinor(m[5].replace(/,$/, ""), ",");
          last.reversal = m[3].length === 2;
          if (a !== null) { last.amount = m[3] === "C" || m[3] === "RD" ? a : a ? -a : 0; sum += last.amount; } else readable = false;
        } else readable = false;
        const slash = v.indexOf("//");
        last.ref = slash < 0 || !m ? "" : v.slice(slash + 2).trim();
      } else if (f.tag === "86" && last) {
        const all = f.lines.join("");
        const sub = {};
        const parts = all.split(/\?(\d{2})/);                              // a "?" without two digits belongs to the text
        const code = /^[A-Za-z0-9]{0,4}$/.test(parts[0].trim()), front = parts.length > 1 && !code ? parts[0].trim() : "";
        const tagged = (use, before) => {
          const tags = [], get = {};
          let free = false;                                              // behind SVWZ+ stands free text
          if (/(EREF|KREF|MREF|CRED|DEBT|SVWZ)\+/.test(use)) for (const t of use.matchAll(SEPA)) if (!free || t[1] === "ABWA" || t[1] === "ABWE") { tags.push(t); free = free || t[1] === "SVWZ"; }          // "IBAN+BIC" in a sentence is text
          tags.forEach((t, i) => { if (get[t[1]] === undefined) get[t[1]] = use.slice(t.index + t[0].length, i + 1 < tags.length ? tags[i + 1].index : use.length).trim(); });
          last.e2e = get.EREF || "";
          last.purpose = [before, use.slice(0, tags.length ? tags[0].index : use.length).trim(), get.SVWZ].filter(Boolean).join(" ");
        };
        if (parts.length > 3 || (parts.length > 1 && code)) {                 // one single "?20" behind a text is part of it
          let use = "";
          for (let i = 1; i < parts.length; i += 2) if (/^(2\d|6[0-3])$/.test(parts[i])) use += parts[i + 1]; else sub[parts[i]] = (sub[parts[i]] || "") + parts[i + 1];
          last.text = ((sub[32] || "") + (sub[33] || "")).trim();
          last.iban = (sub[31] || "").trim();
          tagged(use, front);
        } else {
          const get = slashCodes(all.trim());
          const other = get && get.CNTP ? get.CNTP.split("/") : [];           // account/BIC/name/town/
          last.purpose = (get && unslashed((get.REMI || "").replace(/^(USTD|STRD)\/(\/|ISO\/|CUR\/)?/, ""))) || f.lines.join(" ").trim();
          if (get) {
            last.text = unslashed(get.NAME) || unslashed(other.slice(2, Math.max(3, other.length - 2)).join("/"));
            last.iban = unslashed(get.IBAN) || (other[0] || "").trim();
            last.e2e = unslashed(get.EREF);
          } else if (all.includes("SVWZ+")) tagged(all, "");
        }
        last = null;                                                     // one text for each transaction
      } else if (f.tag === "62F" || f.tag === "62M") {
        const b = bal(v);
        if (!b && !ended && f === fields[fields.length - 1] && CUT.test(f.lines.join("").trim())) return { error: "file_incomplete" };          // the file ends inside its last balance
        if (!b) warnings.add("balance_unreadable");
        unfinished = false;
        if (b && open !== null) balances.push({ account, open, close: b.v, sum, ok: readable && open + sum === b.v });
        open = null;
        last = null;
      }
    }
    if (unfinished || begun) return { error: "file_incomplete" };              // the closing balance is mandatory: without it the end of the file is missing
    return { records, balances, pending: 0, warnings: [...warnings] };
  }

  /* ---------------------------------------------------------------- OFX (SGML 1.x and XML 2.x) */
  /* Elements that hold other elements. In SGML only the end tag of a value may be missing, never the end tag of one of these. */
  const GROUPS = new Set(("OFX SIGNONMSGSRSV1 SONRS STATUS FI BANKMSGSRSV1 CREDITCARDMSGSRSV1 STMTTRNRS CCSTMTTRNRS STMTRS CCSTMTRS BANKACCTFROM CCACCTFROM BANKTRANLIST STMTTRN " +
    "BANKTRANLISTP STMTTRNP PAYEE BANKACCTTO CCACCTTO CURRENCY ORIGCURRENCY LEDGERBAL AVAILBAL").split(" "));
  const ONCE = ["TRNAMT", "DTPOSTED", "FITID", "TRNTYPE", "NAME", "MEMO"];
  /* SGML knows few entities and many banks write a bare "&" */
  const plainEntities = (v) => (v.indexOf("&") < 0 ? v : v.replace(/&(?:#x[0-9a-fA-F]{1,6}|#\d{1,7}|amp|lt|gt|quot|apos|nbsp);/g, (m) => { try { return m === "&nbsp;" ? " " : unescapeXml(m); } catch { return m; } }));

  /* OFX 1.x -> the same tree as parseXml; throws when the structure is damaged */
  function parseSgml(s) {
    const top = { n: "", c: [], t: "" }, stack = [top], re = /<(\/?)([A-Za-z][\w.:-]*)\s*(\/?)>/g;
    let m = re.exec(s), value = "";                                            // value: element with a text that may still be closed
    while (m) {
      const name = m[2].toUpperCase(), close = m[1] === "/", from = re.lastIndex, next = re.exec(s);
      let text = s.slice(from, next ? next.index : s.length).trim();
      if (text.startsWith("<![CDATA[") && text.endsWith("]]>")) text = text.slice(9, -3); else { if (text.indexOf("<") >= 0) throw new Error("ofx"); text = plainEntities(text); }
      if (m[3]) {                                                              // <MEMO/>: an empty value
        if (text || close || stack.length === 1) throw new Error("ofx");
        stack[stack.length - 1].c.push({ n: name, c: [], t: "" }); value = "";
      } else if (close) {
        if (text) throw new Error("ofx");
        if (value !== name) {
          for (;;) {
            const e = stack.pop();
            if (e.n === name) break;
            if (GROUPS.has(e.n) || !stack.length) throw new Error("ofx");
            for (const x of e.c) stack[stack.length - 1].c.push(x);          // an empty value without end tag: what follows is not inside it
            e.c = [];
          }
        }
        value = "";
      } else {
        const e = { n: name, c: [], t: text };
        if (stack.length === 1 && top.c.length) throw new Error("ofx");
        stack[stack.length - 1].c.push(e);
        if (text) { if (GROUPS.has(name)) throw new Error("ofx"); value = name; } else { value = ""; stack.push(e); if (stack.length > 60) throw new Error("ofx"); }
      }
      m = next;
    }
    if (stack.length !== 1 || !top.c.length) throw new Error("ofx");
    return top.c[0];
  }
  function upperTree(e) { e.n = e.n.toUpperCase(); e.t = e.t.trim(); e.c.forEach(upperTree); return e; }
  const all = (e, names, out) => { for (const c of e.c) if (names.includes(c.n)) out.push(c); else all(c, names, out); return out; };

  const ofxAmount = (raw) => minor(raw, true, true);

  /* without comments; a comment sign inside a CDATA section is text */
  const NOTE = "<!" + "--";                                                    // written in two parts: together it would change how a browser reads the script
  function dropComments(s) {
    let out = "", from = 0, pos = 0, note = s.indexOf(NOTE), data = s.indexOf("<![CDATA[");
    while (note >= 0) {
      const inData = data >= 0 && data < note, end = s.indexOf(inData ? "]]>" : "-->", (inData ? data : note) + (inData ? 9 : 4));
      if (end < 0) { if (!inData) break; data = -1; continue; }
      if (!inData) {
        if (/<\/?[A-Za-z]/.test(s.slice(note + 4, end))) return null;          // a comment that swallows elements could hide transactions
        out += s.slice(from, note); from = end + 3;
      }
      pos = end + 3;
      if (note < pos) note = s.indexOf(NOTE, pos);
      if (data >= 0 && data < pos) data = s.indexOf("<![CDATA[", pos);
    }
    return out + s.slice(from);
  }
  function readOfx(raw) {
    let end = raw.length;
    while (end > 0 && (raw[end - 1] === "\u001a" || raw[end - 1].trim() === "")) end--;          // Ctrl-Z: end of file in old programs
    const s = dropComments(raw.slice(0, end));
    if (s === null) return { error: "ofx_invalid" };
    if (/<!(DOCTYPE|ENTITY)/i.test(s)) return { error: "xml_forbidden" };
    if (!/<\/OFX\s*>\s*$/i.test(s)) return { error: "file_incomplete" };
    let doc;
    const xml = /^\s*<\?/.test(s);
    if (xml && XML_CONTROL.test(s)) return { error: "ofx_invalid" };
    try { doc = xml ? upperTree(parseXml(s)) : parseSgml(s.slice(s.search(/<OFX[\s>]/i)).replace(/^<OFX\s[^<>]*>/i, "<OFX>")); } catch { return { error: "ofx_invalid" }; }
    const records = [], balances = [], warnings = new Set(), statements = doc.n === "OFX" ? all(doc, ["STMTRS", "CCSTMTRS"], []) : [];
    if (!statements.length) return { error: "ofx_no_statement" };
    let pending = 0, booked = 0;
    for (const st of statements) {
      const cur = text(kid(st, "CURDEF")).toUpperCase(), account = text(kid(kid(st, "BANKACCTFROM") || kid(st, "CCACCTFROM"), "ACCTID"));
      if (!account) warnings.add("account_missing");
      pending += all(st, ["STMTTRNP"], []).length;
      let sum = 0;
      for (const b of [...kids(st, "STMTTRN"), ...kids(st, "BANKTRANLIST").flatMap((l) => kids(l, "STMTTRN"))]) {
        booked++;
        if (ONCE.some((n) => kids(b, n).length > 1)) return { error: "ofx_invalid" };          // two transactions melted into one
        const val = (n) => text(kid(b, n)), raw = val("TRNAMT"), dt = val("DTPOSTED"), du = val("DTUSER"), amount = ofxAmount(raw), foreign = kid(b, "CURRENCY");
        if (amount !== null) sum += amount;
        records.push({ date: P.parseDate(dt.slice(0, 8), "YMD"), rawDate: dt, valueDate: P.parseDate(du.slice(0, 8), "YMD") || "", amount, rawAmount: raw, cur: text(kid(foreign, "CURSYM")) || cur,
          text: val("NAME") || text(path(b, "PAYEE", "NAME")), purpose: val("MEMO"), id: val("FITID"), e2e: "", ref: "", account, iban: text(kid(kid(b, "BANKACCTTO") || kid(b, "CCACCTTO"), "ACCTID")), reversal: false, batch: 0 });
      }
      /* OFX names the closing balance only: it is shown, but there is nothing to check it against */
      const ledger = kid(st, "LEDGERBAL"), close = ledger ? ofxAmount(text(kid(ledger, "BALAMT"))) : null;
      if (close !== null) balances.push({ account, open: null, close, sum, ok: null }); else if (ledger) warnings.add("balance_unreadable");
    }
    const count = (e) => e.c.reduce((n, c) => n + (c.n === "STMTTRN" ? 1 : 0) + count(c), 0);
    if (count(doc) !== booked) return { error: "ofx_invalid" };                // a transaction in an unknown place must not get lost
    return { records, balances, pending, warnings: [...warnings] };
  }

  function detectFormat(s) {
    const head = s.replace(/^\s+/, "");
    if (head[0] === "<" && /BkToCstmrStmt|BkToCstmrAcctRpt/.test(head)) return "camt";
    if (/^(?:<|OFXHEADER)/i.test(head) && /<OFX[\s>]/i.test(head)) return "ofx";
    if (/(^|\n):20:/.test(head) && /(^|\n):6[01]/.test(head)) return "mt940";
    return "csv";
  }

  const F = { detectFormat, readCamt, readMt940, readOfx, parseXml, parseSgml, unescapeXml };
  if (typeof module !== "undefined" && module.exports) module.exports = F;
  else root.OptiFormats = F;
})(typeof self !== "undefined" ? self : this);
