#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import yaml
import threading
import queue
import sys
import os
from datetime import datetime
import argparse

# 导入现有的自动化逻辑
from main import load_yaml, build_driver, guard_back_to_published, delete_one_post, android_scroll_list

class WeChatArticleDeleterGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("微信公众号助手 - 文章批量删除工具")
        self.root.geometry("900x700")
        
        # 设置窗口最小尺寸
        self.root.minsize(800, 600)
        
        # 初始化变量
        self.driver = None
        self.is_running = False
        self.thread = None
        self.log_queue = queue.Queue()
        
        # 配置文件路径
        self.config_file = "config.yaml"
        self.locators_file = "locators.yaml"
        
        # 创建GUI界面
        self.create_widgets()
        
        # 加载配置
        self.load_config()
        
        # 启动日志处理
        self.process_log_queue()
        
    def create_widgets(self):
        # 创建主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="微信公众号助手 - 文章批量删除工具", 
                               font=('Arial', 16, 'bold'))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
        
        # 配置区域
        config_frame = ttk.LabelFrame(main_frame, text="配置设置", padding="10")
        config_frame.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        config_frame.columnconfigure(1, weight=1)
        
        # Appium服务器配置
        ttk.Label(config_frame, text="Appium服务器:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.server_url_var = tk.StringVar(value="http://127.0.0.1:4723")
        ttk.Entry(config_frame, textvariable=self.server_url_var, width=30).grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=2)
        
        # 设备名称
        ttk.Label(config_frame, text="设备名称:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.device_name_var = tk.StringVar(value="HUAWEI_P30")
        ttk.Entry(config_frame, textvariable=self.device_name_var, width=30).grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=2)
        
        # 应用包名
        ttk.Label(config_frame, text="应用包名:").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.app_package_var = tk.StringVar(value="com.tencent.mp")
        ttk.Entry(config_frame, textvariable=self.app_package_var, width=30).grid(row=2, column=1, sticky=(tk.W, tk.E), padx=(10, 0), pady=2)
        
        # 最大删除数量
        ttk.Label(config_frame, text="最大删除数量:").grid(row=3, column=0, sticky=tk.W, pady=2)
        self.max_delete_var = tk.StringVar(value="500")
        max_delete_entry = ttk.Entry(config_frame, textvariable=self.max_delete_var, width=15)
        max_delete_entry.grid(row=3, column=1, sticky=tk.W, padx=(10, 0), pady=2)
        
        # 操作模式
        mode_frame = ttk.Frame(config_frame)
        mode_frame.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=10)
        
        ttk.Label(mode_frame, text="操作模式:").pack(side=tk.LEFT)
        self.dry_run_var = tk.BooleanVar(value=True)
        ttk.Radiobutton(mode_frame, text="演练模式 (Dry Run)", variable=self.dry_run_var, 
                       value=True).pack(side=tk.LEFT, padx=(10, 0))
        ttk.Radiobutton(mode_frame, text="实际删除", variable=self.dry_run_var, 
                       value=False).pack(side=tk.LEFT, padx=(10, 0))
        
        # 控制按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=3, pady=10)
        
        self.start_btn = ttk.Button(button_frame, text="开始删除", command=self.start_deletion)
        self.start_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        self.stop_btn = ttk.Button(button_frame, text="停止", command=self.stop_deletion, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(button_frame, text="保存配置", command=self.save_config).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="加载配置", command=self.load_config).pack(side=tk.LEFT)
        
        # 进度显示
        progress_frame = ttk.LabelFrame(main_frame, text="执行进度", padding="10")
        progress_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
        progress_frame.columnconfigure(0, weight=1)
        
        self.progress_var = tk.StringVar(value="准备就绪")
        ttk.Label(progress_frame, textvariable=self.progress_var).grid(row=0, column=0, sticky=tk.W)
        
        self.deleted_count_var = tk.StringVar(value="已删除: 0 篇")
        ttk.Label(progress_frame, textvariable=self.deleted_count_var).grid(row=1, column=0, sticky=tk.W)
        
        # 日志区域
        log_frame = ttk.LabelFrame(main_frame, text="操作日志", padding="10")
        log_frame.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        main_frame.rowconfigure(4, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, width=80)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 底部状态栏
        status_frame = ttk.Frame(main_frame)
        status_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(10, 0))
        status_frame.columnconfigure(1, weight=1)
        
        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(status_frame, textvariable=self.status_var).grid(row=0, column=0, sticky=tk.W)
        
        # 版本信息
        version_label = ttk.Label(status_frame, text="v1.0", foreground="gray")
        version_label.grid(row=0, column=2, sticky=tk.E)
        
    def log_message(self, message):
        """添加日志消息到队列"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_queue.put(f"[{timestamp}] {message}")
        
    def process_log_queue(self):
        """处理日志队列，更新GUI"""
        try:
            while True:
                message = self.log_queue.get_nowait()
                self.log_text.insert(tk.END, message + "\n")
                self.log_text.see(tk.END)
        except queue.Empty:
            pass
        finally:
            # 每100ms检查一次队列
            self.root.after(100, self.process_log_queue)
    
    def load_config(self):
        """加载配置文件"""
        try:
            if os.path.exists(self.config_file):
                config = load_yaml(self.config_file)
                
                # 更新GUI字段
                self.server_url_var.set(config.get("server", {}).get("url", "http://127.0.0.1:4723"))
                caps = config.get("capabilities", {})
                self.device_name_var.set(caps.get("deviceName", "HUAWEI_P30"))
                self.app_package_var.set(caps.get("appPackage", "com.tencent.mp"))
                
                run_config = config.get("run", {})
                self.max_delete_var.set(str(run_config.get("max_delete", 500)))
                self.dry_run_var.set(run_config.get("dry_run", True))
                
                self.log_message("配置文件加载成功")
            else:
                self.log_message("未找到配置文件，使用默认配置")
        except Exception as e:
            messagebox.showerror("错误", f"加载配置失败: {e}")
            self.log_message(f"加载配置失败: {e}")
    
    def save_config(self):
        """保存配置到文件"""
        try:
            config = {
                "server": {
                    "url": self.server_url_var.get()
                },
                "capabilities": {
                    "platformName": "Android",
                    "automationName": "UiAutomator2",
                    "deviceName": self.device_name_var.get(),
                    "appPackage": self.app_package_var.get(),
                    "appActivity": "com.tencent.mp.feature.login.ui.EmailLoginActivity",
                    "noReset": True,
                    "newCommandTimeout": 300,
                    "unicodeKeyboard": True,
                    "resetKeyboard": True
                },
                "run": {
                    "dry_run": self.dry_run_var.get(),
                    "max_delete": int(self.max_delete_var.get()),
                    "stop_on_error": True,
                    "scroll_max_swipes": 60,
                    "scroll_pause_ms": 650
                }
            }
            
            with open(self.config_file, 'w', encoding='utf-8') as f:
                yaml.safe_dump(config, f, default_flow_style=False, allow_unicode=True)
            
            self.log_message("配置保存成功")
            messagebox.showinfo("成功", "配置已保存到 config.yaml")
        except Exception as e:
            messagebox.showerror("错误", f"保存配置失败: {e}")
            self.log_message(f"保存配置失败: {e}")
    
    def start_deletion(self):
        """开始删除操作"""
        if self.is_running:
            return
        
        # 验证输入
        try:
            max_delete = int(self.max_delete_var.get())
            if max_delete <= 0:
                raise ValueError("删除数量必须大于0")
        except ValueError as e:
            messagebox.showerror("错误", f"无效的删除数量: {e}")
            return
        
        # 检查必要文件
        if not os.path.exists(self.locators_file):
            messagebox.showerror("错误", f"未找到定位器配置文件: {self.locators_file}")
            return
        
        # 更新UI状态
        self.is_running = True
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.status_var.set("运行中...")
        self.progress_var.set("正在启动...")
        
        # 清空日志
        self.log_text.delete(1.0, tk.END)
        self.deleted_count_var.set("已删除: 0 篇")
        
        # 在单独线程中运行删除操作
        self.thread = threading.Thread(target=self.deletion_worker, daemon=True)
        self.thread.start()
    
    def stop_deletion(self):
        """停止删除操作"""
        if not self.is_running:
            return
        
        self.is_running = False
        self.log_message("正在停止操作...")
        self.status_var.set("正在停止...")
        
        # 关闭driver连接
        if self.driver:
            try:
                self.driver.quit()
                self.driver = None
            except Exception:
                pass
    
    def deletion_worker(self):
        """在后台线程中执行删除操作"""
        deleted_count = 0
        
        try:
            # 保存当前配置
            self.save_config()
            
            # 加载配置
            config = load_yaml(self.config_file)
            locators = load_yaml(self.locators_file)
            
            dry_run = self.dry_run_var.get()
            max_delete = int(self.max_delete_var.get())
            
            self.log_message(f"当前模式: {'演练模式（不会真正删除）' if dry_run else '实际删除模式'}")
            self.log_message(f"最大删除数量: {max_delete}")
            
            # 建立连接
            self.log_message("正在连接Appium服务器...")
            self.progress_var.set("正在连接设备...")
            
            server_url = config["server"]["url"]
            caps = config["capabilities"]
            
            self.driver = build_driver(server_url, caps)
            self.log_message("设备连接成功")
            
            # 导航到已发表列表
            self.log_message("正在导航到已发表列表...")
            self.progress_var.set("正在导航到已发表列表...")
            guard_back_to_published(self.driver, locators, dry_run)
            
            # 初始化滚动迭代器
            swipe_iter = android_scroll_list(
                self.driver,
                max_swipes=config["run"].get("scroll_max_swipes", 50),
                pause_ms=config["run"].get("scroll_pause_ms", 600),
                dry_run=dry_run,
            )
            
            self.log_message("开始删除文章...")
            
            while deleted_count < max_delete and self.is_running:
                try:
                    self.progress_var.set(f"正在删除第 {deleted_count + 1} 篇文章...")
                    
                    delete_one_post(self.driver, locators, dry_run)
                    deleted_count += 1
                    
                    self.log_message(f"✓ 已删除第 {deleted_count} 篇文章")
                    self.deleted_count_var.set(f"已删除: {deleted_count} 篇")
                    
                    # 短暂休息
                    if self.is_running:
                        import time
                        time.sleep(0.6)
                        
                except Exception as e:
                    self.log_message(f"删除失败: {e}")
                    
                    if not self.is_running:
                        break
                        
                    # 尝试滚动寻找更多文章
                    try:
                        swipes_done = next(swipe_iter)
                        self.log_message(f"向下滚动寻找更多文章 (第 {swipes_done} 次)...")
                    except StopIteration:
                        self.log_message("已滚动到列表底部，没有更多文章")
                        break
                
                # 守护回到列表
                if self.is_running:
                    guard_back_to_published(self.driver, locators, dry_run)
            
            if deleted_count >= max_delete:
                self.log_message(f"达到最大删除数量限制 ({max_delete} 篇)")
            
        except Exception as e:
            self.log_message(f"执行失败: {e}")
            messagebox.showerror("错误", f"执行过程中出现错误:\n{e}")
        
        finally:
            # 清理资源
            if self.driver:
                try:
                    self.driver.quit()
                    self.driver = None
                except Exception:
                    pass
            
            # 更新UI状态
            self.root.after(0, self.on_deletion_finished, deleted_count)
    
    def on_deletion_finished(self, deleted_count):
        """删除操作完成后的UI更新"""
        self.is_running = False
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.status_var.set("就绪")
        self.progress_var.set(f"操作完成，共删除 {deleted_count} 篇文章")
        
        self.log_message(f"操作完成！共删除了 {deleted_count} 篇文章")
        
        # 显示完成对话框
        if deleted_count > 0:
            messagebox.showinfo("完成", f"操作完成！\n共删除了 {deleted_count} 篇文章")
        else:
            messagebox.showwarning("完成", "操作完成，但没有删除任何文章")
    
    def run(self):
        """启动GUI应用"""
        # 设置窗口关闭事件
        def on_closing():
            if self.is_running:
                if messagebox.askokcancel("退出", "删除操作正在进行中，确定要退出吗？"):
                    self.stop_deletion()
                    self.root.after(1000, self.root.destroy)
            else:
                self.root.destroy()
        
        self.root.protocol("WM_DELETE_WINDOW", on_closing)
        
        # 显示使用提示
        self.log_message("欢迎使用微信公众号助手文章删除工具！")
        self.log_message("使用前请确保:")
        self.log_message("1. 已启动Appium服务器")
        self.log_message("2. 手机已连接并开启USB调试")
        self.log_message("3. 已登录微信公众号助手APP")
        self.log_message("4. 建议先使用演练模式测试")
        
        # 启动主循环
        self.root.mainloop()

def main():
    """主函数"""
    # 检查是否在testclaude目录中
    if not os.path.exists("main.py") or not os.path.exists("utils.py"):
        print("错误: 请在testclaude项目目录中运行此程序")
        sys.exit(1)
    
    app = WeChatArticleDeleterGUI()
    app.run()

if __name__ == "__main__":
    main()