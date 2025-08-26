#!/usr/bin/env python3
"""
cli.py — parse design/type args and dispatch.

Usage examples
--------------
python cli.py --key sk-... --design adder --type 4-bit
python cli.py --design subtractor --type 2-bit
python cli.py --design multiplier --type 3-bit
python cli.py --design decoder --type 3x8
python cli.py --design multiplexer --type 16x1
"""

from __future__ import annotations
import argparse
import os
import re
import sys
from typing import Dict, List
from openai import OpenAI
import logging
#import os
import time

# -----------------------------
# Allowed options (authoritative)
# -----------------------------
ALLOWED: Dict[str, List[str]] = {
    "adder":       ["1-bit", "2-bit", "3-bit", "4-bit", "5-bit"],
    "subtractor":  ["1-bit", "2-bit", "3-bit", "4-bit", "5-bit"],
    "multiplier":  ["1-bit", "2-bit", "3-bit"],
    "decoder":     ["1x2", "2x4", "3x8", "4x16", "5x32"],
    "multiplexer": ["2x1", "4x1", "8x1", "16x1", "32x1"],
}

# -----------------------------
# Normalizers (tolerant input)
# -----------------------------
BIT_RX = re.compile(r"^\s*(\d+)\s*-?\s*bit\s*$", re.I)     # e.g. "4-bit", "4 bit", "4Bit"
X_RX   = re.compile(r"^\s*(\d+)\s*[xX]\s*(\d+)\s*$")       # e.g. "3x8", "3 X 8"

def normalize_design(s: str) -> str:
    s = s.strip().lower()
    # allow common aliases
    aliases = {
        "mux": "multiplexer",
        "decoder": "decoder",
        "dec": "decoder",
        "sub": "subtractor",
        "subtractor": "subtractor",
        "add": "adder",
        "adder": "adder",
        "mul": "multiplier",
        "mult": "multiplier",
        "multiplier": "multiplier",
    }
    if s in aliases:
        return aliases[s]
    raise ValueError(f"Unknown design '{s}'. Allowed: {', '.join(ALLOWED.keys())}")

def normalize_type(design: str, t: str) -> str:
    t = t.strip()
    if design in ("adder", "subtractor", "multiplier"):
        m = BIT_RX.match(t)
        if not m:
            raise ValueError(f"Type '{t}' must look like 'N-bit' for {design}.")
        norm = f"{int(m.group(1))}-bit"
    else:
        m = X_RX.match(t)
        if not m:
            raise ValueError(f"Type '{t}' must look like 'NxM' for {design}.")
        n, m2 = int(m.group(1)), int(m.group(2))
        norm = f"{n}x{m2}"
    # Validate against the whitelist
    allowed = ALLOWED[design]
    if norm not in allowed:
        raise ValueError(f"Type '{norm}' is not valid for {design}. Allowed: {', '.join(allowed)}")
    return norm

# -----------------------------
# Dispatch stubs (plug your logic here)
# -----------------------------
def run_adder(typ, client) :
    # bit_str like "1-bit", "2-bit", ...
    print(f"[adder] type={typ}")
    # TODO: implement CNF/Verilog/etc.
    # print(generate_adder_cnf(bitwidth))
    reply = ""
    if typ == "1-bit" :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
    
    
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 1-bit full adder. Assume inputs A, B, Cin and outputs S (sum) and Cout (carry-out). Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the equations for S and Cout "}
        ]
    
    
        )
        
        last_reply = response.choices[0].message.content
        reply = last_reply
        
        
    elif typ == "2-bit" :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
    
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 1-bit full adder. Assume inputs A, B, Cin and outputs S (sum) and Cout (carry-out). Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the equations for S and Cout "}
        ]
    
    
        )
        
        last_reply = response.choices[0].message.content
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1-bit adder, construct a 2-bit adder. The equation of 1-bit adder is :"+last_reply+". Just return the CNF equations."}
        ]
        )
        last_reply_2 = response.choices[0].message.content
        reply = last_reply_2
    else :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
    
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a "+typ+" full adder. Assume inputs A, B, Cin and outputs S (sum) and Cout (carry-out). Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the equations for S and Cout "}
        ]
    
    
        )
        
        last_reply = response.choices[0].message.content
        print(last_reply)
        print("=================================")
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1-bit adder, construct a 2-bit adder. The equation of 1-bit adder is :"+last_reply+". Just return the CNF equations."}
        ]
        )
        
        last_reply_2 = response.choices[0].message.content
        print(last_reply_2)
        print("=================================")
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1-bit adder: "+last_reply+" and the equation of a 2-bit adder: "+last_reply_2+". Construct a "+typ+" adder. Just return the CNF equations."}
        ]
        )
        
        last_reply_3 = response.choices[0].message.content
        print(last_reply_3)
        print("=================================")
        reply = last_reply_3
    return reply


