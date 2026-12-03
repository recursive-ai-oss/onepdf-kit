using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`model`: open the file and report one view of its document model in the canonical form of
/// docs/suite-model.md. The view is named by <c>args.view</c>; every view is read through the library's public
/// document model, nothing is derived from the objects by the adapter.</summary>
internal sealed class ModelOperation : IOperation
{
    private const int MaxDepth = 64;

    public string Name => "model";

    public IEnumerable<string> Capabilities => Array.Empty<string>();

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        string view = args.GetProperty("view").GetString() ?? "";
        if (view == "rect")
        {
            Rect(args, w);
            return;
        }

        if (view == "library")
        {
            w.WriteString("name", Library.Name);
            return;
        }

        if (view == "date")
        {
            // PdfDate.TryParse needs no document: the request lists the strings to parse.
            w.WriteStartArray("results");
            foreach (JsonElement v in args.GetProperty("values").EnumerateArray())
            {
                if (PdfDate.TryParse(v.GetString() ?? "", out DateTimeOffset d))
                {
                    w.WriteStringValue(d.UtcDateTime.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", CultureInfo.InvariantCulture));
                }
                else
                {
                    w.WriteNullValue();
                }
            }

            w.WriteEndArray();
            return;
        }

        var options = new PdfOpenOptions();
        if (args.TryGetProperty("open", out JsonElement open))
        {
            options = new PdfOpenOptions
            {
                Strict = open.TryGetProperty("strict", out JsonElement st) && st.GetBoolean(),
                Password = open.TryGetProperty("password", out JsonElement pw) ? pw.GetString() : null,
            };
        }

        using PdfDocument doc = PdfDocument.Open(req.Input, options);
        switch (view)
        {
            case "pages": Pages(doc, args, w); break;
            case "catalog": Catalog(doc, w); break;
            case "info": Info(doc, w); break;
            case "xmp": Xmp(doc, w); break;
            case "labels": Labels(doc, w); break;
            case "outline": Outline(doc, w); break;
            case "named": Named(doc, args, w); break;
            case "annotations": Annotations(doc, args, w); break;
            case "embedded": Embedded(doc, w); break;
            case "javascript": JavaScript(doc, w); break;
            case "ocg": Ocg(doc, w); break;
            case "viewerprefs": ViewerPrefs(doc, w); break;
            case "form": Form(doc, args, w); break;
            default: throw new UnsupportedCase("view " + view);
        }
    }

    // -- small writers ------------------------------------------------------------------------------------

    private static void Str(Utf8JsonWriter w, string name, string? v)
    {
        if (v is not null)
        {
            w.WriteString(name, v);
        }
    }

