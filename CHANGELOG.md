# Changelog

## [Unreleased]

- Added: release without `BRICKS_SIGNING_KEY`; the store signs the unsigned upload (needs `brick-action-publish` 1.2.0 and a turian-cli with keyless release metadata).
- Changed (breaking): run brick source tests in Release for verification and publication.
- Added: typed store, git and archive source-test dependencies #337.
- Fixed: select stable CLI images and reuse recorded build digests for release retries.
- Added: reusable publish readiness workflow.
- Fixed: forward environment signing and publishing secrets into reusable releases.
