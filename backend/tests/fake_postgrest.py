"""A small in-memory emulation of Supabase's PostgREST API, used by tests and local demos.

It understands the subset of the protocol the application uses: select with columns, `eq`/`in`
filters, `order`, `limit`, insert (one row or many), update, delete, unique constraints, cascading
deletes, missing tables (PGRST205) and missing columns (42703).
"""
import uuid
from datetime import datetime, timezone
from urllib.parse import parse_qsl, unquote, urlsplit
import httpx

FULL_SCHEMA = {
    "users": ["id", "email", "name", "avatar", "google_id", "created_at", "updated_at"],
    "projects": ["id", "owner_id", "name", "description", "repository_path", "created_at", "updated_at"],
    "requirements": ["id", "project_id", "content", "title", "source", "filename", "created_at", "updated_at"],
    "agent_runs": ["id", "project_id", "owner_id", "requirement", "repository_path", "status", "current_agent",
                   "current_task_id", "retry_count", "approval_state", "review_summary", "plan_source", "error",
                   "created_at", "updated_at"],
    "tasks": ["id", "agent_run_id", "task_id", "title", "description", "dependencies", "priority",
              "acceptance_criteria", "estimated_complexity", "validation_commands", "status"],
    "agent_actions": ["id", "agent_run_id", "agent", "action_type", "result", "created_at"],
    "approvals": ["id", "agent_run_id", "approved", "decision", "notes", "created_at"],
    "artifacts": ["id", "agent_run_id", "artifact_type", "name", "content", "created_at"],
}
DEFAULTS = {"projects": {"description": ""}, "agent_runs": {"retry_count": 0, "approval_state": "pending"},
            "tasks": {"status": "pending"}}
UNIQUE = {"tasks": ("agent_run_id", "task_id"), "users": ("google_id",)}
FOREIGN_KEYS = {
    "projects": [("owner_id", "users")], "requirements": [("project_id", "projects")],
    "agent_runs": [("project_id", "projects")], "tasks": [("agent_run_id", "agent_runs")],
    "agent_actions": [("agent_run_id", "agent_runs")], "approvals": [("agent_run_id", "agent_runs")],
    "artifacts": [("agent_run_id", "agent_runs")],
}
CASCADES = {"agent_runs": [("tasks", "agent_run_id"), ("agent_actions", "agent_run_id"),
                           ("approvals", "agent_run_id"), ("artifacts", "agent_run_id")],
            "projects": [("requirements", "project_id")]}


