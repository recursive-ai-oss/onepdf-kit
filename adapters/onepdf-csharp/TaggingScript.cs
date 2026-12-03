using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using OnePdf;
using OnePdf.Fonts;
using OnePdf.Text;

namespace OnePdfKit.Adapter;

/// <summary>
/// The script engine behind `ua_work`, `tag_work` and `struct_work` (docs/suite-pdfua.md, suite-tagging.md,
/// suite-structure.md). The kit sends a list of steps as data: extraction, tagging plans, the happy path, reading and
/// editing the structure tree, removing tags, PDF/UA checks and a save. The engine performs the calls and reports what
/// the library did, including the calls it refused; the kit reads the saved bytes back and judges everything.
/// </summary>
internal sealed partial class TaggingScript
{
    private readonly Request _req;
    private readonly JsonElement _args;
    private PdfDocument _doc = null!;
    private readonly Dictionary<string, PdfDocument> _others = new(StringComparer.Ordinal);
    private readonly Dictionary<string, IReadOnlyList<PdfPageText>> _text = new(StringComparer.Ordinal);
    private PdfTaggingPlan? _plan;
    private readonly Dictionary<string, PdfTagElement> _elements = new(StringComparer.Ordinal);
    private PdfStructureTree? _tree;

    public TaggingScript(Request req)
    {
        _req = req;
        _args = req.Args;
    }

    public void Run(Utf8JsonWriter w)
    {
        if (_args.Flag("register_fonts_package"))
        {
            FontsPackage.Register();
        }

        bool editing = true;
        string? password = null;
        if (_args.TryGetProperty("open", out JsonElement open))
        {
            editing = open.Flag("editing", true);
            password = open.Has("password") ? open.GetProperty("password").GetString() : null;
        }

        using PdfDocument main = PdfDocument.Open(_req.Input, InspectOpen.Build(_args) with { AllowEditing = editing, Password = password });
        _doc = main;
        var owned = new List<PdfDocument>();
        try
        {
            if (_req.Root.TryGetProperty("inputs", out JsonElement inputs) && inputs.ValueKind == JsonValueKind.Object)
            {
                foreach (JsonProperty p in inputs.EnumerateObject())
                {
                    PdfDocument d = PdfDocument.Open(Convert.FromBase64String(p.Value.GetString() ?? ""), new PdfOpenOptions { AllowEditing = true });
                    owned.Add(d);
                    _others[p.Name] = d;
                }
            }

            w.WriteStartArray("steps");
            foreach (JsonElement step in _args.GetProperty("steps").EnumerateArray())
            {
                w.WriteStartObject();
                try
                {
                    string kind = step.GetProperty("do").GetString() ?? "";
                    w.WriteString("do", kind);
                    Step(kind, step, w);
                }
                catch (UnsupportedCase)
                {
                    throw;
                }
                catch (Exception e) when (e is not OutOfMemoryException)
                {
                    WriteError(w, e);
                }

                w.WriteEndObject();
            }

            w.WriteEndArray();
            Save(w);
        }
        finally
        {
            foreach (PdfDocument d in owned)
            {
                d.Dispose();
            }
        }
    }

    // -- errors ---------------------------------------------------------------------------------------------

    private static void WriteError(Utf8JsonWriter w, Exception e)
    {
        w.WritePropertyName("error");
        w.WriteStartObject();
        w.WriteString("type", e.GetType().Name);
        switch (e)
        {
            case PdfTaggingException t:
                w.WriteString("reason", t.Reason.ToString());
                w.WriteNumber("page", t.PageIndex);
                break;
            case PdfUAException ua:
                WriteViolations(w, "violations", ua.Violations);
                break;
            case PdfAException pa:
                w.WriteStartArray("violations_a");
                foreach (var v in pa.Violations)
                {
                    w.WriteStringValue(v.ToString());
                }

                w.WriteEndArray();
                break;
        }

        w.WriteString("message", e.Message.Length > 400 ? e.Message[..400] : e.Message);
        w.WriteEndObject();
    }

