import pytest
import json
from pathlib import Path
from datetime import datetime
from promptforge.models import Prompt, Tag, Group
from promptforge.services.search_service import SearchService
from promptforge.services.import_export_service import ImportExportService
from promptforge.schemas.export_import import ExportData, PromptSchema
from promptforge.repository.prompt_repo import PromptRepository
from promptforge.repository.tag_repo import TagRepository
from promptforge.repository.group_repo import GroupRepository

# --- Search Service Tests ---

def test_search_by_text(session):
    repo = PromptRepository(session)
    repo.create(title="Alpha", content="First prompt")
    repo.create(title="Beta", content="Second prompt")
    repo.create(title="Gamma", content="Alpha is unrelated here") 

    service = SearchService(session)
    
    # Search "Alpha" (should match title of 1 and content of 3)
    results = service.search_prompts("Alpha")
    assert len(results) == 2
    titles = {p.title for p in results}
    assert "Alpha" in titles
    assert "Gamma" in titles

def test_search_by_tag(session):
    repo = PromptRepository(session)
    t_repo = TagRepository(session)
    
    t1 = t_repo.create(name="coding")
    t2 = t_repo.create(name="writing")
    
    p1 = repo.create(title="P1", content="c")
    p1.tags.append(t1)
    
    p2 = repo.create(title="P2", content="c")
    p2.tags.append(t2)
    
    session.commit()
    
    service = SearchService(session)
    results = service.search_prompts("", tags=["coding"])
    assert len(results) == 1
    assert results[0].title == "P1"

# --- Import/Export Tests ---

def test_export_import_cycle(session, tmp_path):
    # 1. Setup Data
    group_repo = GroupRepository(session)
    prompt_repo = PromptRepository(session)
    tag_repo = TagRepository(session)
    
    g1 = group_repo.create(name="MyGroup")
    t1 = tag_repo.create(name="awesome")
    p1 = prompt_repo.create(title="Original", content="Content", group_id=g1.id)
    p1.tags.append(t1)
    session.commit()
    
    export_file = tmp_path / "export.json"
    
    # 2. Export
    service = ImportExportService(session)
    service.export_to_json(export_file)
    
    assert export_file.exists()
    
    # 3. Clear DB (simulating transfer to new DB)
    session.query(Prompt).delete()
    session.query(Group).delete()
    session.query(Tag).delete()
    session.commit()
    
    assert len(prompt_repo.list()) == 0
    
    # 4. Import
    service.import_from_json(export_file)
    
    # 5. Verify
    prompts = prompt_repo.list()
    assert len(prompts) == 1
    imported_p = prompts[0]
    assert imported_p.title == "Original"
    assert imported_p.content == "Content"
    assert imported_p.group.name == "MyGroup"
    assert len(imported_p.tags) == 1
    assert imported_p.tags[0].name == "awesome"

def test_backup_service(tmp_path):
    from promptforge.services.backup_service import BackupService
    
    # Create dummy db file
    db_file = tmp_path / "test.db"
    db_file.write_text("dummy sqlite data")
    
    backup_dir = tmp_path / "backups"
    
    service = BackupService(db_file, backup_dir)
    backup_path = service.create_backup()
    
    assert backup_path is not None
    assert backup_path.exists()
    assert backup_dir.exists()
    assert backup_path.read_text() == "dummy sqlite data"
