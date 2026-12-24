# Reference

## Scoring

Notes are scored from 0-100, where **lower scores indicate weaker content**:

| Penalty | Condition | Points |
|---------|-----------|--------|
| Very short content | < 120 characters | -30 |
| Low word count | < 30 words | -20 |
| Low unique ratio | < 25% unique words | -20 |
| High stopword ratio | > 65% stopwords | -10 |
| No structure/links | No headings AND no outlinks | -10 |
| Single paragraph | No code/lists/checkboxes, < 100 words | -10 |
| Old and isolated | > 90 days old, no backlinks | -10 |
| Random filename | Matches patterns like "Untitled", "IMG_*" | -10 |

**Candidates for cleanup**: Notes with score ≤ 35

## Output files

### CSV Format (Default)

#### `audits/meaning_audit.csv`
Complete analysis results with these fields:
- `path`: Relative path from vault root
- `bytes`, `chars`, `words`: Content size metrics
- `unique_words`, `unique_ratio`: Vocabulary diversity
- `stopword_ratio`: Proportion of common words
- `headings`: Number of markdown headings
- `backlinks_count`, `outlinks_count`: Link connectivity
- `checklist_count`, `codeblock_count`: Structure elements
- `created`, `modified`: File timestamps
- `score`: Final meaning score (0-100)
- `reasons`: Explanation of score penalties

### Markdown Table Format (Alternative)

#### `audits/meaning_audit.md`
A comprehensive markdown file containing:
- **Summary statistics**: Total files, average score, low-meaning count
- **Results table**: Sortable table with all audit metrics and clickable links to original files
- **Low-meaning notes section**: Highlighted list of notes needing attention (score ≤ 35)
- **Proper frontmatter**: YAML properties for Obsidian organization (`tags: [meaning_audit, vault_analysis]`)

### `audits/meaning_actions.log`
Detailed log of all actions taken during tagging or archiving operations.

## Action modes

### Tag Mode (`--tag`)
Adds YAML frontmatter to candidate files:
```yaml
---
status: trash_candidate
tags: [trash_candidate]
---
```
- Preserves existing frontmatter
- Merges with existing tags
- Safe for manual review workflow

### Archive Mode (`--archive`)
Moves files to organized archive structure:
```
_archive/
└── weak_notes/
    └── 2025/
        └── 01/
            └── [original directory structure]
```
- Maintains relative directory structure
- Organized by current year/month
- Files can be restored if needed

## Safety

### Protected Notes
Notes are automatically skipped if they contain these frontmatter tags:
- `keep`: Manually marked to keep
- `permanent`: Core knowledge
- `literature`: Research references
- `project`: Active project materials

### Excluded Directories
These directories are never processed:
- `.obsidian` (Obsidian configuration)
- `Templates` (Note templates)
- `Attachments` (Media files)
- `_archive` (Already archived)
- `Daily` (Daily notes)
- `node_modules`, `.git` (Development folders)

### Confirmation Prompts
`make tag` and `make archive` ask you to confirm first. Running `meaning_actions.py` directly does not.

### Atomic Operations
Files are written to temporary locations first, then renamed to prevent corruption during interruptions.

## Examples

### Finding Empty Notes
```bash
# Run audit and filter for score 0
python3 scripts/meaning_audit.py /path/to/vault
grep ",0," audits/meaning_audit.csv
```

### Batch Processing Workflow
```bash
# 1. Audit the vault
make audit VAULT_PATH=~/Documents/MyVault

# 2. Review candidates
head -50 audits/meaning_audit.csv

# 3. Tag for manual review (safer)
make tag VAULT_PATH=~/Documents/MyVault

# 4. Or archive directly (more aggressive)
make archive VAULT_PATH=~/Documents/MyVault
```

### Custom Scoring Threshold
To use a different threshold (e.g., 50 instead of 35), modify the condition in `meaning_actions.py`:
```python
if int(row['score']) <= 50:  # Changed from 35
    candidates.append(row)
```

## Troubleshooting

### Common Issues

**"No audit results found"**
- Run `make audit` first
- Ensure CSV file exists in `audits/meaning_audit.csv`

**"File not found" errors**
- Check that vault path is correct
- Ensure files weren't moved/deleted since audit

**Permission denied**
- Make scripts executable: `chmod +x scripts/*.py`
- Check file permissions in vault directory

### File Encoding
The tool handles UTF-8 encoded files. If you encounter encoding errors:
1. Check file encoding with `file -I filename.md`
2. Convert if necessary: `iconv -f ISO-8859-1 -t UTF-8 file.md`

### Large Vaults
For vaults with thousands of files:
- The tool processes ~50 files per progress update
- Memory usage scales linearly with vault size
- Consider running on subsets using directory exclusions

## Advanced use

### Custom Exclusions
To exclude additional directories, modify the `excluded_dirs` set in `meaning_audit.py`:
```python
self.excluded_dirs = {'.obsidian', 'Templates', 'YourCustomDir'}
```

### Scoring Adjustments
Modify scoring penalties in the `calculate_score()` method to fit your needs.

### Integration
The CSV output can be imported into spreadsheet applications for advanced analysis or custom filtering.
