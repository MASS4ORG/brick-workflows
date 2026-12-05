"""Exercise the release target against disposable Git repositories."""

import os
from pathlib import Path
import subprocess
import tempfile


def run(args, root, env, ok=True):
    result = subprocess.run(args, cwd=root, env=env, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=60)
    assert (result.returncode == 0) == ok, result.stdout
    return result.stdout.strip()


def scenarios(tool, working_directory):
    with tempfile.TemporaryDirectory(prefix='brick-release-test-') as temp:
        root = Path(temp)
        output = root.parent / (root.name + '-output')
        env = dict(os.environ, TMPDIR=temp, NUKE_TELEMETRY_OPTOUT='1', GITHUB_OUTPUT=str(output),
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
                   GIT_AUTHOR_NAME='Test', GIT_AUTHOR_EMAIL='test@example.invalid',
                   GIT_COMMITTER_NAME='Test', GIT_COMMITTER_EMAIL='test@example.invalid')

        def git(*args):
            return run(['git', *args], root, env)

        def prepare(*args, ok=True):
            return run(['dotnet', str(tool), 'PrepareRelease', '--brick-directory', str(root), *args],
                       working_directory, env, ok)

        try:
            git('init', '-q')
            manifest = root / 'package.json'
            project = root / 'Library.csproj'
            manifest.write_text('{"id":"demo","version":"1.0.0","nested":{"version":"9.9.9"}}\n')
            project.write_text('<Project><PropertyGroup><Version>0.1.0</Version></PropertyGroup><ItemGroup>'
                               '<PackageReference Include="Dependency" Version="2.0.0"/></ItemGroup></Project>\n')
            git('add', '.')
            git('commit', '-qm', 'feat!: first commit')
            assert 'v1.0.0' in prepare('--dry-run', 'true')
            assert git('tag') == '' and '<Version>0.1.0</Version>' in project.read_text()
            prepare()
            assert git('tag') == 'v1.0.0' and git('log', '-1', '--format=%s') == 'chore(release): 1.0.0'
            git('commit', '--allow-empty', '-qm', 'docs: explain behavior')
            assert 'No releasable changes.' in prepare()
            git('commit', '--allow-empty', '-qm', 'chore: refresh store media')
            assert 'v1.0.1' in prepare('--dry-run', 'true')
            git('commit', '--allow-empty', '-qm', 'fix(core): preserve geometry')
            git('commit', '--allow-empty', '-qm', 'feat: add a panel')
            prepare()
            assert 'v1.1.0' in git('tag') and '"version":"1.1.0"' in manifest.read_text()
            assert '"nested":{"version":"9.9.9"}' in manifest.read_text()
            assert 'Version="2.0.0"' in project.read_text() and '<Version>1.1.0</Version>' in project.read_text()
            git('commit', '--allow-empty', '-qm', 'fix: replace the contract', '-m', 'BREAKING CHANGE: new API')
            prepare()
            assert git('tag', '--points-at', 'HEAD') == 'v2.0.0'
            assert output.read_text().splitlines() == ['tag=v1.0.0', 'tag=v1.1.0', 'tag=v2.0.0']
            git('commit', '--allow-empty', '-qm', 'perf: use less memory')
            assert 'v2.0.1' in prepare('--dry-run', 'true')
            (root / 'untracked').write_text('user work')
            assert 'clean brick checkout' in prepare(ok=False)
        finally:
            output.unlink(missing_ok=True)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    project = root / '.nuke/Release.csproj'
    with tempfile.TemporaryDirectory(prefix='brick-release-build-') as temp:
        env = dict(os.environ, TMPDIR=temp, NUKE_TELEMETRY_OPTOUT='1')
        run(['dotnet', 'build', str(project), '--disable-build-servers', '-o', temp, '-p:NuGetAudit=false'], root, env)
        scenarios(Path(temp) / 'Release.dll', root)
    print('Brick versioning smoke tests passed.')
