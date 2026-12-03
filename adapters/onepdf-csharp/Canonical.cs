using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>Writes COS objects in the kit's canonical form (docs/canonical-json.md).</summary>
internal static class Canonical
{
    private const int InlineDataLimit = 4096;
    private const int InlineDataForLimit = 1 << 20;

    /// <summary>Object numbers whose decoded bytes are sent whole (the request's <c>data_for</c>), up to 1 MiB.</summary>
    public static HashSet<int> DataFor { get; } = new();



    public static string Hex(ReadOnlySpan<byte> b) => Convert.ToHexStringLower(b);

    /// <summary>A name's text: bytes outside 0x21-0x7E, delimiters and '#' as #XX (upper-case hex).</summary>
    public static string NameText(string name)
    {
        var sb = new StringBuilder();
        foreach (byte b in Encoding.UTF8.GetBytes(name))
        {
            if (b < 0x21 || b > 0x7E || "()<>[]{}/%#".Contains((char)b, StringComparison.Ordinal))
            {
                sb.Append('#').Append(b.ToString("X2", System.Globalization.CultureInfo.InvariantCulture));
            }
            else
            {
                sb.Append((char)b);
            }
        }

        return sb.ToString();
    }

    public static void Value(Utf8JsonWriter w, PdfObject? o)
    {
        switch (o)
        {
            case null:
            case PdfNull:
                w.WriteNullValue();
                break;
            case PdfBoolean b:
                w.WriteBooleanValue(b.Value);
                break;
            case PdfInteger i:
                w.WriteNumberValue(i.Value);
                break;
            case PdfReal r:
                w.WriteStartObject();
                w.WriteNumber("real", double.IsFinite(r.Value) ? r.Value : 0);
                w.WriteEndObject();
                break;
            case PdfString s:
                w.WriteStartObject();
                w.WriteString("string", Hex(s.Bytes.Span));
                w.WriteEndObject();
                break;
            case PdfName n:
                w.WriteStartObject();
                w.WriteString("name", NameText(n.Value));
                w.WriteEndObject();
                break;
            case PdfReference rf:
                w.WriteStartObject();
                w.WriteStartArray("ref");
                w.WriteNumberValue(rf.Number);
                w.WriteNumberValue(rf.Generation);
                w.WriteEndArray();
                w.WriteEndObject();
                break;
            case PdfArray a:
                w.WriteStartArray();
                for (int k = 0; k < a.Count; k++)
                {
                    Value(w, a.GetRaw(k));
                }

                w.WriteEndArray();
                break;
            case PdfStream st:
                w.WriteStartObject();
                w.WriteStartObject("stream");
                w.WritePropertyName("dict");
                DictBody(w, st.Dictionary);
                StreamParts(w, st);
                w.WriteEndObject();
                w.WriteEndObject();
                break;
            case PdfDictionary d:
                w.WriteStartObject();
                w.WritePropertyName("dict");
                DictBody(w, d);
                w.WriteEndObject();
                break;
            default:
                throw new UnsupportedCase("object type " + o.GetType().Name);
        }
    }

    /// <summary>The entries as a JSON object, a null value counting as no entry (ISO 32000-2 7.3.7).</summary>
    public static void DictBody(Utf8JsonWriter w, PdfDictionary d)
    {
        w.WriteStartObject();
        foreach (var kv in d.Entries)
        {
            if (kv.Value is null or PdfNull)
            {
                continue;
            }

            w.WritePropertyName(NameText(kv.Key));
            Value(w, kv.Value);
        }

        w.WriteEndObject();
    }

    private static void Digest(Utf8JsonWriter w, string name, ReadOnlySpan<byte> data, bool inline, bool whole = false)
    {
        w.WriteStartObject(name);
        w.WriteNumber("length", data.Length);
        w.WriteString("sha256", Hex(SHA256.HashData(data)));
        if (inline && data.Length <= (whole ? InlineDataForLimit : InlineDataLimit))
        {
            w.WriteString("data", Convert.ToBase64String(data));
        }

        w.WriteEndObject();
    }

    private static void StreamParts(Utf8JsonWriter w, PdfStream st)
    {
        Digest(w, "raw", st.GetRawBytes().Span, false);
        try
        {
            Digest(w, "decoded", st.GetDecodedBytes(default).Span, true, st.Reference is { } r && DataFor.Contains(r.Number));
        }
        catch (PdfLimitException)
        {
            w.WriteStartObject("decoded");
            w.WriteString("error", "limit");
            w.WriteEndObject();
        }
        catch (PdfException)
        {
            w.WriteStartObject("decoded");
            w.WriteString("error", "format");
            w.WriteEndObject();
        }

        w.WriteStartArray("filters");
        foreach (string f in st.FilterNames)
        {
            w.WriteStringValue(f);
        }

        w.WriteEndArray();
        if (st.UndecodedFilter is { } u)
        {
            w.WriteString("undecoded_filter", u);
        }
    }
}
