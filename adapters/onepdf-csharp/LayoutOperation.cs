using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using OnePdf.Layout;

namespace OnePdfKit.Adapter;

/// <summary>`layout`: lays out the document described in <c>args.document</c> (docs/suite-layout.md) and answers the
/// PDF bytes, twice (two separate compositions of the same description), and the layout diagnostics.</summary>
internal sealed class LayoutOperation : IOperation
{
    public string Name => "layout";

    public IEnumerable<string> Capabilities => Array.Empty<string>();

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement doc = req.Args.GetProperty("document");
        var inputs = new Dictionary<string, byte[]>(StringComparer.Ordinal);
        if (req.Root.TryGetProperty("inputs", out JsonElement ins))
        {
            foreach (JsonProperty p in ins.EnumerateObject())
            {
                inputs[p.Name] = Convert.FromBase64String(p.Value.GetString() ?? "");
            }
        }

        byte[] first, second;
        List<string> diagnostics;
        try
        {
            LayoutDocument a = Compose(doc, inputs);
            first = a.ToBytes(Options);
            diagnostics = a.Diagnostics.Select(d => d.Message).ToList();
            second = Compose(doc, inputs).ToBytes(Options);
        }
        catch (PdfLayoutException e)
        {
            throw new OperationError("other", "PdfLayoutException: " + e.Message);
        }
        catch (ArgumentException e)
        {
            throw new OperationError("other", "ArgumentException: " + e.Message);
        }
        catch (InvalidOperationException e)
        {
            throw new OperationError("other", "InvalidOperationException: " + e.Message);
        }

        w.WriteString("pdf", Convert.ToBase64String(first));
        w.WriteString("pdf_again", Convert.ToBase64String(second));
        w.WriteStartArray("diagnostics");
        foreach (string d in diagnostics)
        {
            w.WriteStringValue(d);
        }

        w.WriteEndArray();
    }

    // Output is byte-identical for identical input once the document ID is fixed (docs/writing.md).
    internal static readonly OnePdf.PdfDocumentWriterOptions Options = new() { DocumentId = new byte[16] { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 } };

    internal static LayoutDocument Compose(JsonElement doc, Dictionary<string, byte[]> inputs)
    {
        LayoutDocument ld = LayoutDocument.Compose(d => LayoutBuild.Document(d, doc, inputs));
        if (doc.TryGetProperty("options", out JsonElement opts))
        {
            // Settings the fluent composer has no method for, on LayoutDocument.Options.
            foreach (JsonProperty p in opts.EnumerateObject())
            {
                LayoutCall.ApplyOne(ld.Options, p.Name, p.Value);
            }
        }

        return ld;
    }
}

/// <summary>The element tree of docs/suite-layout.md as calls on the public builders. Element kinds are added in
/// <see cref="Kinds"/>; a kind this adapter does not know is declined, not guessed.</summary>
internal static class LayoutBuild
{
    private static readonly string[] PageSlots =
    {
        "header", "footer", "first_page_header", "first_page_footer", "even_page_header", "even_page_footer",
        "background", "foreground", "content",
    };

    public delegate bool KindFill(Slot slot, JsonElement node, Dictionary<string, byte[]> inputs);

    /// <summary>Extra element kinds registered by other layout files (one file per kind family).</summary>
    public static readonly List<KindFill> Kinds = new() { LayoutLowLevel.Fill };

