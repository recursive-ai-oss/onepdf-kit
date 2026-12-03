using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>
/// Runs a script of edits against documents and saves the result (docs/suite-write.md, docs/suite-pages.md).
/// The kit sends the script as data and judges the saved bytes itself, so this class only performs the calls
/// and reports what the library did, including the calls it refused.
/// </summary>
internal sealed class WriteScript
{
    private readonly Request _req;
    private readonly JsonElement _args;
    private PdfDocument? _main;
    private readonly List<PdfDocument> _parts = new();
    private readonly Dictionary<string, PdfDocument> _sources = new(StringComparer.Ordinal);
    private readonly Dictionary<string, PdfObject> _vars = new(StringComparer.Ordinal);
    private readonly List<PdfDocument> _owned = new();
    private readonly List<(int Step, string Kind, string Message)> _failures = new();

    public WriteScript(Request req)
    {
        _req = req;
        _args = req.Args;
    }

    public void Run(Utf8JsonWriter w)
    {
        try
        {
            Open();
            JsonElement steps = _args.TryGetProperty("steps", out JsonElement s) ? s : default;
            w.WriteStartArray("steps");
            int index = 0;
            if (steps.ValueKind == JsonValueKind.Array)
            {
                foreach (JsonElement step in steps.EnumerateArray())
                {
                    w.WriteStartObject();
                    try
                    {
                        Step(step, w);
                    }
                    catch (Exception e) when (Classify(e) is { } kind)
                    {
                        _failures.Add((index, kind, e.Message.Length > 300 ? e.Message[..300] : e.Message));
                    }

                    w.WriteEndObject();
                    index++;
                }
            }

            w.WriteEndArray();
            SaveAll(w, index);
            w.WriteStartArray("failures");
            foreach ((int step, string kind, string message) in _failures)
            {
                w.WriteStartObject();
                w.WriteNumber("step", step);
                w.WriteString("kind", kind);
                w.WriteString("message", message);
                w.WriteEndObject();
            }

            w.WriteEndArray();
        }
        finally
        {
            foreach (PdfDocument d in _owned)
            {
                d.Dispose();
            }
        }
    }

    /// <summary>The refusals of the library that are answers; anything else is a defect and propagates as a crash.</summary>
    private static string? Classify(Exception e) => e switch
    {
        ArgumentException => "argument",
        InvalidOperationException => "state",
        PdfLimitException => "limit",
        PdfPasswordException => "password",
        PdfEncryptionException => "encryption",
        PdfFormatException => "format",
        PdfException => "other",
        NotSupportedException => "unsupported",
        _ => null,
    };

    private static PdfOpenOptions OpenOptions(JsonElement o, bool defaultEditing)
    {
        bool editing = defaultEditing;
        string? password = null;
        if (o.ValueKind == JsonValueKind.Object)
        {
            if (o.TryGetProperty("editing", out JsonElement e))
            {
                editing = e.GetBoolean();
            }

            if (o.TryGetProperty("password", out JsonElement p))
            {
                password = p.GetString();
            }
        }

        return new PdfOpenOptions { AllowEditing = editing, Password = password };
    }

    private void Open()
    {
        JsonElement open = _args.TryGetProperty("open", out JsonElement o) ? o : default;
        if (_args.TryGetProperty("create", out JsonElement c) && c.ValueKind != JsonValueKind.False)
        {
            _main = PdfDocument.CreateEmpty(new PdfOpenOptions());
        }
        else
        {
            _main = PdfDocument.Open(_req.Input, OpenOptions(open, true));
        }

        _owned.Add(_main);
        if (_args.TryGetProperty("sources", out JsonElement src) && _req.Root.TryGetProperty("inputs", out JsonElement inputs))
        {
            foreach (JsonProperty p in src.EnumerateObject())
            {
                byte[] data = Convert.FromBase64String(inputs.GetProperty(p.Name).GetString() ?? "");
                PdfDocument d = PdfDocument.Open(data, OpenOptions(p.Value, false));
                _owned.Add(d);
                _sources[p.Name] = d;
            }
        }
    }

    private PdfDocument Main => _main ?? throw new InvalidOperationException("no document");

    private PdfDocument Source(string name) => name == "main" ? Main : _sources[name];

    // ---- values -------------------------------------------------------------------------------------