    private static void WriteViolations(Utf8JsonWriter w, string name, IReadOnlyList<PdfUAViolation> list)
    {
        w.WriteStartArray(name);
        foreach (PdfUAViolation v in list)
        {
            w.WriteStartObject();
            w.WriteNumber("part", v.Part);
            w.WriteString("checkpoint", v.Checkpoint);
            w.WriteString("clause", v.Clause);
            w.WriteString("message", v.Message);
            w.WriteNumber("object_number", v.ObjectNumber);
            w.WriteNumber("page_index", v.PageIndex);
            w.WriteEndObject();
        }

        w.WriteEndArray();
    }

    // -- the save -------------------------------------------------------------------------------------------

    private void Save(Utf8JsonWriter w)
    {
        JsonElement save = _args.TryGetProperty("save", out JsonElement s) ? s : default;
        string mode = save.ValueKind == JsonValueKind.Object ? save.Str("mode", "full") : "full";
        if (mode == "none")
        {
            return;
        }

        using var ms = new MemoryStream();
        try
        {
            PdfSaveOptions options = SaveOptions(save.ValueKind == JsonValueKind.Object && save.Has("options") ? save.GetProperty("options") : default);
            if (mode == "incremental")
            {
                _doc.SaveIncremental(ms, options);
            }
            else
            {
                _doc.Save(ms, options);
            }
        }
        catch (Exception e) when (e is not OutOfMemoryException and not UnsupportedCase)
        {
            w.WritePropertyName("save_error");
            w.WriteStartObject();
            WriteError(w, e);
            w.WriteEndObject();
            return;
        }

        w.WriteString("output", Convert.ToBase64String(ms.ToArray()));
    }

    private static PdfUAOptions UaOptions(JsonElement o) => new()
    {
        Part = o.Has("part") && o.GetProperty("part").GetInt32() == 2 ? PdfUAPart.Part2 : PdfUAPart.Part1,
        Language = o.Has("language") ? o.GetProperty("language").GetString() : null,
        EmbedLibraryFonts = o.Flag("embed_library_fonts", true),
        EmbedSubstituteFonts = o.Flag("embed_substitute_fonts", false),
        RemoveInvisibleNotdefText = o.Flag("remove_invisible_notdef", false),
    };

    private static PdfSaveOptions SaveOptions(JsonElement o)
    {
        if (o.ValueKind != JsonValueKind.Object)
        {
            return new PdfSaveOptions();
        }

        PdfAOptions? a = null;
        if (o.Has("pdfa"))
        {
            JsonElement p = o.GetProperty("pdfa");
            a = new PdfAOptions
            {
                Part = p.Has("part") && p.GetProperty("part").GetInt32() == 3 ? PdfAPart.Part3 : PdfAPart.Part2,
                Conformance = p.Str("conformance", "A") switch { "B" => PdfAConformance.B, "U" => PdfAConformance.U, _ => PdfAConformance.A },
                Language = p.Has("language") ? p.GetProperty("language").GetString() : null,
                EmbedLibraryFonts = p.Flag("embed_library_fonts", true),
                EmbedSubstituteFonts = p.Flag("embed_substitute_fonts", false),
            };
        }

        PdfEncryptionOptions? ne = null;
        if (o.Has("new_encryption"))
        {
            JsonElement n = o.GetProperty("new_encryption");
            PdfPermissions perms = PdfPermissions.None;
            foreach (JsonElement x in n.GetProperty("permissions").EnumerateArray())
            {
                perms |= Enum.Parse<PdfPermissions>(x.GetString()!, true);
            }

            ne = new PdfEncryptionOptions
            {
                Cipher = n.Str("cipher", "aes256") switch { "rc4" => PdfCipher.Rc4, "aes128" => PdfCipher.Aes128, _ => PdfCipher.Aes256 },
                UserPassword = n.Str("user", ""),
                OwnerPassword = n.Str("owner", "owner"),
                Permissions = perms,
            };
        }

        return new PdfSaveOptions
        {
            Encryption = ne is null ? PdfEncryptionAction.Keep : PdfEncryptionAction.Set,
            NewEncryption = ne,
            PdfUA = o.Has("pdfua") ? UaOptions(o.GetProperty("pdfua")) : null,
            PdfA = a,
            DocumentId = o.Has("document_id") ? Convert.FromHexString(o.GetProperty("document_id").GetString()!) : null,
            CompressStreams = o.Flag("compress", true),
        };
    }