    public static void Fonts(TextFontRegistry reg, JsonElement spec, Dictionary<string, byte[]> inputs)
    {
        if (spec.TryGetProperty("add", out JsonElement add))
        {
            foreach (JsonElement f in add.EnumerateArray())
            {
                byte[] data = inputs[f.GetProperty("input").GetString()!];
                bool? italic = f.TryGetProperty("italic", out JsonElement it) ? it.GetBoolean() : null;
                int? weight = f.TryGetProperty("weight", out JsonElement wt) ? wt.GetInt32() : null;
                int width = f.TryGetProperty("width", out JsonElement wd) ? wd.GetInt32() : 5;
                int face = f.TryGetProperty("face_index", out JsonElement fi) ? fi.GetInt32() : 0;
                reg.Add(data, f.GetProperty("family").GetString()!, weight, italic, width, face);
            }
        }

        if (spec.TryGetProperty("aliases", out JsonElement al))
        {
            foreach (JsonProperty p in al.EnumerateObject())
            {
                reg.AddAlias(p.Name, p.Value.GetString()!);
            }
        }

        if (spec.TryGetProperty("use_system_fonts", out JsonElement usf))
        {
            // {"Family name": "input"}: a provider that answers a lookup of that family with the font program of that input.
            var table = new Dictionary<string, byte[]>(StringComparer.Ordinal);
            foreach (JsonProperty p in usf.EnumerateObject())
            {
                table[p.Name] = inputs[p.Value.GetString()!];
            }

            reg.UseSystemFonts(new TableFontProvider(table));
        }

        if (spec.TryGetProperty("default_family", out JsonElement df))
        {
            reg.DefaultFamily = df.GetString()!;
        }

        if (spec.TryGetProperty("fallback_families", out JsonElement ff))
        {
            foreach (JsonElement f in ff.EnumerateArray())
            {
                reg.FallbackFamilies.Add(f.GetString()!);
            }
        }
    }

    public static void Document(DocumentComposer d, JsonElement doc, Dictionary<string, byte[]> inputs)
    {
        if (doc.TryGetProperty("fonts", out JsonElement fonts))
        {
            Fonts(d.Fonts, fonts, inputs);
        }

        foreach (JsonProperty p in doc.EnumerateObject())
        {
            switch (p.Name)
            {
                case "fonts":
                case "options":
                    break;
                case "direction":
                    if (p.Value.GetString() == "rtl")
                    {
                        d.RightToLeft();
                    }
                    else
                    {
                        d.Direction((LayoutDirection)LayoutConvert.To(p.Value, typeof(LayoutDirection))!);
                    }

                    break;
                case "default_text_style":
                    d.DefaultTextStyle(s => LayoutCall.Apply(s, p.Value));
                    break;
                case "tagged":
                    // A false value must reach the call: ApplyOne would read it as "do not call".
                    d.Tagged(p.Value.GetBoolean());
                    break;
                case "pages":
                    foreach (JsonElement page in p.Value.EnumerateArray())
                    {
                        d.Page(pc => Page(pc, page, inputs));
                    }

                    break;
                default:
                    LayoutCall.ApplyOne(d, p.Name, p.Value);
                    break;
            }
        }
    }

    private static void Page(PageComposer pc, JsonElement page, Dictionary<string, byte[]> inputs)
    {
        foreach (JsonProperty p in page.EnumerateObject())
        {
            if (Array.IndexOf(PageSlots, p.Name) >= 0)
            {
                Slot s = (Slot)LayoutCall.Invoke(pc, p.Name, Array.Empty<JsonElement>())!;
                Node(s, p.Value, inputs);
            }
            else if (p.Name == "default_text_style")
            {
                pc.DefaultTextStyle(s => LayoutCall.Apply(s, p.Value));
            }
            else if (p.Name == "size" && p.Value.ValueKind == JsonValueKind.Array)
            {
                pc.Size((double)LayoutConvert.To(p.Value[0], typeof(double))!, (double)LayoutConvert.To(p.Value[1], typeof(double))!);
            }
            else if (p.Name == "direction")
            {
                if (p.Value.GetString() == "rtl")
                {
                    pc.RightToLeft();
                }
                else
                {
                    pc.Direction((LayoutDirection)LayoutConvert.To(p.Value, typeof(LayoutDirection))!);
                }
            }
            else
            {
                LayoutCall.ApplyOne(pc, p.Name, p.Value);
            }
        }
    }

