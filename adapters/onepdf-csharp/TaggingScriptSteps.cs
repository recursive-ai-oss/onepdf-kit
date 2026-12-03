using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using OnePdf;
using OnePdf.Text;

namespace OnePdfKit.Adapter;

internal sealed partial class TaggingScript
{
    private readonly List<string> _labelCalls = new();

    private PdfDocument DocOf(string name) => name == "main" ? _doc : _others[name];

    private IReadOnlyList<PdfPageText> Pages(string name) => _text[name];

    // -- extraction -----------------------------------------------------------------------------------------

    private void Extract(JsonElement s, Utf8JsonWriter w)
    {
        string source = s.Str("source", "main");
        var options = new PdfTextOptions
        {
            RetainGlyphs = s.Flag("retain_glyphs", true),
            UseStructureTree = s.Flag("use_structure_tree", false),
        };
        if (s.Has("detect_headers_and_footers"))
        {
            options.DetectHeadersAndFooters = s.Flag("detect_headers_and_footers");
        }

        IReadOnlyList<PdfPageText> pages = DocOf(source).ExtractText(options, CancellationToken.None);
        _text[s.Str("as", source)] = pages;
        w.WriteStartArray("pages");
        foreach (PdfPageText p in pages)
        {
            w.WriteStartArray();
            foreach (PdfTextBlock b in p.Blocks)
            {
                w.WriteStartObject();
                w.WriteString("role", b.Role.ToString());
                w.WriteBoolean("is_table", b.IsTable);
                w.WriteStartArray("lines");
                foreach (PdfTextLine l in b.Lines)
                {
                    w.WriteStartObject();
                    w.WriteString("text", l.Text);
                    w.WriteNumber("words", l.Words.Count);
                    w.WriteStartArray("cell_starts");
                    foreach (int c in l.CellStarts)
                    {
                        w.WriteNumberValue(c);
                    }

                    w.WriteEndArray();
                    w.WriteEndObject();
                }

                w.WriteEndArray();
                w.WriteEndObject();
            }

            w.WriteEndArray();
        }

        w.WriteEndArray();
    }

    // -- the plan -------------------------------------------------------------------------------------------

    private void PlanAdd(JsonElement s, Utf8JsonWriter w)
    {
        PdfTagRole role = Enum.Parse<PdfTagRole>(s.GetProperty("role").GetString()!);
        PdfTagContent[] content = s.Has("content") ? s.GetProperty("content").EnumerateArray().Select(Content).ToArray() : Array.Empty<PdfTagContent>();
        PdfTagElement e = s.Has("parent") ? _elements[s.GetProperty("parent").GetString()!].Add(role, content) : _plan!.Add(role, content);
        if (s.Has("alt"))
        {
            e.Alt = s.GetProperty("alt").GetString();
        }

        if (s.Has("actual_text"))
        {
            e.ActualText = s.GetProperty("actual_text").GetString();
        }

        if (s.Has("lang"))
        {
            e.Lang = s.GetProperty("lang").GetString();
        }

        if (s.Has("scope"))
        {
            e.Scope = Enum.Parse<PdfTagScope>(s.GetProperty("scope").GetString()!);
        }

        if (s.Has("row_span"))
        {
            e.RowSpan = s.GetProperty("row_span").GetInt32();
        }

        if (s.Has("col_span"))
        {
            e.ColSpan = s.GetProperty("col_span").GetInt32();
        }

        if (s.Has("as"))
        {
            _elements[s.GetProperty("as").GetString()!] = e;
        }
    }

    private PdfTagContent Content(JsonElement c)
    {
        string source = c.Str("source", "main");
        int page = c.GetProperty("page").GetInt32();
        switch (c.GetProperty("kind").GetString())
        {
            case "block":
                return PdfTagContent.Block(Pages(source)[page], c.GetProperty("block").GetInt32());
            case "block_object":
            {
                PdfPageText pt = Pages(source)[page];
                return PdfTagContent.Block(pt, pt.Blocks[c.GetProperty("block").GetInt32()]);
            }

            case "lines":
            {
                PdfPageText pt = Pages(source)[page];
                return PdfTagContent.Lines(pt, pt.Blocks[c.GetProperty("block").GetInt32()], c.GetProperty("first").GetInt32(), c.GetProperty("count").GetInt32());
            }

            case "words":
            {
                PdfPageText pt = Pages(source)[page];
                PdfTextLine line = pt.Blocks[c.GetProperty("block").GetInt32()].Lines[c.GetProperty("line").GetInt32()];
                return PdfTagContent.Words(pt, line, c.GetProperty("first").GetInt32(), c.GetProperty("count").GetInt32());
            }

            case "cell":
            {
                PdfPageText pt = Pages(source)[page];
                PdfTextLine line = pt.Blocks[c.GetProperty("block").GetInt32()].Lines[c.GetProperty("line").GetInt32()];
                return PdfTagContent.Cell(pt, line, c.GetProperty("cell").GetInt32());
            }

            case "graphics":
                return c.Flag("with_page_text")
                    ? PdfTagContent.Graphics(Pages(source)[page], FormsAnnotateSupport.Rect(c.GetProperty("rect")))
                    : PdfTagContent.Graphics(page, FormsAnnotateSupport.Rect(c.GetProperty("rect")));
            case "annotation":
                return PdfTagContent.Annotation(DocOf(source).Pages[page].Annotations[c.GetProperty("index").GetInt32()]);
            default:
                throw new UnsupportedCase("content kind " + c.GetProperty("kind").GetString());
        }
    }

