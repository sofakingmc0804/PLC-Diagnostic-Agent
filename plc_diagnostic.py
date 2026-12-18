"""
PLC Diagnostic Agent — Direct EtherNet/IP Communication Layer
Uses pylogix to communicate directly with CompactLogix L18ER
No screen scraping needed for tag reads and module queries.

Usage:
    python plc_diagnostic.py --ip 192.168.1.10 --scan
    python plc_diagnostic.py --ip 192.168.1.10 --diagnose
    python plc_diagnostic.py --ip 192.168.1.10 --monitor --ao-tag "Local:3:O.Ch0Data"
"""

import os
import sys
import json
import time
import argparse
from datetime import datetime

try:
    from pylogix import PLC
except ImportError:
    PLC = None


class PLCDiagnostic:
    """Direct EtherNet/IP diagnostic tool for CompactLogix + OE2C + WEG systems."""

    def __init__(self, ip_address, slot=0):
        self.ip = ip_address
        self.slot = slot
        self.comm = None
        self.findings = {
            "timestamp": datetime.now().isoformat(),
            "controller_ip": ip_address,
            "network": {},
            "controller": {},
            "modules": {},
            "tags": {},
            "oe2c_analysis": {},
            "diagnosis": {}
        }

    def connect(self):
        """Establish EtherNet/IP session with the controller."""
        print(f"\n{'='*60}")
        print(f"  CONNECTING TO {self.ip}")
        print(f"{'='*60}\n")
        if PLC is None:
            print("ERROR: pylogix not installed. Run: pip install pylogix")
            self.findings["controller"]["status"] = "failed: pylogix not installed"
            return False
        self.comm = PLC()
        self.comm.IPAddress = self.ip
        self.comm.ProcessorSlot = self.slot
        # Test connection by reading controller identity
        try:
            device = self.comm.GetDeviceProperties()
            if device.Status == "Success":
                print(f"  [PASS] Connected to: {device.Value.ProductName}")
                print(f"         Vendor:  {device.Value.Vendor}")
                print(f"         Serial:  {device.Value.SerialNumber}")
                print(f"         Rev:     {device.Value.Revision}")
                self.findings["controller"] = {
                    "product": str(device.Value.ProductName),
                    "vendor": str(device.Value.Vendor),
                    "serial": str(device.Value.SerialNumber),
                    "revision": str(device.Value.Revision),
                    "status": "connected"
                }
                return True
            else:
                print(f"  [FAIL] Connection failed: {device.Status}")
                self.findings["controller"]["status"] = f"failed: {device.Status}"
                return False
        except Exception as e:
            print(f"  [FAIL] Exception: {e}")
            self.findings["controller"]["status"] = f"exception: {str(e)}"
            return False

    def disconnect(self):
        """Close the EtherNet/IP session."""
        if self.comm:
            self.comm.Close()
            print("\n  [INFO] Connection closed.")

    # ──────────────────────────────────────────────────
    # PHASE 1: Scan POINT I/O rack for module inventory
    # ──────────────────────────────────────────────────

    def scan_point_io(self, adapter_slot=1, max_slots=8):
        """
        Query each slot in the POINT I/O rack to build a module inventory.
        adapter_slot: the slot of the POINT I/O adapter in the CompactLogix chassis.
        max_slots: how many POINT I/O slots to scan (typically 4-16).
        """
        print(f"\n{'─'*60}")
        print(f"  PHASE 1: Scanning POINT I/O rack (adapter slot {adapter_slot})")
        print(f"{'─'*60}\n")

        modules_found = {}
        oe2c_slot = None

        for slot in range(max_slots):
            try:
                result = self.comm.GetModuleProperties(slot)
                if result.Status == "Success" and result.Value:
                    mod = result.Value
                    name = str(mod.ProductName).strip()
                    modules_found[slot] = {
                        "name": name,
                        "vendor": str(mod.Vendor),
                        "type": str(mod.ProductType),
                        "revision": str(mod.Revision)
                    }
                    is_oe2c = "OE2C" in name.upper() or "OE2" in name.upper()
                    marker = " <<<< TARGET MODULE" if is_oe2c else ""
                    print(f"  Slot {slot}: {name} (Rev {mod.Revision}){marker}")
                    if is_oe2c:
                        oe2c_slot = slot
                else:
                    # Empty slot or no response - this is normal
                    pass
            except Exception:
                # Module query failed for this slot - may be empty
                pass

        if not modules_found:
            print("  [WARN] No modules found. Check adapter_slot parameter.")
            print("         The L18ER local I/O starts at slot 0.")
            print("         POINT I/O modules may be at different slot offsets.")
        else:
            print(f"\n  Found {len(modules_found)} module(s)")

        self.findings["modules"] = modules_found
        if oe2c_slot is not None:
            self.findings["oe2c_analysis"]["slot"] = oe2c_slot
            print(f"  [INFO] OE2C detected at slot {oe2c_slot}")
        else:
            print("  [WARN] No OE2C detected in scanned slots.")
            print("         Try different adapter_slot or max_slots values.")

        return oe2c_slot

    # ──────────────────────────────────────────────────
    # PHASE 2: Upload and analyze the tag list
    # ──────────────────────────────────────────────────

    def get_tag_list(self):
        """Upload the full controller tag list and identify OE2C-related tags."""
        print(f"\n{'─'*60}")
        print("  PHASE 2: Uploading controller tag list")
        print(f"{'─'*60}\n")

        try:
            result = self.comm.GetTagList()
            if result.Status != "Success":
                print(f"  [FAIL] Could not retrieve tag list: {result.Status}")
                return None

            tags = result.Value
            print(f"  [PASS] Retrieved {len(tags)} tags")

            # Categorize tags
            oe2c_tags = []
            hmi_candidates = []
            ao_candidates = []

            for tag in tags:
                name = tag.TagName.upper()
                # Find anything that looks like it's related to the OE2C
                if any(kw in name for kw in ["OE2C", "OE2", "ANALOG_OUT", "AO_", "SPEED_REF",
                                               "SPEED_CMD", "SPEED_OUT", "VFD", "DRIVE"]):
                    oe2c_tags.append(tag.TagName)

                # Find HMI speed command candidates
                if any(kw in name for kw in ["HMI", "SPEED", "SP_", "SETPOINT",
                                              "CMD", "REFERENCE", "REF"]):
                    hmi_candidates.append(tag.TagName)

                # Find module I/O tags (these follow Rockwell naming: Local:N:O or ModuleName:O)
                if ":O" in name and any(kw in name for kw in ["CH0", "CH1", "DATA", "0"]):
                    ao_candidates.append(tag.TagName)

            print(f"\n  OE2C-related tags found: {len(oe2c_tags)}")
            for t in oe2c_tags[:20]:
                print(f"    - {t}")

            print(f"\n  HMI/Speed reference candidates: {len(hmi_candidates)}")
            for t in hmi_candidates[:20]:
                print(f"    - {t}")

            print(f"\n  Analog output candidates: {len(ao_candidates)}")
            for t in ao_candidates[:20]:
                print(f"    - {t}")

            self.findings["tags"] = {
                "total_count": len(tags),
                "oe2c_related": oe2c_tags[:30],
                "hmi_candidates": hmi_candidates[:30],
                "ao_candidates": ao_candidates[:30],
                "all_tag_names": [t.TagName for t in tags]
            }

            return tags

        except Exception as e:
            print(f"  [FAIL] Exception during tag list upload: {e}")
            return None

    # ──────────────────────────────────────────────────
    # PHASE 3: Read live values from identified tags
    # ──────────────────────────────────────────────────

    def read_diagnostic_tags(self, tag_names):
        """Read a list of tags and return their live values."""
        print(f"\n{'─'*60}")
        print("  PHASE 3: Reading live tag values")
        print(f"{'─'*60}\n")

        results = {}
        for tag_name in tag_names:
            try:
                ret = self.comm.Read(tag_name)
                if ret.Status == "Success":
                    results[tag_name] = {
                        "value": ret.Value,
                        "status": "OK"
                    }
                    print(f"  {tag_name} = {ret.Value}")
                else:
                    results[tag_name] = {
                        "value": None,
                        "status": str(ret.Status)
                    }
                    print(f"  {tag_name} = ERROR ({ret.Status})")
            except Exception as e:
                results[tag_name] = {
                    "value": None,
                    "status": f"exception: {str(e)}"
                }
                print(f"  {tag_name} = EXCEPTION ({e})")

        self.findings["tags"]["live_values"] = results
        return results

    # ──────────────────────────────────────────────────
    # PHASE 4: Continuous monitoring mode
    # ──────────────────────────────────────────────────

    def monitor_tags(self, tag_names, interval=1.0, duration=30):
        """Continuously read tags at a set interval. Useful for watching response to HMI changes."""
        print(f"\n{'─'*60}")
        print(f"  MONITORING MODE — {duration}s at {interval}s intervals")
        print(f"  Tags: {', '.join(tag_names)}")
        print("  Change HMI speed now to see response")
        print(f"{'─'*60}\n")

        header = f"{'Time':>8s} | " + " | ".join(f"{t:>20s}" for t in tag_names)
        print(header)
        print("-" * len(header))

        start = time.time()
        samples = []
        while (time.time() - start) < duration:
            elapsed = time.time() - start
            row = {"time": round(elapsed, 1)}
            values = []
            for tag_name in tag_names:
                try:
                    ret = self.comm.Read(tag_name)
                    val = ret.Value if ret.Status == "Success" else "ERR"
                    row[tag_name] = val
                    values.append(f"{val:>20}" if isinstance(val, (int, float)) else f"{str(val):>20s}")
                except Exception:
                    row[tag_name] = "ERR"
                    values.append(f"{'ERR':>20s}")

            line = f"{elapsed:>7.1f}s | " + " | ".join(values)
            print(line)
            samples.append(row)
            time.sleep(interval)

        return samples

    # ──────────────────────────────────────────────────
    # PHASE 5: Analyze and diagnose
    # ──────────────────────────────────────────────────

    def analyze(self, oe2c_output_tag=None, hmi_speed_tag=None):
        """
        Analyze the collected data and produce a diagnosis.
        If tag names are provided, reads them live and interprets the values.
        """
        print(f"\n{'='*60}")
        print("  DIAGNOSTIC ANALYSIS")
        print(f"{'='*60}\n")

        if oe2c_output_tag and hmi_speed_tag:
            # Read both tags
            hmi_ret = self.comm.Read(hmi_speed_tag)
            ao_ret = self.comm.Read(oe2c_output_tag)

            hmi_val = hmi_ret.Value if hmi_ret.Status == "Success" else None
            ao_val = ao_ret.Value if ao_ret.Status == "Success" else None

            print(f"  HMI Speed Command ({hmi_speed_tag}): {hmi_val}")
            print(f"  OE2C Output Value ({oe2c_output_tag}): {ao_val}")

            self.findings["oe2c_analysis"]["hmi_tag"] = hmi_speed_tag
            self.findings["oe2c_analysis"]["hmi_value"] = hmi_val
            self.findings["oe2c_analysis"]["ao_tag"] = oe2c_output_tag
            self.findings["oe2c_analysis"]["ao_value"] = ao_val

            if hmi_val is not None and ao_val is not None:
                ao_is_num = isinstance(ao_val, (int, float)) and not isinstance(ao_val, bool)
                hmi_is_num = isinstance(hmi_val, (int, float)) and not isinstance(hmi_val, bool)
                # Basic analysis
                if ao_is_num:
                    if ao_val == 0 and hmi_val != 0:
                        diagnosis = "CASE_LOGIC_ZERO"
                        detail = ("OE2C output is 0 while HMI is commanding a nonzero speed. "
                                  "The ladder logic is not writing to this tag, or the scaling "
                                  "produces 0 for this input. Check the ladder rung in Studio 5000.")
                    elif ao_val >= 32000 and hmi_is_num and hmi_val < 50:
                        diagnosis = "CASE_C_SCALING"
                        detail = ("OE2C output is at or near maximum while HMI commands a low "
                                  "percentage. The scaling math in ladder logic is wrong — the "
                                  "HMI value is being written as a near-full-scale raw count. "
                                  "This is the most likely cause of WEG P0018 showing 100%. "
                                  "Inspect the SCP/MUL/MOV instruction in Studio 5000.")
                    elif ao_val >= 32000 and hmi_is_num and hmi_val >= 95:
                        diagnosis = "CASE_CORRECT_HIGH"
                        detail = ("Both HMI and OE2C output are at or near maximum. This is "
                                  "expected behavior when HMI is commanding full speed. "
                                  "Lower the HMI to 30% and re-read to test scaling.")
                    else:
                        # Try to determine if scaling looks reasonable
                        diagnosis = "NEEDS_INTERPRETATION"
                        detail = (f"HMI = {hmi_val}, AO = {ao_val}. Cannot automatically "
                                  f"determine if scaling is correct without knowing the "
                                  f"module's configured range (raw counts vs engineering units). "
                                  f"Compare these values manually against the expected conversion.")
                else:
                    diagnosis = "COMPLEX_TYPE"
                    detail = (f"OE2C output tag is a complex type (not a simple number). "
                              f"The tag may be a structure — expand it to find the channel "
                              f"data member. Value: {ao_val}")

                print(f"\n  DIAGNOSIS: {diagnosis}")
                print(f"  {detail}")

                self.findings["diagnosis"] = {
                    "case": diagnosis,
                    "detail": detail
                }
        else:
            print("  [INFO] No specific tags provided. Run --scan first to identify tags,")
            print("         then use --diagnose with --ao-tag and --hmi-tag arguments.")

    # ──────────────────────────────────────────────────
    # Output report
    # ──────────────────────────────────────────────────

    def save_report(self, filepath="diagnostic_report.json"):
        """Save findings to a JSON file for review or remote support."""
        parent = os.path.dirname(os.path.abspath(filepath))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.findings, f, indent=2, default=str)
        print(f"\n  [SAVED] Report written to {filepath}")

    def print_report(self):
        """Print a formatted summary report."""
        f = self.findings
        print(f"\n{'═'*60}")
        print("  PLC DIAGNOSTIC REPORT")
        print(f"  {f['timestamp']}")
        print(f"{'═'*60}")

        print("\n  NETWORK")
        print(f"    Controller IP: {f['controller_ip']}")

        ctrl = f.get("controller", {})
        print("\n  CONTROLLER")
        print(f"    Product:  {ctrl.get('product', 'unknown')}")
        print(f"    Status:   {ctrl.get('status', 'unknown')}")
        print(f"    Revision: {ctrl.get('revision', 'unknown')}")

        mods = f.get("modules", {})
        if mods:
            print(f"\n  MODULES ({len(mods)} found)")
            for slot, mod in mods.items():
                print(f"    Slot {slot}: {mod['name']}")

        oe2c = f.get("oe2c_analysis", {})
        if oe2c:
            print("\n  OE2C ANALYSIS")
            for k, v in oe2c.items():
                print(f"    {k}: {v}")

        diag = f.get("diagnosis", {})
        if diag:
            print("\n  DIAGNOSIS")
            print(f"    Case:   {diag.get('case', 'none')}")
            print(f"    Detail: {diag.get('detail', 'none')}")

        tags = f.get("tags", {})
        live = tags.get("live_values", {})
        if live:
            print("\n  LIVE TAG VALUES")
            for tag, info in live.items():
                print(f"    {tag} = {info['value']} ({info['status']})")

        print(f"\n{'═'*60}\n")


