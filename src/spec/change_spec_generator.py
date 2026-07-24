import json
import logging
from typing import Dict, Any

import config
from src.llm import get_llm_provider

logger = logging.getLogger("change_spec_generator")

SYSTEM_PROMPT = """
You are an expert Mobile Software Architect and AI Engineer specializing in translating Web applications (React/Vite/Tailwind created in Lovable) into Mobile Applications (React Native / Expo / Flutter running in Replit).

Your task is to analyze the recent diffs, modified files, and user intent from a Lovable project, and produce a structured "Change Spec" JSON object.

The Change Spec must specify:
1. "summary": Brief description of feature added in Lovable.
2. "intent": User prompt and goal.
3. "web_diff_summary": High-level changes made in the web codebase.
4. "mobile_adaptation_plan": How to convert Web UI/hooks to Mobile React Native/Expo UI and storage APIs.
5. "native_permissions": Any required permissions (Camera, Storage, Notifications, etc.).
6. "file_actions": List of actions for Replit:
   - "path": File path in mobile codebase.
   - "action": "CREATE", "MODIFY", or "DELETE".
   - "description": Explanation of code changes required.
   - "proposed_code": Suggested Mobile React Native implementation.
7. "build_commands": List of terminal verification commands to execute in Replit (e.g. "npm run build", "npx expo doctor").
"""

class ChangeSpecGenerator:
    """Generates structured Mobile Change Spec using the active LLM Provider."""

    def __init__(self):
        try:
            self.provider = get_llm_provider()
        except Exception as e:
            logger.warning(f"Could not initialize LLM provider ({e}). Fallback mode enabled.")
            self.provider = None

    def generate_spec(self, lovable_changes: Dict[str, Any]) -> Dict[str, Any]:
        """Generates structured Change Spec from Lovable payload using configured LLM Provider."""
        logger.info(f"Generating Mobile Change Spec using Provider='{config.LLM_PROVIDER}', Model='{config.LLM_MODEL}'...")

        if not self.provider:
            return self._generate_fallback_spec(lovable_changes)

        user_content = f"""
        LOVABLE PROJECT METADATA:
        - Project ID: {lovable_changes.get('project_id')}
        - Project Name: {lovable_changes.get('project_name')}
        - User Prompt: {lovable_changes.get('user_prompt')}

        MODIFIED FILES & DIFFS:
        {json.dumps(lovable_changes.get('modified_files', []), indent=2)}

        DEPENDENCIES ADDED:
        {json.dumps(lovable_changes.get('dependencies_added', []), indent=2)}

        Please analyze these changes and return ONLY a valid JSON object matching the Change Spec schema.
        """

        try:
            raw_response = self.provider.generate(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_content
            )
            cleaned_response = raw_response.strip()
            if cleaned_response.startswith("```json"):
                cleaned_response = cleaned_response[7:]
            if cleaned_response.endswith("```"):
                cleaned_response = cleaned_response[:-3]
            
            return json.loads(cleaned_response.strip())
        except Exception as e:
            logger.error(f"Error calling LLM Provider '{config.LLM_PROVIDER}': {e}. Falling back to default spec.")
            return self._generate_fallback_spec(lovable_changes)

    def _generate_fallback_spec(self, lovable_changes: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "summary": f"Sync feature '{lovable_changes.get('user_prompt')}' to Mobile",
            "intent": lovable_changes.get("user_prompt"),
            "web_diff_summary": f"Modified {len(lovable_changes.get('modified_files', []))} files in Lovable",
            "mobile_adaptation_plan": "Convert React DOM components to React Native View/Text and AsyncStorage for theme persistence.",
            "native_permissions": [],
            "file_actions": [
                {
                    "path": "src/components/MobileNavbar.tsx",
                    "action": "MODIFY",
                    "description": "Add dark mode toggle button using React Native Pressable and Ionicons",
                    "proposed_code": "// React Native implementation of Dark Mode toggle\nimport { Pressable, Text } from 'react-native';"
                },
                {
                    "path": "src/hooks/useMobileTheme.ts",
                    "action": "CREATE",
                    "description": "Mobile theme hook using AsyncStorage",
                    "proposed_code": "// Mobile theme hook using AsyncStorage\nimport AsyncStorage from '@react-native-async-storage/async-storage';"
                }
            ],
            "build_commands": [
                "npm run lint",
                "npx tsc --noEmit"
            ]
        }
