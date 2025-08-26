#!/usr/bin/env python3
"""
cnf_to_bench.py — Parse CNF equations from a text file and emit a .bench (SOP form)

- Extracts blocks like:   NAME = (clause) ∧ (clause) ∧ ...
- Supports unicode ∧ ∨ ¬ and ASCII &, |, ! and words AND/OR
- Handles definitional encodings (LHS appears in its own CNF)
- Resolves dependencies between equations (e.g., S1 uses C1)
- Enumerates 2^N input patterns to derive SOP for requested outputs

CLI
---
--cnf PATH         Path to CNF text file (use '-' to read from stdin)
--inputs LIST      Comma/space separated input variables (order = minterm order)
--outputs LIST     Comma/space separated outputs to emit to .bench
--out PATH         Output .bench path (use '-' for stdout; default: out.bench)

NOTE: Runtime/memory grow as O(2^|inputs|).

python cnf_to_bench.py --cnf add5.cnf \
  --inputs "A0,A1,A2,A3,A4,B0,B1,B2,B3,B4,Cin" \
  --outputs "S0,S1,S2,S3,S4,Cout" \
  --out out_5adder.bench
  
python cnf_to_bench.py --cnf add5.cnf  --inputs "A0,A1,A2,A3,A4,B0,B1,B2,B3,B4,Cin" --outputs "S0,S1,S2,S3,S4,Cout" --out out_5adder.bench

# Read CNF from stdin and print bench to stdout:
cat add2.cnf | python cnf_to_bench.py --cnf - \
  --inputs "A0,A1,B0,B1,Cin" --outputs "S0,S1,Cout" --out -

"""

import argparse
import itertools
import re
import sys
from typing import Dict, List, Tuple, Set

Literal = Tuple[str, bool]   # (var, is_neg)
Clause  = List[Literal]      # OR of literals
CNF     = List[Clause]       # AND of clauses


# ---------- CLI helpers ----------
def parse_name_list(s: str) -> List[str]:
    # accept comma or whitespace separated
    toks = [t for t in re.split(r"[,\s]+", s.strip()) if t]
    if not toks:
        raise ValueError("Empty variable list.")
    # sanity: identifiers only
    bad = [t for t in toks if not re.match(r"^[A-Za-z_]\w*$", t)]
    if bad:
        raise ValueError(f"Bad names in list: {', '.join(bad)}")
    return toks