    private static PdfBlockRole? ParseRole(string spec)
    {
        if (spec == "NULL")
        {
            return null;
        }

        if (spec == "ARTIFACT")
        {
            return PdfBlockRole.Artifact;
        }

        if (spec.StartsWith("FIGURE:", StringComparison.Ordinal))
        {
            return PdfBlockRole.Figure(spec[7..]);
        }

        if (spec.Length == 2 && spec[0] == 'H' && char.IsAsciiDigit(spec[1]))
        {
            return PdfBlockRole.Heading(spec[1] - '0');
        }

        return spec switch
        {
            "P" => PdfBlockRole.Paragraph,
            "LI" => PdfBlockRole.ListItem,
            "TABLE" => PdfBlockRole.Table,
            "TABLE+" => PdfBlockRole.TableContinued,
            "DEFAULT" => default(PdfBlockRole),
            _ => throw new UnsupportedCase("role " + spec),
        };
    }

    private Func<PdfTagBlock, PdfBlockRole?> RoleFn(JsonElement s, out List<string> asked)
    {
        var list = new List<string>();
        asked = list;
        JsonElement roles = s.Has("roles") ? s.GetProperty("roles") : default;
        string def = roles.Str("default", "P");
        JsonElement blocks = roles.Has("blocks") ? roles.GetProperty("blocks") : default;
        return b =>
        {
            string key = $"{b.PageIndex}:{b.BlockIndex}";
            list.Add(key);
            string spec = def;
            if (blocks.ValueKind == JsonValueKind.Object && blocks.TryGetProperty(key, out JsonElement v))
            {
                spec = v.GetString()!;
            }

            return ParseRole(spec);
        };
    }

    private PdfTagOptions Options(JsonElement s, out List<string> customized)
    {
        var calls = new List<string>();
        customized = calls;
        var o = new PdfTagOptions();
        JsonElement j = s.Has("options") ? s.GetProperty("options") : default;
        if (j.ValueKind != JsonValueKind.Object)
        {
            return o;
        }

        if (j.Has("title")) { o.Title = j.GetProperty("title").GetString(); }
        if (j.Has("language")) { o.Language = j.GetProperty("language").GetString(); }
        if (j.Has("split_list_blocks")) { o.SplitListBlocks = j.Flag("split_list_blocks"); }
        if (j.Has("split_list_labels")) { o.SplitListLabels = j.Flag("split_list_labels"); }
        if (j.Has("tag_links")) { o.TagLinks = j.Flag("tag_links"); }
        if (j.Has("tag_annotations")) { o.TagAnnotations = j.Flag("tag_annotations"); }
        if (j.Has("keep_headers_and_footers")) { o.KeepHeadersAndFooters = j.Flag("keep_headers_and_footers"); }
        if (j.Has("table_header_rows")) { o.TableHeaderRows = j.GetProperty("table_header_rows").GetInt32(); }
        if (j.Has("table_header_columns")) { o.TableHeaderColumns = j.GetProperty("table_header_columns").GetInt32(); }
        if (j.Has("header_row_scope")) { o.HeaderRowScope = Enum.Parse<PdfTagScope>(j.GetProperty("header_row_scope").GetString()!); }
        if (j.Has("header_column_scope")) { o.HeaderColumnScope = Enum.Parse<PdfTagScope>(j.GetProperty("header_column_scope").GetString()!); }
        if (j.Has("figures"))
        {
            foreach (JsonElement f in j.GetProperty("figures").EnumerateArray())
            {
                o.Figures.Add(new PdfTagFigure(f.GetProperty("page").GetInt32(), FormsAnnotateSupport.Rect(f.GetProperty("rect")), f.Str("alt")));
            }
        }

        if (j.Has("is_list_label"))
        {
            var labels = new HashSet<string>(j.GetProperty("is_list_label").EnumerateArray().Select(x => x.GetString()!), StringComparer.Ordinal);
            o.IsListLabel = t =>
            {
                _labelCalls.Add(t);
                return labels.Contains(t);
            };
        }

        if (j.Has("customize"))
        {
            JsonElement rules = j.GetProperty("customize");
            o.Customize = (e, b) =>
            {
                calls.Add(b is null ? $"{e.Role}@-" : $"{e.Role}@{b.PageIndex}:{b.BlockIndex}");
                foreach (JsonElement r in rules.EnumerateArray())
                {
                    if (r.Has("role") && r.GetProperty("role").GetString() != e.Role.ToString())
                    {
                        continue;
                    }

                    if (r.Has("block") && (b is null || r.GetProperty("block").GetString() != $"{b.PageIndex}:{b.BlockIndex}"))
                    {
                        continue;
                    }

                    JsonElement set = r.GetProperty("set");
                    if (set.Has("alt")) { e.Alt = set.GetProperty("alt").GetString(); }
                    if (set.Has("actual_text")) { e.ActualText = set.GetProperty("actual_text").GetString(); }
                    if (set.Has("lang")) { e.Lang = set.GetProperty("lang").GetString(); }
                    if (set.Has("scope")) { e.Scope = Enum.Parse<PdfTagScope>(set.GetProperty("scope").GetString()!); }
                    if (set.Has("row_span")) { e.RowSpan = set.GetProperty("row_span").GetInt32(); }
                    if (set.Has("col_span")) { e.ColSpan = set.GetProperty("col_span").GetInt32(); }
                }
            };
        }

        return o;
    }

