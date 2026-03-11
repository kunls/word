"""
快速测试脚本 - 用于测试API和评估性能
"""
import os
import json
import time
import asyncio
import aiohttp
from dotenv import load_dotenv

load_dotenv()

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
API_URL = "https://api.deepseek.com/v1/chat/completions"

async def test_single_request():
    """测试单个API请求"""
    print("🧪 测试1: 单个API请求")
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
    }
    
    test_context = """
来源：测试文档
条号：第一条
内容：这是一条测试内容，用于验证API调用是否正常工作。
"""
    
    prompt = f"""请根据以下规章制度的原文，生成一个问题（input）和一个对应的回答（output）。

要求：
1. `input` 应该是一个清晰、自然的提问。
2. `output` 必须严格从提供的原文中提取或总结。
3. 返回一个JSON对象，其中只包含 "input" 和 "output" 两个键。

原文：
---
{test_context}
---
"""
    
    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7,
        "response_format": {"type": "json_object"}
    }
    
    start = time.time()
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(API_URL, headers=headers, json=payload, timeout=60) as response:
                if response.status == 200:
                    result = await response.json()
                    elapsed = time.time() - start
                    
                    qa_pair = json.loads(result['choices'][0]['message']['content'])
                    
                    print(f"✅ 成功! 耗时: {elapsed:.2f}秒")
                    print(f"\n生成的问答对:")
                    print(f"❓ 问题: {qa_pair.get('input', 'N/A')}")
                    print(f"💡 答案: {qa_pair.get('output', 'N/A')[:100]}...")
                    
                    # 估算tokens
                    usage = result.get('usage', {})
                    print(f"\nTokens使用:")
                    print(f"  输入: {usage.get('prompt_tokens', 'N/A')}")
                    print(f"  输出: {usage.get('completion_tokens', 'N/A')}")
                    print(f"  总计: {usage.get('total_tokens', 'N/A')}")
                    
                    return elapsed, usage.get('total_tokens', 500)
                else:
                    print(f"❌ 失败: HTTP {response.status}")
                    print(f"   响应: {await response.text()}")
                    return None, None
    except Exception as e:
        print(f"❌ 错误: {e}")
        return None, None

async def test_concurrent_requests(num_requests=5):
    """测试并发请求"""
    print(f"\n🧪 测试2: {num_requests}个并发请求")
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
    }
    
    test_contexts = [
        f"测试内容 {i+1}：这是第{i+1}条测试记录。" 
        for i in range(num_requests)
    ]
    
    async def make_request(session, context, idx):
        prompt = f"请根据以下内容生成一个问题和答案，以JSON格式返回：{context}"
        payload = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.7,
            "response_format": {"type": "json_object"}
        }
        
        try:
            async with session.post(API_URL, headers=headers, json=payload, timeout=60) as response:
                if response.status == 200:
                    result = await response.json()
                    return idx, True, result.get('usage', {}).get('total_tokens', 500)
                else:
                    return idx, False, None
        except Exception as e:
            return idx, False, None
    
    start = time.time()
    async with aiohttp.ClientSession() as session:
        tasks = [make_request(session, ctx, i) for i, ctx in enumerate(test_contexts)]
        results = await asyncio.gather(*tasks)
    
    elapsed = time.time() - start
    successful = sum(1 for _, success, _ in results if success)
    
    print(f"✅ 完成: {successful}/{num_requests} 成功")
    print(f"⏱️  总耗时: {elapsed:.2f}秒")
    print(f"⚡ 平均速度: {successful/elapsed:.2f} 条/秒")
    
    return elapsed, successful

def calculate_estimates(single_time, total_records=47363):
    """计算预估"""
    print(f"\n📊 全量处理预估 (共{total_records:,}条记录)")
    print("="*60)
    
    # 串行处理
    serial_time = single_time * total_records
    print(f"\n串行处理 (原版脚本):")
    print(f"  预计时间: {serial_time/3600:.1f} 小时 ({serial_time/3600/24:.1f} 天)")
    
    # 并发处理 (不同并发数)
    for concurrency in [5, 10, 15, 20]:
        parallel_time = (single_time * total_records) / concurrency
        speedup = serial_time / parallel_time
        print(f"\n{concurrency}个并发 (优化版):")
        print(f"  预计时间: {parallel_time/3600:.1f} 小时")
        print(f"  加速比: {speedup:.1f}x")
    
    # 成本估算
    print(f"\n💰 成本估算:")
    avg_tokens = 500  # 假设每条平均500 tokens
    total_tokens = total_records * avg_tokens / 1_000_000  # 转换为百万tokens
    
    # DeepSeek定价 (2024年价格)
    input_price = 1  # ¥/百万tokens
    output_price = 2  # ¥/百万tokens
    # 假设输入:输出 = 6:4
    estimated_cost = total_tokens * (0.6 * input_price + 0.4 * output_price)
    
    print(f"  预计tokens: {total_tokens:.1f}M")
    print(f"  预计费用: ¥{estimated_cost:.2f}")

async def main():
    """主函数"""
    print("🚀 DeepSeek API 性能测试")
    print("="*60)
    
    if not DEEPSEEK_API_KEY:
        print("❌ 错误: 未找到 DEEPSEEK_API_KEY")
        print("请在 .env 文件中设置 DEEPSEEK_API_KEY")
        return
    
    print(f"✅ API密钥已配置")
    print(f"🔗 API地址: {API_URL}")
    print()
    
    # 测试1: 单个请求
    single_time, tokens = await test_single_request()
    
    if single_time is None:
        print("\n❌ 单个请求测试失败，无法继续")
        return
    
    # 测试2: 并发请求
    await asyncio.sleep(1)  # 稍等一下
    concurrent_time, successful = await test_concurrent_requests(5)
    
    # 计算预估
    calculate_estimates(single_time)
    
    print("\n" + "="*60)
    print("📝 建议:")
    print("  1. 如果单个请求<5秒: 使用15-20个并发")
    print("  2. 如果单个请求5-8秒: 使用10个并发 (推荐)")
    print("  3. 如果单个请求>8秒: 使用5个并发")
    print("  4. 如果经常失败: 检查网络或降低并发数")
    print()
    print("🎯 下一步:")
    print("  python generate_qa_optimized.py raw_data/laws_processed.json --limit 10")

if __name__ == '__main__':
    asyncio.run(main())