    private PdfObject? Value(JsonElement v)
    {
        switch (v.ValueKind)
        {
            case JsonValueKind.Null:
                return null;
            case JsonValueKind.True:
                return new PdfBoolean(true);
            case JsonValueKind.False:
                return new PdfBoolean(false);
            case JsonValueKind.Number:
                return new PdfInteger(v.GetInt64());
            case JsonValueKind.Array:
                var a = new PdfArray();
                foreach (JsonElement x in v.EnumerateArray())
                {
                    a.Append(Value(x) ?? throw new ArgumentException("null in an array"));
                }

                return a;
        }

        if (v.TryGetProperty("real", out JsonElement r))
        {
            return new PdfReal(r.GetDouble());
        }

        if (v.TryGetProperty("string", out JsonElement s))
        {
            return new PdfString(Convert.FromHexString(s.GetString()!));
        }

        if (v.TryGetProperty("text", out JsonElement t))
        {
            return PdfString.FromText(t.GetString()!);
        }

        if (v.TryGetProperty("name", out JsonElement n))
        {
            return new PdfName(Unescape(n.GetString()!));
        }

        if (v.TryGetProperty("ref", out JsonElement rf))
        {
            return new PdfReference(rf[0].GetInt32(), rf[1].GetInt32());
        }

        if (v.TryGetProperty("var", out JsonElement vr))
        {
            return _vars[vr.GetString()!];
        }

        if (v.TryGetProperty("dict", out JsonElement d))
        {
            var dict = new PdfDictionary();
            foreach (JsonProperty p in d.EnumerateObject())
            {
                dict.SetEntry(Unescape(p.Name), Value(p.Value));
            }

            return dict;
        }

        throw new ArgumentException("unknown value form");
    }

    /// <summary>Names are written with #XX escapes in the canonical form; the library takes the decoded text.</summary>
    private static string Unescape(string s)
    {
        if (!s.Contains('#', StringComparison.Ordinal))
        {
            return s;
        }

        var bytes = new List<byte>();
        for (int i = 0; i < s.Length; i++)
        {
            if (s[i] == '#' && i + 2 < s.Length)
            {
                bytes.Add(Convert.ToByte(s.Substring(i + 1, 2), 16));
                i += 2;
            }
            else
            {
                bytes.AddRange(System.Text.Encoding.UTF8.GetBytes(s[i].ToString()));
            }
        }

        return System.Text.Encoding.UTF8.GetString(bytes.ToArray());
    }

    private PdfObject Walk(JsonElement target)
    {
        PdfObject cur;
        if (target.TryGetProperty("object", out JsonElement o))
        {
            cur = Main.GetObject(o.GetInt32()) ?? throw new ArgumentException("no such object");
        }
        else if (target.TryGetProperty("var", out JsonElement vn))
        {
            cur = Main.GetObject(((PdfReference)_vars[vn.GetString()!]).Number) ?? throw new ArgumentException("no such object");
        }
        else if (target.TryGetProperty("catalog", out _))
        {
            cur = Main.Catalog;
        }
        else if (target.TryGetProperty("page", out JsonElement pg))
        {
            cur = Main.Pages[pg.GetInt32()].Dictionary;
        }
        else
        {
            throw new ArgumentException("target needs object, catalog or page");
        }

        if (target.TryGetProperty("path", out JsonElement path))
        {
            foreach (JsonElement step in path.EnumerateArray())
            {
                cur = (step.ValueKind == JsonValueKind.Number
                    ? ((PdfArray)cur)[step.GetInt32()]
                    : ((cur as PdfStream)?.Dictionary ?? (PdfDictionary)cur)[step.GetString()!]) ?? throw new ArgumentException("path leads nowhere");
            }
        }

        return cur;
    }

    // ---- steps --------------------------------------------------------------------------------------

    private static double[] Nums(JsonElement e) => e.EnumerateArray().Select(x => x.GetDouble()).ToArray();

    private static PdfRectangle Rect(JsonElement e)
    {
        double[] r = Nums(e);
        return new PdfRectangle(r[0], r[1], r[2], r[3]);
    }

    private static PdfPageBox BoxName(string s) => s switch
    {
        "media" => PdfPageBox.MediaBox,
        "crop" => PdfPageBox.CropBox,
        "bleed" => PdfPageBox.BleedBox,
        "trim" => PdfPageBox.TrimBox,
        "art" => PdfPageBox.ArtBox,
        _ => throw new ArgumentException("box " + s),
    };

    private static string Str(JsonElement e, string key) => e.GetProperty(key).GetString()!;

