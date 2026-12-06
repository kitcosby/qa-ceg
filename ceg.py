#!/usr/bin/env python3
"""ceg.py - cause-effect graph evaluator and test-suite generator.

Reads a text .ceg file (see CEG_FORMAT.md), enumerates every possible
input-state combination, applies the constraints (O/I/R/M), evaluates
the SUCCESS and FAIL graphs (AND-only, no OR gates), and emits one test
case per surviving combination.

Usage:
    python3 ceg.py <file.ceg>        # one file
    python3 ceg.py --all             # every .ceg in ceg/

Outputs (into suites/):
    <name>.tests.md    human-readable test table (effect-reaching cases)
    <name>.tests.json   machine-readable table (every surviving combination)

Exit code = number of requirements with zero covering test cases.
A graph is incomplete until that number is zero.
"""
import itertools
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
CEG_DIR = os.path.join(BASE, "ceg")
SUITES_DIR = os.path.join(BASE, "suites")


class CEG:
    """Parsed in-memory representation of one cause-effect graph file.

    Input IDs map to ordered state lists; constraints are normalized tuples;
    effects retain their graph (SUCCESS/FAIL); rules and requirements are
    stored separately so combinations can be evaluated and coverage counted.
    """
    def __init__(self):
        self.page = ""
        self.inputs = {}
        self.constraints = []
        self.effects = {}
        self.rules = []
        self.requirements = {}


def parse(path):
    """Parse one .ceg file into a CEG model, rejecting malformed references.

    The parser resolves declared inputs/effects while reading and validates
    effect-qualified masks after all declarations have been collected.
    """
    g = CEG()
    section = None
    with open(path) as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1].strip().upper()
                continue
            if section == "PAGE":
                g.page += line + " "
            elif section == "INPUTS":
                m = re.match(r"(\w+)\s*=\s*([\w\- ]+?)\s*:\s*(.+)", line)
                if not m:
                    raise ValueError("bad INPUTS line: " + line)
                cid, name = m.group(1), m.group(2).strip()
                states = [s.strip() for s in m.group(3).split("|")]
                if len(states) < 2:
                    raise ValueError(cid + " has one state; bifurcate or drop: " + line)
                g.inputs[cid] = {"name": name, "states": states}
            elif section == "CONSTRAINTS":
                m = re.match(r"([OIRM])\s*\(([^)]+)\)", line)
                if not m:
                    raise ValueError("bad CONSTRAINTS line: " + line)
                kind = m.group(1)
                raw_args = [c.strip() for c in m.group(2).split(",")]
                # State-qualified operands: cid=state|state. Legacy bare
                # input IDs retain their original nonzero-state semantics.
                if kind == "M" and len(raw_args) == 2 and "=" in raw_args[0] and "=" not in raw_args[1]:
                    left_cid, left_states = raw_args[0].split("=", 1)
                    if left_cid not in g.inputs:
                        raise ValueError("mask on unknown input " + left_cid + ": " + line)
                    states = tuple(x.strip() for x in left_states.split("|"))
                    if any(x not in g.inputs[left_cid]["states"] for x in states):
                        raise ValueError("unknown mask state: " + line)
                    g.constraints.append((kind, (left_cid, states, raw_args[1])))
                    continue
                operands = []
                for arg in raw_args:
                    if "=" in arg:
                        cid, states = arg.split("=", 1)
                        if cid not in g.inputs:
                            raise ValueError("constraint on unknown input " + cid + ": " + line)
                        state_set = tuple(x.strip() for x in states.split("|"))
                        if not state_set or any(x not in g.inputs[cid]["states"] for x in state_set):
                            raise ValueError("unknown state in constraint: " + line)
                        operands.append((cid, state_set))
                    else:
                        if arg not in g.inputs:
                            raise ValueError("constraint on unknown input " + arg + ": " + line)
                        operands.append(arg)
                g.constraints.append((kind, operands))
            elif section in ("SUCCESS", "FAIL"):
                m = re.match(r"(\w+)\s*<=\s*(.+)", line)
                if m:
                    eid, conds = m.group(1), m.group(2)
                    if eid not in g.effects:
                        raise ValueError("rule for undeclared effect " + eid + ": " + line)
                    parsed = []
                    for cond in conds.split("AND"):
                        cm = re.match(r"\s*(\w+)\s*=\s*([\w\- ]+?)\s*$", cond)
                        if not cm:
                            raise ValueError("bad condition in: " + line)
                        cid, state = cm.group(1), cm.group(2).strip()
                        if cid not in g.inputs:
                            raise ValueError("rule on unknown input " + cid + ": " + line)
                        if state not in g.inputs[cid]["states"]:
                            raise ValueError("unknown state " + state + " for " + cid)
                        parsed.append((cid, state))
                    g.rules.append((eid, section, parsed))
                else:
                    m = re.match(r"(\w+)\s*=\s*(.+)", line)
                    if not m:
                        raise ValueError("bad effect line: " + line)
                    g.effects[m.group(1)] = {"desc": m.group(2).strip(),
                                             "graph": section}
            elif section == "REQUIREMENTS":
                m = re.match(r"([\w\-]+)\s*:\s*(.+?)\s*->\s*([\w,\s]+)$", line)
                if not m:
                    raise ValueError("bad REQUIREMENTS line: " + line)
                req, text = m.group(1), m.group(2).strip()
                effs = [e.strip() for e in m.group(3).split(",")]
                for e in effs:
                    if e not in g.effects:
                        raise ValueError("requirement maps to unknown effect " + e)
                g.requirements[req] = {"text": text, "effects": effs}
            elif section == "NEW":
                pass  # staging area; mapped into graphs by the daily run
            elif section is None:
                raise ValueError("line outside any section: " + line)
    for kind, spec in g.constraints:
        if kind == "M" and len(spec) == 3:
            effect_id = spec[2]
            if effect_id not in g.effects or g.effects[effect_id]["graph"] != "FAIL":
                raise ValueError("effect-qualified M must name a declared FAIL effect: " + effect_id)
    return g


