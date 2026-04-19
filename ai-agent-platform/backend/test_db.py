import asyncio
import sys
import os

# 确保 backend 目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.database import init_db

async def main():
    await init_db()
    print("✅ 数据库初始化成功！")

if __name__ == "__main__":
    asyncio.run(main())
