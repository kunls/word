import subprocess
import re
import json
import sys

def parse_standard_clauses(docx_path):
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
    number = ""
    non_empty_lines = [line for line in lines if line.strip()]
    if len(non_empty_lines) > 0:
        title = non_empty_lines[0].strip()
        # Try to extract number from the title line itself
        number_match = re.search(r'([A-Z]+\s*\d+-\d+)', title)
        if number_match:
            number = number_match.group(1).strip()
            # Remove the number from the title for cleaner title
            title = title.replace(number, "").strip()
            # Clean up any trailing standard number from the title if it was at the end
            title = re.sub(r'\s*[A-Z]+\s*\d+-\d+$', '', title).strip()

    # If number is still empty, try to find it in subsequent lines (original logic)
    if not number and len(non_empty_lines) > 1:
        for line in non_empty_lines[1:]:
            number_match = re.match(r'^[A-Z-Z]+\s*\d+-\d+', line)
            if number_match:
                number = number_match.group(0).strip()
                break

    # Regex for structure
    main_section_re = re.compile(r'^(\d+)\s+([^\d.].*)$')
    subsection_re = re.compile(r'^(\d+\.\d+)\s+(.*)$')
    clause_re = re.compile(r'^(\d+\.\d+\.\d+)(.*)')

    # First pass: identify all structural elements and their boundaries
    structural_elements = [] # Stores (line_number, type, text)

    for i, line in enumerate(lines):
        line_stripped = line.strip()
        if not line_stripped:
            continue

        if main_section_re.match(line_stripped):
            structural_elements.append((i, 'main_section', line_stripped))
        elif subsection_re.match(line_stripped):
            structural_elements.append((i, 'subsection', line_stripped))
        elif clause_re.match(line_stripped):
            structural_elements.append((i, 'clause', line_stripped))

    clauses_data = []

    # Second pass: extract content for each clause using the identified boundaries
    for i, (line_num, elem_type, elem_text) in enumerate(structural_elements):
        if elem_type == 'clause':
            clause_match = clause_re.match(elem_text)
            clause_number = clause_match.group(1).strip()
            content_start_line = line_num
            
            # Determine content end line
            content_end_line = len(lines) # Default to end of document
            if i + 1 < len(structural_elements):
                content_end_line = structural_elements[i+1][0] # Next structural element's line number
            
            # Extract content from the raw lines
            # The first line of content is the clause_match.group(2)
            content_lines = [clause_match.group(2).strip()]
            for k in range(content_start_line + 1, content_end_line):
                content_lines.append(lines[k])
            
            clauses_data.append({
                "source_name": title,
                "source_number": number,
                "clause_number": clause_number,
                "content": "\n".join(content_lines).strip()
            })

    return clauses_data

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python process_standard.py <path_to_docx_file>", file=sys.stderr)
        sys.exit(1)
    
    file_path = sys.argv[1]
    parsed_clauses = parse_standard_clauses(file_path)
    
    if parsed_clauses:
        print(json.dumps(parsed_clauses, ensure_ascii=False, indent=2))