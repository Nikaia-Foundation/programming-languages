"""Checks the answers for a package and puts them into the directory.

    python3 tools/monthly/add.py NN ...           only check work/NN.answers.json
    python3 tools/monthly/add.py NN ... --write   check, then change data/, repos.json, candidates.json, rejected.json

Entries of the same name are shown; whether it is the same language has to be judged by a person or agent.
Nothing is written if one value has no quote, or one quote does not stand on its page. The rules
for the answers are in CHECK.md."""
import collections, json, re, sys
import check, collect, count, lib

HALF, YEAR = count.HALF, count.YEAR_AGO
CATEGORIES = set("general agents ai data science web markup shell config build gpu lowlevel hardware quantum proof blockchain edu creative esoteric".split())
PARADIGMS = set("imperative functional object-oriented logic concurrent array declarative stack-based probabilistic dataflow".split())
EVENTS = {"first release", "first publication", "announcement", "first implementation", "design", "standard"}
SHIPPED = re.compile(r"(?i)releas|instal|download|packag|registry|npm|pip|cargo|brew|docker|marketplace|binar|\bdub\b|version|\bv?\d+\.\d+")
KEYS = set("n id name about tag categories paradigms typing by ext aliases site year yearOf m ai status ev distinct repo".split())
ORDER = "id name aliases year yearOf maturity ai status categories paradigms typing by extensions url official influences about distinct sources aiShare".split()


def stands(quote, texts):
    parts = [p for p in re.split(r"\s*(?:\.\.\.|…)\s*", quote) if p.strip()]
    both = [(links, check.norm(t, links)) for t in texts for links in (False, True)]
    return bool(parts) and all(any(check.norm(p, links) and check.norm(p, links) in t for links, t in both) for p in parts)


def title_of(url):
    m = re.match(r"https://raw\.githubusercontent\.com/([^/]+/[^/]+)/[^/]+/(.*)", url)
    return f"{m[1]} {m[2]}" if m else re.sub(r"^https?://(www\.)?|/$", "", url)


