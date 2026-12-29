"""Corrects the address of listed projects whose repository has moved.

    python3 tools/monthly/move.py ID NEW-OWNER/NAME [ID NEW-OWNER/NAME ...]

Changes the entry, its evidence and repos.json, but only if the old and the new address answer with
the same last commit. Links to other places stay as they are, even if the old owner's name is in them.
Whether the language has a new name too, and whether the quotes still stand, is for a person to see."""
import json, re, sys
import count, lib


def head(repo):
    r = count.git("ls-remote", "--", count.url_of(repo), "HEAD", timeout=60)
    return r.stdout.decode().split("\t")[0] if not r.returncode else ""


def moved(value, old, new):
    """value (anything JSON can hold) with every address of the repository old changed to new"""
    text = json.dumps(value, ensure_ascii=False)
    text = re.sub(r"(?i)(//(?:www\.)?github\.com/|//raw\.githubusercontent\.com/)" + re.escape(old) + r"(?=(?:\.git)?(?!-|\.?\w))", lambda m: m[1] + new, text)
    return json.loads(text)


def main():
    args = sys.argv[1:]
    if not args or len(args) % 2:
        sys.exit(__doc__)
    langs, ev, repos = lib.languages(), lib.evidence(), lib.load("repos.json")
    entry = {x["id"]: x for x in langs}
    for i, new in zip(args[::2], args[1::2]):
        if i not in entry or not (repos.get(i) or {}).get("repo") or not re.fullmatch(r"[\w.-]+/[\w.-]+", new):
            sys.exit(f"{i}: no such entry, no repository, or the new address is not OWNER/NAME")
        old = repos[i]["repo"]
        was, now = head(old), head(new)
        if not now or (was or repos[i].get("head")) != now:
            sys.exit(f"{i}: {old} and {new} do not have the same last commit, nothing changed. Compare the histories.")
        x = entry[i]
        x["url"] = moved(x["url"], old, new)
        if x["by"] == old.split("/")[0] + " (GitHub)":
            x["by"] = new.split("/")[0] + " (GitHub)"
        ev[i] = moved(ev[i], old, new)
        for s in ev[i]:  # titles name the repository without its address
            s["title"] = re.sub(r"(?i)(?<![\w./-])" + re.escape(old) + r"(?![\w-])", lambda m: new, s["title"])
        repos[i]["repo"] = new
        print(f"{i}: {old} → {new}, {x['url']}, {x['by']}")
    lib.save(langs, ev)
    lib.save_lines(lib.HERE / "repos.json", repos)


if __name__ == "__main__":
    main()
