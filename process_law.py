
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
    
    # The first non-empty line is usually the title
    title = ""
    for line in lines:
        if line.strip():
            title = line.strip()
            break

    # Regex for structure
    part_re = re.compile(r'^第([一二三四五六七八九十百]+)编')
    chapter_re = re.compile(r'^第([一二三四五六七八九十百]+)章')
    section_re = re.compile(r'^第([一二三四五六七八九十百]+)节')
    article_re = re.compile(r'^第([一二三四五六七八九十百]+)条\u3000(.*)')

    current_part = ""
    current_chapter = ""
    current_section = ""
    articles = []
    in_content = False

    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue

        # Use more specific regex to avoid matching articles as chapters/sections
        part_match = re.match(r'^第([一二三四五六七八九十百]+)编\u3000(.*)', line)
        chapter_match = re.match(r'^第([一二三四五六七八九十百]+)章\u3000(.*)', line)
        section_match = re.match(r'^第([一二三四五六七八九十百]+)节\u3000(.*)', line)
        article_match = article_re.match(line)

        if part_match:
            current_part = line
            current_chapter = ""
            current_section = ""
            in_content = True
        elif chapter_match:
            current_chapter = line
            current_section = ""
            in_content = True
        elif section_match:
            current_section = line
            in_content = True
        elif article_match and in_content:
            article_number_str = "第" + article_match.group(1) + "条"
            content = article_match.group(2).strip()

            # The content of an article can span multiple lines
            next_line_index = i + 1
            while next_line_index < len(lines):
                next_line = lines[next_line_index].strip()
                if not next_line or \
                   re.match(r'^第([一二三四五六七八九十百]+)编', next_line) or \
                   re.match(r'^第([一二三四五六七八九十百]+)章', next_line) or \
                   re.match(r'^第([一二三四五六七八九十百]+)节', next_line) or \
                   re.match(r'^第([一二三四五六七八九十百]+)条', next_line):
                    break
                content += "\n" + next_line
                next_line_index += 1
            
            # Find the context for the first article
            if not current_chapter and not current_part:
                 for j in range(i - 1, -1, -1):
                    prev_line = lines[j].strip()
                    if not current_section and re.match(r'^第([一二三四五六七八九十百]+)节', prev_line):
                        current_section = prev_line
                    if not current_chapter and re.match(r'^第([一二三四五六七八九十百]+)章', prev_line):
                        current_chapter = prev_line
                    if not current_part and re.match(r'^第([一二三四五六七八九十百]+)编', prev_line):
                        current_part = prev_line
                    if current_chapter or current_part: # Stop when we have some context
                        break


            articles.append({
                "source": title,
                "part": current_part,
                "chapter": current_chapter,
                "section": current_section,
                "article_number": article_number_str,
                "content": content
            })

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python process_law.py <path_to_docx_file>", file=sys.stderr)
        sys.exit(1)
    
    file_path = sys.argv[1]
    parsed_articles = parse_law_to_json(file_path)
    
    if parsed_articles:
        # Output as a JSON array
        print(json.dumps(parsed_articles, ensure_ascii=False, indent=2))
