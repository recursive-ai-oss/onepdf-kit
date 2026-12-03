using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>Helpers shared by the signature operations (docs/suite-sign.md): certificates from the request's named
/// inputs, enum spelling, and a time-stamp authority stand-in that runs `openssl ts`.</summary>
internal static class SignSupport
{
    public static byte[] Input(Request req, string name)
    {
        if (!req.Root.TryGetProperty("inputs", out JsonElement inputs) || !inputs.TryGetProperty(name, out JsonElement v))
        {
            throw new UnsupportedCase("no input " + name);
        }

        return Convert.FromBase64String(v.GetString() ?? "");
    }

    public static X509Certificate2 Pem(Request req, string name) =>
        X509Certificate2.CreateFromPem(Encoding.ASCII.GetString(Input(req, name + ".pem")));

    public static X509Certificate2 Pkcs12(Request req, string name) =>
        X509CertificateLoader.LoadPkcs12(Input(req, name + ".p12"), "kit", X509KeyStorageFlags.Exportable);

    public static List<X509Certificate2> Certs(Request req, JsonElement parent, string key)
    {
        var list = new List<X509Certificate2>();
        if (parent.ValueKind == JsonValueKind.Object && parent.TryGetProperty(key, out JsonElement a))
        {
            foreach (JsonElement e in a.EnumerateArray())
            {
                list.Add(Pem(req, e.GetString()!));
            }
        }

        return list;
    }

    public static string Snake(object value)
    {
        string s = value.ToString() ?? "";
        var sb = new StringBuilder();
        for (int i = 0; i < s.Length; i++)
        {
            if (char.IsUpper(s[i]) && i > 0 && !char.IsUpper(s[i - 1]))
            {
                sb.Append('_');
            }

            sb.Append(char.ToLowerInvariant(s[i]));
        }

        return sb.ToString();
    }

    public static string Iso(DateTimeOffset t) => t.ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ss'Z'", System.Globalization.CultureInfo.InvariantCulture);

    public static DateTimeOffset ParseTime(string s) => DateTimeOffset.Parse(s, System.Globalization.CultureInfo.InvariantCulture,
        System.Globalization.DateTimeStyles.AssumeUniversal);

    public static HashAlgorithmName Hash(string s) => new(s.ToUpperInvariant());

    public static string Subject(X509Certificate2? c)
    {
        if (c is null)
        {
            return "";
        }

        try
        {
            return c.GetNameInfo(X509NameType.SimpleName, false) ?? "";
        }
        catch (Exception e) when (e is NullReferenceException or CryptographicException or ObjectDisposedException)
        {
            // A certificate object that cannot be read is reported as such; the case that looks at it decides.
            return "<unreadable: " + e.GetType().Name + ">";
        }
    }

    public static string Hex(ReadOnlySpan<byte> b) => Convert.ToHexStringLower(b);

