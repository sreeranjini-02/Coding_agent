import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import "./Settings.css";

const API_URL = "http://127.0.0.1:8000";

const MODELS = [
  "gemini-3.5-flash-lite",
  "gemini-3.5-flash",
  "gemini-3.6-flash",
  "gemini-3.7-flash",
  "gemini-3.8-flash",
];

const REPLY_LANGUAGES = ["English", "Tamil", "Hindi", "Telugu", "Malayalam", "Kannada"];

export default function Settings() {
  const navigate = useNavigate();

  const token =
    localStorage.getItem("token") || localStorage.getItem("access_token");

  const [form, setForm] = useState(null);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    const load = async () => {
      try {
        const response = await fetch(`${API_URL}/settings`, {
          headers: { Authorization: `Bearer ${token}` },
        });

        if (response.status === 401) {
          localStorage.removeItem("token");
          localStorage.removeItem("access_token");
          navigate("/login", { replace: true });
          return;
        }

        if (!response.ok) {
          throw new Error(`Could not load settings (${response.status}).`);
        }

        setForm(await response.json());
      } catch (err) {
        setError(err.message);
      }
    };

    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const update = (field, value) => {
    setForm((previous) => ({ ...previous, [field]: value }));
    setStatus("");
  };

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    setStatus("");

    try {
      const response = await fetch(`${API_URL}/settings`, {
        method: "PUT",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(form),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || `Save failed (${response.status}).`);
      }

      // Keep the workspace theme in sync with the saved setting
      localStorage.setItem("zenex_theme", form.theme);
      document.documentElement.setAttribute("data-theme", form.theme);

      setStatus("Settings saved.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="settings-page">
      <div className="settings-card">
        <button className="settings-back" onClick={() => navigate("/coding-agent")}>
          ← Back to workspace
        </button>

        <h1>Settings</h1>
        <p className="settings-muted">
          These preferences follow your account on any browser.
        </p>

        {!form && !error && <p className="settings-muted">Loading...</p>}

        {error && <div className="settings-error">{error}</div>}

        {form && (
          <form onSubmit={save} className="settings-form">
            <label className="settings-field">
              <span>Default model</span>
              <select
                value={form.default_model}
                onChange={(e) => update("default_model", e.target.value)}
              >
                {MODELS.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>

            <label className="settings-check">
              <input
                type="checkbox"
                checked={form.auto_fallback}
                onChange={(e) => update("auto_fallback", e.target.checked)}
              />
              <span>Auto fallback: try another model if one is busy</span>
            </label>

            <label className="settings-field">
              <span>Default reply language</span>
              <select
                value={form.default_reply_language}
                onChange={(e) => update("default_reply_language", e.target.value)}
              >
                {REPLY_LANGUAGES.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>

            <label className="settings-field">
              <span>Theme</span>
              <select
                value={form.theme}
                onChange={(e) => update("theme", e.target.value)}
              >
                <option value="light">Light</option>
                <option value="dark">Dark</option>
              </select>
            </label>

            <div className="settings-actions">
              <button type="submit" className="settings-save" disabled={saving}>
                {saving ? "Saving..." : "Save settings"}
              </button>
              {status && <span className="settings-status">{status}</span>}
            </div>
          </form>
        )}
      </div>
    </div>
  );
}