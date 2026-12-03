using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`sig_write`: a script of signing steps, each producing a file (docs/suite-sign.md). A step opens the
/// previous output (or the input) for editing and signs, time-stamps, or reserves and fills a signature.</summary>
internal sealed class SigWriteOperation : IOperation
{
    private readonly List<byte[]> _outputs = new();
    private readonly List<(int Step, string Kind, string Message, int Required)> _failures = new();
    private readonly Dictionary<int, PdfSignaturePlaceholder> _placeholders = new();

    public string Name => "sig_write";

    public IEnumerable<string> Capabilities => new string[0];

    public void Run(Request req, Utf8JsonWriter w)
    {
        _outputs.Clear();
        _failures.Clear();
        _placeholders.Clear();
        JsonElement steps = req.Args.GetProperty("steps");
        byte[] current = req.Input;
        w.WriteStartArray("steps");
        int index = 0;
        foreach (JsonElement step in steps.EnumerateArray())
        {
            w.WriteStartObject();
            try
            {
                byte[] source = step.TryGetProperty("from", out JsonElement f) ? (f.ValueKind == JsonValueKind.String ? req.Input : _outputs[f.GetInt32()]) : current;
                byte[]? produced = RunStep(req, step, source, index, w);
                if (produced is not null)
                {
                    w.WriteNumber("output", _outputs.Count);
                    _outputs.Add(produced);
                    current = produced;
                }
            }
            catch (PdfSigningException e)
            {
                _failures.Add((index, SignSupport.Snake(e.Reason), Trim(e.Message), e.RequiredBytes));
            }
            catch (ArgumentOutOfRangeException e)
            {
                _failures.Add((index, "argument", Trim(e.Message), 0));
            }
            catch (ArgumentException e)
            {
                _failures.Add((index, "argument", Trim(e.Message), 0));
            }
            catch (PdfException e)
            {
                _failures.Add((index, OpenSupport.Category(e), Trim(e.Message), 0));
            }

            w.WriteEndObject();
            index++;
        }

        w.WriteEndArray();
        w.WriteStartArray("failures");
        foreach ((int step, string kind, string message, int required) in _failures)
        {
            w.WriteStartObject();
            w.WriteNumber("step", step);
            w.WriteString("kind", kind);
            w.WriteString("message", message);
            w.WriteNumber("required_bytes", required);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteStartArray("outputs");
        foreach (byte[] o in _outputs)
        {
            w.WriteStringValue(Convert.ToBase64String(o));
        }

        w.WriteEndArray();
    }

    private static string Trim(string s) => s.Length > 300 ? s[..300] : s;

    private byte[]? RunStep(Request req, JsonElement step, byte[] source, int index, Utf8JsonWriter w)
    {
        string kind = step.GetProperty("do").GetString()!;
        JsonElement opts = step.TryGetProperty("options", out JsonElement oe) ? oe : default;
        using PdfDocument doc = PdfDocument.Open(source, new PdfOpenOptions { AllowEditing = true });
        var tsa = step.TryGetProperty("tsa", out JsonElement te) ? new SignSupport.Tsa(req, te) : null;
        using var ms = new MemoryStream();
        switch (kind)
        {
            case "sign":
            {
                PdfSigningCredential cred = Credential(req, step.GetProperty("credential"), w, out Func<object> report);
                PdfSigningOptions so = SigningOptions(doc, opts, tsa);
                PdfSigningResult r;
                try
                {
                    r = doc.Sign(ms, cred, so);
                    if (step.TryGetProperty("twice", out JsonElement tw) && tw.GetBoolean())
                    {
                        doc.Sign(new MemoryStream(), cred, so);
                    }
                }
                finally
                {
                    Requests(w, tsa, report);
                }

                Result(w, r);
                return ms.ToArray();
            }

            case "dts":
            {
                var to = new PdfTimestampOptions
                {
                    FieldName = SignSupport.Str(opts, "field_name"),
                    Hash = SignSupport.Hash(SignSupport.Str(opts, "hash") ?? "sha256"),
                    ContentsReserve = SignSupport.Int(opts, "contents_reserve"),
                    PageIndex = SignSupport.Int(opts, "page_index") ?? 0,
                };
                PdfSigningResult r;
                try
                {
                    r = doc.AddDocumentTimestamp(ms, tsa!.Respond, to);
                }
                finally
                {
                    Requests(w, tsa, null);
                }

                Result(w, r);
                return ms.ToArray();
            }

            case "placeholder":
            {
                PdfSigningOptions so = SigningOptions(doc, opts, null);
                int reserve = step.TryGetProperty("reserve", out JsonElement re) ? re.GetInt32() : 8000;
                PdfSignaturePlaceholder p = doc.AddSignaturePlaceholder(ms, so, reserve);
                _placeholders[index] = p;
                w.WriteString("field_name", p.FieldName);
                w.WriteNumber("hole_start", p.HoleStart);
                w.WriteNumber("hole_end", p.HoleEnd);
                w.WriteNumber("contents_reserve", p.ContentsReserve);
                w.WriteNumber("signed_length", p.SignedLength);
                w.WriteString("hash_algorithm", p.HashAlgorithm.Name);
                w.WriteString("digest", SignSupport.Hex(p.Digest));
                return ms.ToArray();
            }

            case "fill":
                return Fill(req, step, w);
            default:
                throw new UnsupportedCase("step " + kind);
        }
    }

    private byte[] Fill(Request req, JsonElement step, Utf8JsonWriter w)
    {
        int target = step.GetProperty("target").GetInt32();
        PdfSignaturePlaceholder p = _placeholders[target];
        byte[] file = _outputs[step.GetProperty("file").GetInt32()];
        long start = p.HoleStart + (SignSupport.Int(step, "start_delta") ?? 0);
        long end = p.HoleEnd + (SignSupport.Int(step, "end_delta") ?? 0);
        using var ms = new MemoryStream();
        ms.Write(file);
        byte[] covered = Covered(file, p.HoleStart, p.HoleEnd);
        JsonElement cmsSpec = step.GetProperty("cms");
        byte[] cms;
        if (SignSupport.Str(cmsSpec, "openssl") is { } who)
        {
            cms = BuildCms(req, cmsSpec, who, covered);
        }
        else if (SignSupport.Int(cmsSpec, "size") is { } size)
        {
            cms = new byte[size];
            Array.Fill(cms, (byte)0x30);
        }
        else
        {
            throw new UnsupportedCase("cms spec");
        }

        ms.Position = 0;
        byte[] hd = PdfSignatureHole.ComputeDigest(ms, p.HoleStart, p.HoleEnd, p.HashAlgorithm);
        w.WriteString("hole_digest", SignSupport.Hex(hd));
        string via = SignSupport.Str(step, "via") ?? "placeholder";
        try
        {
            ms.Position = 0;
            if (via == "hole")
            {
                PdfSignatureHole.Fill(ms, start, end, cms);
            }
            else
            {
                p.Fill(ms, cms);
            }
        }
        finally
        {
            w.WriteNumber("cms_length", cms.Length);
        }

        return ms.ToArray();
    }

    private static byte[] Covered(byte[] file, long holeStart, long holeEnd)
    {
        var o = new byte[file.Length - (holeEnd - holeStart)];
        Array.Copy(file, 0, o, 0, holeStart);
        Array.Copy(file, holeEnd, o, holeStart, file.Length - holeEnd);
        return o;
    }

    private static byte[] BuildCms(Request req, JsonElement spec, string who, byte[] covered)
    {
        string dir = Path.Combine(Path.GetTempPath(), "onepdf-kit-cms-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        try
        {
            File.WriteAllBytes(Path.Combine(dir, "x.p12"), SignSupport.Input(req, who + ".p12"));
            File.WriteAllBytes(Path.Combine(dir, "c.bin"), covered);
            File.WriteAllText(Path.Combine(dir, "c.pem"), Encoding.ASCII.GetString(SignSupport.OpenSsl(dir, "pkcs12", "-in", "x.p12", "-passin", "pass:kit", "-nokeys", "-clcerts")));
            File.WriteAllText(Path.Combine(dir, "k.pem"), Encoding.ASCII.GetString(SignSupport.OpenSsl(dir, "pkcs12", "-in", "x.p12", "-passin", "pass:kit", "-nocerts", "-nodes")));
            string md = SignSupport.Str(spec, "hash") ?? "sha256";
            var args = new List<string> { "cms", "-sign", "-binary", "-in", "c.bin", "-signer", "c.pem", "-inkey", "k.pem", "-outform", "DER", "-md", md, "-nosmimecap", "-out", "o.der" };
            if (SignSupport.Bool(spec, "cades") == true)
            {
                args.Add("-cades");
                args.Add("-no_signing_time");
            }

            SignSupport.OpenSsl(dir, args.ToArray());
            return File.ReadAllBytes(Path.Combine(dir, "o.der"));
        }
        finally
        {
            Directory.Delete(dir, true);
        }
    }

    private static void Result(Utf8JsonWriter w, PdfSigningResult r)
    {
        w.WriteStartObject("result");
        w.WriteString("field_name", r.FieldName);
        w.WriteNumber("contents_capacity", r.ContentsCapacity);
        w.WriteNumber("contents_used", r.ContentsUsed);
        w.WriteNumber("signed_length", r.SignedLength);
        w.WriteBoolean("has_timestamp", r.HasTimestamp);
        w.WriteEndObject();
    }

    private static void Requests(Utf8JsonWriter w, SignSupport.Tsa? tsa, Func<object>? external)
    {
        if (tsa is not null)
        {
            w.WriteStartArray("timestamp_requests");
            foreach ((string hash, string imprint, string nonce, string der) in tsa.Requests)
            {
                w.WriteStartObject();
                w.WriteString("hash", hash);
                w.WriteString("imprint", imprint);
                w.WriteString("nonce", nonce);
                w.WriteString("der", der);
                w.WriteEndObject();
            }

            w.WriteEndArray();
        }

        if (external?.Invoke() is List<(string Hash, string Alg, string Type, string Padding)> reqs)
        {
            w.WriteStartArray("sign_requests");
            foreach ((string hash, string alg, string type, string padding) in reqs)
            {
                w.WriteStartObject();
                w.WriteString("hash", hash);
                w.WriteString("hash_algorithm", alg);
                w.WriteString("key_type", type);
                w.WriteString("rsa_padding", padding);
                w.WriteEndObject();
            }

            w.WriteEndArray();
        }
    }

    private static PdfSigningCredential Credential(Request req, JsonElement c, Utf8JsonWriter w, out Func<object> report)
    {
        report = () => new List<(string, string, string, string)>();
        List<X509Certificate2> chain = SignSupport.Certs(req, c, "chain");
        if (SignSupport.Str(c, "p12") is { } p12)
        {
            X509Certificate2 c12 = SignSupport.Pkcs12(req, p12);
            if (Environment.GetEnvironmentVariable("KIT_DEBUG") == "1")
            {
                using RSA? rk = c12.GetRSAPrivateKey();
                using RSA? rp = c12.GetRSAPublicKey();
                Console.Error.WriteLine($"cert {c12.Subject} hasKey={c12.HasPrivateKey} rsaPriv={rk is not null} match={rk is not null && rp is not null && rk.ExportParameters(false).Modulus!.AsSpan().SequenceEqual(rp.ExportParameters(false).Modulus)}");
            }

            return PdfSigningCredential.FromCertificate(c12, chain);
        }

        if (SignSupport.Str(c, "cert") is { } pem)
        {
            return PdfSigningCredential.FromCertificate(SignSupport.Pem(req, pem), chain);
        }

        JsonElement ext = c.GetProperty("external");
        string who = SignSupport.Str(ext, "who") ?? "rsa";
        string mode = SignSupport.Str(ext, "mode") ?? "ok";
        X509Certificate2 withKey = SignSupport.Pkcs12(req, who);
        var seen = new List<(string Hash, string Alg, string Type, string Padding)>();
        report = () => seen;
        PdfExternalSigner signer = r =>
        {
            seen.Add((SignSupport.Hex(r.Hash.Span), r.HashAlgorithm.Name ?? "", SignSupport.Snake(r.KeyType), SignSupport.Snake(r.RsaPadding)));
            byte[] hash = r.Hash.ToArray();
            if (mode == "throws")
            {
                throw new InvalidOperationException("the signing service is down");
            }

            if (mode == "wrong")
            {
                hash[0] ^= 0xFF;
            }

            if (mode == "garbage")
            {
                return new byte[] { 1, 2, 3 };
            }

            if (r.KeyType == PdfSigningKeyType.Rsa)
            {
                using RSA rsa = withKey.GetRSAPrivateKey()!;
                return rsa.SignHash(hash, r.HashAlgorithm, r.RsaPadding == PdfRsaPadding.Pss ? RSASignaturePadding.Pss : RSASignaturePadding.Pkcs1);
            }

            using ECDsa ec = withKey.GetECDsaPrivateKey()!;
            return ec.SignHash(hash, mode == "p1363" ? DSASignatureFormat.IeeeP1363FixedFieldConcatenation : DSASignatureFormat.Rfc3279DerSequence);
        };
        var certOnly = X509Certificate2.CreateFromPem(withKey.ExportCertificatePem());
        return PdfSigningCredential.FromExternalSigner(certOnly, signer, chain);
    }

    private static PdfSigningOptions SigningOptions(PdfDocument doc, JsonElement o, SignSupport.Tsa? tsa)
    {
        PdfRectangle? rect = null;
        if (o.ValueKind == JsonValueKind.Object && o.TryGetProperty("rect", out JsonElement r))
        {
            double[] v = new double[4];
            int i = 0;
            foreach (JsonElement e in r.EnumerateArray())
            {
                v[i++] = e.GetDouble();
            }

            rect = new PdfRectangle(v[0], v[1], v[2], v[3]);
        }

        PdfSignatureLock? lck = null;
        if (o.ValueKind == JsonValueKind.Object && o.TryGetProperty("lock", out JsonElement l))
        {
            var fields = new List<string>();
            if (l.TryGetProperty("fields", out JsonElement lf))
            {
                foreach (JsonElement e in lf.EnumerateArray())
                {
                    fields.Add(e.GetString()!);
                }
            }

            lck = new PdfSignatureLock(
                SignSupport.Str(l, "action") switch { "include" => PdfLockAction.Include, "exclude" => PdfLockAction.Exclude, _ => PdfLockAction.All },
                fields,
                SignSupport.Int(l, "permission"));
        }

        PdfSignatureAppearance? app = null;
        if (o.ValueKind == JsonValueKind.Object && o.TryGetProperty("appearance", out JsonElement a))
        {
            var lines = new List<string>();
            if (a.TryGetProperty("lines", out JsonElement al))
            {
                foreach (JsonElement e in al.EnumerateArray())
                {
                    lines.Add(e.GetString()!);
                }
            }

            PdfCreatedImage? image = SignSupport.Bool(a, "image") == true
                ? doc.AddRawImage(2, 2, PdfImageColor.Rgb, new byte[] { 255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0 }, ReadOnlySpan<byte>.Empty)
                : null;
            app = new PdfSignatureAppearance
            {
                Lines = a.TryGetProperty("lines", out _) ? lines : null,
                FontSize = a.TryGetProperty("font_size", out JsonElement fs) ? fs.GetDouble() : 0,
                Border = SignSupport.Bool(a, "border") ?? true,
                Image = image,
            };
        }

        PdfCertificationLevel? certify = SignSupport.Int(o, "certify") is { } cl ? (PdfCertificationLevel)cl : null;
        return new PdfSigningOptions
        {
            FieldName = SignSupport.Str(o, "field_name"),
            Reason = SignSupport.Str(o, "reason"),
            Location = SignSupport.Str(o, "location"),
            ContactInfo = SignSupport.Str(o, "contact"),
            SignerName = SignSupport.Str(o, "signer_name"),
            SigningTime = SignSupport.Str(o, "signing_time") is { } st ? SignSupport.ParseTime(st) : null,
            PageIndex = SignSupport.Int(o, "page_index") ?? 0,
            Rectangle = rect,
            Format = SignSupport.Str(o, "format") == "pkcs7" ? PdfSignatureFormat.Pkcs7Detached : PdfSignatureFormat.PadesBaseline,
            SubFilter = SignSupport.Str(o, "sub_filter"),
            Hash = SignSupport.Hash(SignSupport.Str(o, "hash") ?? "sha256"),
            RsaPadding = SignSupport.Str(o, "rsa_padding") == "pss" ? PdfRsaPadding.Pss : PdfRsaPadding.Pkcs1,
            Certify = certify,
            AllowBreakingCertification = SignSupport.Bool(o, "allow_breaking") ?? false,
            FieldLock = lck,
            ContentsReserve = SignSupport.Int(o, "contents_reserve"),
            Appearance = app,
            Timestamp = tsa is null ? null : tsa.Respond,
        };
    }
}
