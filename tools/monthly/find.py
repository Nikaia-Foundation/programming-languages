"""Looks for languages that are neither in the directory nor on the lists of rejected and waiting ones.

    python3 tools/monthly/find.py [--since 2026-11-01] [--dry] [--quick]

New repositories are added to candidates.json, everything new goes into the report. Nothing is added
to the directory: METHOD.md says what has to be checked first. Needs the command gh, signed in or
with GH_TOKEN set."""
import concurrent.futures, datetime, json, re, subprocess, sys, threading, time, urllib.parse
import lib

TOPICS = "programming-language esolang toy-language esoteric-language new-language language-design scripting-language domain-specific-language".split()
PHRASES = ["programming language", "scripting language", "esoteric language", "new language", "domain-specific language", "language that compiles to"]
SHOWN = 100

# --- GitHub search: at most 30 requests a minute and 1,000 results a query ---
last = [0.0]
failed = []


def search(q, page):
    for wait in (5, 20, 60, 60):
        time.sleep(max(0, last[0] + 2.1 - time.time()))
        last[0] = time.time()
        r = subprocess.run(["gh", "api", "-X", "GET", "search/repositories", "-f", "q=" + q, "-F", "per_page=100", "-F", f"page={page}"], capture_output=True, text=True)
        if r.returncode == 0:
            return json.loads(r.stdout)
        time.sleep(wait)
    failed.append(q)


