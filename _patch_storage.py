from pathlib import Path

path = Path("storage.py")
text = path.read_text(encoding="utf-8")

addition = "\n".join([
    "    def close(self) -> None:",
    "        pass",
    "",
    "    def __enter__(self) -> \"EngineStorage\":",
    "        return self",
    "",
    "    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:",
    "        self.close()",
])

# Закрываем каждое временное соединение внутри методов _connect или используем try/finally
old_connect = "\n".join([
    "    def _connect(self) -> sqlite3.Connection:",
    "        conn = sqlite3.connect(self.db_path)",
    "        conn.row_factory = sqlite3.Row",
    "        return conn",
])

new_connect = "\n".join([
    "    def _connect(self) -> sqlite3.Connection:",
    "        conn = sqlite3.connect(self.db_path, timeout=5.0)",
    "        conn.row_factory = sqlite3.Row",
    "        return conn",
])

if old_connect in text:
    text = text.replace(old_connect, new_connect, 1)

if "def __exit__" not in text:
    text = text + "\n" + addition + "\n"

path.write_text(text, encoding="utf-8")
print("PATCHED_STORAGE")