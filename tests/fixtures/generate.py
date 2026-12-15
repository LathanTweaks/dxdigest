"""Write the made-up DxDiag reports in this folder.

Run from the repository root: ``python tests/fixtures/generate.py``. The layout
follows real DxDiag text reports, but every name, number and ID here is invented.
A test checks that the committed files match what this script writes.
"""

from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parent


def section(title: str, lines: list[str]) -> list[str]:
    rule = "-" * len(title)
    return [rule, title, rule, *lines, ""]


def pairs(items: list[tuple[str, str]], width: int) -> list[str]:
    return [f"{key.rjust(width)}: {value}" for key, value in items]


def display(
    card: str,
    vram: str,
    current: str,
    native: str,
    monitor: str,
    version: str,
    date: str,
    problem: str = "No Problem",
) -> list[str]:
    head = pairs(
        [
            ("Card name", card),
            ("Manufacturer", card.split(" ")[0]),
            ("Device Problem Code", problem),
            ("Driver Problem Code", "Unknown"),
            ("Dedicated Memory", vram),
            ("Current Mode", current),
            ("HDR Support", "Not Supported"),
            ("Monitor Name", "Generic PnP Monitor"),
            ("Monitor Model", monitor),
            ("Native Mode", native),
            ("Output Type", "Displayport External"),
            ("Driver Name", r"C:\Windows\System32\DriverStore\FileRepository\example.inf_amd64\example.dll"),
            ("Driver Version", version),
            ("Driver Date/Size", f"{date} 02:00:00, 1048576 bytes"),
            ("Component Drivers", ""),
        ],
        20,
    )
    component = [
        "             Driver Name: Unknown",
        "          Driver Version: Unknown",
        "             Driver Date: Unknown",
        "",
    ]
    return [*head, *component]


def drive(letter: str, free: str, total: str) -> list[str]:
    lines = pairs(
        [
            ("Drive", letter),
            ("Free Space", free),
            ("Total Space", total),
            ("File System", "NTFS"),
            ("Model", "Example NVMe SSD 1TB"),
        ],
        11,
    )
    return [*lines, ""]


def wer(reports: list[tuple[str, list[str]]]) -> list[str]:
    lines = ["", "Windows Error Reporting:"]
    for slot in range(10):
        lines.append(f"+++ WER{slot} +++:")
        if slot >= len(reports):
            lines.append("No Data")
            continue
        event, params = reports[slot]
        lines += [
            "Fault bucket , type 0",
            f"Event Name: {event}",
            "Response: Not available",
            "Cab Id: 0",
            "",
            "Problem signature:",
        ]
        lines += [f"P{n}: {params[n - 1] if n <= len(params) else ''}" for n in range(1, 11)]
        lines += ["", ""]
    return lines


def report(
    system: list[tuple[str, str]],
    notes: list[tuple[str, str]],
    displays: list[list[str]],
    drives: list[list[str]],
    problems: list[tuple[str, list[str]]],
) -> str:
    lines = section("System Information", pairs(system, 25))
    lines += section("DxDiag Notes", pairs(notes, 19))
    lines += section("DirectX Debug Levels", ["Direct3D:    0/4 (retail)", "DirectDraw:  0/4 (retail)"])
    lines += section("Display Devices", [line for d in displays for line in d])
    lines += section(
        "Sound Devices",
        pairs([("Description", "Speakers (Example Audio)"), ("Driver Version", "6.0.1.1 (English)")], 23),
    )
    lines += section("Disk & DVD/CD-ROM Drives", [line for d in drives for line in d])
    lines += section("Diagnostics", wer(problems))
    return "\n".join(lines)


def system(
    name: str,
    machine_id: str,
    when: str,
    os: str,
    memory: str,
    usable: str,
    page: str,
    windows_dir: str = r"C:\Windows",
) -> list[tuple[str, str]]:
    return [
        ("Time of this report", when),
        ("Machine name", name),
        ("Machine Id", machine_id),
        ("Operating System", os),
        ("Language", "English (Regional Setting: English)"),
        ("System Manufacturer", "Example Computers"),
        ("System Model", "Example Tower 5"),
        ("BIOS", "1.20 (type: UEFI)"),
        ("Processor", "Example Core 8-Core Processor            (16 CPUs), ~3.8GHz"),
        ("Memory", memory),
        ("Available OS Memory", usable),
        ("Page File", page),
        ("Windows Dir", windows_dir),
        ("DirectX Version", "DirectX 12"),
        ("DxDiag Version", "10.00.26100.0001 64bit Unicode"),
    ]


