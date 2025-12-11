from dataclasses import dataclass
from enum import Enum
from typing import Optional, Union


class SidebarNodeType(str, Enum):
    ROOT_FAVORITES = "root_favorites"
    ROOT_GROUPS = "root_groups"
    ROOT_TAGS = "root_tags"
    GROUP = "group"
    UNGROUPED = "ungrouped"
    TAG = "tag"
    PROMPT = "prompt"


@dataclass
class SidebarNode:
    node_type: SidebarNodeType
    identifier: Optional[Union[int, str]] = None

    def is_group_container(self) -> bool:
        return self.node_type in {
            SidebarNodeType.GROUP,
            SidebarNodeType.ROOT_GROUPS,
            SidebarNodeType.UNGROUPED,
        }


def _encode_node(node: SidebarNode) -> str:
    if node.identifier is None:
        return node.node_type.value
    return f"{node.node_type.value}:{node.identifier}"


def _decode_node(raw) -> SidebarNode:
    if not isinstance(raw, str):
        return SidebarNode(SidebarNodeType.ROOT_GROUPS)

    if ":" in raw:
        node_type_key, identifier = raw.split(":", 1)
    else:
        node_type_key, identifier = raw, None

    try:
        node_type = SidebarNodeType(node_type_key)
    except ValueError:
        node_type = SidebarNodeType.ROOT_GROUPS

    if identifier is not None:
        if node_type in {SidebarNodeType.GROUP, SidebarNodeType.PROMPT}:
            try:
                identifier = int(identifier)
            except ValueError:
                identifier = None

    return SidebarNode(node_type, identifier)


# Public alias for backward compatibility with tests
decode_node = _decode_node
