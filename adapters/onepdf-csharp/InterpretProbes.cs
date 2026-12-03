using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>The optional answers of `interpret` that a display-list text cannot carry: decoded mesh data, what the
/// decoder registry and the image options do, and the generated appearance of an annotation as data
/// (docs/suite-interpret.md).</summary>
internal static class InterpretProbes
{
    /// <summary>What the test decoders were asked, in call order.</summary>
    public static readonly List<(string Id, PdfImageDecodeRequest Req)> Calls = new();

    private static ulong Fnv(ReadOnlySpan<byte> b)
    {
        ulong h = 14695981039346656037UL;
        foreach (byte x in b)
        {
            h = (h ^ x) * 1099511628211UL;
        }

        return h;
    }

    private static void Num(Utf8JsonWriter w, double v)
    {
        if (double.IsFinite(v))
        {
            w.WriteNumberValue(v);
        }
        else
        {
            w.WriteNullValue();
        }
    }

    /// <summary>A test decoder that ignores its input, answers the samples the case gives and logs each request.</summary>
    internal sealed class Fixed : IPdfImageDecoder
    {
        private readonly string _id;
        private readonly int _w, _h, _comps, _bits;
        private readonly byte[] _samples;
        private readonly int? _adobe;
        private readonly bool _alpha;

        public Fixed(JsonElement d)
        {
            _id = d.TryGetProperty("id", out JsonElement i) ? i.GetString()! : "";
            _w = d.GetProperty("width").GetInt32();
            _h = d.GetProperty("height").GetInt32();
            _comps = d.GetProperty("components").GetInt32();
            _bits = d.TryGetProperty("bits", out JsonElement b) ? b.GetInt32() : 8;
            _samples = Convert.FromHexString(d.GetProperty("samples").GetString()!.Replace(" ", string.Empty));
            _alpha = d.TryGetProperty("has_alpha", out JsonElement ha) && ha.GetBoolean();
            _adobe = d.TryGetProperty("adobe_transform", out JsonElement a) && a.ValueKind == JsonValueKind.Number ? a.GetInt32() : null;
        }

        public PdfDecodedImage Decode(in PdfImageDecodeRequest request, CancellationToken cancellationToken)
        {
            lock (Calls)
            {
                Calls.Add((_id, request));
            }

            return new(_w, _h, _comps, _bits, _samples) { AdobeTransform = _adobe, HasAlpha = _alpha };
        }
    }

    public static void WriteCalls(Utf8JsonWriter w)
    {
        w.WriteStartArray("decoder_calls");
        lock (Calls)
        {
            foreach ((string id, PdfImageDecodeRequest r) in Calls)
            {
                w.WriteStartObject();
                w.WriteString("decoder", id);
                w.WriteString("filter", r.Filter);
                w.WriteNumber("data_length", r.Data.Length);
                w.WriteString("data_fnv", Fnv(r.Data.Span).ToString("x16"));
                w.WriteNumber("globals_length", r.Globals.Length);
                w.WriteString("globals_fnv", Fnv(r.Globals.Span).ToString("x16"));
                w.WriteNumber("declared_width", r.DeclaredWidth);
                w.WriteNumber("declared_height", r.DeclaredHeight);
                w.WriteNumber("declared_bits", r.DeclaredBitsPerComponent);
                if (r.ColorTransform is int ct)
                {
                    w.WriteNumber("color_transform", ct);
                }

                w.WriteEndObject();
            }
        }

        w.WriteEndArray();
    }

