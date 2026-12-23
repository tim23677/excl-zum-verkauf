"""Random bank files for the differential test (synthetic data only). Deterministic for a given seed."""
# ruff: noqa: E701, E702, E741 - compact generator tables
import random


class Cases:
    """Produces (bytes, options) pairs: CSV in many dialects, MT940, OFX and CAMT, including broken input."""

    def __init__(self, seed):
        self.R = random.Random(seed)  # noqa: S311 - test data, no security use
        self.make = self._build()

    def _build(self):
        R = self.R
        c = R.choice
        def date(): return c([f"{R.randint(0,32):02d}.{R.randint(0,13):02d}.2026",f"{R.randint(1,28):02d}.01.2026","01.01.2026","2026-02-03","01/02/2026","13/02/26","","x","20260301","2026-03-01T10:00:00","1.2.26","29.02.2025"]) if R.random()<.8 else c(["26-12-01","26-12-31","31/12/25","12/31/2026","01-02-26","31.12.2026 - 02.01.2027","01/02/2026 9:15","99/99/2026","40-01-31"])
        def amt():
            b=c(["100","100,00","1.234,56","1,234.56","5","0","0,00",",5","7.5","1 234,50","10,00 5","1'234.50","1.234","abc","","1000000000000","1000000000001","999999999999,99","12,345","50,00","50,00","50,00"])
            pre=c([""]*8+["-","+","(","€","$ ","-€","USD ","− ","EUR","Fr. ","S","kr "]);suf=c([""]*8+["-"," €"," EUR"," USD","USD",")"," S","H"," S EUR","EUR H"," $"," kr"," zł","EURO"," XYZ"," usd","EUR USD"," ¥ JPY"])
            return pre+b+suf
        def txt(): return c(["Kunde A","Miete","Storno","=1+1"," =2","+49","Kunde A","Kunde A","","Straße  x","a\"b","\"A;B\"","\"Z\n2\"","\"Z\n01.02.2026;5;x\"","\"offen","Rücklastschrift","\"\"","· x","\tT","A|B","A","B|C","C","Kundenname lang GmbH","Kundenname","KUNDENNAME LANG","K\x02unde","R\x1f"])
        def idv(): return c(["","","T1","T2","t1","NOTPROVIDED","NONREF"])
        HEAD=[("Datum","date"),("Betrag","amt"),("Betrag in USD","amt"),("Betrag (EUR)","amt"),("Soll","amt"),("Haben","amt"),("Soll/Haben","sh"),("Name","txt"),("Verwendungszweck","txt"),("Währung","cur"),("Transaktions-ID","id"),("End-to-End-Referenz","id"),("Bankreferenz","id"),("Auftragskonto","acc"),("Wertstellung","date"),("IBAN","acc"),("Zahlungspflichtiger","txt"),("","sh")]
        gen={"date":date,"amt":amt,"txt":txt,"id":idv,"sh":lambda:c(["S","H","s","H","C","D","","x"]),"cur":lambda:c(["","EUR","EUR","usd","$","kr","Euro","XX","€","CHF"]),"acc":lambda:c(["","DE1","de1","DE2"])}
        RULES=[{"kw":"kunde","scope":"in","cat":"U","rate":.19},{"kw":" ","cat":"x","rate":0},{"kw":"miete","scope":"out","cat":"M","rate":R.choice([0,1.9,-1])},{"kw":"a","scope":"both","cat":"","rate":.07},{"kw":"o","cat":"O"}]
        def csvfile():
            k=[HEAD[0]]+R.sample(HEAD[1:],R.randint(1,9));R.shuffle(k)
            if R.random()<.7 and not any(h=="Betrag" for h,_ in k): k.append(HEAD[1])
            d=c(";;;;,\t|")
            L=[]
            if R.random()<.2:L.append("Konto Export")
            if R.random()<.95:L.append(d.join(h for h,_ in k))
            prev=None
            for _ in range(R.randint(0,14)):
                if prev and R.random()<.25: L.append(prev);continue
                if R.random()<.05: L.append(c(["",d*3,"Summe"]));continue
                cells=[gen[t]() for _,t in k]
                if R.random()<.05: cells.append(c(["","extra"]))
                if R.random()<.05: cells.pop()
                prev=d.join(cells);L.append(prev)
            s=c(["\n","\r\n","\n","\r"]).join(L)+c(["","\n","\r\n"])
            return s.encode(c(["utf-8","utf-8-sig","utf-16","cp1252"]),"replace")
        def opts():
            o={"rules":RULES}
            if R.random()<.3:o["symbolMap"]={"$":c(["USD","CAD"]),"kr":"SEK"}
            if R.random()<.3:o["rates"]={"USD":c(["0.92","0","1.5","x","0.00000001","999999999"]),"CHF":"1.05"}
            if R.random()<.15:o["invert"]=True
            if R.random()<.15:o["maxRows"]=R.randint(0,5)
            if R.random()<.15:o["maxSum"]=c([0,10000,250000,99999999999999])
            if R.random()<.1:o["baseCurrency"]="USD"
            if R.random()<.1:o["dateOrder"]=c(["DMY","MDY","YMD"])
            if R.random()<.1:o["decimal"]=c([",","."])
            if R.random()<.2:o["account"]="DE1"
            if R.random()<.1:o["maxRate"]=c([0.05,2,.5])
            return o
        def mt():
            L=[":20:X",":25:"+c(["12345/678","DE1"]),":28C:1",":60F:C260101EUR1000,00"]
            for _ in range(R.randint(0,5)):
                L.append(":61:"+c(["260102","2612310102","260230","2601310201"])+c(["C","D","RC","RD","CR","DR"])+c(["100,","5,5","50,00","0,00","1.5"])+c(["NTRF","NMSC",""])+c(["NONREF","RE1",""])+c(["//REF1","","//REF2"]))
                if R.random()<.8:L+= [":86:"+c(["166?00GUTSCHRIFT?20EREF+E1?21SVWZ+Rechnung 1?22 Teil?31DE99?32Kunde A?33 GmbH","Freitext Kunde","177?20Miete?32Vermieter","166?20SVWZ+A?60B?32=X","/TRTP/SEPA/IBAN/DE9/BIC/X/NAME/Kunde A/REMI/USTD//Re 1/2 /NAME/ x/EREF/E1","/EREF/E1//CNTP/NL1/B/K/L BV/Ede//REMI/STRD/ISO/RF18/","/CNTP/NL1/B/Lief//REMI/=x/","/TRTP/KOSTEN","/EREF//NAME/A/REMI/"])]+([c(["weiter?21x"," Zeile 2"])] if R.random()<.3 else [])
            if R.random()<.2:L+=[":62M:C260115EUR1000,00","-",":20:X",":25:DE1",":28C:1/2",":60M:"+c(["C","D"])+"260115EUR1000,00",":61:2601160116C5,5NTRFNONREF"]
            L+=[":62F:"+c(["C","D"])+"260131EUR"+c(["1000,00","1100,","1005,50"]),"-"]
            return "\r\n".join(L).encode()
        def ofx():
            if R.random()<.5: return ofx2()
            t="OFXHEADER:100\n\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>"+c(["EUR","USD"])+"\n<BANKACCTFROM><ACCTID>1</BANKACCTFROM><BANKTRANLIST>"
            for _ in range(R.randint(0,5)):
                x=c(["<TRNAMT>-5.00","<TRNAMT>10,5","<TRNAMT>x","<TRNAMT>100"])
                t+=f"<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>{c(['20260102120000[+1:CET]','20260230','2026'])}{x}<FITID>{c(['A','B',''])}<NAME>{c(['Kunde A','A &amp; B','=x'])}<MEMO>m</STMTTRN>\n" if R.random()<.7 else f"<STMTTRN>\n<DTPOSTED>20260102\n{x}\n<FITID>Q\n{c(['','<CURRENCY><CURRATE>1.1<CURSYM>USD</CURRENCY>','<ORIGCURRENCY><CURRATE>1.1<CURSYM>USD</ORIGCURRENCY>'])}<NAME>N\n</STMTTRN>\n"
            return (t+"</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>").encode()
        def ofx2():
            xml=R.random()<.4
            def end(n,v,must=False):
                return f"<{n}>{v}</{n}>" if xml or must or R.random()<.4 else f"<{n}>{v}"+c(["","\n"])
            def tx():
                f=[end("TRNTYPE","DEBIT"),end("DTPOSTED",c(["20260102","20260102120000[+1:CET]","20260230",""])),end("TRNAMT",c(["-5.00","10,5","1,234.56","+7","x",""])),end("FITID",c(["A","B","C",""]))]
                f+=R.sample([end("NAME",c(["Kunde A","A &amp; B","M & S",""])),"<PAYEE>"+end("NAME","Payee")+"</PAYEE>",end("MEMO",c(["m","&#228;","<![CDATA[a]]>" if xml else "a",""])),end("DTUSER","20260103"),"<BANKACCTTO>"+end("BANKID","9")+end("ACCTID","DE9")+"</BANKACCTTO>","<CURRENCY>"+end("CURRATE","1.1")+end("CURSYM","USD")+"</CURRENCY>"],R.randint(0,4))
                if R.random()<.3:R.shuffle(f)
                if R.random()<.03:f.append(end("TRNAMT","9"))
                return "<STMTTRN>"+"".join(f)+"</STMTTRN>"
            t=("<?xml version=\"1.0\"?>\n<?OFX OFXHEADER=\"200\"?>\n" if xml else c(["OFXHEADER:100\nDATA:OFXSGML\n\n",""]))+"<OFX><SIGNONMSGSRSV1><SONRS><STATUS>"+end("CODE","0")+"</STATUS></SONRS></SIGNONMSGSRSV1>"
            for kind in R.sample([("BANKMSGSRSV1","STMTTRNRS","STMTRS","BANKACCTFROM"),("CREDITCARDMSGSRSV1","CCSTMTTRNRS","CCSTMTRS","CCACCTFROM")],R.randint(0,2) if R.random()<.3 else 1):
                a,b,s,k=kind
                t+=f"<{a}><{b}>"+end("TRNUID","1")+f"<{s}>"+end("CURDEF",c(["EUR","EUR","USD"]))+f"<{k}>"+end("ACCTID",c(["K1","K2",""]))+f"</{k}><BANKTRANLIST>"+end("DTSTART","20260101")+"".join(tx() for _ in range(R.randint(0,4)))+"</BANKTRANLIST>"
                if R.random()<.2:t+="<BANKTRANLISTP><STMTTRNP>"+end("TRNAMT","1")+"</STMTTRNP></BANKTRANLISTP>"
                if R.random()<.6:t+="<LEDGERBAL>"+end("BALAMT",c(["100.00","-5","x",""]))+end("DTASOF","20260131")+"</LEDGERBAL>"
                t+=f"</{s}></{b}></{a}>"
            return (t+"</OFX>"+c(["","\n"])).encode()
        def camt():
            def tx(a,d):return f"<TxDtls><Refs><AcctSvcrRef>{c(['','R1'])}</AcctSvcrRef><EndToEndId>{c(['NOTPROVIDED','E1'])}</EndToEndId></Refs>"+(f"<Amt Ccy=\"EUR\">{a}</Amt>" if a else "")+f"<RltdPties><Dbtr>{c(['<Nm>Kunde A</Nm>','<Pty><Nm>K &amp; B</Nm></Pty>'])}</Dbtr><DbtrAcct><Id><IBAN>DE9</IBAN></Id></DbtrAcct><Cdtr><Nm>Lief</Nm></Cdtr></RltdPties><RmtInf><Ustrd>Re 1</Ustrd><Ustrd>x</Ustrd>{c(['','<Strd><CdtrRefInf><Ref>RF18</Ref></CdtrRefInf></Strd>','<Strd><RfrdDocInf><Nb>x</Nb></RfrdDocInf><RfrdDocInf><Nb>RE 7</Nb></RfrdDocInf></Strd>'])}</RmtInf></TxDtls>"
            t="<?xml version=\"1.0\"?><Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:camt.053.001.08\"><BkToCstmrStmt><Stmt><Acct><Id><IBAN>DE1</IBAN></Id></Acct><Bal><Tp><CdOrPrtry><Cd>OPBD</Cd></CdOrPrtry></Tp><Amt Ccy=\"EUR\">10.00</Amt><CdtDbtInd>CRDT</CdtDbtInd></Bal><Bal><Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp><Amt Ccy=\"EUR\">110.00</Amt><CdtDbtInd>CRDT</CdtDbtInd></Bal>"
            for _ in range(R.randint(0,5)):
                a=c(["100.00","5","0.5","100.00","x"]);d=c(["CRDT","DBIT"]);n=R.randint(0,3)
                parts=[tx(c([None,"50.00"]),d) for _ in range(n)]
                t+=f"<Ntry><Amt Ccy=\"{c(['EUR','EUR','USD'])}\">{a}</Amt><CdtDbtInd>{d}</CdtDbtInd>{c(['','<RvslInd>true</RvslInd>','<RvslInd>false</RvslInd>'])}<Sts>{c(['BOOK','<Cd>BOOK</Cd>','PDNG'])}</Sts><BookgDt>{c(['<Dt>2026-01-02</Dt>','<DtTm>2026-01-03T10:00:00</DtTm>','<Dt>2026-02-30</Dt>'])}</BookgDt><ValDt><Dt>2026-01-02</Dt></ValDt><AcctSvcrRef>{c(['','S1'])}</AcctSvcrRef>{'<NtryDtls>'+''.join(parts)+'</NtryDtls>' if n else ''}<AddtlNtryInf>{c(['Info','Storno'])}</AddtlNtryInf></Ntry>"
            return (t+"</Stmt></BkToCstmrStmt></Document>").encode()
        return {"csv": csvfile, "mt940": mt, "ofx": ofx, "camt": camt, "options": opts}

    def next(self):
        kind = self.R.choice(["csv"] * 5 + ["mt940", "ofx", "camt"])
        return kind, self.damage(self.make[kind]()), self.make["options"]()

    def damage(self, data):
        """One file in eight is cut off, has a wrong byte or lacks a piece in the middle."""
        R = self.R
        if len(data) < 4 or R.random() > 0.125:
            return data
        i = R.randrange(1, len(data))
        return R.choice([data[:i], data[:i] + R.choice([b"\0", b"\xff", b"\x02", b"\xc3\xbc", b"<", b"&", b"\xe2\x82\xac"]) + data[i:], data[:i] + data[i + R.randint(1, 40):]])
