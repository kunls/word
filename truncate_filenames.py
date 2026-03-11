#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件名截断工具
自动将文件名超过10个字符的文件截断，并处理重名冲突
"""

import os
import sys
import argparse
from pathlib import Path
from collections import defaultdict


# 支持的文件扩展名
SUPPORTED_EXTENSIONS = {
    '.docx', '.doc',  # Word
    '.xlsx', '.xls',  # Excel
    '.pptx', '.ppt',  # PowerPoint
    '.pdf'            # PDF
}


def get_new_filename(original_name, extension, used_names, max_length=10):
    """
    生成新的文件名，处理重名冲突
    
    Args:
        original_name: 原始文件名（不含扩展名）
        extension: 文件扩展名
        used_names: 已使用的文件名集合
        max_length: 文件名最大长度
    
    Returns:
        新的完整文件名（含扩展名）
    """
    # 截断文件名到指定长度
    truncated_name = original_name[:max_length]
    
    # 检查是否重名
    new_name = truncated_name + extension
    
    if new_name not in used_names:
        used_names.add(new_name)
        return new_name
    
    # 如果重名，添加数字后缀
    counter = 1
    while True:
        # 生成带后缀的文件名
        suffix = f"_{counter}"
        # 确保总长度不超过限制（包括后缀）
        base_name = truncated_name[:max_length - len(suffix)] if len(truncated_name) + len(suffix) > max_length else truncated_name
        new_name = base_name + suffix + extension
        
        if new_name not in used_names:
            used_names.add(new_name)
            return new_name
        
        counter += 1


def truncate_filenames(directory, dry_run=False, max_length=10):
    """
    批量截断文件名
    
    Args:
        directory: 目标文件夹路径
        dry_run: 是否为预览模式（不实际重命名）
        max_length: 文件名最大长度
    """
    directory_path = Path(directory)
    
    # 检查文件夹是否存在
    if not directory_path.exists():
        print(f"错误：文件夹 '{directory}' 不存在！")
        return
    
    if not directory_path.is_dir():
        print(f"错误：'{directory}' 不是一个文件夹！")
        return
    
    # 获取所有需要处理的文件
    files_to_process = []
    for file_path in directory_path.iterdir():
        if file_path.is_file():
            extension = file_path.suffix.lower()
            if extension in SUPPORTED_EXTENSIONS:
                files_to_process.append(file_path)
    
    if not files_to_process:
        print(f"在文件夹 '{directory}' 中没有找到支持的文件。")
        print(f"支持的文件类型：{', '.join(sorted(SUPPORTED_EXTENSIONS))}")
        return
    
    # 统计信息
    total_files = len(files_to_process)
    files_need_rename = 0
    files_renamed = 0
    
    # 已使用的文件名集合（用于检测重名）
    used_names = set()
    
    # 首先收集所有不需要重命名的文件名
    for file_path in files_to_process:
        name_without_ext = file_path.stem
        if len(name_without_ext) <= max_length:
            used_names.add(file_path.name)
    
    # 存储重命名操作
    rename_operations = []
    
    # 处理需要重命名的文件
    for file_path in files_to_process:
        name_without_ext = file_path.stem
        extension = file_path.suffix
        
        # 检查文件名长度
        if len(name_without_ext) > max_length:
            files_need_rename += 1
            new_filename = get_new_filename(name_without_ext, extension, used_names, max_length)
            new_path = file_path.parent / new_filename
            rename_operations.append((file_path, new_path, file_path.name, new_filename))
    
    # 显示重命名计划
    print(f"\n{'='*70}")
    print(f"文件夹：{directory_path.absolute()}")
    print(f"{'='*70}")
    print(f"总文件数：{total_files}")
    print(f"需要重命名：{files_need_rename}")
    print(f"无需处理：{total_files - files_need_rename}")
    
    if files_need_rename > 0:
        print(f"\n{'='*70}")
        print("重命名详情：")
        print(f"{'='*70}")
        
        for old_path, new_path, old_name, new_name in rename_operations:
            print(f"\n原文件名：{old_name}")
            print(f"新文件名：{new_name}")
            
            if not dry_run:
                try:
                    old_path.rename(new_path)
                    files_renamed += 1
                    print("状态：✓ 已重命名")
                except Exception as e:
                    print(f"状态：✗ 重命名失败 - {e}")
            else:
                print("状态：[预览模式]")
        
        print(f"\n{'='*70}")
        if dry_run:
            print(f"预览模式：将重命名 {files_need_rename} 个文件")
            print("提示：移除 --dry-run 参数以执行实际重命名")
        else:
            print(f"完成：成功重命名 {files_renamed}/{files_need_rename} 个文件")
        print(f"{'='*70}\n")
    else:
        print("\n所有文件名都在长度限制内，无需处理。\n")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='批量截断文件名工具 - 将超过指定长度的文件名截断并处理重名冲突',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法：
  # 预览模式（不实际重命名）
  python truncate_filenames.py /path/to/folder --dry-run
  
  # 执行重命名（默认截断长度为10）
  python truncate_filenames.py /path/to/folder
  
  # 自定义截断长度
  python truncate_filenames.py /path/to/folder --max-length 15
  
支持的文件类型：
  Word: .doc, .docx
  Excel: .xls, .xlsx
  PowerPoint: .ppt, .pptx
  PDF: .pdf
        """
    )
    
    parser.add_argument(
        'directory',
        help='要处理的文件夹路径'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='预览模式：只显示将要执行的操作，不实际重命名文件'
    )
    
    parser.add_argument(
        '--max-length',
        type=int,
        default=10,
        help='文件名最大长度（默认：10个字符）'
    )
    
    args = parser.parse_args()
    
    # 验证最大长度参数
    if args.max_length < 1:
        print("错误：最大长度必须大于0")
        sys.exit(1)
    
    # 执行文件名截断
    truncate_filenames(args.directory, args.dry_run, args.max_length)


if __name__ == '__main__':
    main()

