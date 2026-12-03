using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using OnePdf;
using OnePdf.Fonts;

namespace OnePdfKit.Adapter;

internal sealed partial class CreateScript
{
    private sealed class ScriptProvider : IPdfFontProvider
    {
        public Dictionary<string, (byte[] Data, int Face)> Faces { get; } = new(StringComparer.Ordinal);

        public List<PdfFontRequest> Seen { get; } = new();

        public PdfSubstituteFont FindFont(PdfFontRequest request)
        {
            Seen.Add(request);
            foreach (string? key in new string?[] { request.FontName, request.StandardName, request.FamilyName })
            {
                if (key != null && Faces.TryGetValue(key, out (byte[] Data, int Face) f))
                {
                    return new PdfSubstituteFont(f.Data, key, "kit:" + key, f.Face);
                }
            }

            return null!;
        }
    }

    private PdfDictionary FontDict(JsonElement f) =>
        DocOf(f).Pages[Int(f, "page")].Resources.GetDictionary("Font")!.GetDictionary(Str(f, "name"))!;

    private static void Ints(Utf8JsonWriter w, string name, IEnumerable<int>? v) => WriteNums(w, name, v ?? Array.Empty<int>());

    private static void WriteChanges(Utf8JsonWriter w, string name, IEnumerable<PdfFontWidthChange>? ch)
    {
        w.WriteStartArray(name);
        foreach (PdfFontWidthChange c in ch ?? Array.Empty<PdfFontWidthChange>())
        {
            w.WriteStartObject();
            w.WriteNumber("code", c.Code);
            w.WriteNumber("pdf_width", c.PdfWidth);
            w.WriteNumber("program_width", c.ProgramWidth);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static Dictionary<int, string> CodeMap(JsonElement e) =>
        e.EnumerateObject().ToDictionary(p => int.Parse(p.Name, System.Globalization.CultureInfo.InvariantCulture), p => p.Value.GetString()!);

    private PdfFontFile FontFileOf(JsonElement s) => Has(s, "var") ? VarOf<PdfFontFile>(s, "var") : PdfFontFile.Open(File(Str(s, "file")), Has(s, "face_index") ? Int(s, "face_index") : 0);

    private IPdfFontProvider? ProviderOf(JsonElement s) => !Has(s, "provider") ? null : Str(s, "provider") switch
    {
        "package" => FontsPackage.Provider,
        "script" => Var<ScriptProvider>("provider"),
        _ => throw new ArgumentException("provider"),
    };

    private bool FontStep(string op, JsonElement s, Utf8JsonWriter w)
    {
        switch (op)
        {
            case "font_file":
            {
                PdfFontFile f = PdfFontFile.Open(File(Str(s, "file")), Has(s, "face_index") ? Int(s, "face_index") : 0);
                Store(s, f);
                w.WriteString("kind", f.Kind.ToString());
                w.WriteNumber("glyph_count", f.GlyphCount);
                w.WriteNumber("units_per_em", f.UnitsPerEm);
                w.WriteNumber("fs_type", f.FsType);
                w.WriteString("rights", f.EmbeddingRights.ToString());
                w.WriteBoolean("allows_embedding", f.AllowsEmbedding);
                w.WriteBoolean("allows_subsetting", f.AllowsSubsetting);
                w.WriteBoolean("has_glyph_names", f.HasGlyphNames);
                w.WriteBoolean("has_symbolic_cmap", f.HasSymbolicCmap);
                w.WriteBoolean("has_unicode_cmap", f.HasUnicodeCmap);
                w.WriteString("postscript_name", f.PostScriptName);
                w.WriteNumber("data_length", f.Data.Length);
                if (Has(s, "unicode")) { WriteNums(w, "unicode_glyphs", s.GetProperty("unicode").EnumerateArray().Select(x => f.GetGlyphForUnicode(x.GetInt32()))); }
                if (Has(s, "names")) { WriteNums(w, "name_glyphs", s.GetProperty("names").EnumerateArray().Select(x => f.GetGlyphForName(x.GetString()!))); }
                if (Has(s, "symbolic")) { WriteNums(w, "symbolic_glyphs", s.GetProperty("symbolic").EnumerateArray().Select(x => f.GetGlyphForSymbolicCode(x.GetInt32()))); }
                if (Has(s, "glyph_names"))
                {
                    w.WriteStartArray("glyph_names");
                    foreach (JsonElement g in s.GetProperty("glyph_names").EnumerateArray())
                    {
                        w.WriteStringValue(f.GetGlyphName(g.GetInt32()));
                    }

                    w.WriteEndArray();
                }

                if (Has(s, "advances"))
                {
                    int[] glyphs = s.GetProperty("advances").EnumerateArray().Select(x => x.GetInt32()).ToArray();
                    double[] adv = glyphs.Select(g => f.GetAdvanceWidth(g)).ToArray();         // refuses a glyph outside the font
                    w.WriteStartArray("advances");
                    foreach (double a in adv)
                    {
                        w.WriteNumberValue(a);
                    }

                    w.WriteEndArray();
                }

                if (Has(s, "try"))
                {
                    w.WriteStartArray("try_ok");
                    var values = new List<double>();
                    foreach (JsonElement g in s.GetProperty("try").EnumerateArray())
                    {
                        w.WriteBooleanValue(f.TryGetAdvanceWidth(g.GetInt32(), out double v));
                        values.Add(v);
                    }

                    w.WriteEndArray();
                    w.WriteStartArray("try_values");
                    foreach (double v in values)
                    {
                        w.WriteNumberValue(v);
                    }

                    w.WriteEndArray();
                }

                break;
            }

            case "embed_program":
            {
                JsonElement o = Has(s, "options") ? s.GetProperty("options") : default;
                var opt = new PdfFontEmbedOptions
                {
                    Subset = Bool(o, "subset", true),
                    Widths = Enum(o, "widths", PdfFontWidthPolicy.AdjustProgram),
                    MissingGlyphs = Enum(o, "missing", PdfMissingGlyphPolicy.UseNotdef),
                    CidsAreGlyphIds = Bool(o, "cids_are_glyph_ids", false),
                    IgnoreEmbeddingRestrictions = Bool(o, "ignore_restrictions", false),
                    OverrideToUnicode = Bool(o, "override_to_unicode", false),
                    Replace = Bool(o, "replace", false),
                    WriteToUnicode = Bool(o, "write_to_unicode", true),
                    MaxWidthDifference = Has(o, "max_width_difference") ? Dbl(o, "max_width_difference") : 1,
                    Codes = Has(o, "codes") ? o.GetProperty("codes").EnumerateArray().Select(x => x.GetInt32()).ToArray() : null!,
                    CodeToUnicode = Has(o, "code_to_unicode") ? CodeMap(o.GetProperty("code_to_unicode")) : null!,
                    GlyphForCode = Has(o, "glyph_for_code") ? GlyphMap(o.GetProperty("glyph_for_code")) : null!,
                };
                PdfFontEmbedResult r = DocOf(s).EmbedFontProgram(FontDict(s.GetProperty("font")), FontFileOf(s), opt);
                w.WriteString("base_font", r.BaseFont);
                w.WriteBoolean("symbolic", r.Symbolic);
                w.WriteBoolean("to_unicode_written", r.ToUnicodeWritten);
                w.WriteNumber("font_file", r.FontFile.Number);
                Ints(w, "embedded_codes", r.EmbeddedCodes);
                Ints(w, "missing_codes", r.MissingCodes);
                Ints(w, "width_conflicts", r.WidthConflicts);
                Ints(w, "codes_without_unicode", r.CodesWithoutUnicode);
                WriteChanges(w, "width_changes", r.WidthChanges);
                break;
            }

            case "set_to_unicode":
                w.WriteBoolean("changed", DocOf(s).SetToUnicode(FontDict(s.GetProperty("font")), CodeMap(s.GetProperty("entries")), Bool(s, "override", false), Has(s, "code_length") ? Int(s, "code_length") : 0));
                break;
            case "add_missing_tounicode":
            {
                PdfToUnicodeReport r;
                if (Has(s, "choose"))
                {
                    Dictionary<int, string> map = CodeMap(s.GetProperty("choose"));
                    r = DocOf(s).AddMissingToUnicode(new PdfToUnicodeOptions { CodeToText = u => map.TryGetValue(u.Code, out string? t) ? t : null! });
                }
                else
                {
                    r = DocOf(s).AddMissingToUnicode();
                }

                w.WriteNumber("codes_added", r.CodesAdded);
                w.WriteNumber("fonts_changed", r.FontsChanged);
                w.WriteNumber("fonts_with_unknown_codes", r.FontsWithUnknownCodes);
                w.WriteStartArray("entries");
                foreach (PdfToUnicodeEntry e in r.Entries)
                {
                    w.WriteStartObject();
                    w.WriteNumber("object", e.ObjectNumber);
                    w.WriteString("base_font", e.BaseFont);
                    w.WriteNumber("codes_added", e.CodesAdded);
                    w.WriteNumber("codes_from_caller", e.CodesFromCaller);
                    w.WriteBoolean("map_rewritten", e.MapRewritten);
                    Ints(w, "codes_without_unicode", e.CodesWithoutUnicode);
                    w.WriteEndObject();
                }

                w.WriteEndArray();
                break;
            }

            case "match_widths":
            {
                PdfWidthMatchReport r = DocOf(s).MatchEmbeddedFontWidths(new PdfWidthMatchOptions { Tolerance = Has(s, "tolerance") ? Dbl(s, "tolerance") : 0.01 });
                w.WriteNumber("fonts_rewritten", r.FontsRewritten);
                w.WriteStartArray("entries");
                foreach (PdfWidthMatchEntry e in r.Entries)
                {
                    w.WriteStartObject();
                    w.WriteNumber("object", e.ObjectNumber);
                    w.WriteString("base_font", e.BaseFont);
                    w.WriteString("outcome", e.Outcome.ToString());
                    w.WriteString("note", e.Note);
                    WriteChanges(w, "width_changes", e.WidthChanges);
                    Ints(w, "width_conflicts", e.WidthConflicts);
                    w.WriteEndObject();
                }

                w.WriteEndArray();
                break;
            }

            case "provider_setup":
            {
                var p = new ScriptProvider();
                foreach (JsonProperty f in s.GetProperty("faces").EnumerateObject())
                {
                    p.Faces[f.Name] = (File(Str(f.Value, "file")), Has(f.Value, "face_index") ? Int(f.Value, "face_index") : 0);
                }

                _vars["provider"] = p;
                if (Bool(s, "register", false)) { PdfFontProviders.Register(p); }
                if (Bool(s, "on_document", false)) { DocOf(s).FontProvider = p; }
                break;
            }

            case "provider_state":
            {
                w.WriteBoolean("use_system_fonts", PdfFontProviders.UseSystemFonts);
                w.WriteBoolean("default_is_null", PdfFontProviders.Default == null);
                w.WriteBoolean("document_provider_null", _docs.ContainsKey("main") && Main.FontProvider == null);
                if (Has(s, "set_system_fonts")) { PdfFontProviders.UseSystemFonts = s.GetProperty("set_system_fonts").GetBoolean(); w.WriteBoolean("use_system_fonts_after", PdfFontProviders.UseSystemFonts); }
                if (Bool(s, "register_package", false)) { FontsPackage.Register(); w.WriteBoolean("default_is_null_after", PdfFontProviders.Default == null); }
                if (Has(s, "ask"))
                {
                    w.WriteStartArray("answers");
                    foreach (JsonElement q in s.GetProperty("ask").EnumerateArray())
                    {
                        PdfSubstituteFont? a;
                        try
                        {
                            a = PdfFontProviders.Default?.FindFont(Request(q));
                        }
                        catch (Exception e)
                        {
                            w.WriteNullValue();
                            w.WriteEndArray();
                            w.WriteString("find_error", e.GetType().Name + ": " + e.Message);
                            return true;
                        }

                        WriteSubstitute(w, a);
                    }

                    w.WriteEndArray();
                }

                break;
            }

            case "provider_find":
            {
                IPdfFontProvider p = s.TryGetProperty("provider", out JsonElement pv) && pv.GetString() == "script" ? Var<ScriptProvider>("provider") : FontsPackage.Provider;
                w.WriteStartArray("answers");
                foreach (JsonElement q in s.GetProperty("ask").EnumerateArray())
                {
                    WriteSubstitute(w, p.FindFont(Request(q)));
                }

                w.WriteEndArray();
                if (p is ScriptProvider sp)
                {
                    WriteSeen(w, sp);
                }

                break;
            }

            case "package":
            {
                w.WriteString("name", FontsPackage.Name);
                w.WriteStartArray("faces");
                foreach (SubstituteFace f in SubstituteFonts.AllFaces)
                {
                    w.WriteStartObject();
                    w.WriteString("name", f.Name);
                    w.WriteString("family", f.Family);
                    w.WriteBoolean("bold", f.IsBold);
                    w.WriteBoolean("italic", f.IsItalic);
                    ReadOnlyMemory<byte> d = f.GetData();
                    w.WriteNumber("length", d.Length);
                    w.WriteString("magic", Convert.ToHexString(d.Span[..4]));
                    w.WriteString("sha256", Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(d.Span)).ToLowerInvariant());
                    using (System.IO.Stream st = f.OpenRead())
                    {
                        w.WriteNumber("stream_length", st.Length);
                    }

                    w.WriteString("rights", PdfFontFile.Open(d, 0).EmbeddingRights.ToString());
                    w.WriteString("postscript", PdfFontFile.Open(d, 0).PostScriptName);
                    w.WriteEndObject();
                }

                w.WriteEndArray();
                w.WriteStartArray("standard_names");
                foreach (string n in SubstituteFonts.StandardNames) { w.WriteStringValue(n); }
                w.WriteEndArray();
                if (Has(s, "find"))
                {
                    w.WriteStartArray("found");
                    foreach (JsonElement n in s.GetProperty("find").EnumerateArray())
                    {
                        bool ok = SubstituteFonts.TryFind(n.GetString()!, out SubstituteFace? face);
                        w.WriteStartObject();
                        w.WriteString("name", n.GetString());
                        w.WriteBoolean("found", ok);
                        w.WriteString("face", ok ? face!.Name : null);
                        w.WriteStartArray("chain");
                        foreach (SubstituteFace c in SubstituteFonts.GetChain(n.GetString()!) ?? Array.Empty<SubstituteFace>()) { w.WriteStringValue(c.Name); }
                        w.WriteEndArray();
                        w.WriteEndObject();
                    }

                    w.WriteEndArray();
                }

                if (Has(s, "remap")) { WriteNums(w, "remapped", s.GetProperty("remap").EnumerateArray().Select(x => SubstituteFonts.RemapSymbolCodePoint(x.GetInt32()))); }
                break;
            }

            case "embed_substitutes":
            {
                JsonElement o = Has(s, "options") ? s.GetProperty("options") : default;
                Dictionary<string, byte[]>? callerFaces = Has(o, "face_for_font") ? o.GetProperty("face_for_font").EnumerateObject().ToDictionary(p => p.Name, p => File(p.Value.GetString()!)) : null;
                var requests = new List<PdfSubstituteRequest>();
                var opt = new PdfSubstituteEmbedOptions
                {
                    Provider = ProviderOf(o)!,
                    Widths = Enum(o, "widths", PdfFontWidthPolicy.AdjustProgram),
                    Subset = Bool(o, "subset", true),
                    FaceForFont = callerFaces == null ? null! : r =>
                    {
                        requests.Add(r);
                        return callerFaces.TryGetValue(r.FontName, out byte[]? d) ? PdfFontFile.Open(d, 0) : null!;
                    },
                };
                PdfSubstituteEmbedReport rep = DocOf(s).EmbedSubstituteFonts(opt);
                w.WriteBoolean("provider_missing", rep.FontProviderMissing);
                w.WriteNumber("embedded_count", rep.EmbeddedCount);
                w.WriteString("provider_message", rep.ProviderMessage);
                w.WriteStartArray("entries");
                foreach (PdfSubstituteEntry e in rep.Entries)
                {
                    w.WriteStartObject();
                    w.WriteNumber("object", e.ObjectNumber);
                    w.WriteString("base_font", e.BaseFont);
                    w.WriteString("outcome", e.Outcome.ToString());
                    w.WriteString("substitute", e.Substitute);
                    w.WriteString("failure", e.Failure?.ToString());
                    w.WriteString("message", e.Message);
                    w.WriteBoolean("from_caller", e.FromCaller);
                    Ints(w, "missing_codes", e.MissingCodes);
                    Ints(w, "width_conflicts", e.WidthConflicts);
                    WriteChanges(w, "width_changes", e.WidthChanges);
                    w.WriteEndObject();
                }

                w.WriteEndArray();
                if (opt.Provider is ScriptProvider scriptProvider)
                {
                    WriteSeen(w, scriptProvider);
                }

                w.WriteStartArray("caller_requests");
                foreach (PdfSubstituteRequest r in requests)
                {
                    w.WriteStartObject();
                    w.WriteString("font_name", r.FontName);
                    w.WriteString("base_font", r.BaseFont);
                    w.WriteBoolean("bold", r.IsBold);
                    w.WriteBoolean("italic", r.IsItalic);
                    w.WriteBoolean("serif", r.IsSerif);
                    w.WriteBoolean("fixed", r.IsFixedPitch);
                    w.WriteBoolean("symbolic", r.IsSymbolic);
                    w.WriteBoolean("composite", r.IsComposite);
                    w.WriteEndObject();
                }

                w.WriteEndArray();
                break;
            }

            case "find_notdef":
                WriteRuns(w, "runs", DocOf(s).FindNotdefText());
                break;
            case "remove_notdef":
            {
                JsonElement o = Has(s, "options") ? s.GetProperty("options") : default;
                Func<PdfNotdefRun, bool>? include = null;
                if (Has(o, "include_only_font")) { string fn = Str(o, "include_only_font"); include = r => r.BaseFont == fn; }
                if (Has(o, "include_only_page")) { int pg = Int(o, "include_only_page"); include = r => r.PageIndex == pg; }
                PdfNotdefRemoval rm = DocOf(s).RemoveNotdefText(new PdfNotdefRemoveOptions { Scope = Enum(o, "scope", PdfNotdefScope.Invisible), DryRun = Bool(o, "dry_run", false), Include = include! });
                w.WriteNumber("glyphs_removed", rm.GlyphsRemoved);
                w.WriteNumber("operators_changed", rm.OperatorsChanged);
                w.WriteNumber("streams_changed", rm.StreamsChanged);
                WriteRuns(w, "removed", rm.Removed);
                w.WriteStartArray("kept");
                foreach (PdfNotdefKept k in rm.Kept)
                {
                    w.WriteStartObject();
                    w.WriteString("reason", k.Reason.ToString());
                    w.WriteString("font", k.Run.BaseFont);
                    w.WriteNumber("page", k.Run.PageIndex);
                    w.WriteString("text", k.Run.Text);
                    w.WriteEndObject();
                }

                w.WriteEndArray();
                break;
            }

            default:
                return false;
        }

        return true;
    }

    private static Func<int, int> GlyphMap(JsonElement e)
    {
        Dictionary<int, int> m = e.EnumerateObject().ToDictionary(p => int.Parse(p.Name, System.Globalization.CultureInfo.InvariantCulture), p => p.Value.GetInt32());
        return code => m.TryGetValue(code, out int g) ? g : -1;
    }

    /// <summary>A request as the library builds it: every name is filled in, so a script that gives one name gets the others from it.</summary>
    private static PdfFontRequest Request(JsonElement q)
    {
        string? fontName = Has(q, "font_name") ? Str(q, "font_name") : null;
        string? family = Has(q, "family") ? Str(q, "family") : null;
        string? standard = Has(q, "standard") ? Str(q, "standard") : null;
        fontName ??= standard ?? family ?? "";
        return new PdfFontRequest
        {
            FontName = fontName,
            FamilyName = family ?? fontName,
            StandardName = standard!,
            CidOrdering = Has(q, "ordering") ? Str(q, "ordering") : null!,
            IsBold = Bool(q, "bold", false),
            IsItalic = Bool(q, "italic", false),
            IsSerif = Bool(q, "serif", false),
            IsFixedPitch = Bool(q, "fixed", false),
            IsSymbolic = Bool(q, "symbolic", false),
            IsVertical = Bool(q, "vertical", false),
        };
    }

    private static void WriteSeen(Utf8JsonWriter w, ScriptProvider sp)
    {
            w.WriteStartArray("seen");
            foreach (PdfFontRequest r in sp.Seen)
            {
                w.WriteStartObject();
                w.WriteString("font_name", r.FontName);
                w.WriteString("family", r.FamilyName);
                w.WriteString("standard", r.StandardName);
                w.WriteString("ordering", r.CidOrdering);
                w.WriteBoolean("bold", r.IsBold);
                w.WriteBoolean("italic", r.IsItalic);
                w.WriteBoolean("serif", r.IsSerif);
                w.WriteBoolean("fixed", r.IsFixedPitch);
                w.WriteBoolean("symbolic", r.IsSymbolic);
                w.WriteBoolean("vertical", r.IsVertical);
                w.WriteEndObject();
            }

            w.WriteEndArray();
    }

    private static void WriteSubstitute(Utf8JsonWriter w, PdfSubstituteFont? a)
    {
        if (a == null)
        {
            w.WriteNullValue();
            return;
        }

        w.WriteStartObject();
        w.WriteString("name", a.Name);
        w.WriteString("cache_key", a.CacheKey);
        w.WriteNumber("face_index", a.FaceIndex);
        w.WriteNumber("length", a.Data.Length);
        w.WriteNumber("fallbacks", a.Fallbacks?.Count ?? 0);
        w.WriteBoolean("has_code_point_map", a.MapCodePoint != null);
        if (a.MapCodePoint != null)
        {
            w.WriteStartArray("mapped");
            foreach (int cp in new[] { 0x41, 0x61, 0x391, 0x3B1, 0x2022 })
            {
                w.WriteNumberValue(a.MapCodePoint(cp));
            }

            w.WriteEndArray();
        }

        w.WriteEndObject();
    }

    private static void WriteRuns(Utf8JsonWriter w, string name, IEnumerable<PdfNotdefRun> runs)
    {
        w.WriteStartArray(name);
        foreach (PdfNotdefRun r in runs)
        {
            w.WriteStartObject();
            w.WriteString("source", r.Source.ToString());
            w.WriteNumber("page", r.PageIndex);
            w.WriteString("font", r.BaseFont);
            w.WriteString("font_resource", r.FontResource);
            w.WriteString("render_mode", r.RenderMode.ToString());
            w.WriteBoolean("visible", r.IsVisible);
            w.WriteBoolean("oc_visible", r.OptionalContentVisible);
            Ints(w, "codes", r.Codes);
            Ints(w, "shown_codes", r.ShownCodes);
            w.WriteString("text", r.Text);
            w.WriteString("notdef_text", r.NotdefText);
            w.WriteStartArray("groups");
            foreach (string g in r.OptionalContentGroups ?? Array.Empty<string>()) { w.WriteStringValue(g); }
            w.WriteEndArray();
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }
}
