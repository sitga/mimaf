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
import secrets
import string
import sys
import threading
import time
from getpass import getpass
from pathlib import Path


DATA_FILE = Path.home() / ".password_manager.json"
MASTER_KEY_SALT = "pm_salt_2026_secure"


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


def generate_password(length: int = 16, use_upper: bool = True, use_lower: bool = True, 
                       use_digits: bool = True, use_symbols: bool = True) -> str:
    """生成高强度随机密码"""
    if length < 8:
        length = 8
    if length > 64:
        length = 64
    
    characters = ""
    required_chars = []
    
    if use_upper:
        characters += string.ascii_uppercase
        required_chars.append(secrets.choice(string.ascii_uppercase))
    if use_lower:
        characters += string.ascii_lowercase
        required_chars.append(secrets.choice(string.ascii_lowercase))
    if use_digits:
        characters += string.digits
        required_chars.append(secrets.choice(string.digits))
    if use_symbols:
        symbols = "!@#$%^&*()_+-=[]{}|;:,.<>?"
        characters += symbols
        required_chars.append(secrets.choice(symbols))
    
    if not characters:
        characters = string.ascii_letters + string.digits
        required_chars = [secrets.choice(string.ascii_letters)]
    
    remaining_length = length - len(required_chars)
    password_chars = required_chars + [secrets.choice(characters) for _ in range(remaining_length)]
    random.shuffle(password_chars)
    
    return ''.join(password_chars)


def add_account(master_password: str) -> None:
    """添加新账号"""
    print("\n" + "="*50)
    print("【添加新账号】")
    print("="*50)
    
    name = input("账号名称 (如: GitHub): ").strip()
    username = input("用户名/邮箱: ").strip()
    
    auto_gen = input("是否自动生成随机密码？(Y/n): ").strip().lower()
    if auto_gen != "n":
        try:
            length = int(input("密码长度 (默认16，8-64): ").strip() or "16")
        except ValueError:
            length = 16
        password = generate_password(length)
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


def export_data(master_password: str, filename: str = "password_backup") -> None:
    """导出数据为JSON文件"""
    data = load_data(master_password)
    
    if not data["accounts"]:
        print("[!] 暂无账号数据可导出")
        return
    
    export_data_content = {
        "export_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_accounts": len(data["accounts"]),
        "accounts": data["accounts"]
    }
    
    if not filename.endswith(".json"):
        filename += ".json"
    
    export_path = Path.cwd() / filename
    
    with open(export_path, "w", encoding="utf-8") as f:
        json.dump(export_data_content, f, ensure_ascii=False, indent=2)
    
    print(f"[✓] 成功导出 {len(data['accounts'])} 条账号数据")
    print(f"[✓] 导出文件: {export_path}")


AUTO_LOCK_TIMEOUT = 30

_session = {
    "master_password": None,
    "last_activity": None,
    "locked": False
}

def update_activity():
    """更新最后活动时间"""
    _session["last_activity"] = time.time()

def check_auto_lock():
    """检查是否需要自动锁定"""
    if _session["last_activity"] and _session["master_password"]:
        elapsed = time.time() - _session["last_activity"]
        if elapsed > AUTO_LOCK_TIMEOUT:
            _session["locked"] = True
            return True
    return False

def input_with_timeout(prompt: str, timeout: int = AUTO_LOCK_TIMEOUT) -> str:
    """带超时的输入函数"""
    print(prompt, end="", flush=True)
    
    result = [None]
    
    def get_input():
        try:
            result[0] = sys.stdin.readline().strip()
        except:
            result[0] = None
    
    input_thread = threading.Thread(target=get_input, daemon=True)
    input_thread.start()
    
    start_time = time.time()
    while input_thread.is_alive():
        if time.time() - start_time > timeout:
            print("\n[!] 空闲超时，已自动锁定！")
            return None
        time.sleep(0.1)
    
    return result[0]


