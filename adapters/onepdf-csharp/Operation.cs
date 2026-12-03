using System;
using System.Collections.Generic;
using System.Text.Json;

namespace OnePdfKit.Adapter;

/// <summary>One operation of the protocol (docs/adapter-protocol.md). The host finds every implementation by
/// reflection, so a new operation is a new file.</summary>
internal interface IOperation
{
    string Name { get; }

    /// <summary>Capabilities beyond the operation's own name, such as <c>dump:revisions</c>.</summary>
    IEnumerable<string> Capabilities { get; }

    /// <summary>Writes the members of the answer into <paramref name="w"/> (an open object).</summary>
    void Run(Request req, Utf8JsonWriter w);
}

/// <summary>A request line, read as the protocol defines it.</summary>
internal sealed class Request
{
    public Request(JsonElement root) => Root = root;

    public JsonElement Root { get; }

    public JsonElement Args => Root.GetProperty("args");

    /// <summary>The case's primary input, decoded from base64 (empty when the operation takes none).</summary>
    public byte[] Input => Convert.FromBase64String(Root.GetProperty("input").GetString() ?? "");
}

/// <summary>The adapter declines this case: a status of <c>unsupported</c>.</summary>
internal sealed class UnsupportedCase : Exception
{
    public UnsupportedCase(string reason) : base(reason) { }
}

/// <summary>The library refused the input: a status of <c>error</c> with a category.</summary>
internal sealed class OperationError : Exception
{
    public OperationError(string category, string message) : base(message) => Category = category;

    public string Category { get; }
}
