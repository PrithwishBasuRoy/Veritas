#!/usr/bin/env python3
"""
bench2verilog.py — Convert a combinational .bench netlist into structural Verilog.

Supported .bench syntax (case-insensitive gate names):
  - INPUT(name)
  - OUTPUT(name)
  - name = OP(arg1, arg2, ...)
    where OP ∈ {AND, OR, NAND, NOR, XOR, XNOR, NOT, BUF, BUFF}
  - (Optional) LUT form from yosys-abc:  name = LUT 0xK (a,b,...)  # hex truth table
    Use --allow-lut to expand LUTs into SOP expressions automatically.

Not supported: sequential elements (e.g., DFF) — this script targets *combinational* netlists.

Usage
-----
python bench2verilog.py --bench path/to/netlist.bench --out path/to/netlist.v \
    [--module MyTop] [--allow-lut]

If --out is omitted, writes alongside the input with .v extension.
"""

from __future__ import annotations
import argparse
import os
import re
import sys
from typing import Dict, List, Tuple, Set

Gate = Tuple[str, List[str]]  # (op, args)


def parse_bench(path: str, allow_lut: bool = False) -> Tuple[Set[str], Set[str], Dict[str, Gate]]:
    """
    Parse a .bench file.
    Returns: (inputs, outputs, assigns) where assigns maps net -> (op, args)
    """
    inputs: Set[str] = set()
    outputs: Set[str] = set()
    assigns: Dict[str, Gate] = {}

    # Patterns
    rx_input  = re.compile(r"^\s*INPUT\s*\(\s*([A-Za-z_]\w*)\s*\)\s*$", re.I)
    rx_output = re.compile(r"^\s*OUTPUT\s*\(\s*([A-Za-z_]\w*)\s*\)\s*$", re.I)
    # e.g.  out = OP(a,b,c)
    rx_gate   = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*([A-Za-z_]\w*)\s*\(\s*([^\)]*)\s*\)\s*$")
    # e.g.  out = LUT 0x1f (a,b,c)
    rx_lut    = re.compile(r"^\s*([A-Za-z_]\w*)\s*=\s*LUT\s+([^\s\(\)]+)\s*\(\s*([^\)]*)\s*\)\s*$", re.I)

    with open(path, "r", encoding="utf-8") as f:
        for ln, raw in enumerate(f, 1):
            line = raw.split("#", 1)[0].strip()  # strip comments and whitespace
            if not line:
                continue

            m = rx_input.match(line)
            if m:
                name = m.group(1)
                if name in inputs:
                    print(f"[warn] duplicate INPUT '{name}' (line {ln})", file=sys.stderr)
                inputs.add(name)
                continue

            m = rx_output.match(line)
            if m:
                name = m.group(1)
                outputs.add(name)
                continue

            m = rx_lut.match(line)
            if m:
                if not allow_lut:
                    raise ValueError(
                        f"Found LUT on line {ln} but --allow-lut not set.\n"
                        f"Line: {raw.strip()}\n"
                        f"Tip: re-run with --allow-lut or re-synthesize without LUTs."
                    )
                dest, hexcode, argstr = m.groups()
                args = [t.strip() for t in argstr.split(",") if t.strip()]
                assigns[dest] = ("LUT:" + hexcode, args)
                continue

            m = rx_gate.match(line)
            if m:
                dest, op, argstr = m.groups()
                args = [t.strip() for t in argstr.split(",") if t.strip()]
                op_up = op.upper()
                if op_up == "BUFF":
                    op_up = "BUF"
                # sanity checks
                if op_up in ("NOT", "BUF") and len(args) != 1:
                    raise ValueError(f"Gate '{op_up}' on line {ln} must have exactly 1 input: {raw.strip()}")
                if op_up in ("AND","OR","NAND","NOR","XOR","XNOR") and len(args) < 2:
                    raise ValueError(f"Gate '{op_up}' on line {ln} must have ≥2 inputs: {raw.strip()}")
                assigns[dest] = (op_up, args)
                continue

            raise ValueError(f"Unrecognized .bench line {ln}: {raw.strip()}")

    # Sanity: outputs should be declared, even if later driven by assign
    undeclared_assigned = set(assigns.keys()) - inputs - outputs
    # These are internal wires; fine. We'll declare them as wires in Verilog.
    # But warn if an INPUT is also assigned.
    illegal_drives = set(assigns.keys()) & inputs
    if illegal_drives:
        raise ValueError(f"These nets are declared INPUT but also driven by gates: {sorted(illegal_drives)}")

    return inputs, outputs, assigns


