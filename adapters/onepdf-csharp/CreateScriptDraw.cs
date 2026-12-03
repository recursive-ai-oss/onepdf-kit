using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

internal sealed partial class CreateScript
{
    /// <summary>One builder session: a target (page, new form, or the streaming writer's open page), calls, commit.</summary>
    private void Draw(JsonElement s, Utf8JsonWriter w)
    {
        PdfContentBuilder b;
        PdfPageContentBuilder? pb = null;
        PdfFormContentBuilder? fb = null;
        JsonElement t = s.GetProperty("target");
        if (Has(t, "page"))
        {
            PdfPage page = DocOf(t).Pages[Int(t, "page")];
            pb = page.BeginContent(Enum(t, "placement", PdfContentPlacement.Overlay));
            b = pb;
        }
        else if (Has(t, "form"))
        {
            fb = DocOf(t).BeginForm(Rect(t.GetProperty("form")));
            b = fb;
            if (Has(t, "group"))
            {
                fb.SetTransparencyGroup(Bool(t.GetProperty("group"), "isolated", false), Bool(t.GetProperty("group"), "knockout", false));
            }
        }
        else if (Has(t, "writer_form"))
        {
            JsonElement wf = t.GetProperty("writer_form");
            fb = wf.ValueKind == JsonValueKind.String ? _writer!.BeginForm(Var<PdfFormXObject>(wf.GetString()!)) : _writer!.BeginForm(Rect(wf));
            b = fb;
        }
        else if (Has(t, "writer_page"))
        {
            b = _page ?? throw new InvalidOperationException("no open page");
        }
        else
        {
            throw new ArgumentException("target");
        }

        try
        {
            w.WriteStartArray("results");
            try
            {
                foreach (JsonElement c in s.GetProperty("calls").EnumerateArray())
                {
                    Call(b, c, w);
                }
            }
            finally
            {
                w.WriteEndArray();
            }

            if (Bool(s, "commit", true))
            {
                if (pb != null)
                {
                    pb.Commit();
                }
                else if (fb != null)
                {
                    PdfFormXObject f = fb.Commit();
                    Store(s, f);
                    w.WriteString("form", $"{f.Reference.Number}");
                    w.WriteStartArray("bbox");
                    w.WriteNumberValue(f.BoundingBox.Left);
                    w.WriteNumberValue(f.BoundingBox.Bottom);
                    w.WriteNumberValue(f.BoundingBox.Right);
                    w.WriteNumberValue(f.BoundingBox.Top);
                    w.WriteEndArray();
                    w.WriteBoolean("form_document_is_main", _docs.TryGetValue("main", out PdfDocument? md) && ReferenceEquals(f.Document, md));
                }
                else if (b is PdfStreamPageBuilder sp)
                {
                    sp.Commit();
                    _lastPage = sp;
                    _page = null;
                }
            }

            w.WriteBoolean("closed", b.IsClosed);
        }
        finally
        {
            if (pb != null || fb != null)
            {
                b.Dispose();
            }
        }
    }

