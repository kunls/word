
import re
import json
import sys

def parse_guideline_to_json(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    title = ""
    if lines:
        title = lines[0].strip()

    # Regex for structure
    chapter_re = re.compile(r'^第([一二三四五六七八九十百]+)章\s+(.*)$')
    section_re = re.compile(r'^(\d+)\s+([^\d.].*)$')
    subsection_re = re.compile(r'^(\d+\.\d+(\.\d+)*)\s*(.*)$')

    structural_elements = []
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        if chapter_re.match(line_stripped):
            structural_elements.append(('chapter', i, line_stripped))
        elif section_re.match(line_stripped):
            structural_elements.append(('section', i, line_stripped))
        elif subsection_re.match(line_stripped):
            structural_elements.append(('subsection', i, line_stripped))

    data = []
    for i in range(len(structural_elements)):
        elem_type, line_num, elem_text = structural_elements[i]

        # We are splitting by the most granular level, which is subsection here
        if elem_type == 'subsection':
            # Find context
            current_chapter = ""
            current_section = ""
            for prev_type, prev_line_num, prev_text in reversed(structural_elements[:i]):
                if prev_line_num < line_num:
                    if prev_type == 'chapter' and not current_chapter:
                        current_chapter = prev_text
                    elif prev_type == 'section' and not current_section:
                        current_section = prev_text
                if current_chapter and current_section:
                    break

            # Find content
            start_line = line_num + 1
            end_line = len(lines)
            if i + 1 < len(structural_elements):
                end_line = structural_elements[i+1][1]
            
            content = "".join(lines[start_line:end_line]).strip()

            data.append({
                "source": title,
                "chapter": re.sub(r'\s+\d+$', '', current_chapter).strip(),
                "section": re.sub(r'\s+\d+$', '', current_section).strip(),
                "subsection": re.sub(r'\s+\d+$', '', elem_text).strip(),
                "content": content
            })

    return data

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python process_guideline_final.py <path_to_txt_file>", file=sys.stderr)
        sys.exit(1)
    
    file_path = sys.argv[1]
    parsed_data = parse_guideline_to_json(file_path)
    
    if parsed_data:
        print(json.dumps(parsed_data, ensure_ascii=False, indent=2))