def active(combo, cid):
    """Return whether an input is in any non-default (nonzero) state."""
    return combo[cid] != 0


def combo_ok(g, combo):
    """Apply global O/I/R constraints to one complete input-state assignment.

    O requires exactly one operand to hold; I requires at least one; R is an
    implication (if the first operand holds, the second must hold). M masks
    are deferred because they affect graph evaluation rather than admission.
    """
    for kind, cids in g.constraints:
        if kind == "M":
            continue  # effect-qualified masks are applied during evaluation
        def holds(operand):
            if isinstance(operand, str):
                return active(combo, operand)
            cid, states = operand
            return state_of(g, combo, cid) in states
        if kind == "O":
            if sum(1 for operand in cids if holds(operand)) != 1:
                return False
        elif kind == "I":
            if not any(holds(operand) for operand in cids):
                return False
        elif kind == "R":
            if holds(cids[0]) and not holds(cids[1]):
                return False
    return True


def masked_inputs(g, combo):
    """Resolve active M constraints into effect-level or input-level masks.

    State-qualified M masks one declared FAIL effect. Legacy two-input M
    masks rules that reference the second input while the first is active.
    """
    out = set()
    for kind, spec in g.constraints:
        if kind != "M":
            continue
        # New syntax M(input=state|state,effect_id) masks only that effect.
        if len(spec) == 3:
            cid, states, effect_id = spec
            if state_of(g, combo, cid) in states:
                out.add(effect_id)
        else:
            # Legacy M(input_a,input_b): masks all rules using input_b.
            a, b = spec
            if active(combo, a):
                out.add(("input", b))
    return out


def state_of(g, combo, cid):
    """Return the declared state label selected by an input's combo index."""
    return g.inputs[cid]["states"][combo[cid]]


def evaluate(g, combo):
    """Evaluate all unmasked SUCCESS/FAIL rules for one state assignment.

    A rule is reached only when every input condition matches its declared
    state; masks suppress the applicable FAIL effect or legacy input rules.
    """
    masked = masked_inputs(g, combo)
    reached = {"SUCCESS": [], "FAIL": []}
    for eid, graph, conds in g.rules:
        if graph == "FAIL" and eid in masked:
            continue
        if any(("input", c) in masked for c, _ in conds):
            continue
        if all(state_of(g, combo, c) == s for c, s in conds):
            reached[graph].append(eid)
    return reached


def generate(path):
    """Enumerate the full Cartesian input space and calculate requirement coverage.

    Returns the parsed graph, every constraint-surviving test case, the total
    combinations considered, uncovered requirements, and effect-to-requirement
    mapping. This function computes cases but does not write suite files.
    """
    g = parse(path)
    cids = list(g.inputs.keys())
    pools = [range(len(g.inputs[c]["states"])) for c in cids]
    total = 0
    tests = []
    for values in itertools.product(*pools):
        total += 1
        combo = dict(zip(cids, values))
        if not combo_ok(g, combo):
            continue
        reached = evaluate(g, combo)
        tests.append({
            "inputs": {c: state_of(g, combo, c) for c in cids
                       if state_of(g, combo, c) != g.inputs[c]["states"][0]},
            "success": reached["SUCCESS"],
            "fail": reached["FAIL"],
        })
    eff_req = {}
    for req, r in g.requirements.items():
        for e in r["effects"]:
            eff_req.setdefault(e, []).append(req)
    covered = set()
    for tc in tests:
        for e in tc["success"] + tc["fail"]:
            covered.update(eff_req.get(e, []))
    uncovered = [r for r in g.requirements if r not in covered]
    return g, tests, total, uncovered, eff_req


