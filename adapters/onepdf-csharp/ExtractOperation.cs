using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.Json;
using OnePdf;
using OnePdf.Text;

namespace OnePdfKit.Adapter;

/// <summary>`extract`: text extraction in the versioned extraction JSON, plus the few things that form leaves out
/// (docs/suite-extract.md).</summary>
internal sealed class ExtractOperation : IOperation
{
    public string Name => "extract";

    public IEnumerable<string> Capabilities => new[] { "extract:analyze", "extract:extractor" };

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        string via = Str(args, "via") ?? "page";
        PdfTextOptions options = ReadOptions(args);
        var json = new PdfExtractionJsonOptions();
        if (args.TryGetProperty("json", out JsonElement jo))
        {
            if (jo.TryGetProperty("includeGlyphs", out JsonElement ig))
            {
                json.IncludeGlyphs = ig.GetBoolean();
            }

            if (jo.TryGetProperty("indented", out JsonElement ind))
            {
                json.Indented = ind.GetBoolean();
            }
        }

        var pages = new List<PdfPageText>();
        int? extractorPageCount = null;
        if (via == "analyze")
        {
            pages.Add(PdfTextExtractor.Analyze(ReadGlyphPage(args), options, default));
        }
        else
        {
            using PdfDocument doc = PdfDocument.Open(req.Input, OpenOptions(args));
            switch (via)
            {
                case "page":
                    foreach (int i in PageList(args, doc.Pages.Count))
                    {
                        pages.Add(doc.Pages[i].ExtractText(options, default));
                    }

                    if (Bool(args, "flag"))
                    {
                        PdfTextExtractor.FlagHeadersAndFooters(pages);
                    }

                    break;
                case "document":
                    pages.AddRange(doc.ExtractText(options, default));
                    break;
                case "extractor":
                case "try-create":
                case "extractor-document":
                    PdfTextExtractor? ex = via == "try-create" ? PdfTextExtractor.TryCreate(doc, options) : PdfTextExtractor.Create(doc, options);
                    if (ex is null)
                    {
                        throw new OperationError("other", "no extractor");
                    }

                    extractorPageCount = ex.PageCount;
                    if (via == "extractor-document")
                    {
                        pages.AddRange(ex.ExtractDocument(default));
                    }
                    else
                    {
                        foreach (int i in PageList(args, ex.PageCount))
                        {
                            pages.Add(ex.ExtractPage(i, default));
                        }
                    }

                    break;
                default:
                    throw new UnsupportedCase("unknown via " + via);
            }

            // Everything is read while the document is open: page text may re-read its source.
            Emit(w, args, pages, json, extractorPageCount);
            return;
        }

