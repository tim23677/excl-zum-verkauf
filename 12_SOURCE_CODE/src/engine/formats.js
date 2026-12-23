/* Optivance import engine V6, part 2: CAMT.053/052, MT940 and OFX readers.
 * Each reader returns { records, balances, pending } or { error }. A record has:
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
        if (code > 0x10ffff || code === 0) throw new Error("entity");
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
    const re = /<(?:\?[\s\S]*?\?|!--[\s\S]*?--|!\[CDATA\[([\s\S]*?)\]\]|\/([^\s>]+)\s*|([^\s/>!?][^\s/>]*)((?:\s+[^\s=/>]+\s*=\s*(?:"[^"<]*"|'[^'<]*'))*)\s*(\/?))>/y;           // sticky: a damaged file fails at once
    let pos = 0, m;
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
          for (const at of m[4].matchAll(/([^\s=]+)\s*=\s*(?:"([^"]*)"|'([^']*)')/g)) node.a[local(at[1])] = unescapeXml(at[2] !== undefined ? at[2] : at[3]);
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

  function minor(raw) {
    const p = P.splitAmount(raw);
    if (p.bad || p.mark || p.cur || p.amb) return null;
    const v = P.toMinor(p.body, ".");
    if (v === null) return minorLong(p);
    return p.sign < 0 && v ? -v : v;
  }
  /* CAMT allows up to five decimals; only trailing zeros may be dropped */
  function minorLong(p) {
    const m = /^(\d+)\.(\d{2})0{1,3}$/.exec(p.body);
    if (!m) return null;
    const v = P.toMinor(m[1] + "." + m[2], ".");
    return p.sign < 0 && v ? -v : v;
  }

  function party(node, name) {
    const p = kid(node, name);
    return text(path(p, "Pty", "Nm")) || text(kid(p, "Nm"));
  }
  function isoDate(node) {
    const v = text(kid(node, "Dt")) || text(kid(node, "DtTm"));
    return P.parseDate(v, "YMD") || "";
  }

  // Purpose as free text, then numbers of documents and the structured reference (RF…) unless they are already there
  function remittance(rmt) {
    const words = kids(rmt, "Ustrd").map(text).filter(Boolean);
    for (const st of kids(rmt, "Strd"))
      for (const v of [...kids(st, "RfrdDocInf").map((d) => text(kid(d, "Nb"))), text(path(st, "CdtrRefInf", "Ref"))])
        if (v && !words.join(" ").split(/\s+/).includes(v)) words.push(v);
    return words.join(" ");
  }
  function readCamt(s) {
    if (/<!(DOCTYPE|ENTITY)/i.test(s)) return { error: "xml_forbidden" };
    let doc;
    try { doc = parseXml(s); } catch { return { error: "xml_invalid" }; }
    const records = [], balances = [];
    let pending = 0;
    const msg = kid(doc, "BkToCstmrStmt") || kid(doc, "BkToCstmrAcctRpt");
    if (!msg) return { error: "xml_invalid" };
    for (const st of msg.c) {
      if (st.n !== "Stmt" && st.n !== "Rpt") continue;
      const idn = path(st, "Acct", "Id");
      const account = text(kid(idn, "IBAN")) || text(path(idn, "Othr", "Id"));
      let open = null, close = null, sum = 0, readable = true;
      for (const b of kids(st, "Bal")) {
        const code = text(path(b, "Tp", "CdOrPrtry", "Cd"));
        const v = minor(text(kid(b, "Amt")));
        if (v === null) continue;
        const signed = text(kid(b, "CdtDbtInd")) === "DBIT" ? -v : v;
        if (code === "OPBD" || (code === "PRCD" && open === null)) open = signed;
        else if (code === "CLBD") close = signed;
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
          const inc = d !== "DBIT";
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
        records.push({ ...base, ...info(txs[0] || null, dir), amount: cents, rawAmount: text(amtN), cur, id: "", batch: txs.length });
      }
      if (open !== null && close !== null) balances.push({ account, open, close, sum, ok: readable && open + sum === close });
    }
    return { records, balances, pending };
  }

  /* ---------------------------------------------------------------- MT940 */
  // Slash codes (Netherlands, Belgium, SWIFT): /NAME/Muster/REMI/USTD//Rechnung 5. Each code separates once; a second one is text.
  const SLASH = /\/(TRTP|TRCD|IBAN|BIC|NAME|REMI|EREF|MARF|CSID|CNTP|ORDP|BENM|RTRN|PREF|IREF|KREF|ULTB|ULTD|ULTC|ADDR|PURP|ISDT|OCMT|EXCH)\//g;
  function slashCodes(s) {
    const cuts = [], seen = new Set();
    for (const m of s.matchAll(SLASH)) if (!seen.has(m[1])) { seen.add(m[1]); cuts.push([m[1], m.index, m.index + m[0].length]); }
    if (!cuts.length || cuts[0][1] !== 0) return null;
    return Object.fromEntries(cuts.map(([k, , from], i) => [k, s.slice(from, i + 1 < cuts.length ? cuts[i + 1][1] : s.length)]));
  }
  const unslashed = (v) => (v || "").replace(/[\s/]+$/, "").trim();
  const SEPA = /(EREF|KREF|MREF|CRED|DEBT|SVWZ|ABWA|ABWE|IBAN|BIC|COAM|OAMT)\+/g;
  function readMt940(s) {
    const records = [], balances = [];
    const fields = [];
    for (const ln of s.split(/\r\n|\n|\r/)) {
      const m = /^:(\d{2}[A-Z]?):(.*)$/.exec(ln);
      if (m) fields.push({ tag: m[1], lines: [m[2]] });
      else if (/^-\}?\s*$/.test(ln) || /^\{\d:/.test(ln)) continue;
      else if (fields.length) fields[fields.length - 1].lines.push(ln);
    }
    let account = "", cur = "", open = null, sum = 0, readable = true, last = null;
    const bal = (v) => {
      const m = /^([CD])(\d{6})([A-Z]{3})([\d,]+)/.exec(v);
      if (!m) return null;
      const a = P.toMinor(m[4].replace(/,$/, ""), ",");
      return a === null ? null : { cur: m[3], v: m[1] === "D" ? -a : a };
    };
    const d6 = (v) => P.mkDate(2000 + +v.slice(0, 2), +v.slice(2, 4), +v.slice(4, 6));
    for (const f of fields) {
      const v = f.lines[0];
      if (f.tag === "20") last = null;
      else if (f.tag === "25") { account = v.trim(); }
      else if (f.tag === "60F" || f.tag === "60M") {
        const b = bal(v);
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
          const a = m[5].indexOf(".") >= 0 ? null : P.toMinor(m[5].replace(/,$/, ""), ",");
          last.reversal = m[3].length === 2;
          if (a !== null) { last.amount = m[3] === "C" || m[3] === "RD" ? a : a ? -a : 0; sum += last.amount; } else readable = false;
        } else readable = false;
        const slash = v.indexOf("//");
        last.ref = slash < 0 ? "" : v.slice(slash + 2).trim();
      } else if (f.tag === "86" && last) {
        const all = f.lines.join("");
        const sub = {};
        const parts = all.split("?");
        if (parts.length > 1 && /^\d{2}/.test(parts[1])) {
          let use = "";
          for (const p of parts.slice(1)) {
            const k = p.slice(0, 2);
            if (/^(2\d|6[0-3])$/.test(k)) use += p.slice(2); else if (/^\d\d$/.test(k)) sub[k] = (sub[k] || "") + p.slice(2);
          }
          last.text = ((sub[32] || "") + (sub[33] || "")).trim();
          last.iban = (sub[31] || "").trim();
          const tags = [...use.matchAll(SEPA)];
          if (tags.length) {
            const get = {};
            tags.forEach((t, i) => { get[t[1]] = use.slice(t.index + t[0].length, i + 1 < tags.length ? tags[i + 1].index : use.length).trim(); });
            last.e2e = get.EREF || "";
            last.purpose = get.SVWZ !== undefined ? get.SVWZ : use.slice(0, tags[0].index).trim();
          } else last.purpose = use.trim();
        } else {
          const get = slashCodes(all.trim());
          const other = get && get.CNTP ? get.CNTP.split("/") : [];           // account/BIC/name/town/
          last.purpose = (get && unslashed((get.REMI || "").replace(/^(USTD|STRD)\/(\/|ISO\/|CUR\/)?/, ""))) || f.lines.join(" ").trim();
          if (get) {
            last.text = unslashed(get.NAME) || unslashed(other.slice(2, Math.max(3, other.length - 2)).join("/"));
            last.iban = unslashed(get.IBAN) || (other[0] || "").trim();
            last.e2e = unslashed(get.EREF);
          }
        }
      } else if (f.tag === "62F" || f.tag === "62M") {
        const b = bal(v);
        if (b && open !== null) balances.push({ account, open, close: b.v, sum, ok: readable && open + sum === b.v });
        last = null;
      }
    }
    return { records, balances, pending: 0 };
  }

  /* ---------------------------------------------------------------- OFX (SGML 1.x and XML 2.x) */
  function readOfx(s) {
    if (/<!(DOCTYPE|ENTITY)/i.test(s)) return { error: "xml_forbidden" };
    const records = [];
    const val = (block, tag) => {
      const m = new RegExp("<" + tag + ">([^<\\r\\n]*)", "i").exec(block);
      if (!m) return "";
      try { return unescapeXml(m[1]).trim(); } catch { return m[1].trim(); }
    };
    for (const stmt of s.split(/<(?:CC)?STMTRS>/i).slice(1)) {
      const cur = val(stmt, "CURDEF").toUpperCase(), account = val(stmt, "ACCTID");
      for (const chunk of stmt.split(/<STMTTRN>/i).slice(1)) {
        const b = chunk.split(/<\/STMTTRN>|<\/BANKTRANLIST>/i)[0];
        const raw = val(b, "TRNAMT"), dt = val(b, "DTPOSTED");
        const p = P.splitAmount(raw);
        const u = p.bad || p.mark || p.cur || p.amb ? null : P.toMinor(p.body, p.body.indexOf(",") >= 0 && p.body.indexOf(".") < 0 ? "," : ".");
        const du = val(b, "DTUSER");
        records.push({ date: P.parseDate(dt.slice(0, 8), "YMD"), rawDate: dt, valueDate: (du && P.parseDate(du.slice(0, 8), "YMD")) || "", amount: u === null ? null : p.sign < 0 && u ? -u : u, rawAmount: raw,
          cur: /<CURRENCY>/i.test(b) ? val(b, "CURSYM") || cur : cur, text: val(b, "NAME"), purpose: val(b, "MEMO"), id: val(b, "FITID"), e2e: "", ref: "", account, iban: val(b, "BANKACCTTO"), reversal: false, batch: 0 });
      }
    }
    return { records, balances: [], pending: 0 };
  }

  function detectFormat(s) {
    const head = s.replace(/^\s+/, "");
    if (head[0] === "<" && /BkToCstmrStmt|BkToCstmrAcctRpt/.test(head)) return "camt";
    if (/<OFX>/i.test(head)) return "ofx";
    if (/(^|\n):20:/.test(head) && /(^|\n):6[01]/.test(head)) return "mt940";
    return "csv";
  }

  const F = { detectFormat, readCamt, readMt940, readOfx, parseXml, unescapeXml };
  if (typeof module !== "undefined" && module.exports) module.exports = F;
  else root.OptiFormats = F;
})(typeof self !== "undefined" ? self : this);
