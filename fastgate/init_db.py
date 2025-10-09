"""
数据库初始化脚本
用于创建表结构和初始数据
"""

from fastgate.core.db import Base, engine
from fastgate.model.user import User
from fastgate.model.service import Service
import bcrypt

def init_db():
    """初始化数据库"""
    # 创建所有表
    Base.metadata.create_all(bind=engine)
    print("数据库表创建完成")

def create_admin_user():
    """创建管理员用户"""
    from fastgate.core.db import SessionLocal
    from fastgate.core.config import settings
    
    db = SessionLocal()
    
    # 检查是否已存在管理员用户
    existing_user = db.query(User).filter(User.username == "admin").first()
    if existing_user:
        print("管理员用户已存在")
        db.close()
        return
    
    # 创建管理员用户
    admin_user = User(
        username="admin",
        email="admin@example.com",
        role="admin"
    )
    
    # 设置默认密码
    default_password = getattr(settings, "DEFAULT_ADMIN_PASSWORD", "admin123")
    admin_user.set_password(default_password)
    
    db.add(admin_user)
    db.commit()
    db.refresh(admin_user)
    db.close()
    
    print(f"管理员用户创建成功，用户名: admin, 默认密码: {default_password}")

def drop_db():
    """删除所有表"""
    Base.metadata.drop_all(bind=engine)
    print("数据库表删除成功")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "drop":
            drop_db()
        elif sys.argv[1] == "create_admin":
            create_admin_user()
        else:
            print("Usage: python init_db.py [drop|create_admin]")
    else:
        init_db()
        create_admin_user()