    private void WriteAsked(Utf8JsonWriter w, List<string> asked, List<string> customized)
    {
        WriteStrings(w, "asked", asked);
        WriteStrings(w, "customized", customized);
        WriteStrings(w, "label_calls", _labelCalls);
        _labelCalls.Clear();
    }

    // -- the structure tree ---------------------------------------------------------------------------------

    private PdfStructureTree Tree() => _tree ??= _doc.StructureTree ?? throw new InvalidOperationException("the document has no structure tree");

    private PdfStructureItem Item(JsonElement path)
    {
        IReadOnlyList<PdfStructureItem> cur = Tree().Children;
        PdfStructureItem? it = null;
        foreach (JsonElement i in path.EnumerateArray())
        {
            it = cur[i.GetInt32()];
            cur = it is PdfStructureNode n ? n.Children : Array.Empty<PdfStructureItem>();
        }

        return it ?? throw new ArgumentException("the path names the root");
    }

    private PdfStructureNode Node(JsonElement path) => Item(path) as PdfStructureNode ?? throw new ArgumentException("the path names content, not an element");

    private void SetProp(JsonElement s)
    {
        PdfStructureNode n = Node(s.GetProperty("path"));
        string prop = s.GetProperty("prop").GetString()!;
        JsonElement v = s.TryGetProperty("value", out JsonElement vv) ? vv : default;
        string? str = v.ValueKind == JsonValueKind.String ? v.GetString() : null;
        int? num = v.ValueKind == JsonValueKind.Number ? v.GetInt32() : null;
        switch (prop)
        {
            case "alt": n.Alt = str; break;
            case "actual_text": n.ActualText = str; break;
            case "expansion": n.Expansion = str; break;
            case "lang": n.Language = str; break;
            case "title": n.Title = str; break;
            case "scope": n.Scope = str is null ? null : Enum.Parse<PdfTagScope>(str); break;
            case "col_span": n.ColSpan = num; break;
            case "row_span": n.RowSpan = num; break;
            case "list_numbering": n.ListNumbering = str; break;
            default: throw new UnsupportedCase("property " + prop);
        }
    }

    private int AnnotIndex(PdfObjectReference o)
    {
        if (o.PageIndex < 0 || o.PageIndex >= _doc.Pages.Count || o.Target?.Reference is null)
        {
            return -1;
        }

        var list = _doc.Pages[o.PageIndex].Annotations;
        for (int i = 0; i < list.Count; i++)
        {
            if (list[i].Dictionary.Reference?.Number == o.Target.Reference.Number)
            {
                return i;
            }
        }

        return -1;
    }

