using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>`form_edit`: open the document for editing, run a list of form steps (fill, check, reset, rename,
/// style, generate appearances, flatten), save, and answer with each step's outcome and the saved bytes. The kit
/// reads the saved bytes back (docs/suite-forms.md); nothing is judged here.</summary>
internal sealed class FormEditOperation : IOperation
{
    public string Name => "form_edit";

    public IEnumerable<string> Capabilities => Array.Empty<string>();

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        using PdfDocument doc = FormsAnnotateSupport.OpenEditable(req);
        w.WriteStartArray("steps");
        foreach (JsonElement step in args.GetProperty("steps").EnumerateArray())
        {
            w.WriteStartObject();
            try
            {
                Step(doc, step, w);
            }
            catch (UnsupportedCase)
            {
                throw;
            }
            catch (Exception e)
            {
                FormsAnnotateSupport.WriteError(w, e);
            }

            w.WriteEndObject();
        }

        w.WriteEndArray();
        FormsAnnotateSupport.Save(doc, args, w);
    }

    private static PdfFillOptions Fill(JsonElement step)
    {
        if (!step.TryGetProperty("options", out JsonElement o))
        {
            return new PdfFillOptions();
        }

        return new PdfFillOptions
        {
            GenerateAppearances = o.Flag("generate_appearances", true),
            OverrideReadOnly = o.Flag("override_read_only"),
            TruncateToMaxLength = o.Flag("truncate"),
        };
    }

    private static bool UseField(JsonElement step) => step.Str("via", "form") == "field";

    private static PdfFormField Find(PdfDocument doc, string name)
    {
        PdfAcroForm form = doc.Form ?? throw new InvalidOperationException("the document has no form");
        return form.FindField(name) ?? throw new KeyNotFoundException("no field " + name);
    }

    private static PdfFieldColor Color(JsonElement c)
    {
        if (c.ValueKind == JsonValueKind.String && c.GetString() == "transparent")
        {
            return PdfFieldColor.Transparent;
        }

        if (c.TryGetProperty("gray", out JsonElement g))
        {
            return PdfFieldColor.Gray(g.GetDouble());
        }

        if (c.TryGetProperty("rgb", out JsonElement rgb))
        {
            double[] n = FormsAnnotateSupport.Numbers(rgb);
            return PdfFieldColor.Rgb(n[0], n[1], n[2]);
        }

        if (c.TryGetProperty("cmyk", out JsonElement cmyk))
        {
            double[] n = FormsAnnotateSupport.Numbers(cmyk);
            return PdfFieldColor.Cmyk(n[0], n[1], n[2], n[3]);
        }

        throw new UnsupportedCase("colour " + c);
    }

    private static void Step(PdfDocument doc, JsonElement step, Utf8JsonWriter w)
    {
        string kind = step.GetProperty("do").GetString() ?? "";
        w.WriteString("do", kind);
        string field = step.Str("field");
        switch (kind)
        {
            case "set_value":
            {
                string? value = step.Has("value") ? step.GetProperty("value").GetString() : null;
                if (UseField(step) && TryField(doc, field, out PdfFormField? f))
                {
                    f!.SetValue(value, Fill(step));
                }
                else
                {
                    (doc.Form ?? throw new InvalidOperationException("no form")).SetValue(field, value, Fill(step));
                }

                break;
            }

            case "set_checked":
            {
                bool on = step.GetProperty("checked").GetBoolean();
                if (UseField(step) && TryField(doc, field, out PdfFormField? f))
                {
                    f!.SetChecked(on, Fill(step));
                }
                else
                {
                    (doc.Form ?? throw new InvalidOperationException("no form")).SetChecked(field, on, Fill(step));
                }

                break;
            }

            case "set_values":
            {
                string[] values = step.GetProperty("values").EnumerateArray().Select(x => x.GetString() ?? "").ToArray();
                if (UseField(step) && TryField(doc, field, out PdfFormField? f))
                {
                    f!.SetValues(values, Fill(step));
                }
                else
                {
                    (doc.Form ?? throw new InvalidOperationException("no form")).SetValues(field, values, Fill(step));
                }

                break;
            }

            case "reset":
            {
                if (field.Length == 0)
                {
                    int n = (doc.Form ?? throw new InvalidOperationException("no form")).ResetAll(Fill(step));
                    w.WriteNumber("count", n);
                }
                else
                {
                    Find(doc, field).Reset(Fill(step));
                }

                break;
            }

            case "rename":
            {
                string name = step.GetProperty("name").GetString() ?? "";
                if (UseField(step) && TryField(doc, field, out PdfFormField? f))
                {
                    f!.Rename(name);
                }
                else
                {
                    (doc.Form ?? throw new InvalidOperationException("no form")).RenameField(field, name);
                }

                break;
            }

            case "appearance":
            {
                var a = new PdfFieldAppearance
                {
                    Background = step.Has("background") ? Color(step.GetProperty("background")) : null,
                    BorderColor = step.Has("border_color") ? Color(step.GetProperty("border_color")) : null,
                    TextColor = step.Has("text_color") ? Color(step.GetProperty("text_color")) : null,
                    FontSize = step.Has("font_size") ? step.GetProperty("font_size").GetDouble() : null,
                };
                int n = UseField(step) && TryField(doc, field, out PdfFormField? f)
                    ? f!.SetAppearance(a)
                    : (doc.Form ?? throw new InvalidOperationException("no form")).SetFieldAppearance(field, a);
                w.WriteNumber("count", n);
                break;
            }

            case "generate_missing":
                w.WriteNumber("count", (doc.Form ?? throw new InvalidOperationException("no form")).GenerateMissingAppearances());
                break;
            case "flatten":
            {
                JsonElement o = step.TryGetProperty("options", out JsonElement oo) ? oo : default;
                var opts = new PdfFlattenOptions
                {
                    Visibility = o.Str("visibility", "view") switch
                    {
                        "print" => PdfAnnotationMode.Print,
                        "none" => PdfAnnotationMode.None,
                        _ => PdfAnnotationMode.View,
                    },
                    Fields = o.Flag("fields", true),
                    IncludeMarkup = o.Flag("include_markup"),
                    GenerateAppearances = o.Flag("generate_appearances", true),
                    FieldNames = o.Has("field_names") ? o.GetProperty("field_names").EnumerateArray().Select(x => x.GetString() ?? "").ToArray() : null,
                };
                PdfFlattenResult r = doc.Flatten(opts);
                w.WriteStartObject("result");
                w.WriteNumber("drawn", r.Drawn);
                w.WriteNumber("removed", r.Removed);
                w.WriteNumber("fields_removed", r.FieldsRemoved);
                w.WriteNumber("signed_kept", r.SignedKept);
                w.WriteBoolean("form_removed", r.FormRemoved);
                w.WriteEndObject();
                break;
            }

            case "properties":
            {
                // The library's own reading of a field, for the cases that judge what a field reports about itself.
                PdfFormField f = Find(doc, field);
                w.WriteString("kind", f.Kind.ToString());
                if (f.Value != null)
                {
                    w.WriteString("value", f.Value);
                }

                w.WriteStartArray("values");
                foreach (string v in f.Values)
                {
                    w.WriteStringValue(v);
                }

                w.WriteEndArray();
                if (f.MaxLength.HasValue)
                {
                    w.WriteNumber("max_length", f.MaxLength.Value);
                }

                w.WriteBoolean("read_only", f.IsReadOnly);
                w.WriteBoolean("signed", f.IsSigned);
                w.WriteBoolean("need_appearances", doc.Form!.NeedAppearances);
                break;
            }

            default:
                throw new UnsupportedCase("step " + kind);
        }
    }

    private static bool TryField(PdfDocument doc, string name, out PdfFormField? f)
    {
        f = doc.Form?.FindField(name);
        return f != null;
    }
}
