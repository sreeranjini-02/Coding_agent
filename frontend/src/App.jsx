import {
  Routes,
  Route,
  Navigate,
  BrowserRouter
} from "react-router-dom";

import Login from "./login";
import Register from "./Register";
import CodingAgent from "./CodingAgent";
import OAuthCallback from "./OAuthCallback";
import ForgotPassword from "./ForgotPassword";
import ResetPassword from "./ResetPassword";
import Settings from "./Settings";
import MyProfile from "./MyProfile";
import SettingsLayout from "./SettingsLayout";
import UserSettings from "./UserSettings";

// ===============================
// PROTECTED ROUTE
// ===============================
function ProtectedRoute({ children }) {
  const token =
    localStorage.getItem("access_token") ||
    localStorage.getItem("token");

  if (!token) {
    return <Navigate to="/login" replace />;
  }

  return children;
}

// ===============================
// APP
// ===============================
function App() {
  return (
    <BrowserRouter>
      <Routes>

        {/* HOME */}
        <Route
          path="/"
          element={<Navigate to="/login" replace />}
        />

        {/* LOGIN */}
        <Route
          path="/login"
          element={<Login />}
        />

        {/* REGISTER */}
        <Route
          path="/register"
          element={<Register />}
        />

        {/* FORGOT PASSWORD */}
        <Route
          path="/forgot-password"
          element={<ForgotPassword />}
        />

        {/* RESET PASSWORD */}
        <Route
          path="/reset-password"
          element={<ResetPassword />}
        />

        {/* GOOGLE / MICROSOFT OAUTH CALLBACK */}
        <Route
          path="/oauth/callback"
          element={<OAuthCallback />}
        />

        {/* CODING AGENT (workspace) */}
        <Route
          path="/coding-agent"
          element={
            <ProtectedRoute>
              <CodingAgent />
            </ProtectedRoute>
          }
        />

        {/* SETTINGS: opens My Profile by default */}
        <Route
          path="/settings"
          element={<Navigate to="/settings/profile" replace />}
        />

        {/* SETTINGS: My Profile */}
        <Route
          path="/settings/profile"
          element={
            <ProtectedRoute>
              <SettingsLayout>
                <MyProfile />
              </SettingsLayout>
            </ProtectedRoute>
          }
        />

        {/* SETTINGS: Appearance (default model, language, theme) */}
        <Route
          path="/settings/appearance"
          element={
            <ProtectedRoute>
              <SettingsLayout>
                <Settings />
              </SettingsLayout>
            </ProtectedRoute>
          }
        />

        {/* SETTINGS: User Settings (admin only) */}
        <Route
          path="/settings/users"
          element={
            <ProtectedRoute>
              <SettingsLayout>
                <UserSettings />
              </SettingsLayout>
            </ProtectedRoute>
          }
        />

        {/* OLD PROFILE ROUTE: now goes to My Profile */}
        <Route
          path="/profile"
          element={<Navigate to="/settings/profile" replace />}
        />

        {/* OLD CHAT ROUTE */}
        <Route
          path="/chat"
          element={<Navigate to="/coding-agent" replace />}
        />

        {/* INVALID ROUTES */}
        <Route
          path="*"
          element={<Navigate to="/login" replace />}
        />

      </Routes>
    </BrowserRouter>
  );
}

export default App;