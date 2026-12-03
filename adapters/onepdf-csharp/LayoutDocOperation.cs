using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using OnePdf;
using OnePdf.Layout;

namespace OnePdfKit.Adapter;

/// <summary>`layout_doc`: document-level layout (docs/suite-layout.md): composes the document of <c>args.document</c>,
/// applies <c>args.after</c> calls on the finished <see cref="LayoutDocument"/>, produces the file through the chosen
/// output route and answers the bytes (twice), the diagnostics with their paths, a read-back of the document model and,
/// when layout refuses, the error with its element path and sizes.</summary>
internal sealed class LayoutDocOperation : IOperation
{
    public string Name => "layout_doc";

    public IEnumerable<string> Capabilities => Array.Empty<string>();

    private static readonly byte[] FixedId = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 };

    public void Run(Request req, Utf8JsonWriter w)
    {
        LayoutDocConvert.Register();
        JsonElement args = req.Args;
        JsonElement doc = args.GetProperty("document");
        var inputs = new Dictionary<string, byte[]>(StringComparer.Ordinal);
        if (req.Root.TryGetProperty("inputs", out JsonElement ins))
        {
            foreach (JsonProperty p in ins.EnumerateObject())
            {
                inputs[p.Name] = Convert.FromBase64String(p.Value.GetString() ?? "");
            }
        }

        LayoutProbe.Reset();
        try
        {
            LayoutDocument ld = Compose(doc, args, inputs);
            string route = args.TryGetProperty("output", out JsonElement o) ? o.GetString()! : args.TryGetProperty("save", out _) ? "save_options" : "bytes";
            byte[] first = Produce(ld, args, inputs, route, out int pages);
            var diag = ld.Diagnostics.Select(d => (d.Path, d.Message)).ToList();
            byte[] second = Produce(Compose(doc, args, inputs), args, inputs, route, out _);
            byte[]? other = null;
            if (args.TryGetProperty("other_id", out JsonElement oid))
            {
                other = ProduceWithId(Compose(doc, args, inputs), args, inputs, route, System.Convert.FromHexString(oid.GetString()!));
            }

            w.WriteString("pdf", Convert.ToBase64String(first));
            w.WriteString("pdf_again", Convert.ToBase64String(second));
            if (other is not null)
            {
                w.WriteString("pdf_other_id", Convert.ToBase64String(other));
            }

            w.WriteNumber("pages_returned", pages);
            w.WriteStartArray("diagnostics");
            foreach ((string path, string message) in diag)
            {
                w.WriteStartObject();
                w.WriteString("path", path);
                w.WriteString("message", message);
                w.WriteEndObject();
            }

            w.WriteEndArray();
            w.WriteStartArray("probe");
            foreach (long b in LayoutProbe.Bytes)
            {
                w.WriteNumberValue(b);
            }

            w.WriteEndArray();
            w.WritePropertyName("model");
            Model(ld, w);
        }
        catch (PdfLayoutException e)
        {
            w.WriteStartObject("refused");
            w.WriteString("kind", "layout");
            w.WriteString("path", e.ElementPath);
            w.WriteNumber("available_width", Fin(e.AvailableWidth));
            w.WriteNumber("available_height", Fin(e.AvailableHeight));
            w.WriteNumber("requested_width", Fin(e.RequestedWidth));
            w.WriteNumber("requested_height", Fin(e.RequestedHeight));
            w.WriteString("message", e.Message);
            w.WriteEndObject();
        }
        catch (ArgumentException e)
        {
            Refused(w, "argument", e.Message);
        }
        catch (FormatException e)
        {
            // LayoutColor.FromHex documents a FormatException for text that is not a colour: an invalid argument.
            Refused(w, "argument", e.Message);
        }
        catch (InvalidOperationException e)
        {
            Refused(w, "invalid_operation", e.Message);
        }
        catch (OnePdf.PdfException e)
        {
            Refused(w, "pdf", e.Message);
        }
    }

    private static double Fin(double v) => double.IsFinite(v) ? v : -1;

    private static void Refused(Utf8JsonWriter w, string kind, string message)
    {
        w.WriteStartObject("refused");
        w.WriteString("kind", kind);
        w.WriteString("message", message);
        w.WriteEndObject();
    }

    private static LayoutDocument Compose(JsonElement doc, JsonElement args, Dictionary<string, byte[]> inputs)
    {
        LayoutDocument ld = LayoutDocument.Compose(d => LayoutBuild.Document(d, doc, inputs));
        if (doc.TryGetProperty("options", out JsonElement opts))
        {
            foreach (JsonProperty p in opts.EnumerateObject())
            {
                if (p.Name == "fonts")
                {
                    var reg = new TextFontRegistry();
                    LayoutBuild.Fonts(reg, p.Value, inputs);
                    ld.Options.Fonts = reg;
                }
                else
                {
                    LayoutCall.Invoke(ld.Options, p.Name, new[] { p.Value });
                }
            }
        }

        if (args.TryGetProperty("after", out JsonElement after))
        {
            foreach (JsonElement c in after.EnumerateArray())
            {
                LayoutCall.InvokeEntry(ld, c);
            }
        }

        return ld;
    }

    private static PdfDocumentWriterOptions WriterOptions(JsonElement args, byte[]? id)
    {
        PdfDocumentWriterOptions wo = args.TryGetProperty("writer", out JsonElement w) ? (PdfDocumentWriterOptions)LayoutDocConvert.Build(typeof(PdfDocumentWriterOptions), w) : new PdfDocumentWriterOptions();
        if (id is not null || wo.DocumentId is null)
        {
            typeof(PdfDocumentWriterOptions).GetProperty(nameof(PdfDocumentWriterOptions.DocumentId))!.SetValue(wo, id ?? FixedId);
        }

        return wo;
    }

    private static PdfSaveOptions SaveOptions(JsonElement args) => args.TryGetProperty("save", out JsonElement s) ? (PdfSaveOptions)LayoutDocConvert.Build(typeof(PdfSaveOptions), s) : new PdfSaveOptions();

    private static byte[] ProduceWithId(LayoutDocument ld, JsonElement args, Dictionary<string, byte[]> inputs, string route, byte[] id)
        => ProduceCore(ld, args, inputs, route, id, out _);

    private static byte[] Produce(LayoutDocument ld, JsonElement args, Dictionary<string, byte[]> inputs, string route, out int pages)
        => ProduceCore(ld, args, inputs, route, null, out pages);

    private static byte[] ProduceCore(LayoutDocument ld, JsonElement args, Dictionary<string, byte[]> inputs, string route, byte[]? id, out int pages)
    {
        PdfDocumentWriterOptions wo = WriterOptions(args, id);
        pages = 0;
        switch (route)
        {
            case "bytes":
                return ld.ToBytes(wo);
            case "stream":
            {
                var ms = new LayoutProbe.CountingStream();
                LayoutProbe.Current = ms;
                ld.Save(ms, wo);
                return ms.ToArray();
            }

            case "path":
            {
                string path = Path.Combine(Path.GetTempPath(), "kit-layout-" + Guid.NewGuid().ToString("N") + ".pdf");
                try
                {
                    ld.Save(path, wo);
                    return File.ReadAllBytes(path);
                }
                finally
                {
                    File.Delete(path);
                }
            }

            case "pdf_document":
            {
                using PdfDocument pd = ld.ToPdfDocument(wo);
                pages = pd.PageCount;
                var ms = new MemoryStream();
                pd.Save(ms, new PdfSaveOptions { DocumentId = wo.DocumentId }, default);
                return ms.ToArray();
            }

            case "save_options":
            {
                var ms = new MemoryStream();
                PdfSaveOptions so = SaveOptions(args);
                ld.Save(ms, so, wo);
                return ms.ToArray();
            }

            case "pdf_document_save":
            {
                using PdfDocument pd = ld.ToPdfDocument(wo);
                var ms = new MemoryStream();
                pd.Save(ms, SaveOptions(args), default);
                return ms.ToArray();
            }

            case "render_document":
            {
                using PdfDocument target = PdfDocument.Open(inputs["base"], new PdfOpenOptions { AllowEditing = true });
                pages = ld.Render(target);
                var ms = new MemoryStream();
                target.Save(ms, new PdfSaveOptions { DocumentId = wo.DocumentId }, default);
                return ms.ToArray();
            }

            case "render_writer":
            {
                var ms = new MemoryStream();
                typeof(PdfDocumentWriterOptions).GetProperty(nameof(PdfDocumentWriterOptions.LeaveOpen))!.SetValue(wo, true);
                using var writer = new PdfDocumentWriter(ms, wo);
                pages = ld.Render(writer);
                writer.Finish(default);
                return ms.ToArray();
            }

            default:
                throw new UnsupportedCase("output route " + route);
        }
    }

    private static void Model(LayoutDocument ld, Utf8JsonWriter w)
    {
        w.WriteStartObject();
        w.WriteStartObject("document");
        w.WriteString("title", ld.Title);
        w.WriteString("author", ld.Author);
        w.WriteString("subject", ld.Subject);
        w.WriteString("keywords", ld.Keywords);
        w.WriteString("language", ld.Language);
        w.WriteString("direction", ld.Direction.ToString());
        w.WriteBoolean("print", ld.Print is not null);
        w.WriteBoolean("viewer_preferences", ld.ViewerPreferences is not null);
        w.WriteEndObject();
        w.WriteStartObject("options");
        LayoutOptions o = ld.Options;
        w.WriteBoolean("tagged", o.Tagged);
        w.WriteNumber("max_pages", o.MaxPages);
        w.WriteNumber("widows", o.Widows);
        w.WriteNumber("orphans", o.Orphans);
        w.WriteString("line_break_mode", o.LineBreakMode.ToString());
        w.WriteBoolean("debug", o.Debug);
        if (o.TableOfContents is bool toc)
        {
            w.WriteBoolean("table_of_contents", toc);
        }
        else
        {
            w.WriteNull("table_of_contents");
        }

        w.WriteEndObject();
        w.WriteStartArray("pages");
        foreach (LayoutPage p in ld.Pages)
        {
            w.WriteStartObject();
            w.WriteNumber("width", p.Size.Width);
            w.WriteNumber("height", p.Size.Height);
            w.WriteString("orientation", p.Orientation.ToString());
            w.WriteStartArray("margin");
            foreach (double m in new[] { p.Margin.Top, p.Margin.Right, p.Margin.Bottom, p.Margin.Left })
            {
                w.WriteNumberValue(m);
            }

            w.WriteEndArray();
            if (p.Direction is LayoutDirection dir)
            {
                w.WriteString("direction", dir.ToString());
            }
            else
            {
                w.WriteNull("direction");
            }

            if (p.StartNumber is int sn)
            {
                w.WriteNumber("start_number", sn);
            }
            else
            {
                w.WriteNull("start_number");
            }

            w.WriteString("number_style", p.NumberStyle.ToString());
            w.WriteString("label_prefix", p.LabelPrefix);
            w.WriteBoolean("header", p.Header is not null);
            w.WriteBoolean("footer", p.Footer is not null);
            w.WriteBoolean("first_header", p.FirstHeader is not null);
            w.WriteBoolean("first_footer", p.FirstFooter is not null);
            w.WriteBoolean("even_header", p.EvenHeader is not null);
            w.WriteBoolean("even_footer", p.EvenFooter is not null);
            w.WriteBoolean("background", p.Background is not null);
            w.WriteBoolean("foreground", p.Foreground is not null);
            w.WriteBoolean("content", p.Content is not null);
            w.WriteBoolean("print", p.Print is not null);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteEndObject();
    }
}

