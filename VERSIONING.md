# Project versioning

The current application version is defined only in `file_xor/version.py` (`__version__`). Keep that value as the single source of truth and display it in the Telegram welcome/help menu and startup banner.

## Version format

Use `MAJOR.MINOR` (for example, `1.2` or `2.1`):

- Increment **MINOR** for normal feature additions, fixes, and maintenance updates: `1.1` → `1.2`.
- Increment **MAJOR** for breaking changes or a substantial redesign: `1.9` → `2.0`.
- Do not increment the version for documentation-only edits or comments.

Whenever a code update is made, update `__version__` in the same change. Never maintain separate hard-coded version strings elsewhere in the project.
