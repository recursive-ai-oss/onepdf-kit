using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using OnePdf.Layout;

namespace OnePdfKit.Adapter;

/// <summary>Calls the public builder API by name from a JSON description (docs/suite-layout.md). A name is the API
/// member's name in lower snake case (<c>padding_top</c> calls <c>PaddingTop</c>); arguments are converted to the
/// parameter types by the rules in <see cref="LayoutConvert"/>. Only public members are reached.</summary>
internal static class LayoutCall
{
    private static string Norm(string s) => s.Replace("_", "", StringComparison.Ordinal).ToLowerInvariant();

    /// <summary>Calls <paramref name="name"/> on <paramref name="target"/> with the JSON arguments; tries the overloads
    /// whose arity fits and whose parameters accept the converted values. Throws <see cref="UnsupportedCase"/> when
    /// none does.</summary>
    public static object? Invoke(object target, string name, IReadOnlyList<JsonElement> args)
    {
        string want = Norm(name);
        Exception? last = null;
        foreach (MethodInfo m in target.GetType().GetMethods(BindingFlags.Public | BindingFlags.Instance)
                     .Where(m => Norm(m.Name) == want && !m.IsSpecialName)
                     .OrderBy(m => m.GetParameters().Length))
        {
            ParameterInfo[] ps = m.GetParameters();
            bool isParams = ps.Length > 0 && ps[^1].GetCustomAttribute<ParamArrayAttribute>() is not null;
            int required = ps.Count(p => !p.HasDefaultValue && p.GetCustomAttribute<ParamArrayAttribute>() is null);
            if (args.Count < required || (!isParams && args.Count > ps.Length))
            {
                continue;
            }

            if (ps.Any(p => p.ParameterType.IsByRefLike || p.ParameterType.IsGenericParameter))
            {
                continue;
            }

            try
            {
                var values = new object?[ps.Length];
                for (int i = 0; i < ps.Length; i++)
                {
                    if (isParams && i == ps.Length - 1)
                    {
                        Type el = ps[i].ParameterType.GetElementType()!;
                        Array arr = Array.CreateInstance(el, Math.Max(0, args.Count - i));
                        for (int k = i; k < args.Count; k++)
                        {
                            arr.SetValue(LayoutConvert.To(args[k], el), k - i);
                        }

                        values[i] = arr;
                    }
                    else if (i < args.Count)
                    {
                        values[i] = LayoutConvert.To(args[i], ps[i].ParameterType);
                    }
                    else
                    {
                        values[i] = ps[i].DefaultValue;
                    }
                }

                return m.Invoke(target, values);
            }
            catch (TargetInvocationException e) when (e.InnerException is not null)
            {
                throw e.InnerException;
            }
            catch (LayoutConvert.NoConversion e)
            {
                last = e;
            }
        }

        // A settable property of the same name (`TextFontRegistry.DefaultFamily`).
        PropertyInfo? p2 = target.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance)
            .FirstOrDefault(p => Norm(p.Name) == want && p.CanWrite && args.Count == 1);
        if (p2 is not null)
        {
            p2.SetValue(target, LayoutConvert.To(args[0], p2.PropertyType));
            return null;
        }

