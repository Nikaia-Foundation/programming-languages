"""Counts the commits of every repository in repos.json again and updates the numbers in data/.

    python3 tools/monthly/count.py [id ...] [--all] [--dry]

A repository whose main branch has not moved is skipped (--all counts it anyway). If a repository
does not answer, or its history looks like another project's, the old numbers stay and the report
says so."""
import concurrent.futures, datetime, os, re, subprocess, sys, tempfile
import lib
from aicommits import BOT, is_ai

NOTE = "Our own count:"
RANK = ["little", "assisted", "made"]
YEAR_AGO = str(lib.TODAY - datetime.timedelta(days=366))
HALF = str(lib.TODAY - datetime.timedelta(days=183))
MOVED = {}  # id: new address, filled while counting
ENV = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}


def git(*a, timeout=900):
    return subprocess.run(["git", *a], capture_output=True, timeout=timeout, env=ENV)


def url_of(repo):
    return repo if repo.startswith("http") else "https://github.com/" + repo


def history(folder):
    """numbers of one bare clone"""
    r = git("-C", folder, "log", "--no-merges", "--format=%x1e%as%x1f%an <%ae>%x1f%B")
    n = ai = n12 = ai12 = 0
    first = last = None
    for c in r.stdout.decode("utf8", "replace").split("\x1e")[1:]:
        date, author, message = (c.split("\x1f", 2) + ["", ""])[:3]
        if BOT.search(author):
            continue
        hit = is_ai(author, message)
        n += 1
        ai += hit
        last, first = last or date, date
        if date >= YEAR_AGO:
            n12 += 1
            ai12 += hit
    return dict(n=n, ai=ai, n12=n12, ai12=ai12, first=first, last=last)


def count(job):
    i, old, always = job
    url = url_of(old["repo"])
    try:
        r = git("ls-remote", "--", url, "HEAD", timeout=60)
        head = r.stdout.decode().split("\t")[0]
        if to := redirect(r.stderr.decode("utf8", "replace"), old["repo"]):
            MOVED[i] = to
        if r.returncode or not head:
            return i, "unreachable"
        if head == old.get("head") and not always:
            return i, "same"
        with tempfile.TemporaryDirectory(prefix="count") as d:
            r = git("clone", "-q", "--bare", "--single-branch", "--filter=tree:0", "--", url, d + "/r")
            if r.returncode:
                return i, "unreachable"
            new = history(d + "/r")
    except subprocess.TimeoutExpired:
        return i, "unreachable"
    return i, {**new, "head": head} if new["n"] else "empty"


def redirect(said, repo):
    """the new OWNER/NAME if git was sent on to another repository on GitHub, else None"""
    m = re.search(r"redirecting to https://github\.com/([\w.-]+/[\w.-]+?)(?:\.git)?/?\s", said + "\n")
    return m[1] if m and m[1].lower() != repo.lower() else None


def suspicious(old, new):
    """another project may live at the address now, or the history was rewritten"""
    return bool(old.get("first")) and (new["first"] != old["first"] or new["n"] < 0.8 * old["n"])


def apply(x, sources, repo, o):
    """writes the count into the entry and its evidence; returns (old label, new label)"""
    before = x.get("ai")
    ours = lambda q: NOTE in (q.get("note") or "")
    said = any("ai" in q["for"] and not ours(q) for s in sources for q in s["quotes"])
    title = "Commit history of " + re.sub("^https?://", "", repo).removesuffix(".git")
    text = f"{o['ai']:,} of {o['n']:,} commits"
    if o["ai"] and o["first"] < YEAR_AGO:
        text += f" (last 12 months: {o['ai12']:,} of {o['n12']:,})"
    for s in sources:
        s["quotes"] = [q for q in s["quotes"] if not ours(q)]
    s = next((s for s in sources if s["title"].lower() == title.lower()), None)
    if not s:
        s = {"url": url_of(repo).removesuffix(".git"), "title": title, "read": "", "quotes": []}
        sources.append(s)
    s["read"] = str(lib.TODAY)
    s["quotes"].append({"for": ["ai"], "quote": "", "note": f"{NOTE} {text} name an AI tool as author or co-author."})
    sources[:] = [s for s in sources if s["quotes"]]
    share = 100 * o["ai"] / o["n"]
    label = None if not o["ai"] else "little" if share < 10 else "assisted" if share < 50 else "made"
    # what the authors say themselves can raise the label, never lower it
    if said and before and (not label or RANK.index(before) > RANK.index(label)):
        label = before
    x.pop("ai", None)
    x.pop("aiShare", None)
    if label:
        x["ai"] = label
    if label != "made" or share >= 50:
        x["aiShare"] = int(share)
    x["sources"] = len(sources)
    return before, label


LAST = "Last commit on the main branch: "
ORDER = "id name aliases year yearOf maturity ai status".split()


