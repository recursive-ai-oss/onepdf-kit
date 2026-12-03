using System.Collections.Generic;
using System.Text.Json;

namespace OnePdfKit.Adapter;

/// <summary>`save`: edit a document by a script and save it (docs/suite-write.md).</summary>
internal sealed class WriteOperation : IOperation
{
    public string Name => "save";

    public IEnumerable<string> Capabilities => new string[0];

    public void Run(Request req, Utf8JsonWriter w) => new WriteScript(req).Run(w);
}
