"""
Utility to sanitize DB groups: remove self-parent and simple cycles.

Usage (run while app closed):
E:/Python_work/PromptForge/.venv/Scripts/python.exe scripts/sanitize_groups.py

This will scan groups and set parent_id to NULL for any group whose parent is itself
or where a cycle is detected.
"""

from promptforge.db.session import Database
from promptforge.repository.group_repo import GroupRepository

# Initialize DB if needed
Database.initialize()

session = Database.get_session()
repo = GroupRepository(session)

groups = repo.list()
if not groups:
    print("No groups found.")
    exit(0)

group_map = {g.id: g for g in groups}

fixed = 0

for g in groups:
    pid = g.parent_id
    if pid is None:
        continue
    if pid == g.id:
        repo.update(g, parent_id=None)
        fixed += 1
        print(f"Cleared self-parent for group {g.id} ({g.name})")
        continue

    seen = set()
    while pid is not None and pid in group_map and pid not in seen:
        if pid == g.id:
            repo.update(g, parent_id=None)
            fixed += 1
            print(f"Cleared cycle parent for group {g.id} ({g.name})")
            break
        seen.add(pid)
        pid = group_map[pid].parent_id

print(f"Sanitize complete. Fixed {fixed} groups.")

session.close()
