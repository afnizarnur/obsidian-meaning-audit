#!/usr/bin/env python3
"""
Obsidian Vault Meaning Audit Tool
Scans markdown files to identify low-meaning notes for potential cleanup.
"""

import os
import sys
import csv
import re
import tempfile
import argparse
from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict


class VaultAuditor:
    def __init__(self, vault_path):
        self.vault_path = Path(vault_path).resolve()
        self.excluded_dirs = {'.obsidian', 'Templates', 'Attachments', '_archive', 
                             'Daily', 'node_modules', '.git'}
        self.stopwords = {
            'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 
            'with', 'by', 'from', 'up', 'about', 'into', 'through', 'during',
            'before', 'after', 'above', 'below', 'between', 'among', 'under',
            'over', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have',
            'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 
            'should', 'may', 'might', 'must', 'can', 'shall', 'a', 'an', 'this',
            'that', 'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 
            'they', 'me', 'him', 'her', 'us', 'them', 'my', 'your', 'his',
            'her', 'its', 'our', 'their', 'not', 'no', 'yes', 'so', 'as',
            'if', 'when', 'where', 'why', 'how', 'what', 'who', 'which'
        }
        self.note_links = defaultdict(list)  # path -> list of linked paths
        self.backlinks = defaultdict(int)    # path -> count of incoming links
        
    def should_skip_path(self, path):
        """Check if path should be skipped based on exclusion rules."""
        path_str = str(path)
        for excluded in self.excluded_dirs:
            if f"/{excluded}/" in path_str or path_str.endswith(f"/{excluded}"):
                return True
        return False
    
    def extract_frontmatter(self, content):
        """Extract YAML frontmatter from markdown content."""
        frontmatter = {}
        if content.startswith('---\n'):
            end_idx = content.find('\n---\n', 4)
            if end_idx != -1:
                fm_content = content[4:end_idx]
                # Simple YAML parsing for tags
                for line in fm_content.split('\n'):
                    line = line.strip()
                    if line.startswith('tags:'):
                        tags_str = line[5:].strip()
                        if tags_str.startswith('[') and tags_str.endswith(']'):
                            tags_str = tags_str[1:-1]
                        frontmatter['tags'] = [tag.strip(' "\'') for tag in tags_str.split(',') if tag.strip()]
                    elif ':' in line and not line.startswith('#'):
                        key, value = line.split(':', 1)
                        frontmatter[key.strip()] = value.strip(' "\'')
                return frontmatter, content[end_idx + 5:]
        return frontmatter, content
    
    def has_protected_tags(self, frontmatter):
        """Check if note has protected tags."""
        protected_tags = {'keep', 'permanent', 'literature', 'project'}
        tags = frontmatter.get('tags', [])
        if isinstance(tags, str):
            tags = [tags]
        return any(tag.lower() in protected_tags for tag in tags)
    
    def build_link_map(self, md_files):
        """Build a map of all notes and their links for backlink counting."""
        title_to_path = {}
        
        # First pass: build title -> path mapping
        for md_path in md_files:
            try:
                with open(md_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Use filename without extension as default title
                title = md_path.stem
                title_to_path[title] = md_path
                
                # Look for explicit title in frontmatter or first heading
                frontmatter, body = self.extract_frontmatter(content)
                if 'title' in frontmatter:
                    title_to_path[frontmatter['title']] = md_path
                
                # Check first heading
                first_heading = re.search(r'^#+ (.+)$', body, re.MULTILINE)
                if first_heading:
                    title_to_path[first_heading.group(1).strip()] = md_path
                    
            except (UnicodeDecodeError, OSError):
                continue
        
        # Second pass: find all links and build backlink counts
        for md_path in md_files:
            try:
                with open(md_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Find wiki links [[...]]
                wiki_links = re.findall(r'\[\[([^\]]+)\]\]', content)
                for link in wiki_links:
                    # Handle [[title|display]] format
                    link_title = link.split('|')[0].strip()
                    if link_title in title_to_path:
                        target_path = title_to_path[link_title]
                        self.note_links[md_path].append(target_path)
                        self.backlinks[target_path] += 1
                
                # Find markdown links [text](...)
                md_links = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', content)
                for display, url in md_links:
                    # Only count internal links (not URLs)
                    if not url.startswith(('http', 'https', 'ftp', 'mailto')):
                        # Try to resolve relative path
                        link_path = (md_path.parent / url).resolve()
                        if link_path.exists() and link_path.suffix == '.md':
                            self.note_links[md_path].append(link_path)
                            self.backlinks[link_path] += 1
                            
            except (UnicodeDecodeError, OSError):
                continue
    
    def looks_like_random_filename(self, filename):
        """Check if filename looks auto-generated or low-effort."""
        name = filename.lower()
        patterns = [
            r'^img_\d+',
            r'^pasted image',
            r'^untitled',
            r'^note \d{4}-\d{2}-\d{2}',
            r'^screenshot',
            r'^screen shot',
            r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}',
        ]
        return any(re.match(pattern, name) for pattern in patterns)
    
    def analyze_note(self, md_path):
        """Analyze a single markdown note and return metrics."""
        try:
            with open(md_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except (UnicodeDecodeError, OSError) as e:
            return None
        
        # Get file stats
        stat = md_path.stat()
        created = datetime.fromtimestamp(stat.st_birthtime if hasattr(stat, 'st_birthtime') else stat.st_ctime)
        modified = datetime.fromtimestamp(stat.st_mtime)
        
        # Parse frontmatter
        frontmatter, body = self.extract_frontmatter(content)
        
        # Skip protected notes
        if self.has_protected_tags(frontmatter):
            return None
        
        # Basic metrics
        bytes_size = len(content.encode('utf-8'))
        chars = len(content)
        
        # Word analysis
        words = re.findall(r'\b\w+\b', body.lower())
        word_count = len(words)
        unique_words = len(set(words))
        unique_ratio = unique_words / max(word_count, 1)
        
        # Stopword ratio
        stopword_count = sum(1 for word in words if word in self.stopwords)
        stopword_ratio = stopword_count / max(word_count, 1)
        
        # Structure analysis
        headings = len(re.findall(r'^#+', body, re.MULTILINE))
        codeblocks = len(re.findall(r'```', body))
        checklists = len(re.findall(r'^\s*- \[[ x]\]', body, re.MULTILINE))
        
        # Link analysis
        outlinks_count = len(self.note_links.get(md_path, []))
        backlinks_count = self.backlinks.get(md_path, 0)
        
        return {
            'path': str(md_path.relative_to(self.vault_path)),
            'bytes': bytes_size,
            'chars': chars,
            'words': word_count,
            'unique_words': unique_words,
            'unique_ratio': round(unique_ratio, 3),
            'stopword_ratio': round(stopword_ratio, 3),
            'headings': headings,
            'backlinks_count': backlinks_count,
            'outlinks_count': outlinks_count,
            'checklist_count': checklists,
            'codeblock_count': codeblocks // 2,  # Divide by 2 since we count opening and closing
            'created': created.isoformat(),
            'modified': modified.isoformat(),
        }
    
    def calculate_score(self, metrics):
        """Calculate meaning score (0-100, lower = weaker)."""
        score = 100
        reasons = []
        
        # Very short content
        if metrics['chars'] < 120:
            score -= 30
            reasons.append('very_short_content')
        
        # Low word count
        if metrics['words'] < 30:
            score -= 20
            reasons.append('low_word_count')
        
        # Low unique word ratio
        if metrics['unique_ratio'] < 0.25:
            score -= 20
            reasons.append('low_unique_ratio')
        
        # High stopword ratio
        if metrics['stopword_ratio'] > 0.65:
            score -= 10
            reasons.append('high_stopword_ratio')
        
        # No headings and no links
        if metrics['headings'] == 0 and metrics['outlinks_count'] == 0:
            score -= 10
            reasons.append('no_structure_or_links')
        
        # Only one short paragraph (no code/lists/checkboxes)
        if (metrics['codeblock_count'] == 0 and 
            metrics['checklist_count'] == 0 and
            metrics['headings'] <= 1 and
            metrics['words'] < 100):
            score -= 10
            reasons.append('single_short_paragraph')
        
        # Old and untouched (no backlinks)
        created = datetime.fromisoformat(metrics['created'])
        if (datetime.now() - created > timedelta(days=90) and 
            metrics['backlinks_count'] == 0):
            score -= 10
            reasons.append('old_and_isolated')
        
        # Random-looking filename
        if self.looks_like_random_filename(Path(metrics['path']).stem):
            score -= 10
            reasons.append('random_filename')
        
        return max(0, score), reasons
    
    def audit_vault(self):
        """Main audit function."""
        print(f"Auditing vault: {self.vault_path}")
        
        # Find all markdown files
        md_files = []
        for md_path in self.vault_path.rglob("*.md"):
            if not self.should_skip_path(md_path):
                md_files.append(md_path)
        
        print(f"Found {len(md_files)} markdown files to analyze")
        
        # Build link maps
        print("Building link maps...")
        self.build_link_map(md_files)
        
        # Analyze each file
        print("Analyzing files...")
        results = []
        for i, md_path in enumerate(md_files):
            if i % 50 == 0:
                print(f"  Progress: {i}/{len(md_files)}")
            
            metrics = self.analyze_note(md_path)
            if metrics:  # Skip protected notes
                score, reasons = self.calculate_score(metrics)
                metrics['score'] = score
                metrics['reasons'] = ', '.join(reasons)
                results.append(metrics)
        
        print(f"Analysis complete. {len(results)} files analyzed.")
        return results
    
    def write_bases(self, results, output_path):
        """Write results as a markdown table in Obsidian-friendly format."""
        # Sort by score (ascending - lowest scores first)
        results.sort(key=lambda x: x['score'])
        
        # Write to temporary file first, then rename (atomic operation)
        temp_path = output_path.with_suffix('.tmp')
        try:
            with open(temp_path, 'w', encoding='utf-8') as f:
                # Write frontmatter
                f.write("---\n")
                f.write("title: Meaning Audit Results\n")
                f.write("type: meaning_audit\n")
                f.write(f"date: {datetime.now().isoformat()}\n")
                f.write("tags:\n")
                f.write("  - meaning_audit\n")
                f.write("  - vault_analysis\n")
                f.write("---\n\n")
                
                # Write header
                f.write("# Obsidian Meaning Audit Results\n\n")
                f.write(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                
                # Summary stats
                total_files = len(results)
                avg_score = sum(r['score'] for r in results) / total_files if total_files > 0 else 0
                low_meaning_count = sum(1 for r in results if r['score'] <= 35)
                
                f.write("## Summary\n\n")
                f.write(f"- **Total files analyzed:** {total_files}\n")
                f.write(f"- **Average score:** {avg_score:.1f}\n")
                f.write(f"- **Files with score ≤ 35:** {low_meaning_count}\n\n")
                
                # Write table header
                f.write("## Audit Results\n\n")
                f.write("| Score | File | Words | Chars | Unique% | Stop% | H | L | Reasons |\n")
                f.write("|-------|------|-------|-------|---------|-------|---|---|----------|\n")
                
                # Write each result as a table row
                for result in results:
                    # Create clickable link with shortened display text
                    file_name = Path(result['path']).name
                    # Truncate filename if too long for display
                    display_name = file_name
                    if len(display_name) > 25:
                        display_name = display_name[:22] + "..."
                    
                    # Escape any pipe characters for table safety
                    safe_path = result['path'].replace('|', '&#124;')
                    safe_display = display_name.replace('|', '&#124;')
                    path_link = f"[[{safe_path}|{safe_display}]]"
                    
                    # Format percentages (shorter)
                    unique_pct = f"{result['unique_ratio']*100:.0f}%"
                    stopword_pct = f"{result['stopword_ratio']*100:.0f}%"
                    
                    # Format link counts (shortened)
                    links = f"{result['outlinks_count']}/{result['backlinks_count']}"
                    
                    # Truncate and escape reasons if too long
                    reasons = result['reasons'].replace('|', '&#124;').replace('_', ' ')
                    if len(reasons) > 20:
                        reasons = reasons[:17] + "..."
                    
                    f.write(f"| {result['score']} | {path_link} | {result['words']} | {result['chars']} | {unique_pct} | {stopword_pct} | {result['headings']} | {links} | {reasons} |\n")
                
                # Add low-meaning notes section
                if low_meaning_count > 0:
                    f.write(f"\n## Low Meaning Notes (Score ≤ 35)\n\n")
                    f.write(f"Found {low_meaning_count} notes that may need attention:\n\n")
                    
                    for result in results:
                        if result['score'] <= 35:
                            f.write(f"- **{result['score']}** - [[{result['path']}]] ({result['reasons']})\n")
                
                # Add notes section
                f.write("\n## Notes\n\n")
                f.write("- **Score Range:** 0-100 (lower scores indicate weaker content)\n")
                f.write("- **Candidates for cleanup:** Notes with score ≤ 35\n")
                f.write("- **Column Legend:**\n")
                f.write("  - **H** = Headings count\n")
                f.write("  - **L** = Links (Outgoing/Incoming)\n")
                f.write("  - **Stop%** = Stopword percentage\n")
                f.write("- **Protected notes** (tagged with `keep`, `permanent`, `literature`, `project`) are excluded\n")
            
            # Atomic rename
            temp_path.rename(output_path)
            print(f"Results written to: {output_path}")
            
        except Exception as e:
            if temp_path.exists():
                temp_path.unlink()
            raise e

    def write_csv(self, results, output_path):
        """Write results to CSV file."""
        fieldnames = [
            'path', 'bytes', 'chars', 'words', 'unique_words', 'unique_ratio',
            'stopword_ratio', 'headings', 'backlinks_count', 'outlinks_count',
            'checklist_count', 'codeblock_count', 'created', 'modified', 'score', 'reasons'
        ]
        
        # Sort by score (ascending - lowest scores first)
        results.sort(key=lambda x: x['score'])
        
        # Write to temporary file first, then rename (atomic operation)
        temp_path = output_path.with_suffix('.tmp')
        try:
            with open(temp_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(results)
            
            # Atomic rename
            temp_path.rename(output_path)
            print(f"Results written to: {output_path}")
            
        except Exception as e:
            if temp_path.exists():
                temp_path.unlink()
            raise e

    def write_results(self, results, output_path, format_type='csv'):
        """Write results in the specified format."""
        if format_type == 'bases':
            self.write_bases(results, output_path)
        else:
            self.write_csv(results, output_path)


def main():
    parser = argparse.ArgumentParser(description='Obsidian Vault Meaning Audit Tool')
    parser.add_argument('vault_path', help='Path to your Obsidian vault')
    parser.add_argument('--format', choices=['bases', 'csv'], default='csv',
                       help='Output format: csv (default) or bases')
    
    args = parser.parse_args()
    
    if not os.path.isdir(args.vault_path):
        print(f"Error: {args.vault_path} is not a directory")
        sys.exit(1)
    
    auditor = VaultAuditor(args.vault_path)
    results = auditor.audit_vault()
    
    # Ensure audits directory exists
    audits_dir = Path(args.vault_path) / 'audits'
    audits_dir.mkdir(exist_ok=True)
    
    # Determine output file extension and path
    if args.format == 'bases':
        output_path = audits_dir / 'meaning_audit.md'
    else:
        output_path = audits_dir / 'meaning_audit.csv'
    
    auditor.write_results(results, output_path, args.format)
    
    # Print summary
    if results:
        lowest_scores = results[:10]
        print(f"\nSummary:")
        print(f"  Total files analyzed: {len(results)}")
        print(f"  Average score: {sum(r['score'] for r in results) / len(results):.1f}")
        print(f"  Files with score <= 35: {sum(1 for r in results if r['score'] <= 35)}")
        print(f"\nLowest 10 scores:")
        for r in lowest_scores:
            print(f"  {r['score']:3d} - {r['path']} ({r['reasons']})")


if __name__ == '__main__':
    main()