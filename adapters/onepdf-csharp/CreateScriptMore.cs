using System;
using System.Collections.Generic;
using System.Text.Json;
using OnePdf;

namespace OnePdfKit.Adapter;

internal sealed partial class CreateScript
{
    /// <summary>Steps that read state back from the library: a second document, an image captured through a device, the open page's properties.</summary>
    private bool MoreStep(string op, JsonElement s, Utf8JsonWriter w)
    {
        switch (op)
        {
            case "open_doc":
            {
                PdfDocument d = PdfDocument.Open(File(Str(s, "file")), new PdfOpenOptions { AllowEditing = Bool(s, "editing", false) });
                _owned.Add(d);
                _docs[Str(s, "as")] = d;
                break;
            }

            case "capture_image":
            {
                // Interprets a page into a device that keeps the images it is handed, as an application extracting pictures would.
                var cap = new ImageCapture();
                DocOf(s).Pages[Int(s, "page")].Interpret(cap, new PdfInterpretOptions(), System.Threading.CancellationToken.None);
                int index = Has(s, "index") ? Int(s, "index") : 0;
                w.WriteNumber("count", cap.Images.Count);
                if (index < cap.Images.Count)
                {
                    PdfImage im = cap.Images[index];
                    _vars[Str(s, "as")] = im;
                    w.WriteBoolean("inline", im.IsInline);
                    w.WriteString("name", im.Name);
                }

                break;
            }

            case "page_state":
            {
                PdfStreamPageBuilder p = _page ?? _lastPage ?? throw new InvalidOperationException("no page");
                w.WriteNumber("width", p.Width);
                w.WriteNumber("height", p.Height);
                w.WriteNumber("page_index", p.PageIndex);
                w.WriteBoolean("is_committed", p.IsCommitted);
                w.WriteNumber("reference", p.Reference.Number);
                break;
            }

            default:
                return false;
        }

        return true;
    }

    private sealed class ImageCapture : PdfDevice
    {
        public readonly List<PdfImage> Images = new();

        public override void DrawImage(in PdfImage image, in PdfGraphicsState state) => Images.Add(image);
    }
}