        throw new UnsupportedCase($"no public member {target.GetType().Name}.{name} takes these arguments" + (last is null ? "" : $" ({last.Message})"));
    }

    /// <summary>One entry of a call list: <c>"name"</c>, <c>["name", arg, ...]</c>.</summary>
    public static object? InvokeEntry(object target, JsonElement entry)
    {
        if (entry.ValueKind == JsonValueKind.String)
        {
            return Invoke(target, entry.GetString()!, Array.Empty<JsonElement>());
        }

        var items = entry.EnumerateArray().ToList();
        return Invoke(target, items[0].GetString()!, items.Skip(1).ToList());
    }

    /// <summary>Applies a list of call entries; results are ignored (descriptors mutate themselves).</summary>
    public static void Apply(object target, JsonElement list)
    {
        if (list.ValueKind != JsonValueKind.Array)
        {
            return;
        }

        foreach (JsonElement e in list.EnumerateArray())
        {
            InvokeEntry(target, e);
        }
    }

    /// <summary>One member as a call: an array value is the argument list, <c>true</c> a call without arguments (or
    /// with the one boolean when no such overload exists), <c>false</c> no call.</summary>
    public static void ApplyOne(object target, string name, JsonElement v)
    {
        if (v.ValueKind == JsonValueKind.False)
        {
            return;
        }

        if (v.ValueKind == JsonValueKind.True)
        {
            try
            {
                Invoke(target, name, Array.Empty<JsonElement>());
            }
            catch (UnsupportedCase)
            {
                Invoke(target, name, new[] { v });
            }
        }
        else if (v.ValueKind == JsonValueKind.Array && name is not ("families" or "font_family"))
        {
            Invoke(target, name, v.EnumerateArray().ToList());
        }
        else
        {
            Invoke(target, name, new[] { v });
        }
    }

    /// <summary>An object's members as calls (see <see cref="ApplyOne"/>), skipping <paramref name="skip"/>.</summary>
    public static void ApplyMembers(object target, JsonElement obj, params string[] skip)
    {
        foreach (JsonProperty p in obj.EnumerateObject())
        {
            if (!skip.Contains(p.Name))
            {
                ApplyOne(target, p.Name, p.Value);
            }
        }
    }
}

/// <summary>JSON to the parameter types of the public API.</summary>
internal static class LayoutConvert
{
    internal sealed class NoConversion : Exception
    {
        public NoConversion(string m) : base(m) { }
    }

    private static string Norm(string s) => s.Replace("_", "", StringComparison.Ordinal).Replace("-", "", StringComparison.Ordinal).ToLowerInvariant();

    public static LayoutColor Color(JsonElement e)
    {
        if (e.ValueKind == JsonValueKind.String)
        {
            string s = e.GetString()!;
            if (s.StartsWith('#'))
            {
                return LayoutColor.FromHex(s);
            }

            PropertyInfo? p = typeof(Colors).GetProperties(BindingFlags.Public | BindingFlags.Static).FirstOrDefault(x => Norm(x.Name) == Norm(s));
            if (p is not null)
            {
                return (LayoutColor)p.GetValue(null)!;
            }
        }
        else if (e.ValueKind == JsonValueKind.Object && e.TryGetProperty("gray", out JsonElement g))
        {
            return LayoutColor.Grey(g.GetDouble());
        }
        else if (e.ValueKind == JsonValueKind.Object && e.TryGetProperty("rgb", out JsonElement rgb))
        {
            double[] c = rgb.EnumerateArray().Select(x => x.GetDouble()).ToArray();
            return new LayoutColor(c[0], c[1], c[2]);
        }

        throw new NoConversion($"not a colour: {e}");
    }

    private static OnePdf.PdfGradientColor StopColor(JsonElement e)
    {
        if (e.ValueKind == JsonValueKind.Object && e.TryGetProperty("gray", out JsonElement g))
        {
            return OnePdf.PdfGradientColor.Gray(g.GetDouble());
        }

        if (e.ValueKind == JsonValueKind.Object && e.TryGetProperty("cmyk", out JsonElement k))
        {
            double[] c = k.EnumerateArray().Select(x => x.GetDouble()).ToArray();
            return OnePdf.PdfGradientColor.Cmyk(c[0], c[1], c[2], c[3]);
        }

        LayoutColor col = Color(e);
        return new LayoutGradientStop(0, col).Color;
    }

    public static LayoutGradient Gradient(JsonElement e)
    {
        if (e.ValueKind != JsonValueKind.Object || !e.TryGetProperty("gradient", out JsonElement kind))
        {
            throw new NoConversion("not a gradient");
        }

        LayoutGradientStop[] stops = e.GetProperty("stops").EnumerateArray()
            .Select(s => new LayoutGradientStop(s[0].GetDouble(), StopColor(s[1]))).ToArray();
        switch (kind.GetString())
        {
            case "linear":
                return LayoutGradient.Linear(e.GetProperty("angle").GetDouble(), stops);
            case "horizontal":
                return LayoutGradient.Horizontal(stops);
            case "vertical":
                return LayoutGradient.Vertical(stops);
            case "circle":
                return LayoutGradient.Circle(stops, e.TryGetProperty("center_x", out JsonElement cx) ? cx.GetDouble() : 0.5,
                    e.TryGetProperty("center_y", out JsonElement cy) ? cy.GetDouble() : 0.5,
                    e.TryGetProperty("extent", out JsonElement ex) ? (RadialExtent)To(ex, typeof(RadialExtent))! : RadialExtent.FarthestCorner);
            default:
                throw new NoConversion("unknown gradient " + kind);
        }
    }

