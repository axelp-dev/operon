# Operon — Getting Started Guide (SOP)

This guide walks you through creating a new research project in Operon, running your first literature search, reviewing the results, and exporting them to Zotero.

## Step 1 — Create a Project

Choose a short name without spaces or special characters (e.g. `human-space`).

```bash
operon profile init human-space
```

A text editor will automatically open the project's configuration file (`data/profiles/human-space.toml`).

## Step 2 — Define Your Research Topic

In this file, you only need to edit **4 sections**:

1. **`[project]`**: project name and a brief description of your study.
2. **`[prompt] -> context`**: explain to the AI what makes a great paper (**score 5**), a closely related paper (**score 4**), a useful methodological paper (**score 3**), and what is **off-topic** (**score 0**). The clearer your examples and counter-examples, the less noise you will get.
3. **`[prompt] -> query_generation`**: set the high-level rules for generating new queries (keep them simple using uppercase `AND` / `OR`).
4. **`[search] -> seed_queries`**: write 1 or 2 simple starting queries to kick off the search (e.g. `"(space radiation OR cosmic rays) AND (spatial shuttle OR ISS)"`).

Save and close the editor: Operon automatically validates the file syntax and activates your project.

## Step 3 — Run Your First Search (`search`)

```bash
operon library search --max-iter 5
```

Operon will run up to 5 search waves:
- It automatically queries PubMed, Europe PMC, and OpenAlex.
- It scores each new abstract from `0` to `5`.
- It keeps papers scoring `>= 3` in `data/<project>/index.json` and stores the rest in `data/<project>/history.json` (so they are never evaluated twice).

*Tip:* If you want to test a specific query without editing the configuration file:
```bash
operon library search --max-iter 1 -q "(your query AND keywords)"
```

## Step 4 — Check Corpus Status (`status`)

```bash
operon library status
```

This command displays:
- the number of accepted and rejected papers,
- the score distribution (`5★`, `4★`, `3★`...),
- the yield of recent runs,
- an **automatic tip** recommending whether to run `search` again or move on to `snowball`.

## Step 5 — Expand to Foundational Papers (`snowball`)

Once you have a solid core of highly relevant papers (`score >= 4`), run a co-citation search:

```bash
operon library snowball
```

Operon checks which references your top papers cite in common, fetches the most co-cited ones, and evaluates them. It is the best way to avoid missing foundational works.

## Step 6 — Export to Zotero (`export`)

To export your bibliography for Zotero:

```bash
operon library export --min-score 3
```

This generates `data/<project>/library.bib`. In Zotero, go to **File > Import...**, select the `.bib` file, and all your curated papers (with DOIs and metadata) will appear in a new collection.

*Note:* To switch between projects later, run `operon profile list` and then `operon profile use <project-name>`.