    /// <summary>A node: <c>decorate</c> (calls on the slot, outside in), then the one element kind it holds.</summary>
    public static void Node(Slot slot, JsonElement node, Dictionary<string, byte[]> inputs)
    {
        if (node.TryGetProperty("decorate", out JsonElement dec))
        {
            foreach (JsonElement c in dec.EnumerateArray())
            {
                slot = (Slot)LayoutCall.InvokeEntry(slot, c)!;
            }
        }

        foreach (JsonProperty p in node.EnumerateObject())
        {
            switch (p.Name)
            {
                case "decorate":
                case "width_item":
                case "primary":
                case "marker":
                case "cell":
                    break;
                case "text":
                    Text(slot, p.Value, inputs);
                    return;
                case "column":
                    slot.Column(c =>
                    {
                        LayoutCall.ApplyMembers(c, p.Value, "items");
                        foreach (JsonElement it in p.Value.GetProperty("items").EnumerateArray())
                        {
                            Node(c.Item(), it, inputs);
                        }
                    });
                    return;
                case "row":
                    slot.Row(r =>
                    {
                        foreach (JsonProperty q in p.Value.EnumerateObject())
                        {
                            if (q.Name == "items")
                            {
                                continue;
                            }

                            if (q.Name == "align")
                            {
                                LayoutCall.Invoke(r, "align_" + q.Value.GetString(), Array.Empty<JsonElement>());
                            }
                            else
                            {
                                LayoutCall.ApplyOne(r, q.Name, q.Value);
                            }
                        }

                        foreach (JsonElement it in p.Value.GetProperty("items").EnumerateArray())
                        {
                            Slot s;
                            JsonElement wd = it.TryGetProperty("width_item", out JsonElement x) ? x : default;
                            if (wd.ValueKind == JsonValueKind.Object && wd.TryGetProperty("constant", out JsonElement c))
                            {
                                s = r.ConstantItem(c.GetDouble());
                            }
                            else if (wd.ValueKind == JsonValueKind.Object && wd.TryGetProperty("relative", out JsonElement rel))
                            {
                                s = r.RelativeItem(rel.GetDouble());
                            }
                            else
                            {
                                s = r.AutoItem();
                            }

                            Node(s, it, inputs);
                        }
                    });
                    return;
                case "layers":
                    slot.Layers(l =>
                    {
                        foreach (JsonElement it in p.Value.GetProperty("items").EnumerateArray())
                        {
                            bool primary = it.TryGetProperty("primary", out JsonElement pr) && pr.GetBoolean();
                            Node(primary ? l.PrimaryLayer() : l.Layer(), it, inputs);
                        }
                    });
                    return;
                case "list":
                    slot.List(l =>
                    {
                        LayoutCall.ApplyMembers(l, p.Value, "items");
                        foreach (JsonElement it in p.Value.GetProperty("items").EnumerateArray())
                        {
                            Slot s = it.TryGetProperty("marker", out JsonElement m) ? l.Item(m.GetString()!) : l.Item();
                            Node(s, it, inputs);
                        }
                    });
                    return;
                case "multi_column":
                    slot.MultiColumn(m =>
                    {
                        LayoutCall.ApplyMembers(m, p.Value, "items");
                        foreach (JsonElement it in p.Value.GetProperty("items").EnumerateArray())
                        {
                            if (it.TryGetProperty("column_break", out _))
                            {
                                m.ColumnBreak();
                            }
                            else
                            {
                                Node(m.Item(), it, inputs);
                            }
                        }
                    });
                    return;
                case "table":
                    LayoutTable.Fill(slot, p.Value, inputs);
                    return;
                case "spacer":
                    slot.Spacer(p.Value.GetProperty("height").GetDouble(), p.Value.TryGetProperty("width", out JsonElement sw) ? sw.GetDouble() : null);
                    return;
                case "page_break":
                    slot.PageBreak();
                    return;
                case "canvas":
                    slot.Canvas(p.Value.GetProperty("height").GetDouble(), s =>
                    {
                        foreach (JsonElement op in p.Value.GetProperty("ops").EnumerateArray())
                        {
                            LayoutCall.InvokeEntry(s.Builder, op);
                        }
                    }, p.Value.TryGetProperty("width", out JsonElement cw) ? cw.GetDouble() : null);
                    return;
                default:
                    foreach (KindFill k in Kinds)
                    {
                        if (k(slot, node, inputs))
                        {
                            return;
                        }
                    }

                    throw new UnsupportedCase("element kind " + p.Name);
            }
        }

        throw new UnsupportedCase("a node with no element");
    }

