using System.Collections.Generic;
using System.Text.Json;

namespace OnePdfKit.Adapter;

/// <summary>`tag_work`: a script of PDF/UA, tagging and structure steps ending in a save (see TaggingScript).</summary>
internal sealed class TaggingOperation : IOperation
{
    public string Name => "tag_work";

    public IEnumerable<string> Capabilities => new string[0];

    public void Run(Request req, Utf8JsonWriter w) => new TaggingScript(req).Run(w);
}
