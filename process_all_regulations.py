
import glob
import json
import sys
import os

# Add the script's directory to the Python path to allow importing local modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from process_law import parse_law_to_json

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

