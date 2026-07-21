# How This Actually Works — Honest Limitations

## What Claude Can Do

### Read Studio 5000 via screen capture
Claude takes screenshots of the Studio 5000 window using `Windows-MCP:Snapshot` with
vision enabled. Claude can read:
- Title bar text (project name, online status, controller mode)
- I/O tree structure (module names, slot numbers, expand/collapse state)
- Module Properties dialog content (tab names, field values, status text)
- Controller Tags window (tag names, values, data types)
- Ladder logic rungs (instruction types, tag names, parameter values)
- Cross Reference results (tag usage locations)

### Navigate Studio 5000 via mouse/keyboard
Claude can click menu items, expand tree nodes, double-click to open dialogs,
type in search fields, and use keyboard shortcuts. This works but is the most
fragile part of the system.

### Run network diagnostics
PowerShell commands for ping, adapter status, process checks — these are reliable.

## What Claude Cannot Do

### Interact with the WEG drive
The VFD keypad is a physical device. Claude cannot read or change drive parameters
remotely unless the drive is connected via Modbus/TCP or WEG's WPS software with
a serial/USB connection. If that connection exists, Claude could potentially drive
WPS through screen automation, but that's a separate workflow.

### Read OE2C LEDs
The physical LEDs on the POINT I/O module are only visible in person. Claude needs
you to report what you see, OR you need a camera/webcam pointed at the panel that
Claude can access. The Studio 5000 module diagnostics provide equivalent information
in software, which Claude CAN read.

### Make changes without your approval
Every write action (editing a tag value, changing a module config, modifying ladder
logic) requires your explicit "yes" in the chat. Claude will present exactly what
it wants to change and why, then wait.

### Download to the controller
Even after editing logic in Studio 5000, the download (which pushes changes to the
live controller) requires navigating a confirmation dialog and potentially switching
controller modes. Claude will NOT do this autonomously. You must be present and
confirm.

## Fragility Points

### Screen resolution and DPI
Claude's click coordinates are pixel-based. If your screen resolution or DPI scaling
changes between sessions, coordinates will be off. Claude compensates by screenshotting
before every click, but unusual DPI settings (125%, 150%) can cause text overlap that
makes screenshots harder to read.

### Studio 5000 layout customization
If you've rearranged panels, docked windows differently, or hidden the Controller
Organizer tree, Claude's navigation assumptions may be wrong. Default layout is
safest. If the layout is non-standard, Claude will ask you to describe or reset it.

### Modal dialogs and popups
If a dialog box appears unexpectedly (warning, save prompt, license notification),
Claude may not recognize it and will click behind it. The workflow includes a
"screenshot before every click" rule to catch these, but it's not foolproof.

### Slow network or controller response
If the PLC is slow to respond (large project, busy network), Studio 5000 may show
stale values or loading indicators when Claude takes a screenshot. Claude should
re-screenshot after a delay if values look suspicious.

## Recommended Operating Procedure

1. Run `pre-check.ps1` with the controller IP
2. Open Studio 5000, go online, maximize the window
3. Reset the layout to default if customized (View → Reset Layout or similar)
4. Close any open dialogs or extra windows inside Studio 5000
5. Tell Claude: "Run PLC diagnostic"
6. Let Claude work through Phases 0–6 (all read-only)
7. Review the diagnostic report Claude produces
8. Approve or reject each proposed fix individually
9. If approved, Claude makes the change in Studio 5000 (still offline edit)
10. YOU initiate the download to the controller when ready

## Future Enhancements

### If WEG WPS is available
If the CFW500 is connected via USB-to-serial and WEG's WPS (WEG Parameter Studio)
or SuperDrive G2 software is installed, Claude could potentially read/write drive
parameters through screen automation of that tool. This would close the loop on
drive-side verification without manual keypad navigation.

### If an IP camera is pointed at the panel
Claude could screenshot the camera feed to read LED states on the POINT I/O modules
directly, eliminating the need for you to report them verbally.

### If RSLogix Emulate is available
For testing logic changes before pushing to the live controller, Claude could use
the emulator to validate scaling math without touching the production system.
