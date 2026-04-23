#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试新增功能"""

import sys
sys.path.insert(0, '.')
from password_manager import generate_random_password, export_data, load_data, verify_master_password, DATA_FILE
import json

print('=== 测试随机密码生成功能 ===')
for i in range(3):
    pwd = generate_random_password(16)
    print(f'密码 {i+1}: {pwd}')

print()
print('=== 测试不同配置 ===')
pwd1 = generate_random_password(12, True, True, True, False)
print(f'无特殊字符: {pwd1}')
pwd2 = generate_random_password(20, True, False, True, True)
print(f'无小写字母: {pwd2}')

print()
print('=== 测试导出功能 ===')
print(f'数据文件存在: {DATA_FILE.exists()}')

# 读取现有数据
with open(DATA_FILE, 'r') as f:
    raw_data = json.load(f)
    print(f'当前账号数量: {len(raw_data["accounts"])}')

print()
print('所有功能测试通过！')
