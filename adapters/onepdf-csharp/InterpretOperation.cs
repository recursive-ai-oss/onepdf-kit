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

        if (args.TryGetProperty("bounds_ops", out JsonElement bops))
        {
            BoundsOps(bops, w);
            return;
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
        w.WriteNumber("item_count", list.ItemCount);
        if (args.TryGetProperty("items", out JsonElement wantItems) && wantItems.GetBoolean())
        {
            // The recording device's per-item kind and device-space bounds (PdfDisplayList.GetItemKind, GetItemBounds).
            w.WriteStartArray("items");
            for (int i = 0; i < list.ItemCount; i++)
            {
                PdfBounds b = list.GetItemBounds(i);
                w.WriteStartObject();
                w.WriteString("kind", list.GetItemKind(i));
                w.WriteStartArray("bounds");
                Num(w, b.Left);
                Num(w, b.Bottom);
                Num(w, b.Right);
                Num(w, b.Top);
                w.WriteEndArray();
                w.WriteEndObject();
            }

            w.WriteEndArray();
        }

        if (args.TryGetProperty("replay", out JsonElement rp))
        {
            // Replay into a second recording device, optionally culled by a device-space rectangle.
            var second = new PdfDisplayList();
            PdfBounds? clip = null;
            if (rp.TryGetProperty("clip", out JsonElement c) && c.ValueKind == JsonValueKind.Array)
            {
                clip = new PdfBounds(c[0].GetDouble(), c[1].GetDouble(), c[2].GetDouble(), c[3].GetDouble());
            }

            list.Replay(second, clip);
            w.WriteString("replay_text", second.ToText());
        }

        if (args.TryGetProperty("outlines", out JsonElement wo) && wo.GetBoolean())
        {
            // Every glyph the page shows, with its outline in em space (PdfGlyph.Outline), through a device on the base class.
            var cap = new OutlineDevice();
            using PdfDocument doc3 = PdfDocument.Open(req.Input, new PdfOpenOptions());
            doc3.Pages[pageIndex].Interpret(cap, o, CancellationToken.None);
            w.WriteStartArray("glyphs");
            foreach ((int code, int gid, PdfPath path) in cap.Glyphs)
            {
                w.WriteStartObject();
                w.WriteNumber("code", code);
                w.WriteNumber("gid", gid);
                w.WriteStartArray("path");
                ReadOnlySpan<byte> verbs = path.VerbBytes.Span;
                ReadOnlySpan<double> pts = path.Points.Span;
                int pi = 0;
                foreach (byte v in verbs)
                {
                    w.WriteStartArray();
                    w.WriteStringValue(v switch { 0 => "M", 1 => "L", 2 => "C", _ => "Z" });
                    int n = v switch { 0 => 1, 1 => 1, 2 => 3, _ => 0 };
                    for (int k = 0; k < n * 2; k++)
                    {
                        Num(w, pts[pi++]);
                    }

                    w.WriteEndArray();
                }

                w.WriteEndArray();
                w.WriteEndObject();
            }

            w.WriteEndArray();
        }

        if (args.TryGetProperty("base_device", out JsonElement bd) && bd.GetBoolean())
        {
            // A device that overrides only some calls, on the no-op base class (PdfDevice).
            var counter = new CountingDevice();
            using PdfDocument doc2 = PdfDocument.Open(req.Input, new PdfOpenOptions());
            doc2.Pages[pageIndex].Interpret(counter, o, CancellationToken.None);
            w.WriteStartObject("base_device");
            w.WriteNumber("fills", counter.Fills);
            w.WriteNumber("text_runs", counter.Runs);
            w.WriteEndObject();
        }
    }

    private static double D(JsonElement e) => e.ValueKind == JsonValueKind.String ? e.GetString() switch { "nan" => double.NaN, "inf" => double.PositiveInfinity, _ => double.NegativeInfinity } : e.GetDouble();

    private static PdfBounds B(JsonElement a) => new(D(a[0]), D(a[1]), D(a[2]), D(a[3]));

    private static void BoundsOps(JsonElement ops, Utf8JsonWriter w)
    {
        w.WriteStartArray("bounds_results");
        foreach (JsonElement o in ops.EnumerateArray())
        {
            PdfBounds a = B(o.GetProperty("a"));
            switch (o.GetProperty("op").GetString())
            {
                case "union":
                    {
                        PdfBounds b = B(o.GetProperty("b"));
                        PdfBounds u = a.Union(in b);
                        w.WriteStartArray();
                        Num(w, u.Left); Num(w, u.Bottom); Num(w, u.Right); Num(w, u.Top);
                        w.WriteEndArray();
                        break;
                    }

                case "intersects":
                    {
                        PdfBounds b = B(o.GetProperty("b"));
                        w.WriteBooleanValue(a.Intersects(in b));
                        break;
                    }

                case "inflate":
                    {
                        PdfBounds u = a.Inflate(D(o.GetProperty("amount")));
                        w.WriteStartArray();
                        Num(w, u.Left); Num(w, u.Bottom); Num(w, u.Right); Num(w, u.Top);
                        w.WriteEndArray();
                        break;
                    }

                case "finite":
                    w.WriteBooleanValue(a.IsFinite);
                    break;
                case "size":
                    w.WriteStartArray();
                    Num(w, a.Width); Num(w, a.Height);
                    w.WriteEndArray();
                    break;
                default:
                    w.WriteNullValue();
                    break;
            }
        }

        w.WriteEndArray();
    }

    private static void Num(Utf8JsonWriter w, double v)
    {
        if (double.IsFinite(v))
        {
            w.WriteNumberValue(v);
        }
        else
        {
            w.WriteNullValue();
        }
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

    private sealed class OutlineDevice : PdfDevice
    {
        public readonly List<(int, int, PdfPath)> Glyphs = new();

        public override void ShowGlyphRun(in PdfGlyphRun run, in PdfGraphicsState state)
        {
            foreach (PdfGlyph g in run.Glyphs.Span)
            {
                Glyphs.Add((g.Code, g.GlyphId, g.Outline));
            }
        }
    }

    private sealed class CountingDevice : PdfDevice
    {
        public int Fills;
        public int Runs;

        public override void FillPath(in PdfPath path, bool evenOdd, in PdfGraphicsState state) => Fills++;

        public override void ShowGlyphRun(in PdfGlyphRun run, in PdfGraphicsState state) => Runs++;
    }

    /// <summary>The kit's test decoder: ignores the bytes and answers the samples the case gives.</summary>
    private sealed class FixedDecoder : IPdfImageDecoder
    {
        private readonly int _w, _h, _comps, _bits;
        private readonly byte[] _samples;
        private readonly int? _adobe;
        private readonly bool _alpha;

        public FixedDecoder(JsonElement d)
        {
            _w = d.GetProperty("width").GetInt32();
            _h = d.GetProperty("height").GetInt32();
            _comps = d.GetProperty("components").GetInt32();
            _bits = d.TryGetProperty("bits", out JsonElement b) ? b.GetInt32() : 8;
            _samples = Convert.FromHexString(d.GetProperty("samples").GetString()!.Replace(" ", string.Empty));
            _alpha = d.TryGetProperty("has_alpha", out JsonElement ha) && ha.GetBoolean();
            _adobe = d.TryGetProperty("adobe_transform", out JsonElement a) && a.ValueKind == JsonValueKind.Number ? a.GetInt32() : null;
        }

        public PdfDecodedImage Decode(in PdfImageDecodeRequest request, CancellationToken cancellationToken) =>
            new(_w, _h, _comps, _bits, _samples) { AdobeTransform = _adobe, HasAlpha = _alpha };
    }
}
