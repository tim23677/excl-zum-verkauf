"""Longest gap between animation frames while the assistant processes a file (headless Chromium)."""
import json, statistics, sys, tempfile, pathlib
sys.path[:0] = [str(__import__('pathlib').Path(__file__).resolve().parents[1] / '12_SOURCE_CODE' / 'src' / 'engine')]
from playwright.sync_api import sync_playwright
import build_assistant
d = pathlib.Path(tempfile.mkdtemp()); de, en = build_assistant.build(str(d))
out = open(sys.argv[1], 'w')
with sync_playwright() as p:
    br = p.chromium.launch()
    for n in (10_000, 100_000, 500_000):
        rows = ["Buchungstag;Betrag;Buchungstext;Verwendungszweck"] + [f"{1+i%28:02d}.03.2026;{'-' if i%3 else ''}{i%900+1},{i%100:02d};Kunde {i%500};RE-{i}" for i in range(n)]
        f = d / f"{n}.csv"; f.write_text("\n".join(rows), encoding="utf-8")
        for rep in range(3):
            pg = br.new_page(); pg.goto(pathlib.Path(de).as_uri())
            pg.set_input_files('#file', str(f)); pg.wait_for_selector('#run:not([disabled])')
            pg.evaluate("""() => { window.__gap=0; let last=performance.now(); const tick=()=>{const t=performance.now(); window.__gap=Math.max(window.__gap,t-last); last=t; if(!window.__stop) requestAnimationFrame(tick);}; requestAnimationFrame(tick); window.__t0=performance.now(); }""")
            pg.click('#run'); pg.wait_for_selector('#out:not(.hide)', timeout=600_000)
            pg.wait_for_timeout(200)
            r = pg.evaluate("() => { window.__stop=1; return {gap_ms: Math.round(window.__gap), total_ms: Math.round(performance.now()-window.__t0)}; }")
            r.update(n=n, rep=rep); print(json.dumps(r), flush=True); out.write(json.dumps(r) + "\n"); pg.close()
    br.close()
