Implement only MySQL persistence.

Read AGENTS.md, docs/ARCHITECTURE.md and the core contract.
Use feature/mysql-storage.

Implement approved database models, migrations,
repositories and transactional raw record storage.

Preserve source identity and prevent duplicate insertion
using appropriate database constraints.

MySQL is authoritative. Source-specific JSONL exports
must be reproducible from database records.

Do not modify collector modules or shared contracts.

Verify migrations, duplicate handling and transactions
against a real MySQL instance when available.

Report actual tests and limitations.
