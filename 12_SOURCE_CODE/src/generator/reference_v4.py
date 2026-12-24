"""Independent pure-Python reference for the V4 modules (no spreadsheet logic is reused)."""
import calendar
import datetime as dt
import math

import v4_labels as VL

import reference

D = dt.date
EPOCH = D(1899, 12, 30)


def serial(d):
    return float((d - EPOCH).days)


def edate(d, k):
    m0 = d.month - 1 + k
    y, m = d.year + m0 // 12, m0 % 12 + 1
    return D(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def ym(d):
    return d.year * 12 + d.month


def nz(x):
    return float(x) if isinstance(x, (int, float)) else 0.0


def compute(ds, tier, today=None, base=None):
    v = ds.get("v4")
    if not v:
        return {}
    out = {}
    asof = ds.get("asof") or today or D.today()
    y = reference.report_year(ds, today)
    fy0, fy1 = reference.fiscal_year(y, ds.get("fym", 1))
    ytd = fy0 - dt.timedelta(days=1) if asof < fy0 else min(asof, fy1)
    months = 0 if asof < fy0 else (12 if asof > fy1 else (asof.year - fy0.year) * 12 + asof.month - fy0.month + 1)
    # ---- fixed costs
    tm = tg = 0.0
    for i, r in enumerate(v["fix"]):
        mi = VL.months(r["iv"])
        act = bool(r.get("start") and r["start"] <= asof and (not r.get("end") or r["end"] >= asof))
        mon = nz(r["net"]) / mi if (act and mi > 0) else 0.0
        out[f"fix_mon{i}"], out[f"fix_yr{i}"], out[f"fix_monb{i}"] = mon, mon * 12, mon * (1 + nz(r["rate"]))
        tm += mon
        tg += mon * (1 + nz(r["rate"]))
    out["fix_month"], out["fix_year"], out["fix_month_gross"] = tm, tm * 12, tg
    # ---- recurring
    rec = v["recur"]
    for i, r in enumerate(rec):
        mi = VL.months(r["iv"])
        f0, last = r.get("first"), r.get("last")
        sign = 1 if r["typ"] in ("Einnahme", "Income") else -1
        out[f"rcur_mon{i}"] = sign * nz(r["net"]) / mi if mi else 0.0
        if not f0 or mi == 0:
            out[f"rcur_next{i}"] = None
            continue
        if f0 >= asof:
            cand = f0
        else:
            diff = (asof.year - f0.year) * 12 + asof.month - f0.month
            k = math.ceil(diff / mi)
            cand = edate(f0, k * mi)
            if cand < asof:
                cand = edate(f0, (k + 1) * mi)
        out[f"rcur_next{i}"] = None if cand > (last or D(2999, 12, 31)) else serial(cand)
    for n in range(12):
        m0 = asof.month - 1 + n
        dm = D(asof.year + m0 // 12, m0 % 12 + 1, 1)
        eom = calendar.monthrange(dm.year, dm.month)[1]
        tot = {"in": 0.0, "out": 0.0, "ing": 0.0, "outg": 0.0}
        for r in rec:
            mi = VL.months(r["iv"])
            f0, last = r.get("first"), r.get("last")
            if not f0 or mi == 0:
                continue
            diff = ym(dm) - ym(f0)
            if diff < 0 or diff % mi:
                continue
            if last and not (ym(last) > ym(dm) or (ym(last) == ym(dm) and min(f0.day, eom) <= last.day)):
                continue
            kind = "in" if r["typ"] in ("Einnahme", "Income") else "out" if r["typ"] in ("Ausgabe", "Expense") else None
            if not kind:
                continue
            tot[kind] += nz(r["net"])
            tot[kind + "g"] += nz(r["net"]) * (1 + nz(r["rate"]))
        out[f"rcur_m{n}"] = serial(dm)
        out[f"rcur_in{n}"], out[f"rcur_out{n}"], out[f"rcur_bal{n}"] = tot["in"], tot["out"], tot["in"] - tot["out"]
        out[f"rcur_ing{n}"], out[f"rcur_outg{n}"], out[f"rcur_balg{n}"] = tot["ing"], tot["outg"], tot["ing"] - tot["outg"]
    # ---- budget plan (Basic)
    if tier == "basic" and v["bbud"]:
        pe = pi = ae = ai = 0.0
        for i, r in enumerate(v["bbud"]):
            inc = r["typ"] in ("Einnahme", "Income")
            led = ds["income"] if inc else ds["expense"]
            act = sum(nz(x["net"]) for x in led if x["cat"] == r["cat"] and fy0 <= x["date"] <= ytd)
            pl = nz(r["plan"]) * months / 12
            out[f"bbud_pytd{i}"], out[f"bbud_act{i}"], out[f"bbud_var{i}"] = pl, act, act - pl
            if inc:
                pi, ai = pi + pl, ai + act
            else:
                pe, ae = pe + pl, ae + act
        out["bbud_plan_exp"], out["bbud_act_exp"], out["bbud_plan_inc"], out["bbud_act_inc"] = pe, ae, pi, ai
    # ---- goals
    tt = tmiss = 0.0
    for i, r in enumerate(v["sgoal"]):
        miss = max(nz(r["target"]) - nz(r["saved"]), 0.0)
        tt += nz(r["target"])
        tmiss += miss
        out[f"sgoal_miss{i}"] = miss
        if miss == 0:
            mn = 0
        elif nz(r["monthly"]) > 0:
            mn = math.ceil(round(miss / nz(r["monthly"]), 9))
        else:
            mn = None
        out[f"sgoal_mneed{i}"] = None if mn is None else float(mn)
        out[f"sgoal_eta{i}"] = None if mn is None else serial(edate(asof, mn))
        td = r.get("td")
        if td:
            out[f"sgoal_req{i}"] = 0.0 if miss == 0 else miss / max(1, (td.year - asof.year) * 12 + td.month - asof.month)
        else:
            out[f"sgoal_req{i}"] = None
    out["sgoal_target"], out["sgoal_miss"] = tt, tmiss
    out["sgoal_prog"] = None if tt <= 0 else (tt - tmiss) / tt
    if tier in ("pro", "ultimate") and base is not None and "bank" in v:
        out.update(compute_pro(ds, v, base, asof))
    if tier == "ultimate":
        compute_ult(ds, out, asof)
    return out


# ====================================================================== Professional modules
def parse_date(raw, fmt):
    """Independent re-implementation of the bank date rules (numeric cells pass through; text is split on the separator)."""
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        return float(int(raw))
    sep = {"DD.MM.YYYY": ".", "YYYY-MM-DD": "-", "MM/DD/YYYY": "/"}[fmt]
    t = str(raw).replace("\u00a0", " ").replace("T", " ").strip()
    parts = t.split(sep)
    if len(parts) < 3:
        return None
    a, b, c = parts[0], parts[1], parts[2].split(" ")[0]
    if not (a.isascii() and a.isdigit() and b.isascii() and b.isdigit() and c.isascii() and c.isdigit()):
        return None
    a, b, c = int(a), int(b), int(c)
    if fmt == "YYYY-MM-DD":
        y, m, d = a, b, c
    elif fmt == "MM/DD/YYYY":
        y, m, d = c, a, b
    else:
        y, m, d = c, b, a
    if y < 100:
        y += 2000
    if not (1990 <= y <= 2100 and 1 <= m <= 12 and 1 <= d <= 31):
        return None
    try:
        return serial(D(y, m, d))
    except ValueError:
        return None


def parse_amount(raw, dec):
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    t = str(raw)
    for ch in (" ", "\u00a0", "\u20ac", "EUR", "$"):
        t = t.replace(ch, "")
    neg = t.startswith("-") or t.endswith("-")
    t = t.replace("-", "").replace("+", "")
    t = t.replace(".", "") if dec == "," else t.replace(",", "")
    if t.count(dec) > 1:
        return None
    ip, _, fp = t.partition(dec)
    both = ip + fp
    if not both or len(fp) > 2 or not (both.isascii() and both.isdigit()):
        return None
    val = round(int(ip or "0") + (int(fp) / 10 ** len(fp) if fp else 0.0), 2)
    return -val if neg else val


def bank_eval(ds, v):
    cfg = v["bank_cfg"]
    both = ("Beide", "Both")
    ty = VL.ty("de" if ds["currency"] == "EUR" else "en")
    [r for r in v["rules"] if r.get("kw")]
    rows, seen = [], {}
    for n, r in enumerate(v["bank"], start=1):
        txt, pur = r.get("txt") or "", r.get("pur") or ""
        date = parse_date(r.get("draw"), cfg["datefmt"])
        amt = parse_amount(r.get("araw"), cfg["dec"])
        typ = "" if amt is None else (ty[0] if amt > 0 else ty[1] if amt < 0 else "")
        idx = None
        if typ and (txt + pur):
            hay = (txt + " " + pur).lower()
            for k, ru in enumerate(v["rules"], start=1):
                if ru.get("kw") and ru["kw"].lower() in hay and ru["scope"] in (typ, both[0], both[1], "", None):
                    idx = k
                    break
        key = None
        if date is not None and amt is not None:
            t = " ".join(txt.split()).upper()
            key = (date, round(amt, 2), t.replace("~", "_").replace("*", "_").replace("?", "_")[:60])
        dup = 0
        if key is not None:
            if key in seen:
                dup = 1
            else:
                seen[key] = n
        def first(x):
            return x[:1]
        inj = 1 if any(first(x) and (first(x) in "=+-@" or ord(first(x)) < 32) for x in (txt, pur)) else 0
        rule = v["rules"][idx - 1] if idx else None
        rate = rule["rate"] if rule and rule.get("rate") not in (None, "") else None
        net = None if (amt is None or rate is None) else round(abs(amt) / (1 + rate) + 1e-9, 2)
        err = date is None or amt is None or amt == 0
        warn = dup == 1 or (amt not in (None, 0) and idx is None) or inj == 1
        lang_de = ds["currency"] == "EUR"
        status = ("Fehler" if lang_de else "Error") if err else (("Prüfen" if lang_de else "Review") if warn else "OK")
        rows.append({"date": date, "amt": amt, "typ": typ, "cat": (rule["cat"] if rule else ""), "rate": rate, "net": net, "dup": (dup if key is not None else None),
                         "inj": inj, "status": status, "idx": idx, "blank": not (r.get("draw") or r.get("araw") or txt or pur)})
    return rows


def compute_pro(ds, v, base, asof):
    out = {}
    lang_de = ds["currency"] == "EUR"
    rows = bank_eval(ds, v)
    ty = VL.ty("de" if lang_de else "en")
    for i, r in enumerate(rows):
        out[f"bank_date{i}"], out[f"bank_amt{i}"] = r["date"], r["amt"]
        out[f"bank_typ{i}"], out[f"bank_cat{i}"] = r["typ"], r["cat"]
        out[f"bank_rate{i}"], out[f"bank_net{i}"] = r["rate"], r["net"]
        out[f"bank_status{i}"], out[f"bank_dup{i}"], out[f"bank_inj{i}"] = r["status"], r["dup"], float(r["inj"])
        out[f"bank_idx{i}"] = None if r["idx"] is None else float(r["idx"])
    st = [r["status"] for r in rows]
    err_s, chk_s = ("Fehler", "Prüfen") if lang_de else ("Error", "Review")
    out["bank_n"] = float(len(rows))
    out["bank_ok"], out["bank_chk"], out["bank_err"] = float(st.count("OK")), float(st.count(chk_s)), float(st.count(err_s))
    out["bank_dups"] = float(sum(1 for r in rows if r["dup"] == 1))
    out["bank_unc"] = float(sum(1 for r in rows if r["status"] != err_s and r["cat"] == ""))
    out["bank_inc"] = sum(r["amt"] for r in rows if r["typ"] == ty[0] and r["status"] != err_s)
    out["bank_exp"] = -sum(r["amt"] for r in rows if r["typ"] == ty[1] and r["status"] != err_s)
    # ---- dunning overview
    invs = base["_invs"]
    t1, t2, t3 = v["dun_cfg"]["t"]
    od = [(i, x) for i, x in enumerate(invs) if x["open"] > 0 and x["dover"] > 0]
    out["dun_n"] = float(len(od))
    out["dun_sum"] = sum(x["open"] for _, x in od)
    def cnt(t):
        return sum(1 for _, x in od if x["dover"] >= t)
    out["dun_l1"], out["dun_l2"], out["dun_l3"] = float(cnt(t1) - cnt(t2)), float(cnt(t2) - cnt(t3)), float(cnt(t3))
    out["dun_l0"] = float(len(od) - cnt(t1))
    srt = sorted(od, key=lambda p: (-p[1]["dover"], p[0]))
    for k in range(25):
        if k < len(srt):
            x = srt[k][1]
            out[f"dun_s{k}_inv"], out[f"dun_s{k}_days"], out[f"dun_s{k}_amt"] = x["id"], float(x["dover"]), x["open"]
            out[f"dun_s{k}_lvl"] = 3.0 if x["dover"] >= t3 else 2.0 if x["dover"] >= t2 else 1.0 if x["dover"] >= t1 else 0.0
        else:
            for suf in ("inv", "days", "amt", "lvl"):
                out[f"dun_s{k}_{suf}"] = None
    # ---- tax reserve
    ytd, months = base["_ytd"], base["_months"]
    fy0 = reference.fiscal_year(reference.report_year(ds, asof), ds.get("fym", 1))[0]
    sur = base["_rev"](fy0, ytd) - base["_exp"](fy0, ytd)
    cfg = v["res_cfg"]
    reserve = max(sur, 0) * cfg["rate"]
    short = max(reserve - cfg["held"], 0)
    left = max(1, 12 - months)
    out.update(res_surplus=sur, res_reserve=reserve, res_short=short, res_months=float(left), res_monthly=short / left, res_vat=base["taxbal_fy"])
    # ---- month-end close
    y, m = reference.report_year(ds, asof), v["close_cfg"]["month"]
    y += m < ds.get("fym", 1)              # months before the start month belong to the next calendar year
    s, e = D(y, m, 1), D(y, m, calendar.monthrange(y, m)[1])
    sp, ep = D(y - 1, m, 1), D(y - 1, m, calendar.monthrange(y - 1, m)[1])
    rv, ex = base["_rev"](s, e), base["_exp"](s, e)
    rvp, exp_ = base["_rev"](sp, ep), base["_exp"](sp, ep)
    out.update(cl_rev=rv, cl_exp=ex, cl_sur=rv - ex, cl_rev_py=rvp, cl_exp_py=exp_, cl_sur_py=rvp - exp_)
    out["cl_mar"] = (rv - ex) / rv if rv != 0 else ("nicht definiert" if lang_de else "not defined")
    out["cl_inv_n"] = float(sum(1 for x in invs if x["cnt"] == 1 and x.get("date") and s <= x["date"] <= e))
    out["cl_inv_net"] = sum(x["netw"] for x in invs if x.get("date") and s <= x["date"] <= e)
    out["cl_cashin"] = sum(p["cash"] for p in base["_pays"] if p.get("date") and s <= p["date"] <= e)
    out["cl_rec_open"] = base["rec_open"]
    out["cl_status"] = ("noch offen" if lang_de else "still open") if not all(v["close_cfg"]["checks"]) else None
    # ---- quote template
    q = v["quote_cfg"]
    tn = tv = 0.0
    for i in range(10):
        if i < len(q["lines"]):
            ln = q["lines"][i]
            net = round(ln["qty"] * ln["price"] + 1e-9, 2)
            vat = round(net * ln["rate"] + 1e-9, 2)
        else:
            net = vat = 0.0
        out[f"quote_l{i}_net"], out[f"quote_l{i}_vat"], out[f"quote_l{i}_gross"] = net, vat, net + vat
        tn, tv = tn + net, tv + vat
    out.update(quote_net=tn, quote_vat=tv, quote_gross=tn + tv)
    return out


# =============================================================== Ultimate modules (independent re-implementation)
def _irr(cfs):
    """bisection on NPV; None when the sign never changes."""
    if not (any(c > 0 for c in cfs) and any(c < 0 for c in cfs)):
        return None

    def npv(r):
        return sum(c / (1 + r) ** t for t, c in enumerate(cfs))

    lo, hi = -0.99, 10.0
    flo, fhi = npv(lo), npv(hi)
    if flo * fhi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        fm = npv(mid)
        if flo * fm <= 0:
            hi = mid
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def compute_ult(ds, out, asof):
    u = ds.get("v4u")
    if not u:
        return
    ND = "n. d." if ds["currency"] == "EUR" else "n/a"
    # ---- loan
    ln = u["loan"]
    p, r, n = ln["principal"], ln["rate"], ln["months"]
    valid = isinstance(p, (int, float)) and isinstance(r, (int, float)) and isinstance(n, (int, float)) and p > 0 and 0 <= r <= 1 and 1 <= n <= 120 and n == int(n)
    out["loan_valid"] = 1.0 if valid else 0.0
    if valid:
        n = int(n)
        mr = r / 12
        pmt = p / n if r == 0 else p * mr / (1 - (1 + mr) ** (-n))
        out["loan_pmt"], out["loan_int"], out["loan_total"] = pmt, pmt * n - p, pmt * n
        bal, plan = p, []
        for _ in range(n):
            i_ = bal * mr
            pr = pmt - i_
            plan.append((i_, pr, bal - pr))
            bal -= pr
        out["loan_end"] = plan[-1][2]
    else:
        plan = []
        for k in ("loan_pmt", "loan_int", "loan_total", "loan_end"):
            out[k] = ""
    for i in (0, 11, 59, 119):
        for j, k in enumerate(("int", "prin", "close")):
            out[f"loan_p{i}_{k}"] = plan[i][j] if i < len(plan) else ""
    for i in (0, 11):
        out[f"loan_p{i}_date"] = serial(edate(ln["start"], i + 1)) if (valid and i < len(plan) and ln.get("start")) else ""
    # ---- staff cost
    pc = u["pers"]
    g = pc["gross"] * pc["months"]
    ad = g * pc["addon"]
    tot = g + ad + nz(pc["other"])
    hours = pc["hours"] * pc["weeks"]
    out.update({"pers_gross_y": g, "pers_addon_y": ad, "pers_other_y": nz(pc["other"]), "pers_total_y": tot, "pers_total_m": tot / 12, "pers_hours_y": hours,
                "pers_rate_paid": tot / hours if hours > 0 else ND,
                "pers_rate_prod": tot / (hours * pc["prod"]) if hours > 0 and pc["prod"] > 0 else ND})
    # ---- investment
    iv = u["invest"]
    o, dr = nz(iv["outlay"]), nz(iv["rate"])
    cfs = [-o] + [nz(c) for c in iv["cashflows"]] + [0.0] * (10 - len(iv["cashflows"]))
    pv = [c / (1 + dr) ** t for t, c in enumerate(cfs)]
    cum, cumpv = [], []
    a = b_ = 0.0
    for c, q in zip(cfs, pv, strict=False):
        a += c
        b_ += q
        cum.append(a)
        cumpv.append(b_)
    pb = [t - 1 + (-cum[t - 1]) / cfs[t] for t in range(1, 11) if cum[t] >= 0 and cum[t - 1] < 0]
    dpb = [t - 1 + (-cumpv[t - 1]) / pv[t] for t in range(1, 11) if cumpv[t] >= 0 and cumpv[t - 1] < 0]
    irr = _irr(cfs)
    if irr is not None and irr < -0.5:
        irr = None
    out.update({"inv_npv": sum(pv), "inv_irr": irr if irr is not None else ND,
                "inv_payback": min(pb) if pb else ND, "inv_dpayback": min(dpb) if dpb else ND,
                "inv_pi": sum(pv[1:]) / o if o > 0 else ND, "inv_sum": sum(cfs[1:])})
    # ---- stress test
    st = u["stress"]
    for i in range(6):
        sc = st["scenarios"][i] if i < len(st["scenarios"]) else None
        keys = ("min", "neg", "res", "end", "st", "m1", "m6")
        if not sc or not sc.get("name"):
            for k in keys:
                out[f"stress_{k}{i}"] = ""
            continue
        rev = st["rev"] * (1 + nz(sc.get("chg")))
        shift = math.ceil(nz(sc.get("delay")) / 30)
        bal, bals = st["cash"], []
        for m in range(1, 13):
            bal = bal + (rev if m > shift else 0.0) - (rev * st["var"] + st["fixed"] * (1 + nz(sc.get("cost"))))
            bals.append(bal)
        neg = next((m + 1 for m, v in enumerate(bals) if v < 0), None)
        mn = min(bals)
        out.update({f"stress_min{i}": mn, f"stress_neg{i}": neg if neg is not None else "–",
                    f"stress_res{i}": float(sum(1 for v in bals if v < st["reserve"])), f"stress_end{i}": bals[-1],
                    f"stress_m1{i}": bals[0], f"stress_m6{i}": bals[5],
                    f"stress_st{i}": VL.stress_status(ds["currency"] == "EUR", mn, st["reserve"])})
    # ---- subscriptions
    subs = u["subs"]
    tm = 0.0
    nact = ndue = 0
    for i, s_ in enumerate(subs):
        mi = VL.months(s_["iv"])
        st_, cn = s_.get("start"), s_.get("cancel")
        act = bool(st_ and st_ <= asof and (not cn or cn >= asof))
        mon = nz(s_["net"]) / mi if (act and mi > 0) else 0.0
        out[f"sub_mon{i}"], out[f"sub_yr{i}"] = mon, mon * 12
        out[f"sub_act{i}"] = VL.yes(ds["currency"] == "EUR") if act else VL.no(ds["currency"] == "EUR")
        tm += mon
        nact += 1 if act else 0
        nxt = None
        if st_ and mi > 0:
            if st_ >= asof:
                cand = st_
            else:
                diff = (asof.year - st_.year) * 12 + asof.month - st_.month
                k = math.ceil(diff / mi)
                cand = edate(st_, k * mi)
                if cand < asof:
                    cand = edate(st_, (k + 1) * mi)
            nxt = None if cand > (cn or D(2999, 12, 31)) else cand
        out[f"sub_next{i}"] = serial(nxt) if nxt else None
        by = nxt - dt.timedelta(days=int(nz(s_.get("notice")))) if (nxt and not cn) else None
        out[f"sub_by{i}"] = serial(by) if by else None
        if by:
            due = asof <= by <= asof + dt.timedelta(days=30)
            out[f"sub_due{i}"] = VL.yes(ds["currency"] == "EUR") if due else VL.no(ds["currency"] == "EUR")
            ndue += 1 if due else 0
        else:
            out[f"sub_due{i}"] = ""
    out["sub_month"], out["sub_year"], out["sub_active"], out["sub_due"] = tm, tm * 12, float(nact), float(ndue)
    # ---- foreign currency
    rates = {}
    for x in u["fx"]:
        if x.get("code") and x["code"] not in set(rates) and not x.get("_seen"):
            pass
    codes = [x.get("code") for x in u["fx"]]
    for idx, x in enumerate(u["fx"]):
        c = x.get("code")
        if not c or codes.index(c) != idx:
            continue
        if isinstance(x.get("rate"), (int, float)) and x["rate"] > 0:
            rates[c] = x["rate"]
    tot = 0.0
    for i, c in enumerate(u["conv"]):
        rt = rates.get(c.get("cur")) if c.get("cur") and c.get("amt") not in (None, "") else None
        out[f"fx_rate{i}"] = rt if rt is not None else ""
        if isinstance(c.get("amt"), (int, float)) and rt is not None:
            out[f"fx_base{i}"] = c["amt"] * rt
            tot += c["amt"] * rt
        else:
            out[f"fx_base{i}"] = ""
    out["fx_total"] = tot
