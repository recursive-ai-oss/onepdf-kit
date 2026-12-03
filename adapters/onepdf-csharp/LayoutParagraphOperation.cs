using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using OnePdf.Layout;

namespace OnePdfKit.Adapter;

/// <summary>`layout_paragraph`: the paragraph engine on its own (docs/suite-layout.md): shape styled spans, lay them
/// out at a width and answer the lines and content widths.</summary>
internal sealed class LayoutParagraphOperation : IOperation
{
    public string Name => "layout_paragraph";

    public IEnumerable<string> Capabilities => Array.Empty<string>();

    private static string Norm(string s) => s.Replace("_", "", StringComparison.Ordinal).ToLowerInvariant();

    internal static TextStyle Style(JsonElement spec)
    {
        var style = new TextStyle();
        foreach (JsonProperty p in spec.EnumerateObject())
        {
            PropertyInfo? pi = typeof(TextStyle).GetProperties(BindingFlags.Public | BindingFlags.Instance).FirstOrDefault(x => Norm(x.Name) == Norm(p.Name));
            if (pi is null)
            {
                throw new UnsupportedCase("no text style member " + p.Name);
            }

            object? v;
            if (pi.Name == "Features")
            {
                v = p.Value.EnumerateArray().Select(f => f.GetArrayLength() > 2 || (f.GetArrayLength() == 2 && f[1].ValueKind == JsonValueKind.Number)
                    ? new TextFeature(f[0].GetString()!, f[1].GetInt32())
                    : (f.GetArrayLength() == 2 && !f[1].GetBoolean() ? TextFeature.Off(f[0].GetString()!) : TextFeature.On(f[0].GetString()!))).ToList();
            }
            else if (pi.Name == "Families")
            {
                v = p.Value.EnumerateArray().Select(x => x.GetString()!).ToList();
            }
            else if (pi.Name == "Palette")
            {
                v = (ColorPalette)typeof(ColorPalette).GetProperties(BindingFlags.Public | BindingFlags.Static)
                    .First(x => Norm(x.Name) == Norm(p.Value.GetString()!)).GetValue(null)!;
            }
            else
            {
                v = LayoutConvert.To(p.Value, pi.PropertyType);
            }

            pi.SetValue(style, v);
        }

        return style;
    }

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement a = req.Args;
        var inputs = new Dictionary<string, byte[]>(StringComparer.Ordinal);
        if (req.Root.TryGetProperty("inputs", out JsonElement ins))
        {
            foreach (JsonProperty p in ins.EnumerateObject())
            {
                inputs[p.Name] = Convert.FromBase64String(p.Value.GetString() ?? "");
            }
        }

        TextFontRegistry reg = a.TryGetProperty("empty_registry", out JsonElement er) && er.GetBoolean() ? new TextFontRegistry() : TextFontRegistry.CreateDefault();
        LayoutBuild.Fonts(reg, a.GetProperty("fonts"), inputs);
        var spans = new List<TextSpan>();
        foreach (JsonElement s in a.GetProperty("spans").EnumerateArray())
        {
            string spanText = s.GetProperty("text").GetString()!;
            if (s.TryGetProperty("repeat", out JsonElement rep))
            {
                // A long text without a long case file: the text repeated n times.
                spanText = string.Concat(Enumerable.Repeat(spanText, rep.GetInt32()));
            }

            spans.Add(new TextSpan(spanText, s.TryGetProperty("style", out JsonElement st) ? Style(st) : new TextStyle()));
        }

        TextParagraph para;
        try
        {
            para = new TextParagraph(spans);
        }
        catch (ArgumentException e)
        {
            throw new OperationError("other", "ArgumentException: " + e.Message);
        }

        if (a.TryGetProperty("paragraph", out JsonElement pp))
        {
            foreach (JsonProperty p in pp.EnumerateObject())
            {
                PropertyInfo? pi = typeof(TextParagraph).GetProperties(BindingFlags.Public | BindingFlags.Instance).FirstOrDefault(x => Norm(x.Name) == Norm(p.Name) && x.CanWrite);
                if (pi is null)
                {
                    throw new UnsupportedCase("no paragraph member " + p.Name);
                }

                pi.SetValue(para, p.Name == "default_style" ? Style(p.Value) : LayoutConvert.To(p.Value, pi.PropertyType));
            }
        }

        try
        {
            ShapedParagraph shaped = para.Shape(reg);
            ParagraphLayout layout = shaped.Layout(a.GetProperty("width").GetDouble());
            w.WriteString("text", shaped.Text);
            w.WriteStartArray("warnings");
            foreach (string x in shaped.Warnings)
            {
                w.WriteStringValue(x);
            }

            w.WriteEndArray();
            w.WriteNumber("min_content", shaped.MinContentWidth);
            w.WriteNumber("max_content", shaped.MaxContentWidth);
            w.WriteNumber("height", layout.Height);
            w.WriteNumber("width", layout.Width);
            Lines(w, "lines", layout);
            if (a.TryGetProperty("split", out JsonElement sp))
            {
                (ParagraphLayout f, ParagraphLayout r) = layout.Split(sp.GetInt32());
                w.WriteStartObject("split");
                Lines(w, "first", f);
                Lines(w, "rest", r);
                w.WriteNumber("height_of_all", layout.HeightOf(0, layout.Lines.Count));
                w.WriteEndObject();
            }
        }
        catch (ArgumentException e)
        {
            throw new OperationError("other", "ArgumentException: " + e.Message);
        }
    }

    private static void Lines(Utf8JsonWriter w, string name, ParagraphLayout l)
    {
        w.WriteStartArray(name);
        foreach (ParagraphLine x in l.Lines)
        {
            w.WriteStartObject();
            w.WriteNumber("start", x.TextStart);
            w.WriteNumber("end", x.TextEnd);
            w.WriteNumber("top", x.Top);
            w.WriteNumber("height", x.Height);
            w.WriteNumber("baseline", x.Baseline);
            w.WriteNumber("width", x.Width);
            w.WriteNumber("x", x.X);
            w.WriteBoolean("ends_with_hyphen", x.EndsWithHyphen);
            w.WriteBoolean("paragraph_end", x.IsParagraphEnd);
            w.WriteBoolean("overflows", x.Overflows);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }
}
