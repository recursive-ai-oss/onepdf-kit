using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using OnePdf;
using OnePdf.Fonts;

namespace OnePdfKit.Adapter;

/// <summary>`pdfa_work`: a script of PDF/A calls on one document: check, prepare, save, report the identification
/// (docs/suite-pdfa.md). The kit judges the saved bytes with veraPDF and qpdf; this class only performs the calls and
/// reports what the library said, including the violations it listed and the saves it refused.</summary>
internal sealed class PdfAOperation : IOperation
{
    public string Name => "pdfa_work";

    public IEnumerable<string> Capabilities => new string[0];

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        JsonElement open = args.TryGetProperty("open", out JsonElement o) ? o : default;
        PdfOpenOptions oo = new()
        {
            AllowEditing = !(open.ValueKind == JsonValueKind.Object && open.TryGetProperty("editing", out JsonElement e) && !e.GetBoolean()),
            Password = open.ValueKind == JsonValueKind.Object && open.TryGetProperty("password", out JsonElement p) ? p.GetString() : null,
        };
        bool create = args.TryGetProperty("create", out JsonElement cr) && cr.ValueKind == JsonValueKind.True;
        using PdfDocument doc = create ? PdfDocument.CreateEmpty(new PdfOpenOptions()) : PdfDocument.Open(req.Input, oo);
        if (args.TryGetProperty("provider", out JsonElement prov) && prov.GetString() == "package")
        {
            doc.FontProvider = FontsPackage.Provider;
        }

        var failures = new List<(int Step, string Kind, string Message)>();
        var outputs = new List<byte[]>();
        w.WriteStartArray("steps");
        int index = 0;
        foreach (JsonElement step in args.GetProperty("steps").EnumerateArray())
        {
            w.WriteStartObject();
            string act = step.GetProperty("do").GetString()!;
            w.WriteString("do", act);
            try
            {
                Step(doc, act, step, w, outputs, req);
            }
            catch (PdfAException ex)
            {
                w.WriteBoolean("refused", true);
                Violations(w, ex.Violations);
                failures.Add((index, "pdfa", Cut(ex.Message)));
            }
            catch (Exception ex) when (Kind(ex) is { } kind)
            {
                failures.Add((index, kind, Cut(ex.Message)));
            }

            w.WriteEndObject();
            index++;
        }

        w.WriteEndArray();
        w.WriteStartArray("outputs");
        foreach (byte[] b in outputs)
        {
            w.WriteStringValue(Convert.ToBase64String(b));
        }

