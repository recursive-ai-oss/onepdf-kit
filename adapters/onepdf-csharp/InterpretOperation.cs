using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`interpret`: interpret one page into the recording device and answer with the display list in its text
/// form, plus the document's diagnostics (docs/suite-interpret.md).</summary>
internal sealed class InterpretOperation : IOperation
{
    public string Name => "interpret";

    public IEnumerable<string> Capabilities => new[] { "interpret:decoders", "interpret:ocoverride" };

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        int pageIndex = Int(args, "page", 0);
        var o = new PdfInterpretOptions();
        if (args.TryGetProperty("options", out JsonElement opt))
        {
            o = Options(opt);
        }

        // The process-wide default decoder registry is where the display list's text writer looks, so a case that
        // names decoders is isolated and the registry is filled here.
        if (args.TryGetProperty("decoders", out JsonElement decs))
        {
            foreach (JsonElement d in decs.EnumerateArray())
            {
                PdfImageDecoderRegistry.Default.Register(d.GetProperty("filter").GetString()!, new FixedDecoder(d));
            }
        }

        using PdfDocument doc = PdfDocument.Open(req.Input, new PdfOpenOptions());
        PdfPage page = doc.Pages[pageIndex];
        var list = new PdfDisplayList();
        page.Interpret(list, o, CancellationToken.None);
        w.WriteString("text", list.ToText());
        w.WriteStartArray("diagnostics");
        foreach (PdfDiagnostic d in doc.Diagnostics)
        {
            w.WriteStartObject();
            w.WriteString("severity", d.Severity.ToString().ToLowerInvariant());
            w.WriteString("message", d.Message);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteNumber("items", list.ItemCount);
    }

    private static int Int(JsonElement e, string key, int def) => e.TryGetProperty(key, out JsonElement v) ? v.GetInt32() : def;

    private static PdfInterpretOptions Options(JsonElement e)
    {
        var o = new PdfInterpretOptions();
        if (e.TryGetProperty("box", out JsonElement box))
        {
            o = o with { Box = Enum.Parse<PdfPageBox>(box.GetString()!) };
        }

        if (e.TryGetProperty("apply_rotation", out JsonElement ar))
        {
            o = o with { ApplyRotation = ar.GetBoolean() };
        }

        if (e.TryGetProperty("apply_user_unit", out JsonElement au))
        {
            o = o with { ApplyUserUnit = au.GetBoolean() };
        }

        if (e.TryGetProperty("scale", out JsonElement sc))
        {
            o = o with { Scale = sc.GetDouble() };
        }

        if (e.TryGetProperty("dpi", out JsonElement dpi))
        {
            o = o with { Dpi = dpi.GetDouble() };
        }

        if (e.TryGetProperty("annotations", out JsonElement an))
        {
            o = o with { Annotations = an.GetString() switch { "view" => PdfAnnotationMode.View, "print" => PdfAnnotationMode.Print, _ => PdfAnnotationMode.None } };
        }

        if (e.TryGetProperty("generate_appearances", out JsonElement ga))
        {
            o = o with { GenerateAppearances = ga.GetBoolean() };
        }

        if (e.TryGetProperty("glyph_outlines", out JsonElement go))
        {
            o = o with { GlyphOutlines = go.GetBoolean() };
        }

        if (e.TryGetProperty("oc_override", out JsonElement oc))
        {
            // Groups are named by their /Name entry: listed in "show" they are forced on, in "hide" forced off,
            // and every other group keeps the document's own configuration.
            HashSet<string> show = Names(oc, "show"), hide = Names(oc, "hide");
            o = o with
            {
                OptionalContentOverride = g =>
                {
                    string n = g.GetString("Name")?.GetText() ?? "";
                    return hide.Contains(n) ? false : show.Contains(n) ? true : null;
                },
            };
        }

        return o;
    }

    private static HashSet<string> Names(JsonElement e, string key) =>
        e.TryGetProperty(key, out JsonElement a) ? a.EnumerateArray().Select(x => x.GetString()!).ToHashSet(StringComparer.Ordinal) : new HashSet<string>();

    /// <summary>The kit's test decoder: ignores the bytes and answers the samples the case gives.</summary>
    private sealed class FixedDecoder : IPdfImageDecoder
    {
        private readonly int _w, _h, _comps, _bits;
        private readonly byte[] _samples;
        private readonly int? _adobe;

        public FixedDecoder(JsonElement d)
        {
            _w = d.GetProperty("width").GetInt32();
            _h = d.GetProperty("height").GetInt32();
            _comps = d.GetProperty("components").GetInt32();
            _bits = d.TryGetProperty("bits", out JsonElement b) ? b.GetInt32() : 8;
            _samples = Convert.FromHexString(d.GetProperty("samples").GetString()!);
            _adobe = d.TryGetProperty("adobe_transform", out JsonElement a) && a.ValueKind == JsonValueKind.Number ? a.GetInt32() : null;
        }

        public PdfDecodedImage Decode(in PdfImageDecodeRequest request, CancellationToken cancellationToken) =>
            new(_w, _h, _comps, _bits, _samples) { AdobeTransform = _adobe };
    }
}
