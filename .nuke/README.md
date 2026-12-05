# Manual brick releases

Run **Prepare brick release** on the default branch. The workflow checks for a successful verification run of that exact branch commit, then creates the release commit and tag together. The tag dispatches the regular brick publication workflow. A dry run prints the proposed tag without writing files or Git refs. `feat` bumps minor, `fix`, `perf` and `chore` bump patch, and a breaking change bumps major. Before the first tag, release the version declared in `package.json`. Other commits leave the version unchanged.

The release target updates the root manifest version and explicit assembly versions in tracked C# project files. If dispatch fails after the atomic push, run `gh workflow run brick-release.yml --ref vX.Y.Z` for the existing tag. The workflow uses the repository's GitHub token. Direct pushes must be allowed for that token on the release branch.

Run `python3 tests/test_prepare_release.py` from the workflow repository to verify version selection, stamping, and tag creation in disposable checkouts.
