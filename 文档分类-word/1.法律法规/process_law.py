
import subprocess
import re
import json
import sys

def parse_law_to_json(docx_path):
    # Convert docx to text using pandoc
    try:
        result = subprocess.run(
            ['pandoc', '-s', docx_path, '-t', 'plain'],
            capture_output=True,
            text=True,
            check=True
        )
        text = result.stdout
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        print(f"Error converting {docx_path} with pandoc: {e}", file=sys.stderr)
        return []

    lines = text.split('\n')
    
    title = ""
    for line in lines:
        if line.strip():
            title = line.strip()
            break

    # More specific regexes to avoid false positives
    part_re = re.compile(r'^第([一二三四五六七八九十百]+)编\u3000(.*)')
    chapter_re = re.compile(r'^第([一二三四五六七八九十百]+)章\u3000(.*)')
    section_re = re.compile(r'^第([一二三四五六七八九十百]+)节\u3000(.*)')
    article_re = re.compile(r'^第([一二三四五六七八九十百]+)条\u3000(.*)')

    current_part = ""
    current_chapter = ""
    current_section = ""
    articles = []
    
    # Single pass parsing
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        if not line_stripped:
            continue

        part_match = part_re.match(line_stripped)
        if part_match:
            current_part = line_stripped
            current_chapter = ""
            current_section = ""
            continue

        chapter_match = chapter_re.match(line_stripped)
        if chapter_match:
            current_chapter = line_stripped
            current_section = ""
            continue

        section_match = section_re.match(line_stripped)
        if section_match:
            current_section = line_stripped
            continue
            
        article_match = article_re.match(line_stripped)
        if article_match:
            article_number_str = "第" + article_match.group(1) + "条"
            content = article_match.group(2).strip()
            
            # Loop to capture multi-line content
            next_line_index = i + 1
            while next_line_index < len(lines):
                next_line = lines[next_line_index]
                next_line_stripped = next_line.strip()

                # Stop if the next line is a new structural element
                if (part_re.match(next_line_stripped) or
                    chapter_re.match(next_line_stripped) or
                    section_re.match(next_line_stripped) or
                    article_re.match(next_line_stripped)):
                    break
                
                content += "\n" + next_line
                next_line_index += 1

            articles.append({
                "source": title,
                "part": current_part,
                "chapter": current_chapter,
                "section": current_section,
                "article_number": article_number_str,
                "content": content.strip() # Clean up leading/trailing whitespace from the whole content
            })

    return articles

    return articles

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python process_law.py <path_to_docx_file>", file=sys.stderr)
        sys.exit(1)
    
    file_path = sys.argv[1]
    parsed_articles = parse_law_to_json(file_path)
    
    if parsed_articles:
        # Output as a JSON array
        print(json.dumps(parsed_articles, ensure_ascii=False, indent=2))
