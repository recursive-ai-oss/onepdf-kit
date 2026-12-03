using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using OnePdf.Hyphenation;
using OnePdf.Layout;

namespace OnePdfKit.Adapter;

/// <summary>`hyphenate`: the bundled and custom pattern hyphenators of the hyphenation package. <c>args.action</c> is one
/// of <c>languages</c>, <c>supported</c> and <c>resolve</c> (a list of tags), <c>breaks</c> (a bundled language),
/// <c>custom</c> (caller patterns and exceptions) or <c>auto</c> (calls with a language each); the answer is <c>value</c>.
/// Break points are offsets in UTF-16 code units from the start of the word.</summary>
internal sealed class HyphenateOperation : IOperation
{
    public string Name => "hyphenate";

    public IEnumerable<string> Capabilities => Array.Empty<string>();

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement a = req.Args;
        string action = a.GetProperty("action").GetString()!;
        w.WritePropertyName("value");
        switch (action)
        {
            case "languages":
                w.WriteStartArray();
                foreach (string l in Hyphenators.Languages)
                {
                    w.WriteStringValue(l);
                }

                w.WriteEndArray();
                break;
            case "supported":
                w.WriteStartObject();
                foreach (JsonElement t in a.GetProperty("tags").EnumerateArray())
                {
                    w.WriteBoolean(t.GetString()!, Hyphenators.IsSupported(t.GetString()!));
                }

                w.WriteEndObject();
                break;
            case "resolve":
                w.WriteStartObject();
                foreach (JsonElement t in a.GetProperty("tags").EnumerateArray())
                {
                    string? r = Hyphenators.Resolve(t.GetString()!);
                    if (r is null)
                    {
                        w.WriteNull(t.GetString()!);
                    }
                    else
                    {
                        w.WriteString(t.GetString()!, r);
                    }
                }

                w.WriteEndObject();
                break;
            case "breaks":
            case "custom":
            {
                HyphenationOptions options = Options(a);
                PatternHyphenator? ph = action == "breaks"
                    ? Hyphenators.For(a.GetProperty("language").GetString()!, options)
                    : PatternHyphenator.FromPatterns(Strings(a, "patterns"), Strings(a, "exceptions"), options);
                if (ph is null)
                {
                    w.WriteNullValue();
                    break;
                }

                w.WriteStartObject();
                w.WriteString("language", ph.Language);
                w.WriteNumber("left_min", ph.LeftMin);
                w.WriteNumber("right_min", ph.RightMin);
                w.WriteNumber("min_word_length", ph.MinWordLength);
                w.WriteStartObject("breaks");
                foreach (string word in Strings(a, "words"))
                {
                    w.WriteStartArray(word);
                    foreach (int b in ph.GetBreaks(word))
                    {
                        w.WriteNumberValue(b);
                    }

                    w.WriteEndArray();
                }

                w.WriteEndObject();
                w.WriteEndObject();
                break;
            }

            case "auto":
            {
                string? def = a.TryGetProperty("default_language", out JsonElement d) && d.ValueKind == JsonValueKind.String ? d.GetString() : null;
                IHyphenator h = Hyphenators.Auto(Options(a), def!);
                w.WriteStartArray();
                foreach (JsonElement c in a.GetProperty("calls").EnumerateArray())
                {
                    string? lang = c.TryGetProperty("language", out JsonElement l) && l.ValueKind == JsonValueKind.String ? l.GetString() : null;
                    w.WriteStartArray();
                    foreach (int b in h.GetBreaks(c.GetProperty("word").GetString()!, lang!))
                    {
                        w.WriteNumberValue(b);
                    }

                    w.WriteEndArray();
                }

                w.WriteEndArray();
                break;
            }

            default:
                throw new UnsupportedCase("hyphenate action " + action);
        }
    }

    private static List<string> Strings(JsonElement a, string name) =>
        a.TryGetProperty(name, out JsonElement e) ? e.EnumerateArray().Select(x => x.GetString()!).ToList() : new List<string>();

    /// <summary>Only the options the case names are set; the others keep the library's defaults.</summary>
    private static HyphenationOptions Options(JsonElement a)
    {
        if (!a.TryGetProperty("options", out JsonElement o))
        {
            return new HyphenationOptions();
        }

        int? Get(string n) => o.TryGetProperty(n, out JsonElement v) ? v.GetInt32() : null;
        int? min = Get("min_word_length");
        return new HyphenationOptions
        {
            MinWordLength = min ?? new HyphenationOptions().MinWordLength,
            LeftMin = Get("left_min"),
            RightMin = Get("right_min"),
        };
    }
}