    /// <summary>Converters other layout files register for types and shapes this file does not know; each returns true
    /// and the value when it converts. They run before the built-in rules.</summary>
    public delegate bool ExtraConverter(JsonElement e, Type t, out object? value);

    public static readonly List<ExtraConverter> Extra = new();

    public static object? To(JsonElement e, Type t)
    {
        foreach (ExtraConverter x in Extra)
        {
            if (x(e, t, out object? v))
            {
                return v;
            }
        }

        Type? under = Nullable.GetUnderlyingType(t);
        if (under is not null)
        {
            return e.ValueKind == JsonValueKind.Null ? null : To(e, under);
        }

        if (t == typeof(object))
        {
            return e.ToString();
        }

        if (t == typeof(double))
        {
            return e.ValueKind == JsonValueKind.Number ? e.GetDouble() : throw new NoConversion($"not a number: {e}");
        }

        if (t == typeof(int))
        {
            return e.ValueKind == JsonValueKind.Number && e.TryGetInt32(out int i) ? i : throw new NoConversion($"not an integer: {e}");
        }

        if (t == typeof(long))
        {
            return e.ValueKind == JsonValueKind.Number && e.TryGetInt64(out long l) ? l : throw new NoConversion($"not an integer: {e}");
        }

        if (t == typeof(decimal))
        {
            return e.ValueKind == JsonValueKind.Number ? e.GetDecimal() : throw new NoConversion($"not a number: {e}");
        }

        if (t == typeof(bool))
        {
            return e.ValueKind is JsonValueKind.True or JsonValueKind.False ? e.GetBoolean() : throw new NoConversion($"not a boolean: {e}");
        }

        if (t == typeof(string))
        {
            return e.ValueKind == JsonValueKind.String ? e.GetString() : e.ValueKind == JsonValueKind.Null ? null : throw new NoConversion($"not a string: {e}");
        }

        if (t.IsEnum)
        {
            if (e.ValueKind == JsonValueKind.String)
            {
                string want = Norm(e.GetString()!);
                foreach (string n in Enum.GetNames(t))
                {
                    if (Norm(n) == want)
                    {
                        return Enum.Parse(t, n);
                    }
                }
            }

            throw new NoConversion($"not a {t.Name}: {e}");
        }

        if (t == typeof(LayoutColor))
        {
            return Color(e);
        }

        if (t == typeof(LayoutGradient))
        {
            return Gradient(e);
        }

        if (t == typeof(ColorPalette))
        {
            // "default", "light", "dark" or {"index": n}
            if (e.ValueKind == JsonValueKind.Object && e.TryGetProperty("index", out JsonElement ix))
            {
                return ColorPalette.FromIndex(ix.GetInt32());
            }

            return e.GetString() switch
            {
                "default" => ColorPalette.Default,
                "light" => ColorPalette.Light,
                "dark" => ColorPalette.Dark,
                _ => throw new NoConversion("unknown palette"),
            };
        }

        if (t == typeof(PageSize))
        {
            if (e.ValueKind == JsonValueKind.String)
            {
                PropertyInfo? p = typeof(PageSize).GetProperties(BindingFlags.Public | BindingFlags.Static).FirstOrDefault(x => Norm(x.Name) == Norm(e.GetString()!));
                if (p is not null)
                {
                    return p.GetValue(null);
                }
            }

            throw new NoConversion("not a page size");
        }