class FakePostgrest:
    """In-memory tables plus a request handler that mimics PostgREST responses."""

    def __init__(self, schema: dict | None = None):
        self.schema = schema or {name: list(columns) for name, columns in FULL_SCHEMA.items()}
        self.tables: dict[str, list[dict]] = {name: [] for name in self.schema}

    # ----- helpers ------------------------------------------------------------------------

    def seed(self, table: str, **row) -> dict:
        """Insert a row directly (for test setup) and return it."""
        status, body = self._insert(table, row)
        assert status in (200, 201), body
        return body[0]

    @staticmethod
    def _error(status: int, code: str, message: str):
        return status, {"code": code, "message": message, "details": None, "hint": None}

    def _check_table(self, table: str):
        if table not in self.schema:
            return self._error(404, "PGRST205", f"Could not find the table 'public.{table}' in the schema cache")
        return None

    def _check_columns(self, table: str, columns):
        for column in columns:
            if column != "*" and column not in self.schema[table]:
                return self._error(400, "42703", f"column {table}.{column} does not exist")
        return None

    # ----- filtering ----------------------------------------------------------------------

    @staticmethod
    def _matches(row: dict, column: str, expression: str) -> bool:
        operator, _, value = expression.partition(".")
        actual = row.get(column)
        if operator == "eq":
            return str(actual) == value
        if operator == "in":
            return str(actual) in [item.strip('"') for item in value.strip("()").split(",") if item != ""]
        raise ValueError(f"unsupported operator {operator}")

    def _filter(self, table: str, params: list[tuple[str, str]]):
        reserved = {"select", "order", "limit"}
        filters = [(key, value) for key, value in params if key not in reserved]
        error = self._check_columns(table, [key for key, _ in filters])
        if error:
            return None, error
        rows = [row for row in self.tables[table] if all(self._matches(row, key, value) for key, value in filters)]
        return rows, None

    # ----- operations ---------------------------------------------------------------------

    def _select(self, table: str, params):
        rows, error = self._filter(table, params)
        if error:
            return error
        query = dict(params)
        columns = [item.strip() for item in query.get("select", "*").split(",")]
        error = self._check_columns(table, columns)
        if error:
            return error
        if "order" in query:
            column, _, direction = query["order"].partition(".")
            error = self._check_columns(table, [column])
            if error:
                return error
            rows = sorted(rows, key=lambda row: str(row.get(column) or ""), reverse=direction == "desc")
        if "limit" in query:
            rows = rows[: int(query["limit"])]
        if columns != ["*"]:
            rows = [{column: row.get(column) for column in columns} for row in rows]
        return 200, [dict(row) for row in rows]

    def _insert(self, table: str, payload):
        items = payload if isinstance(payload, list) else [payload]
        created = []
        for item in items:
            error = self._check_columns(table, item.keys())
            if error:
                return error
            row = {column: None for column in self.schema[table]}
            row.update(DEFAULTS.get(table, {}))
            row.update(item)
            if "id" in row and row["id"] is None:
                row["id"] = str(uuid.uuid4())
            if "created_at" in row and row["created_at"] is None:
                row["created_at"] = datetime.now(timezone.utc).isoformat()
            if "updated_at" in row and row["updated_at"] is None:
                row["updated_at"] = row.get("created_at")
            unique = UNIQUE.get(table)
            if unique and any(all(existing.get(column) == row.get(column) for column in unique) for existing in self.tables[table]):
                return self._error(409, "23505", "duplicate key value violates unique constraint")
            for foreign_key, parent in FOREIGN_KEYS.get(table, []):
                if row.get(foreign_key) and not any(existing["id"] == row[foreign_key] for existing in self.tables[parent]):
                    return self._error(409, "23503", f"{table}.{foreign_key} violates foreign key constraint")
            created.append(row)
        self.tables[table].extend(created)
        return 201, [dict(row) for row in created]

    def _update(self, table: str, params, payload):
        error = self._check_columns(table, payload.keys())
        if error:
            return error
        rows, error = self._filter(table, params)
        if error:
            return error
        for row in rows:
            row.update(payload)
        return 200, [dict(row) for row in rows]

    def _delete(self, table: str, params):
        rows, error = self._filter(table, params)
        if error:
            return error
        removed_ids = {id(row) for row in rows}
        self.tables[table] = [row for row in self.tables[table] if id(row) not in removed_ids]
        for child, foreign_key in CASCADES.get(table, []):
            parent_ids = {row["id"] for row in rows}
            self.tables[child] = [row for row in self.tables[child] if row.get(foreign_key) not in parent_ids]
        return 200, [dict(row) for row in rows]

    # ----- HTTP entry point ---------------------------------------------------------------

    def handle(self, method: str, url: str, json=None):
        parts = urlsplit(url)
        table = parts.path.rsplit("/", 1)[-1]
        missing = self._check_table(table)
        if missing:
            return missing
        params = parse_qsl(parts.query, keep_blank_values=True)
        try:
            if method == "GET":
                return self._select(table, params)
            if method == "POST":
                return self._insert(table, json)
            if method == "PATCH":
                return self._update(table, params, json)
            if method == "DELETE":
                return self._delete(table, params)
        except ValueError as error:
            return self._error(400, "PGRST100", str(error))
        return self._error(405, "PGRST000", "method not allowed")

    def install(self):
        """Replace the database module's shared HTTP client with one that answers from this fake."""
        from types import SimpleNamespace
        from unittest.mock import patch

        def make(method):
            def request(url, headers=None, json=None, timeout=None, **_ignored):
                status, body = self.handle(method, str(url), json)
                return httpx.Response(status, json=body, request=httpx.Request(method, str(url)))
            return request

        client = SimpleNamespace(get=make("GET"), post=make("POST"), patch=make("PATCH"), delete=make("DELETE"))
        patcher = patch("database._http", return_value=client)
        patcher.start()
        return patcher.stop
