using System.Collections.Generic;
using System.Text.Json;

namespace OnePdfKit.Adapter;

/// <summary>The `compose` operation: a script of calls for the create suite (docs/suite-create.md), then a save.</summary>
internal sealed class CreateOperation : IOperation
{
    public string Name => "compose";

    public IEnumerable<string> Capabilities => new string[0];

    public void Run(Request req, Utf8JsonWriter w) => new CreateScript(req).Run(w);
}
