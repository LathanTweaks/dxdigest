# Checks

DxDigest runs these checks, in this order, and lists the results most serious
first. Each result is **FAIL** (needs fixing), **WARN** (worth a look),
**INFO** (for context) or **OK**. The verdict is the worst FAIL or WARN.

The limits below are the defaults in `dxdigest.checks.Limits`.

## `display-driver`

- **FAIL** when a graphics device is the *Microsoft Basic Display Adapter* or
  *Microsoft Basic Render Driver*: no real graphics driver is installed.
- **FAIL** when the *Device Problem Code* is anything other than "No Problem",
  "Unknown" or "n/a".
- **WARN** when the report lists no display device.

## `dxdiag-notes`

DxDiag's own *DxDiag Notes* section. **WARN** for every tab whose note is not
"No problems found.", with the note's text.

## `problem-reports`

The *Windows Error Reporting* list at the end of the report (up to 10 recent
reports). For `LiveKernelEvent` reports, the first parameter is a kernel live
dump code, named from Microsoft's
[Kernel Live Dump Code Reference](https://learn.microsoft.com/windows-hardware/drivers/debugger/kernel-live-dump-code-reference).
A live dump is a record of a problem Windows recovered from, not a blue screen.

- **WARN** for `0x124 WHEA_UNCORRECTABLE_ERROR`: the hardware reported an error
  it could not correct.
- **WARN** for graphics codes: `0x117`, `0x141`, `0x142`, `0x187`, `0x193`,
  `0x1A8`, `0x1B0` and `0x1B8` (driver timeouts, resets and black screens).
- **INFO** for everything else, such as `APPCRASH` with the program's name.

## `refresh-rate`

Compares each display's *Current Mode* with its *Native Mode*, the monitor's
preferred mode.

- **WARN** when the current refresh rate is more than 1 Hz below the preferred
  one, for example 60 Hz on a 144 Hz monitor.
- **INFO** when the resolution is below the native resolution.

Monitors can support rates above their preferred mode. DxDiag does not list
them, so a display running at its preferred rate passes.

## `gpu-driver-age`

**WARN** when a graphics driver is dated at least 730 days before the report.
Dates follow the PC's regional format, so an ambiguous date such as `2/1/2024`
is read both ways and the youngest possible age is used. Devices on the
Microsoft Basic Display Adapter are skipped, because `display-driver` already
fails them.

## `memory`

- **WARN** when 32-bit Windows runs on more than 4 GB of memory.
- **WARN** when *Available OS Memory* is under 75% of *Memory*.
- **WARN** when the *Page File* line shows less than 10% of the commit limit
  left: memory was nearly full when the report was taken.

## `drive-space`

- **WARN** when the Windows drive (from *Windows Dir*) has less than 10% or less
  than 15 GB free.
- **INFO** when another drive of at least 32 GB has less than 10% and less
  than 50 GB free. Smaller drives are usually recovery or boot partitions and
  are skipped.
- If the Windows drive is listed without free space or capacity, the tool
  reports that it cannot fully assess the drive. If the known free space is
  already below 15 GB, it warns even when total capacity is missing.
