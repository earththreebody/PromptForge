from typing import List, Optional
from sqlalchemy.orm import Session
from promptforge.models import Template
from promptforge.repository.base_repo import BaseRepository

class TemplateRepository(BaseRepository[Template]):
    def __init__(self, session: Session):
        super().__init__(Template, session)

    def get_by_name(self, name: str) -> Optional[Template]:
        return self.session.query(Template).filter(Template.name == name).first()
    
    def get_built_in(self) -> List[Template]:
        return self.session.query(Template).filter(Template.is_built_in == True).all()
    
    def get_custom(self) -> List[Template]:
        return self.session.query(Template).filter(Template.is_built_in == False).all()