def main():
    parser = argparse.ArgumentParser(description="PLC Diagnostic Agent for CompactLogix + OE2C + WEG")
    parser.add_argument("--ip", required=True, help="CompactLogix IP address")
    parser.add_argument("--slot", type=int, default=0, help="Processor slot (default: 0)")
    parser.add_argument("--scan", action="store_true", help="Scan modules and tag list")
    parser.add_argument("--diagnose", action="store_true", help="Run full diagnostic")
    parser.add_argument("--monitor", action="store_true", help="Continuous tag monitoring")
    parser.add_argument("--ao-tag", help="OE2C output tag name (e.g. 'Local:3:O.Ch0Data')")
    parser.add_argument("--hmi-tag", help="HMI speed command tag name")
    parser.add_argument("--tags", nargs="+", help="Additional tags to read")
    parser.add_argument("--monitor-duration", type=int, default=30, help="Monitor duration in seconds")
    parser.add_argument("--report", default="diagnostic_report.json", help="Report output file")

    args = parser.parse_args()
    diag = PLCDiagnostic(args.ip, args.slot)

    if not diag.connect():
        print("\n  Cannot proceed without a connection. Check IP and network.")
        sys.exit(1)

    try:
        if args.scan:
            # Scan for modules (try local chassis first, then POINT I/O offsets)
            diag.scan_point_io(adapter_slot=0, max_slots=12)
            diag.get_tag_list()

        if args.diagnose:
            if not args.ao_tag or not args.hmi_tag:
                # Try to scan first to help identify tags
                diag.get_tag_list()
                print("\n  To run diagnosis, provide --ao-tag and --hmi-tag:")
                print("  Example: --ao-tag 'Local:3:O.Ch0Data' --hmi-tag 'HMI_Speed_SP'")
            else:
                # Read the specified tags
                tags_to_read = [args.ao_tag, args.hmi_tag]
                if args.tags:
                    tags_to_read.extend(args.tags)
                diag.read_diagnostic_tags(tags_to_read)
                diag.analyze(args.ao_tag, args.hmi_tag)

        if args.monitor:
            tags_to_monitor = []
            if args.ao_tag:
                tags_to_monitor.append(args.ao_tag)
            if args.hmi_tag:
                tags_to_monitor.append(args.hmi_tag)
            if args.tags:
                tags_to_monitor.extend(args.tags)
            if not tags_to_monitor:
                print("  [ERROR] Provide at least one tag to monitor (--ao-tag, --hmi-tag, or --tags)")
            else:
                diag.monitor_tags(tags_to_monitor, duration=args.monitor_duration)

        diag.print_report()
        diag.save_report(args.report)

    finally:
        diag.disconnect()


if __name__ == "__main__":
    main()
