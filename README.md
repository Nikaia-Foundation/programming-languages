# Programming languages

A searchable directory of programming languages, AI languages and other computer
languages: query, markup, configuration, shader, hardware, proof and esoteric ones.

Live at <https://languages.nikaia-lang.org>. It is a static site without a build step or dependencies.

| File | Content |
| --- | --- |
| `index.html` | the page |
| `assets/app.js` | search, filters, timeline |
| `assets/style.css` | styling, light and dark |
| `data/languages.json` | every entry |

## Run it locally

```sh
python3 -m http.server 8000
```

Then open <http://localhost:8000>. Opening `index.html` directly does not work, because
browsers do not load the JSON file from `file://`.

## Publishing

Every push to `main` is published to <https://languages.nikaia-lang.org> by Cloudflare
Workers Builds. The settings are in `wrangler.jsonc`; `.assetsignore` lists the files that
are not published.

## Add a language

Add an object to `data/languages.json` and open a pull request.

```json
{
  "id": "rust",
  "name": "Rust",
  "aliases": [],
  "year": 2012,
  "categories": ["general"],
  "paradigms": ["imperative", "functional", "concurrent"],
  "typing": "static",
  "by": "Graydon Hoare, Mozilla",
  "extensions": [".rs"],
  "url": "https://www.rust-lang.org",
  "influences": ["C++", "OCaml", "Haskell"],
  "about": "Memory safety without a garbage collector, through ownership and borrowing."
}
```

- `id`: unique, lower case letters, digits and hyphens. `…/#rust` links to the entry.
- `aliases`: other words people search for, such as `golang` or `js`.
- `year`: first public appearance.
- `categories`: one or more of `general`, `ai`, `data`, `science`, `web`, `markup`, `shell`,
  `config`, `build`, `gpu`, `lowlevel`, `hardware`, `proof`, `blockchain`, `edu`, `creative`,
  `esoteric`. The labels are in `assets/app.js`.
- `paradigms`: any of `imperative`, `functional`, `object-oriented`, `logic`, `concurrent`,
  `array`, `declarative`, `stack-based`, `probabilistic`, `dataflow`.
- `typing`: `static`, `dynamic`, `gradual` or `none`.
- `influences`: names exactly as in the list, so that they become links.
- `url`: the official site, or Wikipedia if there is none.
