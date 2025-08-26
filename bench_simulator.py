#!/usr/bin/env python3
"""
bench_sim.py — simulate a combinational .bench netlist

Supported syntax (case-insensitive keywords):
  INPUT(X)
  OUTPUT(Y)
  N = NOT(A)
  N = BUF(A)
  N = AND(A, B, C, ...)
  N = OR(A, B, C, ...)
  (also supported if present: NAND, NOR, XOR, XNOR)

Usage examples
--------------
# Single vector:
python bench_sim.py --bench out.bench --assign A=1 --assign B=0 --assign Cin=1

# Truth table for all inputs (order controls row ordering):
python bench_sim.py --bench out.bench --table --inputs A,B,Cin

# Evaluate many vectors from CSV (header must contain input names):
python bench_sim.py --bench out.bench --csv vectors.csv

# Dump truth table to CSV:
python bench_sim.py --bench out.bench --table --inputs A,B,Cin --save-csv tt.csv
"""
import argparse
import csv
import re
from collections import defaultdict, deque
from typing import Dict, List

# -------------------- Core circuit model --------------------
class BenchCircuit:
    def __init__(self, inputs: List[str], outputs: List[str], gates: Dict[str, tuple]):
        self.inputs = inputs
        self.outputs = outputs
        self.gates = gates  # name -> (OP, [fanins])
        self.order = self._topo_order()

    @staticmethod
    def from_file(path: str) -> "BenchCircuit":
        with open(path, "r") as f:
            text = f.read()
        return BenchCircuit.parse(text)

    @staticmethod
    def parse(text: str) -> "BenchCircuit":
        inputs, outputs, gates = [], [], {}
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue

            # INPUT(name)
            if line.upper().startswith("INPUT("):
                m = re.match(r"INPUT\(\s*([A-Za-z_]\w*)\s*\)\s*$", line, flags=re.I)
                if not m:
                    raise ValueError(f"Bad INPUT line: {line}")
                inputs.append(m.group(1))
                continue

            # OUTPUT(name)
            if line.upper().startswith("OUTPUT("):
                m = re.match(r"OUTPUT\(\s*([A-Za-z_]\w*)\s*\)\s*$", line, flags=re.I)
                if not m:
                    raise ValueError(f"Bad OUTPUT line: {line}")
                outputs.append(m.group(1))
                continue

            # name = OP(arg1, arg2, ...)
            m = re.match(
                r"([A-Za-z_]\w*)\s*=\s*([A-Za-z_]\w*)\s*\(\s*(.*?)\s*\)\s*$",
                line,
            )
            if not m:
                raise ValueError(f"Bad gate line: {line}")
            name, op, args = m.groups()
            args_list = [a.strip() for a in args.split(",")] if args else []
            gates[name] = (op.upper(), args_list)

        return BenchCircuit(inputs, outputs, gates)

    def _topo_order(self) -> List[str]:
        indeg = defaultdict(int)
        adj = defaultdict(list)
        nodes = set(self.inputs) | set(self.gates.keys())

        for dst, (_, srcs) in self.gates.items():
            for s in srcs:
                adj[s].append(dst)
                indeg[dst] += 1
                nodes.add(s)

        q = deque([n for n in nodes if indeg[n] == 0])
        order = []
        while q:
            u = q.popleft()
            order.append(u)
            for v in adj[u]:
                indeg[v] -= 1
                if indeg[v] == 0:
                    q.append(v)

        missing = [n for n in self.gates.keys() if n not in order]
        if missing:
            raise ValueError(f"Cycle detected or undefined refs: {missing}")
        return order

    @staticmethod
    def _gate_eval(op: str, vals: List[int]) -> int:
        op = op.upper()
        if op == "NOT":
            if len(vals) != 1:
                raise ValueError("NOT expects 1 input")
            return 1 - vals[0]
        if op == "BUF":
            if len(vals) != 1:
                raise ValueError("BUF expects 1 input")
            return vals[0]
        if op == "AND":
            r = 1
            for v in vals:
                r &= v
            return r
        if op == "OR":
            r = 0
            for v in vals:
                r |= v
            return r
        if op == "NAND":
            return 1 - BenchCircuit._gate_eval("AND", vals)
        if op == "NOR":
            return 1 - BenchCircuit._gate_eval("OR", vals)
        if op == "XOR":
            r = 0
            for v in vals:
                r ^= v
            return r
        if op == "XNOR":
            return 1 - BenchCircuit._gate_eval("XOR", vals)
        raise ValueError(f"Unknown gate type: {op}")

    def simulate_once(self, assignment: Dict[str, int]) -> Dict[str, int]:
        """assignment provides values for all INPUT() signals (0/1)."""
        values: Dict[str, int] = {}
        for v in self.inputs:
            if v not in assignment:
                raise KeyError(f"Missing input '{v}' in assignment")
            values[v] = int(assignment[v]) & 1

        for node in self.order:
            if node in self.inputs:
                continue
            if node not in self.gates:
                continue
            op, srcs = self.gates[node]
            vals = [values[s] for s in srcs]
            values[node] = self._gate_eval(op, vals)

        return {o: values[o] for o in self.outputs}