    private static int Int(JsonElement e, string key) => e.GetProperty(key).GetInt32();

    private static bool Has(JsonElement e, string key) => e.TryGetProperty(key, out JsonElement v) && v.ValueKind != JsonValueKind.Null;

    private void Step(JsonElement s, Utf8JsonWriter w)
    {
        PdfDocument doc = Main;
        switch (Str(s, "do"))
        {
            // -- the editable view
            case "set_info":
                doc.SetInfo(Str(s, "key"), Has(s, "value") ? Str(s, "value") : null!);
                break;
            case "set_xmp":
                doc.SetXmp(Convert.FromBase64String(Str(s, "data")));
                break;
            case "add_object":
                {
                    PdfReference r = doc.AddObject(Value(s.GetProperty("value")) ?? throw new ArgumentException("null"));
                    if (Has(s, "as"))
                    {
                        _vars[Str(s, "as")] = r;
                    }

                    w.WriteNumber("number", r.Number);
                    w.WriteNumber("generation", r.Generation);
                    break;
                }

            case "set_object":
                doc.SetObject(Int(s, "number"), Value(s.GetProperty("value"))!);
                break;
            case "remove_object":
                doc.RemoveObject(Int(s, "number"));
                break;
            case "create_stream":
                {
                    PdfStream st = doc.CreateStream(Convert.FromBase64String(Str(s, "data")), s.TryGetProperty("compress", out JsonElement c) && c.GetBoolean());
                    if (s.TryGetProperty("dict", out JsonElement d))
                    {
                        foreach (JsonProperty p in d.EnumerateObject())
                        {
                            st.Dictionary.SetEntry(Unescape(p.Name), Value(p.Value));
                        }
                    }

                    if (Has(s, "as") || Has(s, "store"))
                    {
                        PdfReference r = doc.AddObject(st);
                        if (Has(s, "as"))
                        {
                            _vars[Str(s, "as")] = r;
                        }

                        w.WriteNumber("number", r.Number);
                    }

                    break;
                }

            case "stream_set_data":
                ((PdfStream)Walk(s.GetProperty("target"))).SetData(Convert.FromBase64String(Str(s, "data")), s.TryGetProperty("compress", out JsonElement cz) && cz.GetBoolean());
                break;
            case "stream_set_stored":
                ((PdfStream)Walk(s.GetProperty("target"))).SetStoredBytes(Convert.FromBase64String(Str(s, "data")));
                break;
            case "edit":
                Edit(s);
                break;
            case "attach_file":
                Attach(s, w);
                break;

            // -- pages
            case "insert_blank":
                {
                    PdfPage p = doc.InsertBlankPage(Int(s, "index"), s.GetProperty("width").GetDouble(), s.GetProperty("height").GetDouble());
                    w.WriteNumber("index", p.Index);
                    break;
                }

            case "remove_page":
                doc.RemovePage(Int(s, "index"));
                break;
            case "remove_pages":
                doc.RemovePages(s.GetProperty("indexes").EnumerateArray().Select(x => x.GetInt32()).ToArray());
                break;
            case "move_page":
                doc.MovePage(Int(s, "from"), Int(s, "to"));
                break;
            case "reorder":
                doc.ReorderPages(s.GetProperty("order").EnumerateArray().Select(x => x.GetInt32()).ToArray());
                break;
            case "duplicate":
                w.WriteNumber("index", doc.DuplicatePage(Int(s, "index")).Index);
                break;
            case "rotate_page":
                doc.RotatePage(Int(s, "index"), Int(s, "degrees"));
                break;
            case "set_page_rotation":
                doc.SetPageRotation(Int(s, "index"), Int(s, "degrees"));
                break;
            case "import":
                Import(s, w);
                break;
            case "merge":
                {
                    var list = s.GetProperty("sources").EnumerateArray().Select(x => Source(x.GetString()!)).ToList();
                    PdfDocument m = PdfDocument.Merge(list, ImportOptions(s));
                    _owned.Add(m);
                    _main = m;
                    w.WriteNumber("pages", m.PageCount);
                    break;
                }

            case "split":
                {
                    IReadOnlyList<PdfDocument> res;
                    if (s.TryGetProperty("per_part", out JsonElement pp))
                    {
                        res = PdfDocument.Split(doc, pp.GetInt32());
                    }
                    else
                    {
                        res = PdfDocument.Split(doc, s.GetProperty("ranges").EnumerateArray().Select(x => new PdfPageRange(x[0].GetInt32(), x[1].GetInt32())).ToArray());
                    }

                    _parts.Clear();
                    _parts.AddRange(res);
                    _owned.AddRange(res);
                    w.WriteNumber("parts", res.Count);
                    break;
                }

            // -- geometry
            case "page_box":
                PageBox(s);
                break;
            case "page_rotate":
                {
                    PdfPage p = doc.Pages[Int(s, "index")];
                    if (Has(s, "degrees"))
                    {
                        p.SetRotate(Int(s, "degrees"));
                    }
                    else
                    {
                        p.ClearRotate();
                    }

                    break;
                }

            case "page_user_unit":
                {
                    PdfPage p = doc.Pages[Int(s, "index")];
                    if (Has(s, "value"))
                    {
                        p.SetUserUnit(s.GetProperty("value").GetDouble());
                    }
                    else
                    {
                        p.ClearUserUnit();
                    }

                    break;
                }

            case "box_color":
                doc.Pages[Int(s, "index")].SetBoxColorInfo(BoxName(Str(s, "box")), BoxColor(s.GetProperty("info")));
                break;
            case "page_print_geometry":
                PageGeometry(s);
                break;
            case "doc_print_geometry":
                DocGeometry(s);
                break;
            case "viewer_prefs":
                doc.SetViewerPreferences(s.TryGetProperty("for_print", out JsonElement fp) && fp.GetBoolean() ? ForPrint(s) : Prefs(s));
                break;
            case "print_prefs":
                doc.SetPrintPreferences(Scaling(s), Duplex(s), Has(s, "copies") ? Int(s, "copies") : null, Ranges(s));
                break;

            // -- reports of the library's in-memory view
            case "report_doc":
                ReportDoc(w);
                break;
            case "report_pages":
                ReportPages(s, w);
                break;
            case "report_viewer_prefs":
                {
                    PdfViewerPreferences? vp = doc.ViewerPreferences;
                    w.WritePropertyName("prefs");
                    if (vp is null)
                    {
                        w.WriteNullValue();
                    }
                    else
                    {
                        Canonical.DictBody(w, vp.Dictionary!);
                    }

                    break;
                }

            default:
                throw new UnsupportedCase("step " + Str(s, "do"));
        }
    }

