// Checks workbooks against the Excel file format with Microsoft's Open XML SDK. Prints one JSON line per file; exit code 1 when a file has findings.
// This is a format check. It does not open Excel, calculate formulas or look at the layout.
using System.Text.Json;
using DocumentFormat.OpenXml;
using DocumentFormat.OpenXml.Packaging;
using DocumentFormat.OpenXml.Validation;

if (args.Length == 0) { Console.Error.WriteLine("usage: excel_format file.xlsx ..."); return 2; }
var bad = false;
foreach (var path in args)
{
    var found = new List<string>();
    try
    {
        using var doc = SpreadsheetDocument.Open(path, false);
        var validator = new OpenXmlValidator(FileFormatVersions.Microsoft365) { MaxNumberOfErrors = 0 };
        found.AddRange(validator.Validate(doc).Select(e => $"{e.Id} | {e.Part?.Uri} | {e.Path?.XPath} | {e.Description}"));
    }
    catch (Exception e) when (e is OpenXmlPackageException or InvalidDataException or FileFormatException or System.Xml.XmlException)
    {
        found.Add($"cannot be opened | {e.Message}");
    }
    bad |= found.Count > 0;
    Console.WriteLine(JsonSerializer.Serialize(new { file = Path.GetFileName(path), findings = found.Count, first = found.Take(20) }));
}
return bad ? 1 : 0;
