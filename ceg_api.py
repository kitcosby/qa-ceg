#!/usr/bin/env python3
"""Dependency-free HTTP API for CEG generation and XML export."""
import json
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

BASE = os.path.dirname(os.path.abspath(__file__))
CEG_DIR = os.path.join(BASE, "ceg")
SUITES_DIR = os.path.join(BASE, "suites")
sys.path.insert(0, BASE)
import ceg as ceg_engine


def suite_names():
    return sorted(os.path.splitext(n)[0] for n in os.listdir(CEG_DIR)
                  if n.endswith(".ceg") and os.path.isfile(os.path.join(CEG_DIR, n)))


def xml_bytes(root):
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def parse_graph(path):
    """Parse CEGs while preserving indented multi-line effect descriptions.

    The existing ceg.py parser expects one effect declaration per line, but
    bible-project.ceg has a deliberately wrapped description. Normalize only
    those indented continuation lines in a temporary file; source graphs and
    ceg.py remain untouched.
    """
    with open(path, encoding="utf-8") as source:
        lines = source.readlines()
    normalized = []
    section = None
    for raw in lines:
        stripped = raw.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].strip().upper()
        if (section in ("SUCCESS", "FAIL") and raw[:1].isspace()
                and normalized and re.match(r"\s*\w+\s*=\s*[^<]+$", normalized[-1].rstrip("\n"))):
            normalized[-1] = normalized[-1].rstrip("\n") + " " + stripped + "\n"
        else:
            normalized.append(raw)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".ceg",
                                         dir=BASE, delete=False) as temp:
            temp.writelines(normalized)
            temp_path = temp.name
        return ceg_engine.parse(temp_path)
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)


def run_xml(name):
    if name not in suite_names():
        raise FileNotFoundError(name)
    path = os.path.join(CEG_DIR, name + ".ceg")
    graph = parse_graph(path)
    # Reuse ceg.py's actual enumerator/evaluator, supplying the compatible
    # parsed object so the wrapped source description does not break parsing.
    original_parse = ceg_engine.parse
    try:
        ceg_engine.parse = lambda ignored_path: graph
        graph, tests, total, uncovered, effect_requirements = ceg_engine.generate(path)
    finally:
        ceg_engine.parse = original_parse
    ceg_engine.emit(path, graph, tests, total, uncovered, effect_requirements)
    root = ET.Element("testsuite", {
        "name": name,
        "tests": str(len(tests)),
        "failures": str(len(uncovered)),
        "errors": "0",
        "skipped": "0",
    })
    for index, test in enumerate(tests, 1):
        case = ET.SubElement(root, "testcase", {
            "classname": name,
            "name": "T%04d" % index,
        })
        # JUnit failure elements are testcase children. Attach uncovered
        # requirement failures to the first generated case without changing
        # the one-testcase-per-generated-combination mapping.
        if index == 1:
            for req in uncovered:
                failure = ET.SubElement(case, "failure", {
                    "name": req,
                    "message": "Requirement has no covering generated case",
                    "type": "UncoveredRequirement",
                })
                failure.text = req
    return xml_bytes(root), len(tests), len(uncovered)


def graph_xml(name):
    if name not in suite_names():
        raise FileNotFoundError(name)
    graph = parse_graph(os.path.join(CEG_DIR, name + ".ceg"))
    root = ET.Element("graph", {"name": name})
    ET.SubElement(root, "page").text = graph.page.strip()
    inputs = ET.SubElement(root, "inputs")
    for cid, data in graph.inputs.items():
        item = ET.SubElement(inputs, "input", {"id": cid, "name": data["name"]})
        for position, state in enumerate(data["states"]):
            ET.SubElement(item, "state", {"index": str(position)}).text = state
    constraints = ET.SubElement(root, "constraints")
    for kind, spec in graph.constraints:
        # State-qualified operands are represented by the parser as
        # (input_id, tuple(states)); effect-qualified M is
        # (input_id, tuple(states), fail_effect_id).
        effect_id = None
        if (kind == "M" and isinstance(spec, tuple) and len(spec) == 3
                and isinstance(spec[0], str) and isinstance(spec[1], tuple)):
            operands = [(spec[0], spec[1])]
            effect_id = spec[2]
        else:
            operands = spec if isinstance(spec, (list, tuple)) else [spec]
        input_ids = [operand if isinstance(operand, str) else operand[0]
                     for operand in operands]
        attrs = {"type": kind, "inputs": " ".join(input_ids)}
        if effect_id is not None:
            attrs["effect"] = effect_id
        node = ET.SubElement(constraints, "constraint", attrs)
        for operand in operands:
            if isinstance(operand, str):
                ET.SubElement(node, "operand", {
                    "input": operand, "mode": "nonzero"
                })
            else:
                cid, states = operand
                ET.SubElement(node, "operand", {
                    "input": cid, "states": "|".join(states)
                })
        if effect_id is not None:
            ET.SubElement(node, "effect-ref", {"id": effect_id})
    effects = ET.SubElement(root, "effects")
    for eid, data in graph.effects.items():
        ET.SubElement(effects, "effect", {
            "id": eid, "graph": data["graph"]
        }).text = data["desc"]
    rules = ET.SubElement(root, "rules")
    for eid, graph_name, conditions in graph.rules:
        rule = ET.SubElement(rules, "rule", {
            "effect": eid, "graph": graph_name
        })
        for cid, state in conditions:
            ET.SubElement(rule, "condition", {
                "input": cid, "state": state
            })
    requirements = ET.SubElement(root, "requirements")
    for req, data in graph.requirements.items():
        item = ET.SubElement(requirements, "requirement", {
            "id": req, "text": data["text"]
        })
        for eid in data["effects"]:
            ET.SubElement(item, "effect-ref", {"id": eid})
    return xml_bytes(root)


class Handler(BaseHTTPRequestHandler):
    server_version = "CEG-API/1.0"

    def send_body(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if path == "/ceg":
            body = json.dumps({"suites": suite_names()}, indent=2).encode("utf-8")
            return self.send_body(200, body, "application/json; charset=utf-8")
        parts = path.strip("/").split("/")
        if len(parts) == 3 and parts[0] == "ceg" and parts[2] in ("run.xml", "graph.xml"):
            name = parts[1]
            try:
                if parts[2] == "run.xml":
                    body, _, _ = run_xml(name)
                else:
                    body = graph_xml(name)
                return self.send_body(200, body, "application/xml; charset=utf-8")
            except FileNotFoundError:
                return self.send_body(404, b'{"error":"suite not found"}',
                                      "application/json; charset=utf-8")
            except Exception as exc:
                message = json.dumps({"error": str(exc)}).encode("utf-8")
                return self.send_body(500, message, "application/json; charset=utf-8")
        return self.send_body(404, b'{"error":"not found"}',
                              "application/json; charset=utf-8")

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.log_date_time_string(), fmt % args))


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8899), Handler)
    print("CEG API listening on 127.0.0.1:8899", flush=True)
    server.serve_forever()