    private void Edit(JsonElement s)
    {
        PdfObject t = Walk(s.GetProperty("target"));
        string act = Str(s, "action");
        JsonElement val = s.TryGetProperty("value", out JsonElement v) ? v : default;
        PdfObject? value = val.ValueKind == JsonValueKind.Undefined ? null : Value(val);
        switch (act)
        {
            case "dict_set":
                ((t as PdfStream)?.Dictionary ?? (PdfDictionary)t).SetEntry(Unescape(Str(s, "key")), value);
                break;
            case "dict_remove":
                ((t as PdfStream)?.Dictionary ?? (PdfDictionary)t).RemoveEntry(Unescape(Str(s, "key")));
                break;
            case "array_append":
                ((PdfArray)t).Append(value!);
                break;
            case "array_insert":
                ((PdfArray)t).Insert(Int(s, "index"), value!);
                break;
            case "array_set":
                ((PdfArray)t).SetItem(Int(s, "index"), value!);
                break;
            case "array_remove":
                ((PdfArray)t).RemoveAt(Int(s, "index"));
                break;
            case "array_clear":
                ((PdfArray)t).Clear();
                break;
            default:
                throw new UnsupportedCase("edit " + act);
        }
    }

    private void Attach(JsonElement s, Utf8JsonWriter w)
    {
        // Options not named by the case keep the library's own defaults.
        var d = new PdfAttachmentOptions();
        var o = new PdfAttachmentOptions
        {
            Description = Has(s, "description") ? Str(s, "description") : d.Description,
            MimeType = Has(s, "mime") ? Str(s, "mime") : d.MimeType,
            CreationDate = Has(s, "created") ? DateTimeOffset.Parse(Str(s, "created"), CultureInfo.InvariantCulture) : d.CreationDate,
            ModificationDate = Has(s, "modified") ? DateTimeOffset.Parse(Str(s, "modified"), CultureInfo.InvariantCulture) : d.ModificationDate,
            Relationship = Has(s, "relationship") ? Enum.Parse<PdfAttachmentRelationship>(Str(s, "relationship"), true) : d.Relationship,
        };

        PdfReference r = Main.AttachFile(Str(s, "name"), Convert.FromBase64String(Str(s, "data")), o);
        w.WriteNumber("number", r.Number);
    }

