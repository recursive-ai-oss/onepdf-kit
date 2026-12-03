using System.Collections.Generic;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`try_open`: the non-throwing open.</summary>
internal sealed class TryOpenOperation : IOperation
{
    public string Name => "try_open";

    public IEnumerable<string> Capabilities => new[] { "try_open:path", "try_open:bytes", "try_open:stream", "try_open:nonseekable", "try_open:limits" };

    public void Run(Request req, Utf8JsonWriter w)
    {
        bool ok = OpenSupport.TryOpen(req, out PdfDocument? doc, out PdfException? error, out System.IDisposable cleanup);
        using (cleanup)
        using (doc)
        {
            w.WriteBoolean("opened", ok);
            if (!ok && error is not null)
            {
                w.WriteStartObject("error");
                w.WriteString("category", OpenSupport.Category(error));
                w.WriteString("message", error.Message.Length > 300 ? error.Message[..300] : error.Message);
                w.WriteNumber("object_number", error.ObjectNumber);
                w.WriteNumber("offset", error.Offset);
                w.WriteEndObject();
            }
        }
    }
}
