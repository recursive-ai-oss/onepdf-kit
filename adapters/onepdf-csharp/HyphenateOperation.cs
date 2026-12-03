using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using OnePdf.Hyphenation;
using OnePdf.Layout;

namespace OnePdfKit.Adapter;

/// <summary>`hyphenate`: the bundled and custom pattern hyphenators of the hyphenation package. <c>args.action</c> is one
/// of <c>languages</c>, <c>supported</c> (tags), <c>resolve</c> (tags), <c>breaks</c> (a bundled language), <c>auto</c>
/// (calls with a language each) or <c>custom</c> (caller patterns); the answer is <c>value</c>.</summary>
internal sealed class HyphenateOperation : IOperation
{
    public string Name => "hyphenate";

    public IEnumerable<string> Capabilities => Array.Empty<string>();

    public void Run(Request req, Utf8JsonWriter w)
    {
        LayoutDocConvert.Register();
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
                IHyphenator h = LayoutDocConvert.Hyphenator(a.GetProperty("hyphenator"));
                var ph = (PatternHyphenator)h;
                w.WriteStartObject();
                w.WriteString("language", ph.Language);
                w.WriteNumber("left_min", ph.LeftMin);
                w.WriteNumber("right_min", ph.RightMin);
                w.WriteNumber("min_word_length", ph.MinWordLength);
                w.WriteStartObject("breaks");
                foreach (JsonElement word in a.GetProperty("words").EnumerateArray())
                {
                    Write(w, word.GetString()!, ph.GetBreaks(word.GetString()!));
                }

                w.WriteEndObject();
                w.WriteStartObject("breaks_with_language");
                foreach (JsonElement word in a.GetProperty("words").EnumerateArray())
                {
                    Write(w, word.GetString()!, h.GetBreaks(word.GetString()!, "xx"));
                }

                w.WriteEndObject();
                w.WriteEndObject();
                break;
            }

            case "auto":
            {
                IHyphenator h = LayoutDocConvert.Hyphenator(a.GetProperty("hyphenator"));
                w.WriteStartArray();
                foreach (JsonElement c in a.GetProperty("calls").EnumerateArray())
                {
                    string? lang = c.TryGetProperty("language", out JsonElement l) && l.ValueKind == JsonValueKind.String ? l.GetString() : null;
                    IReadOnlyList<int> br = h.GetBreaks(c.GetProperty("word").GetString()!, lang!);
                    w.WriteStartArray();
                    foreach (int b in br)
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

    private static void Write(Utf8JsonWriter w, string word, IReadOnlyList<int> br)
    {
        w.WriteStartArray(word);
        foreach (int b in br)
        {
            w.WriteNumberValue(b);
        }

        w.WriteEndArray();
    }
}