def interactive_mode(master_password: str) -> None:
    """交互式模式"""
    _session["master_password"] = master_password
    _session["locked"] = False
    update_activity()
    
    print("\n[✓] 密码管理器已解锁！进入交互式模式。")
    print(f"[i] 空闲 {AUTO_LOCK_TIMEOUT} 秒后将自动锁定")
    print("[i] 输入 'help' 查看可用命令，输入 'quit' 退出")
    
    while True:
        if check_auto_lock():
            print("\n[!] 会话已超时锁定，请重新验证主密码")
            mp = getpass("请输入主密码: ")
            if not verify_master_password(mp):
                print("[✗] 主密码错误！程序退出")
                break
            _session["master_password"] = mp
            _session["locked"] = False
            master_password = mp
            update_activity()
            print("[✓] 重新解锁成功！")
            continue
        
        cmd = input_with_timeout("\npm> ", AUTO_LOCK_TIMEOUT)
        
        if cmd is None:
            print("\n[!] 会话已超时锁定，请重新验证主密码")
            mp = getpass("请输入主密码: ")
            if not verify_master_password(mp):
                print("[✗] 主密码错误！程序退出")
                break
            _session["master_password"] = mp
            _session["locked"] = False
            master_password = mp
            update_activity()
            print("[✓] 重新解锁成功！")
            continue
        
        update_activity()
        cmd = cmd.lower()
        
        if cmd in ["quit", "exit", "q"]:
            print("[i] 再见！")
            break
        elif cmd == "help":
            print("\n可用命令:")
            print("  list    - 列出所有账号")
            print("  add     - 添加新账号")
            print("  show ID - 查看账号详情 (如: show 1)")
            print("  search 关键词 - 搜索账号 (如: search github)")
            print("  delete ID - 删除账号 (如: delete 1)")
            print("  gen [长度] - 生成随机密码 (如: gen 20)")
            print("  export [文件名] - 导出数据为JSON (如: export backup)")
            print("  quit    - 退出程序")
        elif cmd == "list":
            list_accounts(master_password)
        elif cmd == "add":
            add_account(master_password)
        elif cmd.startswith("show "):
            try:
                aid = int(cmd.split()[1])
                show_account(master_password, aid)
            except (ValueError, IndexError):
                print("[✗] 请输入有效的账号ID，如: show 1")
        elif cmd.startswith("search "):
            keyword = cmd[7:].strip()
            if keyword:
                search_accounts(master_password, keyword)
            else:
                print("[✗] 请输入搜索关键词，如: search github")
        elif cmd.startswith("delete "):
            try:
                aid = int(cmd.split()[1])
                delete_account(master_password, aid)
            except (ValueError, IndexError):
                print("[✗] 请输入有效的账号ID，如: delete 1")
        elif cmd.startswith("gen"):
            parts = cmd.split()
            try:
                length = int(parts[1]) if len(parts) > 1 else 16
            except ValueError:
                length = 16
            pwd = generate_password(length)
            print(f"[✓] 生成密码: {pwd}")
        elif cmd.startswith("export"):
            parts = cmd.split()
            filename = parts[1] if len(parts) > 1 else "password_backup"
            export_data(master_password, filename)
        else:
            print("[!] 未知命令，输入 'help' 查看帮助")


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
  python password_manager.py gen 16            # 生成16位随机密码
  python password_manager.py export backup     # 导出数据到backup.json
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
    
    gen_parser = subparsers.add_parser("gen", help="生成随机密码")
    gen_parser.add_argument("length", type=int, nargs="?", default=16, help="密码长度 (默认16)")
    
    export_parser = subparsers.add_parser("export", help="导出数据为JSON文件")
    export_parser.add_argument("filename", nargs="?", default="password_backup", help="导出文件名 (默认password_backup)")
    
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
    
    if args.command == "gen":
        pwd = generate_password(args.length)
        print(f"[✓] 生成密码: {pwd}")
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
    elif args.command == "export":
        export_data(mp, args.filename)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[i] 程序已中断")
        sys.exit(0)
    except Exception as e:
        print(f"\n[✗] 程序出错: {e}")
        sys.exit(1)
