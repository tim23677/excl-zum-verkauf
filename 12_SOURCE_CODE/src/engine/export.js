/* Values-only exports for the Import Engine: clipboard TSV and a minimal XLSX (ZIP + SpreadsheetML).
 * Text is always written as inline string, never as formula. */
(function (root) {
  "use strict";

  const L = {
    de: {
      head: ["Datum", "Betrag", "Buchungstext", "Verwendungszweck", "Kategorie", "Steuersatz", "Netto", "Status", "Hinweis", "Zeile", "Konto", "Originalbetrag", "Währung", "Kurs"],
      status: { ok: "OK", review: "Prüfen", error: "Fehler" }, sheet: "Bankdaten", log: "Protokoll",
      codes: { date_invalid: "Datum ungültig", amount_invalid: "Betrag ungültig", amount_zero: "Betrag ist 0", currency: "Fremdwährung",
        dup: "mögliche Dublette", reversal: "Storno/Rückbuchung", no_rule: "keine Regel", formula_char: "Formelzeichen entschärft", date_ambiguous: "Datumsformat mehrdeutig",
        sign_conflict: "widersprüchliches Vorzeichen", currency_conflict: "widersprüchliche Währungsangaben", rate_invalid: "Steuersatz der Regel ungültig",
        quote: "Anführungszeichen fehlerhaft", broken_quote: "Zeile defekt (Anführungszeichen)", columns: "Spaltenzahl passt nicht", dup_known: "bereits früher importiert",
        dup_approved: "Dublette manuell freigegeben", converted: "Fremdwährung umgerechnet", corrected: "manuell korrigiert",
        not_booked: "nicht gebucht (vorgemerkt/abgelehnt)", balance_line: "Saldozeile, keine Buchung", fee: "Gebühr nicht mitgebucht – separat erfassen",
        fee_split: "Gebühr als eigene Zeile gebucht", fee_row: "Gebührenzeile", fee_positive: "positive Gebühr – Vorzeichen prüfen",
        dup_other_account: "gleiche Buchung unter anderem Konto bekannt" },
      changes: "Änderungen", changeHead: ["Zeitpunkt", "Datei", "Zeile", "Aktion", "Vorher", "Nachher"],
    },
    en: {
      head: ["Date", "Amount", "Booking text", "Purpose", "Category", "Tax rate", "Net", "Status", "Note", "Line", "Account", "Original amount", "Currency", "Rate"],
      status: { ok: "OK", review: "Review", error: "Error" }, sheet: "Bank Data", log: "Log",
      codes: { date_invalid: "invalid date", amount_invalid: "invalid amount", amount_zero: "amount is 0", currency: "foreign currency",
        dup: "possible duplicate", reversal: "reversal/chargeback", no_rule: "no rule", formula_char: "formula character neutralised", date_ambiguous: "ambiguous date format",
        sign_conflict: "contradicting sign", currency_conflict: "contradicting currencies", rate_invalid: "invalid tax rate in rule",
        quote: "malformed quotes", broken_quote: "broken line (quotes)", columns: "column count mismatch", dup_known: "imported before",
        dup_approved: "duplicate approved manually", converted: "foreign currency converted", corrected: "corrected manually",
        not_booked: "not booked (pending/declined)", balance_line: "balance line, not a transaction", fee: "fee not booked – record it separately",
        fee_split: "fee booked as a separate row", fee_row: "fee row", fee_positive: "positive fee – check the sign",
        dup_other_account: "same booking known under another account" },
      changes: "Changes", changeHead: ["Time", "File", "Line", "Action", "Before", "After"],
    },
  };

  const note = (row, t) => {
    let s = row.codes.map((c) => t.codes[c]).join("; ");
    if (row.fee) s += " [" + (row.fee / 100).toFixed(2) + "]";
    if (row.origCur) s += " (" + (row.origCents / 100).toFixed(2) + " " + row.origCur + ")";
    if (row.fileName) s += " {" + row.fileName + "}";
    if (row.pairLine) s += " (→ " + row.pairLine + ")";
    if (row.rawDate !== undefined) s += " [" + row.rawDate + "]";
    if (row.rawAmount !== undefined) s += " [" + row.rawAmount + "]";
    return s;
  };

  /* Status values that may be transferred into the workbook: errors are excluded. */
  const usableRows = (res, includeDup) => res.rows.filter((r) => r.status !== "error" && (includeDup || !r.dup));

  function toTSV(res, lang, includeDup, decimalSep) {
    const t = L[lang] || L.de;
    const comma = decimalSep ? decimalSep === "," : lang !== "en";
    const num = (c) => { if (c === null) return ""; const s = (c / 100).toFixed(2); return comma ? s.replace(".", ",") : s; };
    const date = (d) => d; /* ISO dates are read as dates in every Excel locale */
    const txt = (s) => { const v = s.replace(/[\t\r\n]+/g, " "); return /^[=+\-@"]/.test(v) ? "· " + v : v; };
    const rate = (r) => (r === null ? "" : (comma ? String(Math.round(r * 1000) / 10).replace(".", ",") : String(Math.round(r * 1000) / 10)) + " %");
    const fx = (r) => (r === null || r === undefined ? "" : comma ? String(r).replace(".", ",") : String(r));
    return usableRows(res, includeDup).map((r) => [date(r.date), num(r.cents), txt(r.text), txt(r.purpose), txt(r.cat), rate(r.rate), num(r.net),
      t.status[r.status], txt(note(r, t)), r.line,
      txt(r.account || ""), num(r.origCents === undefined ? null : r.origCents), txt(r.origCur || ""), fx(r.fxRate)].join("\t")).join("\r\n");
  }

  const esc = (s) => String(s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ud800-\udfff\ufffe\uffff]/gu, "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const COL = "ABCDEFGHIJKLMN";
  const serial = (d) => (Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)) - Date.UTC(1899, 11, 30)) / 86400000;

  /* Styles: 0 default, 1 header, 2 date, 3 money, 4 percent */
  function sheetXML(head, rows, widths) {
    const out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
      '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>',
      "<cols>", widths.map((w, i) => `<col min="${i + 1}" max="${i + 1}" width="${w}" customWidth="1"/>`).join(""), "</cols><sheetData>",
      '<row r="1">', head.map((h, i) => `<c r="${COL[i]}1" t="inlineStr" s="1"><is><t>${esc(h)}</t></is></c>`).join(""), "</row>"];
    let n = 1;
    for (const cells of rows) {
      n++;
      let x = `<row r="${n}">`;
      for (let i = 0; i < cells.length; i++) {
        const c = cells[i];
        if (c === null || c === "") continue;
        const ref = COL[i] + n;
        if (typeof c === "string") x += `<c r="${ref}" t="inlineStr"><is><t xml:space="preserve">${esc(c.slice(0, 32000))}</t></is></c>`;
        else x += `<c r="${ref}"${c.s ? ` s="${c.s}"` : ""}><v>${c.v}</v></c>`;
      }
      out.push(x + "</row>");
    }
    out.push("</sheetData>", rows.length ? `<autoFilter ref="A1:${COL[head.length - 1]}${n}"/>` : "", "</worksheet>");
    return out.join("");
  }

  const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  function crc32(b) { let c = 0xffffffff; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }

  async function deflate(bytes) {
    if (typeof CompressionStream === "undefined") return null;
    const stream = new Blob([bytes]).stream().pipeThrough(new CompressionStream("deflate-raw"));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }

  async function zip(files) {
    const enc = new TextEncoder(), parts = [], central = [];
    let off = 0;
    const header = (size, fill) => { const b = new Uint8Array(size), d = new DataView(b.buffer); fill((o, v) => d.setUint16(o, v, true), (o, v) => d.setUint32(o, v, true)); return b; };
    for (const [name, text] of files) {
      const nb = enc.encode(name), raw = enc.encode(text), comp = await deflate(raw);
      const data = comp || raw, method = comp ? 8 : 0, crc = crc32(raw);
      parts.push(header(30, (s, l) => { l(0, 0x04034b50); s(4, 20); s(8, method); s(12, 0x21); l(14, crc); l(18, data.length); l(22, raw.length); s(26, nb.length); }), nb, data);
      central.push(header(46, (s, l) => { l(0, 0x02014b50); s(4, 20); s(6, 20); s(10, method); s(14, 0x21); l(16, crc); l(20, data.length); l(24, raw.length); s(28, nb.length); l(42, off); }), nb);
      off += 30 + nb.length + data.length;
    }
    const csize = central.reduce((a, b) => a + b.length, 0);
    const end = header(22, (s, l) => { l(0, 0x06054b50); s(8, files.length); s(10, files.length); l(12, csize); l(16, off); });
    const all = [...parts, ...central, end];
    const out = new Uint8Array(all.reduce((a, b) => a + b.length, 0));
    let p = 0;
    for (const a of all) { out.set(a, p); p += a.length; }
    return out;
  }

  /* Error list as CSV; cells starting like a formula are neutralised. */
  function toIssuesCSV(res, lang) {
    const t = L[lang] || L.de;
    const q = (v) => { let s = String(v === null || v === undefined ? "" : v); if (/^[=+\-@\t\r]/.test(s) && !/^-?\d+([.,]\d+)?$/.test(s)) s = "· " + s; return '"' + s.replace(/"/g, '""') + '"'; };
    const lines = [t.head.map(q).join(";")];
    const dec = (s) => (lang === "en" ? s : s.replace(".", ","));
    const num = (c) => dec((c / 100).toFixed(2));
    for (const r of res.rows) {
      if (r.status === "ok") continue;
      lines.push([r.date || r.rawDate, r.cents === null ? r.rawAmount : num(r.cents), r.text, r.purpose, r.cat,
        r.rate === null ? "" : dec(String(r.rate)), r.net === null ? "" : num(r.net), t.status[r.status], note(r, t), r.line, r.account || "", r.origCur ? num(r.origCents) : "", r.origCur || "", r.origCur ? dec(String(r.fxRate)) : ""].map(q).join(";"));
    }
    return lines.join("\r\n");
  }

  async function toXLSX(res, lang, includeDup) {
    const t = L[lang] || L.de;
    const money = (c) => (c === null ? null : { v: c / 100, s: 3 });
    const cellsOf = (r) => [r.date ? { v: serial(r.date), s: 2 } : (r.rawDate || ""), r.cents === null ? (r.rawAmount || "") : money(r.cents),
      r.text, r.purpose, r.cat, r.rate === null ? null : { v: r.rate, s: 4 }, money(r.net), t.status[r.status], note(r, t), { v: r.line },
      r.account || "", r.origCur ? money(r.origCents) : null, r.origCur || "", r.origCur ? { v: r.fxRate } : null];
    /* sheet 1 is what may be transferred; the log keeps every finding, errors included */
    const rows = usableRows(res, includeDup === true).map(cellsOf);
    const logRows = res.rows.filter((r) => r.status !== "ok").map(cellsOf);
    const widths = [12, 14, 34, 44, 20, 11, 14, 10, 40, 8, 22, 14, 9, 10];
    const names = [t.sheet, t.log], sheets = [sheetXML(t.head, rows, widths), sheetXML(t.head, logRows, widths)];
    if (res.changes && res.changes.length) {
      names.push(t.changes);
      sheets.push(sheetXML(t.changeHead, res.changes.map((c) => [c.time, c.file, { v: c.line }, c.action, c.before, c.after]), [22, 28, 8, 24, 40, 40]));
    }
    const head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
    const rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
    const ct = "application/vnd.openxmlformats-officedocument.spreadsheetml.";
    const files = [
      ["[Content_Types].xml", head + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>' +
        `<Override PartName="/xl/workbook.xml" ContentType="${ct}sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="${ct}styles+xml"/>` +
        names.map((_, k) => k + 1).map((i) => `<Override PartName="/xl/worksheets/sheet${i}.xml" ContentType="${ct}worksheet+xml"/>`).join("") + "</Types>"],
      ["_rels/.rels", head + `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="${rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>`],
      ["xl/workbook.xml", head + `<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="${rel}"><sheets>` + names.map((n, k) => `<sheet name="${n}" sheetId="${k + 1}" r:id="rId${k + 1}"/>`).join("") + "</sheets></workbook>"],
      ["xl/_rels/workbook.xml.rels", head + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
        names.map((_, k) => k + 1).map((i) => `<Relationship Id="rId${i}" Type="${rel}/worksheet" Target="worksheets/sheet${i}.xml"/>`).join("") + `<Relationship Id="rId${names.length + 1}" Type="${rel}/styles" Target="styles.xml"/></Relationships>`],
      ["xl/styles.xml", head + '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="3"><numFmt numFmtId="164" formatCode="' + (lang === "en" ? "yyyy-mm-dd" : "dd.mm.yyyy") + '"/><numFmt numFmtId="165" formatCode="#,##0.00;[Red]-#,##0.00"/><numFmt numFmtId="166" formatCode="0.0%"/></numFmts>' +
        '<fonts count="2"><font><sz val="10"/><name val="Arial"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Arial"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF0B2545"/></patternFill></fill></fills>' +
        '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="5"><xf xfId="0"/><xf xfId="0" fontId="1" fillId="2" applyFont="1" applyFill="1"/><xf xfId="0" numFmtId="164" applyNumberFormat="1"/><xf xfId="0" numFmtId="165" applyNumberFormat="1"/><xf xfId="0" numFmtId="166" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'],
      ...sheets.map((x, k) => [`xl/worksheets/sheet${k + 1}.xml`, x]),
    ];
    return zip(files);
  }

  const X = { toTSV, toXLSX, toIssuesCSV, usableRows, labels: L, note };
  if (typeof module !== "undefined" && module.exports) module.exports = X;
  else root.OptivanceExport = X;
})(typeof self !== "undefined" ? self : this);
