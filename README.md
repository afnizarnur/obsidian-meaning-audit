<div align="center">
  <img src=".github/icon.svg" width="90" alt="">
  <h1>Obsidian Meaning Audit</h1>
  <p>Find the low-value notes in your Obsidian vault, then tag or archive them.</p>
  <p><a href="docs/reference.md#scoring">Scoring</a> · <a href="docs/reference.md">Reference</a></p>
</div>

## Install

You need Python 3.6 or later and nothing else. Make is optional.

```bash
git clone https://github.com/afnizarnur/obsidian-meaning-audit.git
cd obsidian-meaning-audit
```

> [!IMPORTANT]
> Back up your vault before you tag or archive notes.

## Use

1. Score every note. The results go to `audits/meaning_audit.csv`:

```bash
make audit VAULT_PATH=/path/to/vault
```

2. Look through the results. Notes score from 0 to 100, and 35 or lower means weak content.

3. Tag the weak notes to review by hand, or move them to `_archive`. Both ask you to confirm first:

```bash
make tag VAULT_PATH=/path/to/vault
make archive VAULT_PATH=/path/to/vault
```

Add `FORMAT=bases` to the audit to get a Markdown table you can open in Obsidian.

## What it skips

- Notes tagged `keep`, `permanent`, `literature` or `project`
- The `.obsidian`, `Templates`, `Attachments`, `Daily` and `_archive` folders

Every change is written to `audits/meaning_actions.log`.

## Without Make

The tag and archive commands start right away here, without asking you to confirm:

```bash
python3 scripts/meaning_audit.py /path/to/vault
python3 scripts/meaning_actions.py audits/meaning_audit.csv --tag
python3 scripts/meaning_actions.py audits/meaning_audit.csv --archive
```

## Develop

`scripts/meaning_audit.py` scores the notes and `scripts/meaning_actions.py` tags or archives them. Test on a copy of a vault, keep the CSV format working, log what new features do, and update the [scoring notes](docs/reference.md#scoring) when it changes.

## License

[MIT](LICENSE) © [Afnizar Nur Ghifari](https://afnizarnur.com). Feel free to change and share it.
