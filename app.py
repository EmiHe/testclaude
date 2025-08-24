#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
微信公众号助手文章批量删除工具 - 启动器
支持GUI和命令行两种模式
"""

import sys
import os
import argparse

def main():
    parser = argparse.ArgumentParser(description='微信公众号助手文章批量删除工具')
    parser.add_argument('--gui', action='store_true', help='启动GUI界面模式')
    parser.add_argument('--cli', action='store_true', help='启动命令行模式')
    
    # 命令行模式参数
    parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    parser.add_argument("--locators", default="locators.yaml", help="定位器配置文件路径")
    parser.add_argument("--dry-run", action="store_true", help="只演练不真正删除")
    parser.add_argument("--max-delete", type=int, help="最大删除数量")
    
    args = parser.parse_args()
    
    # 检查是否在正确的目录中
    if not os.path.exists("main.py") or not os.path.exists("utils.py"):
        print("错误: 请在testclaude项目目录中运行此程序")
        sys.exit(1)
    
    # 如果没有指定模式，默认使用GUI
    if not args.cli:
        args.gui = True
    
    if args.gui:
        print("正在启动GUI界面...")
        try:
            from gui_app import WeChatArticleDeleterGUI
            app = WeChatArticleDeleterGUI()
            app.run()
        except ImportError as e:
            print(f"启动GUI失败: {e}")
            print("请确保已安装tkinter库")
            sys.exit(1)
    
    elif args.cli:
        print("正在启动命令行模式...")
        # 构建命令行参数
        cli_args = []
        if args.config != "config.yaml":
            cli_args.extend(["--config", args.config])
        if args.locators != "locators.yaml":
            cli_args.extend(["--locators", args.locators])
        if args.dry_run:
            cli_args.append("--dry-run")
        if args.max_delete:
            cli_args.extend(["--max-delete", str(args.max_delete)])
        
        # 设置sys.argv并调用原始main
        original_argv = sys.argv
        sys.argv = ["main.py"] + cli_args
        
        try:
            from main import main as cli_main
            cli_main()
        finally:
            sys.argv = original_argv

if __name__ == "__main__":
    main()