def activity(x, sources, repo, o):
    """'inactive' from the date of the last commit, only for maturity 1: larger languages can be finished
    without being given up. Whatever a source says about the end of a project is left alone."""
    status, own = x.get("status", []), lambda q: (q.get("note") or "").startswith(LAST) and not q["quote"]
    quiet = o["last"] < HALF
    ours = any("status:inactive" in q["for"] and own(q) for s in sources for q in s["quotes"])
    said = any("status:inactive" in q["for"] and not own(q) for s in sources for q in s["quotes"])
    if x["maturity"] != 1 or said or quiet == ("inactive" in status) or (not quiet and not ours):
        return None
    drop = "status:in development" if quiet else "status:inactive"
    for s in sources:
        for q in s["quotes"]:
            q["for"] = [f for f in q["for"] if f != drop]
            if not quiet and (q.get("note") or "").startswith("No longer maintained: last commit"):
                q["note"] = f"Our rating: a small project without a source for releases that others use (last commit {o['last']})."
        s["quotes"] = [q for q in s["quotes"] if q["for"]]
    sources[:] = [s for s in sources if s["quotes"]]
    status = [k for k in status if k not in ("in development", "inactive")] + ["inactive"] * quiet
    if quiet:
        title = "Commit history of " + re.sub("^https?://", "", repo).removesuffix(".git")
        s = next((s for s in sources if s["title"].lower() == title.lower()), None)
        if not s:
            s = {"url": url_of(repo).removesuffix(".git"), "title": title, "read": str(lib.TODAY), "quotes": []}
            sources.append(s)
        s["quotes"].append({"for": ["status:inactive"], "quote": "", "note": f"{LAST}{o['last']}."})
    x["sources"] = len(sources)
    rest = {k: v for k, v in x.items() if k != "status"}
    x.clear()
    x.update({k: rest[k] for k in ORDER if k in rest})
    if status:
        x["status"] = status
    x.update({k: v for k, v in rest.items() if k not in x})
    return "inactive" if quiet else "active again"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    langs, ev, repos = lib.languages(), lib.evidence(), lib.load("repos.json")
    entry = {x["id"]: x for x in langs}
    jobs = [(i, r, "--all" in sys.argv) for i, r in repos.items() if r.get("repo") and i in entry and (not args or i in args)]
    same, updated, changed, odd, gone = 0, 0, [], [], []
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for k, (i, o) in enumerate(pool.map(count, jobs), 1):
            if k % 100 == 0:
                print(f"{k} of {len(jobs)}", file=sys.stderr, flush=True)
            old = repos[i]
            if o == "same":
                same += 1
            elif isinstance(o, str):
                gone.append((i, old["repo"], o))
            elif suspicious(old, o):
                odd.append((i, old, o))
            else:
                a, b = apply(entry[i], ev[i], old["repo"], o)
                updated += 1
                if a != b:
                    changed.append((i, a, b, entry[i].get("aiShare")))
                repos[i] = {"repo": old["repo"], **o}
    turned = []
    odd_ids = {i for i, *_ in odd}
    for i, _, _ in jobs:
        if repos[i].get("last") and i not in odd_ids and (now := activity(entry[i], ev[i], repos[i]["repo"], repos[i])):
            turned.append((i, now, repos[i]["last"]))
    if "--dry" not in sys.argv:
        lib.save(langs, ev)
        lib.save_lines(lib.HERE / "repos.json", repos)
    quiet = [(i, r["last"]) for i, r in repos.items() if i in entry and r.get("last") and r["last"] < HALF and "inactive" not in entry[i].get("status", [])]
    awake = [(i, r["last"]) for i, r in repos.items() if i in entry and r.get("last") and r["last"] >= HALF and "inactive" in entry[i].get("status", [])]
    open_ = [x["id"] for x in langs if x["id"] not in repos and lib.GITHUB.match(x["url"])]
    t = [f"## Commits counted again\n\n{updated:,} updated, {same:,} without new commits, {len(gone):,} not reachable (old numbers kept)."]

    def part(head, rows, limit=60):
        if rows:
            t.append(f"### {head} ({len(rows)})\n\n" + "\n".join("- " + r for r in rows[:limit]) + (f"\n- … and {len(rows) - limit} more" if len(rows) > limit else ""))

    part("Label for AI in the commits changed", [f"`{i}`: {a or 'nothing found'} → {b or 'nothing found'} ({s if s is not None else '–'} %)" for i, a, b, s in changed])
    part("Please look: history does not match the last count, numbers not updated", [f"`{i}` {o['repo']}: first commit {o['first']} → {n['first']}, commits {o['n']:,} → {n['n']:,}" for i, o, n in odd])
    part("Moved: `python3 tools/monthly/move.py ID NEW-ADDRESS` corrects them", [f"`{i}` {repos[i]['repo']} → {to}" for i, to in sorted(MOVED.items())])
    part("State changed by the date of the last commit", [f"`{i}`: {now}, last commit {d}" for i, now, d in turned])
    part("No commit for six months, not marked as inactive", [f"`{i}`: last commit {d}" for i, d in sorted(quiet, key=lambda r: r[1])])
    part("Marked as inactive, but there are new commits", [f"`{i}`: last commit {d}" for i, d in awake])
    part("Not reachable", [f"`{i}` {r}" for i, r, _ in gone])
    part("Entry without a line in repos.json", [f"`{i}`" for i in open_])
    lib.report("1-count", "\n\n".join(t))


if __name__ == "__main__":
    main()
