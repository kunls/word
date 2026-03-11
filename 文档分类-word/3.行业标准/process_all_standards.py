
import glob
import json
from process_standard import parse_standard_clauses

def main():
    standard_directory = "/Users/mia/Documents/cursor_projects/word/3.行业标准/"
    output_file = "/Users/mia/Documents/cursor_projects/word/standards_processed.json"
    
    all_clauses = []
    
    # Find all .docx files in the directory
    docx_files = glob.glob(standard_directory + "*.docx")
    
    # Sort files to process them in a predictable order
    docx_files.sort()

    for file_path in docx_files:
        print(f"Processing {file_path}...")
        clauses = parse_standard_clauses(file_path)
        if clauses:
            all_clauses.extend(clauses)
            
    print(f"\nProcessed {len(docx_files)} files.")
    
    # Write the consolidated list to the output file
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(all_clauses, f, ensure_ascii=False, indent=2)
        
    print(f"Successfully saved all processed clauses to {output_file}")

if __name__ == '__main__':
    main()
