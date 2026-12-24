# Troubleshooting

| Problem | Solution | from edition |
|---|---|---|
| Dashboard shows no or other values | Check reporting year, first month and as-of date in the settings. Leaving reporting year and as-of date empty is simplest. Do the entries fall into this period? | Lite |
| #NAME? or #VALUE! | Open the file in Excel or LibreOffice, enable editing, recalculate with Ctrl+Alt+F9. | Lite |
| Numbers are left-aligned and not counted | They are text. Clear the cell and type the number with your system's decimal character. | Lite |
| New row does not calculate | Continue directly below the last row so that the table extends, or copy the row above. | Lite |
| Tax rate is reported | The rate is outside the limit in the settings or was entered as 19 instead of 19%. | Lite |
| Difference in the bank analysis | A transaction was changed or deleted by hand. Filter “Bank Data” by the import number and compare it with the entry. | Professional |
| Assistant: “formulas were rewritten” | The workbook was saved with another program. Save it once in Excel or use the export for pasting. | Professional |
| All rows of a CSV are errors | Choose “Change format” and set delimiter, date, decimal character and columns. | Professional |
| “File is incomplete” or “damaged” | Download the statement again and do not open and save it in a text editor or in Excel. If the message stays, choose CAMT.053 or CSV. | Professional |
| Assistant asks for the date format | No day above 12 occurs in the file, or the entries contradict each other. Compare one transaction with your online banking and choose the matching order. | Professional |
| All expenses appear as money in | Some credit cards list expenses without a minus. Switch on “lists expenses as positive amounts” in the format window. | Professional |
