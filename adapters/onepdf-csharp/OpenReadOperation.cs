using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`open_read`: the bytes of <c>OpenRead</c> after the edit the case asks for.</summary>
internal sealed class OpenReadOperation : IOperation
{
    public string Name => "open_read";

    public IEnumerable<string> Capabilities => new[] { "open_read:edit" };

    public void Run(Request req, Utf8JsonWriter w)
    {
        string edit = req.Args.TryGetProperty("edit", out JsonElement e) ? e.GetString() ?? "none" : "none";
        var options = new PdfOpenOptions { AllowEditing = edit != "none" };
        using PdfDocument doc = PdfDocument.Open(req.Input, options);
        switch (edit)
        {
            case "none":
                break;
            case "set_info":
                doc.SetInfo("Title", "Changed after opening");
                break;
            case "remove_object":
                doc.RemoveObject(req.Args.GetProperty("object").GetInt32());
                break;
            case "set_object":
                doc.SetObject(req.Args.GetProperty("object").GetInt32(), new PdfInteger(42));
                break;
            default:
                throw new UnsupportedCase("edit " + edit);
        }

        using Stream s = doc.OpenRead();
        using var ms = new MemoryStream();
        s.CopyTo(ms);
        OpenSupport.Digest(w, ms.ToArray());
    }
}
