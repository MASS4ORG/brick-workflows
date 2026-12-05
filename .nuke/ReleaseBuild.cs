using System.Diagnostics;
using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Nuke.Common;

/// <summary>Prepares a brick release from Conventional Commits on a clean checkout.</summary>
sealed partial class ReleaseBuild : NukeBuild
{
    [Parameter("Brick repository directory")]
    string? BrickDirectory = null;

    [Parameter("Print the computed release without modifying the checkout")]
    bool DryRun = false;

    /// <summary>Runs the release preparation target.</summary>
    public static int Main() => Execute<ReleaseBuild>(build => build.PrepareRelease);

    Target PrepareRelease => target => target.Executes(() =>
    {
        var root = Path.GetFullPath(BrickDirectory ?? throw new InvalidOperationException("Specify --brick-directory."));
        if (Git(root, "status", "--porcelain").Length > 0)
        {
            throw new InvalidOperationException("Release preparation requires a clean brick checkout.");
        }

        var manifestPath = Path.Combine(root, "package.json");
        var manifest = File.ReadAllBytes(manifestPath);
        var declared = ReadManifestVersion(manifest);
        var current = Git(root, "tag", "--merged", "HEAD").Split('\n')
            .Where(static tag => StableTag().IsMatch(tag)).Select(static tag => Version.Parse(tag[1..]))
            .DefaultIfEmpty().Max();
        var range = current is null ? "HEAD" : $"v{current}..HEAD";
        var bump = Git(root, "log", "--no-merges", "--format=%s%x00%b%x00", range)
            .Split('\0').Chunk(2).Select(static commit => Classify(commit)).DefaultIfEmpty().Max();
        if (bump == Bump.None)
        {
            Console.WriteLine("No releasable changes.");
            return;
        }

        var next = current is null ? declared : BumpVersion(current, bump);
        var tag = $"v{next}";
        if (Git(root, "tag", "--list", tag).Length > 0)
        {
            throw new InvalidOperationException($"Release tag {tag} already points outside the release history.");
        }

        Console.WriteLine($"{tag} ({bump})");
        if (DryRun)
        {
            return;
        }

        var changed = Stamp(root, manifestPath, manifest, next.ToString());
        if (changed.Count > 0)
        {
            Git(root, ["add", "--", .. changed]);
            Git(root, "commit", "-m", $"chore(release): {next}");
        }

        Git(root, "tag", tag);
        if (Environment.GetEnvironmentVariable("GITHUB_OUTPUT") is { Length: > 0 } output)
        {
            File.AppendAllText(output, $"tag={tag}\n");
        }
    });

    static Version ReadManifestVersion(byte[] bytes)
    {
        using var document = JsonDocument.Parse(bytes);
        var value = document.RootElement.GetProperty("version").GetString();
        if (!StableTag().IsMatch($"v{value}"))
        {
            throw new InvalidOperationException("The manifest version must be a stable major.minor.patch version.");
        }

        return Version.Parse(value!);
    }

    static List<string> Stamp(string root, string manifestPath, byte[] manifest, string version)
    {
        var changed = new List<string>();
        var reader = new Utf8JsonReader(manifest);
        while (reader.Read())
        {
            if (reader.CurrentDepth != 1 || reader.TokenType != JsonTokenType.PropertyName
                || !reader.ValueTextEquals("version"u8))
            {
                continue;
            }

            reader.Read();
            if (!reader.ValueTextEquals(version))
            {
                using var result = new MemoryStream();
                result.Write(manifest.AsSpan(0, checked((int)reader.TokenStartIndex)));
                result.Write(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(version)));
                result.Write(manifest.AsSpan(checked((int)reader.BytesConsumed)));
                File.WriteAllBytes(manifestPath, result.ToArray());
                changed.Add("package.json");
            }

            break;
        }

        foreach (var path in Git(root, "ls-files", "-z", "--", "*.csproj").Split('\0', StringSplitOptions.RemoveEmptyEntries))
        {
            var fullPath = Path.Combine(root, path);
            var bytes = File.ReadAllBytes(fullPath);
            var original = Encoding.UTF8.GetString(bytes);
            var stamped = ProjectVersion().Replace(original, match =>
                $"{match.Groups[1].Value}{version}{match.Groups[2].Value}");
            if (!string.Equals(original, stamped, StringComparison.Ordinal))
            {
                File.WriteAllBytes(fullPath, Encoding.UTF8.GetBytes(stamped));
                changed.Add(path);
            }
        }

        return changed;
    }

    static Bump Classify(string[] commit)
    {
        var match = ConventionalSubject().Match(commit[0].Trim());
        if (!match.Success)
        {
            return Bump.None;
        }

        if (match.Groups["breaking"].Success || (commit.Length > 1 && BreakingFooter().IsMatch(commit[1])))
        {
            return Bump.Major;
        }

        return match.Groups["type"].Value switch
        {
            "feat" => Bump.Minor,
            "fix" or "perf" or "chore" => Bump.Patch,
            _ => Bump.None,
        };
    }

    static Version BumpVersion(Version current, Bump bump) => bump switch
    {
        Bump.Major => new Version(checked(current.Major + 1), 0, 0),
        Bump.Minor => new Version(current.Major, checked(current.Minor + 1), 0),
        _ => new Version(current.Major, current.Minor, checked(current.Build + 1)),
    };

    static string Git(string root, params string[] args)
    {
        var start = new ProcessStartInfo("git") { WorkingDirectory = root, RedirectStandardOutput = true };
        foreach (var arg in args)
        {
            start.ArgumentList.Add(arg);
        }

        using var process = Process.Start(start) ?? throw new InvalidOperationException("Could not start Git.");
        var output = process.StandardOutput.ReadToEnd();
        process.WaitForExit();
        if (process.ExitCode != 0)
        {
            throw new InvalidOperationException($"Git {args[0]} failed with code {process.ExitCode.ToString(CultureInfo.InvariantCulture)}.");
        }

        return output.TrimEnd('\r', '\n');
    }

    enum Bump { None, Patch, Minor, Major }

    [GeneratedRegex(@"^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")]
    private static partial Regex StableTag();

    [GeneratedRegex(@"^(?<type>[a-z]+)(\([^()\r\n]+\))?(?<breaking>!)?:\s+\S")]
    private static partial Regex ConventionalSubject();

    [GeneratedRegex(@"^BREAKING[ -]CHANGE:\s+\S", RegexOptions.Multiline)]
    private static partial Regex BreakingFooter();

    [GeneratedRegex(@"(<(?:Version|VersionPrefix)>)[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(</(?:Version|VersionPrefix)>)")]
    private static partial Regex ProjectVersion();
}
