using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using OnePdf.Layout;

namespace OnePdfKit.Adapter;

/// <summary>`layout_media`: the `layout` operation plus the element kinds of dynamic content, images, SVG and
/// barcodes (docs/suite-layout.md). It answers exactly what `layout` answers.</summary>
internal sealed class LayoutMediaOperation : IOperation
{
    public string Name => "layout_media";

    public IEnumerable<string> Capabilities => Array.Empty<string>();

    public void Run(Request req, Utf8JsonWriter w)
    {
        LayoutMediaKinds.Register();
        new LayoutOperation().Run(req, w);
    }
}

/// <summary>Element kinds: <c>rich_text</c>, <c>page_number_text</c>, <c>dynamic_text</c>, <c>toc</c>, <c>image</c>,
/// <c>svg</c>, <c>qr</c> and <c>barcode</c>. Decorations (heading, bookmark, anchor, hyperlink, accumulate, marker, ...)
/// are ordinary <c>decorate</c> calls.</summary>
internal static class LayoutMediaKinds
{
    private static bool _registered;

    public static void Register()
    {
        if (!_registered)
        {
            _registered = true;
            LayoutBuild.Kinds.Add(Fill);
        }
    }

    private static bool Fill(Slot slot, JsonElement node, Dictionary<string, byte[]> inputs)
    {
        foreach (JsonProperty p in node.EnumerateObject())
        {
            switch (p.Name)
            {
                case "decorate":
                case "width_item":
                case "primary":
                case "marker":
                case "cell":
                    continue;
                case "rich_text":
                    RichText(slot, p.Value);
                    return true;
                case "page_number_text":
                    {
                        PageNumberTextDescriptor d = slot.PageNumberText(p.Value.GetProperty("format").GetString()!);
                        Calls(d, p.Value);
                        return true;
                    }

                case "dynamic_text":
                    {
                        DynamicTextDescriptor d = slot.DynamicText(Callback(p.Value.GetProperty("parts")));
                        Calls(d, p.Value);
                        return true;
                    }

                case "toc":
                    Toc(slot, p.Value);
                    return true;
                case "element":
                    {
                        // {"class": "PageNumber", "props": {...}}: a public element class of the package, built and set by property name.
                        Type t = typeof(Slot).Assembly.GetType("OnePdf.Layout." + p.Value.GetProperty("class").GetString(), throwOnError: false)
                            ?? throw new UnsupportedCase("no element class " + p.Value.GetProperty("class"));
                        var el = (Element)Activator.CreateInstance(t)!;
                        if (p.Value.TryGetProperty("props", out JsonElement props))
                        {
                            SetProps(el, props);
                        }

                        slot.Element(el);
                        return true;
                    }
                case "image":
                    {
                        ImageDescriptor d = p.Value.TryGetProperty("path", out JsonElement path)
                            ? slot.Image(TempFile(inputs[p.Value.GetProperty("input").GetString()!], path.GetString()!))
                            : slot.Image(inputs[p.Value.GetProperty("input").GetString()!]);
                        Calls(d, p.Value);
                        return true;
                    }

                case "svg":
                    Svg(slot, p.Value, inputs);
                    return true;
                case "qr":
                    {
                        BarcodeDescriptor d = slot.QrCode(p.Value.GetProperty("value").GetString()!);
                        Calls(d, p.Value);
                        return true;
                    }

                case "barcode":
                    {
                        var sym = (BarcodeSymbology)LayoutConvert.To(p.Value.GetProperty("symbology"), typeof(BarcodeSymbology))!;
                        BarcodeDescriptor d = slot.Barcode(sym, p.Value.GetProperty("value").GetString()!);
                        Calls(d, p.Value);
                        return true;
                    }

                default:
                    return false;
            }
        }

        return false;
    }

    /// <summary>The element's <c>calls</c> member: a list of [name, args...] entries on its descriptor.</summary>
    private static void Calls(object target, JsonElement spec)
    {
        if (spec.TryGetProperty("calls", out JsonElement calls))
        {
            LayoutCall.Apply(target, calls);
        }
    }

    // Images given by path are written under a temporary directory and read back by the library from there.
    private static string TempFile(byte[] data, string name)
    {
        string dir = Path.Combine(Path.GetTempPath(), "onepdf-kit-media");
        Directory.CreateDirectory(dir);
        string file = Path.Combine(dir, Path.GetFileName(name));
        File.WriteAllBytes(file, data);
        return file;
    }

    private static void RichText(Slot slot, JsonElement spec)
    {
        slot.Text(t =>
        {
            if (spec.TryGetProperty("format", out JsonElement f))
            {
                LayoutCall.Apply(t, f);
            }

            foreach (JsonElement part in spec.GetProperty("parts").EnumerateArray())
            {
                object d;
                if (part.TryGetProperty("span", out JsonElement s))
                {
                    d = t.Span(s.GetString()!);
                }
                else if (part.TryGetProperty("page_number", out JsonElement kind))
                {
                    d = kind.GetString() switch
                    {
                        "current" => t.CurrentPageNumber(),
                        "total" => t.TotalPages(),
                        "section" => t.SectionPages(),
                        _ => throw new UnsupportedCase("page number kind " + kind),
                    };
                }
                else
                {
                    throw new UnsupportedCase("rich text part " + part);
                }

                Calls(d, part);
            }
        });
    }

