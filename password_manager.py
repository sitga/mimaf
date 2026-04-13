#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地命令行密码管理器
使用Python标准库实现，无需额外依赖
"""

import argparse
import hashlib
import json
import os
import random
import string
import sys
import threading
import time
from getpass import getpass
from pathlib import Path


DATA_FILE = Path.home() / ".password_manager.json"
MASTER_KEY_SALT = "pm_salt_2026_secure"
AUTO_LOCK_TIMEOUT = 30

auto_lock_timer = None
auto_lock_event = threading.Event()
current_master_password = None


def generate_random_password(length: int = 16, include_upper: bool = True, 
                             include_lower: bool = True, include_digits: bool = True, 
                             include_symbols: bool = True) -> str:
    """生成高强度随机密码"""
    characters = ""
    if include_upper:
        characters += string.ascii_uppercase
    if include_lower:
        characters += string.ascii_lowercase
    if include_digits:
        characters += string.digits
    if include_symbols:
        characters += "!@#$%^&*()_+-=[]{}|;:,.<>?"
    
    if not characters:
        characters = string.ascii_letters + string.digits
    
    password = []
    if include_upper:
        password.append(random.choice(string.ascii_uppercase))
    if include_lower:
        password.append(random.choice(string.ascii_lowercase))
    if include_digits:
        password.append(random.choice(string.digits))
    if include_symbols:
        password.append(random.choice("!@#$%^&*()_+-=[]{}|;:,.<>?"))
    
    remaining_length = length - len(password)
    for _ in range(remaining_length):
        password.append(random.choice(characters))
    
    random.shuffle(password)
    return ''.join(password)


def reset_auto_lock_timer():
    """重置自动锁定计时器"""
    global auto_lock_timer
    if auto_lock_timer:
        auto_lock_timer.cancel()
    auto_lock_timer = threading.Timer(AUTO_LOCK_TIMEOUT, auto_lock)
    auto_lock_timer.daemon = True
    auto_lock_timer.start()


def auto_lock():
    """自动锁定回调函数"""
    auto_lock_event.set()


def export_data(master_password: str, export_path: str = None) -> None:
    """导出所有账号密码数据为JSON文件"""
    data = load_data(master_password)
    
    if not data["accounts"]:
        print("[!] 暂无账号数据可导出")
        return
    
    if export_path is None:
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        export_path = f"password_export_{timestamp}.json"
    
    export_data_content = {
        "export_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_accounts": len(data["accounts"]),
        "accounts": data["accounts"]
    }
    
    with open(export_path, "w", encoding="utf-8") as f:
        json.dump(export_data_content, f, ensure_ascii=False, indent=2)
    
    print(f"[✓] 已成功导出 {len(data['accounts'])} 条账号数据到: {export_path}")


def derive_key(password: str) -> str:
    """从密码派生加密密钥"""
    return hashlib.sha256((password + MASTER_KEY_SALT).encode()).hexdigest()


def xor_encrypt(text: str, key: str) -> str:
    """简单XOR加密"""
    encrypted = []
    key_len = len(key)
    for i, char in enumerate(text):
        encrypted.append(chr(ord(char) ^ ord(key[i % key_len])))
    return "".join(encrypted)


def xor_decrypt(encrypted: str, key: str) -> str:
    """简单XOR解密"""
    return xor_encrypt(encrypted, key)


def init_data_file(master_password: str) -> None:
    """初始化数据文件"""
    master_hash = derive_key(master_password)
    data = {
        "master_hash": master_hash,
        "accounts": []
    }
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"[✓] 数据文件已创建: {DATA_FILE}")


def verify_master_password(master_password: str) -> bool:
    """验证主密码"""
    if not DATA_FILE.exists():
        return False
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["master_hash"] == derive_key(master_password)


def load_data(master_password: str) -> dict:
    """加载并解密数据"""
    key = derive_key(master_password)
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    decrypted_accounts = []
    for acc in data["accounts"]:
        decrypted_acc = {
            "id": acc["id"],
            "name": xor_decrypt(acc["name"], key),
            "username": xor_decrypt(acc["username"], key),
            "password": xor_decrypt(acc["password"], key),
            "url": xor_decrypt(acc["url"], key) if acc["url"] else "",
            "note": xor_decrypt(acc["note"], key) if acc["note"] else "",
            "created_at": acc["created_at"]
        }
        decrypted_accounts.append(decrypted_acc)
    
    data["accounts"] = decrypted_accounts
    return data


def save_data(data: dict, master_password: str) -> None:
    """加密并保存数据"""
    key = derive_key(master_password)
    encrypted_accounts = []
    for acc in data["accounts"]:
        encrypted_acc = {
            "id": acc["id"],
            "name": xor_encrypt(acc["name"], key),
            "username": xor_encrypt(acc["username"], key),
            "password": xor_encrypt(acc["password"], key),
            "url": xor_encrypt(acc["url"], key) if acc["url"] else "",
            "note": xor_encrypt(acc["note"], key) if acc["note"] else "",
            "created_at": acc["created_at"]
        }
        encrypted_accounts.append(encrypted_acc)
    
    data["accounts"] = encrypted_accounts
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def add_account(master_password: str) -> None:
    """添加新账号"""
    print("\n" + "="*50)
    print("【添加新账号】")
    print("="*50)
    
    name = input("账号名称 (如: GitHub): ").strip()
    username = input("用户名/邮箱: ").strip()
    
    use_random = input("是否使用随机生成密码？(y/N): ").strip().lower()
    if use_random == "y":
        try:
            length = input("密码长度 (默认16): ").strip()
            length = int(length) if length else 16
            if length < 8:
                length = 8
                print("[i] 密码长度已调整为最小值 8")
            elif length > 64:
                length = 64
                print("[i] 密码长度已调整为最大值 64")
        except ValueError:
            length = 16
        
        password = generate_random_password(length)
        print(f"[✓] 已生成随机密码: {password}")
    else:
        password = getpass("密码: ").strip()
    
    url = input("网址 (可选): ").strip()
    note = input("备注 (可选): ").strip()
    
    if not name or not username or not password:
        print("[✗] 账号名称、用户名、密码为必填项！")
        return
    
    import time
    data = load_data(master_password)
    new_id = max([acc["id"] for acc in data["accounts"]], default=0) + 1
    
    new_account = {
        "id": new_id,
        "name": name,
        "username": username,
        "password": password,
        "url": url,
        "note": note,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
    }
    
    data["accounts"].append(new_account)
    save_data(data, master_password)
    print(f"[✓] 账号 '{name}' 添加成功！")


def list_accounts(master_password: str) -> None:
    """列出所有账号"""
    data = load_data(master_password)
    if not data["accounts"]:
        print("[!] 暂无账号数据，请先添加账号。")
        return
    
    print("\n" + "="*90)
    print(f"| {'ID':<3} | {'账号名称':<20} | {'用户名':<25} | {'网址':<25} | {'创建时间':<16} |")
    print("="*90)
    
    for acc in sorted(data["accounts"], key=lambda x: x["id"]):
        name_short = acc["name"][:18] + ".." if len(acc["name"]) > 18 else acc["name"]
        username_short = acc["username"][:23] + ".." if len(acc["username"]) > 23 else acc["username"]
        url_short = (acc["url"][:23] + "..") if acc["url"] and len(acc["url"]) > 23 else acc["url"]
        print(f"| {acc['id']:<3} | {name_short:<20} | {username_short:<25} | {url_short:<25} | {acc['created_at']:<16} |")
    
    print("="*90)
    print(f"[i] 共 {len(data['accounts'])} 条账号记录")


def show_account(master_password: str, account_id: int) -> None:
    """查看指定账号详情"""
    data = load_data(master_password)
    acc = next((a for a in data["accounts"] if a["id"] == account_id), None)
    
    if not acc:
        print(f"[✗] 未找到 ID 为 {account_id} 的账号")
        return
    
    print("\n" + "="*50)
    print(f"【账号详情 - ID: {account_id}】")
    print("="*50)
    print(f"账号名称: {acc['name']}")
    print(f"用户名:   {acc['username']}")
    print(f"密码:     {acc['password']}")
    print(f"网址:     {acc['url'] or '-'}")
    print(f"备注:     {acc['note'] or '-'}")
    print(f"创建时间: {acc['created_at']}")
    print("="*50)


def search_accounts(master_password: str, keyword: str) -> None:
    """搜索账号"""
    data = load_data(master_password)
    keyword_lower = keyword.lower()
    
    results = []
    for acc in data["accounts"]:
        if (keyword_lower in acc["name"].lower() or
            keyword_lower in acc["username"].lower() or
            keyword_lower in (acc["url"] or "").lower() or
            keyword_lower in (acc["note"] or "").lower()):
            results.append(acc)
    
    if not results:
        print(f"[!] 未找到包含 '{keyword}' 的账号")
        return
    
    print(f"\n[i] 搜索 '{keyword}'，找到 {len(results)} 条结果：")
    print("="*90)
    print(f"| {'ID':<3} | {'账号名称':<20} | {'用户名':<25} | {'网址':<25} | {'创建时间':<16} |")
    print("="*90)
    
    for acc in results:
        name_short = acc["name"][:18] + ".." if len(acc["name"]) > 18 else acc["name"]
        username_short = acc["username"][:23] + ".." if len(acc["username"]) > 23 else acc["username"]
        url_short = (acc["url"][:23] + "..") if acc["url"] and len(acc["url"]) > 23 else acc["url"]
        print(f"| {acc['id']:<3} | {name_short:<20} | {username_short:<25} | {url_short:<25} | {acc['created_at']:<16} |")
    
    print("="*90)


def delete_account(master_password: str, account_id: int) -> None:
    """删除账号"""
    data = load_data(master_password)
    acc = next((a for a in data["accounts"] if a["id"] == account_id), None)
    
    if not acc:
        print(f"[✗] 未找到 ID 为 {account_id} 的账号")
        return
    
    confirm = input(f"[!] 确定要删除账号 '{acc['name']}' 吗？(y/N): ").strip().lower()
    if confirm != "y":
        print("[i] 已取消删除")
        return
    
    data["accounts"] = [a for a in data["accounts"] if a["id"] != account_id]
    save_data(data, master_password)
    print(f"[✓] 账号 '{acc['name']}' 已删除")


def interactive_mode(master_password: str) -> None:
    """交互式模式"""
    global auto_lock_timer, current_master_password
    current_master_password = master_password
    
    reset_auto_lock_timer()
    
    print("\n[✓] 密码管理器已解锁！进入交互式模式。")
    print("[i] 输入 'help' 查看可用命令，输入 'quit' 退出")
    print("[i] 终端闲置 30 秒后将自动锁定")
    
    import threading
    
    def monitor_input():
        while not auto_lock_event.is_set():
            time.sleep(1)
    
    input_monitor = threading.Thread(target=monitor_input, daemon=True)
    input_monitor.start()
    
    while True:
        if auto_lock_event.is_set():
            print("\n[!] 终端闲置过久，已自动锁定，请重新输入主密码")
            break
        
        try:
            cmd = input("\npm> ").strip()
        except EOFError:
            break
        
        if not cmd:
            continue
        
        cmd_lower = cmd.strip().lower()
        
        reset_auto_lock_timer()
        
        if cmd_lower in ["quit", "exit", "q"]:
            print("[i] 再见！")
            break
        elif cmd_lower == "help":
            print("\n可用命令:")
            print("  list          - 列出所有账号")
            print("  add           - 添加新账号")
            print("  show ID       - 查看账号详情 (如: show 1)")
            print("  search 关键词  - 搜索账号 (如: search github)")
            print("  delete ID     - 删除账号 (如: delete 1)")
            print("  genpassword   - 生成随机密码")
            print("  export        - 导出数据为JSON文件")
            print("  quit          - 退出程序")
        elif cmd_lower == "list":
            list_accounts(master_password)
        elif cmd_lower == "add":
            add_account(master_password)
        elif cmd_lower.startswith("show "):
            try:
                aid = int(cmd.split()[1])
                show_account(master_password, aid)
            except (ValueError, IndexError):
                print("[✗] 请输入有效的账号ID，如: show 1")
        elif cmd_lower.startswith("search "):
            keyword = cmd[7:].strip()
            if keyword:
                search_accounts(master_password, keyword)
            else:
                print("[✗] 请输入搜索关键词，如: search github")
        elif cmd_lower.startswith("delete "):
            try:
                aid = int(cmd.split()[1])
                delete_account(master_password, aid)
            except (ValueError, IndexError):
                print("[✗] 请输入有效的账号ID，如: delete 1")
        elif cmd_lower == "genpassword":
            try:
                length = input("密码长度 (默认16): ").strip()
                length = int(length) if length else 16
                length = max(8, min(64, length))
            except ValueError:
                length = 16
            pwd = generate_random_password(length)
            print(f"[✓] 生成的随机密码: {pwd}")
        elif cmd_lower == "export":
            export_file = input("导出文件路径 (直接回车使用默认): ").strip()
            if export_file:
                export_data(master_password, export_file)
            else:
                export_data(master_password)
        else:
            print("[!] 未知命令，输入 'help' 查看帮助")
    
    if auto_lock_timer:
        auto_lock_timer.cancel()
    auto_lock_event.clear()


def main():
    parser = argparse.ArgumentParser(
        description="本地命令行密码管理器 v2.0",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python password_manager.py init              # 首次使用，初始化主密码
  python password_manager.py                   # 进入交互式模式
  python password_manager.py list              # 列出所有账号
  python password_manager.py add               # 添加新账号
  python password_manager.py show 1            # 查看ID为1的账号详情
  python password_manager.py search github     # 搜索包含github的账号
  python password_manager.py delete 1          # 删除ID为1的账号
  python password_manager.py genpassword       # 生成随机密码
  python password_manager.py export            # 导出数据为JSON文件
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    subparsers.add_parser("init", help="初始化密码管理器，设置主密码")
    subparsers.add_parser("list", help="列出所有账号")
    subparsers.add_parser("add", help="添加新账号")
    
    show_parser = subparsers.add_parser("show", help="查看账号详情")
    show_parser.add_argument("id", type=int, help="账号ID")
    
    search_parser = subparsers.add_parser("search", help="搜索账号")
    search_parser.add_argument("keyword", help="搜索关键词")
    
    delete_parser = subparsers.add_parser("delete", help="删除账号")
    delete_parser.add_argument("id", type=int, help="账号ID")
    
    genpassword_parser = subparsers.add_parser("genpassword", help="生成随机密码")
    genpassword_parser.add_argument("-l", "--length", type=int, default=16, help="密码长度 (默认16)")
    
    export_parser = subparsers.add_parser("export", help="导出数据为JSON文件")
    export_parser.add_argument("-o", "--output", type=str, help="导出文件路径")
    
    args = parser.parse_args()
    
    print("="*50)
    print("      🔐 本地命令行密码管理器 v2.0")
    print("="*50)
    
    if args.command == "init":
        if DATA_FILE.exists():
            print("[!] 密码管理器已初始化！")
            overwrite = input("是否重置并清空所有数据？(y/N): ").strip().lower()
            if overwrite != "y":
                print("[i] 已取消")
                return
        
        while True:
            mp1 = getpass("请设置主密码: ")
            mp2 = getpass("请再次输入主密码: ")
            if mp1 == mp2 and len(mp1) >= 4:
                init_data_file(mp1)
                print("[✓] 主密码设置成功！请牢记此密码！")
                break
            elif len(mp1) < 4:
                print("[!] 主密码至少需要4个字符，请重新输入")
            else:
                print("[!] 两次输入不一致，请重新输入")
        return
    
    if not DATA_FILE.exists():
        print("[!] 检测到首次使用，请先运行初始化命令：")
        print("    python password_manager.py init")
        return
    
    mp = getpass("请输入主密码: ")
    if not verify_master_password(mp):
        print("[✗] 主密码错误！")
        sys.exit(1)
    
    if args.command is None:
        interactive_mode(mp)
    elif args.command == "list":
        list_accounts(mp)
    elif args.command == "add":
        add_account(mp)
    elif args.command == "show":
        show_account(mp, args.id)
    elif args.command == "search":
        search_accounts(mp, args.keyword)
    elif args.command == "delete":
        delete_account(mp, args.id)
    elif args.command == "genpassword":
        length = max(8, min(64, args.length))
        pwd = generate_random_password(length)
        print(f"[✓] 生成的随机密码: {pwd}")
    elif args.command == "export":
        export_data(mp, args.output)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[i] 程序已中断")
        sys.exit(0)
    except Exception as e:
        print(f"\n[✗] 程序出错: {e}")
        sys.exit(1)
