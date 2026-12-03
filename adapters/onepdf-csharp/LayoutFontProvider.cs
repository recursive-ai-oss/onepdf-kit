using System;
using System.Collections.Generic;
using OnePdf;

namespace OnePdfKit.Adapter;

/// <summary>A font provider that answers from a table (family name to font program); it stands in for installed fonts so a case can
/// tell whether the registry consulted a provider at all.</summary>
internal sealed class TableFontProvider : IPdfFontProvider
{
    private readonly Dictionary<string, byte[]> _fonts;

    public TableFontProvider(Dictionary<string, byte[]> fonts) => _fonts = fonts;

    public PdfSubstituteFont? FindFont(PdfFontRequest request)
    {
        foreach (string name in new[] { request.FontName, request.FamilyName })
        {
            if (_fonts.TryGetValue(name, out byte[]? data))
            {
                return new PdfSubstituteFont(data, name, "kit:" + name);
            }
        }

        return null;
    }
}
