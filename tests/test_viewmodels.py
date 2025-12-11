import pytest
from PySide6.QtCore import QObject
from promptforge.viewmodel.prompt_list_vm import PromptListViewModel
from promptforge.viewmodel.editor_vm import EditorViewModel
from promptforge.viewmodel.settings_vm import SettingsViewModel
from promptforge.repository.prompt_repo import PromptRepository

# Note: ViewModels inherit from QObject.
# Tests interacting with signals need a QCoreApplication or QApplication.
# pytest-qt plugin provides `qapp` fixture automatically if installed.


def test_prompt_list_vm_search(session, qapp):
    # Setup Data
    repo = PromptRepository(session)
    repo.create(title="Hello World", content="...")
    repo.create(title="Foo Bar", content="...")

    vm = PromptListViewModel(session)

    # Test initial load
    assert len(vm.prompts) == 2

    # Test Search
    vm.set_search_query("Hello")
    assert len(vm.prompts) == 1
    assert vm.prompts[0].title == "Hello World"

    # Test Clear
    vm.set_search_query("")
    assert len(vm.prompts) == 2


def test_editor_vm_lifecycle(session, qapp):
    vm = EditorViewModel(session)

    # 1. Create New
    vm.create_new_prompt()
    vm.update_title("My New Prompt")
    vm.update_content("Some {{var}} content")

    assert vm.is_dirty == True
    assert vm.title == "My New Prompt"

    # 2. Check Variable Parsing
    # We need to wait for signals or check internal state directly since it's synchronous
    assert "var" in vm._detected_variables

    # 3. Save
    vm.save()
    assert vm.is_dirty == False
    assert vm.current_prompt is not None
    assert vm.current_prompt.id is not None

    # 4. Load
    prompt_id = vm.current_prompt.id
    vm.create_new_prompt()  # Reset
    vm.load_prompt(prompt_id)

    assert vm.title == "My New Prompt"
    assert vm.content == "Some {{var}} content"


def test_editor_vm_generation(session, qapp):
    vm = EditorViewModel(session)
    vm.create_new_prompt()
    vm.update_content("Hello {{name}}, welcome to {{place}}.")

    result = vm.generate_final_content({"name": "User", "place": "PromptForge"})
    assert result == "Hello User, welcome to PromptForge."


def test_editor_vm_versions(session, qapp):
    vm = EditorViewModel(session)
    vm.create_new_prompt()
    vm.update_title("Version Test")

    # Version 1
    vm.update_content("Content V1")
    vm.save()
    assert len(vm.versions) == 1
    assert vm.versions[0]["version_num"] == 1
    assert vm.versions[0]["content"] == "Content V1"

    # Version 2
    vm.update_content("Content V2")
    vm.save()
    assert len(vm.versions) == 2
    # Check ordering (descending)
    assert vm.versions[0]["version_num"] == 2
    assert vm.versions[0]["content"] == "Content V2"
    assert vm.versions[1]["version_num"] == 1

    # Restore V1
    vm.restore_version(1)
    assert vm.content == "Content V1"
    assert (
        vm.is_dirty == True
    )  # Restoration marks as dirty so user can save as new version


def test_editor_vm_run_logging(session, qapp):
    from promptforge.models import Run, Prompt

    vm = EditorViewModel(session)
    vm.create_new_prompt()
    vm.update_title("Run Log Test")
    vm.update_content("Hello {{name}}")
    vm.save()

    prompt_id = vm.current_prompt.id

    # Generate
    result = vm.generate_final_content({"name": "Tester"})
    assert result == "Hello Tester"

    # Check Run Record
    runs = session.query(Run).filter_by(prompt_id=prompt_id).all()
    assert len(runs) == 1
    assert runs[0].content_snapshot == "Hello Tester"

    # Check Last Used At
    prompt = session.get(Prompt, prompt_id)
    assert prompt.last_used_at is not None


def test_settings_vm(session, qapp):
    vm = SettingsViewModel(session)

    vm.set_setting("theme", "dark")
    assert vm.get_setting("theme") == "dark"

    # Reload VM to check persistence
    vm2 = SettingsViewModel(session)
    assert vm2.get_setting("theme") == "dark"


def test_add_favorite_and_tag_to_prompt(session, qapp):
    from promptforge.viewmodel.prompt_list_vm import PromptListViewModel

    vm = PromptListViewModel(session)

    # Create a prompt
    p = vm._prompt_repo.create(title="FavTag Test", content="body")

    # Add to favorites
    vm.add_to_favorites(p.id)
    # Reload and assert
    p2 = vm._prompt_repo.get(p.id)
    assert p2.is_favorite == True

    # Add tag to prompt
    vm.add_tag_to_prompt(p.id, "awesome")
    p3 = vm._prompt_repo.get(p.id)
    assert any(t.name == "awesome" for t in p3.tags)


def test_update_group_parent_self_and_cycle_prevention(session, qapp):
    from promptforge.viewmodel.sidebar_vm import SidebarViewModel

    vm = SidebarViewModel(session)

    # Create groups
    g1 = vm._group_repo.create(name="G1")
    g2 = vm._group_repo.create(name="G2")
    vm.refresh_data()

    # Self-parenting attempt (should fail and return False)
    result = vm.move_group(g1.id, g1.id)
    assert result is False
    g1r = vm._group_repo.get(g1.id)
    assert g1r.parent_id is None

    # Create a parent-child relationship
    result = vm.move_group(g2.id, g1.id)
    assert result is True
    g2r = vm._group_repo.get(g2.id)
    assert g2r.parent_id == g1.id

    # Attempt to set parent of g1 to g2 -> would create a cycle -> should be prevented
    result = vm.move_group(g1.id, g2.id)
    assert result is False
    g1r2 = vm._group_repo.get(g1.id)
    assert g1r2.parent_id is None