def entry(x, m, wrong):
    """(entry, sources) from one answer x and the measured numbers m; wrong(text) reports a mistake"""
    if set(x) - KEYS:
        wrong("unknown keys " + str(set(x) - KEYS))
    for k in ("id", "name", "about", "tag"):
        if not isinstance(x.get(k), str) or not x[k]:
            return wrong("missing " + k)
    if not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", x["id"]):
        wrong("id")
    for k in ("categories", "paradigms", "ext", "aliases", "status", "ev"):
        if not isinstance(x.get(k, []), list):
            return wrong(k + " must be a list")
    if any(not isinstance(v, list) or len(v) < 3 or not all(isinstance(q, str) for q in v[1:3]) for v in x.get("ev", [])):
        return wrong("each piece of evidence needs [field, page, quote]")
    if len(x["about"]) > 150:
        wrong(f"about too long: {len(x['about'])}")
    status, paradigms, m_ = list(x.get("status", [])), x.get("paradigms", []), x.get("m", 1)
    for ok, what in [
        (x.get("categories") and not set(x["categories"]) - CATEGORIES, "categories"),
        (not set(paradigms) - PARADIGMS, "paradigms"),
        (x.get("typing") in (None, "static", "dynamic", "gradual"), "typing"),
        (("year" in x) == ("yearOf" in x) and x.get("yearOf") in EVENTS | {None} and isinstance(x.get("year", 1), int), "year and yearOf"),
        (m_ in (1, 2, 3, 4), "m"),
        (x.get("ai") in (None, "made", "assisted"), "ai"),
        (not set(status) - {"research", "in development", "inactive"}, "status"),
        (all(re.fullmatch(r"\.\S+", e) for e in x.get("ext", [])), "ext"),
        (not re.search(r"raw\.github|\.json$", x.get("site", "")), "site must be a page"),
    ]:
        if not ok:
            wrong(what)
    need = {"about"} | {"paradigm:" + p for p in paradigms} | {"extension:" + e for e in x.get("ext", [])} | {"alias:" + a for a in x.get("aliases", [])} | {"status:" + s for s in status}
    need |= {k for k in ("typing", "by", "year", "ai", "distinct") if x.get(k)} | ({"maturity"} if m_ > 1 else set()) | ({"official"} if x.get("site") else set())
    sources, have = {}, set()

    def note(url, title, day, q):
        sources.setdefault(url, {"url": url, "title": title, "read": day, "quotes": []})["quotes"].append(q)

    old = m["last"] < HALF
    for v in x.get("ev", []):
        fields, url, quote = (v[0] if isinstance(v[0], list) else [v[0]]), v[1], v[2]
        if re.fullmatch(r"S\d", url):
            if int(url[1]) > len(m["S"]):
                wrong("no " + url)
                continue
            url = m["S"][int(url[1]) - 1]
        have |= set(fields)
        f = collect.stored(url)
        if not f.exists():
            wrong("page was never read: " + url)
            continue
        got = json.loads(f.read_text("utf8"))
        extra = v[3] if len(v) > 3 else None
        if len(quote) > 320 or not stands(quote, got["texts"]):
            wrong(f"quote is not on the page or too long {fields}: {quote[:80]}")
        if len(check.norm(quote)) < 8 and not all(k.startswith(("extension:", "alias:", "by", "year", "official")) for k in fields):
            wrong(f"quote too short {fields}: {quote}")
        if "year" in fields and str(x.get("year")) not in quote and not extra:
            wrong("the quote does not name the year; add a note")
        for k in fields:
            if k.startswith("extension:") and k[10:].lower() not in quote.lower() and not extra:
                wrong("extension not in the quote: " + k)
        if old:  # no commit for six months: the date decides, not what the README still says
            fields = [k for k in fields if k != "status:in development" and (k != "maturity" or (m_ > 2 and m["last"] >= YEAR))]
        if fields:
            note(url, title_of(url), got["read"], {"for": fields, "quote": quote, **({"note": extra} if extra else {})})
    if m_ > 1 and not any("maturity" in v[0] and SHIPPED.search(f"{v[1]} {v[2]}") for v in x.get("ev", [])):
        wrong("m above 1 needs a quote on releases, installation or a package; otherwise leave m out")
    git = lambda field, text: note("https://github.com/" + m["repo"], "Commit history of " + m["repo"], str(lib.TODAY), {"for": [field], "quote": "", "note": text})
    for k in sorted(need - have):  # an own count, as with the commits
        if k.startswith("extension:") and m.get("ext", {}).get(k[10:], 0) > 2:
            git(k, f"{m['ext'][k[10:]]} files with this ending in the repository.")
            have.add(k)
    if need - have:
        wrong("no evidence for " + ", ".join(sorted(need - have)))
    if have - need - {"maturity"}:
        wrong("evidence for a value that is not given: " + ", ".join(sorted(have - need)))
    if "year" not in x:
        git("year", f"First commit on the main branch: {m['first']}.")
    if "by" not in x:
        git("by", "Owner of the repository.")
    if old:
        status = [s for s in status if s != "in development"]
        if "inactive" not in status:
            status.append("inactive")
            git("status:inactive", f"Last commit on the main branch: {m['last']}.")
        if m_ < 3 or m["last"] < YEAR:
            m_ = 1
            git("maturity", f"No longer maintained: last commit {m['last']}.")
    elif m_ == 1 and "maturity" not in have:
        git("maturity", f"Our rating: a small project without a source for releases that others use ({m['n']} commits, last {m['last']}).")
    return {
        "id": x["id"], "name": x["name"], "aliases": x.get("aliases", []), "year": x.get("year") or int(m["first"][:4]), "yearOf": x.get("yearOf") or "first commit",
        "maturity": m_, "ai": x.get("ai"), "status": status, "categories": x["categories"], "paradigms": paradigms, "typing": x.get("typing") or "none",
        "by": x.get("by") or m["repo"].split("/")[0] + " (GitHub)", "extensions": x.get("ext", []), "url": x.get("site") or "https://github.com/" + m["repo"], "official": True,
        "influences": [], "about": x["about"] + ("" if x["about"][-1] in ".!?" else "."), **({"distinct": x["distinct"]} if x.get("distinct") else {}),
    }, list(sources.values())


