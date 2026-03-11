import os
import json
import asyncio
import aiohttp
import sys
from dotenv import load_dotenv
from datetime import datetime
from pathlib import Path
import time

# Load environment variables
load_dotenv()

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
API_URL = "https://api.deepseek.com/v1/chat/completions"
FIXED_INSTRUCTION = "你是一个严谨、专业的中国水利工程法规问答助手。请根据用户的问题,仅依据你所学习到的规章制度原文,提供准确、完整的回答。"

# 配置参数
MAX_CONCURRENT_REQUESTS = 20  # 并发请求数（可根据API限制调整）
MAX_RETRIES = 3  # 最大重试次数
RETRY_DELAY = 2  # 重试延迟（秒）
CHECKPOINT_INTERVAL = 50  # 每处理N条保存一次检查点

class QAGenerator:
    def __init__(self, output_file="shui_li_dataset.jsonl", checkpoint_file="checkpoint.json", simple_mode=False):
        self.output_file = output_file
        self.checkpoint_file = checkpoint_file
        self.generated_count = 0
        self.failed_items = []
        self.start_time = time.time()
        self.processed_ids = self.load_checkpoint()
        self.simple_mode = simple_mode
        
    def load_checkpoint(self):
        """加载检查点，获取已处理的记录ID"""
        if os.path.exists(self.checkpoint_file):
            try:
                with open(self.checkpoint_file, 'r', encoding='utf-8') as f:
                    checkpoint = json.load(f)
                    print(f"📌 从检查点恢复: 已处理 {len(checkpoint['processed_ids'])} 条记录")
                    return set(checkpoint['processed_ids'])
            except Exception as e:
                print(f"⚠️  检查点加载失败: {e}")
        return set()
    
    def save_checkpoint(self):
        """保存检查点"""
        checkpoint = {
            'processed_ids': list(self.processed_ids),
            'generated_count': self.generated_count,
            'timestamp': datetime.now().isoformat()
        }
        with open(self.checkpoint_file, 'w', encoding='utf-8') as f:
            json.dump(checkpoint, f, ensure_ascii=False, indent=2)
    
    def generate_item_id(self, item, index):
        """生成唯一ID用于跟踪"""
        return f"{item.get('source', 'unknown')}_{item.get('article_number', str(index))}"
    
    async def generate_qa_pair(self, session, context, item_id, max_retries=MAX_RETRIES):
        """异步调用API生成问答对"""
        if not DEEPSEEK_API_KEY:
            print("❌ 错误: 未找到 DEEPSEEK_API_KEY")
            return None
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
        }
        
        prompt = f"""请根据以下规章制度的原文，生成1-5个不同角度的问答对。

要求：
1. 每个问答对包含 "input"（问题）和 "output"（答案）。
2. 根据内容的丰富程度，生成1-5个问题（内容多生成5个，内容少生成1-3个）。
3. **重要**：问题和答案中必须包含具体的来源信息（如法规名称、规范名称），不能只说"本规范"、"该法"等模糊表述。
   - 示例（错误）："本规范的目的是什么？"
   - 示例（正确）："《建筑施工模板安全技术规范》的目的是什么？"
4. 问题应从不同角度提问，例如：
   - 目的/意义（为什么）
   - 具体内容（是什么）
   - 适用范围（适用于哪些）
   - 要求/标准（应该怎么做）
   - 概念定义（什么是XX）
5. 每个问题的表达方式要有多样性，避免重复句式。
6. 答案必须严格从提供的原文中提取或总结，确保准确性和完整性，禁止任何外部知识。
7. 如果提供的原文内容过少、无实质内容，或无法生成有意义的问答对，返回空数组。
8. 返回一个JSON对象，包含 "qa_pairs" 键，值为包含问答对的数组。

示例格式：
{{
  "qa_pairs": [
    {{"input": "《XX法》第一条规定的目的是什么？", "output": "答案"}},
    {{"input": "根据《XX规范》，适用范围包括哪些？", "output": "答案"}}
  ]
}}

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
            "response_format": {"type": "json_object"}
        }
        
        for attempt in range(max_retries):
            try:
                async with session.post(API_URL, headers=headers, json=payload, timeout=90) as response:
                    if response.status == 200:
                        result = await response.json()
                        response_content = result['choices'][0]['message']['content']
                        qa_data = json.loads(response_content)
                        
                        # 验证返回的数据格式
                        if 'qa_pairs' in qa_data and isinstance(qa_data['qa_pairs'], list):
                            qa_pairs = qa_data['qa_pairs']
                            
                            # 如果返回空数组，说明内容不足，跳过该条目
                            if not qa_pairs:
                                return []  # 返回空列表表示跳过
                            
                            # 验证每个QA对的格式
                            valid_pairs = [
                                pair for pair in qa_pairs 
                                if isinstance(pair, dict) and 'input' in pair and 'output' in pair
                            ]
                            
                            if valid_pairs:
                                # 验证问题中是否包含具体来源（简单检查）
                                # 如果问题只包含"本规范"、"该法"等，给出警告
                                for pair in valid_pairs:
                                    q = pair['input']
                                    if ('本规范' in q or '该法' in q or '本法' in q or '该规范' in q) and not any(
                                        keyword in q for keyword in ['《', '中华人民共和国', 'JGJ', 'GB']
                                    ):
                                        # 只是警告，不阻止
                                        pass  # 静默处理，让AI自己学习
                                
                                return valid_pairs
                            else:
                                # 没有有效的QA对，返回空列表
                                return []
                        else:
                            print(f"⚠️  响应格式错误: {item_id}")
                            return None
                    elif response.status == 429:  # Rate limit
                        wait_time = RETRY_DELAY * (attempt + 1) * 2
                        print(f"⏳ API限流，等待 {wait_time}秒... ({item_id})")
                        await asyncio.sleep(wait_time)
                    else:
                        print(f"⚠️  API错误 {response.status}: {item_id}")
                        if attempt < max_retries - 1:
                            await asyncio.sleep(RETRY_DELAY * (attempt + 1))
                        
            except asyncio.TimeoutError:
                print(f"⏱️  请求超时 (尝试 {attempt + 1}/{max_retries}): {item_id}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(RETRY_DELAY)
            except Exception as e:
                print(f"❌ 错误: {e} ({item_id})")
                if attempt < max_retries - 1:
                    await asyncio.sleep(RETRY_DELAY)
        
        return None
    
    async def process_item(self, session, item, index, semaphore):
        """处理单个数据项"""
        async with semaphore:
            item_id = self.generate_item_id(item, index)
            
            # 跳过已处理的项
            if item_id in self.processed_ids:
                return None
            
            # 构建上下文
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
                return None
            
            qa_pairs = await self.generate_qa_pair(session, context.strip(), item_id)
            
            if qa_pairs is not None and isinstance(qa_pairs, list):
                # 如果返回空列表，说明内容不足，跳过但标记为已处理
                if not qa_pairs:
                    self.processed_ids.add(item_id)
                    return None  # 返回None表示跳过写入，但不算失败
                
                # 为每个QA对创建一个记录
                output_records = []
                for idx, qa_pair in enumerate(qa_pairs):
                    output_record = {
                        "instruction": FIXED_INSTRUCTION,
                        "input": qa_pair['input'],
                        "output": qa_pair['output']
                    }
                    
                    # 如果不是简化模式，添加metadata
                    if not self.simple_mode:
                        output_record["metadata"] = {
                            "source": item.get('source', ''),
                            "article_number": item.get('article_number', ''),
                            "item_id": f"{item_id}_qa{idx+1}",
                            "generated_at": datetime.now().isoformat()
                        }
                    
                    output_records.append(output_record)
                
                self.processed_ids.add(item_id)
                return output_records  # 返回列表
            else:
                self.failed_items.append(item_id)
                return None
    
    async def process_file(self, input_file, limit=None):
        """异步处理单个文件"""
        print(f"\n📁 处理文件: {input_file}")
        
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            print(f"📊 共 {len(data)} 条记录")
            
            # 如果设置了limit，只处理部分数据
            if limit is not None:
                remaining = limit - self.generated_count
                if remaining <= 0:
                    return
                data = data[:remaining]
            
            # 创建异步会话和信号量
            semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
            
            async with aiohttp.ClientSession() as session:
                # 创建所有任务
                tasks = [
                    self.process_item(session, item, i, semaphore)
                    for i, item in enumerate(data)
                ]
                
                # 批量执行任务
                results = []
                for i in range(0, len(tasks), CHECKPOINT_INTERVAL):
                    batch = tasks[i:i + CHECKPOINT_INTERVAL]
                    batch_results = await asyncio.gather(*batch)
                    results.extend(batch_results)
                    
                    # 写入结果
                    with open(self.output_file, 'a', encoding='utf-8') as f_out:
                        for result in batch_results:
                            if result:
                                # result现在是一个列表（包含多个QA对）
                                if isinstance(result, list):
                                    for qa_record in result:
                                        f_out.write(json.dumps(qa_record, ensure_ascii=False) + '\n')
                                        self.generated_count += 1
                                else:
                                    # 向后兼容单个记录的情况
                                    f_out.write(json.dumps(result, ensure_ascii=False) + '\n')
                                    self.generated_count += 1
                    
                    # 保存检查点
                    self.save_checkpoint()
                    
                    # 显示进度
                    elapsed = time.time() - self.start_time
                    speed = self.generated_count / elapsed if elapsed > 0 else 0
                    processed_records = i + len(batch)
                    remaining_records = len(data) - processed_records
                    # 假设每条记录生成5个QA对
                    estimated_remaining_qa = remaining_records * 5
                    estimated_time = estimated_remaining_qa / speed if speed > 0 else 0
                    print(f"✅ 进度: {self.generated_count} 条QA对 ({processed_records}/{len(data)} 条原始记录) | "
                          f"速度: {speed:.2f} QA对/秒 | "
                          f"预计剩余: {estimated_time / 60:.1f} 分钟")
                
        except FileNotFoundError:
            print(f"❌ 文件未找到: {input_file}")
        except json.JSONDecodeError:
            print(f"❌ JSON解析错误: {input_file}")
    
    async def process_all(self, input_files, limit=None):
        """处理所有文件"""
        print(f"🚀 开始生成问答对...")
        print(f"⚙️  并发数: {MAX_CONCURRENT_REQUESTS}")
        print(f"⚙️  最大重试: {MAX_RETRIES}")
        
        for input_file in input_files:
            if limit is not None and self.generated_count >= limit:
                print(f"\n✋ 达到限制 ({limit} 条)")
                break
            await self.process_file(input_file, limit)
        
        # 最终统计
        elapsed = time.time() - self.start_time
        print(f"\n{'='*60}")
        print(f"✅ 处理完成!")
        print(f"📝 生成: {self.generated_count} 条")
        print(f"❌ 失败: {len(self.failed_items)} 条")
        print(f"⏱️  用时: {elapsed/60:.2f} 分钟")
        print(f"⚡ 平均速度: {self.generated_count/elapsed:.2f} 条/秒")
        print(f"💾 输出文件: {self.output_file}")
        
        if self.failed_items:
            print(f"\n⚠️  失败的记录ID:")
            for item_id in self.failed_items[:10]:
                print(f"   - {item_id}")
            if len(self.failed_items) > 10:
                print(f"   ... 还有 {len(self.failed_items) - 10} 条")

def main():
    if len(sys.argv) < 2:
        print("用法: python generate_qa_optimized.py <input_file1.json> [<input_file2.json> ...] [--limit <number>] [--simple]")
        print("\n功能: 为每条原始记录生成1-5个不同角度的问答对（根据内容丰富程度自动调整）")
        print("\n参数:")
        print("  --limit <N>   只处理前N条记录（用于测试）")
        print("  --simple      简化模式，只输出 instruction/input/output，不含 metadata（推荐用于微调）")
        print("\n示例:")
        print("  # 测试模式（处理2条记录 → 生成2-10个QA对）")
        print("  python generate_qa_optimized.py raw_data/laws_processed.json --limit 2")
        print("\n  # 简化模式（适合微调）")
        print("  python generate_qa_optimized.py raw_data/*.json --simple")
        print("\n  # 完整模式（包含metadata，适合数据管理）")
        print("  python generate_qa_optimized.py raw_data/*.json")
        print("\n特点:")
        print("  • 根据内容丰富程度生成1-5个问答对")
        print("  • 问题和答案包含具体法规/规范名称（避免模糊的'本规范'等）")
        print("  • 内容不足的条目自动跳过")
        print("  • 多角度提问，增加表达多样性")
        sys.exit(1)
    
    # 解析参数
    input_files = []
    limit_val = None
    simple_mode = False
    i = 1
    while i < len(sys.argv):
        if sys.argv[i] == "--limit":
            if i + 1 < len(sys.argv):
                try:
                    limit_val = int(sys.argv[i+1])
                    i += 2
                except ValueError:
                    print("❌ 错误: --limit 需要整数值")
                    sys.exit(1)
            else:
                print("❌ 错误: --limit 需要值")
                sys.exit(1)
        elif sys.argv[i] == "--simple":
            simple_mode = True
            i += 1
        else:
            input_files.append(sys.argv[i])
            i += 1
    
    if not input_files:
        print("❌ 错误: 请指定输入文件")
        sys.exit(1)
    
    # 创建生成器并运行
    generator = QAGenerator(simple_mode=simple_mode)
    
    # 显示模式
    if simple_mode:
        print("📋 模式: 简化模式（仅 instruction/input/output）")
    else:
        print("📋 模式: 完整模式（包含 metadata）")
    print("🔢 生成策略: 每条记录生成1-5个问答对（根据内容自动调整）")
    print("✨ 特性: 问题包含具体法规名称，内容不足自动跳过")
    
    asyncio.run(generator.process_all(input_files, limit=limit_val))

if __name__ == '__main__':
    main()

