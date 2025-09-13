#!/usr/bin/env python3
"""
Obsidian Vault Meaning Actions Tool
Processes meaning audit results to tag or archive low-meaning notes.
"""

import os
import sys
import csv
import argparse
import tempfile
from pathlib import Path
from datetime import datetime
import shutil
import re


class ActionProcessor:
    def __init__(self, vault_path):
        self.vault_path = Path(vault_path).resolve()
        self.log_entries = []
    
    def log_action(self, action, path, details=""):
        """Log an action taken."""
        timestamp = datetime.now().isoformat()
        entry = f"{timestamp} - {action}: {path}"
        if details:
            entry += f" ({details})"
        self.log_entries.append(entry)
        print(entry)
    
    def write_log(self, log_path):
        """Write action log to file."""
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write to temp file first, then rename (atomic operation)
        temp_path = log_path.with_suffix('.tmp')
        try:
            with open(temp_path, 'w', encoding='utf-8') as f:
                f.write("Obsidian Vault Meaning Actions Log\n")
                f.write("=" * 40 + "\n\n")
                for entry in self.log_entries:
                    f.write(entry + "\n")
            
            temp_path.rename(log_path)
            
        except Exception as e:
            if temp_path.exists():
                temp_path.unlink()
            raise e
    
    def extract_frontmatter(self, content):
        """Extract YAML frontmatter from markdown content."""
        if content.startswith('---\n'):
            end_idx = content.find('\n---\n', 4)
            if end_idx != -1:
                fm_content = content[4:end_idx]
                body = content[end_idx + 5:]
                return fm_content, body
        return "", content
    
    def add_frontmatter_tag(self, file_path):
        """Add trash_candidate tag to frontmatter, preserving existing content."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except (UnicodeDecodeError, OSError) as e:
            self.log_action("ERROR", file_path, f"Could not read file: {e}")
            return False
        
        frontmatter, body = self.extract_frontmatter(content)
        
        # Parse existing frontmatter
        fm_lines = []
        has_status = False
        has_tags = False
        
        if frontmatter:
            for line in frontmatter.split('\n'):
                stripped = line.strip()
                if stripped.startswith('status:'):
                    # Update existing status
                    fm_lines.append('status: trash_candidate')
                    has_status = True
                elif stripped.startswith('tags:'):
                    # Handle existing tags
                    has_tags = True
                    tags_str = stripped[5:].strip()
                    
                    # Parse different tag formats
                    if tags_str.startswith('[') and tags_str.endswith(']'):
                        # Array format: [tag1, tag2]
                        tags_content = tags_str[1:-1].strip()
                        if tags_content:
                            existing_tags = [tag.strip(' "\'') for tag in tags_content.split(',')]
                            if 'trash_candidate' not in existing_tags:
                                existing_tags.append('trash_candidate')
                            fm_lines.append(f'tags: [{", ".join(existing_tags)}]')
                        else:
                            fm_lines.append('tags: [trash_candidate]')
                    elif tags_str:
                        # Single tag or comma-separated
                        existing_tags = [tag.strip(' "\'') for tag in tags_str.split(',')]
                        if 'trash_candidate' not in existing_tags:
                            existing_tags.append('trash_candidate')
                        fm_lines.append(f'tags: [{", ".join(existing_tags)}]')
                    else:
                        fm_lines.append('tags: [trash_candidate]')
                else:
                    fm_lines.append(line)
        
        # Add missing fields
        if not has_status:
            fm_lines.append('status: trash_candidate')
        if not has_tags:
            fm_lines.append('tags: [trash_candidate]')
        
        # Construct new content
        if fm_lines:
            new_content = "---\n" + "\n".join(fm_lines) + "\n---\n" + body
        else:
            new_content = "---\nstatus: trash_candidate\ntags: [trash_candidate]\n---\n" + body
        
        # Write atomically
        temp_path = file_path.with_suffix('.tmp')
        try:
            with open(temp_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            
            temp_path.rename(file_path)
            self.log_action("TAGGED", file_path, "Added trash_candidate tag")
            return True
            
        except Exception as e:
            if temp_path.exists():
                temp_path.unlink()
            self.log_action("ERROR", file_path, f"Could not write file: {e}")
            return False
    
    def archive_file(self, file_path):
        """Move file to archive directory maintaining relative structure."""
        try:
            # Calculate relative path from vault root
            rel_path = file_path.relative_to(self.vault_path)
            
            # Create archive path with date structure
            now = datetime.now()
            archive_base = self.vault_path / '_archive' / 'weak_notes' / f"{now.year:04d}" / f"{now.month:02d}"
            archive_path = archive_base / rel_path
            
            # Create directory structure
            archive_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Move file
            shutil.move(str(file_path), str(archive_path))
            self.log_action("ARCHIVED", file_path, f"Moved to {archive_path.relative_to(self.vault_path)}")
            return True
            
        except Exception as e:
            self.log_action("ERROR", file_path, f"Could not archive: {e}")
            return False
    
    def process_candidates(self, csv_path, mode):
        """Process candidate files based on mode."""
        if not csv_path.exists():
            print(f"Error: CSV file not found: {csv_path}")
            return False
        
        candidates = []
        
        # Read CSV and find candidates
        try:
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if int(row['score']) <= 35:
                        candidates.append(row)
        except Exception as e:
            print(f"Error reading CSV: {e}")
            return False
        
        if not candidates:
            print("No candidates found with score <= 35")
            return True
        
        print(f"Found {len(candidates)} candidates for {mode}")
        
        # Process each candidate
        success_count = 0
        for candidate in candidates:
            file_path = self.vault_path / candidate['path']
            
            if not file_path.exists():
                self.log_action("SKIP", file_path, "File not found")
                continue
            
            if mode == 'tag':
                if self.add_frontmatter_tag(file_path):
                    success_count += 1
            elif mode == 'archive':
                if self.archive_file(file_path):
                    success_count += 1
        
        print(f"Successfully processed {success_count}/{len(candidates)} files")
        return True


def main():
    parser = argparse.ArgumentParser(description='Process meaning audit results')
    parser.add_argument('csv_file', help='Path to meaning_audit.csv file')
    parser.add_argument('--tag', action='store_true', 
                       help='Add trash_candidate tag to low-meaning notes')
    parser.add_argument('--archive', action='store_true',
                       help='Move low-meaning notes to archive')
    
    args = parser.parse_args()
    
    if not (args.tag or args.archive):
        print("Error: Must specify either --tag or --archive")
        sys.exit(1)
    
    if args.tag and args.archive:
        print("Error: Cannot specify both --tag and --archive")
        sys.exit(1)
    
    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        print(f"Error: CSV file not found: {csv_path}")
        sys.exit(1)
    
    # Determine vault path (should be parent of audits directory)
    if csv_path.parent.name == 'audits':
        vault_path = csv_path.parent.parent
    else:
        vault_path = csv_path.parent
    
    mode = 'tag' if args.tag else 'archive'
    processor = ActionProcessor(vault_path)
    
    print(f"Processing in {mode} mode...")
    print(f"Vault path: {vault_path}")
    print(f"CSV file: {csv_path}")
    
    success = processor.process_candidates(csv_path, mode)
    
    # Write log
    log_path = vault_path / 'audits' / 'meaning_actions.log'
    processor.write_log(log_path)
    print(f"Action log written to: {log_path}")
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()