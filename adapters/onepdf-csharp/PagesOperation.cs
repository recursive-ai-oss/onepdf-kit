using System.Collections.Generic;
using System.Text.Json;

namespace OnePdfKit.Adapter;

/// <summary>`pageops`: page operations, geometry and print setup by a script, then a save (docs/suite-pages.md).</summary>
internal sealed class PagesOperation : IOperation
{
    public string Name => "pageops";

    public IEnumerable<string> Capabilities => new string[0];

    public void Run(Request req, Utf8JsonWriter w) => new WriteScript(req).Run(w);
}