    private static PdfImportOptions ImportOptions(JsonElement s)
    {
        bool outlines = true, fields = true, structure = true;
        if (s.TryGetProperty("options", out JsonElement o))
        {
            outlines = !o.TryGetProperty("outlines", out JsonElement a) || a.GetBoolean();
            fields = !o.TryGetProperty("fields", out JsonElement b) || b.GetBoolean();
            structure = !o.TryGetProperty("structure", out JsonElement c) || c.GetBoolean();
        }

        return new PdfImportOptions { ImportOutlines = outlines, ImportFormFields = fields, ImportStructure = structure };
    }

    private void Import(JsonElement s, Utf8JsonWriter w)
    {
        PdfDocument src = Source(Str(s, "source"));
        IEnumerable<int>? idx = s.TryGetProperty("indexes", out JsonElement i) && i.ValueKind == JsonValueKind.Array
            ? i.EnumerateArray().Select(x => x.GetInt32()).ToArray() : null;
        int at = Has(s, "insert_at") ? Int(s, "insert_at") : -1;
        IReadOnlyList<PdfPage> pages = Main.ImportPages(src, idx!, at, ImportOptions(s));
        w.WriteStartArray("indexes");
        foreach (PdfPage p in pages)
        {
            w.WriteNumberValue(p.Index);
        }

        w.WriteEndArray();
    }

    private void PageBox(JsonElement s)
    {
        PdfPage p = Main.Pages[Int(s, "index")];
        string box = Str(s, "box");
        if (Has(s, "rect"))
        {
            PdfRectangle r = Rect(s.GetProperty("rect"));
            switch (box)
            {
                case "media": p.SetMediaBox(r); break;
                case "crop": p.SetCropBox(r); break;
                case "bleed": p.SetBleedBox(r); break;
                case "trim": p.SetTrimBox(r); break;
                case "art": p.SetArtBox(r); break;
                default: throw new ArgumentException("box " + box);
            }
        }
        else
        {
            switch (box)
            {
                case "crop": p.ClearCropBox(); break;
                case "bleed": p.ClearBleedBox(); break;
                case "trim": p.ClearTrimBox(); break;
                case "art": p.ClearArtBox(); break;
                default: throw new UnsupportedCase("clearing the " + box + " box");
            }
        }
    }

    private static PdfBoxColorInfo BoxColor(JsonElement e)
    {
        return new PdfBoxColorInfo
        {
            Red = e.TryGetProperty("red", out JsonElement r) ? r.GetDouble() : 0,
            Green = e.TryGetProperty("green", out JsonElement g) ? g.GetDouble() : 0,
            Blue = e.TryGetProperty("blue", out JsonElement b) ? b.GetDouble() : 0,
            LineWidth = e.TryGetProperty("line_width", out JsonElement lw) ? lw.GetDouble() : 3,
            Style = e.TryGetProperty("style", out JsonElement st) && st.GetString() == "dashed" ? PdfBoxLineStyle.Dashed : PdfBoxLineStyle.Solid,
            Dash = e.TryGetProperty("dash", out JsonElement d) ? Nums(d) : new double[] { 3 },
        };
    }

    private static PdfPrintMargins Margins(JsonElement v) =>
        v.ValueKind == JsonValueKind.Array ? new PdfPrintMargins(v[0].GetDouble(), v[1].GetDouble(), v[2].GetDouble(), v[3].GetDouble()) : new PdfPrintMargins(v.GetDouble());

    private static PdfPrinterMarks? Marks(JsonElement s)
    {
        if (!Has(s, "marks"))
        {
            return null;
        }

        JsonElement m = s.GetProperty("marks");
        var marks = new PdfPrinterMarks
        {
            CropMarks = !m.TryGetProperty("crop", out JsonElement c) || c.GetBoolean(),
            RegistrationMarks = m.TryGetProperty("registration", out JsonElement r) && r.GetBoolean(),
        };
        if (m.TryGetProperty("length", out JsonElement l) || m.TryGetProperty("offset", out _) || m.TryGetProperty("line_width", out _) || m.TryGetProperty("registration_size", out _))
        {
            marks = new PdfPrinterMarks
            {
                CropMarks = marks.CropMarks,
                RegistrationMarks = marks.RegistrationMarks,
                Length = m.TryGetProperty("length", out l) ? l.GetDouble() : marks.Length,
                Offset = m.TryGetProperty("offset", out JsonElement off) ? off.GetDouble() : marks.Offset,
                LineWidth = m.TryGetProperty("line_width", out JsonElement lw) ? lw.GetDouble() : marks.LineWidth,
                RegistrationSize = m.TryGetProperty("registration_size", out JsonElement rs) ? rs.GetDouble() : marks.RegistrationSize,
            };
        }

        return marks;
    }