def run_subtractor(typ, client) :
    print(f"[subtractor] type={typ}")
    
    reply = ""
    if typ == "1-bit" :
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a "+typ+" full subtractor. Assume inputs A, B, Din and outputs S (difference) and Dout (borrow-out). Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the equations for S and Dout "}
        ]
        )
        
        last_reply = response.choices[0].message.content
        print(last_reply)
        reply = last_reply

    
    elif typ == "2-bit" :

        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 1-bit full subtractor. Assume inputs A, B, Din and outputs S (difference) and Dout (borrow-out). Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the equations for S and Dout "}
        ]
        )
        
        last_reply = response.choices[0].message.content
        print(last_reply)
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1-bit subtractor, construct a "+typ+" subtractor. The equation of 1-bit subtractor is :"+last_reply+". Just return the CNF equations for S0, S1, D0, D1."}
        ]
        )
        
        last_reply_2 = response.choices[0].message.content
        print(last_reply_2)
        reply = last_reply_2
        
    else :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 1-bit full subtractor. Assume inputs A, B, Din and outputs S (difference) and Dout (borrow-out). Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the equations for S and Dout "}
        ]
        )
        
        last_reply = response.choices[0].message.content
        print(last_reply)
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1-bit subtractor, construct a 2-bit subtractor. The equation of 1-bit subtractor is :"+last_reply+". Just return the CNF equations for S0, S1, D0, D1."}
        ]
        )
        
        last_reply_2 = response.choices[0].message.content
        print(last_reply_2)
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1-bit subtractor: "+last_reply+" and the equation of a 2-bit subtractor: "+last_reply_2+". Construct a "+typ+" subtractor. Just return the CNF equations."}
        ]
        )
        
        last_reply_3 = response.choices[0].message.content
        print(last_reply_3)
        reply = last_reply_3
    return reply
        
    

def run_multiplier(typ, client) :
    print(f"[multiplier] type={typ}")

    reply = ""    
    if typ == "1-bit" :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a "+typ+" multiplier. Assume input A, B and output Y0. Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the CNF equations for all the outputs. Example 'Y0 = ... '"}
        ]
        )
    
        last_reply = response.choices[0].message.content
        reply = last_reply
        
    elif typ == "2-bit" :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 1-bit multiplier. Assume input A, B and output Y0. Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the CNF equations for all the outputs. Example 'Y0 = ... '"}
        ]
        )
    
        last_reply = response.choices[0].message.content
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1-bit multiplier, construct a "+typ+" multiplier. The equation of 1-bit multiplier is :"+last_reply+". Split the equations in product and carry format. Just return the CNF equations for all the outputs in the form <output> = <equation>."}
        ]
        )

        last_reply_2 = response.choices[0].message.content
        print(last_reply_2)
        
        reply = last_reply_2
    
    else :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 1-bit multiplier. Assume input A, B and output Y0. Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the CNF equations for all the outputs. Example 'Y0 = ... '"}
        ]
        )
    
        last_reply = response.choices[0].message.content
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1-bit multiplier, construct a 2-bit multiplier. The equation of 1-bit multiplier is :"+last_reply+". Split the equations in product and carry format. Just return the CNF equations for all the outputs in the form <output> = <equation>."}
        ]
        )

        last_reply_2 = response.choices[0].message.content
        print(last_reply_2)
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1-bit multiplier: "+last_reply+" and the equation of a 2-bit multiplier: "+last_reply_2+". Construct a "+typ+" multiplier. Split the equations in product and carry format. Just return the CNF equation for all outputs in the form <output> = <equation>."}
        ]
        )
        last_reply_3 = response.choices[0].message.content
        print(last_reply_3)
        reply = last_reply_3
    return reply

def run_decoder(typ, client) :
    print(f"[decoder] type={typ}")

    reply = ""
    if typ == "1x2" :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 1x2 decoder. Assume input A and output Y1,Y2. Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the CNF equations for all the outputs. Example 'Y1 = ... <empty line> Y2 = ...'"}
        ]
        )
        last_reply = response.choices[0].message.content
        reply = last_reply
        
    elif typ == "2x4" :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 1x2 decoder. Assume input A and output Y1,Y2. Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the CNF equations for all the outputs. Example 'Y1 = ... <empty line> Y2 = ...'"}
        ]
        )
        last_reply = response.choices[0].message.content
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1x2 decoder, construct a 2x4 decoder. The equation of 1x2 decoder is :"+last_reply+". Just return the CNF equations for all the outputs."}
        ]
        )

        last_reply_2 = response.choices[0].message.content
        reply = last_reply_2 
        
    else :

        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 1x2 decoder. Assume input A and output Y1,Y2. Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the CNF equations for all the outputs. Example 'Y1 = ... <empty line> Y2 = ...'"}
        ]
        )
        last_reply = response.choices[0].message.content
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1x2 decoder, construct a 2x4 decoder. The equation of 1x2 decoder is :"+last_reply+". Just return the CNF equations for all the outputs."}
        ]
        )

        last_reply_2 = response.choices[0].message.content
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 1x2 decoder: "+last_reply+" and the equation of a 2x4 decoder: "+last_reply_2+". Construct a "+typ+" decoder. Just return the CNF equation for all outputs."}
        ]
        )
        last_reply_3 = response.choices[0].message.content
        reply = last_reply_3
        
    return reply

        