def emit(path, g, tests, total, uncovered, eff_req):
    """Write grouped Markdown and full JSON suites; return uncovered requirements.

    Markdown compresses cases by their SUCCESS/FAIL outcome signature and
    chooses a representative input set. JSON preserves every surviving case,
    including inert combinations that are counted but omitted from Markdown.
    """
    name = os.path.splitext(os.path.basename(path))[0]
    os.makedirs(SUITES_DIR, exist_ok=True)
    inert = 0
    rows = []
    md = []
    md.append("# Test suite: " + name)
    md.append("")
    md.append("Page/flow: " + g.page.strip())
    md.append("")
    md.append("Generated by ceg.py: every input-state combination enumerated, "
              "constraints applied, AND-graphs evaluated. No OR gates.")
    md.append("")
    md.append(f"Combinations enumerated: {total}. "
              f"Surviving constraints: {len(tests)}.")
    md.append("")
    md.append("Rows are grouped by outcome signature: every distinct "
              "(success-effects, fail-effects) outcome the logic can produce "
              "gets one row, with the count of input combinations that reach "
              "it and the simplest representative combination. The JSON file "
              "carries every combination individually.")
    md.append("")
    md.append("| TC | combos | representative inputs (non-default states) | "
              "success effects | fail effects | requirements |")
    md.append("|---|---|---|---|---|---|")
    groups = {}
    for i, tc in enumerate(tests, 1):
        tc["id"] = "T%04d" % i
        if not tc["success"] and not tc["fail"]:
            inert += 1
            continue
        sig = (tuple(tc["success"]), tuple(tc["fail"]))
        groups.setdefault(sig, []).append(tc)
        rows.append(tc)
    for n, (sig, members) in enumerate(
            sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1])), 1):
        rep = min(members, key=lambda t: (len(t["inputs"]), t["id"]))
        desc = ", ".join(g.inputs[c]["name"] + "=" + s
                         for c, s in rep["inputs"].items())
        reqs = sorted({r for e in sig[0] + sig[1]
                       for r in eff_req.get(e, [])})
        md.append("| G%03d | %d | %s | %s | %s | %s |" % (
            n, len(members), desc, ", ".join(sig[0]),
            ", ".join(sig[1]), ", ".join(reqs)))
    md.append("")
    md.append("%d outcome groups, %d inert combinations (no effect, no "
              "assertion — counted, not listed)." % (len(groups), inert))
    md.append("")
    if uncovered:
        md.append("UNCOVERED REQUIREMENTS: " + ", ".join(uncovered))
    else:
        md.append("All %d requirements are covered by at least one test case."
                  % len(g.requirements))
    md.append("")
    with open(os.path.join(SUITES_DIR, name + ".tests.md"), "w") as f:
        f.write("\n".join(md))
    with open(os.path.join(SUITES_DIR, name + ".tests.json"), "w") as f:
        json.dump({
            "page": g.page.strip(),
            "inputs": {c: v for c, v in g.inputs.items()},
            "constraints": g.constraints,
            "effects": g.effects,
            "requirements": g.requirements,
            "total_combinations": total,
            "surviving": len(tests),
            "inert": inert,
            "uncovered_requirements": uncovered,
            "tests": tests,
        }, f, indent=1)
    return uncovered


def main(argv):
    """Run one graph or every graph in CEG_DIR and return the uncovered/error count."""
    if len(argv) < 2:
        sys.stderr.write("usage: ceg.py <file.ceg> | --all\n")
        return 2
    files = []
    if argv[1] == "--all":
        files = sorted(os.path.join(CEG_DIR, f) for f in os.listdir(CEG_DIR)
                       if f.endswith(".ceg"))
    else:
        files = [argv[1]]
    bad = 0
    for path in files:
        try:
            g, tests, total, uncovered, eff_req = generate(path)
            emit(path, g, tests, total, uncovered, eff_req)
            print("%s: %d combos, %d surviving, %d uncovered requirements" %
                  (os.path.basename(path), total, len(tests), len(uncovered)))
            bad += len(uncovered)
        except ValueError as e:
            sys.stderr.write("ERROR %s: %s\n" % (path, e))
            bad += 1
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv))
