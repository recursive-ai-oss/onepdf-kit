using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using OnePdf;
using OnePdf.Hyphenation;
using OnePdf.Layout;

namespace OnePdfKit.Adapter;

/// <summary>Conversions the document-level layout cases need on top of <see cref="LayoutConvert"/>: units, print
/// setup, viewer preferences, save and writer options, hyphenators. Plain option classes are filled member by member
/// from their JSON object (names in lower snake case), so a case names the public API's own members.</summary>
internal static class LayoutDocConvert
{
    private static bool _registered;

    public static void Register()
    {
        if (_registered)
        {
            return;
        }

        _registered = true;
        LayoutConvert.Extra.Add(Convert);
    }

    private static string Norm(string s) => s.Replace("_", "", StringComparison.Ordinal).ToLowerInvariant();

    private static readonly HashSet<Type> Buildable = new()
    {
        typeof(PrintSetup), typeof(PdfViewerPreferences), typeof(PdfPrinterMarks), typeof(PdfBoxColorInfo), typeof(PdfSaveOptions),
        typeof(PdfAOptions), typeof(PdfUAOptions), typeof(PdfEncryptionOptions), typeof(PdfDocumentWriterOptions), typeof(HyphenationOptions),
    };

    public static object Build(Type t, JsonElement e)
    {
        object o = Activator.CreateInstance(t)!;
        foreach (JsonProperty p in e.EnumerateObject())
        {
            PropertyInfo? pi = t.GetProperties(BindingFlags.Public | BindingFlags.Instance).FirstOrDefault(x => Norm(x.Name) == Norm(p.Name) && x.GetSetMethod() is not null);
            if (pi is null)
            {
                throw new UnsupportedCase($"no settable member {t.Name}.{p.Name}");
            }

            pi.SetValue(o, LayoutConvert.To(p.Value, pi.PropertyType));
        }

        return o;
    }

    private static double Num(JsonElement e) => e.GetDouble();