def run_multiplexer(typ, client) :
    print(f"[multiplexer] type={typ}")
    reply = ""
    
    if typ == "2x1" :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 2x1 multiplexer. Assume inputs A, B, select S and output Y. Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the equations for Y as Y="}
        ]
        )
        
        last_reply = response.choices[0].message.content
        reply = last_reply
            
    elif typ == "4x1" :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 2x1 multiplexer. Assume inputs A, B, select S and output Y. Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the equations for Y as Y="}
        ]
        )
        last_reply = response.choices[0].message.content

        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 2x1 multiplexer, construct a 4x1 multiplexer. The equation of 2x1 multiplexer is :"+last_reply+". Just return the CNF equations for Y."}
        ]
        )
        
        last_reply_2 = response.choices[0].message.content
        print(last_reply_2)
        reply = last_reply_2
        
    else :
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Give me the CNF (conjunctive normal form) equation for a 2x1 multiplexer. Assume inputs A, B, select S and output Y. Use ∧ for AND, ∨ for OR, and ! for NOT while giving the CNF equation.  Just return the equations for Y as Y="}
        ]
        )
        last_reply = response.choices[0].message.content

        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 2x1 multiplexer, construct a 4x1 multiplexer. The equation of 2x1 multiplexer is :"+last_reply+". Just return the CNF equations for Y."}
        ]
        )
        
        last_reply_2 = response.choices[0].message.content
        print(last_reply_2)
        
        response = client.chat.completions.create(
        model="gpt-5-mini-2025-08-07",
        messages=[
            {"role": "system", "content": "You are an expert in logic design."},
            {"role": "user", "content": "Using the CNF equation for a 2x1 multiplexer: "+last_reply+" and the equation of a 4x1 multiplexer: "+last_reply_2+". Construct a "+typ+" multiplexer. Just return the CNF equation for Y."}
        ]
        )
                
        last_reply_3 = response.choices[0].message.content
        print(last_reply_3)
        reply = last_reply_3

    return reply

DISPATCH = {
    "adder": run_adder,
    "subtractor": run_subtractor,
    "multiplier": run_multiplier,
    "decoder": run_decoder,
    "multiplexer": run_multiplexer,
}

# -----------------------------
# CLI
# -----------------------------
def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Hardware logic generator (CNF/RTL/etc.)",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--key", type=str, default=None,
        help="OpenAI API key (optional). If omitted, will use OPENAI_API_KEY env if present.",
    )
    parser.add_argument(
        "--design", required=True, type=str,
        help="One of: " + ", ".join(ALLOWED.keys())
    )
    parser.add_argument(
        "--type", required=True, type=str,
        help=(
            "For adder/subtractor/multiplier: N-bit (e.g., 1-bit, 2-bit, ...)\n"
            "For decoder: NxM (1x2, 2x4, 3x8, 4x16, 5x32)\n"
            "For multiplexer: Nx1 (2x1, 4x1, 8x1, 16x1, 32x1)"
        )
    )
    return parser.parse_args(argv)



# Configure the logging system
logging.basicConfig(
    filename='prompt_log_file.log',  # Specify the log file name
    level=logging.INFO,         # Set the logging level (e.g., INFO, DEBUG, WARNING)
    format='%(asctime)s - %(levelname)s - %(message)s', # Define the log message format
    datefmt='%Y-%m-%d %H:%M:%S' # Define the timestamp format
)

# Log messages with timestamps
# logging.info("This is an informational message.")
# logging.warning("This is a warning message.")
# logging.error("This is an error message.")    


def initialize_LLM(openaikey) :
    client = OpenAI(
        api_key=openaikey,  
    )
    return client

def main(argv: List[str] | None = None) -> int:
    ns = parse_args(sys.argv[1:] if argv is None else argv)

    # Resolve/record API key if provided
    api_key = ns.key or os.getenv("OPENAI_API_KEY")
    if ns.key:
        os.environ["OPENAI_API_KEY"] = ns.key  # make available to submodules if needed

    # Normalize and validate
    try:
        design = normalize_design(ns.design)
        typ = normalize_type(design, ns.type)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    # Dispatch
    client = initialize_LLM(api_key)
    
    handler = DISPATCH[design]
    cnf = handler(typ, client)
    f = open(design+"_"+typ+".cnf",'w')
    f.write(cnf)
    f.close()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