    private static void Date(Utf8JsonWriter w, string name, DateTimeOffset? d)
    {
        if (d is { } v)
        {
            w.WriteString(name, v.UtcDateTime.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", CultureInfo.InvariantCulture));
        }
    }

    private static void Nums(Utf8JsonWriter w, string name, IEnumerable<double>? v)
    {
        if (v is null)
        {
            return;
        }

        w.WriteStartArray(name);
        foreach (double d in v)
        {
            w.WriteNumberValue(d);
        }

        w.WriteEndArray();
    }

    private static void Strs(Utf8JsonWriter w, string name, IEnumerable<string>? v)
    {
        if (v is null)
        {
            return;
        }

        w.WriteStartArray(name);
        foreach (string s in v)
        {
            w.WriteStringValue(s);
        }

        w.WriteEndArray();
    }

    private static void RectValue(Utf8JsonWriter w, string name, PdfRectangle r) =>
        Nums(w, name, new[] { r.Left, r.Bottom, r.Right, r.Top });

    private static void Digest(Utf8JsonWriter w, string name, ReadOnlySpan<byte> data)
    {
        w.WriteStartObject(name);
        w.WriteNumber("length", data.Length);
        w.WriteString("sha256", Convert.ToHexStringLower(SHA256.HashData(data)));
        w.WriteEndObject();
    }

    private static void Stream(Utf8JsonWriter w, string name, PdfStream? s)
    {
        if (s is null)
        {
            return;
        }

        Digest(w, name, s.GetDecodedBytes(default).Span);
    }

    // -- rect ---------------------------------------------------------------------------------------------

    private static void Rect(JsonElement args, Utf8JsonWriter w)
    {
        var rects = new List<PdfRectangle>();
        foreach (JsonElement r in args.GetProperty("rects").EnumerateArray())
        {
            // PdfBounds.FromCorners accepts any two opposite corners; PdfRectangle keeps the corners as given.
            PdfBounds nb = PdfBounds.FromCorners(r[0].GetDouble(), r[1].GetDouble(), r[2].GetDouble(), r[3].GetDouble());
            rects.Add(new PdfRectangle(nb.Left, nb.Bottom, nb.Right, nb.Top));
        }

        w.WriteStartArray("rects");
        foreach (PdfRectangle r in rects)
        {
            w.WriteStartObject();
            RectValue(w, "rect", r);
            w.WriteNumber("width", r.Width);
            w.WriteNumber("height", r.Height);
            w.WriteBoolean("empty", r.IsEmpty);
            var b = PdfBounds.FromCorners(r.Left, r.Bottom, r.Right, r.Top);
            Nums(w, "bounds", new[] { b.Left, b.Bottom, b.Right, b.Top });
            w.WriteBoolean("finite", b.IsFinite);
            if (args.TryGetProperty("inflate", out JsonElement inf))
            {
                PdfBounds g = b.Inflate(inf.GetDouble());
                Nums(w, "inflated", new[] { g.Left, g.Bottom, g.Right, g.Top });
            }

            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteBoolean("unbounded_is_finite", PdfBounds.Unbounded.IsFinite);
        w.WriteStartArray("pairs");
        foreach (JsonElement p in args.GetProperty("pairs").EnumerateArray())
        {
            PdfRectangle a = rects[p[0].GetInt32()], c = rects[p[1].GetInt32()];
            w.WriteStartObject();
            if (a.Intersect(c) is { } i)
            {
                RectValue(w, "intersection", i);
            }

            var ba = PdfBounds.FromCorners(a.Left, a.Bottom, a.Right, a.Top);
            var bc = PdfBounds.FromCorners(c.Left, c.Bottom, c.Right, c.Top);
            w.WriteBoolean("intersects", ba.Intersects(bc));
            PdfBounds u = ba.Union(bc);
            Nums(w, "union", new[] { u.Left, u.Bottom, u.Right, u.Top });
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    // -- pages --------------------------------------------------------------------------------------------

    private static readonly (string Key, PdfPageBox Box)[] Boxes =
    {
        ("crop", PdfPageBox.CropBox), ("media", PdfPageBox.MediaBox), ("bleed", PdfPageBox.BleedBox),
        ("trim", PdfPageBox.TrimBox), ("art", PdfPageBox.ArtBox),
    };

    private static void Pages(PdfDocument doc, JsonElement args, Utf8JsonWriter w)
    {
        w.WriteNumber("count", doc.PageCount);
        w.WriteNumber("collection_count", doc.Pages.Count);
        bool display = args.TryGetProperty("display", out JsonElement dj) && dj.GetBoolean();
        bool boxcolor = args.TryGetProperty("boxcolor", out JsonElement bj) && bj.GetBoolean();
        w.WriteStartArray("pages");
        for (int i = 0; i < doc.Pages.Count; i++)
        {
            PdfPage p = doc.Pages[i];
            w.WriteStartObject();
            w.WriteNumber("index", p.Index);
            w.WriteNumber("object", p.Dictionary.Reference?.Number ?? -1);
            w.WriteNumber("index_of", doc.Pages.IndexOfObject(p.Dictionary.Reference?.Number ?? -1));
            RectValue(w, "media", p.MediaBox);
            RectValue(w, "crop", p.CropBox);
            RectValue(w, "bleed", p.BleedBox);
            RectValue(w, "trim", p.TrimBox);
            RectValue(w, "art", p.ArtBox);
            foreach (var (key, box) in Boxes)
            {
                RectValue(w, "get_" + key, p.GetBox(box));
            }

            w.WriteStartObject("explicit");
            foreach (var (key, box) in Boxes)
            {
                w.WriteBoolean(key, p.HasExplicitBox(box));
            }

            w.WriteEndObject();
            w.WriteNumber("rotate", p.Rotate);
            w.WriteNumber("user_unit", p.UserUnit);
            w.WritePropertyName("resources");
            if (p.Resources is { } res)
            {
                Canonical.DictBody(w, res);
            }
            else
            {
                w.WriteNullValue();
            }

            w.WriteStartArray("contents");
            foreach (PdfStream s in p.ContentStreams)
            {
                w.WriteStartObject();
                var d = s.GetDecodedBytes(default).Span;
                w.WriteNumber("length", d.Length);
                w.WriteString("sha256", Convert.ToHexStringLower(SHA256.HashData(d)));
                w.WriteEndObject();
            }

            w.WriteEndArray();
            if (display)
            {
                w.WriteStartObject("display");
                foreach (var (key, box) in Boxes)
                {
                    foreach (bool rot in new[] { false, true })
                    {
                        foreach (bool uu in new[] { false, true })
                        {
                            PdfPageSize s = p.GetDisplaySize(box, rot, uu);
                            w.WriteStartObject($"{key}/{(rot ? "rotate" : "plain")}/{(uu ? "unit" : "plain")}");
                            w.WriteNumber("width", s.Width);
                            w.WriteNumber("height", s.Height);
                            w.WriteNumber("width_in", s.WidthInches);
                            w.WriteNumber("height_in", s.HeightInches);
                            w.WriteNumber("width_mm", s.WidthMillimeters);
                            w.WriteNumber("height_mm", s.HeightMillimeters);
                            w.WriteEndObject();
                        }
                    }
                }

                w.WriteEndObject();
            }

            if (boxcolor)
            {
                w.WriteStartObject("box_color");
                foreach (var (key, box) in Boxes)
                {
                    if (box == PdfPageBox.MediaBox)
                    {
                        continue;
                    }

                    PdfBoxColorInfo? c = p.GetBoxColorInfo(box);
                    w.WritePropertyName(key);
                    if (c is null)
                    {
                        w.WriteNullValue();
                        continue;
                    }

                    w.WriteStartObject();
                    Nums(w, "color", new[] { c.Red, c.Green, c.Blue });
                    w.WriteNumber("line_width", c.LineWidth);
                    w.WriteString("style", c.Style == PdfBoxLineStyle.Dashed ? "dashed" : "solid");
                    Nums(w, "dash", c.Dash);
                    w.WriteEndObject();
                }

                w.WriteEndObject();
            }

            Str(w, "label", p.Label);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        if (args.TryGetProperty("lookup", out JsonElement lk))
        {
            w.WriteStartObject("lookup");
            foreach (JsonElement n in lk.EnumerateArray())
            {
                w.WriteNumber(n.GetInt32().ToString(CultureInfo.InvariantCulture), doc.Pages.IndexOfObject(n.GetInt32()));
            }

            w.WriteEndObject();
        }

        if (args.TryGetProperty("out_of_range", out JsonElement oor))
        {
            w.WriteStartObject("out_of_range");
            foreach (JsonElement n in oor.EnumerateArray())
            {
                bool threw = false;
                try
                {
                    _ = doc.Pages[n.GetInt32()];
                }
                catch (ArgumentOutOfRangeException)
                {
                    threw = true;
                }

                w.WriteBoolean(n.GetInt32().ToString(CultureInfo.InvariantCulture), threw);
            }

            w.WriteEndObject();
        }
    }

    // -- catalog, info, xmp -------------------------------------------------------------------------------

    private static void Catalog(PdfDocument doc, Utf8JsonWriter w)
    {
        Str(w, "language", doc.Language);
        w.WriteBoolean("tagged", doc.IsTagged);
        w.WriteBoolean("redacted", doc.IsRedacted);
        w.WriteBoolean("structure_tree_root", doc.StructureTreeRoot is not null);
        if (doc.StructureTreeRoot is { } s)
        {
            w.WritePropertyName("structure_tree_root_dict");
            Canonical.DictBody(w, s);
        }

        w.WritePropertyName("catalog");
        Canonical.DictBody(w, doc.Catalog);
        w.WriteNumber("page_count", doc.PageCount);
    }

    private static void Info(PdfDocument doc, Utf8JsonWriter w)
    {
        DocumentInfo? i = doc.Info;
        w.WriteBoolean("present", i is not null);
        if (i is null)
        {
            return;
        }

        Str(w, "title", i.Title);
        Str(w, "author", i.Author);
        Str(w, "subject", i.Subject);
        Str(w, "keywords", i.Keywords);
        Str(w, "creator", i.Creator);
        Str(w, "producer", i.Producer);
        Str(w, "trapped", i.Trapped);
        Date(w, "creation_date", i.CreationDate);
        Date(w, "modification_date", i.ModificationDate);
        w.WriteStartObject("entries");
        foreach (var kv in i.Entries.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            w.WriteString(kv.Key, kv.Value);
        }

        w.WriteEndObject();
    }

    private static void Xmp(PdfDocument doc, Utf8JsonWriter w)
    {
        XmpMetadata? x = doc.Xmp;
        w.WriteBoolean("present", x is not null);
        if (x is null)
        {
            return;
        }

        w.WriteBoolean("well_formed", x.IsWellFormed);
        Str(w, "title", x.Title);
        Strs(w, "creators", x.Creators);
        Strs(w, "subjects", x.Subjects);
        Str(w, "description", x.Description);
        Str(w, "keywords", x.Keywords);
        Str(w, "producer", x.Producer);
        Str(w, "creator_tool", x.CreatorTool);
        Date(w, "create_date", x.CreateDate);
        Date(w, "modify_date", x.ModifyDate);
        Date(w, "metadata_date", x.MetadataDate);
        if (x.PdfAPart is { } a) { w.WriteNumber("pdfa_part", a); }
        Str(w, "pdfa_conformance", x.PdfAConformance);
        if (x.PdfUAPart is { } u) { w.WriteNumber("pdfua_part", u); }
        if (x.PdfUARevision is { } r) { w.WriteNumber("pdfua_revision", r); }
        Digest(w, "raw", x.RawBytes.Span);
    }

    // -- labels -------------------------------------------------------------------------------------------

    private static string StyleName(PdfPageLabelStyle s) => s switch
    {
        PdfPageLabelStyle.None => "none",
        PdfPageLabelStyle.Arabic => "D",
        PdfPageLabelStyle.UpperRoman => "R",
        PdfPageLabelStyle.LowerRoman => "r",
        PdfPageLabelStyle.UpperLetters => "A",
        PdfPageLabelStyle.LowerLetters => "a",
        _ => "?",
    };

    private static void Labels(PdfDocument doc, Utf8JsonWriter w)
    {
        PdfPageLabels? l = doc.PageLabels;
        w.WriteBoolean("present", l is not null);
        w.WriteStartArray("ranges");
        if (l is not null)
        {
            foreach (PdfPageLabelRange r in l.Ranges)
            {
                w.WriteStartObject();
                w.WriteNumber("first_page", r.FirstPage);
                w.WriteString("style", StyleName(r.Style));
                w.WriteString("prefix", r.Prefix ?? "");
                w.WriteNumber("start", r.Start);
                w.WriteEndObject();
            }
        }

        w.WriteEndArray();
        w.WriteStartArray("labels");
        for (int i = 0; i < doc.PageCount; i++)
        {
            string? s = l?.GetLabel(i);
            if (s is null)
            {
                w.WriteNullValue();
            }
            else
            {
                w.WriteStringValue(s);
            }
        }

        w.WriteEndArray();
        w.WriteStartArray("page_labels");
        for (int i = 0; i < doc.PageCount; i++)
        {
            string? s = doc.Pages[i].Label;
            if (s is null)
            {
                w.WriteNullValue();
            }
            else
            {
                w.WriteStringValue(s);
            }
        }

        w.WriteEndArray();
    }

    // -- destinations and actions -------------------------------------------------------------------------

    private static void Destination(Utf8JsonWriter w, string name, PdfDestination? d)
    {
        if (d is null)
        {
            return;
        }

        w.WriteStartObject(name);
        Str(w, "fit", d.FitType);
        Str(w, "name", d.Name);
        w.WriteNumber("page", d.PageIndex);
        w.WriteBoolean("remote", d.IsRemotePage);
        w.WriteBoolean("structure", d.IsStructureDestination);
        if (d.StructureElement?.Reference is { } se)
        {
            w.WriteNumber("structure_element", se.Number);
        }

        if (d.Left is { } l) { w.WriteNumber("left", l); }
        if (d.Bottom is { } b) { w.WriteNumber("bottom", b); }
        if (d.Right is { } r) { w.WriteNumber("right", r); }
        if (d.Top is { } t) { w.WriteNumber("top", t); }
        if (d.Zoom is { } z) { w.WriteNumber("zoom", z); }
        w.WriteEndObject();
    }

    private static void Outline(PdfDocument doc, Utf8JsonWriter w)
    {
        w.WriteStartArray("items");
        foreach (PdfOutlineItem it in doc.Outline)
        {
            OutlineItem(w, it, 0);
        }

        w.WriteEndArray();
    }

    private static void OutlineItem(Utf8JsonWriter w, PdfOutlineItem it, int depth)
    {
        w.WriteStartObject();
        Str(w, "title", it.Title);
        w.WriteBoolean("open", it.IsOpen);
        w.WriteBoolean("bold", it.IsBold);
        w.WriteBoolean("italic", it.IsItalic);
        Nums(w, "color", it.Color);
        Destination(w, "destination", it.Destination);
        if (it.Action is { } a)
        {
            ActionObject(w, "action", a, 0);
        }

        w.WriteStartArray("children");
        if (depth < MaxDepth)
        {
            foreach (PdfOutlineItem c in it.Children)
            {
                OutlineItem(w, c, depth + 1);
            }
        }

        w.WriteEndArray();
        w.WriteEndObject();
    }

    private static void ActionObject(Utf8JsonWriter w, string? name, PdfAction a, int depth)
    {
        if (name is null)
        {
            w.WriteStartObject();
        }
        else
        {
            w.WriteStartObject(name);
        }

        Str(w, "type", a.ActionType);
        Str(w, "uri", a.Uri);
        Str(w, "file", a.FileName);
        Str(w, "named", a.NamedAction);
        Str(w, "javascript", a.JavaScript);
        Destination(w, "destination", a.Destination);
        if (a.Next is { Count: > 0 } next && depth < MaxDepth)
        {
            w.WriteStartArray("next");
            foreach (PdfAction n in next)
            {
                ActionObject(w, null, n, depth + 1);
            }

            w.WriteEndArray();
        }

        w.WriteEndObject();
    }

    private static void Named(PdfDocument doc, JsonElement args, Utf8JsonWriter w)
    {
        Strs(w, "names", doc.NamedDestinationNames.OrderBy(n => n, StringComparer.Ordinal));
        w.WriteStartObject("resolved");
        if (args.TryGetProperty("resolve", out JsonElement rs))
        {
            foreach (JsonElement n in rs.EnumerateArray())
            {
                string name = n.GetString() ?? "";
                PdfDestination? d = doc.GetNamedDestination(name);
                if (d is null)
                {
                    w.WriteNull(name);
                }
                else
                {
                    Destination(w, name, d);
                }
            }
        }

        w.WriteEndObject();
    }

    // -- annotations --------------------------------------------------------------------------------------

    private static void Annotation(Utf8JsonWriter w, PdfAnnotation a)
    {
        w.WriteStartObject();
        w.WriteNumber("object", a.Dictionary.Reference?.Number ?? -1);
        Str(w, "subtype", a.Subtype);
        RectValue(w, "rect", a.Rect);
        Str(w, "contents", a.Contents);
        Str(w, "title", a.Title);
        Str(w, "name", a.Name);
        Nums(w, "color", a.Color);
        w.WriteNumber("flags", (int)a.Flags);
        Date(w, "modified", a.ModifiedDate);
        Nums(w, "quad_points", a.QuadPoints);
        if (a.Popup?.Reference is { } pr)
        {
            w.WriteNumber("popup", pr.Number);
        }

        w.WriteNumber("page", a.Page?.Index ?? -1);
        w.WriteBoolean("has_appearance", a.HasAppearance);
        w.WriteStartObject("appearance");
        foreach (var (key, kind) in new[] { ("normal", PdfAppearanceKind.Normal), ("rollover", PdfAppearanceKind.Rollover), ("down", PdfAppearanceKind.Down) })
        {
            Stream(w, key, a.GetAppearanceStream(kind));
        }

        w.WriteEndObject();
        Str(w, "uri", a.Uri);
        Destination(w, "destination", a.Destination);
        if (a.Action is { } act)
        {
            ActionObject(w, "action", act, 0);
        }

        if (a.AttachedFile is { } f)
        {
            w.WriteStartObject("attached_file");
            EmbeddedFile(w, f);
            w.WriteEndObject();
        }

        w.WriteEndObject();
    }

    private static void Annotations(PdfDocument doc, JsonElement args, Utf8JsonWriter w)
    {
        w.WriteStartArray("pages");
        for (int i = 0; i < doc.Pages.Count; i++)
        {
            PdfPage p = doc.Pages[i];
            w.WriteStartObject();
            w.WriteNumber("index", i);
            w.WriteStartArray("annotations");
            foreach (PdfAnnotation a in p.Annotations)
            {
                Annotation(w, a);
            }

            w.WriteEndArray();
            w.WriteStartArray("links");
            foreach (PdfAnnotation a in p.Links)
            {
                Annotation(w, a);
            }

            w.WriteEndArray();
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    // -- embedded files, javascript, optional content, viewer preferences ----------------------------------

    private static void EmbeddedFile(Utf8JsonWriter w, PdfEmbeddedFile f)
    {
        Str(w, "name", f.Name);
        Str(w, "description", f.Description);
        Str(w, "mime_type", f.MimeType);
        if (f.Size is { } s) { w.WriteNumber("size", s); }
        if (f.CheckSum is { } c) { w.WriteString("checksum", Convert.ToHexStringLower(c.Span)); }
        Date(w, "created", f.CreationDate);
        Date(w, "modified", f.ModificationDate);
        Str(w, "relationship", f.Relationship);
        w.WriteNumber("page", f.PageIndex);
        w.WriteBoolean("has_content", f.HasContent);
        if (f.HasContent)
        {
            Digest(w, "content", f.ReadContent(default).Span);
        }
    }

    private static void Embedded(PdfDocument doc, Utf8JsonWriter w)
    {
        w.WriteStartArray("files");
        foreach (PdfEmbeddedFile f in doc.EmbeddedFiles)
        {
            w.WriteStartObject();
            EmbeddedFile(w, f);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteStartArray("all");
        foreach (PdfEmbeddedFile f in doc.GetAllEmbeddedFiles(default))
        {
            w.WriteStartObject();
            EmbeddedFile(w, f);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static void JavaScript(PdfDocument doc, Utf8JsonWriter w)
    {
        w.WriteStartArray("scripts");
        foreach (PdfJavaScript j in doc.JavaScript)
        {
            w.WriteStartObject();
            Str(w, "name", j.Name);
            Str(w, "script", j.Script);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static void Ocg(PdfDocument doc, Utf8JsonWriter w)
    {
        w.WriteStartArray("groups");
        foreach (PdfOptionalContentGroup g in doc.OptionalContentGroups)
        {
            w.WriteStartObject();
            w.WriteNumber("object", g.Dictionary.Reference?.Number ?? -1);
            Str(w, "name", g.Name);
            w.WriteBoolean("visible", g.IsVisibleByDefault);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static void ViewerPrefs(PdfDocument doc, Utf8JsonWriter w)
    {
        PdfViewerPreferences? v = doc.ViewerPreferences;
        w.WriteBoolean("present", v is not null);
        if (v is null)
        {
            return;
        }

        void B(string n, bool? x) { if (x is { } b) { w.WriteBoolean(n, b); } }
        void Box(string n, PdfViewerBox? x) { if (x is { } b) { w.WriteString(n, b.ToString()); } }
        B("center_window", v.CenterWindow);
        B("fit_window", v.FitWindow);
        B("hide_menubar", v.HideMenubar);
        B("hide_toolbar", v.HideToolbar);
        B("hide_window_ui", v.HideWindowUI);
        B("display_doc_title", v.DisplayDocTitle);
        B("pick_tray_by_pdf_size", v.PickTrayByPdfSize);
        if (v.PrintScaling is { } ps) { w.WriteString("print_scaling", ps.ToString()); }
        if (v.Duplex is { } du) { w.WriteString("duplex", du.ToString()); }
        if (v.NumCopies is { } nc) { w.WriteNumber("num_copies", nc); }
        if (v.PrintPageRange is { } rg)
        {
            w.WriteStartArray("print_page_range");
            foreach (PdfPrintPageRange r in rg)
            {
                w.WriteStartArray();
                w.WriteNumberValue(r.FirstPage);
                w.WriteNumberValue(r.LastPage);
                w.WriteEndArray();
            }

            w.WriteEndArray();
        }

        Box("print_area", v.PrintArea);
        Box("print_clip", v.PrintClip);
        Box("view_area", v.ViewArea);
        Box("view_clip", v.ViewClip);
        w.WritePropertyName("dictionary");
        if (v.Dictionary is { } vd) { Canonical.DictBody(w, vd); } else { w.WriteNullValue(); }
    }

    // -- form ---------------------------------------------------------------------------------------------

    private static void Form(PdfDocument doc, JsonElement args, Utf8JsonWriter w)
    {
        PdfAcroForm? f = doc.Form;
        w.WriteBoolean("present", f is not null);
        if (f is null)
        {
            return;
        }

        w.WriteBoolean("need_appearances", f.NeedAppearances);
        w.WriteNumber("signature_flags", f.SignatureFlags);
        w.WriteBoolean("has_xfa", f.HasXfa);
        if (f.GetXfaXml(default) is { } xfa)
        {
            Digest(w, "xfa", xfa.Span);
        }

        w.WriteStartArray("fields");
        foreach (PdfFormField fl in f.Fields)
        {
            Field(w, fl, 0);
        }

        w.WriteEndArray();
        Strs(w, "all", f.AllFields.Select(x => x.FullName ?? ""));
        Strs(w, "terminal", f.TerminalFields.Select(x => x.FullName ?? ""));
        if (args.TryGetProperty("find", out JsonElement fd))
        {
            w.WriteStartObject("find");
            foreach (JsonElement n in fd.EnumerateArray())
            {
                string name = n.GetString() ?? "";
                PdfFormField? found = f.FindField(name);
                if (found is null)
                {
                    w.WriteNull(name);
                }
                else
                {
                    w.WriteString(name, found.FullName);
                }
            }

            w.WriteEndObject();
        }
    }

    private static string KindName(PdfFieldKind k) => k switch
    {
        PdfFieldKind.Text => "text",
        PdfFieldKind.CheckBox => "checkbox",
        PdfFieldKind.RadioButton => "radio",
        PdfFieldKind.PushButton => "pushbutton",
        PdfFieldKind.ComboBox => "combo",
        PdfFieldKind.ListBox => "list",
        PdfFieldKind.Signature => "signature",
        _ => "unknown",
    };

    private static void Field(Utf8JsonWriter w, PdfFormField f, int depth)
    {
        w.WriteStartObject();
        w.WriteNumber("object", f.Dictionary.Reference?.Number ?? -1);
        Str(w, "partial_name", f.PartialName);
        Str(w, "full_name", f.FullName);
        w.WriteString("kind", KindName(f.Kind));
        Str(w, "value", f.Value);
        Strs(w, "values", f.Values);
        w.WritePropertyName("raw_value");
        Canonical.Value(w, f.RawValue);
        Str(w, "default_value", f.DefaultValue);
        w.WriteStartArray("options");
        foreach (PdfFieldOption o in f.Options)
        {
            w.WriteStartObject();
            Str(w, "export", o.Export);
            Str(w, "display", o.Display);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        if (f.MaxLength is { } m) { w.WriteNumber("max_length", m); }
        w.WriteNumber("flags", f.Flags);
        w.WriteBoolean("read_only", f.IsReadOnly);
        w.WriteBoolean("required", f.IsRequired);
        w.WriteBoolean("multiline", f.IsMultiline);
        w.WriteBoolean("password", f.IsPassword);
        w.WriteBoolean("multi_select", f.IsMultiSelect);
        w.WriteBoolean("signed", f.IsSigned);
        w.WriteNumber("parent", f.Parent?.Dictionary.Reference?.Number ?? -1);
        w.WriteStartArray("widgets");
        foreach (PdfDictionary wd in f.Widgets)
        {
            w.WriteNumberValue(wd.Reference?.Number ?? -1);
        }

        w.WriteEndArray();
        w.WriteStartArray("children");
        if (depth < MaxDepth)
        {
            foreach (PdfFormField c in f.Children)
            {
                Field(w, c, depth + 1);
            }
        }

        w.WriteEndArray();
        w.WriteEndObject();
    }
}
