"""Kernel live dump codes, as they appear in "LiveKernelEvent" problem reports.

Names are from Microsoft's "Kernel Live Dump Code Reference"
(learn.microsoft.com/windows-hardware/drivers/debugger/kernel-live-dump-code-reference).
A live dump is a snapshot Windows takes while it keeps running: it is a record
of a problem that Windows recovered from, not a blue screen.
"""

from __future__ import annotations

from dataclasses import dataclass

NAMES: dict[int, str] = {
    0xAB: "SESSION_HAS_VALID_POOL_ON_EXIT",
    0x117: "VIDEO_TDR_TIMEOUT_DETECTED",
    0x124: "WHEA_UNCORRECTABLE_ERROR",
    0x141: "VIDEO_ENGINE_TIMEOUT_DETECTED",
    0x142: "VIDEO_TDR_APPLICATION_BLOCKED",
    0x144: "BUGCODE_USB3_DRIVER",
    0x156: "WINSOCK_DETECTED_HUNG_CLOSESOCKET_LIVEDUMP",
    0x15C: "PDC_WATCHDOG_TIMEOUT_LIVEDUMP",
    0x15D: "SOC_SUBSYSTEM_FAILURE_LIVEDUMP",
    0x15E: "BUGCODE_NDIS_DRIVER_LIVE_DUMP",
    0x15F: "CONNECTED_STANDBY_WATCHDOG_TIMEOUT_LIVEDUMP",
    0x161: "LIVE_SYSTEM_DUMP",
    0x164: "WIN32K_CRITICAL_FAILURE",
    0x175: "PREVIOUS_FATAL_ABNORMAL_RESET_ERROR",
    0x17C: "PDC_LOCK_WATCHDOG_LIVEDUMP",
    0x17D: "PDC_UNEXPECTED_REVOCATION_LIVEDUMP",
    0x187: "VIDEO_DWMINIT_TIMEOUT_FALLBACK_BDD",
    0x190: "WIN32K_CRITICAL_FAILURE_LIVEDUMP",
    0x193: "VIDEO_DXGKRNL_LIVEDUMP",
    0x195: "SMB_SERVER_LIVEDUMP",
    0x198: "UFX_LIVEDUMP",
    0x1A1: "WIN32K_CALLOUT_WATCHDOG_LIVEDUMP",
    0x1A3: "CALL_HAS_NOT_RETURNED_WATCHDOG_TIMEOUT_LIVEDUMP",
    0x1A4: "DRIPS_SW_HW_DIVERGENCE_LIVEDUMP",
    0x1A5: "USB_DRIPS_BLOCKER_SURPRISE_REMOVAL_LIVEDUMP",
    0x1A6: "BLUETOOTH_ERROR_RECOVERY_LIVEDUMP",
    0x1A7: "SMB_REDIRECTOR_LIVEDUMP",
    0x1A8: "VIDEO_DXGKRNL_BLACK_SCREEN_LIVEDUMP",
    0x1A9: "DIRECTED_FX_TRANSITION_LIVEDUMP",
    0x1B0: "VIDEO_MINIPORT_FAILED_LIVEDUMP",
    0x1B8: "VIDEO_MINIPORT_BLACK_SCREEN_LIVEDUMP",
    0x1C4: "DRIVER_VERIFIER_DETECTED_VIOLATION_LIVEDUMP",
    0x1C5: "IO_THREADPOOL_DEADLOCK_LIVEDUMP",
    0x1C9: "USER_MODE_HEALTH_MONITOR_LIVEDUMP",
    0x1CC: "EXRESOURCE_TIMEOUT_LIVEDUMP",
    0x1D1: "TELEMETRY_ASSERTS_LIVEDUMP",
    0x1D4: "UCMUCSI_LIVEDUMP",
    0x1E1: "DEVICE_DIAGNOSTIC_LOG_LIVEDUMP",
    0x1F5: "APPLICATION_HANG_KERNEL_LIVEDUMP",
    0x21C8: "MANUALLY_INITIATED_BLACKSCREEN_HOTKEY_LIVE_DUMP",
}

# Plain meanings, written from the code names above. Codes without one are shown by name.
MEANINGS: dict[int, str] = {
    0x117: "the graphics driver stopped responding and Windows reset it",
    0x141: "the graphics card stopped responding and Windows reset it",
    0x142: "an app was blocked from the graphics card after it caused repeated resets",
    0x187: "the desktop could not start on the graphics driver, so Windows used its basic display driver",
    0x193: "the Windows graphics system recorded a problem",
    0x1A8: "the Windows graphics system recorded a black screen",
    0x1B0: "the graphics driver failed",
    0x1B8: "the graphics driver recorded a black screen",
    0x124: "the hardware reported an error it could not correct",
    0x144: "a USB 3 driver recorded a problem",
    0x15E: "a network driver recorded a problem",
    0x1A6: "Bluetooth recovered from an error",
    0x1F5: "an app stopped responding",
}

GRAPHICS = frozenset({0x117, 0x141, 0x142, 0x187, 0x193, 0x1A8, 0x1B0, 0x1B8})
HARDWARE = frozenset({0x124})


@dataclass(frozen=True)
class LiveDump:
    code: int | None
    name: str
    meaning: str

    @property
    def label(self) -> str:
        if self.code is None:
            return "LiveKernelEvent (no code recorded)"
        return f"LiveKernelEvent 0x{self.code:X} {self.name}".rstrip()


def lookup(p1: str) -> LiveDump:
    """Explain the first parameter of a LiveKernelEvent, which DxDiag writes as hex without 0x."""
    text = p1.strip().lower().removeprefix("0x")
    try:
        code = int(text, 16)
    except ValueError:
        return LiveDump(None, "", "")
    return LiveDump(code, NAMES.get(code, ""), MEANINGS.get(code, ""))
