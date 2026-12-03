using System;
using System.Collections.Generic;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`access`: the container accessors of the object model (docs/suite-syntax.md): typed getters with defaults, raw
/// access, key and entry order, counts and where an object was read from, on objects of the document or of one revision.</summary>
internal sealed class AccessOperation : IOperation
{
    public string Name => "access";

    public IEnumerable<string> Capabilities => new[] { "access:revisions" };

    public void Run(Request req, Utf8JsonWriter w)
    {
        using PdfDocument doc = PdfDocument.Open(req.Input);
        w.WriteStartArray("answers");
        foreach (JsonElement q in req.Args.GetProperty("queries").EnumerateArray())
        {
            Answer(w, doc, q);
        }

        w.WriteEndArray();
    }

    private static void Answer(Utf8JsonWriter w, PdfDocument doc, JsonElement q)
    {
        PdfRevision? rev = q.TryGetProperty("revision", out JsonElement r) ? doc.Revisions[r.GetInt32()] : null;
        string call = q.GetProperty("call").GetString()!;
        if (call == "resolve")
        {
            JsonElement rf = q.GetProperty("ref");
            var reference = new PdfReference(rf[0].GetInt32(), rf[1].GetInt32());
            Canonical.Value(w, rev is not null ? rev.Resolve(reference) : doc.Resolve(reference));
            return;
        }

        PdfObject? target = Navigate(doc, rev, q.GetProperty("at"));
        if (call == "identity")
        {
            if (target is null)
            {
                throw new OperationError("other", "no object at the path");
            }

            w.WriteStartObject();
            if (target.Reference is { } rr)
            {
                w.WriteStartArray("ref");
                w.WriteNumberValue(rr.Number);
                w.WriteNumberValue(rr.Generation);
                w.WriteEndArray();
            }
            else
            {
                w.WriteNull("ref");
            }

            w.WriteNumber("container", target.ContainerObjectNumber);
            w.WriteNumber("offset", target.SourceOffset);
            w.WriteEndObject();
            return;
        }

        PdfDictionary? d = target as PdfDictionary ?? (target as PdfStream)?.Dictionary;
        PdfArray? a = target as PdfArray;
        if (d is null && a is null)
        {
            throw new OperationError("other", "the object at the path is neither a dictionary nor an array");
        }

        string? key = q.TryGetProperty("key", out JsonElement k) ? k.GetString() : null;
        int index = q.TryGetProperty("index", out JsonElement ix) ? ix.GetInt32() : 0;
        JsonElement def = q.TryGetProperty("default", out JsonElement df) ? df : default;
        switch (call)
        {
            case "get":
                Canonical.Value(w, d is not null ? d.Get(key!) : a![index]);
                break;
            case "item":
                Canonical.Value(w, d is not null ? d[key!] : a![index]);
                break;
            case "raw":
                Canonical.Value(w, d is not null ? d.GetRaw(key!) : a!.GetRaw(index));
                break;
            case "int":
                w.WriteNumberValue(d is not null ? d.GetInt(key!, def.GetInt64()) : a!.GetInt(index, def.GetInt64()));
                break;
            case "real":
                Real(w, d is not null ? d.GetDouble(key!, def.GetDouble()) : a!.GetDouble(index, def.GetDouble()));
                break;
            case "bool":
                w.WriteBooleanValue(Need(d).GetBool(key!, def.GetBoolean()));
                break;
            case "name":
                {
                    string? n = d is not null ? d.GetName(key!) : a!.GetName(index);
                    if (n is null)
                    {
                        w.WriteNullValue();
                    }
                    else
                    {
                        w.WriteStartObject();
                        w.WriteString("name", Canonical.NameText(n));
                        w.WriteEndObject();
                    }

                    break;
                }

            case "string":
                Canonical.Value(w, Need(d).GetString(key!));
                break;
            case "array":
                Canonical.Value(w, Need(d).GetArray(key!));
                break;
            case "dict":
                Canonical.Value(w, Need(d).GetDictionary(key!));
                break;
            case "stream":
                Canonical.Value(w, Need(d).GetStream(key!));
                break;
            case "has":
                w.WriteBooleanValue(Need(d).ContainsKey(key!));
                break;
            case "keys":
                w.WriteStartArray();
                foreach (string name in Need(d).Keys)
                {
                    w.WriteStringValue(Canonical.NameText(name));
                }

                w.WriteEndArray();
                break;
            case "entries":
                w.WriteStartArray();
                foreach (var kv in Need(d).Entries)
                {
                    w.WriteStartArray();
                    w.WriteStringValue(Canonical.NameText(kv.Key));
                    Canonical.Value(w, kv.Value);
                    w.WriteEndArray();
                }

                w.WriteEndArray();
                break;
            case "count":
                w.WriteNumberValue(d is not null ? d.Count : a!.Count);
                break;
            case "items":
                w.WriteStartArray();
                foreach (PdfObject? item in a is not null ? a.Items : throw new OperationError("other", "items needs an array"))
                {
                    Canonical.Value(w, item);
                }

                w.WriteEndArray();
                break;
            default:
                throw new UnsupportedCase("access call " + call);
        }
    }

    private static PdfDictionary Need(PdfDictionary? d) => d ?? throw new UnsupportedCase("the call needs a dictionary");

    private static void Real(Utf8JsonWriter w, double v)
    {
        w.WriteStartObject();
        w.WriteNumber("real", v);
        w.WriteEndObject();
    }

    /// <summary>The object an `at` path names: an object number, "trailer" or "catalog", then dictionary keys and array indexes.</summary>
    private static PdfObject? Navigate(PdfDocument doc, PdfRevision? rev, JsonElement at)
    {
        PdfObject? o;
        JsonElement head = at[0];
        if (head.ValueKind == JsonValueKind.Number)
        {
            o = rev is not null ? rev.GetObject(head.GetInt32()) : doc.GetObject(head.GetInt32());
        }
        else if (head.GetString() == "trailer")
        {
            o = rev is not null ? rev.Trailer : doc.Trailer;
        }
        else if (head.GetString() == "catalog")
        {
            o = rev is not null ? rev.Catalog : doc.Catalog;
        }
        else
        {
            throw new UnsupportedCase("access start " + head);
        }

        for (int i = 1; i < at.GetArrayLength(); i++)
        {
            JsonElement step = at[i];
            PdfDictionary? d = o as PdfDictionary ?? (o as PdfStream)?.Dictionary;
            if (step.ValueKind == JsonValueKind.Object)
            {
                // {"dictionary": key}: the entry as GetDictionary reads it, which is a stream's dictionary for a stream.
                o = d?.GetDictionary(step.GetProperty("dictionary").GetString()!);
            }
            else if (step.ValueKind == JsonValueKind.Number)
            {
                o = (o as PdfArray)?[step.GetInt32()];
            }
            else
            {
                o = d?.Get(step.GetString()!);
            }
        }

        return o;
    }
}
