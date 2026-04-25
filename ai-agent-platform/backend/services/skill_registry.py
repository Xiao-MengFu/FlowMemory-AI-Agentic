# backend/services/skill_registry.py
import asyncio
import inspect
from typing import Dict, Any, Callable, Optional, List
from backend.core.logger import logger
from backend.models.schemas import SkillConfig
from backend.core.database import AsyncSessionLocal
from sqlalchemy import select

class SkillRegistry:
    """技能注册中心 - 管理内置和动态技能"""
    _instance: Optional["SkillRegistry"] = None
    _skills: Dict[str, Dict[str, Any]] = {}
    _functions: Dict[str, Callable] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    async def load_from_db(self):
        """从数据库加载所有技能"""
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(SkillConfig))
            skills = result.scalars().all()
            for skill in skills:
                self._skills[skill.name] = {
                    "id": skill.id,
                    "name": skill.name,
                    "description": skill.description,
                    "skill_type": skill.skill_type,
                    "parameters": skill.parameters,
                    "tags": skill.tags
                }
                if skill.skill_type == "python" and skill.code:
                    # 动态执行代码注册函数
                    try:
                        namespace = {}
                        exec(skill.code, namespace)
                        func = namespace.get(skill.name)
                        if callable(func):
                            self._functions[skill.name] = func
                    except Exception as e:
                        logger.error(f"Failed to load skill {skill.name}", error=str(e))
            logger.info(f"Loaded {len(self._skills)} skills from database")

    def register_builtin(self, name: str, description: str, func: Callable, tags: List[str] = None):
        """注册内置技能（硬编码）"""
        self._skills[name] = {
            "name": name,
            "description": description,
            "skill_type": "builtin",
            "parameters": {},
            "tags": tags or []
        }
        self._functions[name] = func
        logger.info(f"Builtin skill registered: {name}")

    def get_skill(self, name: str) -> Optional[Dict]:
        return self._skills.get(name)

    def list_skills(self, skill_type: str = None) -> List[Dict]:
        skills = list(self._skills.values())
        if skill_type:
            skills = [s for s in skills if s.get("skill_type") == skill_type]
        return skills

    async def execute(self, name: str, **kwargs) -> Any:
        if name not in self._functions:
            raise ValueError(f"Skill {name} not found or not callable")
        func = self._functions[name]
        if asyncio.iscoroutinefunction(func):
            return await func(**kwargs)
        else:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, lambda: func(**kwargs))

# 全局单例
skill_registry = SkillRegistry()