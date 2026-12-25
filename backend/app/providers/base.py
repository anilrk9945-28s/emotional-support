"""Abstract interfaces and honest result dataclasses for external providers."""
from dataclasses import dataclass, field
from typing import Optional, Dict, Any


@dataclass
class ProviderResult:
    ok: bool
    status: str  # ready | sent | initiated | unconfigured | failed | storyboard_ready
    provider: str
    message: str = ""
    external_id: Optional[str] = None
    data: Dict[str, Any] = field(default_factory=dict)
    raw_bytes: Optional[bytes] = None
    mime_type: Optional[str] = None
