# Security policy

## Supported versions

Only the latest release receives fixes.

## Reporting a vulnerability

Please report security problems privately through GitHub:
**Security → Report a vulnerability** on this repository
(private vulnerability reporting). Do not open a public issue.

You should get a first reply within 7 days. Once a fix is released, the report
is credited in the changelog unless you ask otherwise.

## What counts as a security bug

DxDigest reads files that people share on forums, and its summaries are meant
to be posted in public, so these are treated as security bugs:

- a crafted file that makes DxDigest read other files, fetch anything, run
  anything, or hang or use huge amounts of memory (files over 50 MB are refused),
- the machine name or Machine Id appearing in any output,
- anything that makes DxDigest change the system.

## Design

- Reports are read as plain text with no evaluation of their content.
- On Windows, with no file given, DxDigest runs only
  `%SystemRoot%\System32\dxdiag.exe /t <temporary file>`, which writes a
  report, and deletes the temporary folder afterwards. A test checks the command.
- No network access and no runtime dependencies.
