# PLC Diagnostic Agent — CompactLogix / OE2C / WEG CFW500

## Architecture: Two-Layer Diagnostic System

### Layer 1: Direct EtherNet/IP (pylogix) — PRIMARY
Communicates directly with the CompactLogix L18ER over EtherNet/IP.
No screen scraping, no Studio 5000 dependency for data collection.

**Can do:**
- Connect to controller, verify identity
- Upload complete tag list (every tag in the project)
- Read any tag value in real time
- Query POINT I/O module properties by slot number
- Write tag values (with user approval)
- Continuous monitoring of tag values over time

**Cannot do:**
- View or edit ladder logic (logic is compiled, not accessible via EtherNet/IP)
- Change module configuration (channel enable/disable, range settings)
- View cross-references or program structure
- Download program changes

### Layer 2: Studio 5000 Screen Automation (Windows-MCP) — SECONDARY
Used ONLY when ladder logic inspection or module config changes are needed.

**Can do:**
- Navigate I/O tree, open module properties, read configuration tabs
- Open Controller Tags, search/filter tags
- Open cross-reference on a tag, navigate to ladder rungs
- Read ladder logic instructions and parameters from screenshots
- Edit values in configuration dialogs (with user approval)

**Cannot do:**
- Anything reliably if the window layout is non-standard
- Anything if a modal dialog is blocking

## Activation

User says: **"Run PLC diagnostic"** or **"Start OE2C diagnostic"**

Claude asks for the CompactLogix IP address if not already known.

## Workflow

### Phase 0: Pre-Check (PowerShell)
```powershell
.\pre-check.ps1 -ControllerIP "192.168.1.10"
```
Verifies: network connectivity, Studio 5000 running, RSLinx running, adapter status.

### Phase 1: Connect and Identify (pylogix)
- Connect to L18ER via EtherNet/IP
- Read controller identity (product name, firmware rev, serial)
- Confirm this is the right controller

### Phase 2: Module Scan (pylogix)
- Scan slot 0 through 11 using GetModuleProperties()
- Build inventory of all POINT I/O modules
- Auto-detect the 1734-OE2C by product name
- Report: slot number, module name, revision for each module found

### Phase 3: Tag List Upload (pylogix)
- Upload complete controller tag list
- Auto-identify candidate tags:
  - OE2C output tags (patterns: :O, Ch0Data, AO_, analog, etc.)
  - HMI speed command tags (patterns: HMI, Speed, SP, Setpoint, etc.)
  - Drive/VFD related tags
- Present candidates to user for confirmation
- User selects the correct OE2C output tag and HMI speed tag

### Phase 4: Live Read (pylogix)
- Read the OE2C output tag value
- Read the HMI speed tag value
- Read any fault/status tags identified
- Calculate expected vs actual output
- Auto-diagnose:
  - If AO=0 and HMI≠0 → logic not writing (scaling or rung issue)
  - If AO=max and HMI=30% → scaling math wrong (writing raw max)
  - If AO tracks correctly → PLC side healthy, problem is drive-side

### Phase 5: Monitoring (pylogix)
- If user changes HMI speed during monitoring, watch the AO tag respond
- Sample at 1-second intervals for 30 seconds
- Build a time-series showing HMI input vs AO output
- Detect: does the output track? Is there lag? Does it rail?

### Phase 6: Ladder Logic Inspection (Windows-MCP — only if needed)
**Triggered when Phase 4 shows the output value is wrong and we need to see WHY.**
- Screenshot Studio 5000
- Navigate to Controller Tags
- Cross-reference the AO output tag
- Navigate to the writing rung
- Screenshot the scaling instruction and its parameters
- Report: instruction type, source/dest tags, scaling params

### Phase 7: Proposed Fixes (requires user approval)
Based on diagnosis:
- **Scaling fix:** Show the current SCP/MUL parameters and the correct values.
  If user approves, either:
  - Write corrected values via pylogix (if the scaling params are in tags), OR
  - Navigate Studio 5000 to edit the instruction (screen automation)
- **Config fix:** Navigate Studio 5000 to OE2C module properties, change channel config.
- **Drive fix:** Tell user exactly which WEG parameters to change on the keypad.

## Safety Rules

1. **Layer 1 (pylogix) is read-only by default.** No writes without explicit approval.
2. **Layer 2 (Studio 5000) is observation-only through Phase 6.** No edits without approval.
3. **No controller downloads.** Claude never initiates a download to the controller.
4. **No mode changes.** Claude never switches Run/Program/Remote.
5. **Checkpoint on ambiguity.** If a tag value or screenshot is unclear, STOP and ask.

## File Structure

```
PLC-Diagnostic-Agent/
├── SKILL.md              ← This file (workflow reference)
├── LIMITATIONS.md        ← Honest limitations and fragility points
├── pre-check.ps1         ← PowerShell network/process pre-check
├── plc_diagnostic.py     ← Python diagnostic engine (pylogix)
└── reports/              ← Saved diagnostic reports (JSON)
```

## Setup

```powershell
pip install pylogix
```

No other dependencies. pylogix is pure Python, no C extensions, no Rockwell SDK required.

## Example Claude Session

```
User: "Run PLC diagnostic. Controller is at 192.168.1.50"

Claude: [runs pre-check.ps1]
Claude: [connects via pylogix, identifies controller]
Claude: [scans modules, finds OE2C at slot 3]
Claude: [uploads tag list, finds candidates]
Claude: "I found the OE2C at slot 3. I see these candidate tags:
         - Local:3:O.Ch0Data (likely the output)
         - HMI_Speed_SP (likely the HMI command)
         - VFD_Speed_Ref (could also be the command)
         Which is the HMI speed command tag?"

User: "HMI_Speed_SP is the one"

Claude: [reads both tags live]
Claude: "HMI_Speed_SP = 30.0
         Local:3:O.Ch0Data = 32767
         DIAGNOSIS: Case C — Scaling Error.
         The HMI commands 30% but the OE2C output tag is at maximum (32767).
         This means the ladder logic is writing a full-scale raw count.
         The drive sees 20 mA regardless of HMI input.
         I need to inspect the ladder logic to find the scaling instruction.
         Should I switch to Studio 5000 screen mode to trace the logic?"

User: "Yes"

Claude: [screenshots Studio 5000, navigates to cross-reference, finds the rung]
Claude: "Found the rung. It's using a MOV instruction that copies HMI_Speed_SP
         directly to Local:3:O.Ch0Data without any scaling. 30.0 is being
         truncated/converted to an integer and the result depends on data types.
         The fix: replace the MOV with an SCP instruction.
         Input Min = 0, Input Max = 100, Output Min = 0, Output Max = 32767.
         Want me to make this change in Studio 5000?"

User: "Yes, make the change. I'll download when ready."

Claude: [navigates to the rung, edits the instruction]
Claude: "Change made in Studio 5000 (offline edit — not yet in the controller).
         When you're ready, download to the controller and test."
```
