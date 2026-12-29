"""Collects what is needed to check candidates, in packages of 50, into tools/monthly/work/ (not committed).

    python3 tools/monthly/collect.py PACKAGE owner/name ...   these repositories, as package PACKAGE
    python3 tools/monthly/collect.py --next 300               the newest 300 of candidates.json that no package holds yet
    python3 tools/monthly/collect.py --get URL [regex]        one more page, to quote from it
    python3 tools/monthly/collect.py --known NAME             entries and rejected names like this one

A package is a text to read (NN.txt) and the numbers for add.py (NN.json). CHECK.md says how to read it."""
import concurrent.futures, collections, hashlib, json, re, sys, tempfile
import check, count, lib

WORK = lib.HERE / "work"
SIZE = 50


def stored(url):
    return WORK / "text" / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".json")


def page(url):
    """the texts of a page, kept so that add.py compares quotes with what was read"""
    f = stored(url)
    if not f.exists():
        texts, wrong = check.read(url)
        if wrong:
            return None
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"url": url, "read": str(lib.TODAY), "texts": texts}, ensure_ascii=False), "utf8")
    return json.loads(f.read_text("utf8"))["texts"]


def known(name, langs, rejected):
    k = lib.key(name)
    out = [f"{x['id']} ({x['name']}, {x['year']}, {x['url']}): {x['about'][:110]}" for x in langs if k and k in {lib.key(re.sub(r" \(.*", "", n)) for n in [x["name"], *x.get("aliases", [])]}]
    return out + [f"{r['kind']}: {r['name']} {r['repo'] or ''}: {r['why']}" for r in rejected if k and lib.key(r["name"]) == k]


def collect(repo):
    """(numbers, text) of one repository, or (None, reason)"""
    url = count.url_of(repo)
    with tempfile.TemporaryDirectory(prefix="collect") as d:
        try:
            if count.git("clone", "-q", "--bare", "--single-branch", "--filter=tree:0", "--", url, d + "/r", timeout=300).returncode:
                return None, "repository not reachable"
            if count.git("clone", "-q", "--bare", "--depth", "1", "--filter=blob:none", "--", url, d + "/t", timeout=300).returncode:
                return None, "repository not reachable"
            run = lambda f, *a: count.git("-C", d + f, *a).stdout.decode("utf8", "replace").split("\n")
            o = {"repo": repo, **count.history(d + "/r"), "head": run("/r", "rev-parse", "HEAD")[0]}
            if not o["n"]:
                return None, "empty repository"
            tags = [t for t in run("/r", "tag", "--sort=-creatordate") if t]
            first = run("/r", "log", "--reverse", "--format=%an")[0]
            files = [f for f in run("/t", "ls-tree", "-r", "--name-only", "HEAD") if f]
        except Exception as e:  # too large or too slow
            return None, type(e).__name__
    kinds = collections.Counter(re.search(r"\.\w+$|$", f)[0] for f in files)
    shown = [f for f in files if re.search(r"(^|/)(examples?|samples?|demos?|tests?|programs?|src|lib|std)/", f, re.I)]
    text = [f"GIT {repo}: {o['n']} commits, first {o['first']}, last {o['last']}, first author {first!r}, {len(tags)} tags: {', '.join(tags[:3]) or 'none'}",
            f"FILES {len(files)}: " + ", ".join(f"{n} {k or 'without ending'}" for k, n in kinds.most_common(9)) + " | " + ", ".join(shown[:: max(1, len(shown) // 12)][:12])]
    readme = sorted((f for f in files if re.search(r"(^|/)readme[^/]*$", f, re.I)), key=lambda f: (f.count("/"), len(f)))[:1]
    sources = []
    for f in readme:
        u = f"https://raw.githubusercontent.com/{repo}/HEAD/{f}"
        texts = page(u)
        if texts:
            sources.append(u)
            t = re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", texts[0]))
            late = [l[:220] for l in t[2600:].split("\n") if re.search(r"(?i)\b(static(ally)?|dynamic(ally)?)[- ]typed|not (yet )?production|experimental|\balpha\b|claude|codex|chatgpt|written (by|with) (an? )?(ai|llm)|vibe|created by|author|fork(ed)? of|https://[\w.-]+\.(dev|org|io|com)/?\)|v?1\.\d+\.\d", l)][:6]
            text.append(f"--- S1 {u} ({len(t)} characters)\n{t[:2600]}" + "".join("\n[later line] " + l for l in late))
    o.update(S=sources, tags=len(tags), ext={k: n for k, n in kinds.items() if k and n > 2})
    return o, "\n".join(text)


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    langs, rejected, waiting = lib.languages(), lib.load("rejected.json"), lib.load("candidates.json")
    if a[0] == "--get":
        texts = page(a[1])
        lines = [l for l in "\n".join(texts or ["no answer"]).split("\n") if l.strip()]
        if len(a) > 2:
            lines = [l for l in lines if re.search(a[2], l, re.I)][:25]
        return print("\n".join(l[:500] for l in lines)[:5000])
    if a[0] == "--known":
        return print("\n".join(known(" ".join(a[1:]), langs, rejected)) or "nothing")
    if a[0] == "--next":
        done = max([int(p.stem) for p in WORK.glob("*.json") if p.stem.isdigit()] or [0])
        begun = {x["repo"] for f in WORK.glob("*.json") if ".answers" not in f.name for x in json.loads(f.read_text("utf8"))}
        repos = [r for r in waiting if r not in begun][: int(a[1])]
        packages = {f"{done + 1 + k // SIZE:02d}": repos[k : k + SIZE] for k in range(0, len(repos), SIZE)}
    else:
        packages = {a[0]: a[1:]}
    ev = json.dumps(lib.evidence()).lower()
    heads = {r["head"]: i for i, r in lib.load("repos.json").items() if r.get("head")}
    WORK.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        for p, repos in packages.items():
            text, numbers = [], []
            for n, (repo, (o, t)) in enumerate(zip(repos, pool.map(collect, repos)), 1):
                same = known(repo.split("/")[1], langs, rejected)
                if o and o["head"] in heads:
                    same.insert(0, "THE SAME HISTORY AS " + heads[o["head"]] + ": moved or copied")
                if f"/{repo.lower()}/" in ev or f'/{repo.lower()}"' in ev:
                    same.insert(0, "THIS REPOSITORY IS CITED IN THE DIRECTORY")
                text.append(f"######## {n} {repo}\nabout: {waiting.get(repo, {}).get('about', '')}\n" + "".join(f"SAME NAME {s}\n" for s in same) + (t if o else "NOT READ: " + t))
                numbers.append({"name": repo.split("/")[1], "repo": repo, "S": [], **(o or {"failed": t})})
            (WORK / f"{p}.txt").write_text("\n\n".join(text), "utf8")
            (WORK / f"{p}.json").write_text(json.dumps(numbers, ensure_ascii=False), "utf8")
            print(p, len(repos), "candidates,", sum("failed" in x for x in numbers), "not read,", sum(map(len, text)), "characters", flush=True)


if __name__ == "__main__":
    main()