/// <summary>A probe element: a canvas that records how many bytes the output stream holds when the page it sits on
/// is drawn, which shows whether finished pages are already written.</summary>
internal static class LayoutProbe
{
    public sealed class CountingStream : MemoryStream
    {
    }

    public static CountingStream? Current;

    public static readonly List<long> Bytes = new();

    public static void Reset()
    {
        Bytes.Clear();
        Current = null;
    }

    static LayoutProbe()
    {
        LayoutBuild.Kinds.Add((slot, node, inputs) =>
        {
            if (node.TryGetProperty("toc_doc", out _))
            {
                slot.TableOfContents(_ => { });
                return true;
            }

            if (node.TryGetProperty("box", out JsonElement bx))
            {
                // A Box element with a background and no child: the area it is given, painted (the documented way to bleed a page background).
                var box = new Box();
                if (bx.TryGetProperty("background", out JsonElement bg))
                {
                    box.Background = (LayoutColor)LayoutConvert.To(bg, typeof(LayoutColor))!;
                }

                slot.Element(box);
                return true;
            }

            if (node.TryGetProperty("picture", out JsonElement pic))
            {
                slot.Image(inputs[pic.GetProperty("input").GetString()!]);
                return true;
            }

            if (!node.TryGetProperty("probe", out JsonElement p))
            {
                return false;
            }

            slot.Canvas(p.GetProperty("height").GetDouble(), _ => Bytes.Add(Current?.Length ?? -1));
            return true;
        });
    }

    public static void Touch()
    {
    }
}
