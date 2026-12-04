using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`inspect`: open the file with the given options and report what the library reads and what it repaired:
/// objects, trailer, diagnostics, pages, lost pages, encryption data, limits, metadata size and the result of
/// interpreting one page into a counting device (docs/suite-repair.md, docs/suite-decrypt.md).</summary>
internal sealed class InspectOperation : IOperation
{
    public string Name => "inspect";

    public IEnumerable<string> Capabilities => new[]
    {
        "inspect:diagnostics", "inspect:pages", "inspect:encryption", "inspect:limits", "inspect:metadata", "inspect:interpret",
    };

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        PdfOpenOptions options = InspectOpen.Build(args);
        using PdfDocument doc = PdfDocument.Open(req.Input, options);

        if (doc.Version is { } v)
        {
            w.WriteString("version", v);
        }
        else
        {
            w.WriteNull("version");
        }

        w.WriteBoolean("encrypted", doc.IsEncrypted);
        w.WritePropertyName("trailer");
        Canonical.DictBody(w, doc.Trailer);

        w.WriteStartArray("objects");
        if (args.TryGetProperty("probe", out JsonElement probe))
        {
            int first = probe[0].GetInt32(), last = probe[1].GetInt32();
            for (int n = first; n <= last; n++)
            {
                PdfObject? o = doc.GetObject(n);
                if (o is null or PdfNull)
                {
                    continue;
                }

                w.WriteStartObject();
                w.WriteNumber("number", n);
                w.WriteNumber("generation", o.Reference?.Generation ?? 0);
                w.WriteNumber("container", o.ContainerObjectNumber);
                w.WriteNumber("offset", o.SourceOffset);
                w.WritePropertyName("value");
                Canonical.Value(w, o);
                w.WriteEndObject();
            }
        }

        w.WriteEndArray();

        if (args.TryGetProperty("resolve", out JsonElement rs))
        {
            Resolve(w, doc, rs);
        }

        if (args.TryGetProperty("catalog", out JsonElement cat) && cat.GetBoolean())
        {
            w.WritePropertyName("catalog");
            Canonical.DictBody(w, doc.Catalog);
        }

        if (args.TryGetProperty("pages", out JsonElement pg) && pg.GetBoolean())
        {
            Pages(w, doc);
        }

        if (args.TryGetProperty("interpret", out JsonElement ip))
        {
            Interpret(w, doc, ip);
        }

        if (args.TryGetProperty("metadata", out JsonElement md) && md.GetBoolean())
        {
            XmpMetadata? x = doc.Xmp;
            w.WriteStartObject("metadata");
            w.WriteBoolean("present", x is not null);
            w.WriteNumber("bytes", x?.RawBytes.Length ?? 0);
            w.WriteEndObject();
        }

        if (doc.IsEncrypted && doc.Encryption is { } e)
        {
            Encryption(w, e);
        }

        AccessAndPermissions(w, doc);

        if (args.TryGetProperty("limits", out JsonElement lm) && lm.GetBoolean())
        {
            Limits(w, doc.Limits);
        }

