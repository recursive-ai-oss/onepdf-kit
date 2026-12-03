using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`source_changed`: open by path, change the file, then read a stream's stored bytes.</summary>
internal sealed class SourceChangedOperation : IOperation
{
    public string Name => "source_changed";

    public IEnumerable<string> Capabilities => Array.Empty<string>();

    public void Run(Request req, Utf8JsonWriter w)
    {
        string mutation = req.Args.GetProperty("mutation").GetString()!;
        int number = req.Args.GetProperty("object").GetInt32();
        byte[] data = req.Input;
        string path = OpenSupport.TempFile(data);
        try
        {
            using PdfDocument doc = PdfDocument.Open(path, new PdfOpenOptions { ObjectCacheBytes = 0 });
            switch (mutation)
            {
                case "none":
                    break;
                case "truncate":
                    File.WriteAllBytes(path, data.AsSpan(0, data.Length / 2).ToArray());
                    break;
                case "append":
                    File.WriteAllBytes(path, [.. data, .. new byte[100]]);
                    break;
                case "shorten-by-one":
                    File.WriteAllBytes(path, data.AsSpan(0, data.Length - 1).ToArray());
                    break;
                default:
                    throw new UnsupportedCase("mutation " + mutation);
            }

            try
            {
                if (doc.GetObject(number) is not PdfStream st)
                {
                    throw new OperationError("other", "object is not a stream");
                }

                OpenSupport.Digest(w, st.GetRawBytes().Span);
            }
            catch (PdfSourceChangedException e)
            {
                throw new OperationError("source_changed", e.Message);
            }
        }
        finally
        {
            File.Delete(path);
        }
    }
}
