/* Values-only exports in the column layout of the sheet "Bankdaten": clipboard TSV, CSV and XLSX.
 * Text is always written as text, never as a formula. */
(function (root) {
  "use strict";
  const Z = typeof module !== "undefined" && module.exports ? require("./xlsx.js") : root.OptiXlsx;

  const L = {
    de: {
      status: { ok: "OK", review: "Prüfen", error: "Fehler", dup: "Dublette" }, sheet: "Bankdaten", log: "Protokoll", sum: "Kontrolle", decision: ["ausgelassen", "übernommen", "offen"], decisionHead: "Entscheidung", fileHead: "Datei",
      codes: { csv_quote: "Anführungszeichen nicht geschlossen", csv_multiline: "Zeilenumbruch in Anführungszeichen enthält eine weitere Buchung", csv_columns: "Spaltenzahl passt nicht zur Kopfzeile",
        date_invalid: "Datum ungültig", amount_invalid: "Betrag ungültig oder über 1 Billion", sign_invalid: "Soll/Haben-Kennzeichen fehlt oder ungültig", sign_conflict: "Vorzeichen widerspricht Soll/Haben", amount_zero: "Betrag ist 0", amount_too_large: "umgerechneter Betrag über 1 Billion",
        currency_conflict: "widersprüchliche Währungsangaben", currency_unknown: "Währung unbekannt", currency_ambiguous: "Währungssymbol mehrdeutig – bitte festlegen", currency: "Fremdwährung ohne Wechselkurs", capacity: "Blatt Bankdaten ist voll", sum_too_large: "Gesamtsumme über 15 Stellen, in Excel nicht mehr centgenau",
        dup_id: "Dublette: gleiche Transaktions-ID", dup_ref: "Dublette: gleiche Bankreferenz, Datum und Betrag", dup_repeat: "Dublette: Umsatz wurde schon importiert", id_conflict: "gleiche Transaktions-ID, aber anderer Betrag oder anderes Datum",
        dup_possible: "mögliche Dublette", used_twice: "Rechnung oder Ausgabe ist schon durch einen anderen Umsatz dieses Imports beglichen", converted: "umgerechnet", reversal: "Storno/Rückbuchung", no_rule: "keine Regel", rate_invalid: "Steuersatz der Regel ungültig", formula_char: "Formelzeichen entschärft", control_char: "Steuerzeichen entfernt, bitte Referenz und Namen prüfen", date_ambiguous: "Datumsformat mehrdeutig" },
      control: ["Datei", "gelesen", "OK", "Prüfen", "Fehler", "Dubletten", "Eingänge", "Ausgänge", "Zeilen geprüft", "Übernommen", "Ausgelassen"],
    },
    en: {
      status: { ok: "OK", review: "Review", error: "Error", dup: "Duplicate" }, sheet: "Bank Data", log: "Log", sum: "Control", decision: ["left out", "taken over", "open"], decisionHead: "Decision", fileHead: "File",
      codes: { csv_quote: "quotation mark not closed", csv_multiline: "line break inside quotes contains another transaction", csv_columns: "number of columns does not match the header",
        date_invalid: "invalid date", amount_invalid: "invalid amount or above 1 trillion", sign_invalid: "debit/credit marker missing or invalid", sign_conflict: "sign contradicts debit/credit marker", amount_zero: "amount is 0", amount_too_large: "converted amount above 1 trillion",
        currency_conflict: "contradicting currencies", currency_unknown: "unknown currency", currency_ambiguous: "ambiguous currency symbol – please decide", currency: "foreign currency without exchange rate", capacity: "Bank Data sheet is full", sum_too_large: "total above 15 digits, no longer exact to the cent in Excel",
        dup_id: "duplicate: same transaction ID", dup_ref: "duplicate: same bank reference, date and amount", dup_repeat: "duplicate: transaction was imported before", id_conflict: "same transaction ID but different amount or date",
        dup_possible: "possible duplicate", used_twice: "invoice or expense is already settled by another transaction of this import", converted: "converted", reversal: "reversal/chargeback", no_rule: "no rule", rate_invalid: "tax rate of the rule is invalid", formula_char: "formula character neutralised", control_char: "control characters removed, please check reference and name", date_ambiguous: "ambiguous date format" },
      control: ["File", "read", "OK", "Review", "Error", "Duplicates", "Money in", "Money out", "Lines checked", "Taken over", "Left out"],
    },
  };

  /* A leading formula character would be executed by spreadsheet programs when pasted */
  const RISKY = /^\s*[=+\-@\uff1d\uff0b\uff0d\uff20]/;
  const HARMLESS = /^[^\s=+\-@\uff1d\uff0b\uff0d\uff20][^\t\r\n]*$/;
  function safeText(s) {
    if (typeof s === "string" && (s === "" || HARMLESS.test(s))) return s;                  // nearly every text
    const v = String(s === null || s === undefined ? "" : s).replace(/[\t\r\n]+/g, " ");
    return RISKY.test(v) ? "· " + v.trim() : v;
  }
  /* The text as it was before safeText, to compare new files with rows that are already in the workbook */
  function plainText(s) {
    const v = String(s === null || s === undefined ? "" : s);
    return v.startsWith("· ") && RISKY.test(v.slice(2)) ? v.slice(2) : v;
  }

  function note(row, t) {
    let s = row.codes.length === 0 ? "" : row.codes.length === 1 ? t.codes[row.codes[0]] || row.codes[0] : row.codes.map((c) => t.codes[c] || c).join("; ");
    if (row.orig !== null && row.orig !== undefined) s += ` (${row.cur} ${(row.orig / 100).toFixed(2)})`;
    if (row.pairLine) s += " (→ " + row.pairLine + ")";
    for (const k of ["rawDate", "rawAmount", "raw"]) if (row[k] !== undefined) s += " [" + row[k] + "]";
    return s;
  }

  function valueOf(r, key, t, cur) {
    switch (key) {
      case "date": return r.date ? { date: r.date } : safeText(r.rawDate);
      case "amt": return r.cents === null ? safeText(r.rawAmount) : r.cents / 100;
      case "text": case "purpose": case "cat": case "account": case "e2e": return safeText(r[key]);
      case "rate": return r.rate;
      case "net": return r.net === null ? null : r.net / 100;
      case "status": return t.status[r.status];
      case "note": return safeText(note(r, t));
      case "line": return r.line;
      case "txid": return safeText(r.id);
      case "bankref": return safeText(r.ref);
      case "cur": return safeText(r.orig === null || r.orig === undefined ? r.cur || cur : cur);
      default: return "";                       // assignment, document and reference are filled by the takeover
    }
  }

  function lineOf(r, schema, t, cur, comma) {
    return schema.bank.map((c) => {
      const v = valueOf(r, c.key, t, cur);
      if (v === null || v === undefined || v === "") return "";
      if (typeof v === "object") return v.date;                    // ISO dates are read as dates in every Excel locale
      if (typeof v !== "number") return v;
      if (c.key === "line") return String(v);
      const x = c.key === "rate" ? Math.round(v * 1e6) / 1e4 + "%" : v.toFixed(2);
      return comma ? x.replace(".", ",") : x;
    });
  }

  const isComma = (decimal, lang) => (decimal || (lang === "en" ? "." : ",")) === ",";

  function toTSV(rows, schema, lang, decimal, cur) {
    return rows.map((r) => lineOf(r, schema, L[lang], cur, isComma(decimal, lang)).map((x) => (x[0] === '"' ? "· " + x : x)).join("\t")).join("\r\n");
  }

  function toCSV(rows, schema, lang, decimal, cur) {
    const comma = isComma(decimal, lang), sep = comma ? ";" : ",", enc = new TextEncoder();
    /* a file opened with the wrong separator is cut inside the texts: no piece may begin with a formula character */
    const q = (x) => (/[",;\t]/.test(x) ? '"' + x.replace(/([,;\t][\s"]*)(?=[=+\-@\uff1d\uff0b\uff0d\uff20])/g, "$1· ").replace(/"/g, '""') + '"' : x);
    const parts = [enc.encode("\ufeff" + schema.bank.map((c) => q(c[lang])).join(sep) + "\r\n")];
    let buf = "";
    for (const r of rows) {
      buf += lineOf(r, schema, L[lang], cur, comma).map(q).join(sep) + "\r\n";
      if (buf.length > 1 << 20) { parts.push(enc.encode(buf)); buf = ""; }
    }
    parts.push(enc.encode(buf));
    return Z.join(parts);
  }

  /* Styles: 0 default, 1 header, 2 date, 3 money, 4 percent */
  const STYLE = { date: 2, amt: 3, net: 3, rate: 4 };
  function* sheetXml(heads, widths, rows) {
    const letters = heads.map((_, i) => Z.colName(i + 1));
    yield '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">' +
      '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>' +
      widths.map((w, i) => `<col min="${i + 1}" max="${i + 1}" width="${w}" customWidth="1"/>`).join("") + '</cols><sheetData><row r="1">' +
      heads.map((h, i) => Z.cellXml(letters[i] + "1", { v: h }, 1)).join("") + "</row>";
    let n = 1, buf = "";
    for (const cells of rows) {
      n++;
      buf += `<row r="${n}">`;
      for (let i = 0; i < cells.length; i++) {
        const c = cells[i];
        if (c.v !== null && c.v !== undefined && c.v !== "") buf += Z.cellXml(letters[i] + n, c, c.s && typeof c.v !== "string" ? c.s : null);
      }
      buf += "</row>";
      if (buf.length > 1 << 20) { yield buf; buf = ""; }
    }
    yield buf + "</sheetData>" + (n > 1 ? `<autoFilter ref="A1:${letters[letters.length - 1]}${n}"/>` : "") + "</worksheet>";
  }

  async function toXLSX(rows, log, summary, schema, lang, cur) {
    const t = L[lang], LIMIT = 1048575;
    const cellsOf = function* (list, extra) {
      for (const r of list) {
        const a = schema.bank.map((c) => ({ v: valueOf(r, c.key, t, cur), s: STYLE[c.key] || 0 }));
        if (extra) a.push({ v: t.decision[r.take] }, { v: summary.files[r.file] ? safeText(summary.files[r.file].name) : "" });
        yield a;
      }
    };
    const heads = schema.bank.map((c) => c[lang]), widths = schema.bank.map((c) => c.width), sheets = [];
    /* more rows than one sheet can hold are split over several sheets, never cut off */
    for (let i = 0, k = 1; i === 0 || i < rows.length; i += LIMIT, k++) sheets.push([t.sheet + (k > 1 ? " " + k : ""), heads, widths, cellsOf(rows.slice(i, i + LIMIT), false)]);
    for (let i = 0, k = 1; i === 0 || i < log.length; i += LIMIT, k++) sheets.push([t.log + (k > 1 ? " " + k : ""), [...heads, t.decisionHead, t.fileHead], [...widths, 14, 30], cellsOf(log.slice(i, i + LIMIT), true)]);
    const line = (list) => list.map((v, j) => ({ v, s: j === 6 || j === 7 ? 3 : 0 }));
    const control = summary.files.map((f) => { const x = f.totals; return line([safeText(f.name), x.read, x.ok, x.review, x.error, x.dup, x.income / 100, x.expense / 100, f.format !== "csv" ? "–" : f.lineCheck ? "OK" : "!"]); });
    control.push(line(["Σ", summary.read, summary.ok, summary.review, summary.error, summary.dup, summary.income / 100, summary.expense / 100, "", summary.taken, summary.skipped]));
    sheets.push([t.sum, t.control, [34, 10, 10, 10, 10, 12, 16, 16, 14, 14, 14], control]);
    const head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
    const main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main", pkg = "http://schemas.openxmlformats.org/package/2006/";
    const ct = "application/vnd.openxmlformats-officedocument.spreadsheetml.", nf = lang === "en" ? "yyyy-mm-dd" : "dd.mm.yyyy";
    const each = (fn) => sheets.map((s, i) => fn(i + 1, s)).join("");
    return Z.writeZip([
      ["[Content_Types].xml", head + `<Types xmlns="${pkg}content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>` +
        `<Override PartName="/xl/workbook.xml" ContentType="${ct}sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="${ct}styles+xml"/>` + each((i) => `<Override PartName="/xl/worksheets/sheet${i}.xml" ContentType="${ct}worksheet+xml"/>`) + "</Types>"],
      ["_rels/.rels", head + `<Relationships xmlns="${pkg}relationships"><Relationship Id="rId1" Type="${rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>`],
      ["xl/workbook.xml", head + `<workbook xmlns="${main}" xmlns:r="${rel}"><sheets>` + each((i, s) => `<sheet name="${Z.esc(s[0])}" sheetId="${i}" r:id="rId${i}"/>`) + "</sheets></workbook>"],
      ["xl/_rels/workbook.xml.rels", head + `<Relationships xmlns="${pkg}relationships">` + each((i) => `<Relationship Id="rId${i}" Type="${rel}/worksheet" Target="worksheets/sheet${i}.xml"/>`) + `<Relationship Id="rId${sheets.length + 1}" Type="${rel}/styles" Target="styles.xml"/></Relationships>`],
      ["xl/styles.xml", head + `<styleSheet xmlns="${main}"><numFmts count="3"><numFmt numFmtId="164" formatCode="${nf}"/><numFmt numFmtId="165" formatCode="#,##0.00;[Red]-#,##0.00"/><numFmt numFmtId="166" formatCode="0.0%"/></numFmts>` +
        '<fonts count="2"><font><sz val="10"/><name val="Calibri"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF0B2545"/></patternFill></fill></fills>' +
        '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="5"><xf xfId="0"/><xf xfId="0" fontId="1" fillId="2" applyFont="1" applyFill="1"/><xf xfId="0" numFmtId="164" applyNumberFormat="1"/><xf xfId="0" numFmtId="165" applyNumberFormat="1"/><xf xfId="0" numFmtId="166" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'],
      ...sheets.map((s, i) => [`xl/worksheets/sheet${i + 1}.xml`, sheetXml(s[1], s[2], s[3])]),
    ]);
  }

  const X = { labels: L, note, safeText, plainText, toTSV, toCSV, toXLSX };
  if (typeof module !== "undefined" && module.exports) module.exports = X;
  else root.OptivanceExport = X;
})(typeof self !== "undefined" ? self : this);
