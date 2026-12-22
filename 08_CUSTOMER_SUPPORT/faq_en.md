# FAQ

**1. Which Excel versions are supported?**

The files are .xlsx and intended for current desktop versions of Microsoft Excel. Test in Excel: [enter status before publication].

**2. Does it work in Google Sheets, Excel Online or Numbers?**

This was not tested and is not supported.

**3. Do I need to enable macros?**

No. The files contain no macros.

**4. Do I need an internet connection?**

No. There are no network connections and no external links.

**5. Is data sent to any server?**

No. All data stays in your file.

**6. Which file should I open: blank or demo?**

“blank” is empty for your data. “demo” contains invented sample data. Files with “industry” are industry demos.

**7. How do I enter company name and currency?**

Sheet “Settings”, yellow cells. The currency code does not convert amounts.

**8. Does the file convert currencies?**

No. The Ultimate edition has a foreign-currency calculator; you enter rates yourself and nothing is posted.

**9. How do I add categories?**

On the “Settings” sheet, type below the last row of the list. The drop-downs pick it up.

**10. How do I change tax rates?**

Tax rates are a list on the Settings sheet and your own inputs. They are not tax advice.

**11. How do I add rows?**

Type directly below the last table row. Excel normally extends tables automatically; not tested in Excel.

**12. I overwrote a formula column. What now?**

The “Check” column reports issues. Copy the formula from the row above into the cell.

**13. A sheet is protected. How do I unprotect it?**

Review → Unprotect Sheet. The protection is meant to prevent accidental overwriting. Changing formulas is at your own risk.

**14. The dashboard shows no values.**

Check whether you are using the blank version (nothing recorded yet), and the reporting year and as-of date on the Settings sheet.

**15. What is the as-of date?**

The date up to which open items, liquidity and “actual to as-of date” values are calculated. See the note on the Settings sheet.

**16. What is the difference between “Full year” and “Actual to as-of date”?**

“Full year” contains all entries of the reporting year, “Actual to as-of date” only entries up to the as-of date.

**17. How does the bank import work?**

Open the Import Assistant (HTML file), choose the CSV, check it and paste into the sheet Bank Data. For small files the quick import on the Bank Import sheet also works. Nothing is posted automatically.

**18. Which date formats can the bank import read?**

The Import Assistant detects DD.MM.YYYY, YYYY-MM-DD, YYYYMMDD and MM/DD/YYYY. If day and month cannot be told apart, you choose.

**19. Which decimal separator is supported?**

Comma or period. The assistant detects it; for the quick import you set it on the Bank Import sheet.

**20. Why does a row say “Error”?**

Date or amount is unreadable or out of range. Check format and separator; do not take over error rows.

**21. What are “possible duplicates”?**

Rows with the same date, amount and text (or the same transaction ID). They are transferred only after you approve them.

**22. What happens with content starting with = + - @?**

Input columns are formatted as text and such content is flagged in the status. Paste data as values.

**23. How many rows can I import?**

With the Import Assistant up to 500,000 rows were checked in LibreOffice; up to 100,000 per workbook are recommended. The quick import on the Bank Import sheet is meant for about 1,000 rows. Excel: not tested.

**24. Does the file connect to my bank?**

No. There is no bank connection.

**25. How do I create category rules?**

Sheet “Category Rules”: enter keyword, scope and category. The topmost matching rule wins. The characters ? * ~ are not allowed in the keyword.

**26. Does the file send reminders?**

No. The dunning overview contains text drafts. You check and send them yourself.

**27. Does the file calculate dunning fees and interest?**

No. You check and enter fees and interest yourself.

**28. Can I send invoices with the template?**

The template is a print draft. Nothing is posted or sent. You check and add mandatory details (address, tax ID, service date …) yourself.

**29. Is this accounting software? Is it compliant with bookkeeping regulations?**

No, it is a controlling tool. We give no assurance of regulatory compliance.

**30. Does it replace my tax advisor?**

No. There is no tax or legal advice.

**31. Is the tax reserve binding?**

No. It is a planning aid based on a rate you choose, not a tax calculation.

**32. How reliable is the liquidity outlook?**

It is based on past averages and your factors. These are assumptions, not a prediction.

**33. How do I back up my data?**

Save a copy with the date in the file name before larger imports and at year-end; keep it in a second place.

**34. How do I move to the new year?**

Create an archive copy, then adjust reporting year and as-of date on the Settings sheet or start fresh with the blank version. See the manual, section Year-end.

**35. How do I move from Basic to Professional?**

Copy the input columns by column name and paste as values; do not overwrite formula columns. See the manual, section Upgrade.

**36. Can I manage several businesses?**

Use a separate copy of the blank version per business. Licence questions are covered by the licence terms.

**37. May I change layout and colours?**

Yes, after unprotecting the sheet. Keep formulas and column structure unchanged, otherwise results may become wrong.

**38. Why does the English file show USD?**

The English workbook uses USD as its display format. No conversion takes place.

**39. Calculation is slow.**

Load large imports in stages; if needed set calculation to manual and recalculate with F9.

**40. Numbers appear as text.**

Paste as values and check the decimal separator.

**41. I see #NAME? or #VALUE!.**

Open the file in a supported application and turn on automatic calculation. If it persists send file name, application and version to support.

**42. What are the industry demos?**

Five files with invented data for freelancers, e-commerce, agencies, service businesses and trading companies. They show typical use.

**43. Do I get updates?**

[Update policy to be defined and entered by the seller]

**44. Can I return the product?**

[Seller to enter withdrawal/refund policy after legal review]

**45. Where do I get help?**

Manual, quick start and the Data Quality sheet first; then support: [contact from seller].