    /// <summary><c>{"content": "...", "spans": [...], "format": [[name, args...], ...]}</c>.</summary>
    private static void Text(Slot slot, JsonElement spec, Dictionary<string, byte[]> inputs)
    {
        if (spec.TryGetProperty("spans", out JsonElement spans))
        {
            slot.Text(t =>
            {
                if (spec.TryGetProperty("format", out JsonElement f))
                {
                    LayoutCall.Apply(t, f);
                }

                foreach (JsonElement sp in spans.EnumerateArray())
                {
                    if (sp.TryGetProperty("inline", out JsonElement inl))
                    {
                        // An element tree in the line: <c>{"inline": node, "format": [...]}</c>.
                        InlineDescriptor id = t.Inline(s => Node(s, inl, inputs));
                        if (sp.TryGetProperty("format", out JsonElement f2))
                        {
                            LayoutCall.Apply(id, f2);
                        }

                        continue;
                    }

                    if (sp.TryGetProperty("inline_canvas", out JsonElement ic))
                    {
                        InlineDescriptor id = t.InlineCanvas(ic.GetProperty("width").GetDouble(), ic.GetProperty("height").GetDouble(), surf =>
                        {
                            foreach (JsonElement op in ic.GetProperty("ops").EnumerateArray())
                            {
                                LayoutCall.InvokeEntry(surf.Builder, op);
                            }
                        });
                        if (sp.TryGetProperty("format", out JsonElement f2))
                        {
                            LayoutCall.Apply(id, f2);
                        }

                        continue;
                    }

                    if (sp.TryGetProperty("inline_image", out JsonElement ii))
                    {
                        InlineDescriptor id = t.InlineImage(inputs[ii.GetProperty("input").GetString()!], ii.GetProperty("width").GetDouble(), ii.GetProperty("height").GetDouble());
                        if (sp.TryGetProperty("format", out JsonElement f2))
                        {
                            LayoutCall.Apply(id, f2);
                        }

                        continue;
                    }

                    TextSpanDescriptor d = sp.TryGetProperty("line", out JsonElement ln) ? t.Line(ln.GetString()!) : t.Span(sp.GetProperty("span").GetString()!);
                    if (sp.TryGetProperty("format", out JsonElement sf))
                    {
                        LayoutCall.Apply(d, sf);
                    }
                }
            });
        }
        else
        {
            TextDescriptor d = slot.Text(spec.GetProperty("content").GetString()!);
            if (spec.TryGetProperty("format", out JsonElement f))
            {
                LayoutCall.Apply(d, f);
            }
        }
    }
}

/// <summary>Tables: <c>columns</c>, <c>header</c>, <c>rows</c>, <c>footer</c> and the table's own settings.</summary>
internal static class LayoutTable
{
    public static void Fill(Slot slot, JsonElement spec, Dictionary<string, byte[]> inputs)
    {
        slot.Table(t =>
        {
            foreach (JsonProperty p in spec.EnumerateObject())
            {
                switch (p.Name)
                {
                    case "columns":
                        t.Columns(c =>
                        {
                            foreach (JsonElement col in p.Value.EnumerateArray())
                            {
                                if (col.ValueKind == JsonValueKind.Object && col.TryGetProperty("constant", out JsonElement k))
                                {
                                    c.Constant(k.GetDouble());
                                }
                                else if (col.ValueKind == JsonValueKind.Object && col.TryGetProperty("relative", out JsonElement r))
                                {
                                    c.Relative(r.GetDouble());
                                }
                                else
                                {
                                    c.Auto();
                                }
                            }
                        });
                        break;
                    case "header":
                        foreach (JsonElement row in p.Value.EnumerateArray())
                        {
                            t.HeaderRow(r => Row(r, row, inputs));
                        }

                        break;
                    case "rows":
                        foreach (JsonElement row in p.Value.EnumerateArray())
                        {
                            t.Row(r => Row(r, row, inputs));
                        }

                        break;
                    case "footer":
                        foreach (JsonElement row in p.Value.EnumerateArray())
                        {
                            t.FooterRow(r => Row(r, row, inputs));
                        }

                        break;
                    default:
                        LayoutCall.ApplyOne(t, p.Name, p.Value);
                        break;
                }
            }
        });
    }

    private static void Row(TableRowDescriptor r, JsonElement row, Dictionary<string, byte[]> inputs)
    {
        foreach (JsonProperty p in row.EnumerateObject())
        {
            if (p.Name == "cells")
            {
                continue;
            }

            LayoutCall.ApplyOne(r, p.Name, p.Value);
        }

        foreach (JsonElement cell in row.GetProperty("cells").EnumerateArray())
        {
            TableCellSlot c = r.Cell();
            if (cell.TryGetProperty("cell", out JsonElement ops))
            {
                LayoutCall.Apply(c, ops);
            }

            LayoutBuild.Node(c, cell, inputs);
        }
    }
}