# -------------------- CLI helpers --------------------
def parse_assigns(pairs: List[str]) -> Dict[str, int]:
    out = {}
    for p in pairs:
        if "=" not in p:
            raise ValueError(f"Bad --assign '{p}', use NAME=0/1")
        k, v = p.split("=", 1)
        k = k.strip()
        v = v.strip()
        if v not in ("0", "1"):
            raise ValueError(f"Assignment for {k} must be 0 or 1, got '{v}'")
        out[k] = int(v)
    return out

def truth_table(circ: BenchCircuit, input_order: List[str]):
    if not input_order:
        input_order = circ.inputs[:]
    # ensure order correctness
    for v in input_order:
        if v not in circ.inputs:
            raise ValueError(f"'{v}' is not an INPUT() of this circuit")

    header = input_order + circ.outputs
    rows = []
    # Iterate in binary counting order
    n = len(input_order)
    for i in range(1 << n):
        vec = {input_order[j]: ((i >> (n - 1 - j)) & 1) for j in range(n)}
        outs = circ.simulate_once(vec)
        rows.append([*(vec[v] for v in input_order), *(outs[o] for o in circ.outputs)])
    return header, rows

def main():
    ap = argparse.ArgumentParser(description="Simulate a .bench netlist")
    ap.add_argument("--bench", required=True, help="Path to .bench file")
    ap.add_argument("--assign", action="append", default=[],
                    help="Input assignment NAME=0/1 (repeatable)")
    ap.add_argument("--table", action="store_true",
                    help="Print full truth table for inputs")
    ap.add_argument("--inputs", type=str, default="",
                    help="Comma list to choose input order for --table")
    ap.add_argument("--csv", type=str, default="",
                    help="CSV file with input vectors (header must include all INPUT() names)")
    ap.add_argument("--save-csv", type=str, default="",
                    help="If set with --table, save truth table to this CSV file")
    args = ap.parse_args()

    circ = BenchCircuit.from_file(args.bench)

    # Mode 1: CSV batch
    if args.csv:
        with open(args.csv, newline="") as f:
            reader = csv.DictReader(f)
            field_set = set(reader.fieldnames or [])
            miss = [v for v in circ.inputs if v not in field_set]
            if miss:
                raise SystemExit(f"CSV missing input columns: {miss}")
            writer = csv.DictWriter(
                f=__import__("sys").stdout,
                fieldnames=(reader.fieldnames + circ.outputs),
            )
            writer.writeheader()
            for row in reader:
                asg = {v: int(row[v]) for v in circ.inputs}
                outs = circ.simulate_once(asg)
                row.update({k: outs[k] for k in circ.outputs})
                writer.writerow(row)
        return

    # Mode 2: Truth table
    if args.table:
        order = [x.strip() for x in args.inputs.split(",")] if args.inputs else []
        header, rows = truth_table(circ, order)
        if args.save_csv:
            with open(args.save_csv, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(header)
                w.writerows(rows)
        # Print to stdout
        print(" ".join(f"{h:>5}" for h in header))
        for r in rows:
            print(" ".join(f"{x:>5}" for x in r))
        return

    # Mode 3: Single assignment
    assigns = parse_assigns(args.assign)
    missing = [v for v in circ.inputs if v not in assigns]
    if missing:
        raise SystemExit(
            f"Missing input assignments for: {missing}\n"
            f"Provide all with --assign NAME=0/1 (repeat per input)."
        )
    outs = circ.simulate_once(assigns)
    print("Inputs:", ", ".join(f"{k}={assigns[k]}" for k in circ.inputs))
    print("Outputs:", ", ".join(f"{k}={outs[k]}" for k in circ.outputs))


if __name__ == "__main__":
    main()