        // Last, so that everything the requests above made the library read is included.
        w.WriteStartArray("diagnostics");
        foreach (PdfDiagnostic d in doc.Diagnostics)
        {
            w.WriteStartObject();
            w.WriteString("severity", d.Severity switch { PdfSeverity.Info => "info", PdfSeverity.Warning => "warning", _ => "error" });
            if (d.ObjectNumber > 0)
            {
                w.WriteNumber("object", d.ObjectNumber);
            }
            else
            {
                w.WriteNull("object");
            }

            if (d.Offset >= 0)
            {
                w.WriteNumber("offset", d.Offset);
            }
            else
            {
                w.WriteNull("offset");
            }

            w.WriteString("message", d.Message ?? "");
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    /// <summary>Follows the reference stored under a key of an object, as `Resolve` does (docs/suite-repair.md).</summary>
    private static void Resolve(Utf8JsonWriter w, PdfDocument doc, JsonElement list)
    {
        w.WriteStartArray("resolved");
        foreach (JsonElement item in list.EnumerateArray())
        {
            int n = item.GetProperty("object").GetInt32();
            string key = item.GetProperty("key").GetString()!;
            w.WriteStartObject();
            w.WriteNumber("object", n);
            w.WriteString("key", key);
            w.WritePropertyName("value");
            PdfObject? raw = (doc.GetObject(n) as PdfDictionary)?.GetRaw(key);
            PdfObject? v = raw is null ? null : doc.Resolve(raw);
            if (v is null or PdfNull)
            {
                w.WriteNullValue();
            }
            else
            {
                Canonical.Value(w, v);
            }

            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static void Pages(Utf8JsonWriter w, PdfDocument doc)
    {
        w.WriteNumber("page_count", doc.PageCount);
        w.WriteStartArray("pages");
        for (int i = 0; i < doc.Pages.Count && i < 1000; i++)
        {
            PdfPage p = doc.Pages[i];
            w.WriteStartObject();
            w.WriteNumber("index", i);
            Rect(w, "media_box", p.MediaBox);
            Rect(w, "crop_box", p.CropBox);
            w.WriteNumber("rotate", p.Rotate);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteStartArray("lost_pages");
        foreach (PdfLostPage l in doc.LostPages)
        {
            w.WriteStartObject();
            w.WriteNumber("index", l.Index);
            w.WriteString("reason", l.Reason switch
            {
                PdfLostPageReason.Null => "null",
                PdfLostPageReason.MissingObject => "missing-object",
                PdfLostPageReason.NotADictionary => "not-a-dictionary",
                PdfLostPageReason.NotAPage => "not-a-page",
                PdfLostPageReason.Repeated => "repeated",
                _ => "too-deep",
            });
            if (l.ObjectNumber is { } on)
            {
                w.WriteNumber("object", on);
            }
            else
            {
                w.WriteNull("object");
            }

            if (l.ParentObjectNumber is { } pn)
            {
                w.WriteNumber("parent", pn);
            }
            else
            {
                w.WriteNull("parent");
            }

            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static void Rect(Utf8JsonWriter w, string name, PdfRectangle r)
    {
        w.WriteStartArray(name);
        w.WriteNumberValue(r.Left);
        w.WriteNumberValue(r.Bottom);
        w.WriteNumberValue(r.Right);
        w.WriteNumberValue(r.Top);
        w.WriteEndArray();
    }

    private static void Encryption(Utf8JsonWriter w, PdfEncryptionInfo e)
    {
        w.WriteStartObject("encryption");
        w.WriteNumber("version", e.Version);
        w.WriteNumber("revision", e.Revision);
        w.WriteNumber("key_bits", e.KeyLengthBits);
        w.WriteString("cipher", e.Cipher switch { PdfCipher.Rc4 => "rc4", PdfCipher.Aes128 => "aes128", PdfCipher.Aes256 => "aes256", _ => "none" });
        w.WriteBoolean("encrypt_metadata", e.EncryptMetadata);
        w.WriteNumber("raw_permissions", e.RawPermissions);
        if (e.PermsEntryValid is { } pv)
        {
            w.WriteBoolean("perms_valid", pv);
        }
        else
        {
            w.WriteNull("perms_valid");
        }

        w.WriteEndObject();
    }

    private static void AccessAndPermissions(Utf8JsonWriter w, PdfDocument doc)
    {
        w.WriteString("access", doc.AccessLevel switch { PdfAccessLevel.Owner => "owner", PdfAccessLevel.User => "user", _ => "none" });
        PdfPermissions p = doc.Permissions;
        w.WriteStartObject("permissions");
        w.WriteBoolean("print", p.HasFlag(PdfPermissions.Print));
        w.WriteBoolean("modify", p.HasFlag(PdfPermissions.ModifyContents));
        w.WriteBoolean("copy", p.HasFlag(PdfPermissions.CopyContent));
        w.WriteBoolean("annotate", p.HasFlag(PdfPermissions.ModifyAnnotations));
        w.WriteBoolean("fill_forms", p.HasFlag(PdfPermissions.FillForms));
        w.WriteBoolean("accessibility", p.HasFlag(PdfPermissions.ExtractForAccessibility));
        w.WriteBoolean("assemble", p.HasFlag(PdfPermissions.AssembleDocument));
        w.WriteBoolean("print_high", p.HasFlag(PdfPermissions.PrintHighQuality));
        w.WriteEndObject();
    }

    private static void Limits(Utf8JsonWriter w, PdfLimits l)
    {
        w.WriteStartObject("limits");
        w.WriteNumber("max_objects", l.MaxObjects);
        w.WriteNumber("max_nesting_depth", l.MaxNestingDepth);
        w.WriteNumber("max_recursion_depth", l.MaxRecursionDepth);
        w.WriteNumber("max_decoded_stream_bytes", l.MaxDecodedStreamBytes);
        w.WriteNumber("max_expansion_ratio", l.MaxExpansionRatio);
        w.WriteNumber("expansion_check_threshold", l.ExpansionCheckThreshold);
        w.WriteNumber("max_operators_per_page", l.MaxOperatorsPerPage);
        w.WriteNumber("max_type4_operations", l.MaxType4Operations);
        w.WriteNumber("max_image_pixels", l.MaxImagePixels);
        w.WriteNumber("max_metadata_bytes", l.MaxMetadataBytes);
        w.WriteNumber("max_appearance_items", l.MaxAppearanceItems);
        w.WriteNumber("max_appearance_text", l.MaxAppearanceText);
        w.WriteNumber("max_draw_calls_per_page", l.MaxDrawCallsPerPage);
        w.WriteNumber("max_glyphs_per_page", l.MaxGlyphsPerPage);
        w.WriteNumber("max_filter_chain_length", l.MaxFilterChainLength);
        w.WriteEndObject();
    }

    private static void Interpret(Utf8JsonWriter w, PdfDocument doc, JsonElement spec)
    {
        int index = spec.TryGetProperty("page", out JsonElement pi) ? pi.GetInt32() : 0;
        bool generate = !spec.TryGetProperty("generate_appearances", out JsonElement ga) || ga.GetBoolean();
        var device = new CountingDevice();
        string status = "ok";
        try
        {
            PdfPage page = doc.Pages[index];
            page.Interpret(device, new PdfInterpretOptions { GenerateAppearances = generate });
        }
        catch (PdfLimitException)
        {
            status = "limit";
        }
        catch (PdfFormatException)
        {
            status = "format";
        }
        catch (PdfException)
        {
            status = "other";
        }

        w.WriteStartObject("interpret");
        w.WriteString("status", status);
        w.WriteNumber("fills", device.Fills);
        w.WriteNumber("strokes", device.Strokes);
        w.WriteNumber("glyphs", device.Glyphs);
        w.WriteStartArray("fill_colors");
        foreach (double[] c in device.FillColors)
        {
            w.WriteStartArray();
            foreach (double x in c)
            {
                w.WriteNumberValue(Math.Round(x, 4));
            }

            w.WriteEndArray();
        }

        w.WriteEndArray();
        w.WriteStartArray("images");
        foreach ((int wd, int ht, string st) in device.Images)
        {
            w.WriteStartObject();
            w.WriteNumber("width", wd);
            w.WriteNumber("height", ht);
            w.WriteString("status", st);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteStartArray("shadings");
        foreach ((int type, bool flagged) in device.Shadings)
        {
            w.WriteStartObject();
            w.WriteNumber("type", type);
            w.WriteBoolean("function_limit_exceeded", flagged);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteEndObject();
    }

    private sealed class CountingDevice : PdfDevice
    {
        public int Fills, Strokes, Glyphs;
        public List<double[]> FillColors { get; } = new();
        public List<(int, int, string)> Images { get; } = new();
        public List<(int, bool)> Shadings { get; } = new();

        public override void PaintShading(PdfShading shading, in PdfGraphicsState state)
        {
            // A device evaluates the shading's function to paint it; the flag says whether that evaluation was stopped.
            if (shading.HasFunction && shading.ParameterCount == 1)
            {
                shading.Evaluate(new[] { 0.5 }, new double[Math.Max(1, shading.ColorComponentCount)]);
            }

            Shadings.Add((shading.ShadingType, shading.FunctionLimitExceeded));
        }

        public override void FillPath(in PdfPath path, bool evenOdd, in PdfGraphicsState state)
        {
            Fills++;
            FillColors.Add(Components(state.FillColor));
        }

        public override void StrokePath(in PdfPath path, in PdfGraphicsState state) => Strokes++;

        public override void FillStrokePath(in PdfPath path, bool evenOdd, in PdfGraphicsState state)
        {
            Fills++;
            Strokes++;
            FillColors.Add(Components(state.FillColor));
        }

        public override void ShowGlyphRun(in PdfGlyphRun run, in PdfGraphicsState state) => Glyphs += run.Glyphs.Length;

        public override void DrawImage(in PdfImage image, in PdfGraphicsState state)
        {
            string st = "ok";
            try
            {
                image.GetData(new PdfImageOptions(), default);
            }
            catch (PdfLimitException)
            {
                st = "limit";
            }
            catch (PdfException)
            {
                st = "format";
            }

            Images.Add((image.TargetWidth, image.TargetHeight, st));
        }

        private static double[] Components(PdfColor c)
        {
            var a = new double[c.ComponentCount];
            for (int i = 0; i < a.Length; i++)
            {
                a[i] = c[i];
            }

            return a;
        }
    }
}

/// <summary>Builds <see cref="PdfOpenOptions"/> from the request's `open` object (strict, password, limits).</summary>
internal static class InspectOpen
{
    public static PdfOpenOptions Build(JsonElement args)
    {
        bool strict = false;
        string? password = null;
        PdfLimits? limits = null;
        if (args.TryGetProperty("open", out JsonElement open))
        {
            if (open.TryGetProperty("strict", out JsonElement st))
            {
                strict = st.GetBoolean();
            }

            if (open.TryGetProperty("password", out JsonElement pw))
            {
                password = pw.GetString();
            }

            if (open.TryGetProperty("limits", out JsonElement lm))
            {
                limits = Limits(lm);
            }
        }

        var options = new PdfOpenOptions { Strict = strict, Password = password };
        return limits is null ? options : options with { Limits = limits };
    }

    private static PdfLimits Limits(JsonElement lm)
    {
        PdfLimits l = lm.TryGetProperty("unrestricted", out JsonElement u) && u.GetBoolean() ? PdfLimits.Unrestricted : PdfLimits.Default;
        foreach (JsonProperty p in lm.EnumerateObject())
        {
            long v = p.Value.ValueKind == JsonValueKind.Number ? p.Value.GetInt64() : 0;
            switch (p.Name)
            {
                case "unrestricted": break;
                case "max_objects": l = l with { MaxObjects = (int)v }; break;
                case "max_nesting_depth": l = l with { MaxNestingDepth = (int)v }; break;
                case "max_recursion_depth": l = l with { MaxRecursionDepth = (int)v }; break;
                case "max_decoded_stream_bytes": l = l with { MaxDecodedStreamBytes = v }; break;
                case "max_expansion_ratio": l = l with { MaxExpansionRatio = v }; break;
                case "expansion_check_threshold": l = l with { ExpansionCheckThreshold = v }; break;
                case "max_operators_per_page": l = l with { MaxOperatorsPerPage = v }; break;
                case "max_type4_operations": l = l with { MaxType4Operations = v }; break;
                case "max_image_pixels": l = l with { MaxImagePixels = v }; break;
                case "max_metadata_bytes": l = l with { MaxMetadataBytes = (int)v }; break;
                case "max_appearance_items": l = l with { MaxAppearanceItems = (int)v }; break;
                case "max_appearance_text": l = l with { MaxAppearanceText = (int)v }; break;
                case "max_draw_calls_per_page": l = l with { MaxDrawCallsPerPage = v }; break;
                case "max_glyphs_per_page": l = l with { MaxGlyphsPerPage = v }; break;
                case "max_filter_chain_length": l = l with { MaxFilterChainLength = (int)v }; break;
                default: throw new UnsupportedCase("limit " + p.Name);
            }
        }

        return l;
    }
}