    private void PageGeometry(JsonElement s)
    {
        PdfPage p = Main.Pages[Int(s, "index")];
        PdfRectangle trim = Rect(s.GetProperty("trim"));
        bool margins = (Has(s, "bleed") && s.GetProperty("bleed").ValueKind == JsonValueKind.Array) || (Has(s, "slug") && s.GetProperty("slug").ValueKind == JsonValueKind.Array);
        PdfPrinterMarks? marks = Marks(s);
        if (margins)
        {
            p.SetPrintGeometry(trim, Margins(s.GetProperty("bleed")), Has(s, "slug") ? Margins(s.GetProperty("slug")) : new PdfPrintMargins(0), marks!);
        }
        else if (marks is not null)
        {
            p.SetPrintGeometry(trim, s.GetProperty("bleed").GetDouble(), Has(s, "slug") ? s.GetProperty("slug").GetDouble() : 0, marks);
        }
        else if (Has(s, "slug"))
        {
            p.SetPrintGeometry(trim, s.GetProperty("bleed").GetDouble(), s.GetProperty("slug").GetDouble());
        }
        else
        {
            p.SetPrintGeometry(trim, s.GetProperty("bleed").GetDouble());
        }
    }

    private void DocGeometry(JsonElement s)
    {
        PdfDocument d = Main;
        bool margins = (Has(s, "bleed") && s.GetProperty("bleed").ValueKind == JsonValueKind.Array) || (Has(s, "slug") && s.GetProperty("slug").ValueKind == JsonValueKind.Array);
        PdfPrinterMarks? marks = Marks(s);
        if (margins)
        {
            d.SetPrintGeometry(Margins(s.GetProperty("bleed")), Has(s, "slug") ? Margins(s.GetProperty("slug")) : new PdfPrintMargins(0), marks!);
        }
        else if (marks is not null)
        {
            d.SetPrintGeometry(s.GetProperty("bleed").GetDouble(), Has(s, "slug") ? s.GetProperty("slug").GetDouble() : 0, marks);
        }
        else if (Has(s, "slug"))
        {
            d.SetPrintGeometry(s.GetProperty("bleed").GetDouble(), s.GetProperty("slug").GetDouble());
        }
        else
        {
            d.SetPrintGeometry(s.GetProperty("bleed").GetDouble());
        }
    }

    private static PdfPrintScaling? Scaling(JsonElement s) => !Has(s, "print_scaling") ? null : Str(s, "print_scaling") switch
    {
        "none" => PdfPrintScaling.None,
        "app_default" => PdfPrintScaling.AppDefault,
        "bogus" => (PdfPrintScaling)99,
        _ => throw new ArgumentException("scaling"),
    };

    private static PdfDuplex? Duplex(JsonElement s) => !Has(s, "duplex") ? null : Str(s, "duplex") switch
    {
        "simplex" => PdfDuplex.Simplex,
        "flip_short" => PdfDuplex.DuplexFlipShortEdge,
        "flip_long" => PdfDuplex.DuplexFlipLongEdge,
        "bogus" => (PdfDuplex)99,
        _ => throw new ArgumentException("duplex"),
    };

    private static IReadOnlyList<PdfPrintPageRange>? Ranges(JsonElement s) =>
        !Has(s, "page_ranges") ? null : s.GetProperty("page_ranges").EnumerateArray().Select(x => new PdfPrintPageRange(x[0].GetInt32(), x[1].GetInt32())).ToArray();

    private static PdfViewerBox? VBox(JsonElement s, string key) => !Has(s, key) ? null : Str(s, key) switch
    {
        "media" => PdfViewerBox.MediaBox,
        "crop" => PdfViewerBox.CropBox,
        "bleed" => PdfViewerBox.BleedBox,
        "trim" => PdfViewerBox.TrimBox,
        "art" => PdfViewerBox.ArtBox,
        _ => throw new ArgumentException(key),
    };

