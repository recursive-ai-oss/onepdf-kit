using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text.Json;
using System.Threading;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`annot_edit`: open the document for editing, run a list of annotation steps (write markup
/// annotations, redact regions, apply `/Redact` annotations), save, and answer with each step's outcome and the
/// saved bytes. The kit reads the saved bytes back (docs/suite-annotate.md); nothing is judged here.</summary>
internal sealed class AnnotEditOperation : IOperation
{
    public string Name => "annot_edit";

    public IEnumerable<string> Capabilities => new[] { "annot_edit:decoder" };

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        using PdfDocument doc = FormsAnnotateSupport.OpenEditable(req);
        w.WriteStartArray("steps");
        foreach (JsonElement step in args.GetProperty("steps").EnumerateArray())
        {
            w.WriteStartObject();
            try
            {
                Step(doc, step, w);
            }
            catch (UnsupportedCase)
            {
                throw;
            }
            catch (Exception e)
            {
                FormsAnnotateSupport.WriteError(w, e);
            }

            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteBoolean("is_redacted", doc.IsRedacted);
        FormsAnnotateSupport.Save(doc, args, w);
    }

    private static void Step(PdfDocument doc, JsonElement step, Utf8JsonWriter w)
    {
        string kind = step.GetProperty("do").GetString() ?? "";
        w.WriteString("do", kind);
        switch (kind)
        {
            case "add_markup":
            {
                PdfPage page = doc.Pages[step.GetProperty("page").GetInt32()];
                PdfAnnotation a = page.AddMarkupAnnotation(Markup(step));
                w.WriteString("subtype", a.Subtype);
                break;
            }

            case "redact":
            {
                var regions = new List<PdfRedactionRegion>();
                foreach (JsonElement r in step.GetProperty("regions").EnumerateArray())
                {
                    regions.Add(new PdfRedactionRegion(r.GetProperty("page").GetInt32(), FormsAnnotateSupport.Rect(r.GetProperty("rect")))
                    {
                        FillColor = r.Has("fill_color") ? FormsAnnotateSupport.Numbers(r.GetProperty("fill_color")) : null,
                        OverlayText = r.Has("overlay_text") ? r.GetProperty("overlay_text").GetString() : null,
                    });
                }

                Result(w, doc.Redact(regions, RedactOptions(step)));
                break;
            }

            case "apply_redact":
                Result(w, doc.ApplyRedactAnnotations(RedactOptions(step)));
                break;
            default:
                throw new UnsupportedCase("step " + kind);
        }
    }

    private static PdfMarkupAnnotationOptions Markup(JsonElement s)
    {
        PdfMarkupKind kind = s.Str("kind", "highlight") switch
        {
            "highlight" => PdfMarkupKind.Highlight,
            "strikeout" => PdfMarkupKind.StrikeOut,
            "underline" => PdfMarkupKind.Underline,
            "squiggly" => PdfMarkupKind.Squiggly,
            "caret" => PdfMarkupKind.Caret,
            var other => throw new UnsupportedCase("kind " + other),
        };
        List<PdfMarkupQuad>? quads = null;
        if (s.Has("quads"))
        {
            quads = new List<PdfMarkupQuad>();
            foreach (JsonElement q in s.GetProperty("quads").EnumerateArray())
            {
                if (q.ValueKind == JsonValueKind.Object)
                {
                    quads.Add(PdfMarkupQuad.FromRectangle(FormsAnnotateSupport.Rect(q.GetProperty("rect"))));
                }
                else
                {
                    double[] n = FormsAnnotateSupport.Numbers(q);
                    quads.Add(new PdfMarkupQuad(n[0], n[1], n[2], n[3], n[4], n[5], n[6], n[7]));
                }
            }
        }

        PdfMarkupPopup? popup = null;
        if (s.Has("popup"))
        {
            JsonElement p = s.GetProperty("popup");
            popup = new PdfMarkupPopup(FormsAnnotateSupport.Rect(p.GetProperty("rect")), p.Flag("open"));
        }

        return new PdfMarkupAnnotationOptions
        {
            Kind = kind,
            Quads = (IReadOnlyList<PdfMarkupQuad>?)quads ?? Array.Empty<PdfMarkupQuad>(),
            Color = s.Has("color") ? FormsAnnotateSupport.Numbers(s.GetProperty("color")) : null!,
            Opacity = s.Has("opacity") ? s.GetProperty("opacity").GetDouble() : null,
            Contents = s.Has("contents") ? s.GetProperty("contents").GetString() : null!,
            Title = s.Has("title") ? s.GetProperty("title").GetString() : null!,
            Name = s.Has("name") ? s.GetProperty("name").GetString() : null!,
            ModifiedDate = s.Has("modified") ? DateTimeOffset.Parse(s.GetProperty("modified").GetString()!, CultureInfo.InvariantCulture) : null,
            Flags = s.Has("flags") ? (PdfAnnotationOptions)s.GetProperty("flags").GetInt32() : PdfAnnotationOptions.Print,
            Rectangle = s.Has("rectangle") ? FormsAnnotateSupport.Rect(s.GetProperty("rectangle")) : null,
            RectangleDifferences = s.Has("rect_diff") ? FormsAnnotateSupport.Rect(s.GetProperty("rect_diff")) : null,
            Popup = popup,
            CaretSymbol = s.Str("caret_symbol", "none") == "paragraph" ? PdfCaretSymbol.Paragraph : PdfCaretSymbol.None,
        };
    }

    private static PdfRedactionOptions RedactOptions(JsonElement step)
    {
        JsonElement o = step.TryGetProperty("options", out JsonElement oo) ? oo : default;
        PdfRedactionOverlay? overlay = null;
        if (o.Has("overlay"))
        {
            JsonElement ov = o.GetProperty("overlay");
            overlay = new PdfRedactionOverlay();
            if (ov.Has("color"))
            {
                overlay = new PdfRedactionOverlay { Color = FormsAnnotateSupport.Numbers(ov.GetProperty("color")), TextColor = overlay.TextColor, TextSize = overlay.TextSize };
            }

            if (ov.Has("text_color"))
            {
                overlay = new PdfRedactionOverlay { Color = overlay.Color, TextColor = FormsAnnotateSupport.Numbers(ov.GetProperty("text_color")), TextSize = overlay.TextSize };
            }

            if (ov.Has("text_size"))
            {
                overlay = new PdfRedactionOverlay { Color = overlay.Color, TextColor = overlay.TextColor, TextSize = ov.GetProperty("text_size").GetDouble() };
            }
        }

        PdfImageDecoderRegistry? registry = null;
        if (o.Str("decoders") == "kit_raw")
        {
            registry = new PdfImageDecoderRegistry();
            registry.Register("DCTDecode", new KitRawDecoder());
        }

        return new PdfRedactionOptions
        {
            VectorMode = o.Str("vector_mode") == "clip_out" ? PdfRedactionVectorMode.ClipOut : PdfRedactionVectorMode.RemovePaths,
            FullyContainedOnly = o.Flag("fully_contained"),
            Annotations = o.Str("annotations") == "keep" ? PdfRedactionAnnotationMode.KeepRedacted : PdfRedactionAnnotationMode.Remove,
            Overlay = overlay!,
            MetadataTerms = o.Has("metadata_terms") ? o.GetProperty("metadata_terms").EnumerateArray().Select(x => x.GetString() ?? "").ToArray() : Array.Empty<string>(),
            RemoveEmbeddedFiles = o.Flag("remove_embedded_files"),
            RemoveJavaScript = o.Flag("remove_javascript"),
            RemoveThumbnails = o.Flag("remove_thumbnails"),
            Decoders = registry!,
        };
    }

    private static void Result(Utf8JsonWriter w, PdfRedactionResult r)
    {
        w.WriteStartObject("result");
        w.WriteNumber("glyphs_removed", r.GlyphsRemoved);
        w.WriteNumber("paths_removed", r.PathsRemoved);
        w.WriteNumber("images_blanked", r.ImagesBlanked);
        w.WriteNumber("images_removed", r.ImagesRemoved);
        w.WriteNumber("pages_processed", r.PagesProcessed);
        w.WriteNumber("redact_annotations_applied", r.RedactAnnotationsApplied);
        w.WriteNumber("annotations_removed", r.AnnotationsRemoved);
        w.WriteNumber("fields_cleared", r.FieldsCleared);
        w.WriteNumber("alternate_texts_removed", r.AlternateTextsRemoved);
        w.WriteNumber("metadata_cleared", r.MetadataCleared);
        w.WriteBoolean("signatures_invalidated", r.SignaturesInvalidated);
        w.WriteStartArray("warnings");
        foreach (string s in r.Warnings)
        {
            w.WriteStringValue(s);
        }

        w.WriteEndArray();
        w.WriteEndObject();
    }

    /// <summary>A stand-in for a JPEG decoder with a format of the kit's own: three bytes (width, height,
    /// components) and then the 8-bit samples, so the case controls every sample the library blanks.</summary>
    private sealed class KitRawDecoder : IPdfImageDecoder
    {
        public PdfDecodedImage Decode(in PdfImageDecodeRequest request, CancellationToken cancellationToken)
        {
            ReadOnlyMemory<byte> d = request.Data;
            byte[] b = d.ToArray();
            int w = b[0], h = b[1], c = b[2];
            return new PdfDecodedImage(w, h, c, 8, b.AsMemory(3, w * h * c));
        }
    }
}
