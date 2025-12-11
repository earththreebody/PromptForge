from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView
from promptforge.view.sidebar_refactored import (
    SidebarWidget as Sidebar,
    SidebarNodeType,
)
from promptforge.view.sidebar_nodes import decode_node as _decode_node
from promptforge.viewmodel.prompt_list_vm import PromptListViewModel
from promptforge.viewmodel.settings_vm import SettingsViewModel
from promptforge.viewmodel.sidebar_vm import SidebarViewModel


def find_item_for_node(sidebar, node_type, identifier=None):
    tree = sidebar.tree
    for i in range(tree.topLevelItemCount()):
        parent = tree.topLevelItem(i)
        if not parent:
            continue
        node = _decode_node(parent.data(0, Qt.UserRole))
        if node and node.node_type == node_type and node.identifier == identifier:
            return parent
        for j in range(parent.childCount()):
            child = parent.child(j)
            if not child:
                continue
            node = _decode_node(child.data(0, Qt.UserRole))
            if node and node.node_type == node_type and node.identifier == identifier:
                return child
    return None


def test_get_drop_destination_append_into_group(session, qapp):
    list_vm = PromptListViewModel(session)
    settings_vm = SettingsViewModel(session)
    sidebar_vm = SidebarViewModel(session)

    # Create group and one prompt inside it
    g = list_vm._group_repo.create(name="AppendGroup")
    list_vm._prompt_repo.create(title="A", content="..", group_id=g.id)

    sidebar = Sidebar(sidebar_vm, list_vm, settings_vm)
    sidebar_vm.refresh_data()
    list_vm.refresh_prompts()
    sidebar.refresh()

    group_item = find_item_for_node(sidebar, SidebarNodeType.GROUP, g.id)
    assert group_item is not None

    # Manager should append to group (index=1)
    # Access the DragDropManager through the drag_handler
    manager = sidebar.tree.drag_handler.drag_manager
    parent_node, index = manager.get_drop_destination(
        group_item, QAbstractItemView.OnItem, SidebarNodeType.PROMPT
    )
    assert parent_node is not None
    assert parent_node.node_type == SidebarNodeType.GROUP
    assert parent_node.identifier == g.id
    assert index == 1


def test_get_drop_destination_above_item(session, qapp):
    list_vm = PromptListViewModel(session)
    settings_vm = SettingsViewModel(session)
    sidebar_vm = SidebarViewModel(session)

    g = list_vm._group_repo.create(name="InsertGroup")
    list_vm._prompt_repo.create(title="A", content="..", group_id=g.id)
    p2 = list_vm._prompt_repo.create(title="B", content="..", group_id=g.id)

    sidebar = Sidebar(sidebar_vm, list_vm, settings_vm)
    sidebar_vm.refresh_data()
    list_vm.refresh_prompts()
    sidebar.refresh()

    # Find item for p2 in group (should be second child -- index 1 within siblings by PROMPT type)
    # Find item p2 by locating the group and checking its children
    group_item = find_item_for_node(sidebar, SidebarNodeType.GROUP, g.id)
    assert group_item is not None
    p2_item = None
    for i in range(group_item.childCount()):
        c = group_item.child(i)
        node = _decode_node(c.data(0, Qt.UserRole))
        if (
            node
            and node.node_type == SidebarNodeType.PROMPT
            and node.identifier == p2.id
        ):
            p2_item = c
            break
    assert p2_item is not None

    manager = sidebar.tree.drag_handler.drag_manager
    parent_node, index = manager.get_drop_destination(
        p2_item,
        QAbstractItemView.AboveItem,
        SidebarNodeType.PROMPT,
        source_id=None,
    )
    assert parent_node is not None
    assert parent_node.node_type == SidebarNodeType.GROUP
    assert index == 1  # above second item -> index 1


def test_get_drop_destination_for_group_move(session, qapp):
    list_vm = PromptListViewModel(session)
    settings_vm = SettingsViewModel(session)
    sidebar_vm = SidebarViewModel(session)

    # Create three groups
    list_vm._group_repo.create(name="G1")
    list_vm._group_repo.create(name="G2")
    list_vm._group_repo.create(name="G3")
    groups = list_vm._group_repo.list()
    g1, g2, g3 = groups[-3], groups[-2], groups[-1]

    sidebar = Sidebar(sidebar_vm, list_vm, settings_vm)
    sidebar_vm.refresh_data()
    list_vm.refresh_prompts()
    sidebar.refresh()

    # Attempt to insert g3 above g2
    g2_item = find_item_for_node(sidebar, SidebarNodeType.GROUP, g2.id)
    assert g2_item is not None

    manager = sidebar.tree.drag_handler.drag_manager
    parent_node, index = manager.get_drop_destination(
        g2_item, QAbstractItemView.AboveItem, SidebarNodeType.GROUP, source_id=g3.id
    )
    assert parent_node is not None
    assert parent_node.node_type == SidebarNodeType.ROOT_GROUPS
    # g1, g2, g3 -> inserting g3 above g2 results in index 1 (g1 at 0)
    assert index == 1


def test_invalid_prompt_drop_ignored(session, qapp, monkeypatch):
    # Ensure that invalid/malformed prompt id in drop data is handled gracefully
    list_vm = PromptListViewModel(session)
    settings_vm = SettingsViewModel(session)
    sidebar_vm = SidebarViewModel(session)

    # Create a group and a prompt to have a valid target
    g = list_vm._group_repo.create(name="DropTarget")
    list_vm._prompt_repo.create(title="A", content="..", group_id=None)

    sidebar = Sidebar(sidebar_vm, list_vm, settings_vm)
    sidebar_vm.refresh_data()
    list_vm.refresh_prompts()
    sidebar.refresh()

    group_item = find_item_for_node(sidebar, SidebarNodeType.GROUP, g.id)
    assert group_item is not None

    # Construct a DropEvent with malformed prompt id
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QDropEvent
    from PySide6.QtCore import Qt as QCoreQt
    from PySide6.QtCore import QByteArray
    from PySide6.QtCore import QMimeData

    mime = QMimeData()
    mime.setData("application/x-prompt-id", QByteArray(b"notanint"))

    # Ensure QMessageBox.warning is called instead of blocking the test
    called = {}

    def fake_warning(parent, title, text):
        called["warned"] = True

    monkeypatch.setattr(
        "promptforge.view.sidebar_refactored.QMessageBox.warning",
        lambda *args, **kwargs: fake_warning(*args, **kwargs),
    )

    event = QDropEvent(
        QPoint(10, 10), QCoreQt.CopyAction, mime, Qt.NoButton, Qt.NoModifier
    )
    sidebar.tree.dropEvent(event)
    assert called.get("warned", False) is True