    private static bool Convert(JsonElement e, Type t, out object? v)
    {
        v = null;
        Type u = Nullable.GetUnderlyingType(t) ?? t;
        if (e.ValueKind == JsonValueKind.Null)
        {
            return false;
        }

        if (u == typeof(double) && e.ValueKind == JsonValueKind.Object)
        {
            if (e.TryGetProperty("mm", out JsonElement mm))
            {
                v = Units.Mm(Num(mm));
                return true;
            }

            if (e.TryGetProperty("cm", out JsonElement cm))
            {
                v = Units.Cm(Num(cm));
                return true;
            }

            if (e.TryGetProperty("inch", out JsonElement inch))
            {
                v = Units.Inch(Num(inch));
                return true;
            }

            return false;
        }

        if (u == typeof(LayoutColor))
        {
            // {"bytes": [r, g, b]} is LayoutColor.FromBytes; a bare hex string ("336699", "369") is FromHex too.
            if (e.ValueKind == JsonValueKind.Object && e.TryGetProperty("bytes", out JsonElement by))
            {
                v = LayoutColor.FromBytes((byte)by[0].GetInt32(), (byte)by[1].GetInt32(), (byte)by[2].GetInt32());
                return true;
            }

            if (e.ValueKind == JsonValueKind.String && e.GetString()!.Length is 3 or 6 && e.GetString()!.All(Uri.IsHexDigit) && !e.GetString()!.StartsWith('#'))
            {
                v = LayoutColor.FromHex(e.GetString()!);
                return true;
            }

            return false;
        }

        if (u == typeof(PdfRectangle) && e.ValueKind == JsonValueKind.Array)
        {
            double[] a = e.EnumerateArray().Select(x => x.GetDouble()).ToArray();
            v = new PdfRectangle(a[0], a[1], a[2], a[3]);
            return true;
        }

        if (u == typeof(PdfPrintMargins))
        {
            if (e.ValueKind == JsonValueKind.Number)
            {
                v = new PdfPrintMargins(e.GetDouble());
                return true;
            }

            if (e.ValueKind == JsonValueKind.Array)
            {
                double[] a = e.EnumerateArray().Select(x => x.GetDouble()).ToArray();
                v = a.Length == 1 ? new PdfPrintMargins(a[0]) : new PdfPrintMargins(a[0], a[1], a[2], a[3]);
                return true;
            }

            return false;
        }

        if (u == typeof(PdfPrintPageRange) && e.ValueKind == JsonValueKind.Array)
        {
            v = new PdfPrintPageRange(e[0].GetInt32(), e[1].GetInt32());
            return true;
        }

        if (u == typeof(byte[]) && e.ValueKind == JsonValueKind.String)
        {
            v = System.Convert.FromHexString(e.GetString()!);
            return true;
        }

        if (u.IsEnum && u.IsDefined(typeof(FlagsAttribute), false) && (e.ValueKind == JsonValueKind.Array || e.ValueKind == JsonValueKind.String))
        {
            IEnumerable<string> names = e.ValueKind == JsonValueKind.Array ? e.EnumerateArray().Select(x => x.GetString()!) : e.GetString()!.Split('|');
            long bits = 0;
            foreach (string n in names)
            {
                string want = Norm(n.Trim());
                string? match = Enum.GetNames(u).FirstOrDefault(x => Norm(x) == want);
                if (match is null)
                {
                    throw new LayoutConvert.NoConversion($"not a {u.Name}: {n}");
                }

                bits |= System.Convert.ToInt64(Enum.Parse(u, match), CultureInfo.InvariantCulture);
            }

            v = Enum.ToObject(u, bits);
            return true;
        }

        if (u.IsGenericType && (u.GetGenericTypeDefinition() == typeof(IReadOnlyList<>) || u.GetGenericTypeDefinition() == typeof(IEnumerable<>)) && e.ValueKind == JsonValueKind.Array)
        {
            Type el = u.GetGenericArguments()[0];
            Type lt = typeof(List<>).MakeGenericType(el);
            var list = (System.Collections.IList)Activator.CreateInstance(lt)!;
            foreach (JsonElement x in e.EnumerateArray())
            {
                list.Add(LayoutConvert.To(x, el));
            }

            v = list;
            return true;
        }

        if (e.ValueKind == JsonValueKind.Object && Buildable.Contains(u))
        {
            v = Build(u, e);
            return true;
        }

        if (u == typeof(IHyphenator) && e.ValueKind == JsonValueKind.Object && (e.TryGetProperty("bundled", out _) || e.TryGetProperty("auto", out _) || e.TryGetProperty("patterns", out _)))
        {
            v = Hyphenator(e);
            return true;
        }

        return false;
    }

    private static HyphenationOptions? Options(JsonElement e) => e.TryGetProperty("options", out JsonElement o) ? (HyphenationOptions)Build(typeof(HyphenationOptions), o) : null;

    /// <summary><c>{"bundled": "en-us", "options": {...}}</c>, <c>{"auto": {"default_language": "en"}, "options": {...}}</c> or
    /// <c>{"patterns": [...], "exceptions": [...], "options": {...}}</c>.</summary>
    public static IHyphenator Hyphenator(JsonElement e)
    {
        if (e.TryGetProperty("bundled", out JsonElement b))
        {
            return Hyphenators.For(b.GetString()!, Options(e)!) ?? throw new OperationError("other", "no patterns for " + b.GetString());
        }

        if (e.TryGetProperty("auto", out JsonElement a))
        {
            string? dl = a.ValueKind == JsonValueKind.Object && a.TryGetProperty("default_language", out JsonElement d) ? d.GetString() : null;
            return Hyphenators.Auto(Options(e)!, dl!);
        }

        string[] pats = e.GetProperty("patterns").EnumerateArray().Select(x => x.GetString()!).ToArray();
        string[]? exc = e.TryGetProperty("exceptions", out JsonElement ex) ? ex.EnumerateArray().Select(x => x.GetString()!).ToArray() : null;
        return PatternHyphenator.FromPatterns(pats, exc!, Options(e)!);
    }
}
