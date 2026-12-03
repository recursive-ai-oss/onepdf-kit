using System.Collections.Generic;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`resolve`: <c>Resolve</c> of references, dictionary lookups with <c>Get</c>, and <c>GetObject</c>, each as a canonical value or null.</summary>
internal sealed class ResolveOperation : IOperation
{
    public string Name => "resolve";

    public IEnumerable<string> Capabilities => System.Array.Empty<string>();

    public void Run(Request req, Utf8JsonWriter w)
    {
        using PdfDocument doc = PdfDocument.Open(req.Input);
        JsonElement args = req.Args;
        if (args.TryGetProperty("resolve", out JsonElement refs))
        {
            w.WriteStartArray("resolved");
            foreach (JsonElement r in refs.EnumerateArray())
            {
                Canonical.Value(w, doc.Resolve(new PdfReference(r[0].GetInt32(), r[1].GetInt32())));
            }

            w.WriteEndArray();
        }

        if (args.TryGetProperty("get", out JsonElement gets))
        {
            w.WriteStartArray("got");
            foreach (JsonElement g in gets.EnumerateArray())
            {
                PdfDictionary? d = doc.GetObject(g[0].GetInt32()) as PdfDictionary ?? (doc.GetObject(g[0].GetInt32()) as PdfStream)?.Dictionary;
                Canonical.Value(w, d?.Get(g[1].GetString()!));
            }

            w.WriteEndArray();
        }

        if (args.TryGetProperty("objects", out JsonElement objs))
        {
            w.WriteStartArray("objects");
            foreach (JsonElement n in objs.EnumerateArray())
            {
                Canonical.Value(w, doc.GetObject(n.GetInt32()));
            }

            w.WriteEndArray();
        }
    }
}