def walk(q, a, b, out):
    """splits the range of creation dates until a query has no more than 1,000 results"""
    r = search(f"{q} created:{a}..{b}", 1)
    if not r:
        return
    n = r["total_count"]
    if n > 1000 and a < b:
        m = a + (b - a) // 2
        walk(q, a, m, out)
        walk(q, m + datetime.timedelta(1), b, out)
        return
    for p in range(1, -(-min(n, 1000) // 100) + 1):
        r = r if p == 1 else search(f"{q} created:{a}..{b}", p)
        for x in (r or {"items": []})["items"]:
            out[x["full_name"].lower()] = x


def github(since, quick):
    out = {}
    for t in TOPICS[1:2] if quick else TOPICS:
        walk(f"topic:{t} pushed:>={since}", datetime.date(2008, 1, 1), lib.TODAY, out)
    for p in [] if quick else PHRASES:
        walk(f'"{p}" in:description pushed:>={since}', lib.TODAY - datetime.timedelta(400), lib.TODAY, out)
    return out


# --- does the text of a repository look like a language with an implementation? ---
HOST = set("python py js javascript typescript ts java c cpp c++ csharp cs go rust ruby php r kotlin swift dart julia bash sh shell console zsh powershell ps1 cmd bat json yaml yml toml xml html css sql dockerfile docker makefile cmake diff text txt plaintext output none mermaid ini env nix lua haskell ocaml scala elixir perl markdown md ebnf bnf antlr lisp scheme clojure fsharp zig vim lean sml d jsx tsx http graphql".split())
KNOWN = r"(?:python|java|javascript|typescript|c\+\+|c#|c|go|golang|rust|ruby|php|r|kotlin|swift|dart|julia|scala|haskell|perl|lua|matlab)"
COMPANION = re.compile(r"tree-?sitter|vscode|vs-code|vim|emacs|-mode$|syntax|highlight|extension|plugin|homebrew|website|\.github|docs?$|awesome|playground|examples?$|registry|packages?$|bindings?|-lsp|setup-|template|intellij|linter|formatter|installer|tutorial|benchmark", re.I)
COURSE = re.compile(r"awesome|tutorial|course|learn|book|exercise|cheat|homework|assignment|solutions?\b|curated|collection|examples|study|notes|portfolio|bootcamp|practice|website|library for|syntax highlight|extension for|plugin", re.I)
ITSELF = re.compile(
    r"(?:is|are|:|—|–|-|an?|my|our|own|new)\b[^.\n]{0,90}\b(?:programming|scripting|esoteric|toy|systems|functional|domain[- ]specific|query|stack[- ]based|concatenative|typed|compiled|interpreted|general[- ]purpose|shader|markup|modeling|visual)[ -](?:[\w-]+ ){0,2}languages?\b"
    r"|\besolang\b|\b(?:interpreter|compiler|transpiler) for\b|\bDSL\b", re.I)
IMPL = re.compile(r"\b(?:interpreter|compiler|transpiler|transpiles?|compiles? (?:to|down)|vm|virtual machine|jit|bytecode|repl|llvm|codegen|evaluator|runtime)\b", re.I)
RUN = re.compile(
    r"^\s*(?:\$ |> |% )?(?:\./|cargo run|python3? |node |java |go run|dotnet run|npx |npm run|deno |bun |\w[\w.-]*) ?[^\n]{0,200}\b[\w/-]+\."
    r"(?!(?:py|js|json|md|toml|c|h|cpp|java|rs|go|ts|txt|sh|html|git|exe|jar|yml|zip|gz|com|org|io)\b)[a-z]\w{0,11}\b", re.M)
EXAMPLE = re.compile(r"examples?/|hello[ _,-]*world|fibonacci|factorial|fizz ?buzz", re.I)
STUB = re.compile(r"not (?:yet )?(?:implemented|working|functional|usable)|no (?:compiler|interpreter|implementation)(?: yet)?\b|spec(?:ification)? only|(?:only|just) (?:a|the) (?:spec|design|lexer|parser)|coming soon|planned compiler|design (?:phase|stage|document)", re.I)
BLOCK = re.compile(r"^[ \t]*(?:```|~~~)[ \t]*([\w+#.-]*)[^\n]*\n(.*?)^[ \t]*(?:```|~~~)", re.S | re.M)
SHELL = re.compile(r"\s*(\$|git |cd |npm |pip |cargo |make|sudo |brew |\./|├|└|[\w./-]+/\s*\n)")
AI_NOTE = re.compile(r"(?:do not|don't|not allowed|forbidden|prohibited|no)\b[^.\n]{0,60}\b(?:LLMs?|AI (?:agents?|systems?|tools?|assistants?|training|crawlers?|scrap\w+)|train(?:ing)? (?:on|AI|models))|(?:LLMs?|AI (?:agents?|systems?|tools?))\b[^.\n]{0,40}\b(?:must not|may not|should not|do not|not (?:allowed|permitted|welcome))", re.I)


def judge(repo, text):
    """None or why it is not worth a look"""
    name, about, s = repo["full_name"].split("/")[1], repo["description"] or "", text[:60000]
    code = [b for a, b in BLOCK.findall(s) if a.lower() not in HOST and not SHELL.match(b) and len(b.strip()) > 15 and "├" not in b]
    if len(s) < 300:
        return "text too short"
    if COMPANION.search(name):
        return "belongs to another project"
    if re.search(rf"(?:for|of|in|the) (?:the )?{KNOWN} programming language\b", about, re.I) and not code:
        return "about another language"
    if not ITSELF.search(about + "\n" + s[:3000]):
        return "does not call itself a language"
    if not IMPL.search(s) or not repo["language"]:
        return "no implementation"
    if not code and not EXAMPLE.search(s):
        return "no example"
    if not RUN.search(s) and not re.search(r"\brepl\b", s, re.I):
        return "does not say how to run a program"
    if STUB.search(s):
        return "says it is not finished"


PATIENCE = 90 * 60  # seconds for reading in one run; what is left is kept in unread.json for the next one
begun = time.time()
lock = threading.Lock()
pause = [0.0, 60]  # until when to wait, and how long the next pause is


def get(url):
    """status and text; waits when the host asks for a pause, None once the time is used up"""
    while True:
        time.sleep(max(0, pause[0] - time.time()))
        if time.time() - begun > PATIENCE:
            return None
        asked = time.time()
        code, _, body = lib.fetch(url, 400_000, timeout=20)
        if code not in (429, 403, 503):
            return code, body.decode("utf8", "replace")
        with lock:  # the threads run into the same limit together: one pause for all of them
            if asked > pause[0]:
                pause[0] = time.time() + pause[1]
                print(f"the host asks for a pause, waiting {pause[1]} seconds", flush=True)
                pause[1] = min(pause[1] * 2, 900)


def readme(name):
    for f in ("README.md", "readme.md", "README", "README.rst", "Readme.md", "README.adoc", "README.org", "README.txt"):
        answer = get(f"https://raw.githubusercontent.com/{name}/HEAD/{f}")
        if answer is None or answer[0] in (0, 500, 502, 504):
            return None
        if answer[0] == 200:
            pause[1] = 60
            return answer[1]
    return ""


# --- lists kept by others ---
def names_of(source):
    if source == "linguist":
        code, _, b = lib.fetch("https://raw.githubusercontent.com/github-linguist/linguist/HEAD/lib/linguist/languages.yml")
        return [n.strip('"') for n, t in re.findall(r"^(\S[^\n]*):\n(?:[ ]+[^\n]*\n)*?  type: (\w+)", b.decode("utf8", "replace"), re.M) if t in ("programming", "markup")]
    if source == "pldb":
        code, _, b = lib.fetch("https://pldb.io/pldb.json", 60_000_000, timeout=120)
        return [x["name"] for x in json.loads(b)] if code == 200 else []
    if source == "agentlanguages":
        code, _, b = lib.fetch("https://agentlanguages.dev/")
        return sorted({m.removesuffix(".git") for m in re.findall(r"github\.com/([\w.-]+/[\w.-]+)", b.decode("utf8", "replace"))})


def esolangs(since):
    u = "https://esolangs.org/w/api.php?" + urllib.parse.urlencode(dict(action="query", list="categorymembers", cmtitle="Category:Implemented", cmsort="timestamp", cmdir="desc", cmlimit=500, cmprop="title|timestamp", format="json"))
    code, _, b = lib.fetch(u)
    if code != 200:
        return None
    return [x["title"] for x in json.loads(b)["query"]["categorymembers"] if x["timestamp"][:10] >= str(since) and ":" not in x["title"]]


def hackernews(since):
    t = int(time.mktime(since.timetuple()))
    out = {}
    for q in ('"programming language"', '"my language"', "esolang", '"new language"'):
        u = "https://hn.algolia.com/api/v1/search_by_date?" + urllib.parse.urlencode(dict(query=q, tags="show_hn", hitsPerPage=200, numericFilters=f"created_at_i>{t}"))
        code, _, b = lib.fetch(u)
        if code != 200:
            return None
        for h in json.loads(b)["hits"]:
            if h.get("url"):
                out[h["url"]] = h["title"]
    return out


def main():
    langs, ev, repos = lib.languages(), lib.evidence(), lib.load("repos.json")
    rejected, waiting, state = lib.load("rejected.json"), lib.load("candidates.json"), lib.load("state.json")
    dry, quick = "--dry" in sys.argv, "--quick" in sys.argv
    since = datetime.date.fromisoformat(sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else state["last"]) - datetime.timedelta(3)
    listed = {m.lower().removesuffix(".git") for m in lib.GITHUB.findall(json.dumps([langs, ev]))}
    listed |= {r["repo"].lower() for r in repos.values() if r.get("repo")} | {r["repo"].lower() for r in rejected if r["repo"]}
    names = {}
    for x in langs:
        for a in [x["name"], x["id"], *x.get("aliases", [])]:
            names.setdefault(lib.key(a), x["id"])
    refused = {lib.key(r["name"]) for r in rejected}
    waiting = {k: v for k, v in waiting.items() if k.lower() not in listed}
    known = listed | {k.lower() for k in waiting}
    t = [f"## Search since {since}"]

    found = github(since, quick)
    new = [r for k, r in found.items() if k not in known and not r["fork"] and r["size"] and not COURSE.search(r["description"] or "")]
    new += [{"full_name": n, **r} for n, r in lib.load("unread.json").items() if n.lower() not in known and n.lower() not in found]
    good, why, unread = [], {}, {}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for r, text in zip(new, pool.map(lambda r: readme(r["full_name"]), new)):
            if text is None:
                unread[r["full_name"]] = {"description": lib.plain(r["description"], 300), "created_at": r["created_at"], "language": r["language"]}
                continue
            w = judge(r, text)
            if w:
                why[w] = why.get(w, 0) + 1
            else:
                good.append((r, bool(AI_NOTE.search(text[:20000]))))
    good.sort(key=lambda g: g[0]["created_at"], reverse=True)
    rows = []
    for r, note in good:
        n = r["full_name"]
        about = lib.plain(r["description"])
        waiting[n] = {"since": r["created_at"][:7], "found": str(lib.TODAY)[:7], "about": about}
        same = names.get(lib.key(n.split("/")[1]))
        if same:
            waiting[n]["same"] = same
        if note:
            waiting[n]["note"] = "text mentions limits for AI systems, read it first"
        rows.append(f"- [{n}](https://github.com/{n}) ({r['created_at'][:7]}, {lib.plain(r['language'])}): {about or 'no description'}" + (f" **Same name as `{same}`.**" if same else "") + (" **Its text mentions limits for AI systems, read it first.**" if note else ""))
    t.append(f"### New candidates on GitHub ({len(rows)})\n\n{len(found):,} repositories found, {len(new):,} of them new. {len(waiting):,} candidates now wait in `tools/monthly/candidates.json`.")
    if why:
        t[-1] += " Left out: " + ", ".join(f"{n} {w}" for w, n in sorted(why.items(), key=lambda a: -a[1])) + "."
    if unread:
        t[-1] += f" Not read this time, kept for the next run: {len(unread):,}."
    if rows:
        t.append("\n".join(rows[:SHOWN]) + (f"\n- … and {len(rows) - SHOWN} more in the file" if len(rows) > SHOWN else ""))

    fresh = lambda n: lib.key(n) not in names and lib.key(n) not in refused
    for source, title in (("linguist", "GitHub Linguist"), ("pldb", "PLDB"), ("agentlanguages", "agentlanguages.dev")):
        try:
            now = names_of(source)
        except (ValueError, KeyError):
            now = []
        if not now:
            t.append(f"### {title}\n\nNo answer this time.")
            continue
        seen = set(state["seen"].get(source, []))
        add = [n for n in now if n not in seen and (n.lower() not in known if source == "agentlanguages" else fresh(n))]
        state["seen"][source] = sorted(seen | set(now))
        if add:
            t.append(f"### New on {title} ({len(add)})\n\n" + "\n".join(f"- {lib.plain(n.replace('/', ' / ') if source == 'agentlanguages' else n)}" for n in add[:SHOWN]))
    eso = esolangs(since)
    if eso is None:
        t.append("### Esolangs\n\nNo answer this time.")
    elif (eso := [n for n in eso if fresh(n)]):
        t.append(f"### New on Esolangs with an implementation ({len(eso)})\n\n" + "\n".join(f"- {lib.plain(n)}" for n in eso[:SHOWN]))
    hn = hackernews(since)
    if hn is None:
        t.append("### Hacker News\n\nNo answer this time.")
    else:
        urls = {re.sub(r"^https?://(www\.)?", "", x["url"].lower()).strip("/") for x in langs}
        had = lambda u: re.sub(r"^https?://(www\.)?", "", u.lower()).strip("/") in urls or ((m := lib.GITHUB.match(u)) and m[1].lower() in known)
        hn = [(u, h) for u, h in hn.items() if not had(u)]
        if hn:
            t.append(f"### Show HN ({len(hn)})\n\n" + "\n".join(f"- {lib.plain(h)}: `{re.sub(r'[^!-_a-z~]', '', u)[:150]}`" for u, h in hn[:SHOWN]))
    if failed:
        t.append(f"### Failed queries ({len(failed)})\n\nThe search did not answer to {len(failed)} queries; the next run starts from the same day.")
    elif not quick:
        state["last"] = str(lib.TODAY)
    if not dry:
        lib.save_lines(lib.HERE / "candidates.json", dict(sorted(waiting.items(), key=lambda a: a[1]["since"], reverse=True)))
        lib.save_lines(lib.HERE / "unread.json", dict(sorted(unread.items())))
        (lib.HERE / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=0) + "\n", "utf8")
    lib.report("2-new", "\n\n".join(t))


if __name__ == "__main__":
    main()