    private static bool? Flag(JsonElement s, string key) => Has(s, key) ? s.GetProperty(key).GetBoolean() : null;

    private static PdfViewerPreferences ForPrint(JsonElement s) =>
        PdfViewerPreferences.ForPrint(Scaling(s) ?? PdfPrintScaling.AppDefault, Duplex(s), Has(s, "num_copies") ? Int(s, "num_copies") : null, Ranges(s)!);

    private static PdfViewerPreferences Prefs(JsonElement s) => new()
    {
        CenterWindow = Flag(s, "center_window"),
        FitWindow = Flag(s, "fit_window"),
        HideMenubar = Flag(s, "hide_menubar"),
        HideToolbar = Flag(s, "hide_toolbar"),
        HideWindowUI = Flag(s, "hide_window_ui"),
        DisplayDocTitle = Flag(s, "display_doc_title"),
        PickTrayByPdfSize = Flag(s, "pick_tray"),
        PrintScaling = Scaling(s),
        Duplex = Duplex(s),
        NumCopies = Has(s, "num_copies") ? Int(s, "num_copies") : null,
        PrintPageRange = Ranges(s),
        PrintArea = VBox(s, "print_area"),
        PrintClip = VBox(s, "print_clip"),
        ViewArea = VBox(s, "view_area"),
        ViewClip = VBox(s, "view_clip"),
    };

    // ---- reports ------------------------------------------------------------------------------------

    private static void Rect(Utf8JsonWriter w, string name, PdfRectangle r)
    {
        w.WriteStartArray(name);
        w.WriteNumberValue(r.Left);
        w.WriteNumberValue(r.Bottom);
        w.WriteNumberValue(r.Right);
        w.WriteNumberValue(r.Top);
        w.WriteEndArray();
    }

    private void ReportDoc(Utf8JsonWriter w)
    {
        PdfDocument d = Main;
        w.WriteNumber("page_count", d.PageCount);
        w.WriteBoolean("editable", d.IsEditable);
        w.WriteBoolean("encrypted", d.IsEncrypted);
        w.WriteNumber("revisions", d.Revisions.Count);
        if (d.Version is { } v)
        {
            w.WriteString("version", v);
        }
    }