    /// <summary>Runs `registry_ops` in order and answers each op's result. `register`, `unregister`, `clone` and `has` act on the
    /// default registry or a named clone; `probe` asks every image the page draws for its data (registry to use,
    /// PreferEncoded) and answers one entry per image.</summary>
    public static void RegistryOps(PdfDocument doc, int page, PdfInterpretOptions o, JsonElement ops, Utf8JsonWriter w)
    {
        var regs = new Dictionary<string, PdfImageDecoderRegistry>(StringComparer.Ordinal) { ["default"] = PdfImageDecoderRegistry.Default };
        var dev = new ImageDevice();
        doc.Pages[page].Interpret(dev, o, CancellationToken.None);
        w.WriteStartArray("registry_results");
        foreach (JsonElement op in ops.EnumerateArray())
        {
            string kind = op.GetProperty("op").GetString()!;
            string target = op.TryGetProperty("target", out JsonElement t) ? t.GetString()! : "default";
            w.WriteStartObject();
            w.WriteString("op", kind);
            try
            {
                switch (kind)
                {
                    case "register":
                        regs[target].Register(op.GetProperty("filter").GetString()!, new Fixed(op.GetProperty("decoder")));
                        break;
                    case "unregister":
                        w.WriteBoolean("removed", regs[target].Unregister(op.GetProperty("filter").GetString()!));
                        break;
                    case "clone":
                        regs[op.GetProperty("to").GetString()!] = regs[target].Clone();
                        break;
                    case "has":
                        w.WriteBoolean("present", regs[target].TryGet(op.GetProperty("filter").GetString()!, out _));
                        break;
                    case "probe":
                        Probe(dev, regs[target], op.TryGetProperty("prefer_encoded", out JsonElement pe) && pe.GetBoolean(), w);
                        break;
                }
            }
            catch (ArgumentException)
            {
                w.WriteString("error", "argument");
            }

            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static void Probe(ImageDevice dev, PdfImageDecoderRegistry reg, bool preferEncoded, Utf8JsonWriter w)
    {
        var opts = new PdfImageOptions { Decoders = reg, PreferEncoded = preferEncoded };
        w.WriteStartArray("images");
        foreach (PdfImage img in dev.Images)
        {
            PdfImageData? d = img.GetData(opts, CancellationToken.None);
            w.WriteStartObject();
            w.WriteString("name", img.Name);
            if (d is null)
            {
                w.WriteBoolean("none", true);
                w.WriteEndObject();
                continue;
            }

            w.WriteBoolean("decoded", d.IsDecoded);
            w.WriteBoolean("stencil", d.IsStencil);
            w.WriteNumber("width", d.Width);
            w.WriteNumber("height", d.Height);
            w.WriteBoolean("alpha", d.Alpha is not null);
            w.WriteBoolean("interpolate", d.Interpolate);
            if (d.ColorSpace is not null)
            {
                w.WriteNumber("components", d.ColorSpace.ComponentCount);
            }

            if (d.IsDecoded && d.Samples.Length > 0)
            {
                w.WriteString("samples_fnv", Fnv(d.Samples.Span).ToString("x16"));
            }

            w.WriteString("encoded_filter", d.EncodedFilter ?? "");
            w.WriteNumber("encoded_length", d.EncodedData.Length);
            w.WriteString("encoded_fnv", Fnv(d.EncodedData.Span).ToString("x16"));
            w.WriteNumber("globals_length", d.EncodedGlobals.Length);
            w.WriteString("globals_fnv", Fnv(d.EncodedGlobals.Span).ToString("x16"));
            w.WriteString("intent", d.RenderingIntent ?? "");
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private sealed class ImageDevice : PdfDevice
    {
        public readonly List<PdfImage> Images = new();

        public override void DrawImage(in PdfImage image, in PdfGraphicsState state) => Images.Add(image);
    }

    /// <summary>The decoded mesh of every `sh` the page paints (types 4 to 7).</summary>
    public static void Meshes(PdfDocument doc, int page, PdfInterpretOptions o, Utf8JsonWriter w)
    {
        var dev = new MeshDevice();
        doc.Pages[page].Interpret(dev, o, CancellationToken.None);
        w.WriteStartArray("meshes");
        foreach (PdfShadingMesh m in dev.Meshes)
        {
            w.WriteStartObject();
            w.WriteNumber("stride", m.VertexStride);
            w.WriteNumber("vertex_count", m.VertexCount);
            w.WriteNumber("triangle_count", m.TriangleCount);
            w.WriteNumber("patch_count", m.PatchCount);
            w.WriteNumber("patch_divisions", m.PatchDivisions);
            w.WriteBoolean("truncated", m.IsTruncated);
            Arr(w, "vertices", m.Vertices.Span);
            w.WriteStartArray("triangles");
            foreach (int i in m.Triangles.Span)
            {
                w.WriteNumberValue(i);
            }

            w.WriteEndArray();
            Arr(w, "patch_points", m.PatchPoints.Span);
            Arr(w, "patch_parameters", m.PatchParameters.Span);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private static void Arr(Utf8JsonWriter w, string name, ReadOnlySpan<double> v)
    {
        w.WriteStartArray(name);
        foreach (double d in v)
        {
            Num(w, d);
        }

        w.WriteEndArray();
    }

    private sealed class MeshDevice : PdfDevice
    {
        public readonly List<PdfShadingMesh> Meshes = new();

        public override void PaintShading(PdfShading shading, in PdfGraphicsState state)
        {
            if (shading.Mesh is not null)
            {
                Meshes.Add(shading.Mesh);
            }
        }
    }
}
