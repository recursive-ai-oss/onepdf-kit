using System.Collections.Generic;
using System.Text.Json;

namespace OnePdfKit.Adapter;

/// <summary>The `fontwork` operation: a script of calls for the fonts suite (docs/suite-fonts.md), then a save.</summary>
internal sealed class FontsOperation : IOperation
{
    public string Name => "fontwork";

    public IEnumerable<string> Capabilities => new string[0];

    public void Run(Request req, Utf8JsonWriter w) => new CreateScript(req).Run(w);
}