    private void Call(PdfContentBuilder b, JsonElement c, Utf8JsonWriter w)
    {
        string op = Str(c, "op");
        double[] a = Has(c, "a") ? Nums(c.GetProperty("a")) : Array.Empty<double>();
        bool eo = Bool(c, "even_odd", false);
        switch (op)
        {
            case "move_to": b.MoveTo(a[0], a[1]); break;
            case "line_to": b.LineTo(a[0], a[1]); break;
            case "curve_to": b.CurveTo(a[0], a[1], a[2], a[3], a[4], a[5]); break;
            case "close_path": b.ClosePath(); break;
            case "rect": b.Rectangle(a[0], a[1], a[2], a[3]); break;
            case "ellipse": b.Ellipse(a[0], a[1], a[2], a[3]); break;
            case "end_path": b.EndPath(); break;
            case "fill": b.Fill(eo); break;
            case "stroke": b.Stroke(); break;
            case "fill_stroke": b.FillAndStroke(eo); break;
            case "clip": b.Clip(eo); break;
            case "fill_gray": b.SetFillGray(a[0]); break;
            case "fill_rgb": b.SetFillRgb(a[0], a[1], a[2]); break;
            case "fill_cmyk": b.SetFillCmyk(a[0], a[1], a[2], a[3]); break;
            case "stroke_gray": b.SetStrokeGray(a[0]); break;
            case "stroke_rgb": b.SetStrokeRgb(a[0], a[1], a[2]); break;
            case "stroke_cmyk": b.SetStrokeCmyk(a[0], a[1], a[2], a[3]); break;
            case "fill_registration": b.SetFillRegistration(); break;
            case "stroke_registration": b.SetStrokeRegistration(); break;
            case "line_width": b.SetLineWidth(a[0]); break;
            case "line_cap": b.SetLineCap(Enum(c, "mode", PdfLineCap.Butt)); break;
            case "line_join": b.SetLineJoin(Enum(c, "mode", PdfLineJoin.Miter)); break;
            case "miter_limit": b.SetMiterLimit(a[0]); break;
            case "dash": b.SetDash(Nums(c.GetProperty("lengths")), Has(c, "phase") ? Dbl(c, "phase") : 0); break;
            case "save": b.Save(); break;
            case "restore": b.Restore(); break;
            case "transform": b.Transform(a[0], a[1], a[2], a[3], a[4], a[5]); break;
            case "translate": b.Translate(a[0], a[1]); break;
            case "rotate": b.Rotate(a[0]); break;
            case "scale": b.Scale(a[0], a[1]); break;
            case "opacity": b.SetOpacity(a[0]); break;
            case "fill_opacity": b.SetFillOpacity(a[0]); break;
            case "stroke_opacity": b.SetStrokeOpacity(a[0]); break;
            case "blend": b.SetBlendMode(Enum(c, "mode", PdfBlendMode.Normal)); break;
            case "soft_mask": b.SetSoftMask(VarOf<PdfFormXObject>(c, "form"), Enum(c, "kind", PdfSoftMaskKind.Alpha)); break;
            case "clear_soft_mask": b.ClearSoftMask(); break;
            case "font": b.SetFont(VarOf<PdfCreatedFont>(c, "var"), Dbl(c, "size")); break;
            case "char_spacing": b.SetCharacterSpacing(a[0]); break;
            case "word_spacing": b.SetWordSpacing(a[0]); break;
            case "render_mode": b.SetTextRenderMode(Enum(c, "mode", PdfTextRenderMode.Fill)); break;
            case "draw_text":
                if (a.Length == 6)
                {
                    b.DrawText(Str(c, "text"), a[0], a[1], a[2], a[3], a[4], a[5]);
                }
                else
                {
                    b.DrawText(Str(c, "text"), a[0], a[1]);
                }

                break;
            case "draw_text_aligned": b.DrawTextAligned(Str(c, "text"), a[0], a[1], a[2], Enum(c, "align", PdfTextAlignment.Left)); break;
            case "draw_text_box":
                w.WriteStringValue(b.DrawTextBox(Str(c, "text"), a[0], a[1], a[2], a[3], Enum(c, "align", PdfTextAlignment.Left), Has(c, "line_spacing") ? Dbl(c, "line_spacing") : 1.2));
                return;
            case "wrap_text":
                w.WriteStartArray();
                foreach (string line in b.WrapText(Str(c, "text"), a[0]))
                {
                    w.WriteStringValue(line);
                }

                w.WriteEndArray();
                return;
            case "measure_text": w.WriteNumberValue(b.MeasureText(Str(c, "text"))); return;
            case "glyph_run":
            {
                PdfShapedGlyph[] g = c.GetProperty("glyphs").EnumerateArray().Select(x => new PdfShapedGlyph(Int(x, "gid"), Int(x, "cluster"), Dbl(x, "advance"),
                    Has(x, "dx") ? Dbl(x, "dx") : 0, Has(x, "dy") ? Dbl(x, "dy") : 0)).ToArray();
                w.WriteNumberValue(b.DrawGlyphRun(a[0], a[1], g, Str(c, "text")));
                return;
            }

            case "begin_mc":
                if (Has(c, "mcid")) { b.BeginMarkedContent(Str(c, "tag"), Int(c, "mcid")); } else { b.BeginMarkedContent(Str(c, "tag")); }
                break;
            case "end_mc": b.EndMarkedContent(); break;
            case "artifact":
                b.BeginArtifact(Enum(c, "type", PdfArtifactType.None), Enum(c, "subtype", PdfArtifactSubtype.None), Has(c, "bbox") ? Rect(c.GetProperty("bbox")) : null);
                break;
            case "span":
                b.BeginSpan(Has(c, "actual") ? Str(c, "actual") : null!, Has(c, "alt") ? Str(c, "alt") : null!, Has(c, "lang") ? Str(c, "lang") : null!, Has(c, "expansion") ? Str(c, "expansion") : null!);
                break;
            case "draw_form":
                if (Has(c, "var")) { b.DrawForm(VarOf<PdfFormXObject>(c, "var")); }
                else
                {
                    JsonElement x = c.GetProperty("existing");
                    b.DrawForm(DocOf(c).Pages[Int(x, "page")].Resources.GetDictionary("XObject")!.GetStream(Str(x, "name"))!);
                }

                break;
            case "draw_image":
                if (_vars.TryGetValue(Str(c, "var"), out object? iv) && iv is PdfImage ex) { b.DrawImage(ex, a[0], a[1], a[2], a[3]); }
                else { b.DrawImage(VarOf<PdfCreatedImage>(c, "var"), a[0], a[1], a[2], a[3]); }

                break;
            case "fill_rectangle": b.FillRectangle(a[0], a[1], a[2], a[3], VarOf<PdfGradient>(c, "var")); break;
            case "paint_gradient": b.PaintGradient(VarOf<PdfGradient>(c, "var")); break;
            case "query":
                switch (Str(c, "what"))
                {
                    case "is_closed": w.WriteBooleanValue(b.IsClosed); return;
                    case "mc_depth": w.WriteNumberValue(b.MarkedContentDepth); return;
                    case "font_size": w.WriteNumberValue(b.FontSize); return;
                    case "font_base": w.WriteStringValue(b.Font?.BaseFontName); return;
                    case "document_is_main": w.WriteBooleanValue(ReferenceEquals(b.Document, Main)); return;
                    case "dispose": b.Dispose(); w.WriteBooleanValue(b.IsClosed); return;
                    default: throw new ArgumentException("query");
                }

            default:
                throw new ArgumentException("unknown call " + op);
        }

        w.WriteNullValue();
    }