    public static string? Str(JsonElement o, string key) =>
        o.ValueKind == JsonValueKind.Object && o.TryGetProperty(key, out JsonElement v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

    public static bool? Bool(JsonElement o, string key) =>
        o.ValueKind == JsonValueKind.Object && o.TryGetProperty(key, out JsonElement v) && v.ValueKind is JsonValueKind.True or JsonValueKind.False
            ? v.GetBoolean() : null;

    public static int? Int(JsonElement o, string key) =>
        o.ValueKind == JsonValueKind.Object && o.TryGetProperty(key, out JsonElement v) && v.ValueKind == JsonValueKind.Number ? v.GetInt32() : null;

    /// <summary>Runs openssl in a scratch directory; returns stdout bytes or throws with stderr.</summary>
    public static byte[] OpenSsl(string dir, params string[] args)
    {
        var psi = new ProcessStartInfo("openssl") { RedirectStandardOutput = true, RedirectStandardError = true, WorkingDirectory = dir };
        foreach (string a in args)
        {
            psi.ArgumentList.Add(a);
        }

        using Process p = Process.Start(psi)!;
        Task<string> err = p.StandardError.ReadToEndAsync();
        using var ms = new MemoryStream();
        p.StandardOutput.BaseStream.CopyTo(ms);
        p.WaitForExit();
        if (p.ExitCode != 0)
        {
            throw new InvalidOperationException("openssl " + args[0] + " " + err.Result);
        }

        return ms.ToArray();
    }

    /// <summary>The time-stamp authority a case asks for: `openssl ts -reply` with the case's TSA certificate.</summary>
    public sealed class Tsa
    {
        private readonly Request _req;
        private readonly string _mode;
        private readonly string _who;
        public List<(string Hash, string Imprint, string Nonce, string Der)> Requests { get; } = new();

        public Tsa(Request req, JsonElement spec)
        {
            _req = req;
            _mode = Str(spec, "mode") ?? "ok";
            _who = Str(spec, "who") ?? "tsa";
        }

        public byte[] Respond(PdfTimestampRequest r)
        {
            Requests.Add((r.HashAlgorithm.Name ?? "", Hex(r.MessageImprint.Span), Hex(r.Nonce.Span), Hex(r.RequestDer.Span)));
            switch (_mode)
            {
                case "garbage":
                    return new byte[] { 1, 2, 3, 4, 5 };
                case "rejected":
                    return new byte[] { 0x30, 0x05, 0x30, 0x03, 0x02, 0x01, 0x02 };
                case "throws":
                    throw new InvalidOperationException("the time-stamp authority is unreachable");
            }

            string dir = Path.Combine(Path.GetTempPath(), "onepdf-kit-tsa-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(dir);
            try
            {
                File.WriteAllBytes(Path.Combine(dir, "tsa.p12"), Input(_req, _who + ".p12"));
                File.WriteAllText(Path.Combine(dir, "c.pem"), Encoding.ASCII.GetString(OpenSsl(dir, "pkcs12", "-in", "tsa.p12", "-passin", "pass:kit", "-nokeys", "-clcerts")));
                File.WriteAllText(Path.Combine(dir, "k.pem"), Encoding.ASCII.GetString(OpenSsl(dir, "pkcs12", "-in", "tsa.p12", "-passin", "pass:kit", "-nocerts", "-nodes")));
                File.WriteAllText(Path.Combine(dir, "chain.pem"), Encoding.ASCII.GetString(Input(_req, "inter.pem")) + Encoding.ASCII.GetString(Input(_req, "root.pem")));
                File.WriteAllText(Path.Combine(dir, "serial"), "0001\n");
                File.WriteAllText(Path.Combine(dir, "tsa.cnf"), "[tsa]\ndefault_tsa = t\n[t]\nserial = ./serial\ncrypto_device = builtin\nsigner_digest = sha256\n" +
                    "default_policy = 1.2.3.4.1\nother_policies = 1.2.3.4.1\ndigests = sha1, sha256, sha384, sha512\naccuracy = secs:1\nordering = no\ntsa_name = no\n" +
                    "ess_cert_id_chain = no\ness_cert_id_alg = sha256\n");
                if (_mode is "no_nonce" or "wrong_imprint")
                {
                    byte[] imprint = r.MessageImprint.ToArray();
                    if (_mode == "wrong_imprint")
                    {
                        imprint[0] ^= 0xFF;
                    }

                    OpenSsl(dir, "ts", "-query", "-no_nonce", "-digest", Hex(imprint), "-" + (r.HashAlgorithm.Name ?? "SHA256").ToLowerInvariant(), "-cert", "-out", "q.tsq");
                }
                else
                {
                    File.WriteAllBytes(Path.Combine(dir, "q.tsq"), r.RequestDer.ToArray());
                }

                var args = new List<string> { "ts", "-reply", "-queryfile", "q.tsq", "-signer", "c.pem", "-inkey", "k.pem", "-chain", "chain.pem", "-config", "tsa.cnf", "-out", "r.tsr" };
                if (_mode == "bare")
                {
                    args.Add("-token_out");
                }

                OpenSsl(dir, args.ToArray());
                return File.ReadAllBytes(Path.Combine(dir, "r.tsr"));
            }
            finally
            {
                Directory.Delete(dir, true);
            }
        }
    }
}