OK_NOTES = [
    ("Display Tab 1", "No problems found."),
    ("Sound Tab 1", "No problems found."),
    ("Input Tab", "No problems found."),
]


def gaming_pc() -> str:
    """A gaming PC with GPU resets, a 60 Hz desktop on a 144 Hz monitor and a full C: drive."""
    return report(
        system(
            "GAMING-RIG-7",
            "{0A1B2C3D-1111-2222-3333-444455556666}",
            "3/14/2026, 21:05:11",
            "Windows 11 Home 64-bit (10.0, Build 26100) (26100.ge_release.240331-1435)",
            "32768MB RAM",
            "32540MB RAM",
            "21000MB used, 17000MB available",
        ),
        OK_NOTES,
        [
            display(
                "Example GeForce RTX 9060",
                "8032 MB",
                "2560 x 1440 (32 bit) (60Hz)",
                "2560 x 1440(p) (143.912Hz)",
                "VG27EXAMPLE",
                "32.0.15.6094",
                "1/9/2026",
            )
        ],
        [drive("C:", "8.4 GB", "465.1 GB"), drive("D:", "702.0 GB", "931.5 GB")],
        [
            ("LiveKernelEvent", ["141", "ffffa1", "fffff8", "0", "1234", "10_0_26100", "0_0", "256_1"]),
            ("LiveKernelEvent", ["117", "ffffa2", "fffff8", "0", "0", "10_0_26100", "0_0", "256_1"]),
            ("LiveKernelEvent", ["141", "ffffa3", "fffff8", "0", "1234", "10_0_26100", "0_0", "256_1"]),
            ("APPCRASH", ["ExampleGame.exe", "1.0.0.0", "65f1a2b3", "ExampleEngine.dll"]),
        ],
    )


def office_pc() -> str:
    """An office PC with no graphics driver, a DxDiag note and 32-bit Windows on 8 GB, saved as UTF-16."""
    return report(
        system(
            "FRONT-DESK",
            "{9F8E7D6C-AAAA-BBBB-CCCC-DDDDEEEEFFFF}",
            "25/03/2026, 09:12:40",
            "Windows 10 Pro 32-bit (10.0, Build 19045) (19041.vb_release.191206-1406)",
            "8192MB RAM",
            "3072MB RAM",
            "1500MB used, 2100MB available",
        ),
        [
            (
                "Display Tab 1",
                "The file example.dll is not digitally signed, which means that it has not been "
                "tested by Microsoft's Windows Hardware Quality Labs (WHQL).",
            ),
            ("Sound Tab 1", "No problems found."),
            ("Input Tab", "No problems found."),
        ],
        [
            display(
                "Microsoft Basic Display Adapter",
                "0 MB",
                "1024 x 768 (32 bit) (64Hz)",
                "1920 x 1080(p) (60.000Hz)",
                "Unknown",
                "10.0.19041.3636",
                "21/06/2006",
            )
        ],
        [drive("C:", "61.2 GB", "237.9 GB")],
        [],
    )


def healthy_laptop() -> str:
    """A laptop with nothing wrong, with two graphics devices and an older but ambiguous driver date."""
    return report(
        system(
            "STUDENT-LAPTOP",
            "{12345678-90AB-CDEF-1234-567890ABCDEF}",
            "2026-11-02, 16:40:03",
            "Windows 11 Home 64-bit (10.0, Build 26100) (26100.ge_release.240331-1435)",
            "16384MB RAM",
            "15700MB RAM",
            "9000MB used, 14000MB available",
        ),
        OK_NOTES,
        [
            display(
                "Example Iris Graphics",
                "128 MB",
                "1920 x 1200 (32 bit) (165Hz)",
                "1920 x 1200(p) (165.003Hz)",
                "Built-in Display",
                "32.0.101.6078",
                "10/11/2025",
            ),
            display(
                "Example GeForce RTX 9050 Laptop GPU",
                "6005 MB",
                "Unknown",
                "Unknown",
                "Unknown",
                "32.0.15.6094",
                "3/8/2026",
            ),
        ],
        [drive("C:", "210.5 GB", "475.8 GB")],
        [],
    )


FILES = {
    "gaming-pc.txt": (gaming_pc, "ascii", "\r\n"),
    "office-pc-utf16.txt": (office_pc, "utf-16", "\r\n"),
    "healthy-laptop.txt": (healthy_laptop, "utf-8", "\n"),
}


def write(folder: Path = HERE) -> None:
    for name, (make, encoding, newline) in FILES.items():
        (folder / name).write_bytes(make().replace("\n", newline).encode(encoding))


if __name__ == "__main__":
    write()