    // -- steps ----------------------------------------------------------------------------------------------

    private void Step(string kind, JsonElement s, Utf8JsonWriter w)
    {
        switch (kind)
        {
            // PDF/UA
            case "check_ua":
            {
                IReadOnlyList<PdfUAViolation> v = s.Has("part")
                    ? _doc.CheckPdfUA(s.GetProperty("part").GetInt32() == 2 ? PdfUAPart.Part2 : PdfUAPart.Part1)
                    : _doc.CheckPdfUA();
                WriteViolations(w, "violations", v);
                break;
            }

            case "prepare_ua":
                WriteViolations(w, "violations", _doc.PreparePdfUA(UaOptions(s.Has("options") ? s.GetProperty("options") : default)));
                break;
            case "xmp":
                WriteXmp(w);
                break;
            case "is_tagged":
                w.WriteBoolean("is_tagged", _doc.IsTagged);
                break;

            // tagging
            case "extract":
                Extract(s, w);
                break;
            case "plan_new":
                _plan = (s.Has("on") ? DocOf(s.GetProperty("on").GetString()!) : _doc).CreateTaggingPlan();
                _elements.Clear();
                if (s.Has("title"))
                {
                    _plan.Title = s.GetProperty("title").GetString();
                }

                if (s.Has("language"))
                {
                    _plan.Language = s.GetProperty("language").GetString();
                }

                break;
            case "plan_repeat":
            {
                PdfTagRole role = Enum.Parse<PdfTagRole>(s.GetProperty("role").GetString()!, true);
                bool nested = s.Flag("nested");
                PdfTagElement? last = null;
                for (int i = 0; i < s.GetProperty("count").GetInt32(); i++)
                {
                    last = nested && last is not null ? last.Add(role) : _plan!.Add(role);
                }

                break;
            }

            case "plan_add":
                PlanAdd(s, w);
                break;
            case "plan_content":
            {
                PdfTagElement e = _elements[s.GetProperty("to").GetString()!];
                foreach (JsonElement c in s.GetProperty("content").EnumerateArray())
                {
                    e.Add(Content(c));
                }

                break;
            }

            case "plan_artifact":
                _plan!.Artifact(Content(s.GetProperty("content")), Enum.Parse<PdfArtifactKind>(s.Str("kind", "Plain")));
                break;
            case "plan_artifact_headers_footers":
                _plan!.ArtifactHeadersAndFooters(Pages(s.Str("source", "main")));
                break;
            case "plan_from_roles":
                _plan = _doc.PlanTagging(Pages(s.Str("source", "main")), RoleFn(s, out var asked1), Options(s, out var customized1));
                WriteAsked(w, asked1, customized1);
                WriteStrings(w, "plan_warnings", _plan.Warnings);
                break;
            case "plan_info":
                w.WriteString("title", _plan!.Title);
                w.WriteString("language", _plan.Language);
                WriteStrings(w, "warnings", _plan.Warnings);
                break;
            case "apply":
            {
                using var cts = new CancellationTokenSource();
                if (s.Flag("cancel"))
                {
                    cts.Cancel();
                }

                Result(w, _doc.ApplyTagging(_plan!, cts.Token));
                break;
            }
            case "tag":
            {
                var roles = RoleFn(s, out var asked);
                var opts = Options(s, out var customized);
                PdfTaggingResult r = _doc.Tag(Pages(s.Str("source", "main")), roles, opts);
                WriteAsked(w, asked, customized);
                Result(w, r);
                _tree = null;
                break;
            }

            case "artifact_graphics":
                ArtifactGraphics(w);
                break;
            case "overlay_text":
            {
                PdfPage page = _doc.Pages[s.GetProperty("page").GetInt32()];
                PdfPageContentBuilder b = page.BeginContent(PdfContentPlacement.Overlay);
                PdfCreatedFont f = _doc.AddStandardFont(s.Str("font", "Helvetica"));
                if (s.Flag("artifact"))
                {
                    b.BeginArtifact(PdfArtifactType.Layout, PdfArtifactSubtype.None, null);
                }

                b.SetFont(f, 12);
                b.DrawText(s.GetProperty("text").GetString()!, s.GetProperty("x").GetDouble(), s.GetProperty("y").GetDouble());
                if (s.Flag("artifact"))
                {
                    b.EndMarkedContent();
                }

                b.Commit();
                break;
            }

            // structure
            case "tree":
                _tree = _doc.StructureTree;
                WriteTree(w, s.Flag("text"));
                break;
            case "refresh":
            {
                PdfStructureTree? old = _tree ?? _doc.StructureTree;
                _tree = _doc.RefreshStructureTree();
                w.WriteBoolean("old_is_stale", old?.IsStale ?? false);
                bool throws = false;
                try
                {
                    _ = old?.Children.Count;
                }
                catch (InvalidOperationException)
                {
                    throws = true;
                }

                w.WriteBoolean("old_children_throw", throws);
                WriteTree(w, false);
                break;
            }

            case "find_missing":
                FindMissing(w);
                break;
            case "set_type":
            {
                var n = Node(s.GetProperty("path"));
                if (s.Has("role"))
                {
                    n.SetType(Enum.Parse<PdfTagRole>(s.GetProperty("role").GetString()!));
                }
                else
                {
                    n.SetType(s.GetProperty("type").GetString()!);
                }

                break;
            }

            case "set_prop":
                SetProp(s);
                break;
            case "set_attribute":
                Node(s.GetProperty("path")).SetAttribute(s.GetProperty("owner").GetString()!, s.GetProperty("key").GetString()!, PdfValue(s.GetProperty("value")));
                break;
            case "get_attribute":
                w.WritePropertyName("value");
                Canonical.Value(w, Node(s.GetProperty("path")).GetAttribute(s.GetProperty("owner").GetString()!, s.GetProperty("key").GetString()!));
                break;
            case "map_role":
                Tree().MapRole(s.GetProperty("custom").GetString()!, s.GetProperty("standard").GetString()!);
                break;
            case "move":
            {
                PdfStructureItem item = Item(s.GetProperty("path"));
                PdfStructureNode? parent = s.Has("to") ? Node(s.GetProperty("to")) : null;
                item.MoveTo(parent!, s.GetProperty("index").GetInt32());
                break;
            }

            case "remove":
            {
                PdfStructureItem item = Item(s.GetProperty("path"));
                item.Remove(Enum.Parse<PdfStructureRemoval>(s.GetProperty("mode").GetString()!));
                w.WriteBoolean("is_removed_after", item.IsRemoved);
                break;
            }

            case "node":
                WriteItems(w, "node", new[] { Item(s.GetProperty("path")) }, true);
                break;
            case "insert_child":
                Node(s.GetProperty("path")).InsertChild(s.GetProperty("type").GetString()!, s.Has("index") ? s.GetProperty("index").GetInt32() : -1);
                break;
            case "wrap":
            {
                JsonElement path = s.GetProperty("path");
                string type = s.GetProperty("type").GetString()!;
                int first = s.GetProperty("first").GetInt32();
                int count = s.GetProperty("count").GetInt32();
                if (path.GetArrayLength() == 0)
                {
                    Tree().WrapChildren(type, first, count);
                }
                else
                {
                    Node(path).WrapChildren(type, first, count);
                }

                break;
            }

            case "remove_tags":
                RemoveTags(s, w);
                break;
            default:
                throw new UnsupportedCase("step " + kind);
        }
    }

