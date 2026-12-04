import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import "./MyProfile.css";

const API_URL = "http://127.0.0.1:8000";

const GENDERS = ["Select", "Male", "Female", "Other", "Prefer not to say"];
const LANGUAGES = ["English", "Tamil", "Hindi", "Telugu", "Malayalam", "Kannada"];
const TIMEZONES = [
  "Asia/Kolkata",
  "Asia/Dubai",
  "Asia/Singapore",
  "Europe/London",
  "America/New_York",
  "UTC",
];

const EMPTY = {
  first_name: "",
  last_name: "",
  display_name: "",
  phone: "",
  gender: "",
  date_of_birth: "",
  street: "",
  country: "",
  state: "",
  city: "",
  language: "English",
  timezone: "Asia/Kolkata",
  bio: "",
};

export default function MyProfile() {
  const navigate = useNavigate();

  const token =
    localStorage.getItem("token") || localStorage.getItem("access_token");

  const [account, setAccount] = useState(null);
  const [form, setForm] = useState(EMPTY);
  const [completeness, setCompleteness] = useState(0);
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
        const response = await fetch(`${API_URL}/profile/details`, {
          headers: { Authorization: `Bearer ${token}` },
        });

        if (response.status === 401) {
          localStorage.removeItem("token");
          localStorage.removeItem("access_token");
          navigate("/login", { replace: true });
          return;
        }

        if (!response.ok) {
          throw new Error(`Could not load profile (${response.status}).`);
        }

        const data = await response.json();

        setAccount({
          id: data.id,
          username: data.username,
          email: data.email,
          sign_in_method: data.sign_in_method,
          joined_at: data.joined_at,
        });
        setCompleteness(data.completeness);

        const {
          id,
          username,
          email,
          sign_in_method,
          joined_at,
          completeness: _completeness,
          ...details
        } = data;

        setForm({ ...EMPTY, ...details });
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
      const body = { ...form };
      if (body.gender === "Select") body.gender = "";

      const response = await fetch(`${API_URL}/profile/details`, {
        method: "PUT",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || `Save failed (${response.status}).`);
      }

      const result = await response.json();
      setCompleteness(result.completeness);
      setStatus("Changes saved.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const initial =
    (form.first_name || account?.username || "?").charAt(0).toUpperCase();

  const fullName =
    [form.first_name, form.last_name].filter(Boolean).join(" ") ||
    account?.username ||
    "";

  return (
    <div className="mp-page">
      <h1 className="mp-title">Settings</h1>
      <p className="mp-subtitle">Personalise your ZENEX AI experience</p>

      {error && <div className="mp-error">{error}</div>}

      {!account && !error && <p className="mp-muted">Loading...</p>}

      {account && (
        <div className="mp-card">
          <h2 className="mp-card-title">My Profile</h2>
          <p className="mp-muted">
            Keep your details current so your account shows the right information.
          </p>

          <div className="mp-hero">
            <div className="mp-hero-banner" />

            <div className="mp-hero-body">
              <div className="mp-avatar">{initial}</div>

              <div className="mp-hero-info">
                <div className="mp-name-row">
                  <strong className="mp-name">{fullName}</strong>
                  <span className="mp-badge">{account.sign_in_method}</span>
                </div>
                <div className="mp-muted">{account.email}</div>

                <div className="mp-progress-row">
                  <span>Profile completeness</span>
                  <span>{completeness}%</span>
                </div>
                <div className="mp-progress">
                  <div className="mp-progress-fill" style={{ width: `${completeness}%` }} />
                </div>
                <div className="mp-muted mp-small">
                  Complete your profile so your teammates know who they are working with.
                </div>
              </div>
            </div>
          </div>

          <form onSubmit={save}>
            <div className="mp-grid">
              <section className="mp-panel">
                <h3 className="mp-panel-title">Personal Information</h3>

                <div className="mp-row2">
                  <label className="mp-field">
                    <span>First Name</span>
                    <input value={form.first_name} onChange={(e) => update("first_name", e.target.value)} />
                  </label>
                  <label className="mp-field">
                    <span>Last Name</span>
                    <input value={form.last_name} onChange={(e) => update("last_name", e.target.value)} />
                  </label>
                </div>

                <div className="mp-row2">
                  <label className="mp-field">
                    <span>Display Name</span>
                    <input value={form.display_name} onChange={(e) => update("display_name", e.target.value)} />
                  </label>
                  <label className="mp-field">
                    <span>Sign-in method</span>
                    <input value={account.sign_in_method} disabled />
                  </label>
                </div>

                <div className="mp-row2">
                  <label className="mp-field">
                    <span>Gender</span>
                    <select
                      value={form.gender || "Select"}
                      onChange={(e) => update("gender", e.target.value)}
                    >
                      {GENDERS.map((item) => (
                        <option key={item} value={item}>{item}</option>
                      ))}
                    </select>
                  </label>
                  <label className="mp-field">
                    <span>Date of Birth</span>
                    <input
                      type="date"
                      value={form.date_of_birth}
                      onChange={(e) => update("date_of_birth", e.target.value)}
                    />
                  </label>
                </div>
              </section>

              <section className="mp-panel">
                <h3 className="mp-panel-title">Contact</h3>

                <label className="mp-field">
                  <span>Email</span>
                  <input value={account.email} disabled />
                  <small className="mp-muted">Your login email cannot be changed here.</small>
                </label>

                <label className="mp-field">
                  <span>Phone</span>
                  <input
                    placeholder="e.g. 9807567371"
                    value={form.phone}
                    onChange={(e) => update("phone", e.target.value)}
                  />
                </label>
              </section>

              <section className="mp-panel">
                <h3 className="mp-panel-title">Location</h3>

                <label className="mp-field">
                  <span>Street Address</span>
                  <input
                    placeholder="Street, area"
                    value={form.street}
                    onChange={(e) => update("street", e.target.value)}
                  />
                </label>

                <div className="mp-row3">
                  <label className="mp-field">
                    <span>Country</span>
                    <input value={form.country} onChange={(e) => update("country", e.target.value)} />
                  </label>
                  <label className="mp-field">
                    <span>State</span>
                    <input value={form.state} onChange={(e) => update("state", e.target.value)} />
                  </label>
                  <label className="mp-field">
                    <span>City</span>
                    <input value={form.city} onChange={(e) => update("city", e.target.value)} />
                  </label>
                </div>
              </section>

              <section className="mp-panel">
                <h3 className="mp-panel-title">Preferences</h3>

                <div className="mp-row2">
                  <label className="mp-field">
                    <span>Reply language</span>
                    <select value={form.language} onChange={(e) => update("language", e.target.value)}>
                      {LANGUAGES.map((item) => (
                        <option key={item} value={item}>{item}</option>
                      ))}
                    </select>
                  </label>
                  <label className="mp-field">
                    <span>Timezone</span>
                    <select value={form.timezone} onChange={(e) => update("timezone", e.target.value)}>
                      {TIMEZONES.map((item) => (
                        <option key={item} value={item}>{item}</option>
                      ))}
                    </select>
                  </label>
                </div>

                <label className="mp-field">
                  <span>Bio</span>
                  <textarea
                    rows={4}
                    maxLength={500}
                    placeholder="Write a short bio..."
                    value={form.bio}
                    onChange={(e) => update("bio", e.target.value)}
                  />
                  <small className="mp-muted mp-right">{form.bio.length}/500</small>
                </label>
              </section>
            </div>

            <div className="mp-actions">
              {status && <span className="mp-status">{status}</span>}
              <button type="submit" className="mp-save" disabled={saving}>
                {saving ? "Saving..." : "Save Changes"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}