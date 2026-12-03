using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;

// Writes the public API of the pinned RecursiveAI.OnePdf* assemblies, one line per type or member,
// from their metadata. Compiler-generated types (names containing angle brackets) are left out.
internal static class Program
{
    private static string Name(Type t)
    {
        if (t.IsGenericParameter) return t.Name;
        if (t.IsByRef) return Name(t.GetElementType()!) + "&";
        if (t.IsArray) return Name(t.GetElementType()!) + "[]";
        if (t.IsPointer) return Name(t.GetElementType()!) + "*";
        string n = (t.Namespace is null ? "" : t.Namespace + ".") + t.Name;
        if (t.DeclaringType is not null) n = Name(t.DeclaringType) + "." + t.Name;
        if (t.IsGenericType && !t.IsGenericTypeDefinition)
        {
            string bare = n.Contains('`') ? n[..n.IndexOf('`')] : n;
            return bare + "<" + string.Join(",", t.GetGenericArguments().Select(Name)) + ">";
        }
        return n;
    }

    private static string Kind(Type t) => t.IsEnum ? "enum" : t.IsInterface ? "interface"
        : typeof(Delegate).IsAssignableFrom(t) ? "delegate" : t.IsValueType ? "struct"
        : t.IsAbstract && t.IsSealed ? "static class" : t.IsAbstract ? "abstract class" : "class";

    private static string Params(MethodBase m) =>
        string.Join(", ", m.GetParameters().Select(p => Name(p.ParameterType) + " " + p.Name));

    private static int Main(string[] args)
    {
        string outDir = args[0];
        Directory.CreateDirectory(outDir);
        foreach (string dll in Directory.GetFiles(AppContext.BaseDirectory, "*OnePdf*.dll"))
        {
            Assembly a = Assembly.LoadFrom(dll);
            var sb = new StringBuilder();
            sb.Append("# ").Append(a.GetName().Name).Append(' ').Append(a.GetName().Version).Append('\n');
            foreach (Type t in a.GetExportedTypes().Where(x => !x.FullName!.Contains('<')).OrderBy(t => Name(t), StringComparer.Ordinal))
            {
                sb.Append("T ").Append(Kind(t)).Append(' ').Append(Name(t)).Append('\n');
                if (t.IsEnum)
                {
                    foreach (FieldInfo f in t.GetFields(BindingFlags.Public | BindingFlags.Static))
                        sb.Append("  V ").Append(f.Name).Append(" = ").Append(Convert.ToInt64(f.GetRawConstantValue())).Append('\n');
                    continue;
                }
                const BindingFlags all = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly;
                var lines = new List<string>();
                foreach (MemberInfo m in t.GetMembers(all))
                {
                    switch (m)
                    {
                        case ConstructorInfo c when c.IsPublic || c.IsFamily:
                            lines.Add($"  C ({Params(c)})"); break;
                        case MethodInfo mi when (mi.IsPublic || mi.IsFamily) && !mi.IsSpecialName:
                            lines.Add($"  M {(mi.IsStatic ? "static " : "")}{Name(mi.ReturnType)} {mi.Name}{(mi.IsGenericMethod ? "<" + string.Join(",", mi.GetGenericArguments().Select(x => x.Name)) + ">" : "")}({Params(mi)})"); break;
                        case PropertyInfo p when (p.GetMethod?.IsPublic ?? false) || (p.SetMethod?.IsPublic ?? false) || (p.GetMethod?.IsFamily ?? false):
                            lines.Add($"  P {(p.GetMethod?.IsStatic ?? p.SetMethod?.IsStatic ?? false ? "static " : "")}{Name(p.PropertyType)} {p.Name}{(p.GetIndexParameters().Length > 0 ? "[" + string.Join(", ", p.GetIndexParameters().Select(x => Name(x.ParameterType))) + "]" : "")} {{{(p.GetMethod?.IsPublic ?? false ? " get;" : "")}{(p.SetMethod is { IsPublic: true } ? (p.SetMethod.ReturnParameter.GetRequiredCustomModifiers().Any(x => x.Name == "IsExternalInit") ? " init;" : " set;") : "")} }}"); break;
                        case FieldInfo f when f.IsPublic || f.IsFamily:
                            lines.Add($"  F {(f.IsStatic ? "static " : "")}{Name(f.FieldType)} {f.Name}"); break;
                        case EventInfo e:
                            lines.Add($"  E {Name(e.EventHandlerType!)} {e.Name}"); break;
                    }
                }
                foreach (string l in lines.Order(StringComparer.Ordinal)) sb.Append(l).Append('\n');
            }
            File.WriteAllText(Path.Combine(outDir, a.GetName().Name + ".txt"), sb.ToString());
        }
        return 0;
    }
}
