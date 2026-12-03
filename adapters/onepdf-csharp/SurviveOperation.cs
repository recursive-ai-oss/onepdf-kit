using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Text.Json;
using System.Threading;
using OnePdf;
using OnePdf.Text;

namespace OnePdfKit.Adapter;

/// <summary>`survive`: open a hostile file and run the whole read path the public API offers (document-level
/// model views, then for every page up to <c>args.max_pages</c>: text extraction, interpretation into a display
/// list, annotations and links; then form values and the signature report) and answer with counts only
/// (docs/suite-safety.md). A failure in the library's own error types is tallied by category and the walk goes on,
/// so one bad page does not hide the next; any other exception is a defect and ends the request as a crash.
/// The kit supplies the fresh process, the clock and the memory bound.</summary>
internal sealed class SurviveOperation : IOperation
{
    private const int NodeCap = 100_000;

    public string Name => "survive";

    public IEnumerable<string> Capabilities => Array.Empty<string>();

    private readonly SortedDictionary<string, int> _errors = new(StringComparer.Ordinal);

    public void Run(Request req, Utf8JsonWriter w)
    {
        JsonElement args = req.Args;
        int maxPages = args.TryGetProperty("max_pages", out JsonElement mp) ? mp.GetInt32() : 100;
        string? password = args.TryGetProperty("password", out JsonElement pw) ? pw.GetString() : null;
        using PdfDocument doc = PdfDocument.Open(req.Input, new PdfOpenOptions { Password = password });

        long textChars = 0, items = 0, nodes = 0, annots = 0, fields = 0, signatures = 0;
        int pagesRun = 0;
        double maxPageMs = 0;
        int pageCount = 0;

        Guard(() => pageCount = doc.PageCount);
        Guard(() => { _ = doc.Info.Title; _ = doc.Info.Author; _ = doc.Version; _ = doc.Permissions; });
        Guard(() => { _ = doc.Xmp?.RawBytes.Length; });
        Guard(() => nodes += CountOutline(doc));
        Guard(() => { PdfPageLabels? l = doc.PageLabels; if (l is not null) { _ = l.Ranges.Count; _ = l.GetLabel(0); } });
        Guard(() =>
        {
            foreach (string n in doc.NamedDestinationNames)
            {
                _ = doc.GetNamedDestination(n);
                if (++nodes > NodeCap)
                {
                    break;
                }
            }
        });
        Guard(() => { nodes += doc.EmbeddedFiles.Count; nodes += doc.GetAllEmbeddedFiles(CancellationToken.None).Count; });
        Guard(() => { nodes += doc.JavaScript.Count; });
        Guard(() => { nodes += doc.OptionalContentGroups.Count; });
        Guard(() => { _ = doc.ViewerPreferences; });
        Guard(() =>
        {
            PdfStructureTree? t = doc.StructureTree;
            if (t is not null)
            {
                _ = t.RoleMap.Count;
                foreach (PdfStructureNode _ in t.Elements())
                {
                    if (++nodes > NodeCap)
                    {
                        break;
                    }
                }
            }
        });

        int limit = Math.Min(pageCount, maxPages);
        for (int i = 0; i < limit; i++)
        {
            var sw = Stopwatch.StartNew();
            Guard(() =>
            {
                PdfPage page = doc.Pages[i];
                _ = page.MediaBox; _ = page.CropBox; _ = page.Rotate; _ = page.Label;
                annots += page.Annotations.Count + page.Links.Count;
                foreach (PdfAnnotation a in page.Annotations)
                {
                    _ = a.Subtype; _ = a.Contents; _ = a.Rect; _ = a.HasAppearance;
                }
            });
            Guard(() => textChars += doc.Pages[i].ExtractText(new PdfTextOptions(), CancellationToken.None).Text.Length);
            Guard(() =>
            {
                var list = new PdfDisplayList();
                doc.Pages[i].Interpret(list, new PdfInterpretOptions(), CancellationToken.None);
                items += list.ItemCount;
            });
            pagesRun++;
            maxPageMs = Math.Max(maxPageMs, sw.Elapsed.TotalMilliseconds);
        }

        Guard(() =>
        {
            PdfAcroForm? f = doc.Form;
            if (f is null)
            {
                return;
            }

            foreach (PdfFormField fl in f.AllFields)
            {
                _ = fl.FullName; _ = fl.Value; _ = fl.Values; _ = fl.DefaultValue;
                if (++fields > NodeCap)
                {
                    break;
                }
            }
        });
        Guard(() =>
        {
            signatures = doc.GetSignatures().Count;
            PdfSignatureReport r = doc.VerifySignatures(new PdfSignatureVerifyOptions(), CancellationToken.None);
            _ = r.Summary; _ = r.AllValid;
        });

        w.WriteNumber("pages", pageCount);
        w.WriteNumber("pages_run", pagesRun);
        w.WriteNumber("text_chars", textChars);
        w.WriteNumber("display_items", items);
        w.WriteNumber("annotations", annots);
        w.WriteNumber("form_fields", fields);
        w.WriteNumber("signatures", signatures);
        w.WriteNumber("nodes", nodes);
        w.WriteNumber("max_page_ms", Math.Round(maxPageMs, 1));
        w.WriteStartObject("errors");
        foreach (KeyValuePair<string, int> e in _errors)
        {
            w.WriteNumber(e.Key, e.Value);
        }

        w.WriteEndObject();
    }

    /// <summary>Counts the outline's items with an explicit stack, so a cyclic answer cannot run the adapter away.</summary>
    private static long CountOutline(PdfDocument doc)
    {
        long n = 0;
        var stack = new Stack<PdfOutlineItem>();
        foreach (PdfOutlineItem it in doc.Outline)
        {
            stack.Push(it);
        }

        while (stack.Count > 0 && n < NodeCap)
        {
            PdfOutlineItem it = stack.Pop();
            n++;
            _ = it.Title; _ = it.Destination; _ = it.Action;
            foreach (PdfOutlineItem c in it.Children)
            {
                stack.Push(c);
            }
        }

        return n;
    }

    /// <summary>Runs one step; the library's own errors are tallied by category, anything else propagates.</summary>
    private void Guard(Action step)
    {
        try
        {
            step();
        }
        catch (PdfPasswordException) { Tally("password"); }
        catch (PdfEncryptionException) { Tally("encryption"); }
        catch (PdfFormatException) { Tally("format"); }
        catch (PdfLimitException) { Tally("limit"); }
        catch (PdfException) { Tally("other"); }
    }

    private void Tally(string category) => _errors[category] = _errors.GetValueOrDefault(category) + 1;
}
