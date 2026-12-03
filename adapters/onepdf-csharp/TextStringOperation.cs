using System;
using System.Collections.Generic;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`text_string`: decode bytes as a PDF text string, or encode text as one.</summary>
internal sealed class TextStringOperation : IOperation
{
    public string Name => "text_string";

    public IEnumerable<string> Capabilities => System.Array.Empty<string>();

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        if (args.TryGetProperty("decode_hex", out JsonElement hex))
        {
            w.WriteString("text", new PdfString(Convert.FromHexString(hex.GetString()!)).GetText());
        }
        else if (args.TryGetProperty("encode", out JsonElement text))
        {
            w.WriteString("hex", Convert.ToHexStringLower(PdfString.FromText(text.GetString()!).Bytes.Span));
        }
        else
        {
            throw new UnsupportedCase("neither decode_hex nor encode");
        }
    }
}
