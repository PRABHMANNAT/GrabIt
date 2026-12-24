import os
import tempfile

# Test state must never touch a user's history or sessions.
profile = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["FETCH_HOME"] = profile.name
