import { NavLink, useNavigate } from "react-router-dom";
import "./SettingsLayout.css";

const SECTIONS = [
  {
    title: "PERSONAL",
    items: [
      { label: "My Profile", to: "/settings/profile" },
      { label: "Appearance", to: "/settings/appearance" },
    ],
  },
  {
    title: "ADMINISTRATION",
    items: [
      { label: "User Settings", to: "/settings/users" },
    ],
  },
];

export default function SettingsLayout({ children }) {
  const navigate = useNavigate();

  return (
    <div className="sl-app">
      <aside className="sl-sidebar">
        <div className="sl-brand">
          <div className="sl-logo">✦</div>
          <span>ZENEX AI</span>
        </div>

        <button className="sl-back" onClick={() => navigate("/coding-agent")}>
          ← Back to AI Chat
        </button>

        <div className="sl-group-title">⚙ Settings</div>

        {SECTIONS.map((section) => (
          <div key={section.title} className="sl-section">
            <div className="sl-section-title">{section.title}</div>

            {section.items.map((item) => (
              <NavLink
                key={item.label}
                to={item.to}
                className={({ isActive }) =>
                  `sl-item ${isActive ? "active" : ""}`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </div>
        ))}
      </aside>

      <main className="sl-main">
        <header className="sl-topbar">
          <span className="sl-topbar-title">ZENEX AI</span>
        </header>

        <div className="sl-content">{children}</div>
      </main>
    </div>
  );
}