
import json

def merge_json_files():
    try:
        with open('/Users/mia/Documents/cursor_projects/word/regulations_processed.json', 'r', encoding='utf-8') as f:
            regulations_data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        regulations_data = []

    try:
        with open('/Users/mia/Documents/cursor_projects/word/guideline_35_parsed_final.json', 'r', encoding='utf-8') as f:
            guideline_data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        guideline_data = []

    combined_data = regulations_data + guideline_data

    with open('/Users/mia/Documents/cursor_projects/word/regulations_processed.json', 'w', encoding='utf-8') as f:
        json.dump(combined_data, f, ensure_ascii=False, indent=2)

    print("Successfully merged the guideline data into regulations_processed.json")

if __name__ == '__main__':
    merge_json_files()