        if (t == typeof(Func<int, string>) && e.ValueKind == JsonValueKind.Object && e.TryGetProperty("template", out JsonElement tpl))
        {
            string template = tpl.GetString()!;
            return new Func<int, string>(n => template.Replace("{n}", n.ToString(CultureInfo.InvariantCulture), StringComparison.Ordinal));
        }

        if (t == typeof(Func<int, LayoutColor?>) && e.ValueKind == JsonValueKind.Object)
        {
            // {"even": colour, "odd": colour, "first": colour} by row index (zero based).
            LayoutColor? even = e.TryGetProperty("even", out JsonElement ev) ? Color(ev) : null;
            LayoutColor? odd = e.TryGetProperty("odd", out JsonElement od) ? Color(od) : null;
            return new Func<int, LayoutColor?>(i => i % 2 == 0 ? even : odd);
        }

        if (t == typeof(Func<PagePosition, bool>) && e.ValueKind == JsonValueKind.Object)
        {
            // {"page": "first" | "even" | "odd" | "first_in_section" | "not_first"} or {"index_at_least": n} or {"index_below": n}.
            if (e.TryGetProperty("page", out JsonElement pg))
            {
                return pg.GetString() switch
                {
                    "first" => new Func<PagePosition, bool>(p => p.IsFirstPage),
                    "not_first" => new Func<PagePosition, bool>(p => !p.IsFirstPage),
                    "even" => new Func<PagePosition, bool>(p => p.IsEvenNumber),
                    "odd" => new Func<PagePosition, bool>(p => !p.IsEvenNumber),
                    "first_in_section" => new Func<PagePosition, bool>(p => p.IsFirstInSection),
                    _ => throw new NoConversion("unknown page predicate"),
                };
            }

            if (e.TryGetProperty("index_at_least", out JsonElement lo))
            {
                int n = lo.GetInt32();
                return new Func<PagePosition, bool>(p => p.Index >= n);
            }

            if (e.TryGetProperty("index_below", out JsonElement hi))
            {
                int n = hi.GetInt32();
                return new Func<PagePosition, bool>(p => p.Index < n);
            }
        }

        if (t == typeof(KnuthPlassOptions) && e.ValueKind == JsonValueKind.Object)
        {
            return KnuthPlass(e);
        }

        if (t == typeof(IHyphenator) && e.ValueKind == JsonValueKind.Object)
        {
            return new TableHyphenator(e);
        }

        if (t == typeof(string[]) && e.ValueKind == JsonValueKind.Array)
        {
            return e.EnumerateArray().Select(x => x.GetString()!).ToArray();
        }

        throw new NoConversion($"cannot convert {e.ValueKind} to {t.Name}");
    }

    /// <summary>{"tolerance": 300, ...}: the options' own property names in snake case; unnamed ones keep the defaults.</summary>
    public static KnuthPlassOptions KnuthPlass(JsonElement e)
    {
        var o = new KnuthPlassOptions();
        foreach (JsonProperty p in e.EnumerateObject())
        {
            PropertyInfo? pi = typeof(KnuthPlassOptions).GetProperties(BindingFlags.Public | BindingFlags.Instance).FirstOrDefault(x => Norm(x.Name) == Norm(p.Name));
            if (pi is null)
            {
                throw new UnsupportedCase("no Knuth-Plass option " + p.Name);
            }

            pi.SetValue(o, To(p.Value, pi.PropertyType));
        }

        return o;
    }
}

/// <summary>A hyphenator that answers from a table in the case: <c>{"words": {"extraordinary": [5, 8]}}</c>, offsets
/// counted in characters from the start of the word; the language is ignored.</summary>
internal sealed class TableHyphenator : IHyphenator
{
    private readonly Dictionary<string, IReadOnlyList<int>> _words = new(StringComparer.Ordinal);

    public TableHyphenator(JsonElement spec)
    {
        foreach (JsonProperty p in spec.GetProperty("words").EnumerateObject())
        {
            _words[p.Name] = p.Value.EnumerateArray().Select(x => x.GetInt32()).ToList();
        }
    }

    public IReadOnlyList<int> GetBreaks(string word, string? language) => _words.TryGetValue(word, out IReadOnlyList<int>? b) ? b : Array.Empty<int>();
}
