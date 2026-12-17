# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.2] - 2026-12-17

### Changed

- Rewrite the README.
- Fix the copyright holder in the license.

## [0.1.1] - 2026-12-17

### Changed

- The README installs the package from PyPI.

## [0.1.0] - 2026-12-17

### Added

- Drag a StreamField block into any compatible StreamBlock or ListBlock of the form, with
  outlined drop places and collapsed blocks opening on hover.
- Blocks only go where nothing would be lost: same Python class and name (or label), rich text
  formats, selected choices, and comments that can follow.
- Comments and block ids follow the moved block.
- Fix Wagtail moving the wrong block when dragging after a deletion.
