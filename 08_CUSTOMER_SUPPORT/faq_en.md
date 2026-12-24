# Frequent questions

**1. Which file do I use, “blank” or “demo”?**

“blank” is empty and meant for your figures. “demo” contains invented examples to try things out.

**2. Do I have to allow macros?**

No, there are none. If a file asks for macros, it is not from us.

**3. Is data transmitted?**

No. Workbook and offline page open no connection.

**4. Does the workbook run in Excel for the web, Google Sheets or Numbers?**

In Excel for the web, opening and calculation were checked (version: see README_LIESMICH.md), working with it was not. Google Sheets and Numbers are not supported.

**5. How do I change categories and tax rates?**

In the lists on the sheet “Settings”, new entries below the last row.

**6. Can I use a fiscal year starting in April?**

Yes. Enter 4 as the first month in the settings.

**7. I overwrote a formula. What now?**

“Data Quality” shows the place. Copy the formula from the row above.

**8. Is this accounting software?**

No. It is a controlling tool without any assurance of compliant bookkeeping.

**9. How do I get from V5 to V6?**

With the offline page, tab “Move to V6”. The log lists everything that was transferred.

**10. What do I have to do at year-end?**

Nothing if reporting year and as-of date are empty. Create an archive copy all the same.

**11. Can I manage several businesses?**

Yes, with a separate workbook each. The licence defines how many users are allowed.

**12. Why does the English file show USD?**

That is the default display. Change the currency code in the settings; nothing is converted.

**13. Does the program connect to my bank?** (from Professional)

No. You download the statement from your bank and open it in the assistant.

**14. Which bank formats are read?** (from Professional)

CSV, CAMT.053 (XML), MT940 and OFX. Not QIF, because that format does not define date and number unambiguously. Tests used invented files, not real statements of every bank. Compare your first import with your bank statement.

**15. What happens if I import the same file twice?** (from Professional)

The transactions are recognised as already present and not posted again.

**16. Is anything posted automatically?** (from Professional)

No. You see a preview and confirm. The result is a new file.

**17. Which browsers work?** (from Professional)

Tested automatically with Chromium, Firefox and WebKit. Not tested in Safari or Edge themselves.

**18. Are reminders sent?** (from Professional)

No. There are only text drafts. You check fees and interest yourself.

**19. Does the program use artificial intelligence?** (from Professional)

No. Proposals follow fixed rules, and each states its reason.

**20. How reliable is the 12-month outlook?** (from Ultimate)

It extends your past averages with your assumptions. That is not a prediction.

**21. Does the currency calculator use current rates?** (from Ultimate)

No. You enter rate and date yourself.
