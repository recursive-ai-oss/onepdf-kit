using System;
using System.Collections.Generic;
using System.Text.Json;
using OnePdf.Layout;

namespace OnePdfKit.Adapter;

/// <summary>Element kinds made from the lower layer's element objects (the facade has no method for them):
/// <c>{"row_object": {"compact": true, "spacing": 4, "items": [{"text": "AB", "width": 30}]}}</c> is a
/// <see cref="Row"/> with its <see cref="Row.Compact"/> property set, placed with <see cref="Slot.Element"/>. An item is
/// a <see cref="Text"/> (size, line spacing, content) with a constant width, a relative weight (<c>{"relative": 1}</c>) or none.</summary>
internal static class LayoutLowLevel
{
    public static bool Fill(Slot slot, JsonElement node, Dictionary<string, byte[]> inputs)
    {
        if (!node.TryGetProperty("row_object", out JsonElement spec))
        {
            return false;
        }

        var row = new Row();
        if (spec.TryGetProperty("compact", out JsonElement c))
        {
            row.Compact = c.GetBoolean();
        }

        if (spec.TryGetProperty("spacing", out JsonElement sp))
        {
            row.Spacing = sp.GetDouble();
        }

        foreach (JsonElement it in spec.GetProperty("items").EnumerateArray())
        {
            var text = new Text { Content = it.GetProperty("text").GetString()!, Size = 10, LineSpacing = 1.0 };
            RowItem item;
            if (it.TryGetProperty("width", out JsonElement w) && w.ValueKind == JsonValueKind.Number)
            {
                item = RowItem.Constant(w.GetDouble(), text);
            }
            else if (it.TryGetProperty("width", out JsonElement r) && r.ValueKind == JsonValueKind.Object)
            {
                item = RowItem.Relative(r.GetProperty("relative").GetDouble(), text);
            }
            else
            {
                item = new RowItem(text);
            }

            row.Items.Add(item);
        }

        slot.Element(row);
        return true;
    }
}
