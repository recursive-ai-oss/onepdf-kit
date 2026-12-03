using System.Collections.Generic;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`open_summary`: version, object count, page count, revisions, catalog and trailer of an opened document.</summary>
internal sealed class OpenSummaryOperation : IOperation
{
    public string Name => "open_summary";

    public IEnumerable<string> Capabilities => new[] { "open_summary:path", "open_summary:bytes", "open_summary:stream", "open_summary:nonseekable" };

    public void Run(Request req, Utf8JsonWriter w)
    {
        (PdfDocument doc, System.IDisposable cleanup) = OpenSupport.Open(req);
        using (cleanup)
        using (doc)
        {
            if (doc.Version is { } v)
            {
                w.WriteString("version", v);
            }
            else
            {
                w.WriteNull("version");
            }

            w.WriteNumber("object_count", doc.ObjectCount);
            w.WriteNumber("page_count", doc.PageCount);
            w.WriteNumber("revisions", doc.Revisions.Count);
            w.WritePropertyName("catalog");
            Canonical.DictBody(w, doc.Catalog);
            w.WritePropertyName("trailer");
            Canonical.DictBody(w, doc.Trailer);
        }
    }
}
