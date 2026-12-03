using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>
/// Runs a script of content-creation and font calls (docs/suite-create.md, docs/suite-fonts.md). The kit sends the
/// script as data and judges the saved bytes itself; this class performs the calls, reports what the library says
/// about them and the calls it refused, and saves.
/// </summary>
internal sealed partial class CreateScript
{
    private readonly Request _req;
    private readonly JsonElement _args;
    private readonly Dictionary<string, PdfDocument> _docs = new(StringComparer.Ordinal);
    private readonly Dictionary<string, object> _vars = new(StringComparer.Ordinal);
    private readonly List<PdfDocument> _owned = new();
    private readonly List<(int Step, string Kind, string Message, string Codes)> _failures = new();
    private PdfDocumentWriter? _writer;
    private MemoryStream? _writerOut;
    private PdfStreamPageBuilder? _page;
    private PdfStreamPageBuilder? _lastPage;
    private bool _finished;
    private readonly List<byte[]> _extraOutputs = new();

    public CreateScript(Request req)
    {
        _req = req;
        _args = req.Args;
    }

    private PdfDocument Main => _docs["main"];

    private PdfDocument DocOf(JsonElement s) => _docs[s.TryGetProperty("doc", out JsonElement d) ? d.GetString()! : "main"];

    public void Run(Utf8JsonWriter w)
    {
        try
        {
            Open();
            w.WriteStartArray("steps");
            int index = 0;
            if (_args.TryGetProperty("steps", out JsonElement steps))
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
                        string codes = e is PdfFontEmbedException fe ? string.Join(",", fe.Codes) : "";
                        if (e is PdfFontEmbedException fe2)
                        {
                            kind = "embed:" + fe2.Reason;
                        }

                        if (e is PdfFontEmbeddingException)
                        {
                            kind = "rights";
                        }

                        _failures.Add((index, kind, e.Message.Length > 300 ? e.Message[..300] : e.Message, codes));
                    }

                    w.WriteEndObject();
                    index++;
                }
            }

            w.WriteEndArray();
            SaveAll(w, index);
            w.WriteStartArray("failures");
            foreach ((int step, string kind, string message, string codes) in _failures)
            {
                w.WriteStartObject();
                w.WriteNumber("step", step);
                w.WriteString("kind", kind);
                w.WriteString("message", message);
                if (codes.Length > 0)
                {
                    w.WriteString("codes", codes);
                }

                w.WriteEndObject();
            }

            w.WriteEndArray();
        }
        finally
        {
            _writer?.Dispose();
            foreach (PdfDocument d in _owned)
            {
                d.Dispose();
            }
        }
    }

    private static string? Classify(Exception e) => e switch
    {
        ArgumentException => "argument",
        InvalidOperationException => "state",
        PdfLimitException => "limit",
        PdfPasswordException => "password",
        PdfEncryptionException => "encryption",
        PdfFormatException => "format",
        PdfFontEmbedException => "other",
        PdfFontEmbeddingException => "other",
        PdfException => "other",
        NotSupportedException => "unsupported",
        KeyNotFoundException => null,
        _ => null,
    };

    private void Open()
    {
        if (_args.TryGetProperty("writer", out JsonElement wo))
        {
            _writerOut = new MemoryStream();
            _writer = new PdfDocumentWriter(_writerOut, WriterOptions(wo));
            return;
        }

        PdfDocument main;
        if (_args.TryGetProperty("create", out JsonElement c) && c.ValueKind != JsonValueKind.False)
        {
            main = PdfDocument.CreateEmpty(new PdfOpenOptions());
        }
        else
        {
            main = PdfDocument.Open(_req.Input, new PdfOpenOptions { AllowEditing = true });
        }

        _owned.Add(main);
        _docs["main"] = main;
    }

    private byte[] File(string name) => Convert.FromBase64String(_req.Root.GetProperty("inputs").GetProperty(name).GetString() ?? "");

    // ---- small readers ----------------------------------------------------------------------------------

    private static bool Has(JsonElement e, string key) => e.ValueKind == JsonValueKind.Object && e.TryGetProperty(key, out JsonElement v) && v.ValueKind != JsonValueKind.Null;

    private static string Str(JsonElement e, string key) => e.GetProperty(key).GetString()!;

    private static int Int(JsonElement e, string key) => e.GetProperty(key).GetInt32();

    private static double Dbl(JsonElement e, string key) => e.GetProperty(key).GetDouble();

    private static bool Bool(JsonElement e, string key, bool dflt) => Has(e, key) ? e.GetProperty(key).GetBoolean() : dflt;

    // A string stands for a number JSON cannot spell: "Infinity", "-Infinity" or "NaN".
    private static double Num(JsonElement x) => x.ValueKind == JsonValueKind.String ? double.Parse(x.GetString()!, CultureInfo.InvariantCulture) : x.GetDouble();

    private static double[] Nums(JsonElement e) => e.EnumerateArray().Select(Num).ToArray();

    private static PdfRectangle Rect(JsonElement e)
    {
        double[] n = Nums(e);
        return new PdfRectangle(n[0], n[1], n[2], n[3]);
    }

    private static T Enum<T>(JsonElement e, string key, T dflt) where T : struct, Enum =>
        Has(e, key) ? System.Enum.Parse<T>(e.GetProperty(key).GetString()!.Replace("_", ""), true) : dflt;

    private T Var<T>(string name) where T : class => _vars.TryGetValue(name, out object? v) && v is T t ? t : throw new ArgumentException($"no {typeof(T).Name} named {name}");

    private T VarOf<T>(JsonElement s, string key) where T : class => Var<T>(Str(s, key));

    private void Store(JsonElement s, object value)
    {
        if (Has(s, "as"))
        {
            _vars[Str(s, "as")] = value;
        }
    }

    private static void WriteNums(Utf8JsonWriter w, string name, IEnumerable<int> v)
    {
        w.WriteStartArray(name);
        foreach (int i in v)
        {
            w.WriteNumberValue(i);
        }

        w.WriteEndArray();
    }

    private static PdfDocumentWriterOptions WriterOptions(JsonElement o)
    {
        PdfViewerPreferences? prefs = null;
        if (Has(o, "viewer_preferences"))
        {
            JsonElement v = o.GetProperty("viewer_preferences");
            prefs = new PdfViewerPreferences();
            if (Has(v, "hide_toolbar")) { prefs.HideToolbar = v.GetProperty("hide_toolbar").GetBoolean(); }
            if (Has(v, "fit_window")) { prefs.FitWindow = v.GetProperty("fit_window").GetBoolean(); }
            if (Has(v, "center_window")) { prefs.CenterWindow = v.GetProperty("center_window").GetBoolean(); }
            if (Has(v, "num_copies")) { prefs.NumCopies = v.GetProperty("num_copies").GetInt32(); }
            if (Has(v, "print_scaling")) { prefs.PrintScaling = Enum<PdfPrintScaling>(v, "print_scaling", PdfPrintScaling.AppDefault); }
            if (Has(v, "display_doc_title")) { prefs.DisplayDocTitle = v.GetProperty("display_doc_title").GetBoolean(); }
        }

        PdfLimits? limits = null;
        if (Has(o, "limits"))
        {
            limits = new PdfLimits { MaxObjects = o.GetProperty("limits").GetProperty("max_objects").GetInt32() };
        }

        return new PdfDocumentWriterOptions
        {
            Language = Has(o, "language") ? Str(o, "language") : null!,
            Version = Has(o, "version") ? Str(o, "version") : "1.7",
            DisplayDocumentTitle = Bool(o, "display_document_title", false),
            CompressStreams = Bool(o, "compress", true),
            LeaveOpen = Bool(o, "leave_open", false),
            XrefFormat = Enum(o, "xref", PdfXrefFormat.Auto),
            DocumentId = Has(o, "document_id") ? Convert.FromHexString(Str(o, "document_id")) : null!,
            ViewerPreferences = prefs!,
            Limits = limits ?? new PdfLimits(),
        };
    }

    // ---- steps ------------------------------------------------------------------------------------------

    private void Step(JsonElement s, Utf8JsonWriter w)
    {
        string op = Str(s, "do");
        switch (op)
        {
            case "new_doc":
            {
                PdfDocument d = PdfDocument.CreateEmpty(new PdfOpenOptions());
                _owned.Add(d);
                _docs[Str(s, "as")] = d;
                break;
            }

            case "blank_page":
            {
                PdfPage p = DocOf(s).InsertBlankPage(Has(s, "index") ? Int(s, "index") : DocOf(s).Pages.Count, Dbl(s, "width"), Dbl(s, "height"));
                if (Has(s, "rotate")) { p.SetRotate(Int(s, "rotate")); }
                if (Has(s, "user_unit")) { p.SetUserUnit(Dbl(s, "user_unit")); }
                if (Has(s, "crop")) { p.SetCropBox(Rect(s.GetProperty("crop"))); }
                break;
            }

            case "std_font":
            {
                PdfCreatedFont f = _writer != null ? _writer.AddStandardFont(Str(s, "name")) : DocOf(s).AddStandardFont(Str(s, "name"));
                Store(s, f);
                w.WriteString("base_font", f.BaseFontName);
                w.WriteNumber("ascent", f.Ascent);
                w.WriteNumber("descent", f.Descent);
                if (Has(s, "measure"))
                {
                    w.WriteStartArray("measured");
                    foreach (JsonElement m in s.GetProperty("measure").EnumerateArray())
                    {
                        w.WriteNumberValue(f.MeasureText(Str(m, "text"), Dbl(m, "size")));
                    }

                    w.WriteEndArray();
                }

                break;
            }

            case "font":
            {
                var o = new PdfEmbedFontOptions
                {
                    Subset = Bool(s, "subset", true),
                    FaceIndex = Has(s, "face_index") ? Int(s, "face_index") : 0,
                    BaseFontName = Has(s, "base_font_name") ? Str(s, "base_font_name") : null!,
                    IgnoreEmbeddingRestrictions = Bool(s, "ignore_restrictions", false),
                };
                byte[] data = File(Str(s, "file"));
                PdfCreatedFont f = _writer != null ? _writer.AddFont(data, o) : DocOf(s).AddFont(data, o);
                Store(s, f);
                w.WriteString("base_font", f.BaseFontName);
                w.WriteNumber("ascent", f.Ascent);
                w.WriteNumber("descent", f.Descent);
                if (Has(s, "measure"))
                {
                    w.WriteStartArray("measured");
                    foreach (JsonElement m in s.GetProperty("measure").EnumerateArray())
                    {
                        w.WriteNumberValue(f.MeasureText(Str(m, "text"), Dbl(m, "size")));
                    }

                    w.WriteEndArray();
                }

                break;
            }

            case "font_source":
            {
                PdfFontSource src = PdfFontSource.Load(File(Str(s, "file")), Has(s, "face_index") ? Int(s, "face_index") : 0);
                var o = new PdfEmbedFontOptions { Subset = Bool(s, "subset", true), BaseFontName = Has(s, "base_font_name") ? Str(s, "base_font_name") : null! };
                PdfCreatedFont f = _writer != null ? _writer.AddFont(src, o) : DocOf(s).AddFont(src, o);
                Store(s, f);
                w.WriteString("base_font", f.BaseFontName);
                break;
            }

            case "jpeg":
            case "png":
            case "raw_image":
            {
                PdfCreatedImage im;
                if (op == "raw_image")
                {
                    byte[] samples = Convert.FromHexString(Str(s, "samples"));
                    byte[] alpha = Has(s, "alpha") ? Convert.FromHexString(Str(s, "alpha")) : Array.Empty<byte>();
                    im = _writer != null
                        ? _writer.AddRawImage(Int(s, "width"), Int(s, "height"), Enum(s, "color", PdfImageColor.Rgb), samples, alpha)
                        : DocOf(s).AddRawImage(Int(s, "width"), Int(s, "height"), Enum(s, "color", PdfImageColor.Rgb), samples, alpha);
                }
                else if (op == "jpeg")
                {
                    im = _writer != null ? _writer.AddJpegImage(File(Str(s, "file"))) : DocOf(s).AddJpegImage(File(Str(s, "file")));
                }
                else
                {
                    im = _writer != null ? _writer.AddPngImage(File(Str(s, "file"))) : DocOf(s).AddPngImage(File(Str(s, "file")));
                }

                Store(s, im);
                w.WriteNumber("width", im.Width);
                w.WriteNumber("height", im.Height);
                w.WriteBoolean("has_alpha", im.HasAlpha);
                break;
            }

            case "gradient":
                Store(s, Gradient(s));
                break;
            case "draw":
                Draw(s, w);
                break;
            case "text_stamp":
                DocOf(s).AddTextStamp(Str(s, "text"), VarOf<PdfCreatedFont>(s, "font"), Dbl(s, "size"), StampOptions(s), Pages(s));
                break;
            case "image_stamp":
                DocOf(s).AddImageStamp(VarOf<PdfCreatedImage>(s, "image"), Dbl(s, "width"), Dbl(s, "height"), StampOptions(s), Pages(s));
                break;
            case "diagnostics":
                WriteDiagnostics(w, DocOf(s).Diagnostics);
                break;
            case "set_info":
                if (_writer != null) { _writer.SetInfo(Str(s, "key"), Str(s, "value")); }
                break;
            default:
                if (!WriterStep(op, s, w) && !FontStep(op, s, w) && !MoreStep(op, s, w))
                {
                    throw new ArgumentException("unknown step " + op);
                }

                break;
        }
    }

    private static void WriteDiagnostics(Utf8JsonWriter w, IEnumerable<PdfDiagnostic> d)
    {
        w.WriteStartArray("diagnostics");
        foreach (PdfDiagnostic x in d)
        {
            w.WriteStartObject();
            w.WriteString("severity", x.Severity.ToString().ToLowerInvariant());
            w.WriteString("message", x.Message);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static IEnumerable<int>? Pages(JsonElement s) => Has(s, "pages") ? s.GetProperty("pages").EnumerateArray().Select(x => x.GetInt32()).ToArray() : null;

    private static PdfStampOptions StampOptions(JsonElement s)
    {
        JsonElement o = Has(s, "options") ? s.GetProperty("options") : default;
        double[] col = Has(o, "color") ? Nums(o.GetProperty("color")) : new double[] { 0, 0, 0 };
        return new PdfStampOptions
        {
            Opacity = Has(o, "opacity") ? Dbl(o, "opacity") : 1,
            RotationDegrees = Has(o, "rotation") ? Dbl(o, "rotation") : 0,
            CenterX = Has(o, "center_x") ? Dbl(o, "center_x") : null,
            CenterY = Has(o, "center_y") ? Dbl(o, "center_y") : null,
            Color = (col[0], col[1], col[2]),
            BlendMode = Enum(o, "blend", PdfBlendMode.Normal),
            Placement = Enum(o, "placement", PdfContentPlacement.Overlay),
        };
    }

    private static PdfGradient Gradient(JsonElement s)
    {
        var stops = new List<PdfGradientStop>();
        foreach (JsonElement st in s.GetProperty("stops").EnumerateArray())
        {
            double[] v = Nums(st.GetProperty("color"));
            PdfGradientColor c = Str(st, "space") switch
            {
                "gray" => PdfGradientColor.Gray(v[0]),
                "rgb" => PdfGradientColor.Rgb(v[0], v[1], v[2]),
                "cmyk" => PdfGradientColor.Cmyk(v[0], v[1], v[2], v[3]),
                _ => throw new ArgumentException("space"),
            };
            stops.Add(new PdfGradientStop(Dbl(st, "position"), c));
        }

        bool es = Bool(s, "extend_start", true);
        bool ee = Bool(s, "extend_end", true);
        return Str(s, "kind") == "radial"
            ? PdfGradient.Radial(Dbl(s, "x0"), Dbl(s, "y0"), Dbl(s, "r0"), Dbl(s, "x1"), Dbl(s, "y1"), Dbl(s, "r1"), stops.ToArray(), es, ee)
            : PdfGradient.Axial(Dbl(s, "x0"), Dbl(s, "y0"), Dbl(s, "x1"), Dbl(s, "y1"), stops.ToArray(), es, ee);
    }

    // ---- saving -----------------------------------------------------------------------------------------

    private void SaveAll(Utf8JsonWriter w, int stepCount)
    {
        JsonElement save = _args.TryGetProperty("save", out JsonElement s) ? s : default;
        string mode = Has(save, "mode") ? Str(save, "mode") : "full";
        w.WriteStartArray("outputs");
        if (_writer != null)
        {
            if (!_finished && !Bool(save, "unfinished", false))
            {
                try
                {
                    _writer.Finish();
                    _finished = true;
                }
                catch (Exception e) when (Classify(e) is { } kind)
                {
                    _failures.Add((stepCount, kind, e.Message.Length > 300 ? e.Message[..300] : e.Message, ""));
                }
            }

            if (_finished)
            {
                w.WriteStringValue(Convert.ToBase64String(_writerOut!.ToArray()));
            }
        }
        else if (mode != "none")
        {
            JsonElement o = Has(save, "options") ? save.GetProperty("options") : default;
            var options = new PdfSaveOptions
            {
                CompressStreams = Bool(o, "compress", false),
                UseObjectStreams = Bool(o, "object_streams", true),
                XrefFormat = Enum(o, "xref", PdfXrefFormat.Auto),
                MinimumVersion = Has(o, "minimum_version") ? Str(o, "minimum_version") : null,
                DocumentId = Has(o, "document_id") ? Convert.FromHexString(Str(o, "document_id")) : null,
            };
            int times = Has(save, "times") ? Int(save, "times") : 1;
            for (int k = 0; k < times; k++)
            {
                try
                {
                    using var ms = new MemoryStream();
                    Main.Save(ms, options);
                    w.WriteStringValue(Convert.ToBase64String(ms.ToArray()));
                }
                catch (Exception e) when (Classify(e) is { } kind)
                {
                    _failures.Add((stepCount, kind, e.Message.Length > 300 ? e.Message[..300] : e.Message, ""));
                    break;
                }
            }
        }

        w.WriteEndArray();
    }
}