        Emit(w, args, pages, json, extractorPageCount);
    }

    private static void Emit(Utf8JsonWriter w, JsonElement args, List<PdfPageText> pages, PdfExtractionJsonOptions json, int? extractorPageCount)
    {
        string jsonText = PdfExtractionJson.ToJson(pages, json);
        w.WritePropertyName("extraction");
        using (JsonDocument parsed = JsonDocument.Parse(jsonText))
        {
            // The indented form spans lines; the protocol carries one line per answer, so it is re-emitted compactly.
            parsed.RootElement.WriteTo(w);
        }
        if (Bool(args, "raw"))
        {
            w.WriteString("jsonFormat", PdfExtractionJson.Format);
            w.WriteNumber("jsonVersion", PdfExtractionJson.Version);
            w.WriteString("jsonText", jsonText);
            using var ms = new MemoryStream();
            PdfExtractionJson.Write(ms, pages, json);
            w.WriteString("jsonWritten", new UTF8Encoding(false, true).GetString(ms.ToArray()));
        }

        if (extractorPageCount is int n)
        {
            w.WriteNumber("extractorPageCount", n);
        }

        // What the JSON form leaves out: per-glyph members of the public API, and how many glyphs the page kept.
        w.WriteStartArray("pages");
        foreach (PdfPageText p in pages)
        {
            w.WriteStartObject();
            w.WriteNumber("glyphCount", p.Glyphs.Count);
            w.WriteString("text", p.Text);
            w.WriteNumber("wordCount", System.Linq.Enumerable.Count(p.Words));
            w.WriteStartArray("glyphs");
            foreach (PdfTextGlyph g in p.Glyphs)
            {
                w.WriteStartObject();
                if (g.ActualText is null)
                {
                    w.WriteNull("actualText");
                }
                else
                {
                    w.WriteString("actualText", g.ActualText);
                }

                w.WriteNumber("span", g.ActualTextSpan);
                w.WriteNumber("ascent", Round(g.Ascent));
                w.WriteNumber("descent", Round(g.Descent));
                w.WriteNumber("size", Round(g.Size));
                (double ax, double ay) = g.Matrix.Apply(0.25, 0.5);
                w.WriteStartArray("applied");
                w.WriteNumberValue(Round(ax));
                w.WriteNumberValue(Round(ay));
                w.WriteEndArray();
                if (Bool(args, "withText"))
                {
                    // WithText returns a copy: same geometry, other text.
                    PdfTextGlyph copy = g.WithText("*");
                    w.WriteString("copyText", copy.Text);
                    w.WriteBoolean("copySameMatrix", copy.Matrix.Equals(g.Matrix) && copy.Advance == g.Advance && copy.RenderMode == g.RenderMode);
                }

                w.WriteBoolean("clipped", g.IsClipped);
                w.WriteNumber("fillColor", g.FillColor);
                (double ox, double oy) = g.Origin;
                w.WriteStartArray("origin");
                w.WriteNumberValue(Round(ox));
                w.WriteNumberValue(Round(oy));
                w.WriteEndArray();
                PdfQuad q = g.Quad;
                w.WriteStartArray("quad");
                foreach (double v in new[] { q.X0, q.Y0, q.X1, q.Y1, q.X2, q.Y2, q.X3, q.Y3 })
                {
                    w.WriteNumberValue(Round(v));
                }

                w.WriteEndArray();
                w.WriteEndObject();
            }

            w.WriteEndArray();
            w.WriteEndObject();
        }

        w.WriteEndArray();

        if (args.TryGetProperty("texts", out JsonElement texts))
        {
            w.WriteStartArray("texts");
            foreach (PdfPageText p in pages)
            {
                w.WriteStartObject();
                foreach (JsonElement m in texts.EnumerateArray())
                {
                    string name = m.GetString()!;
                    PdfTextMode mode = name switch
                    {
                        "reading" => PdfTextMode.ReadingOrder,
                        "content" => PdfTextMode.ContentOrder,
                        "layout" => PdfTextMode.Layout,
                        _ => throw new UnsupportedCase("unknown text mode " + name),
                    };
                    w.WriteString(name, p.GetText(mode));
                }

                w.WriteEndObject();
            }

            w.WriteEndArray();
        }

        if (Bool(args, "readGlyphs"))
        {
            w.WriteStartArray("readGlyphs");
            foreach (PdfPageText p in pages)
            {
                IReadOnlyList<PdfTextGlyph> gl = p.ReadGlyphs(default);
                var sb = new StringBuilder();
                foreach (PdfTextGlyph g in gl)
                {
                    sb.Append(g.Text);
                }

                w.WriteStartObject();
                w.WriteNumber("count", gl.Count);
                w.WriteString("text", sb.ToString());
                w.WriteEndObject();
            }

            w.WriteEndArray();
        }
    }

    private static double Round(double v) => Math.Round(v, 3, MidpointRounding.ToEven) + 0.0;

    private static PdfOpenOptions OpenOptions(JsonElement args)
    {
        string? password = null;
        if (args.TryGetProperty("open", out JsonElement open) && open.TryGetProperty("password", out JsonElement pw))
        {
            password = pw.GetString();
        }

        return new PdfOpenOptions { Password = password };
    }

    private static IEnumerable<int> PageList(JsonElement args, int count)
    {
        if (args.TryGetProperty("pages", out JsonElement p))
        {
            foreach (JsonElement e in p.EnumerateArray())
            {
                yield return e.GetInt32();
            }

            yield break;
        }

        for (int i = 0; i < count; i++)
        {
            yield return i;
        }
    }

    private static PdfTextOptions ReadOptions(JsonElement args)
    {
        var o = new PdfTextOptions();
        if (!args.TryGetProperty("options", out JsonElement j))
        {
            return o;
        }

        foreach (JsonProperty p in j.EnumerateObject())
        {
            JsonElement v = p.Value;
            switch (p.Name)
            {
                case "mode":
                    o.Mode = v.GetString() switch
                    {
                        "reading" => PdfTextMode.ReadingOrder,
                        "content" => PdfTextMode.ContentOrder,
                        "layout" => PdfTextMode.Layout,
                        _ => throw new UnsupportedCase("unknown mode"),
                    };
                    break;
                case "collapseDuplicates": o.CollapseDuplicates = v.GetBoolean(); break;
                case "decomposeLigatures": o.DecomposeLigatures = v.GetBoolean(); break;
                case "detectHeadersAndFooters": o.DetectHeadersAndFooters = v.GetBoolean(); break;
                case "excludeHeadersAndFooters": o.ExcludeHeadersAndFooters = v.GetBoolean(); break;
                case "foldCompatibilityForms": o.FoldCompatibilityForms = v.GetBoolean(); break;
                case "includeClippedAndOffPage": o.IncludeClippedAndOffPage = v.GetBoolean(); break;
                case "joinHyphenatedWords": o.JoinHyphenatedWords = v.GetBoolean(); break;
                case "removeBidiControls": o.RemoveBidiControls = v.GetBoolean(); break;
                case "useStructureTree": o.UseStructureTree = v.GetBoolean(); break;
                case "maxDegreeOfParallelism": o.MaxDegreeOfParallelism = v.GetInt32(); break;
                case "retainGlyphs": o.RetainGlyphs = v.ValueKind == JsonValueKind.Null ? null : v.GetBoolean(); break;
                default: throw new UnsupportedCase("unknown option " + p.Name);
            }
        }

        return o;
    }

    private static PdfPageGlyphs ReadGlyphPage(JsonElement args)
    {
        JsonElement pg = args.GetProperty("page");
        var list = new List<PdfTextGlyph>();
        foreach (JsonElement g in pg.GetProperty("glyphs").EnumerateArray())
        {
            JsonElement m = g.GetProperty("matrix");
            var glyph = new PdfTextGlyph
            {
                Text = g.GetProperty("text").GetString() ?? "",
                Matrix = new PdfTextMatrix(m[0].GetDouble(), m[1].GetDouble(), m[2].GetDouble(), m[3].GetDouble(), m[4].GetDouble(), m[5].GetDouble()),
                Advance = g.GetProperty("advance").GetDouble(),
                IsVertical = Bool(g, "vertical"),
                RenderMode = g.TryGetProperty("renderMode", out JsonElement rm) ? rm.GetInt32() : 0,
                IsVisible = !g.TryGetProperty("visible", out JsonElement vis) || vis.GetBoolean(),
                IsClipped = Bool(g, "clipped"),
                FillColor = g.TryGetProperty("fillColor", out JsonElement fc) ? fc.GetInt32() : -1,
                MarkedContentId = g.TryGetProperty("mcid", out JsonElement mc) ? mc.GetInt32() : -1,
                FontId = g.TryGetProperty("fontId", out JsonElement fi) ? fi.GetInt32() : -1,
                FontName = Str(g, "font"),
                ActualTextSpan = g.TryGetProperty("actualTextSpan", out JsonElement sp) ? sp.GetInt32() : 0,
                ActualText = Str(g, "actualText"),
            };
            if (g.TryGetProperty("ascent", out JsonElement asc))
            {
                glyph = glyph with { Ascent = asc.GetDouble() };
            }

            if (g.TryGetProperty("descent", out JsonElement desc))
            {
                glyph = glyph with { Descent = desc.GetDouble() };
            }

            list.Add(glyph);
        }

        return new PdfPageGlyphs(pg.GetProperty("index").GetInt32(), pg.GetProperty("width").GetDouble(), pg.GetProperty("height").GetDouble(), list);
    }

    private static string? Str(JsonElement e, string name) =>
        e.TryGetProperty(name, out JsonElement v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

    private static bool Bool(JsonElement e, string name) =>
        e.TryGetProperty(name, out JsonElement v) && v.ValueKind == JsonValueKind.True;
}
