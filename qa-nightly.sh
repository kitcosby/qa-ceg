#!/usr/bin/env bash
# CEG QA orchestrator. Safe by default: preflight only.
set -Eeuo pipefail
BASE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
QUEUE="$BASE/../gpt-queue/QUEUE.md"
CEG_DIR="$BASE/ceg"
SUITES_DIR="$BASE/suites"
API_BASE="${CEG_API_BASE:-http://127.0.0.1:8899}"
STAMP="$(date +%Y%m%d-%H%M%S)"
EVIDENCE_DIR="$BASE/gpt-queue/evidence"
REPORT="$EVIDENCE_DIR/QA-RUN-$STAMP"
MODE="${1:---preflight}"
die() { echo "BLOCKED: $*" >&2; exit 3; }
need() { command -v "$1" >/dev/null 2>&1 || die "missing dependency: $1"; }
[[ -f "$QUEUE" ]] || die "queue file not found: $QUEUE"
[[ -d "$CEG_DIR" && -d "$SUITES_DIR" ]] || die "expected CEG directories missing"
need python3; need curl; need flock
TASK5_LINE="$(grep -F '## 5. CEG-PARADIGM-CLEANUP — ' "$QUEUE" | head -1 || true)"
[[ -n "$TASK5_LINE" ]] || die "CEG-PARADIGM-CLEANUP status line not found"
TASK5_STATUS="$(printf '%s\n' "$TASK5_LINE" | awk -F ' — ' '{print $2}' | awk '{print $1}')"

preflight() {
  echo "MODE=preflight"
  echo "TASK5_STATUS=$TASK5_STATUS"
  echo "API_BASE=$API_BASE"
  python3 -m py_compile "$BASE/ceg.py" "$BASE/ceg_api.py"
  local graph_count
  graph_count="$(find "$CEG_DIR" -maxdepth 1 -type f -name '*.ceg' | wc -l)"
  [[ "$graph_count" -gt 0 ]] || die "no .ceg graphs found"
  curl --fail --silent --show-error "$API_BASE/ceg" |
    python3 -c 'import json,sys; d=json.load(sys.stdin); assert isinstance(d.get("suites"),list); print("API_DISCOVERED_SUITES="+str(len(d["suites"])))'
  echo "GRAPH_FILES=$graph_count"
  echo "PREFLIGHT=PASS"
}

run_suite() {
  local graph="$1" name="$2" cli_log="$3" xml_file="$4"
  local cli_rc=0 api_rc=0 graph_rc=0
  (cd "$BASE" && python3 ceg.py "$graph") >"$cli_log" 2>&1 || cli_rc=$?
  curl --fail --silent --show-error "$API_BASE/ceg/$name/run.xml" -o "$xml_file" || api_rc=$?
  local graph_xml="$REPORT/$name.graph.xml"
  curl --fail --silent --show-error "$API_BASE/ceg/$name/graph.xml" -o "$graph_xml" || graph_rc=$?
  python3 - "$name" "$cli_rc" "$api_rc" "$graph_rc" "$SUITES_DIR/$name.tests.json" "$xml_file" "$graph_xml" "$REPORT/$name.result.json" <<'PY'
import json, sys, xml.etree.ElementTree as ET
name, cli_rc, api_rc, graph_rc, json_path, xml_path, graph_path, out_path = sys.argv[1:]
r={"suite":name,"cli_exit":int(cli_rc),"api_run_http":200 if int(api_rc)==0 else None,
   "api_graph_http":200 if int(graph_rc)==0 else None}
try:
    d=json.load(open(json_path,encoding="utf-8"))
    r.update(cli_tests=len(d["tests"]),cli_uncovered=len(d["uncovered_requirements"]),
             combinations=d["total_combinations"],surviving=d["surviving"])
except Exception as e: r["cli_json_error"]=str(e)
try:
    x=ET.parse(xml_path).getroot()
    r.update(api_tests=int(x.attrib["tests"]),api_failures=int(x.attrib["failures"]),
             testcase_elements=len(x.findall(".//testcase")))
except Exception as e: r["api_xml_error"]=str(e)
try:
    ET.parse(graph_path); r["graph_xml_valid"]=True
except Exception as e:
    r["graph_xml_valid"]=False; r["graph_xml_error"]=str(e)
checks=[r.get("cli_tests")==r.get("api_tests"),
        r.get("cli_uncovered")==r.get("api_failures"),
        r.get("api_tests")==r.get("testcase_elements"),
        r.get("graph_xml_valid") is True,
        r.get("cli_exit")==r.get("cli_uncovered")]
r["agreement"]="AGREE" if all(checks) else "DISAGREE"
json.dump(r,open(out_path,"w",encoding="utf-8"),indent=2)
print(json.dumps(r,sort_keys=True))
PY
}

full_run() {
  [[ "$TASK5_STATUS" == "DONE" ]] || die "full regeneration held until CEG-PARADIGM-CLEANUP is DONE (current: $TASK5_STATUS)"
  mkdir -p "$EVIDENCE_DIR"
  exec 9>"$BASE/.qa-nightly.lock"
  flock -n 9 || die "another QA run holds the lock"
  mkdir -p "$REPORT"
  echo "QA run started: $(date -Is)" | tee "$REPORT/run.log"
  while IFS= read -r graph; do
    name="$(basename "$graph" .ceg)"
    echo "=== $name ===" | tee -a "$REPORT/run.log"
    run_suite "$graph" "$name" "$REPORT/$name.cli.log" "$REPORT/$name.run.xml" |
      tee -a "$REPORT/run.log" || true
  done < <(find "$CEG_DIR" -maxdepth 1 -type f -name '*.ceg' -print | sort)
  python3 - "$REPORT" "$REPORT/summary.json" <<'PY'
import glob,json,os,sys
folder,out=sys.argv[1:]
rows=[json.load(open(p,encoding="utf-8")) for p in sorted(glob.glob(os.path.join(folder,"*.result.json")))]
s={"run_dir":folder,"suite_count":len(rows),"expected_suite_count":len(glob.glob(os.path.join(os.path.abspath(os.path.join(folder,"../../..")),"ceg","*.ceg"))),"results":rows,
   "disagreements":[r["suite"] for r in rows if r.get("agreement")!="AGREE"],
   "uncovered":[r["suite"] for r in rows if r.get("cli_uncovered") not in (0,None)]}
json.dump(s,open(out,"w",encoding="utf-8"),indent=2)
print("SUITES="+str(s["suite_count"]))
print("DISAGREEMENTS="+str(len(s["disagreements"])))
print("UNCOVERED_SUITES="+str(len(s["uncovered"])))
PY
  sha256sum "$BASE/ceg.py" "$BASE/ceg_api.py" "$BASE"/ceg/*.ceg >"$REPORT/SHA256SUMS"
  echo "QA run finished: $(date -Is)" | tee -a "$REPORT/run.log"
  echo "REPORT=$REPORT"
  python3 - "$REPORT/summary.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
bad=bool(d["disagreements"] or d["uncovered"] or d["suite_count"]==0 or d["suite_count"]!=d["expected_suite_count"])
print("OVERALL="+("FAIL" if bad else "PASS"))
sys.exit(1 if bad else 0)
PY
}
case "$MODE" in
  --preflight) preflight ;;
  --full) full_run ;;
  *) echo "Usage: $0 [--preflight|--full]" >&2; exit 2 ;;
esac