def main():
    packages, write = [a for a in sys.argv[1:] if not a.startswith("--")], "--write" in sys.argv
    langs, ev, repos = lib.languages(), lib.evidence(), lib.load("repos.json")
    waiting, rejected = lib.load("candidates.json"), lib.load("rejected.json")
    ids, names = {x["id"] for x in langs}, {x["name"].lower() for x in langs}
    places = {(r.get("repo") or "").lower(): i for i, r in repos.items()}
    heads = {r["head"]: i for i, r in repos.items() if r.get("head")}
    bad, new, out = 0, [], []
    for p in packages:
        M = dict(enumerate(json.loads((collect.WORK / f"{p}.json").read_text("utf8")), 1))  # by number in the text
        answers = json.loads((collect.WORK / f"{p}.answers.json").read_text("utf8"))
        gap = [n for n, m in M.items() if "failed" not in m and n not in {x.get("n") for x in answers}]
        if gap:
            bad += 1
            print(p, "no answer for", gap)
        for x in answers:
            m = M.get(x.get("n"))

            def wrong(text):
                nonlocal bad
                bad += 1
                print(f"{p}/{x.get('n')} {x.get('id', '')}: {text}")

            if not m or "failed" in m:
                wrong("no such candidate, or it was not read")
                continue
            if x.get("skip"):
                kind = "open" if x.get("open") else "rejected"
                out.append(m["repo"])
                rejected.append({"name": m["name"], "repo": m["repo"], "kind": kind, "why": lib.plain(x["skip"], 160)})
                continue
            if x.get("repo") and x["repo"] != m["repo"]:
                wrong("give this repository to collect.py instead")
                continue
            if m["repo"].lower() in places:
                wrong("repository belongs to the entry " + places[m["repo"].lower()])
                continue
            if m["head"] in heads:
                wrong("the same history as the entry " + heads[m["head"]])
                continue
            done = entry(x, m, wrong)
            if not done:
                continue
            e, sources = done
            for n in [e["name"], *e["aliases"]]:
                for same in collect.known(n, langs + new, []):
                    print(f"{p}/{x['n']} {e['name']} ({m['repo']}), look again, same name: {same}")
            tag = re.sub("[^a-z0-9]+", "-", x["tag"].lower()).strip("-")
            for i in (e["id"], f"{e['id']}-{tag}", f"{e['id']}-{tag}-{e['year']}"):
                if i not in ids:
                    break
            else:
                wrong("id is taken")
            for n in (e["name"], f"{e['name']} ({x['tag']})", f"{e['name']} ({x['tag']}, {e['year']})"):
                if n.lower() not in names:
                    break
            else:
                wrong("name is taken")
            e["id"], e["name"] = i, n
            ids.add(i), names.add(n.lower())
            places[m["repo"].lower()] = i
            count.apply(e, sources, m["repo"], m)
            new.append({k: e[k] for k in ORDER if e.get(k) is not None and not (k in ("status",) and not e[k])})
            ev[i] = sources
            repos[i] = {k: m[k] for k in ("repo", "n", "ai", "n12", "ai12", "first", "last", "head")}
            out.append(m["repo"])
    c = collections.Counter(x.get("ai") or "nothing found" for x in new)
    print(f"{len(new)} entries, {len(out) - len(new)} left out, {bad} mistakes; AI: {dict(c)}")
    if bad or not write:
        sys.exit(bool(bad))
    gone = {r.lower() for r in out}
    lib.save(langs + new, ev)
    lib.save_lines(lib.HERE / "repos.json", repos)
    lib.save_lines(lib.HERE / "candidates.json", {k: v for k, v in waiting.items() if k.lower() not in gone})
    (lib.HERE / "rejected.json").write_text("[\n" + ",\n".join(map(lib.dumps, rejected)) + "\n]\n", "utf8")


if __name__ == "__main__":
    main()
