import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import "./UserSettings.css";

const API_URL = "http://127.0.0.1:8000";

export default function UserSettings() {
  const navigate = useNavigate();

  const token =
    localStorage.getItem("token") || localStorage.getItem("access_token");

  const [users, setUsers] = useState([]);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [savingId, setSavingId] = useState(null);

  const loadUsers = async () => {
    try {
      const response = await fetch(`${API_URL}/admin/users`, {
        headers: { Authorization: `Bearer ${token}` },
      });

      if (response.status === 401) {
        navigate("/login", { replace: true });
        return;
      }

      if (response.status === 403) {
        throw new Error("You need an admin account to view this page.");
      }

      if (!response.ok) {
        throw new Error(`Could not load users (${response.status}).`);
      }

      const data = await response.json();
      setUsers(data.users);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }
    loadUsers();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const changeRole = async (userId, role) => {
    setSavingId(userId);
    setError("");
    setStatus("");

    try {
      const response = await fetch(`${API_URL}/admin/users/${userId}/role`, {
        method: "PUT",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ role }),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || `Update failed (${response.status}).`);
      }

      setUsers((previous) =>
        previous.map((user) => (user.id === userId ? { ...user, role } : user))
      );
      setStatus("Role updated.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingId(null);
    }
  };

  const initials = (name) => (name || "?").charAt(0).toUpperCase();

  return (
    <div className="us-page">
      <h1 className="us-title">User Settings</h1>
      <p className="us-subtitle">Manage users and roles</p>

      {error && <div className="us-error">{error}</div>}
      {status && <div className="us-status">{status}</div>}

      <div className="us-card">
        <div className="us-head">
          <span>User</span>
          <span>Role</span>
          <span>Joined</span>
        </div>

        {users.map((user) => (
          <div key={user.id} className="us-row">
            <div className="us-user">
              <div className="us-avatar">{initials(user.username)}</div>
              <div>
                <strong>{user.username}</strong>
                <div className="us-muted">{user.email}</div>
              </div>
            </div>

            <div>
              <select
                className="us-select"
                value={user.role}
                disabled={savingId === user.id}
                onChange={(e) => changeRole(user.id, e.target.value)}
              >
                <option value="admin">Admin</option>
                <option value="user">User</option>
              </select>
            </div>

            <div className="us-muted">
              {user.created_at
                ? new Date(user.created_at).toLocaleDateString()
                : "—"}
            </div>
          </div>
        ))}

        {users.length === 0 && !error && (
          <div className="us-muted us-empty">No users found.</div>
        )}
      </div>
    </div>
  );
}