using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>Shared by the `form_edit` and `annot_edit` operations: opening with editing allowed, the step loop's
/// error answers, colours, rectangles and the save.</summary>
internal static class FormsAnnotateSupport
{
    public static PdfDocument OpenEditable(Request req)
    {
        JsonElement args = req.Args;
        bool editing = true;
        string? password = null;
        if (args.TryGetProperty("open", out JsonElement open))
        {
            if (open.TryGetProperty("allow_editing", out JsonElement ae))
            {
                editing = ae.GetBoolean();
            }

            if (open.TryGetProperty("password", out JsonElement pw))
            {
                password = pw.GetString();
            }
        }

        return PdfDocument.Open(req.Input, new PdfOpenOptions { AllowEditing = editing, Password = password });
    }

    public static string Str(this JsonElement e, string name, string fallback = "") =>
        e.ValueKind == JsonValueKind.Object && e.TryGetProperty(name, out JsonElement v) && v.ValueKind == JsonValueKind.String ? v.GetString() ?? fallback : fallback;

    public static bool Flag(this JsonElement e, string name, bool fallback = false) =>
        e.ValueKind == JsonValueKind.Object && e.TryGetProperty(name, out JsonElement v) && v.ValueKind is JsonValueKind.True or JsonValueKind.False ? v.GetBoolean() : fallback;

    public static bool Has(this JsonElement e, string name) =>
        e.ValueKind == JsonValueKind.Object && e.TryGetProperty(name, out JsonElement v) && v.ValueKind != JsonValueKind.Null;

    public static double[] Numbers(JsonElement e) => e.EnumerateArray().Select(x => x.GetDouble()).ToArray();

    public static PdfRectangle Rect(JsonElement e)
    {
        double[] n = Numbers(e);
        return new PdfRectangle(n[0], n[1], n[2], n[3]);
    }

    /// <summary>The error answer of a step: the exception's type and, for the library's typed errors, their details.</summary>
    public static void WriteError(Utf8JsonWriter w, Exception e)
    {
        w.WriteStartObject("error");
        w.WriteString("type", e.GetType().Name);
        switch (e)
        {
            case PdfFormValueException f:
                w.WriteString("reason", f.Reason.ToString());
                w.WriteString("field", f.FieldName);
                break;
            case PdfRedactionException r:
                w.WriteNumber("page", r.PageIndex);
                break;
        }

        w.WriteString("message", e.Message);
        w.WriteEndObject();
    }

    public static PdfSaveOptions SaveOptions(JsonElement save)
    {
        if (save.ValueKind == JsonValueKind.Object && save.TryGetProperty("document_id", out JsonElement id) && id.ValueKind == JsonValueKind.String)
        {
            return new PdfSaveOptions { DocumentId = Convert.FromHexString(id.GetString()!) };
        }

        return new PdfSaveOptions();
    }

    /// <summary>Saves as the request's `save` object asks (`mode` full or incremental) and writes the bytes as `output`.</summary>
    public static void Save(PdfDocument doc, JsonElement args, Utf8JsonWriter w)
    {
        JsonElement save = args.TryGetProperty("save", out JsonElement s) ? s : default;
        string mode = save.ValueKind == JsonValueKind.Object ? save.Str("mode", "full") : "full";
        if (mode == "none")
        {
            return;
        }

        using var ms = new MemoryStream();
        try
        {
            if (mode == "incremental")
            {
                doc.SaveIncremental(ms, SaveOptions(save));
            }
            else
            {
                doc.Save(ms, SaveOptions(save));
            }
        }
        catch (Exception e)
        {
            w.WritePropertyName("save_error");
            w.WriteStartObject();
            WriteError(w, e);
            w.WriteEndObject();
            return;
        }

        w.WriteString("output", Convert.ToBase64String(ms.ToArray()));
    }
}