    private static void WriteStrings(Utf8JsonWriter w, string name, IEnumerable<string> items)
    {
        w.WriteStartArray(name);
        foreach (string x in items)
        {
            w.WriteStringValue(x);
        }

        w.WriteEndArray();
    }

    private void WriteXmp(Utf8JsonWriter w)
    {
        XmpMetadata? x = _doc.Xmp;
        w.WriteBoolean("present", x is not null);
        if (x is null)
        {
            return;
        }

        if (x.PdfUAPart is { } p)
        {
            w.WriteNumber("pdfua_part", p);
        }

        if (x.PdfUARevision is { } r)
        {
            w.WriteNumber("pdfua_revision", r);
        }

        if (x.PdfAPart is { } a)
        {
            w.WriteNumber("pdfa_part", a);
        }

        w.WriteString("pdfa_conformance", x.PdfAConformance);
        w.WriteString("title", x.Title);
        w.WriteBoolean("well_formed", x.IsWellFormed);
    }

    private void ArtifactGraphics(Utf8JsonWriter w)
    {
        PdfArtifactResult r = _doc.ArtifactUntaggedGraphics();
        w.WriteNumber("wrapped", r.Wrapped);
        w.WriteNumber("streams_changed", r.StreamsChanged);
        w.WriteNumber("untagged_text_operators", r.UntaggedTextOperators);
        w.WriteNumber("forms_left", r.FormsLeft);
        w.WriteStartArray("pages");
        foreach (PdfArtifactPageResult p in r.Pages)
        {
            w.WriteStartObject();
            w.WriteNumber("page_index", p.PageIndex);
            w.WriteNumber("wrapped", p.Wrapped);
            w.WriteNumber("untagged_text_operators", p.UntaggedTextOperators);
            w.WriteNumber("forms_left", p.FormsLeft);
            w.WriteEndObject();
        }

        w.WriteEndArray();
        WriteStrings(w, "warnings", r.Warnings);
    }

