#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量文件重命名工具 - 主入口
支持多种重命名规则、预览功能、排序筛选和撤销操作
"""

from tkinter import Tk
from file_renamer import FileRenamerUI


def main():
    """
    主函数：启动应用程序
    """
    # 创建根窗口
    root = Tk()
    
    # 设置窗口图标（可选，如有 icon.ico 文件）
    try:
        # root.iconbitmap('icon.ico')
        pass
    except:
        pass
    
    # 创建应用实例
    app = FileRenamerUI(root)
    
    # 进入主事件循环
    root.mainloop()


if __name__ == "__main__":
    main()
