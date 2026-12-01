# Changelog

## [Unreleased]

- Changed (breaking): run brick source tests in Release for verification and publication.
- Added: typed store, git and archive source-test dependencies #337.
- Fixed: select stable CLI images and reuse recorded build digests for release retries.
- Added: reusable publish readiness workflow.
- Fixed: forward environment signing and publishing secrets into reusable releases.
