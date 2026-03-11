import os
import json
import requests
import sys
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
API_URL = "https://api.deepseek.com/v1/chat/completions"

FIXED_INSTRUCTION = "你是一个严谨、专业的中国水利工程法规问答助手。请根据用户的问题，仅依据你所学习到的规章制度原文，提供准确、完整的回答。"

def generate_qa_pair(context):
    """Calls the DeepSeek API to generate a question and answer based on the context."""
    if not DEEPSEEK_API_KEY:
        print("Error: DEEPSEEK_API_KEY not found in .env file.", file=sys.stderr)
        return None

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
    }

    # Construct the prompt for the LLM
    prompt = f"""请根据以下规章制度的原文，生成一个问题（input）和一个对应的回答（output）。

要求：
1.  `input` 应该是一个清晰、自然的提问。
2.  `output` 必须严格从提供的原文中提取或总结，确保答案的准确性和完整性，禁止任何外部知识或自由发挥。
3.  返回一个JSON对象，其中只包含 "input" 和 "output" 两个键。

原文：
---
{context}
---
"""

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "You are a helpful assistant that generates question-answer pairs from provided text in JSON format."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7,
        "response_format": { "type": "json_object" }
    }

    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
        response.raise_for_status() # Raise an exception for bad status codes
        
        # Extract the JSON content from the response
        response_content = response.json()['choices'][0]['message']['content']
        qa_pair = json.loads(response_content)
        
        # Validate the response
        if 'input' in qa_pair and 'output' in qa_pair:
            return qa_pair
        else:
            print(f"Error: API response did not contain 'input' and 'output' keys. Response: {qa_pair}", file=sys.stderr)
            return None

    except requests.exceptions.RequestException as e:
        print(f"Error calling DeepSeek API: {e}", file=sys.stderr)
        return None
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        print(f"Error parsing API response: {e}. Response content: {response.text}", file=sys.stderr)
        return None

def main(input_files, limit=None):
    output_file = "shui_li_dataset.jsonl"
    
    generated_count = 0

    with open(output_file, 'w', encoding='utf-8') as f_out:
        for input_file in input_files:
            print(f"Processing file: {input_file}...")
            try:
                with open(input_file, 'r', encoding='utf-8') as f_in:
                    data = json.load(f_in)
                    
                    for i, item in enumerate(data):
                        if limit is not None and generated_count >= limit:
                            break

                        # Construct the context string from the JSON object
                        context = ""
                        if item.get('source'):
                            context += f"来源：{item['source']}\n"
                        if item.get('chapter'):
                            context += f"章节：{item['chapter']}\n"
                        if item.get('section'):
                            context += f"节：{item['section']}\n"
                        if item.get('article_number'):
                            context += f"条号：{item['article_number']}\n"
                        if item.get('content'):
                            context += f"内容：\n{item['content']}"
                        
                        if not context.strip():
                            continue

                        print(f"  Generating QA for item {i+1}/{len(data)} (Total generated: {generated_count})...")
                        qa_pair = generate_qa_pair(context.strip())
                        
                        if qa_pair:
                            # Create the final JSON object for the JSONL file
                            output_record = {
                                "instruction": FIXED_INSTRUCTION,
                                "input": qa_pair['input'],
                                "output": qa_pair['output']
                            }
                            # Write the JSON object as a single line
                            f_out.write(json.dumps(output_record, ensure_ascii=False) + '\n')
                            generated_count += 1

            except FileNotFoundError:
                print(f"Error: Input file not found: {input_file}", file=sys.stderr)
            except json.JSONDecodeError:
                print(f"Error: Could not decode JSON from {input_file}", file=sys.stderr)

            if limit is not None and generated_count >= limit:
                print(f"\nLimit of {limit} QA pairs reached.")
                break # This break is now correctly inside the outer loop

    print(f"\nProcessing complete. Output saved to {output_file}")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python generate_qa.py <input_file1.json> [<input_file2.json> ...]", file=sys.stderr)
        sys.exit(1)
    
    # Parse arguments, check for a --limit flag
    input_files = []
    limit_val = None
    i = 1
    while i < len(sys.argv):
        if sys.argv[i] == "--limit":
            if i + 1 < len(sys.argv):
                try:
                    limit_val = int(sys.argv[i+1])
                    i += 2
                except ValueError:
                    print("Error: --limit requires an integer value.", file=sys.stderr)
                    sys.exit(1)
            else:
                print("Error: --limit requires a value.", file=sys.stderr)
                sys.exit(1)
        else:
            input_files.append(sys.argv[i])
            i += 1

    if not input_files:
        print("Usage: python generate_qa.py <input_file1.json> [<input_file2.json> ...] [--limit <number>]", file=sys.stderr)
        sys.exit(1)

    main(input_files, limit=limit_val)