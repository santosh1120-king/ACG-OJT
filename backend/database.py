# Import threading so the shared HTTP client is created once even when requests arrive together.
import threading
# Import httpx for making HTTP requests to the Supabase PostgREST REST API.
import httpx
# Import quote so user-controlled filter values can never inject extra query parameters.
from urllib.parse import quote
# Import application settings containing the Supabase URL and secret API key.
from config import settings

"""Small HTTP adapter that lets the rest of the application read and write Supabase tables."""

# Seconds to wait for Supabase before giving up, so a slow database cannot hang a request forever.
REQUEST_TIMEOUT_SECONDS = 15


_client: httpx.Client | None = None
_client_lock = threading.Lock()


def _http() -> httpx.Client:
    """Return one shared HTTP client.

    `httpx.get()` builds a new client (and a new SSL context) on every call, which cost roughly 250 ms per
    query on Windows and a TLS handshake per query against Supabase. A shared client keeps connections open
    and reuses them, which makes each database call dramatically cheaper.
    """
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                _client = httpx.Client(
                    timeout=REQUEST_TIMEOUT_SECONDS,
                    limits=httpx.Limits(max_connections=50, max_keepalive_connections=20, keepalive_expiry=30),
                )
    return _client


def _encode(value) -> str:
    """Percent-encode a filter value so characters such as '&' or ',' cannot change the query."""
    return quote(str(value), safe="")


class SupabaseClient:
    """Root database client that stores credentials and starts table queries."""

    def __init__(self):
        # The base URL of the Supabase project instance (e.g., https://xyz.supabase.co).
        self.url = settings.supabase_url
        # The secret service key used to authenticate with Supabase.
        self.key = settings.supabase_key
        # Standard HTTP headers sent with every database request.
        self.headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
        }

    # Start building a database request for one named table, such as `users` or `projects`.
    def table(self, table_name: str):
        """Create a new query builder instance targeted at a specific database table."""
        return SupabaseTable(self.url, self.key, self.headers, table_name)


class SupabaseTable:
    """Build one database query step-by-step (select, filter, insert, update, delete) before sending it."""

    def __init__(self, url: str, key: str, headers: dict, table_name: str):
        # Store configuration needed to make requests.
        self.url = url
        self.key = key
        self.headers = headers
        self.table_name = table_name
        # Keep a list of URL filter query parameters (e.g., 'email=eq.user%40test.com').
        self._filters: list[str] = []
        # Specify which columns to return from a select query; defaults to '*' (all columns).
        self._select = "*"
        # Optional ordering and row limit applied to select queries.
        self._order: str | None = None
        self._limit: int | None = None
        # Marks a pending delete request.
        self._delete = False

    def select(self, columns: str = "*"):
        """Specify which columns to retrieve from the table."""
        self._select = columns
        return self

    def eq(self, column: str, value):
        """Add an equality filter condition (WHERE column = value) to the query."""
        self._filters.append(f"{column}=eq.{_encode(value)}")
        return self

    def in_(self, column: str, values):
        """Add a membership filter (WHERE column IN (...)) to the query."""
        encoded = ",".join(_encode(value) for value in values)
        self._filters.append(f"{column}=in.({encoded})")
        return self

    def order(self, column: str, desc: bool = False):
        """Sort select results by one column, newest first when `desc` is true."""
        self._order = f"{column}.{'desc' if desc else 'asc'}"
        return self

    def limit(self, count: int):
        """Return at most `count` rows from a select query."""
        self._limit = int(count)
        return self

    def insert(self, data: dict | list):
        """Set payload data (one row or a list of rows) to be inserted into the table."""
        self._insert_data = data
        return self

    def update(self, data: dict):
        """Set payload data to update matching rows in the table."""
        self._update_data = data
        return self

    def delete(self):
        """Delete rows matching the current filters."""
        self._delete = True
        return self

    # Decide whether the built request reads, creates, changes, or removes information.
    def execute(self):
        """Dispatch the pending database operation (insert, update, delete, or select) to Supabase."""
        if hasattr(self, "_insert_data"):
            return self._do_insert()
        if hasattr(self, "_update_data"):
            return self._do_update()
        if self._delete:
            return self._do_delete()
        return self._do_select()

    # Ask Supabase for matching rows and return its JSON response.
    def _do_select(self):
        """Perform an HTTP GET request to retrieve rows matching current filters."""
        url = f"{self.url}/rest/v1/{self.table_name}?select={self._select}"
        if self._filters:
            url += "&" + "&".join(self._filters)
        if self._order:
            url += f"&order={self._order}"
        if self._limit is not None:
            url += f"&limit={self._limit}"

        response = _http().get(url, headers=self.headers, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return SupabaseResponse(response.json())

    # Send new information to Supabase and ask it to return the created row.
    def _do_insert(self):
        """Perform an HTTP POST request to insert new rows, requesting the created rows back."""
        url = f"{self.url}/rest/v1/{self.table_name}"
        # 'Prefer: return=representation' tells Supabase to return the newly created record in JSON.
        headers = {**self.headers, "Prefer": "return=representation"}

        response = _http().post(url, headers=headers, json=self._insert_data, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return SupabaseResponse(response.json())

    # Change matching rows in Supabase and return their new values.
    def _do_update(self):
        """Perform an HTTP PATCH request to update rows matching current filters."""
        url = f"{self.url}/rest/v1/{self.table_name}"
        if self._filters:
            url += "?" + "&".join(self._filters)
        headers = {**self.headers, "Prefer": "return=representation"}
        response = _http().patch(url, headers=headers, json=self._update_data, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return SupabaseResponse(response.json())

    def _do_delete(self):
        """Perform an HTTP DELETE request; refuses to run without a filter so a table is never wiped."""
        if not self._filters:
            raise ValueError("Refusing to delete from a table without a filter.")
        url = f"{self.url}/rest/v1/{self.table_name}?" + "&".join(self._filters)
        headers = {**self.headers, "Prefer": "return=representation"}
        response = _http().delete(url, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return SupabaseResponse(response.json())


class SupabaseResponse:
    """Wrapper around raw response data returned by Supabase."""

    def __init__(self, data):
        # The list or dictionary containing database rows.
        self.data = data


def describe_db_error(error: Exception) -> str:
    """Turn a raw Supabase/httpx failure into a short message that tells the operator what to fix."""
    if isinstance(error, httpx.HTTPStatusError):
        try:
            body = error.response.json()
        except ValueError:
            body = {}
        code = body.get("code") if isinstance(body, dict) else None
        message = (body.get("message") if isinstance(body, dict) else None) or ""
        if code == "PGRST205" or "schema cache" in message:
            return "A required database table is missing. Run database/schema.sql in the Supabase SQL editor (it is safe to run again)."
        if code in {"42703", "PGRST204"} or "column" in message:
            return "The database schema is out of date. Re-run database/schema.sql in the Supabase SQL editor (it is safe to run again)."
        if error.response.status_code in {401, 403}:
            return "Supabase rejected the configured key. Check SUPABASE_KEY (use the service_role key on the server)."
        return f"Database request failed with status {error.response.status_code}."
    if isinstance(error, httpx.HTTPError):
        return "The database is unreachable. Check SUPABASE_URL and your network connection."
    return "The database request failed."


# Create a shared singleton client for the application.
supabase_client = SupabaseClient()


def get_supabase() -> SupabaseClient:
    """Return the shared Supabase client instance for database operations."""
    return supabase_client
