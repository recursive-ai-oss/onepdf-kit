using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using OnePdf;
using OnePdf.Fonts;

namespace OnePdfKit.Adapter;

/// <summary>`pdfa_convert`: convert one file to PDF/A through PdfAConverter or PdfDocument.ConvertToPdfA
/// (docs/suite-convert.md) and report the result's changes, warnings and profile, or the refusal.</summary>
internal sealed class ConvertOperation : IOperation
{
    public string Name => "pdfa_convert";

    public IEnumerable<string> Capabilities => new string[0];

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        JsonElement o = args.TryGetProperty("options", out JsonElement x) ? x : default;
        bool Has(string k) => o.ValueKind == JsonValueKind.Object && o.TryGetProperty(k, out _);
        bool Bool(string k, bool d) => Has(k) ? o.GetProperty(k).GetBoolean() : d;
        PdfAConversionOptions opts = new()
        {
            Part = Has("part") ? (PdfAPart)o.GetProperty("part").GetInt32() : PdfAPart.Part2,
            Conformance = Has("conformance") ? PdfAOperation.ParseConformance(o.GetProperty("conformance").GetString()!) : PdfAConformance.B,
            EmbedSubstituteFonts = Bool("substitute_fonts", true),
            SubstituteUnknownFonts = Bool("unknown_fonts", true),
            RemoveForbiddenFeatures = Bool("remove_forbidden", true),
            DocumentId = Has("document_id") ? Convert.FromHexString(o.GetProperty("document_id").GetString()!) : null,
            Language = Has("language") ? o.GetProperty("language").GetString() : null,
            Password = Has("password") ? o.GetProperty("password").GetString() : null,
            FontProvider = Has("provider") && o.GetProperty("provider").GetString() == "package" ? FontsPackage.Provider : null,
        };
        string via = args.TryGetProperty("via", out JsonElement v) ? v.GetString()! : "stream";
        var failures = new List<(string Kind, string Message)>();
        PdfAConversionResult? result = null;
        byte[] output = Array.Empty<byte>();
        long written = 0;
        bool existingKept = true;
        w.WriteStartArray("steps");
        w.WriteStartObject();
        try
        {
            switch (via)
            {
                case "stream":
                    {
                        using var ms = new MemoryStream();
                        try
                        {
                            result = PdfAConverter.Convert(new MemoryStream(req.Input), ms, opts);
                        }
                        finally
                        {
                            written = ms.Length;
                            output = ms.ToArray();
                        }

                        break;
                    }
                case "document":
                    {
                        PdfOpenOptions oo = new() { Password = opts.Password, AllowEditing = !(args.TryGetProperty("editing", out JsonElement ed) && ed.ValueKind == JsonValueKind.False) };
                        using PdfDocument doc = PdfDocument.Open(req.Input, oo);
                        SetDocumentProvider(doc, args);
                        using var ms = new MemoryStream();
                        try
                        {
                            result = doc.ConvertToPdfA(ms, opts);
                        }
                        finally
                        {
                            written = ms.Length;
                            output = ms.ToArray();
                        }

                        break;
                    }
                case "path":
                case "document_path":
                    {
                        string inPath = OpenSupport.TempFile(req.Input);
                        string outPath = inPath + ".out.pdf";
                        byte[] sentinel = System.Text.Encoding.ASCII.GetBytes("existing output, not to be replaced");
                        File.WriteAllBytes(outPath, sentinel);
                        try
                        {
                            if (via == "path")
                            {
                                result = PdfAConverter.Convert(inPath, outPath, opts);
                            }
                            else
                            {
                                using PdfDocument doc = PdfDocument.Open(inPath, new PdfOpenOptions { Password = opts.Password, AllowEditing = true });
                                SetDocumentProvider(doc, args);
                                result = doc.ConvertToPdfA(outPath, opts);
                            }
                        }
                        finally
                        {
                            byte[] now = File.ReadAllBytes(outPath);
                            existingKept = now.AsSpan().SequenceEqual(sentinel);
                            output = existingKept ? Array.Empty<byte>() : now;
                            written = existingKept ? 0 : now.Length;
                            File.Delete(inPath);
                            File.Delete(outPath);
                        }

                        break;
                    }
                default:
                    throw new UnsupportedCase("via " + via);
            }

            w.WriteStartArray("changes");
            foreach (PdfAChange c in result.Changes)
            {
                w.WriteStartObject();
                w.WriteString("kind", c.Kind.ToString());
                w.WriteNumber("count", c.Count);
                w.WriteString("description", c.Description);
                w.WriteEndObject();
            }

            w.WriteEndArray();
            w.WriteStartArray("warnings");
            foreach (string s in result.Warnings)
            {
                w.WriteStringValue(s);
            }

            w.WriteEndArray();
            w.WriteString("profile", result.Profile);
        }
        catch (PdfAException ex)
        {
            w.WriteBoolean("refused", true);
            PdfAOperation.Violations(w, ex.Violations);
            failures.Add(("pdfa", Cut(ex.Message)));
        }
        catch (Exception ex) when (Kind(ex) is { } kind)
        {
            failures.Add((kind, Cut(ex.Message)));
        }

        w.WriteNumber("bytes_written", written);
        if (via is "path" or "document_path")
        {
            w.WriteBoolean("existing_output_kept", existingKept);
        }

        w.WriteEndObject();
        w.WriteEndArray();
        w.WriteStartArray("outputs");
        if (result != null)
        {
            w.WriteStringValue(Convert.ToBase64String(output));
        }

        w.WriteEndArray();
        w.WriteStartArray("failures");
        foreach ((string k, string m) in failures)
        {
            w.WriteStartObject();
            w.WriteNumber("step", 0);
            w.WriteString("kind", k);
            w.WriteString("message", m);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static void SetDocumentProvider(PdfDocument doc, JsonElement args)
    {
        if (args.TryGetProperty("document_provider", out JsonElement p) && p.GetString() == "package")
        {
            doc.FontProvider = FontsPackage.Provider;
        }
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
}
