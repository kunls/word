import subprocess
import re
import json
import sys

def parse_guideline_to_json(docx_path):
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
    non_empty_lines = [line for line in lines if line.strip()]
    if len(non_empty_lines) > 0:
        title = non_empty_lines[0].strip()

    # Regex for structure
    chapter_re = re.compile(r'^第([一二三四五六七八九十百]+)章\s+(.*)$')
    section_re = re.compile(r'^(\d+)\s+([^\d.].*)$')
    # This regex will match both X.Y and X.Y.Z style headings
    subsection_re = re.compile(r'^(\d+\.\d+(\.\d+)?)\s*(.*)$')

    data = []
    current_chapter = ""
    current_section = ""
    current_subsection = ""
    current_content = []

    for line in lines:
        line_stripped = line.strip()

        chapter_match = chapter_re.match(line_stripped)
        section_match = section_re.match(line_stripped)
        subsection_match = subsection_re.match(line_stripped)

        # If we find a new structural element, save the previous one
        if chapter_match or section_match or subsection_match:
            if current_subsection: # If we were collecting content for a subsection, save it
                data.append({
                    "source": title,
                    "chapter": re.sub(r'\s+\d+$', '', current_chapter).strip(),
                    "section": re.sub(r'\s+\d+$', '', current_section).strip(),
                    "subsection": re.sub(r'\s+\d+$', '', current_subsection).strip(),
                    "content": "\n".join(current_content).strip()
                })
            
            current_content = [] # Reset content

            if chapter_match:
                current_chapter = line_stripped
                current_section = ""
                current_subsection = ""
            elif section_match:
                current_section = line_stripped
                current_subsection = ""
            elif subsection_match:
                current_subsection = line_stripped
        elif current_subsection: # Only collect content if we are inside a subsection
            current_content.append(line)

    # Save the last entry
    if current_subsection:
        data.append({
            "source": title,
            "chapter": re.sub(r'\s+\d+$', '', current_chapter).strip(),
            "section": re.sub(r'\s+\d+$', '', current_section).strip(),
            "subsection": re.sub(r'\s+\d+$', '', current_subsection).strip(),
            "content": "\n".join(current_content).strip()
        })

    return data

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python process_guideline.py <path_to_docx_file>", file=sys.stderr)
        sys.exit(1)
    
    file_path = sys.argv[1]
    parsed_data = parse_guideline_to_json(file_path)
    
    if parsed_data:
        print(json.dumps(parsed_data, ensure_ascii=False, indent=2))