    private void ReportPages(JsonElement s, Utf8JsonWriter w)
    {
        w.WriteStartArray("pages");
        for (int i = 0; i < Main.Pages.Count; i++)
        {
            PdfPage p = Main.Pages[i];
            w.WriteStartObject();
            Rect(w, "media", p.MediaBox);
            Rect(w, "crop", p.CropBox);
            Rect(w, "bleed", p.BleedBox);
            Rect(w, "trim", p.TrimBox);
            Rect(w, "art", p.ArtBox);
            w.WriteNumber("rotate", p.Rotate);
            w.WriteNumber("user_unit", p.UserUnit);
            w.WriteStartArray("explicit");
            foreach ((string n, PdfPageBox b) in new[] { ("media", PdfPageBox.MediaBox), ("crop", PdfPageBox.CropBox), ("bleed", PdfPageBox.BleedBox), ("trim", PdfPageBox.TrimBox), ("art", PdfPageBox.ArtBox) })
            {
                if (p.HasExplicitBox(b))
                {
                    w.WriteStringValue(n);
                }
            }

            w.WriteEndArray();
            if (s.TryGetProperty("color_info", out _))
            {
                foreach ((string n, PdfPageBox b) in new[] { ("crop", PdfPageBox.CropBox), ("bleed", PdfPageBox.BleedBox), ("trim", PdfPageBox.TrimBox), ("art", PdfPageBox.ArtBox) })
                {
                    PdfBoxColorInfo? ci = p.GetBoxColorInfo(b);
                    if (ci is not null)
                    {
                        w.WriteStartObject("color_" + n);
                        w.WriteNumber("red", ci.Red);
                        w.WriteNumber("green", ci.Green);
                        w.WriteNumber("blue", ci.Blue);
                        w.WriteNumber("line_width", ci.LineWidth);
                        w.WriteString("style", ci.Style.ToString());
                        w.WriteStartArray("dash");
                        foreach (double x in ci.Dash)
                        {
                            w.WriteNumberValue(x);
                        }

                        w.WriteEndArray();
                        w.WriteEndObject();
                    }
                }
            }

            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    // ---- saving -------------------------------------------------------------------------------------

    private PdfSaveOptions SaveOptions(JsonElement o)
    {
        if (o.ValueKind != JsonValueKind.Object)
        {
            return new PdfSaveOptions();
        }

        string? enc = o.TryGetProperty("encryption", out JsonElement e) ? e.GetString() : null;
        PdfEncryptionOptions? ne = null;
        if (o.TryGetProperty("new_encryption", out JsonElement n))
        {
            ne = new PdfEncryptionOptions
            {
                Cipher = n.TryGetProperty("cipher", out JsonElement c) ? c.GetString() switch
                {
                    "rc4" => PdfCipher.Rc4,
                    "aes128" => PdfCipher.Aes128,
                    "aes256" => PdfCipher.Aes256,
                    "none" => PdfCipher.None,
                    _ => throw new ArgumentException("cipher"),
                } : PdfCipher.Aes256,
                UserPassword = n.TryGetProperty("user", out JsonElement u) ? u.GetString()! : null!,
                OwnerPassword = n.TryGetProperty("owner", out JsonElement ow) ? ow.GetString()! : null!,
                Permissions = n.TryGetProperty("permissions", out JsonElement p) ? Permissions(p) : PdfPermissions.All,
                EncryptMetadata = !n.TryGetProperty("encrypt_metadata", out JsonElement em) || em.GetBoolean(),
            };
        }

        return new PdfSaveOptions
        {
            CompressStreams = o.TryGetProperty("compress", out JsonElement cs) && cs.GetBoolean(),
            UseObjectStreams = !o.TryGetProperty("object_streams", out JsonElement os) || os.GetBoolean(),
            XrefFormat = o.TryGetProperty("xref", out JsonElement x) ? x.GetString() switch
            {
                "table" => PdfXrefFormat.Table,
                "stream" => PdfXrefFormat.Stream,
                "auto" => PdfXrefFormat.Auto,
                _ => throw new ArgumentException("xref"),
            } : PdfXrefFormat.Auto,
            MinimumVersion = o.TryGetProperty("minimum_version", out JsonElement mv) ? mv.GetString() : null,
            DocumentId = o.TryGetProperty("document_id", out JsonElement di) ? Convert.FromHexString(di.GetString()!) : null,
            Encryption = enc switch
            {
                null or "keep" => PdfEncryptionAction.Keep,
                "remove" => PdfEncryptionAction.Remove,
                "set" => PdfEncryptionAction.Set,
                _ => throw new ArgumentException("encryption"),
            },
            NewEncryption = ne,
        };
    }

    private static PdfPermissions Permissions(JsonElement p)
    {
        if (p.ValueKind == JsonValueKind.Number)
        {
            return (PdfPermissions)p.GetInt32();
        }

        PdfPermissions r = PdfPermissions.None;
        foreach (JsonElement x in p.EnumerateArray())
        {
            r |= Enum.Parse<PdfPermissions>(x.GetString()!, true);
        }

        return r;
    }

    private void SaveAll(Utf8JsonWriter w, int stepCount)
    {
        JsonElement save = _args.TryGetProperty("save", out JsonElement s) ? s : default;
        string mode = save.ValueKind == JsonValueKind.Object && save.TryGetProperty("mode", out JsonElement m) ? m.GetString()! : "full";
        w.WriteStartArray("outputs");
        if (mode != "none")
        {
            JsonElement optsEl = save.ValueKind == JsonValueKind.Object && save.TryGetProperty("options", out JsonElement oe) ? oe : default;
            int times = save.ValueKind == JsonValueKind.Object && save.TryGetProperty("times", out JsonElement t) ? t.GetInt32() : 1;
            List<PdfDocument> targets = _parts.Count > 0 ? _parts : new List<PdfDocument> { Main };
            foreach (PdfDocument d in targets)
            {
                for (int k = 0; k < times; k++)
                {
                    try
                    {
                        using var ms = new MemoryStream();
                        PdfSaveOptions options = SaveOptions(optsEl);
                        if (mode == "incremental")
                        {
                            d.SaveIncremental(ms, options);
                        }
                        else
                        {
                            d.Save(ms, options);
                        }

                        w.WriteStringValue(Convert.ToBase64String(ms.ToArray()));
                    }
                    catch (Exception e) when (Classify(e) is { } kind)
                    {
                        _failures.Add((stepCount, kind, e.Message.Length > 300 ? e.Message[..300] : e.Message));
                    }
                }
            }
        }

        w.WriteEndArray();
    }
}