    /// <summary>The callback of a dynamic text from its parts: a literal string, or an object naming a page value:
    /// <c>{"value": "sum", "key": "amount", "format": "N2"}</c>. Numbers use the invariant culture.</summary>
    private static Func<PageValues, string> Callback(JsonElement parts)
    {
        var list = parts.EnumerateArray().Select(x => x.Clone()).ToList();
        return v =>
        {
            var sb = new System.Text.StringBuilder();
            foreach (JsonElement part in list)
            {
                if (part.ValueKind == JsonValueKind.String)
                {
                    sb.Append(part.GetString());
                    continue;
                }

                string what = part.GetProperty("value").GetString()!;
                string key = part.TryGetProperty("key", out JsonElement k) ? k.GetString()! : "";
                string? format = part.TryGetProperty("format", out JsonElement fm) ? fm.GetString() : null;
                object? val = what switch
                {
                    "page_index" => v.PageIndex,
                    "section_index" => v.SectionIndex,
                    "page_number" => v.PageNumber,
                    "page_label" => v.PageLabel,
                    "sum" => v.Sum(key),
                    "total" => v.Total(key),
                    "brought_forward" => v.BroughtForward(key),
                    "first" => v.First(key),
                    "last" => v.Last(key),
                    "current" => v.Current(key),
                    "entering" => v.Entering(key),
                    _ => throw new UnsupportedCase("page value " + what),
                };
                string text = val is IFormattable f && format is not null ? f.ToString(format, System.Globalization.CultureInfo.InvariantCulture)
                    : Convert.ToString(val, System.Globalization.CultureInfo.InvariantCulture) ?? "";
                if (val is null && part.TryGetProperty("none", out JsonElement none))
                {
                    text = none.GetString()!;
                }

                sb.Append(text);
            }

            return sb.ToString();
        };
    }

    private static void SetProps(object target, JsonElement spec)
    {
        foreach (JsonProperty p in spec.EnumerateObject())
        {
            PropertyInfo pi = target.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance)
                .FirstOrDefault(x => x.Name.Replace("_", "", StringComparison.Ordinal).Equals(p.Name.Replace("_", "", StringComparison.Ordinal), StringComparison.OrdinalIgnoreCase) && x.CanWrite)
                ?? throw new UnsupportedCase($"no settable {target.GetType().Name}.{p.Name}");
            pi.SetValue(target, LayoutConvert.To(p.Value, pi.PropertyType));
        }
    }

    /// <summary>{"calls": [[levels, 1, 2], ...], "style": {props}, "level_styles": {"1": {props}}}.</summary>
    private static void Toc(Slot slot, JsonElement spec)
    {
        slot.TableOfContents(toc =>
        {
            Calls(toc, spec);
            if (spec.TryGetProperty("style", out JsonElement st))
            {
                toc.Style(s => SetProps(s, st));
            }

            if (spec.TryGetProperty("level_styles", out JsonElement ls))
            {
                foreach (JsonProperty p in ls.EnumerateObject())
                {
                    JsonElement props = p.Value;
                    toc.Level(int.Parse(p.Name, System.Globalization.CultureInfo.InvariantCulture), s => SetProps(s, props));
                }
            }
        });
    }

    /// <summary>{"input": name} (bytes) or {"text": "<svg ...>"}; {"limits": {...}} parses with those limits first.</summary>
    private static void Svg(Slot slot, JsonElement spec, Dictionary<string, byte[]> inputs)
    {
        SvgDescriptor d;
        if (spec.TryGetProperty("limits", out JsonElement lim))
        {
            SvgLimits limits = new();
            foreach (JsonProperty p in lim.EnumerateObject())
            {
                PropertyInfo pi = typeof(SvgLimits).GetProperties(BindingFlags.Public | BindingFlags.Instance)
                    .First(x => x.Name.Equals(p.Name.Replace("_", "", StringComparison.Ordinal), StringComparison.OrdinalIgnoreCase));
                pi.SetValue(limits, LayoutConvert.To(p.Value, pi.PropertyType));
            }

            SvgImage img = spec.TryGetProperty("text", out JsonElement t0)
                ? SvgImage.Parse(t0.GetString()!, limits)
                : SvgImage.Parse(inputs[spec.GetProperty("input").GetString()!], limits);
            d = slot.Svg(img);
        }
        else if (spec.TryGetProperty("text", out JsonElement t))
        {
            d = slot.Svg(t.GetString()!);
        }
        else
        {
            d = slot.Svg(inputs[spec.GetProperty("input").GetString()!]);
        }

        Calls(d, spec);
    }
}
