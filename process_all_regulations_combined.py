
import glob
import json
import subprocess
import re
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

    # Regex for structure
    chapter_re = re.compile(r'^第([一二三四五六七八九十百]+)章')
    article_re = re.compile(r'^第([一二三四五六七八九十百]+)条')

    current_chapter = ""
    articles = []
    collecting_content = False
    current_content = []
    current_article_number = ""

    for line in lines:
        line_stripped = line.strip()

        chapter_match = chapter_re.match(line_stripped)
        article_match = article_re.match(line_stripped)

        if chapter_match:
            current_chapter = line_stripped
            continue

        if article_match:
            # If we were collecting content for a previous article, save it.
            if collecting_content:
                articles.append({
                    "source": title,
                    "part": "",
                    "chapter": current_chapter,
                    "section": "",
                    "article_number": current_article_number,
                    "content": "\n".join(current_content).strip()
                })
            
            # Start new article
            collecting_content = True
            current_article_number = line_stripped
            current_content = []
        elif collecting_content:
            current_content.append(line)

    # Save the last article
    if collecting_content:
        articles.append({
            "source": title,
            "part": "",
            "chapter": current_chapter,
            "section": "",
            "article_number": current_article_number,
            "content": "\n".join(current_content).strip()
        })

    return articles

def main():
    regulation_directory = "/Users/mia/Documents/cursor_projects/word/4.部门规章/"
    output_file = "/Users/mia/Documents/cursor_projects/word/regulations_processed.json"
    
    all_articles = []
    
    # Find all .docx files in the directory
    docx_files = glob.glob(regulation_directory + "*.docx")
    
    # Sort files to process them in a predictable order
    docx_files.sort()

    for file_path in docx_files:
        print(f"Processing {file_path}...")
        articles = parse_law_to_json(file_path)
        if articles:
            all_articles.extend(articles)
            
    print(f"\nProcessed {len(docx_files)} files.")
    
    # Write the consolidated list to the output file
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(all_articles, f, ensure_ascii=False, indent=2)
        
    print(f"Successfully saved all processed articles to {output_file}")

if __name__ == '__main__':
    main()
