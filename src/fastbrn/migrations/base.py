from abc import ABC, abstractmethod
from sqlite3 import Cursor


class Migration(ABC):
    version: str
    name: str

    @abstractmethod
    def upgrade(self, cursor: Cursor) -> None:
        """Apply the migration."""
        pass

    def downgrade(self, cursor: Cursor) -> None:
        """Reverse the migration. Optional - raise if not supported."""
        raise NotImplementedError(f"Downgrade not implemented for migration {self.version}")