        w.WriteEndArray();
        w.WriteStartArray("failures");
        foreach ((int s, string k, string m) in failures)
        {
            w.WriteStartObject();
            w.WriteNumber("step", s);
            w.WriteString("kind", k);
            w.WriteString("message", m);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static string Cut(string s) => s.Length > 300 ? s[..300] : s;

    private static string? Kind(Exception e) => e switch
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

    internal static PdfAOptions Options(JsonElement s)
    {
        JsonElement o = s.TryGetProperty("options", out JsonElement x) ? x : default;
        if (o.ValueKind != JsonValueKind.Object)
        {
            return new PdfAOptions();
        }

        PdfAPart part = o.TryGetProperty("part", out JsonElement pe) ? (PdfAPart)pe.GetInt32() : PdfAPart.Part2;
        PdfAConformance conf = o.TryGetProperty("conformance", out JsonElement ce) ? ParseConformance(ce.GetString()!) : PdfAConformance.B;
        bool lib = !o.TryGetProperty("library_fonts", out JsonElement le) || le.GetBoolean();
        bool sub = o.TryGetProperty("substitute_fonts", out JsonElement se) && se.GetBoolean();
        string? lang = o.TryGetProperty("language", out JsonElement ge) ? ge.GetString() : null;
        return new PdfAOptions { Part = part, Conformance = conf, EmbedLibraryFonts = lib, EmbedSubstituteFonts = sub, Language = lang };
    }

    internal static PdfAConformance ParseConformance(string s) => s switch
    {
        "B" => PdfAConformance.B,
        "U" => PdfAConformance.U,
        "A" => PdfAConformance.A,
        _ => throw new UnsupportedCase("conformance " + s),
    };

    private static void Step(PdfDocument doc, string act, JsonElement step, Utf8JsonWriter w, List<byte[]> outputs, Request req)
    {
        switch (act)
        {
            case "set_info":
                doc.SetInfo(step.GetProperty("key").GetString()!, step.GetProperty("value").GetString()!);
                break;
            case "blank_page":
                doc.InsertBlankPage(0, step.GetProperty("width").GetDouble(), step.GetProperty("height").GetDouble());
                break;
            case "std_text":
                {
                    PdfCreatedFont font = doc.AddStandardFont(step.GetProperty("font").GetString()!);
                    using PdfPageContentBuilder cb = doc.Pages[0].BeginContent();
                    cb.SetFont(font, step.GetProperty("size").GetDouble());
                    cb.DrawText(step.GetProperty("text").GetString()!, step.GetProperty("x").GetDouble(), step.GetProperty("y").GetDouble());
                    cb.Commit();
                    break;
                }
            case "font_text":
                {
                    byte[] program = Convert.FromBase64String(req.Root.GetProperty("inputs").GetProperty(step.GetProperty("file").GetString()!).GetString()!);
                    PdfCreatedFont font = doc.AddFont(program, new PdfEmbedFontOptions());
                    using PdfPageContentBuilder cb = doc.Pages[0].BeginContent();
                    cb.SetFont(font, step.GetProperty("size").GetDouble());
                    cb.DrawText(step.GetProperty("text").GetString()!, step.GetProperty("x").GetDouble(), step.GetProperty("y").GetDouble());
                    cb.Commit();
                    break;
                }
            case "check":
                Violations(w, doc.CheckPdfA(Options(step)));
                break;
            case "prepare":
                Violations(w, doc.PreparePdfA(Options(step)));
                break;
            case "name":
                w.WriteString("name", Options(step).Name);
                break;
            case "xmp":
                {
                    XmpMetadata? x = doc.Xmp;
                    w.WriteBoolean("present", x != null);
                    if (x != null)
                    {
                        w.WriteBoolean("well_formed", x.IsWellFormed);
                        if (x.PdfAPart is int part)
                        {
                            w.WriteNumber("part", part);
                        }

                        if (x.PdfAConformance is { } c)
                        {
                            w.WriteString("conformance", c);
                        }

                        if (x.Title is { } t)
                        {
                            w.WriteString("title", t);
                        }
                    }

                    break;
                }
            case "save":
                {
                    PdfSaveOptions so = SaveOptions(step);
                    using var ms = new MemoryStream();
                    if (step.TryGetProperty("incremental", out JsonElement inc) && inc.ValueKind == JsonValueKind.True)
                    {
                        doc.SaveIncremental(ms, so);
                    }
                    else
                    {
                        doc.Save(ms, so);
                    }

                    outputs.Add(ms.ToArray());
                    w.WriteNumber("output", outputs.Count - 1);
                    break;
                }
            default:
                throw new UnsupportedCase("step " + act);
        }
    }

    private static PdfSaveOptions SaveOptions(JsonElement step)
    {
        PdfAOptions? a = step.TryGetProperty("pdfa", out JsonElement pa) && pa.ValueKind == JsonValueKind.False ? null : Options(step);
        PdfUAOptions? ua = step.TryGetProperty("pdfua", out JsonElement u) && u.ValueKind == JsonValueKind.True ? new PdfUAOptions() : null;
        PdfEncryptionAction enc = PdfEncryptionAction.Keep;
        if (step.TryGetProperty("encryption", out JsonElement ee))
        {
            enc = ee.GetString() switch
            {
                "remove" => PdfEncryptionAction.Remove,
                "set" => PdfEncryptionAction.Set,
                _ => PdfEncryptionAction.Keep,
            };
        }

        byte[]? id = step.TryGetProperty("document_id", out JsonElement ie) ? Convert.FromHexString(ie.GetString()!) : null;
        return new PdfSaveOptions { PdfA = a, PdfUA = ua, Encryption = enc, DocumentId = id };
    }

    internal static void Violations(Utf8JsonWriter w, IReadOnlyList<PdfAViolation> list)
    {
        w.WriteStartArray("violations");
        foreach (PdfAViolation v in list)
        {
            w.WriteStartObject();
            w.WriteString("clause", v.Clause);
            w.WriteString("message", v.Message);
            w.WriteNumber("object", v.ObjectNumber);
            w.WriteNumber("page", v.PageIndex);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }
}