    private static PdfObject PdfValue(JsonElement v) => v.ValueKind switch
    {
        JsonValueKind.String => new PdfName(v.GetString()!),
        JsonValueKind.True => new PdfBoolean(true),
        JsonValueKind.False => new PdfBoolean(false),
        JsonValueKind.Number when v.TryGetInt64(out long l) => new PdfInteger(l),
        JsonValueKind.Number => new PdfReal(v.GetDouble()),
        JsonValueKind.Object when v.Has("text") => PdfString.FromText(v.GetProperty("text").GetString()!),
        _ => throw new UnsupportedCase("attribute value"),
    };

    private void FindMissing(Utf8JsonWriter w)
    {
        w.WriteStartArray("missing");
        foreach (PdfMarkedContentReference r in Tree().FindMissingContent(CancellationToken.None))
        {
            w.WriteStartObject();
            w.WriteNumber("mcid", r.Mcid);
            w.WriteNumber("page_index", r.PageIndex);
            w.WriteNumber("stream", r.Stream?.Reference?.Number ?? -1);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    private void WriteTree(Utf8JsonWriter w, bool text)
    {
        w.WritePropertyName("tree");
        PdfStructureTree? t = _tree;
        if (t is null)
        {
            w.WriteNullValue();
            return;
        }

        w.WriteStartObject();
        w.WriteNumber("element_count", t.ElementCount);
        w.WriteBoolean("is_stale", t.IsStale);
        w.WriteStartObject("role_map");
        foreach (var kv in t.RoleMap.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            w.WriteString(kv.Key, kv.Value);
        }

        w.WriteEndObject();
        w.WriteStartArray("diagnostics");
        foreach (PdfDiagnostic d in t.Diagnostics)
        {
            w.WriteStartObject();
            w.WriteString("severity", d.Severity.ToString());
            w.WriteNumber("object", d.ObjectNumber);
            w.WriteString("message", d.Message);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        w.WriteStartArray("elements");
        foreach (PdfStructureNode n in t.Elements())
        {
            w.WriteStringValue(n.Type);
        }

        w.WriteEndArray();
        WriteItems(w, "children", t.Children, text);
        w.WriteEndObject();
    }

    private void WriteItems(Utf8JsonWriter w, string name, IReadOnlyList<PdfStructureItem> items, bool text)
    {
        w.WriteStartArray(name);
        foreach (PdfStructureItem item in items)
        {
            w.WriteStartObject();
            w.WriteNumber("index", item.Index);
            w.WriteNumber("page_index", item.PageIndex);
            w.WriteBoolean("is_removed", item.IsRemoved);
            w.WriteBoolean("has_parent", item.Parent is not null);
            switch (item)
            {
                case PdfStructureNode n:
                    w.WriteString("kind", "element");
                    w.WriteString("type", n.Type);
                    w.WriteString("standard_type", n.StandardType);
                    w.WriteNumber("object", n.Dictionary.Reference?.Number ?? -1);
                    w.WriteString("id", n.Id);
                    w.WriteString("title", n.Title);
                    w.WriteString("lang", n.Language);
                    w.WriteString("alt", n.Alt);
                    w.WriteString("actual_text", n.ActualText);
                    w.WriteString("expansion", n.Expansion);
                    w.WriteString("scope", n.Scope?.ToString());
                    if (n.ColSpan is { } cs) { w.WriteNumber("col_span", cs); }
                    if (n.RowSpan is { } rs) { w.WriteNumber("row_span", rs); }
                    w.WriteString("list_numbering", n.ListNumbering);
                    WriteStrings(w, "headers", n.Headers);
                    w.WriteStartArray("attributes");
                    foreach (PdfDictionary a in n.Attributes)
                    {
                        Canonical.Value(w, a);
                    }

                    w.WriteEndArray();
                    if (text)
                    {
                        w.WriteString("text", n.GetText(CancellationToken.None));
                    }

                    WriteItems(w, "children", n.Children, text);
                    break;
                case PdfMarkedContentReference m:
                    w.WriteString("kind", "mcr");
                    w.WriteNumber("mcid", m.Mcid);
                    w.WriteNumber("stream", m.Stream?.Reference?.Number ?? -1);
                    w.WriteBoolean("form", m.Stream?.Dictionary.GetName("Subtype") == "Form");
                    break;
                case PdfObjectReference o:
                    w.WriteString("kind", "objr");
                    w.WriteNumber("target", o.Target?.Reference?.Number ?? -1);
                    w.WriteBoolean("is_annotation", o.IsAnnotation);
                    w.WriteNumber("annot_index", AnnotIndex(o));
                    break;
                default:
                    w.WriteString("kind", item.GetType().Name);
                    break;
            }

            w.WriteEndObject();
        }

        w.WriteEndArray();
    }
}