    private void RemoveTags(JsonElement s, Utf8JsonWriter w)
    {
        JsonElement o = s.Has("options") ? s.GetProperty("options") : default;
        PdfRemoveTagsResult r = _doc.RemoveTags(new PdfRemoveTagsOptions
        {
            MarkedContent = o.Str("marked_content", "Drop") == "ConvertToBmc" ? PdfMarkedContentRemoval.ConvertToBmc : PdfMarkedContentRemoval.Drop,
            DryRun = o.Flag("dry_run"),
            RemoveArtifactMarks = o.Flag("remove_artifact_marks"),
        });
        w.WriteBoolean("mark_info_removed", r.MarkInfoRemoved);
        w.WriteBoolean("structure_tree_removed", r.StructureTreeRemoved);
        w.WriteNumber("actual_text_kept", r.ActualTextKept);
        w.WriteNumber("artifact_sequences_removed", r.ArtifactSequencesRemoved);
        w.WriteNumber("sequences_removed", r.SequencesRemoved);
        w.WriteNumber("streams_changed", r.StreamsChanged);
        w.WriteNumber("struct_parents_removed", r.StructParentsRemoved);
        WriteStrings(w, "warnings", r.Warnings);
    }

    private void Result(Utf8JsonWriter w, PdfTaggingResult r)
    {
        w.WriteNumber("annotations_made_indirect", r.AnnotationsMadeIndirect);
        w.WriteNumber("annotations_tagged", r.AnnotationsTagged);
        w.WriteNumber("artifact_sequences", r.ArtifactSequences);
        w.WriteNumber("content_sequences", r.ContentSequences);
        w.WriteNumber("elements_written", r.ElementsWritten);
        w.WriteNumber("forms_copied", r.FormsCopied);
        w.WriteNumber("pages_changed", r.PagesChanged);
        WriteStrings(w, "warnings", r.Warnings);
    }
}
