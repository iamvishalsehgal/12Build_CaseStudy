from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class DocumentMetadata:
    document_id: Optional[str] = None
    tenant_id: Optional[str] = None
    file_name: Optional[str] = None
    mime_type: Optional[str] = None
