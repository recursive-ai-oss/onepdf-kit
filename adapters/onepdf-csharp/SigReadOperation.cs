using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`sig_read`: list a document's signatures, read their signed bytes, or verify them (docs/suite-sign.md).</summary>
internal sealed class SigReadOperation : IOperation
{
    public string Name => "sig_read";

    public IEnumerable<string> Capabilities => new string[0];

    public void Run(Request req, Utf8JsonWriter w)
    {
        RunInner(req, w);
    }

    private void RunInner(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        string mode = SignSupport.Str(args, "mode") ?? "list";
        var options = new PdfOpenOptions();
        if (SignSupport.Str(args.TryGetProperty("open", out JsonElement o) ? o : default, "password") is { } pw)
        {
            options = options with { Password = pw };
        }

        using PdfDocument doc = PdfDocument.Open(req.Input, options);
        switch (mode)
        {
            case "list":
                List(doc, w);
                break;
            case "verify":
                Verify(req, doc, w);
                break;
            default:
                throw new UnsupportedCase("mode " + mode);
        }
    }

    private static void List(PdfDocument doc, Utf8JsonWriter w)
    {
        w.WriteStartArray("signatures");
        foreach (PdfSignature s in doc.GetSignatures())
        {
            w.WriteStartObject();
            Describe(w, s);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteStartArray("field_signatures");
        PdfAcroForm? form = doc.Form;
        foreach (PdfFormField f in (IEnumerable<PdfFormField>?)form?.AllFields ?? Array.Empty<PdfFormField>())
        {
            if (f.Kind != PdfFieldKind.Signature)
            {
                continue;
            }

            PdfSignature? s = f.GetSignature();
            w.WriteStartObject();
            w.WriteString("field", f.FullName);
            w.WriteBoolean("signed", f.IsSigned);
            if (s is null)
            {
                w.WriteNull("signature_field_name");
            }
            else
            {
                w.WriteString("signature_field_name", s.FieldName);
            }

            w.WriteEndObject();
        }

        w.WriteEndArray();
        using Stream whole = doc.OpenRead();
        using var ms = new MemoryStream();
        whole.CopyTo(ms);
        w.WriteStartObject("open_read");
        OpenSupport.Digest(w, ms.ToArray());
        w.WriteEndObject();
    }

    private static void Describe(Utf8JsonWriter w, PdfSignature s)
    {
        w.WriteString("field_name", s.FieldName);
        WriteOrNull(w, "name", s.Name);
        WriteOrNull(w, "reason", s.Reason);
        WriteOrNull(w, "location", s.Location);
        WriteOrNull(w, "contact", s.ContactInfo);
        WriteOrNull(w, "sub_filter", s.SubFilter);
        WriteOrNull(w, "filter", s.Filter);
        w.WriteString("kind", SignSupport.Snake(s.Kind));
        if (s.SigningTime is { } t)
        {
            w.WriteString("signing_time", SignSupport.Iso(t));
        }
        else
        {
            w.WriteNull("signing_time");
        }

        w.WriteStartArray("byte_range");
        foreach (long v in (IEnumerable<long>?)s.ByteRange ?? Array.Empty<long>())
        {
            w.WriteNumberValue(v);
        }

        w.WriteEndArray();
        w.WriteStartObject("contents");
        OpenSupport.Digest(w, s.Contents.Span);
        w.WriteEndObject();
        if (s.CertificationLevel is { } cl)
        {
            w.WriteNumber("certification_level", cl);
        }
        else
        {
            w.WriteNull("certification_level");
        }

        if (s.FieldLock is { } l)
        {
            w.WriteStartObject("field_lock");
            w.WriteString("action", SignSupport.Snake(l.Action));
            w.WriteStartArray("fields");
            foreach (string f in l.Fields ?? new List<string>())
            {
                w.WriteStringValue(f);
            }

            w.WriteEndArray();
            if (l.Permission is { } p)
            {
                w.WriteNumber("permission", p);
            }
            else
            {
                w.WriteNull("permission");
            }

            w.WriteEndObject();
        }
        else
        {
            w.WriteNull("field_lock");
        }

        w.WriteNumber("covered_revision", s.CoveredRevision);
        w.WriteBoolean("has_later_revisions", s.HasLaterRevisions);
        using Stream? data = s.OpenSignedData();
        if (data is null)
        {
            w.WriteNull("signed_data");
        }
        else
        {
            using var ms = new MemoryStream();
            data.CopyTo(ms);
            w.WriteStartObject("signed_data");
            OpenSupport.Digest(w, ms.ToArray());
            w.WriteEndObject();
        }
    }

    private static void WriteOrNull(Utf8JsonWriter w, string name, string? v)
    {
        if (v is null)
        {
            w.WriteNull(name);
        }
        else
        {
            w.WriteString(name, v);
        }
    }

    private static void Verify(Request req, PdfDocument doc, Utf8JsonWriter w)
    {
        JsonElement v = req.Args.TryGetProperty("verify", out JsonElement ve) ? ve : default;
        DateTimeOffset? vtime = SignSupport.Str(v, "validation_time") is { } vt ? SignSupport.ParseTime(vt) : null;
        Func<X509Certificate2, X509Certificate2?, PdfRevocationStatus>? revocation = null;
        if (v.ValueKind == JsonValueKind.Object && v.TryGetProperty("revocation", out JsonElement rv))
        {
            var table = new Dictionary<string, PdfRevocationStatus>();
            foreach ((string key, PdfRevocationStatus st) in new[] { ("good", PdfRevocationStatus.Good), ("revoked", PdfRevocationStatus.Revoked), ("unknown", PdfRevocationStatus.Unknown) })
            {
                foreach (X509Certificate2 c in SignSupport.Certs(req, rv, key))
                {
                    table[c.Thumbprint] = st;
                }
            }

            PdfRevocationStatus fallback = SignSupport.Str(rv, "default") switch { "good" => PdfRevocationStatus.Good, "revoked" => PdfRevocationStatus.Revoked, _ => PdfRevocationStatus.Unknown };
            revocation = (cert, _) => table.TryGetValue(cert.Thumbprint, out PdfRevocationStatus s) ? s : fallback;
        }

        var opts = new PdfSignatureVerifyOptions
        {
            TrustAnchors = SignSupport.Certs(req, v, "anchors"),
            ExtraCertificates = SignSupport.Certs(req, v, "extra"),
            UseSystemTrustStore = SignSupport.Bool(v, "system_store") ?? false,
            RequireSigningKeyUsage = SignSupport.Bool(v, "require_key_usage") ?? true,
            AnalyzeModifications = SignSupport.Bool(v, "analyze") ?? true,
            TimePolicy = SignSupport.Str(v, "time_policy") == "now" ? PdfValidationTimePolicy.Now : PdfValidationTimePolicy.Auto,
            ValidationTime = vtime,
            RevocationCheck = revocation,
        };

        string via = SignSupport.Str(v, "via") ?? "report";
        PdfSignatureReport report = doc.VerifySignatures(opts);
        w.WriteBoolean("all_valid", report.AllValid);
        w.WriteBoolean("has_signatures", report.HasSignatures);
        w.WriteString("summary", report.Summary);
        w.WriteStartArray("signatures");
        for (int i = 0; i < report.Signatures.Count; i++)
        {
            PdfSignatureVerification r = via == "signature" ? report.Signatures[i].Signature.Verify(opts) : report.Signatures[i];
            w.WriteStartObject();
            Result(w, r);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static void Result(Utf8JsonWriter w, PdfSignatureVerification r)
    {
        w.WriteString("field_name", r.Signature.FieldName);
        w.WriteString("kind", SignSupport.Snake(r.Signature.Kind));
        w.WriteString("byte_range", SignSupport.Snake(r.ByteRange));
        w.WriteString("integrity", SignSupport.Snake(r.Integrity));
        w.WriteString("signature_check", SignSupport.Snake(r.SignatureCheck));
        w.WriteString("chain", SignSupport.Snake(r.Chain));
        w.WriteString("key_usage", SignSupport.Snake(r.KeyUsage));
        w.WriteString("revocation", SignSupport.Snake(r.Revocation));
        w.WriteBoolean("is_valid", r.IsValid);
        w.WriteString("coverage", SignSupport.Snake(r.Coverage));
        w.WriteNumber("covered_revision", r.CoveredRevision);
        w.WriteBoolean("has_later_revisions", r.HasLaterRevisions);
        w.WriteBoolean("uses_weak_algorithm", r.UsesWeakAlgorithm);
        WriteOrNull(w, "digest_algorithm", r.DigestAlgorithm);
        WriteOrNull(w, "signature_algorithm", r.SignatureAlgorithm);
        w.WriteString("validation_time", SignSupport.Iso(r.ValidationTime));
        w.WriteString("validation_time_source", SignSupport.Snake(r.ValidationTimeSource));
        if (r.ClaimedSigningTime is { } ct)
        {
            w.WriteString("claimed_signing_time", SignSupport.Iso(ct));
        }
        else
        {
            w.WriteNull("claimed_signing_time");
        }

        if (r.DocMdpPermission is { } p)
        {
            w.WriteNumber("docmdp", p);
        }
        else
        {
            w.WriteNull("docmdp");
        }

        WriteOrNull(w, "signer", r.SignerCertificate is null ? null : SignSupport.Subject(r.SignerCertificate));
        w.WriteStartArray("warnings");
        foreach (string s in (IEnumerable<string>?)r.Warnings ?? Array.Empty<string>())
        {
            w.WriteStringValue(s);
        }

        w.WriteEndArray();
        w.WriteStartArray("changes");
        foreach (PdfSignatureChange c in (IEnumerable<PdfSignatureChange>?)r.Changes ?? Array.Empty<PdfSignatureChange>())
        {
            w.WriteStartObject();
            w.WriteNumber("object", c.ObjectNumber);
            w.WriteString("category", SignSupport.Snake(c.Category));
            w.WriteBoolean("allowed", c.Allowed);
            w.WriteString("description", c.Description ?? "");
            w.WriteEndObject();
        }

        w.WriteEndArray();
        Elements(w, "chain_elements", r.ChainElements);
        if (r.Timestamp is { } t)
        {
            w.WriteStartObject("timestamp");
            w.WriteString("imprint", SignSupport.Snake(t.Imprint));
            w.WriteString("signature", SignSupport.Snake(t.Signature));
            w.WriteString("chain", SignSupport.Snake(t.Chain));
            w.WriteBoolean("is_valid", t.IsValid);
            if (t.Time is { } tt)
            {
                w.WriteString("time", SignSupport.Iso(tt));
            }
            else
            {
                w.WriteNull("time");
            }

            WriteOrNull(w, "signer", t.Certificate is null ? null : SignSupport.Subject(t.Certificate));
            w.WriteStartArray("warnings");
            foreach (string s in (IEnumerable<string>?)t.Warnings ?? Array.Empty<string>())
            {
                w.WriteStringValue(s);
            }

            w.WriteEndArray();
            Elements(w, "chain_elements", t.ChainElements);
            w.WriteEndObject();
        }
        else
        {
            w.WriteNull("timestamp");
        }
    }

    private static void Elements(Utf8JsonWriter w, string name, IReadOnlyList<PdfChainElement> els)
    {
        w.WriteStartArray(name);
        foreach (PdfChainElement e in (IEnumerable<PdfChainElement>?)els ?? Array.Empty<PdfChainElement>())
        {
            w.WriteStartObject();
            w.WriteString("subject", SignSupport.Subject(e.Certificate));
            w.WriteNumber("problems", e.Problems?.Count ?? 0);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }
}
