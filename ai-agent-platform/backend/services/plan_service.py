# backend/services/plan_service.py
import json
from typing import List, Dict, Any
from backend.services.vlm_service import VLMService
from backend.core.logger import logger

class PlanService:
    """
    自主任务规划服务
    基于 LLM 将用户目标拆解为结构化步骤
    """
    
    @staticmethod
    async def generate_plan(goal: str, model_id: int, max_steps: int = 5) -> List[Dict]:
        """
        生成任务计划
        :param goal: 用户目标
        :param model_id: 使用的模型 ID
        :return: 步骤列表
        """
        prompt = f"""
You are an expert task planner. Break down the user's goal into a sequence of actionable steps.
Goal: {goal}

Return ONLY a valid JSON list of objects. Each object must have:
- "id": unique string (e.g., "step_1")
- "title": short title of the step (max 10 words)
- "description": detailed description of what to do
- "status": "todo"

Example output:
[
  {{"id": "step_1", "title": "Research Topic", "description": "Search for latest info on...", "status": "todo"}},
  {{"id": "step_2", "title": "Draft Outline", "description": "Create a structure for...", "status": "todo"}}
]

Do not include markdown formatting (like ```json). Just the raw JSON array.
Limit to max {max_steps} steps.
"""
        
        messages = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
        
        try:
            response_text = ""
            # VLMService returns AsyncGenerator[str, None]
            async for token in VLMService.chat_completion(model_id=model_id, messages=messages, stream=False):
                response_text += token
            
            # Clean up potential markdown artifacts
            clean_json = response_text.strip()
            if "```json" in clean_json:
                clean_json = clean_json.split("```json")[1].split("```")[0].strip()
            elif "```" in clean_json:
                clean_json = clean_json.split("```")[1].split("```")[0].strip()
            
            plan = json.loads(clean_json)
            logger.info("Plan generated", steps=len(plan))
            return plan
            
        except Exception as e:
            logger.error("Plan generation failed", error=str(e), response=response_text[:200])
            return [{
                "id": "error_step", 
                "title": "Generation Error", 
                "description": f"Failed to parse plan: {str(e)}", 
                "status": "error"
            }]