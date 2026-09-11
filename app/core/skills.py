# app/core/skills.py

class SkillRegistry:

    def __init__(self):
        self.skills = []

    def register(self, name: str, description: str, instructions: str):
        self.skills.append({
            "name": name,
            "description": description,
            "instructions": instructions
        })

    def get_skills_prompt(self) -> str:
        skill_text = ""
        for skill in self.skills:
            skill_text += f"""
            Skill: {skill['name']}
            Description: {skill['description']}
            Instructions: {skill['instructions']}
            """
        return skill_text