# ---------- Normalization & parsing ----------
def normalize_ops(s: str) -> str:
    """Normalize logical symbols but PRESERVE line breaks."""
    s = (s.replace("∧", "&")
           .replace("∨", "|")
           .replace("¬", "!")
           .replace("’", "'")
           .replace("～", "!")
           .replace("AND", "&")
           .replace("OR",  "|"))
    s = s.replace("\u00A0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    return s


def extract_equations_from_text(text: str) -> Dict[str, str]:
    """
    Find all segments of the form:
        NAME = <CNF...>
    capturing the RHS up to the next NAME '=' line (or EOF).
    """
    t = normalize_ops(text)
    pattern = re.compile(r"(?ms)^\s*([A-Za-z_]\w*)\s*=\s*(.+?)(?=^\s*[A-Za-z_]\w*\s*=|\Z)")
    eqs: Dict[str, str] = {}
    for m in pattern.finditer(t):
        lhs = m.group(1)
        rhs = m.group(2).strip().rstrip(" .;")
        eqs[lhs] = rhs
    if not eqs:
        raise ValueError("No equations of the form NAME = ... were found in the CNF text.")
    return eqs


def parse_cnf(rhs: str) -> CNF:
    """
    Parse CNF: (clause) & (clause) & ...
    Each (clause) is 'lit | lit | ...' where '!' negates a variable name.
    """
    s = normalize_ops(rhs).strip()
    clauses: CNF = []
    i, n = 0, len(s)

    def skip_ws(k: int) -> int:
        while k < n and s[k].isspace():
            k += 1
        return k

    i = skip_ws(i)
    parsed_any = False
    while i < n:
        i = skip_ws(i)
        if i >= n:
            break
        if s[i] != '(':
            if parsed_any:
                break
            # allow single clause without parentheses
            if '(' not in s:
                inner = s
                group_end = n
            else:
                next_paren = s.find('(', i)
                if next_paren == -1:
                    break
                i = next_paren
                if i >= n or s[i] != '(':
                    break
        depth = 0
        start = i
        while i < n:
            ch = s[i]
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if depth == 0:
                    i += 1
                    break
            i += 1
        if depth != 0:
            raise ValueError("Unbalanced parentheses in CNF.")
        group = s[start:i]
        inner = group[1:-1].strip()

        lits_raw = [tok.strip() for tok in inner.split('|')]
        clause: Clause = []
        for lit in lits_raw:
            if not lit:
                continue
            neg = False
            while lit.startswith('!'):
                neg = not neg
                lit = lit[1:].strip()
            if not re.match(r'^[A-Za-z_]\w*$', lit):
                raise ValueError(f"Bad literal token: '{lit}' in clause '{inner}'")
            clause.append((lit, neg))
        if not clause:
            raise ValueError("Empty clause encountered.")
        clauses.append(clause)
        parsed_any = True

        i = skip_ws(i)
        if i < n and s[i] == '&':
            i += 1
        else:
            break

    if not clauses:
        raise ValueError("No clauses parsed from RHS.")
    return clauses


def vars_in_cnf(cnf: CNF) -> Set[str]:
    return {v for clause in cnf for (v, _) in clause}


# ---------- CNF evaluation ----------
def eval_clause(clause: Clause, asg: Dict[str, int]) -> bool:
    for v, is_neg in clause:
        if v not in asg:
            raise KeyError(f"Variable '{v}' missing in assignment")
        val = asg[v]
        if is_neg:
            val = 1 - val
        if val == 1:
            return True
    return False


def eval_cnf(cnf: CNF, asg: Dict[str, int]) -> bool:
    return all(eval_clause(c, asg) for c in cnf)


# ---------- Derivation with dependencies ----------
def topo_order_equations(cnfs: Dict[str, CNF], input_vars: List[str]) -> List[str]:
    """
    Topological order of LHS variables based on RHS references to other LHS vars.
    Self-reference is ignored.
    """
    inputs = set(input_vars)
    lhs_vars = set(cnfs.keys())
    deps: Dict[str, Set[str]] = {v: set() for v in lhs_vars}

    for v, cnf in cnfs.items():
        for sym in vars_in_cnf(cnf):
            if sym == v:
                continue
            if sym in lhs_vars:
                deps[v].add(sym)
            elif sym not in inputs:
                raise ValueError(
                    f"Symbol '{sym}' used in equation for '{v}' is not an input and has no defining equation."
                )

    indeg = {v: 0 for v in lhs_vars}
    for v in lhs_vars:
        for d in deps[v]:
            indeg[v] += 1
    queue = [v for v in lhs_vars if indeg[v] == 0]
    order: List[str] = []
    while queue:
        u = queue.pop()
        order.append(u)
        for w in lhs_vars:
            if u in deps[w]:
                indeg[w] -= 1
                if indeg[w] == 0:
                    queue.append(w)

    if len(order) != len(lhs_vars):
        raise ValueError("Cyclic dependency among equations (excluding self-references).")
    return order


def derive_on_set_for_var(
    var: str,
    cnf: CNF,
    input_vars: List[str],
    value_oracle: Dict[str, Dict[Tuple[int, ...], int]]
) -> List[Tuple[int, ...]]:
    """
    Compute ON-set for 'var' as a function of base inputs.
    value_oracle maps any dependent LHS symbols to their truth tables over inputs.
    """
    on_set: List[Tuple[int, ...]] = []
    cnf_syms = vars_in_cnf(cnf)
    deps = [s for s in cnf_syms if s != var and s in value_oracle]

    for bits in itertools.product([0, 1], repeat=len(input_vars)):
        asg = {v: b for v, b in zip(input_vars, bits)}
        for d in deps:
            asg[d] = value_oracle[d][bits]

        if var in cnf_syms:
            asg0 = dict(asg); asg0[var] = 0
            asg1 = dict(asg); asg1[var] = 1
            sat0 = eval_cnf(cnf, asg0)
            sat1 = eval_cnf(cnf, asg1)
            if sat0 and not sat1:
                pass
            elif sat1 and not sat0:
                on_set.append(bits)
            elif sat0 and sat1:
                raise ValueError(f"Ambiguous CNF for '{var}' at inputs {asg}: both 0 and 1 satisfy.")
            else:
                raise ValueError(f"Inconsistent CNF for '{var}' at inputs {asg}: neither value satisfies.")
        else:
            val = 1 if eval_cnf(cnf, asg) else 0
            if val == 1:
                on_set.append(bits)

    return on_set


# ---------- Emit .bench (SOP) ----------
def emit_bench(
    input_vars: List[str],
    output_vars: List[str],
    on_sets: Dict[str, List[Tuple[int, ...]]]
) -> str:
    lines: List[str] = []
    for v in input_vars:
        lines.append(f"INPUT({v})")
    for v in output_vars:
        lines.append(f"OUTPUT({v})")
    lines.append("")

    # NOT wires for all inputs
    notw = {v: f"n_not_{v}" for v in input_vars}
    for v in input_vars:
        lines.append(f"{notw[v]} = NOT({v})")
    lines.append("")

    # Constants via first input
    base = input_vars[0]
    lines.append(f"CONST0 = AND({base}, {notw[base]})")
    lines.append(f"CONST1 = OR({base}, {notw[base]})")
    lines.append("")

    for out in output_vars:
        on_mins = on_sets[out]
        if len(on_mins) == 0:
            lines.append(f"{out} = BUF(CONST0)")
            lines.append("")
            continue
        if len(on_mins) == (1 << len(input_vars)):
            lines.append(f"{out} = BUF(CONST1)")
            lines.append("")
            continue

        prod_terms = []
        for i, bits in enumerate(on_mins):
            terms = [ (v if b else notw[v]) for v, b in zip(input_vars, bits) ]
            if len(terms) == 1:
                prod_terms.append(terms[0])
            else:
                pname = f"p_{out}_{i}"
                lines.append(f"{pname} = AND({', '.join(terms)})")
                prod_terms.append(pname)

        if len(prod_terms) == 1:
            lines.append(f"{out} = BUF({prod_terms[0]})")
        else:
            lines.append(f"{out} = OR({', '.join(prod_terms)})")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


# ---------- Main ----------
def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Convert CNF equations to .bench SOP.")
    p.add_argument("--cnf", required=True,
                   help="Path to CNF text file containing lines like 'NAME = (..)&(..) ...'. Use '-' for stdin.")
    p.add_argument("--inputs", required=True,
                   help="Comma/space separated input variable names (order matters for minterms).")
    p.add_argument("--outputs", required=True,
                   help="Comma/space separated output variable names to emit.")
    p.add_argument("--out", default="out.bench",
                   help="Output .bench path (use '-' for stdout). Default: out.bench")
    ns = p.parse_args(argv)

    # Read CNF text
    if ns.cnf == "-":
        cnf_text = sys.stdin.read()
    else:
        with open(ns.cnf, "r", encoding="utf-8") as f:
            cnf_text = f.read()

    input_vars  = parse_name_list(ns.inputs)
    output_vars = parse_name_list(ns.outputs)

    # 1) Extract equations
    raw_eqs = extract_equations_from_text(cnf_text)   # {lhs: rhs_str}
    print("Found equations:", ", ".join(raw_eqs.keys()), file=sys.stderr)

    # 2) Parse to CNF
    cnfs: Dict[str, CNF] = {lhs: parse_cnf(rhs) for lhs, rhs in raw_eqs.items()}

    # 3) Topo order of deps between LHS vars
    order = topo_order_equations(cnfs, input_vars)

    # 4) Derive ON-sets for all LHS vars in order
    oracle: Dict[str, Dict[Tuple[int, ...], int]] = {}
    all_on_sets: Dict[str, List[Tuple[int, ...]]] = {}
    all_patterns = list(itertools.product([0, 1], repeat=len(input_vars)))  # used to make oracles total
    for lhs in order:
        on_set = derive_on_set_for_var(lhs, cnfs[lhs], input_vars, oracle)
        all_on_sets[lhs] = on_set
        # Build total truth table for dependents
        table = {bits: 0 for bits in all_patterns}
        table.update({bits: 1 for bits in on_set})
        oracle[lhs] = table

    # 5) Ensure all requested outputs are defined
    missing = [o for o in output_vars if o not in all_on_sets]
    if missing:
        raise ValueError(f"Missing CNF equations for outputs: {missing}")

    # 6) Emit bench
    bench = emit_bench(input_vars, output_vars, all_on_sets)

    if ns.out == "-":
        sys.stdout.write(bench)
    else:
        with open(ns.out, "w", encoding="utf-8") as f:
            f.write(bench)
        print(f"Wrote {ns.out}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