    // ---- the streaming writer ---------------------------------------------------------------------------

    private bool WriterStep(string op, JsonElement s, Utf8JsonWriter w)
    {
        switch (op)
        {
            case "begin_page":
                _page = _writer!.BeginPage(Dbl(s, "width"), Dbl(s, "height"), Has(s, "rotate") ? Int(s, "rotate") : 0);
                w.WriteNumber("index", _page.PageIndex);
                break;
            case "begin_print_page":
            {
                PdfPrinterMarks? marks = Has(s, "marks")
                    ? new PdfPrinterMarks { CropMarks = Bool(s.GetProperty("marks"), "crop", true), RegistrationMarks = Bool(s.GetProperty("marks"), "registration", false) }
                    : null;
                double trimW = Dbl(s, "trim_width");
                double trimH = Dbl(s, "trim_height");
                int rot = Has(s, "rotate") ? Int(s, "rotate") : 0;
                if (marks != null)
                {
                    _page = _writer!.BeginPrintPage(trimW, trimH, Dbl(s, "bleed"), Has(s, "slug") ? Dbl(s, "slug") : 0, rot, marks);
                }
                else if (Has(s, "slug"))
                {
                    _page = _writer!.BeginPrintPage(trimW, trimH, Dbl(s, "bleed"), Dbl(s, "slug"), rot);
                }
                else if (Has(s, "bleed_margins"))
                {
                    double[] m = Nums(s.GetProperty("bleed_margins"));
                    double[] sl = Has(s, "slug_margins") ? Nums(s.GetProperty("slug_margins")) : new double[] { 0, 0, 0, 0 };
                    _page = _writer!.BeginPrintPage(trimW, trimH, new PdfPrintMargins(m[0], m[1], m[2], m[3]), new PdfPrintMargins(sl[0], sl[1], sl[2], sl[3]), rot, null!);
                }
                else
                {
                    _page = _writer!.BeginPrintPage(trimW, trimH, Dbl(s, "bleed"), rot);
                }

                w.WriteNumber("index", _page.PageIndex);
                break;
            }

            case "page_box":
                foreach (JsonProperty p in s.EnumerateObject().Where(p => p.Name is "crop" or "trim" or "bleed" or "art"))
                {
                    PdfRectangle r = Rect(p.Value);
                    switch (p.Name)
                    {
                        case "crop": _page!.SetCropBox(r); break;
                        case "trim": _page!.SetTrimBox(r); break;
                        case "bleed": _page!.SetBleedBox(r); break;
                        case "art": _page!.SetArtBox(r); break;
                    }
                }

                if (Has(s, "user_unit")) { _page!.SetUserUnit(Dbl(s, "user_unit")); }
                if (Has(s, "box_color"))
                {
                    JsonElement bc = s.GetProperty("box_color");
                    double[] rgb = Nums(bc.GetProperty("rgb"));
                    _page!.SetBoxColorInfo(Enum(bc, "box", PdfPageBox.TrimBox), new PdfBoxColorInfo { Red = rgb[0], Green = rgb[1], Blue = rgb[2], LineWidth = Has(bc, "width") ? Dbl(bc, "width") : 1 });
                }

                break;
            case "page_link":
                if (Has(s, "destination"))
                {
                    _page!.AddLinkToDestination(Rect(s.GetProperty("area")), Str(s, "destination"), Has(s, "element") ? VarOf<PdfStructureElement>(s, "element") : null!, Has(s, "description") ? Str(s, "description") : null!);
                }
                else
                {
                    _page!.AddLink(Rect(s.GetProperty("area")), Str(s, "uri"), Has(s, "element") ? VarOf<PdfStructureElement>(s, "element") : null!, Has(s, "description") ? Str(s, "description") : null!);
                }

                break;
            case "tagged_content":
                w.WriteNumber("mcid", _page!.BeginTaggedContent(VarOf<PdfStructureElement>(s, "element"), Has(s, "tag") ? Str(s, "tag") : null!));
                break;
            case "reserve_form":
                Store(s, _writer!.ReserveForm(Rect(s.GetProperty("bbox"))));
                break;
            case "bookmark":
                _writer!.AddBookmark(Str(s, "title"), Int(s, "level"), Int(s, "page"), Has(s, "top") ? Dbl(s, "top") : 0);
                break;
            case "named_dest":
                _writer!.AddNamedDestination(Str(s, "name"), Int(s, "page"), Has(s, "top") ? Dbl(s, "top") : 0);
                break;
            case "label_range":
                _writer!.AddPageLabelRange(Int(s, "page"), Enum(s, "style", PdfPageLabelStyle.Arabic), Has(s, "prefix") ? Str(s, "prefix") : null!, Has(s, "start") ? Int(s, "start") : 1);
                break;
            case "begin_struct":
            {
                JsonElement o = Has(s, "options") ? s.GetProperty("options") : default;
                var opt = new PdfStructureElementOptions
                {
                    Id = Has(o, "id") ? Str(o, "id") : null!,
                    Title = Has(o, "title") ? Str(o, "title") : null!,
                    ActualText = Has(o, "actual_text") ? Str(o, "actual_text") : null!,
                    AlternateText = Has(o, "alt") ? Str(o, "alt") : null!,
                    Language = Has(o, "lang") ? Str(o, "lang") : null!,
                    Expansion = Has(o, "expansion") ? Str(o, "expansion") : null!,
                    Attributes = Has(o, "attributes") ? StructAttributes(o.GetProperty("attributes")) : null!,
                };
                PdfStructureElement e = Has(s, "parent")
                    ? _writer!.BeginStructureElement(VarOf<PdfStructureElement>(s, "parent"), Str(s, "type"), opt)
                    : _writer!.BeginStructureElement(Str(s, "type"), opt);
                Store(s, e);
                break;
            }

            case "end_struct":
                if (Has(s, "element")) { _writer!.EndStructureElement(VarOf<PdfStructureElement>(s, "element")); } else { _writer!.EndStructureElement(); }
                break;
            case "current_struct":
                w.WriteString("type", _writer!.CurrentStructureElement?.Type);
                break;
            case "map_role": _writer!.MapRole(Str(s, "custom"), Str(s, "standard")); break;
            case "set_bookmark_element": _writer!.SetBookmarkElement(Int(s, "index"), VarOf<PdfStructureElement>(s, "element")); break;
            case "set_dest_element": _writer!.SetDestinationElement(Str(s, "name"), VarOf<PdfStructureElement>(s, "element")); break;
            case "finish":
                _writer!.Finish();
                _finished = true;
                break;
            case "writer_state":
                w.WriteNumber("bytes_written", _writer!.BytesWritten);
                w.WriteNumber("page_count", _writer.PageCount);
                w.WriteNumber("bookmark_count", _writer.BookmarkCount);
                w.WriteNumber("stream_length", _writerOut!.Length);
                WriteDiagnostics(w, _writer.Diagnostics);
                break;
            case "dispose_writer": _writer!.Dispose(); break;
            case "left_open":
                _writer!.Finish();
                _finished = true;
                _writer.Dispose();
                w.WriteBoolean("stream_open", _writerOut!.CanWrite);
                break;
            default:
                return false;
        }

        return true;
    }

    private static PdfDictionary StructAttributes(JsonElement a) => Str(a, "kind") switch
    {
        "table_header" => PdfStructureAttributes.TableHeader(Str(a, "scope"), Has(a, "col_span") ? Int(a, "col_span") : 1, Has(a, "row_span") ? Int(a, "row_span") : 1),
        "table" => PdfStructureAttributes.Table(Has(a, "col_span") ? Int(a, "col_span") : 1, Has(a, "row_span") ? Int(a, "row_span") : 1),
        "list" => PdfStructureAttributes.List(Str(a, "numbering")),
        _ => throw new ArgumentException("attributes"),
    };
}
