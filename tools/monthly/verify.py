"""Last look before the monthly run publishes: is the data still whole? Ends with an error if not.
With --added new entries are allowed; without it, as in the monthly run, they are a mistake."""
import collections, json, re, subprocess, sys
import lib

langs, ev, repos = lib.languages(), lib.evidence(), lib.load("repos.json")
bad = []
ids = [x["id"] for x in langs]
old = {x["id"]: x for x in json.loads(subprocess.run(["git", "-C", lib.ROOT, "show", "HEAD:data/languages.json"], capture_output=True, check=True).stdout)}
bad += [f"id twice: {i}" for i, n in collections.Counter(ids).items() if n > 1]
bad += [f"name twice: {i}" for i, n in collections.Counter(x["name"] for x in langs).items() if n > 1]
bad += [f"entry lost or added: {i}" for i in (set(old) - set(ids) if "--added" in sys.argv else set(ids) ^ set(old))]
bad += [f"evidence without entry or entry without evidence: {i}" for i in set(ids) ^ set(ev)]
turned = 0
for x in langs:
    i, o = x["id"], old.get(x["id"], {})
    # the monthly run may change these three fields, for small projects "inactive", and nothing else
    if o and any(x.get(k) != o.get(k) for k in x.keys() | o.keys() if k not in ("ai", "aiShare", "sources", "status")):
        bad.append(f"changed beyond the numbers: {i}")
    a, b = set(x.get("status", [])), set(o.get("status", []))
    if o and a != b:
        turned += 1
        if x["maturity"] != 1 or not a ^ b <= {"inactive", "in development"} or "inactive" not in a ^ b:
            bad.append(f"status changed: {i}")
    if x["sources"] != len(ev.get(i, [])) or not x["sources"]:
        bad.append(f"number of sources: {i}")
    if x.get("ai") not in (None, "little", "assisted", "made") or not 0 <= x.get("aiShare", 0) <= 100:
        bad.append(f"share of AI: {i}")
moved = sum(x.get("ai") != old[x["id"]].get("ai") for x in langs if x["id"] in old)
if moved > 150:
    bad.append(f"{moved} labels changed at once, that looks like a mistake in the count")
if turned > 150 and "--added" not in sys.argv:
    bad.append(f"{turned} times active or inactive changed at once, that looks like a mistake")
bad += [f"repos.json, numbers do not add up: {i}" for i, r in repos.items() if r.get("n") is not None and not r["ai"] <= r["n"]]
if (lib.ROOT / "language").is_dir():
    pages = {p.stem for p in (lib.ROOT / "language").glob("*.html")}
    bad += [f"no page: {i}" for i in set(ids) - pages]
for name in ("rejected.json", "candidates.json", "state.json", "unread.json"):
    if re.search(r"[\w.+-]+@[\w-]+\.\w+", (lib.HERE / name).read_text("utf8")):
        bad.append(f"e-mail address in {name}")
print("\n".join(bad[:50]) or f"ok: {len(langs):,} entries, {moved} labels changed, {turned} states changed")
sys.exit(bool(bad))
