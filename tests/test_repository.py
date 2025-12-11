import pytest
from promptforge.models import Prompt, Tag, Group
from promptforge.repository.prompt_repo import PromptRepository
from promptforge.repository.tag_repo import TagRepository
from promptforge.repository.group_repo import GroupRepository

def test_create_prompt_with_relations(session):
    prompt_repo = PromptRepository(session)
    tag_repo = TagRepository(session)
    group_repo = GroupRepository(session)

    # Create Group
    group = group_repo.create(name="Dev")
    assert group.id is not None

    # Create Tag
    tag = tag_repo.create(name="python")
    assert tag.id is not None

    # Create Prompt
    prompt = prompt_repo.create(
        title="My Prompt",
        content="Write some python code",
        group_id=group.id
    )
    
    # Add tag (need to do this via model manipulation or repo method if exists)
    # Since repo doesn't have specialized add_tag, we do it manually on model
    prompt.tags.append(tag)
    session.commit()

    # Verify
    fetched_prompt = prompt_repo.get(prompt.id)
    assert fetched_prompt is not None
    assert fetched_prompt.title == "My Prompt"
    assert fetched_prompt.group.name == "Dev"
    assert len(fetched_prompt.tags) == 1
    assert fetched_prompt.tags[0].name == "python"

def test_search_prompt(session):
    prompt_repo = PromptRepository(session)
    prompt_repo.create(title="Hello World", content="...")
    prompt_repo.create(title="Python Script", content="...")

    results = prompt_repo.search("Python")
    assert len(results) == 1
    assert results[0].title == "Python Script"

def test_delete_group_cascade(session):
    # Testing DB constraints (cascade) might require enabling FK support in sqlite
    # SQLite requires PRAGMA foreign_keys=ON usually, SQLAlchemy handles this if configured.
    # Let's check if our base setup allows it.
    
    # We might need to ensure engine enables FKs.
    # But for now, let's test if python-side relationship cascade works or DB side.
    # Base models have cascade="all, delete-orphan" for children.
    
    group_repo = GroupRepository(session)
    parent = group_repo.create(name="Parent")
    child = group_repo.create(name="Child", parent_id=parent.id)
    
    session.commit()
    
    group_repo.delete(parent)
    
    # Child should be deleted if python cascade works or DB cascade works
    assert group_repo.get(child.id) is None