def expr_for_gate(op: str, args: List[str]) -> str:
    """Return a Verilog expression string for a given gate op/args (no semicolon)."""
    if op == "BUF":
        return f"{args[0]}"
    if op == "NOT":
        return f"~({args[0]})"
    join = None
    inv  = None
    if op == "AND":
        join, inv = " & ", ""
    elif op == "NAND":
        join, inv = " & ", "~"
    elif op == "OR":
        join, inv = " | ", ""
    elif op == "NOR":
        join, inv = " | ", "~"
    elif op == "XOR":
        join, inv = " ^ ", ""
    elif op == "XNOR":
        join, inv = " ^ ", "~"
    else:
        raise KeyError(op)
    inner = "(" + join.join(args) + ")"
    return (inv + inner) if inv else inner


def sop_expr_from_lut(hexcode: str, inputs: List[str]) -> str:
    """
    Expand a LUT constant into a Verilog SOP expression over 'inputs'.
    hexcode may be '0x..' or decimal. LSB corresponds to inputs pattern 0..0.
    """
    # parse code
    code = int(hexcode, 0)
    n = len(inputs)
    if n == 0:
        return "1'b0" if code == 0 else "1'b1"
    terms: List[str] = []
    for i in range(1 << n):
        bit = (code >> i) & 1
        if bit == 0:
            continue
        # build minterm for pattern i
        lits = []
        for k, name in enumerate(inputs):
            val = (i >> k) & 1  # LSB = inputs[0]
            lits.append(name if val == 1 else f"~{name}")
        if len(lits) == 1:
            terms.append(lits[0])
        else:
            terms.append("(" + " & ".join(lits) + ")")
    if not terms:
        return "1'b0"
    return " | ".join(terms)


def write_verilog(
    out_path: str,
    module_name: str,
    inputs: Set[str],
    outputs: Set[str],
    assigns: Dict[str, Gate],
    allow_lut: bool = False,
) -> None:
    # Determine internal wires: driven nets that are not ports
    driven = set(assigns.keys())
    ports_in  = sorted(inputs)
    ports_out = sorted(outputs)
    internals = sorted(driven - inputs - outputs)
    module_name = module_name.replace("-","_")


    with (open(out_path, "w", encoding="utf-8") if out_path != "-" else sys.stdout) as f:
        w = f.write
        w("// Generated by bench2verilog.py\n")
        w(f"module {module_name}(\n")
        # Port list: inputs then outputs
        port_list = ports_in + ports_out
        w("    " + ", ".join(port_list) + "\n")
        w(");\n\n")
        # Declarations
        if ports_in:
            w("  input  " + ", ".join(ports_in) + ";\n")
        if ports_out:
            w("  output " + ", ".join(ports_out) + ";\n")
        if internals:
            w("  wire   " + ", ".join(internals) + ";\n")
        w("\n")

        # Continuous assignments
        for dest in sorted(assigns.keys()):
            op, args = assigns[dest]
            if op.startswith("LUT:"):
                hexcode = op.split(":", 1)[1]
                if not allow_lut:
                    raise AssertionError("Internal error: LUT present but allow_lut is False.")
                expr = sop_expr_from_lut(hexcode, args)
            else:
                expr = expr_for_gate(op, args)
            w(f"  assign {dest} = {expr};\n")
        w("\nendmodule\n")


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Convert a combinational .bench netlist to Verilog.")
    ap.add_argument("--bench", required=True, help="Path to input .bench file.")
    ap.add_argument("--out", default=None, help="Path to output .v file (default: input basename + .v). Use '-' for stdout.")
    ap.add_argument("--module", default=None, help="Verilog module name (default: input basename without extension).")
    ap.add_argument("--allow-lut", action="store_true",
                    help="Allow 'LUT <hex>' nodes and expand them to SOP expressions.")
    ns = ap.parse_args(argv)

    in_path = ns.bench
    if not os.path.isfile(in_path):
        print(f"error: file not found: {in_path}", file=sys.stderr)
        return 2

    modname = ns.module or re.sub(r"\.[^.]*$", "", os.path.basename(in_path))
    out_path = ns.out or (re.sub(r"\.[^.]*$", "", in_path) + ".v")

    try:
        inputs, outputs, assigns = parse_bench(in_path, allow_lut=ns.allow_lut)
    except Exception as e:
        print(f"error while parsing .bench: {e}", file=sys.stderr)
        return 2

    # Guard against sequential or unknown ops already in parse (would raise)
    try:
        write_verilog(out_path, modname, inputs, outputs, assigns, allow_lut=ns.allow_lut)
    except Exception as e:
        print(f"error while writing verilog: {e}", file=sys.stderr)
        return 2

    if out_path != "-":
        print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

