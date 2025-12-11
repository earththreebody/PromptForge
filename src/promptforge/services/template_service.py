from typing import Set, Dict, Any, List, Optional
from datetime import datetime, timezone
from jinja2 import Environment, meta, TemplateSyntaxError
from promptforge.repository.template_repo import TemplateRepository
from promptforge.models import Template


class TemplateService:
    def __init__(self, template_repo: TemplateRepository):
        self.env = Environment()
        self.template_repo = template_repo

    def extract_variables(self, content: str) -> Set[str]:
        """
        Extracts variable names from a Jinja2 template string.
        """
        if not content:
            return set()
        try:
            ast = self.env.parse(content)
            return meta.find_undeclared_variables(ast)
        except TemplateSyntaxError:
            # Fallback or handle error? For now, return empty or try regex?
            # Let's assume valid Jinja2 mostly, or return empty set + log error in real app.
            return set()

    def render(self, content: str, variables: Dict[str, Any]) -> str:
        """
        Renders the content with the provided variables.
        """
        try:
            template = self.env.from_string(content)
            return template.render(**variables)
        except Exception as e:
            return f"Error rendering template: {str(e)}"

    def merge_variable_metadata(
        self, detected_vars: Set[str], existing_metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Updates the metadata dictionary to match detected variables.
        - Adds new variables with default empty metadata.
        - Removes variables that are no longer in the content.
        - Preserves metadata for existing variables.
        """
        new_metadata = {}
        for var in detected_vars:
            if var in existing_metadata:
                new_metadata[var] = existing_metadata[var]
            else:
                new_metadata[var] = {
                    "type": "text",  # text, longtext, number, etc.
                    "default": "",
                    "description": "",
                }
        return new_metadata

    def get_built_in_templates(self) -> List[Dict[str, str]]:
        """
        Returns a list of built-in templates.
        """
        # First check if built-in templates exist in DB
        db_built_in = self.template_repo.get_built_in()
        if db_built_in:
            return [{"name": t.name, "content": t.content} for t in db_built_in]

        # Fallback to hardcoded templates if none in DB
        return [
            {
                "name": "Project Structure",
                "content": "# {{project_name}}\n\n## Overview\n{{project_overview}}\n\n## Features\n{% for feature in features %}- {{feature}}\n{% endfor %}",
            },
            {
                "name": "Code Generation",
                "content": "# {{language}} Code\n\n{% if description %}''\n{{description}}\n''\n{% endif %}\n\ndef {{function_name}}({{parameters}}):\n    ''{{function_description}}''\n    # Implementation goes here\n    pass",
            },
            {
                "name": "Bug Report",
                "content": "# Bug Report\n\n## Description\n{{bug_description}}\n\n## Steps to Reproduce\n{% for step in steps %}{{loop.index}}. {{step}}\n{% endfor %}\n\n## Expected Behavior\n{{expected_behavior}}\n\n## Actual Behavior\n{{actual_behavior}}\n\n## Environment\n- OS: {{os}}\n- Version: {{version}}\n",
            },
        ]

    def get_all_templates(self) -> List[Template]:
        """
        Returns all templates from the database.
        """
        return self.template_repo.list()

    def get_template_by_id(self, template_id: int) -> Optional[Template]:
        """
        Returns a template by its ID.
        """
        return self.template_repo.get(template_id)

    def create_template(
        self,
        name: str,
        content: str,
        description: Optional[str] = None,
        is_built_in: bool = False,
    ) -> Template:
        """
        Creates a new template in the database.
        """
        return self.template_repo.create(
            name=name, content=content, description=description, is_built_in=is_built_in
        )

    def update_template(
        self,
        template_id: int,
        name: Optional[str] = None,
        content: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Optional[Template]:
        """
        Updates an existing template in the database.
        """
        template = self.template_repo.get(template_id)
        if template:
            updates = {}
            if name is not None:
                updates["name"] = name
            if content is not None:
                updates["content"] = content
            if description is not None:
                updates["description"] = description
            return self.template_repo.update(template, **updates)
        return None

    def delete_template(self, template_id: int) -> bool:
        """
        Deletes a template from the database.
        """
        template = self.template_repo.get(template_id)
        if not template:
            return False
        # Always attempt to delete the template (no special protection for built-in)
        try:
            self.template_repo.delete(template)
            return True
        except Exception:
            return False

    # NOTE: Built-in template initialization and protection removed as per user request.
    # The service continues to provide built-in template data and CRUD helper functions,
    # but does not enforce special protections or automatic initialization.
