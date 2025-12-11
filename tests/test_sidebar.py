import pytest
from PySide6.QtCore import Qt
from promptforge.viewmodel.prompt_list_vm import PromptListViewModel
from promptforge.viewmodel.settings_vm import SettingsViewModel
from promptforge.viewmodel.sidebar_vm import SidebarViewModel
from promptforge.view.sidebar_refactored import (
    SidebarWidget as Sidebar,
    SidebarNodeType,
)
from promptforge.view.sidebar_nodes import decode_node as _decode_node


def test_group_item_accepts_drop_and_move_prompt(session, qapp):
    list_vm = PromptListViewModel(session)
    settings_vm = SettingsViewModel(session)
    sidebar_vm = SidebarViewModel(session)

    # Create a group and an ungrouped prompt directly via repository
    g = list_vm._group_repo.create(name="TestGroup")
    p = list_vm._prompt_repo.create(title="Untagged", content="..", group_id=None)

    sidebar = Sidebar(sidebar_vm, list_vm, settings_vm)
    # Force a refresh to sync data
    sidebar_vm.refresh_data()
    list_vm.refresh_prompts()
    sidebar.refresh()

    # Find the QTreeWidgetItem corresponding to the created group
    groups_root = sidebar.tree.topLevelItem(1)  # Fav is 0, groups root is 1
    assert groups_root.text(0).startswith("📁")

    # Find the created group item among children
    group_item = None
    for i in range(groups_root.childCount()):
        child = groups_root.child(i)
        node = _decode_node(child.data(0, Qt.UserRole))
        if node.node_type == SidebarNodeType.GROUP and node.identifier == g.id:
            group_item = child
            break

    assert group_item is not None, (
        f"Group {g.id} not found in sidebar. Children: {[groups_root.child(i).text(0) for i in range(groups_root.childCount())]}"
    )
    flags = group_item.flags()
    assert bool(flags & Qt.ItemIsDropEnabled)

    # Now simulate moving the prompt to the group via the signal (like a successful drop)
    sidebar.tree.promptDropped.emit(p.id, g.id, None)

    # Reload prompt record
    p2 = list_vm._prompt_repo.get(p.id)
    assert p2.group_id == g.id


def test_prompt_ordering_changes_on_drop(session, qapp):
    list_vm = PromptListViewModel(session)
    settings_vm = SettingsViewModel(session)
    sidebar_vm = SidebarViewModel(session)

    g = list_vm._group_repo.create(name="OrderedGroup")
    g = list_vm._group_repo.list()[-1]

    # create 3 prompts in group
    p1 = list_vm._prompt_repo.create(title="A", content="..", group_id=g.id)
    p2 = list_vm._prompt_repo.create(title="B", content="..", group_id=g.id)
    p3 = list_vm._prompt_repo.create(title="C", content="..", group_id=g.id)

    sidebar = Sidebar(sidebar_vm, list_vm, settings_vm)
    sidebar.refresh()

    # initial order by sort_order is A, B, C
    records = [
        list_vm._prompt_repo.get(p1.id),
        list_vm._prompt_repo.get(p2.id),
        list_vm._prompt_repo.get(p3.id),
    ]
    assert [r.sort_order for r in records] == [0, 1, 2]

    # Move C to index 1 (between A and B)
    sidebar.tree.promptDropped.emit(p3.id, g.id, 1)

    # Check new ordering
    records = [
        list_vm._prompt_repo.get(p1.id),
        list_vm._prompt_repo.get(p2.id),
        list_vm._prompt_repo.get(p3.id),
    ]
    assert [r.sort_order for r in records] == [0, 2, 1]


def test_favorites_reorder(session, qapp):
    list_vm = PromptListViewModel(session)
    settings_vm = SettingsViewModel(session)

    # Create 3 prompts and mark all favorite
    p1 = list_vm._prompt_repo.create(
        title="Fav1", content="..", group_id=None, is_favorite=True
    )
    p2 = list_vm._prompt_repo.create(
        title="Fav2", content="..", group_id=None, is_favorite=True
    )
    p3 = list_vm._prompt_repo.create(
        title="Fav3", content="..", group_id=None, is_favorite=True
    )

    # Ensure initial favorite orders
    favs = list_vm._prompt_repo.list_favorites_ordered()
    orders = [f.favorite_order for f in favs]
    assert orders == sorted(orders)

    # Move Fav3 to index 0
    list_vm.set_favorite_position(p3.id, 0)

    favs = list_vm._prompt_repo.list_favorites_ordered()
    assert favs[0].id == p3.id
