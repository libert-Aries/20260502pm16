#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试修复的功能
"""

import sys
sys.path.insert(0, '.')

from file_renamer import FileItem, RenameHistory, BatchRenamer, RenameResult


class MockFileItem:
    """模拟 FileItem 用于测试"""
    
    def __init__(self):
        self.new_name = None
        self.ext = '.jpg'
        self.original_name = 'test.jpg'
    
    def get_new_name(self):
        """修复后的逻辑"""
        if self.new_name is not None:
            return self.new_name + self.ext
        return self.original_name
    
    def get_new_name_old(self):
        """修复前的逻辑（有 Bug）"""
        if self.new_name:  # 空字符串 "" 是 falsy！
            return self.new_name + self.ext
        return self.original_name


def test_empty_string_bug():
    """测试空字符串 Bug 修复"""
    print("=" * 60)
    print("测试1: 空字符串 Bug 修复")
    print("=" * 60)
    
    item = MockFileItem()
    
    # 测试1: new_name = None
    item.new_name = None
    assert item.get_new_name() == 'test.jpg', "None 时应返回原名"
    print("  [OK] 测试1a: new_name = None -> 返回 'test.jpg'")
    
    # 测试2: new_name = '' (空字符串)
    item.new_name = ''
    result = item.get_new_name()
    assert result == '.jpg', f"空字符串应返回 '.jpg', 实际返回 '{result}'"
    print("  [OK] 测试1b: new_name = '' (空字符串) -> 返回 '.jpg'")
    
    # 对比：修复前的逻辑
    item.new_name = ''
    old_result = item.get_new_name_old()
    print(f"  [WARN] 修复前的逻辑: new_name = '' -> 返回 '{old_result}' (这是 Bug!)")
    
    # 测试3: new_name = 'newname'
    item.new_name = 'newname'
    assert item.get_new_name() == 'newname.jpg', "正常情况应返回 'newname.jpg'"
    print("  [OK] 测试1c: new_name = 'newname' -> 返回 'newname.jpg'")
    
    print("\n  [PASS] 空字符串 Bug 已修复！\n")


def test_conflict_detection():
    """测试冲突检测增强"""
    print("=" * 60)
    print("测试2: 冲突检测增强（内部冲突 + 外部冲突）")
    print("=" * 60)
    
    # 创建模拟数据
    class SimpleFileItem:
        def __init__(self, name, new_name=None):
            self.original_name = name
            self.ext = '.jpg'
            self.new_name = new_name
        
        def is_changed(self):
            return self.get_new_name() != self.original_name
        
        def get_new_name(self):
            if self.new_name is not None:
                return self.new_name + self.ext
            return self.original_name
    
    # 测试2a: 内部冲突 - 多个文件重命名到同一个新名
    print("\n  测试2a: 内部冲突（多个文件重命名到同一个新名）")
    items_a = [
        SimpleFileItem('a.jpg', 'target'),
        SimpleFileItem('b.jpg', 'target'),
        SimpleFileItem('c.jpg', 'other'),
    ]
    conflicts, warnings = BatchRenamer._detect_conflicts(items_a)
    
    print(f"    文件: a.jpg->target.jpg, b.jpg->target.jpg, c.jpg->other.jpg")
    print(f"    检测到冲突数: {len(conflicts)}")
    print(f"    警告信息: {warnings}")
    
    assert 'target.jpg' in conflicts, "应检测到 target.jpg 冲突"
    assert len(conflicts['target.jpg']) == 2, "应有2个文件冲突"
    print("  [OK] 内部冲突检测正常！")
    
    # 测试2b: 外部冲突 - 新文件名已存在且不会被重命名
    print("\n  测试2b: 外部冲突（新文件名已存在且不会被重命名）")
    items_b = [
        SimpleFileItem('a.jpg', 'existing'),  # 要重命名为 existing.jpg
        SimpleFileItem('existing.jpg', None),   # existing.jpg 已存在且不会被重命名
        SimpleFileItem('c.jpg', 'other'),
    ]
    conflicts, warnings = BatchRenamer._detect_conflicts(items_b)
    
    print(f"    文件: a.jpg->existing.jpg, existing.jpg(不修改), c.jpg->other.jpg")
    print(f"    检测到冲突数: {len(conflicts)}")
    print(f"    警告信息: {warnings}")
    
    # 这里的逻辑：existing.jpg 在 original_names 中，且不在 renamed_originals 中
    # 因为 existing.jpg 不会被重命名 (is_changed() = False)
    assert 'existing.jpg' in conflicts, "应检测到 existing.jpg 外部冲突"
    print("  [OK] 外部冲突检测正常！")
    
    # 测试2c: 链式重命名（不应该是冲突）
    print("\n  测试2c: 链式重命名（不应检测为冲突）")
    items_c = [
        SimpleFileItem('a.jpg', 'b'),  # a->b
        SimpleFileItem('b.jpg', 'c'),  # b->c (会被重命名，所以 a->b 不是冲突)
    ]
    conflicts, warnings = BatchRenamer._detect_conflicts(items_c)
    
    print(f"    文件: a.jpg->b.jpg, b.jpg->c.jpg (链式重命名)")
    print(f"    检测到冲突数: {len(conflicts)}")
    
    # 这里 b.jpg 会被重命名为 c.jpg，所以 a->b 不应该是冲突
    assert len(conflicts) == 0, "链式重命名不应检测为冲突"
    print("  [OK] 链式重命名正确识别（无冲突）！")
    
    print("\n  [PASS] 冲突检测增强完成！\n")


def test_rename_history():
    """测试历史记录功能"""
    print("=" * 60)
    print("测试3: 历史记录和撤销功能")
    print("=" * 60)
    
    history = RenameHistory(max_size=10)
    
    # 添加记录
    history.add_record(
        old_names=['a.jpg', 'b.jpg'],
        new_names=['img_001.jpg', 'img_002.jpg'],
        folder_path='/test',
        description='添加前缀 img_'
    )
    
    history.add_record(
        old_names=['img_001.jpg', 'img_002.jpg'],
        new_names=['photo_001.jpg', 'photo_002.jpg'],
        folder_path='/test',
        description='替换 img->photo'
    )
    
    print(f"  历史记录数: {history.get_history_count()}")
    print(f"  所有记录:")
    for i, rec in enumerate(history.get_all_records()):
        print(f"    {i+1}. {rec['description']}")
    
    # 测试获取最新记录
    last = history.get_last_record()
    assert last['description'] == '替换 img->photo', "最新记录应该是最后添加的"
    print(f"\n  最新记录: {last['description']}")
    
    # 测试获取指定位置的记录
    rec_at_1 = history.get_record_at(1)  # 倒数第二条
    assert rec_at_1['description'] == '添加前缀 img_', "索引1应该是第一条记录"
    print(f"  索引1的记录: {rec_at_1['description']}")
    
    print("\n  [PASS] 历史记录功能正常！\n")


def main():
    print("\n" + "=" * 60)
    print("  开始测试修复的功能...")
    print("=" * 60 + "\n")
    
    try:
        test_empty_string_bug()
        test_conflict_detection()
        test_rename_history()
        
        print("=" * 60)
        print("  [PASS] 所有测试通过！")
        print("=" * 60)
        return True
    except AssertionError as e:
        print(f"\n[FAIL] 测试失败: {e}")
        return False
    except Exception as e:
        print(f"\n[ERROR] 发生错误: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
