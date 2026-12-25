"""Native desktop interface; report generation is independent of Tk."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, Queue
from subprocess import TimeoutExpired
from tempfile import NamedTemporaryFile
from threading import Thread

from . import live
from .checks import analyze
from .dxdiag import parse, read
from .report import to_json, to_markdown, to_text


@dataclass(frozen=True)
class InputFile:
    """Remember the chosen path and original file identity, including aliases."""

    path: Path
    resolved: Path
    identity: tuple[int, int] | None

    @classmethod
    def capture(cls, filename: str) -> InputFile:
        path = Path(filename).absolute()
        resolved = path.resolve(strict=True)
        stat = resolved.stat()
        identity = (stat.st_dev, stat.st_ino) if stat.st_ino else None
        return cls(path, resolved, identity)


@dataclass(frozen=True)
class ReportFiles:
    text: str
    markdown: str
    json: str
    inputs: tuple[InputFile, ...] = ()


def _export_target(destination: Path, inputs: tuple[InputFile, ...]) -> Path:
    """Reject an original file, even if selected through a different link."""
    chosen = destination.absolute()
    resolved = chosen.resolve()
    for source in inputs:
        if chosen == source.path or resolved == source.resolved or resolved == source.path.resolve():
            raise ValueError("Choose a different filename: this is an original input file.")
    try:
        stat = resolved.stat()
    except FileNotFoundError:
        return resolved
    identity = (stat.st_dev, stat.st_ino) if stat.st_ino else None
    for source in inputs:
        if identity is not None and identity == source.identity:
            raise ValueError("Choose a different filename: this links to an original input file.")
        # Also guard aliases to the current source path if the file has changed since loading.
        try:
            aliases = resolved.samefile(source.path)
        except FileNotFoundError:
            continue
        if aliases:
            raise ValueError("Choose a different filename: this links to an original input file.")
    return resolved


def save_report(report: ReportFiles, destination: Path) -> None:
    """Export without truncating any original file, even through a hard link."""
    output = {".txt": report.text, ".md": report.markdown, ".json": report.json}.get(
        destination.suffix.lower()
    )
    if output is None:
        raise ValueError("Use .txt, .md or .json.")
    target = _export_target(destination, report.inputs)
    temporary: Path | None = None
    try:
        # Write and close a sibling temporary file before replacing the output. This avoids
        # truncating a linked file and leaves an existing export intact if the write fails.
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(output)
        if _export_target(destination, report.inputs) != target:
            raise ValueError("The output path changed while saving. Please try again.")
        temporary.replace(target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def run_report(filename: str | None, show_ok: bool = True) -> ReportFiles:
    """Read a saved report or collect DxDiag, using reduced-detail sharing by default."""
    inputs = (InputFile.capture(filename),) if filename else ()
    result = analyze(read(inputs[0].resolved) if inputs else parse(live.run()))
    return ReportFiles(
        to_text(result, show_ok=show_ok, share=True),
        to_markdown(result, show_ok=show_ok, share=True),
        to_json(result, share=True) + "\n",
        inputs,
    )


def main() -> int:
    """Launch the GUI. Import Tk only here so CLI and headless imports still work."""
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
    except ImportError:
        if sys.stderr is not None:
            print("Install Python with Tk (tkinter) support to launch this app.", file=sys.stderr)
        return 2

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        if sys.stderr is not None:
            print(f"Cannot open a desktop window: {exc}", file=sys.stderr)
        return 2

    root.title("DxDigest · PC diagnostics")
    root.geometry("950x700")
    root.minsize(760, 515)
    root.configure(background="#101923")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=("Segoe UI", 10), background="#101923", foreground="#e1ebf3")
    style.configure("TFrame", background="#101923")
    style.configure("Title.TLabel", font=("Segoe UI", 24, "bold"), foreground="#f0f7ff")
    style.configure("Muted.TLabel", foreground="#a9bcd0")
    style.configure("TButton", padding=(12, 8), background="#25364a", foreground="#e1ebf3")
    style.map("TButton", background=[("active", "#344c64"), ("disabled", "#1a2532")])
    style.configure("Primary.TButton", background="#236ab5", foreground="#ffffff")
    style.map("Primary.TButton", background=[("active", "#345f9b"), ("disabled", "#1a2532")])
    style.map("TCheckbutton", background=[("active", "#101923")])
    style.configure("TCombobox", fieldbackground="#25364a", foreground="#e1ebf3")
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", "#25364a")],
        foreground=[("readonly", "#e1ebf3")],
    )
    style.configure("Horizontal.TProgressbar", background="#4ba8ff")
    container = ttk.Frame(root, padding=(24, 20))
    container.pack(fill="both", expand=True)

    ttk.Label(container, text="DxDigest", style="Title.TLabel").pack(anchor="w")
    ttk.Label(
        container,
        text="Find graphics, driver, memory and disk-space problems without reading a long DxDiag report.",
        style="Muted.TLabel",
    ).pack(anchor="w", pady=(0, 18))

    toolbar = ttk.Frame(container)
    toolbar.pack(fill="x")
    browse_button = ttk.Button(toolbar, text="Open DxDiag report…", style="Primary.TButton")
    browse_button.pack(side="left", padx=(0, 8))
    scan_button = ttk.Button(toolbar, text="Scan this PC")
    scan_button.pack(side="left")
    if sys.platform != "win32":
        scan_button.configure(state="disabled")

    preferences = ttk.Frame(container)
    preferences.pack(fill="x", pady=(14, 10))
    show_passed = tk.BooleanVar(value=True)
    passed_box = ttk.Checkbutton(preferences, text="Show passed checks (next scan)", variable=show_passed)
    passed_box.pack(side="left")
    ttk.Label(preferences, text="Share mode on · JSON retains all findings", style="Muted.TLabel").pack(
        side="right"
    )
    status = tk.StringVar(value="Choose a saved report or scan this Windows PC.")
    ttk.Label(container, textvariable=status, style="Muted.TLabel").pack(anchor="w", pady=(0, 6))

    result_frame = ttk.Frame(container)
    result_frame.pack(fill="both", expand=True)
    scrollbar = ttk.Scrollbar(result_frame, orient="vertical")
    scrollbar.pack(side="right", fill="y")
    preview = tk.Text(
        result_frame,
        background="#162331",
        foreground="#e1ebf3",
        selectbackground="#335f92",
        selectforeground="#ffffff",
        relief="flat",
        padx=16,
        pady=14,
        font=("Consolas", 10),
        wrap="word",
        yscrollcommand=scrollbar.set,
    )
    preview.pack(fill="both", expand=True)
    scrollbar.configure(command=preview.yview)

    def show(value: str) -> None:
        preview.configure(state="normal")
        preview.delete("1.0", "end")
        preview.insert("1.0", value)
        preview.configure(state="disabled")

    show(
        "Open a DxDiag text report to see the issues that matter most, "
        "with explanations and hardware details."
    )

    footer = ttk.Frame(container)
    footer.pack(fill="x", pady=(14, 0))
    copy_button = ttk.Button(footer, text="Copy report", state="disabled")
    copy_button.pack(side="left", padx=(0, 8))
    save_button = ttk.Button(footer, text="Save as…", state="disabled")
    save_button.pack(side="left")
    progress = ttk.Progressbar(footer, mode="indeterminate", length=120)
    progress.pack(side="right")
    ttk.Label(
        container,
        text="Share mode is always on in this window. It reduces identifying details "
        "but is not anonymization. Review before sharing.",
        style="Muted.TLabel",
        wraplength=700,
    ).pack(anchor="w", pady=(10, 0))

    results: Queue[tuple[ReportFiles | None, str]] = Queue()
    current: ReportFiles | None = None
    running = False

    def set_busy(value: bool) -> None:
        browse_button.configure(state="disabled" if value else "normal")
        scan_button.configure(state="disabled" if value or sys.platform != "win32" else "normal")
        passed_box.configure(state="disabled" if value else "normal")
        export_state = "normal" if not value and current is not None else "disabled"
        copy_button.configure(state=export_state)
        save_button.configure(state=export_state)
        if value:
            progress.start(12)
        else:
            progress.stop()

    def check_result() -> None:
        nonlocal current, running
        try:
            report, error = results.get_nowait()
        except Empty:
            root.after(100, check_result)
            return
        current = report
        running = False
        set_busy(False)
        if error:
            status.set("Scan could not finish.")
            show(error)
            return
        if report is not None:
            show(report.text)
            status.set("Report ready. Review the findings before sharing.")

    def start(filename: str | None) -> None:
        nonlocal running, current
        if running:
            return
        show_ok = show_passed.get()
        running = True
        current = None
        set_busy(True)
        status.set("Reading and analyzing report…")
        show("Working. Large reports and a live scan may take a moment.")

        def worker() -> None:
            try:
                report = run_report(filename, show_ok)
            except (OSError, ValueError, TimeoutError, TimeoutExpired) as exc:
                results.put((None, f"Unable to read the report: {exc}"))
            except Exception as exc:
                # Report unexpected failures without displaying raw report contents.
                results.put((None, f"Unexpected error ({type(exc).__name__}). Try a saved report."))
            else:
                results.put((report, ""))

        Thread(target=worker, daemon=True).start()
        root.after(100, check_result)

    def browse() -> None:
        if running:
            return
        name = filedialog.askopenfilename(
            title="Open a DxDiag text report",
            filetypes=[("DxDiag text report", "*.txt"), ("All files", "*")],
            parent=root,
        )
        if name:
            start(name)

    def copy() -> None:
        if current is not None:
            root.clipboard_clear()
            root.clipboard_append(current.text)
            status.set("Copied the visible report to your clipboard.")

    def save() -> None:
        if current is None:
            return
        name = filedialog.asksaveasfilename(
            title="Save diagnostic report",
            initialfile="dxdigest-report.txt",
            defaultextension=".txt",
            filetypes=[("Plain text", "*.txt"), ("Markdown", "*.md"), ("JSON", "*.json")],
            parent=root,
        )
        if not name:
            return
        destination = Path(name)
        try:
            save_report(current, destination)
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror("Could not save report", str(exc), parent=root)
        else:
            status.set("Report saved.")

    browse_button.configure(command=browse)
    scan_button.configure(command=lambda: start(None))
    copy_button.configure(command=copy)
    save_button.configure(command=save)
    root.bind("<Control-o>", lambda _event: browse())
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
