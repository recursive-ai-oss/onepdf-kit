using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>Opening helpers shared by the open_summary, try_open, open_read, source_changed and resolve operations.</summary>
internal static class OpenSupport
{
    /// <summary>A stream that reads but cannot seek, so the library must copy it first.</summary>
    private sealed class ForwardOnly : MemoryStream
    {
        public ForwardOnly(byte[] data) : base(data, false) { }

        public override bool CanSeek => false;

        public override long Seek(long offset, SeekOrigin loc) => throw new NotSupportedException();

        public override long Position
        {
            get => base.Position;
            set => throw new NotSupportedException();
        }

        public override long Length => throw new NotSupportedException();
    }

    public static string Source(Request req) =>
        req.Args.TryGetProperty("source", out JsonElement s) ? s.GetString() ?? "bytes" : "bytes";

    public static PdfOpenOptions Options(Request req)
    {
        PdfLimits limits = PdfLimits.Default;
        JsonElement args = req.Args;
        if (args.TryGetProperty("limits", out JsonElement l))
        {
            foreach (JsonProperty p in l.EnumerateObject())
            {
                limits = p.Name switch
                {
                    "MaxObjects" => limits with { MaxObjects = p.Value.GetInt32() },
                    "MaxNestingDepth" => limits with { MaxNestingDepth = p.Value.GetInt32() },
                    "MaxDecodedStreamBytes" => limits with { MaxDecodedStreamBytes = p.Value.GetInt64() },
                    _ => throw new UnsupportedCase("limit " + p.Name),
                };
            }
        }

        bool strict = args.TryGetProperty("strict", out JsonElement st) && st.GetBoolean();
        string? password = args.TryGetProperty("password", out JsonElement pw) ? pw.GetString() : null;
        return new PdfOpenOptions { Limits = limits, Strict = strict, Password = password };
    }

    /// <summary>Opens the document the way <c>args.source</c> says. The temporary file, if any, is deleted on disposal.</summary>
    public static (PdfDocument Doc, IDisposable Cleanup) Open(Request req)
    {
        byte[] data = req.Input;
        PdfOpenOptions options = Options(req);
        switch (Source(req))
        {
            case "bytes":
                return (PdfDocument.Open(data, options), new Nothing());
            case "stream":
                return (PdfDocument.Open(new MemoryStream(data), options), new Nothing());
            case "nonseekable":
                return (PdfDocument.Open(new ForwardOnly(data), options), new Nothing());
            case "path":
                string path = TempFile(data);
                try
                {
                    return (PdfDocument.Open(path, options), new Deleter(path));
                }
                catch
                {
                    File.Delete(path);
                    throw;
                }

            default:
                throw new UnsupportedCase("source " + Source(req));
        }
    }

    public static bool TryOpen(Request req, out PdfDocument? doc, out PdfException? error, out IDisposable cleanup)
    {
        byte[] data = req.Input;
        PdfOpenOptions options = Options(req);
        cleanup = new Nothing();
        switch (Source(req))
        {
            case "bytes":
                return PdfDocument.TryOpen(data, out doc, out error, options);
            case "stream":
                return PdfDocument.TryOpen(new MemoryStream(data), out doc, out error, options);
            case "nonseekable":
                return PdfDocument.TryOpen(new ForwardOnly(data), out doc, out error, options);
            case "path":
                string path = TempFile(data);
                cleanup = new Deleter(path);
                return PdfDocument.TryOpen(path, out doc, out error, options);
            default:
                throw new UnsupportedCase("source " + Source(req));
        }
    }

    public static string TempFile(byte[] data)
    {
        string path = Path.Combine(Path.GetTempPath(), "onepdf-kit-" + Guid.NewGuid().ToString("N") + ".pdf");
        File.WriteAllBytes(path, data);
        return path;
    }

    public static string Category(Exception e) => e switch
    {
        PdfPasswordException => "password",
        PdfEncryptionException => "encryption",
        PdfFormatException => "format",
        PdfLimitException => "limit",
        PdfSourceChangedException => "source_changed",
        _ => "other",
    };

    public static void Digest(Utf8JsonWriter w, ReadOnlySpan<byte> data)
    {
        w.WriteNumber("length", data.Length);
        w.WriteString("sha256", Convert.ToHexStringLower(SHA256.HashData(data)));
    }

    private sealed class Nothing : IDisposable
    {
        public void Dispose() { }
    }

    private sealed class Deleter : IDisposable
    {
        private readonly string _path;

        public Deleter(string path) => _path = path;

        public void Dispose()
        {
            try
            {
                File.Delete(_path);
            }
            catch (IOException)
            {
            }
        }
    }
}
