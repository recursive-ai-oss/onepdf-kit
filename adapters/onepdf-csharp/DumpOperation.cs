using System;
using System.Collections.Generic;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`dump`: open the file and report its objects in the canonical form (docs/suite-syntax.md).</summary>
internal sealed class DumpOperation : IOperation
{
    public string Name => "dump";

    public IEnumerable<string> Capabilities => new[] { "dump:revisions" };

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        bool strict = false;
        string? password = null;
        if (args.TryGetProperty("open", out JsonElement open))
        {
            if (open.TryGetProperty("strict", out JsonElement st))
            {
                strict = st.GetBoolean();
            }

            if (open.TryGetProperty("password", out JsonElement pw))
            {
                password = pw.GetString();
            }
        }

        var options = new PdfOpenOptions { Strict = strict, Password = password };

        Canonical.DataFor.Clear();
        if (args.TryGetProperty("data_for", out JsonElement dataFor))
        {
            foreach (JsonElement n in dataFor.EnumerateArray())
            {
                Canonical.DataFor.Add(n.GetInt32());
            }
        }

        JsonElement probe = args.GetProperty("probe");
        int first = probe[0].GetInt32(), last = probe[1].GetInt32();
        bool revisions = args.TryGetProperty("revisions", out JsonElement rv) && rv.GetBoolean();

        using PdfDocument doc = PdfDocument.Open(req.Input, options);
        if (doc.Version is { } v)
        {
            w.WriteString("version", v);
        }
        else
        {
            w.WriteNull("version");
        }

        w.WriteBoolean("encrypted", doc.IsEncrypted);
        w.WritePropertyName("trailer");
        Canonical.DictBody(w, doc.Trailer);
        w.WriteStartArray("objects");
        for (int n = first; n <= last; n++)
        {
            Entry(w, n, doc.GetObject(n));
        }

        w.WriteEndArray();
        if (revisions)
        {
            w.WriteStartArray("revisions");
            foreach (PdfRevision r in doc.Revisions)
            {
                w.WriteStartObject();
                w.WriteNumber("index", r.Index);
                w.WriteNumber("xref_offset", r.XrefOffset);
                w.WriteBoolean("xref_stream", r.IsXrefStream);
                w.WriteNumber("end_offset", r.EndOffset);
                w.WriteNumber("page_count", r.PageCount);
                w.WritePropertyName("trailer");
                Canonical.DictBody(w, r.Trailer);
                w.WriteStartArray("objects");
                for (int n = first; n <= last; n++)
                {
                    Entry(w, n, r.GetObject(n));
                }

                w.WriteEndArray();
                w.WriteEndObject();
            }

            w.WriteEndArray();
        }
    }

    private static void Entry(Utf8JsonWriter w, int n, PdfObject? o)
    {
        if (o is null or PdfNull)
        {
            return;
        }

        w.WriteStartObject();
        w.WriteNumber("number", n);
        w.WriteNumber("generation", o.Reference?.Generation ?? 0);
        w.WriteNumber("container", o.ContainerObjectNumber);
        w.WriteNumber("offset", o.SourceOffset);
        w.WritePropertyName("value");
        Canonical.Value(w, o);
        w.WriteEndObject();
    }
}
