# Import httpx for making HTTP requests to the Supabase PostgREST REST API.
import httpx
# Import application settings containing the Supabase URL and secret API key.
from config import settings

"""Small HTTP adapter that lets the rest of the application read and write Supabase tables."""


class SupabaseClient:
    """Root database client that stores credentials and starts table queries."""

    def __init__(self):
        # The base URL of the Supabase project instance (e.g., https://xyz.supabase.co).
        self.url = settings.supabase_url
        # The secret service key or anon key used to authenticate with Supabase.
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
    """Build one database query step-by-step (select, filter, insert, update) before sending it."""

    def __init__(self, url: str, key: str, headers: dict, table_name: str):
        # Store configuration needed to make requests.
        self.url = url
        self.key = key
        self.headers = headers
        self.table_name = table_name
        # Keep a list of URL filter query parameters (e.g., 'email=eq.user@test.com').
        self._filters: list[str] = []
        # Specify which columns to return from a select query; defaults to '*' (all columns).
        self._select = "*"

    def select(self, columns: str = "*"):
        """Specify which columns to retrieve from the table."""
        self._select = columns
        return self

    def eq(self, column: str, value: str):
        """Add an equality filter condition (WHERE column = value) to the query."""
        self._filters.append(f"{column}=eq.{value}")
        return self

    def insert(self, data: dict):
        """Set payload data to be inserted as a new row in the table."""
        self._insert_data = data
        return self

    def update(self, data: dict):
        """Set payload data to update matching rows in the table."""
        self._update_data = data
        return self

    # Decide whether the built request reads, creates, or changes information.
    def execute(self):
        """Dispatch the pending database operation (insert, update, or select) to Supabase."""
        if hasattr(self, "_insert_data"):
            return self._do_insert()
        if hasattr(self, "_update_data"):
            return self._do_update()
        return self._do_select()

    # Ask Supabase for matching rows and return its JSON response.
    def _do_select(self):
        """Perform an HTTP GET request to retrieve rows matching current filters."""
        url = f"{self.url}/rest/v1/{self.table_name}?select={self._select}"
        if self._filters:
            url += "&" + "&".join(self._filters)

        response = httpx.get(url, headers=self.headers)
        response.raise_for_status()
        return SupabaseResponse(response.json())

    # Send new information to Supabase and ask it to return the created row.
    def _do_insert(self):
        """Perform an HTTP POST request to insert a new row, requesting the created row back."""
        url = f"{self.url}/rest/v1/{self.table_name}"
        # 'Prefer: return=representation' tells Supabase to return the newly created record in JSON.
        headers = {**self.headers, "Prefer": "return=representation"}

        response = httpx.post(url, headers=headers, json=self._insert_data)
        response.raise_for_status()
        return SupabaseResponse(response.json())

    # Change matching rows in Supabase and return their new values.
    def _do_update(self):
        """Perform an HTTP PATCH request to update rows matching current filters."""
        url = f"{self.url}/rest/v1/{self.table_name}"
        if self._filters:
            url += "?" + "&".join(self._filters)
        headers = {**self.headers, "Prefer": "return=representation"}
        response = httpx.patch(url, headers=headers, json=self._update_data)
        response.raise_for_status()
        return SupabaseResponse(response.json())


class SupabaseResponse:
    """Wrapper around raw response data returned by Supabase."""

    def __init__(self, data):
        # The list or dictionary containing database rows.
        self.data = data


# Create a shared singleton client for the application.
supabase_client = SupabaseClient()


def get_supabase() -> SupabaseClient:
    """Return the shared Supabase client instance for database operations."""
    return supabase_client
