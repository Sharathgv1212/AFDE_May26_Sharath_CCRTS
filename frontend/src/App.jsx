// App.jsx — top-level router + role guards
import React from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import Navbar from "./components/Navbar.jsx";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import ComplaintsList from "./pages/ComplaintsList.jsx";
import ComplaintNew from "./pages/ComplaintNew.jsx";
import ComplaintDetails from "./pages/ComplaintDetails.jsx";
import Reports from "./pages/Reports.jsx";
import Users from "./pages/Users.jsx";
import Analytics from "./pages/Analytics.jsx";
import { useAuth, hasRole } from "./services/auth.jsx";

function RequireAuth({ children }) {
  const { user } = useAuth();
  const loc = useLocation();
  if (!user) return <Navigate to="/login" state={{ from: loc }} replace />;
  return children;
}

function RequireRole({ roles, children }) {
  const { user } = useAuth();
  if (!hasRole(user, ...roles)) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  const { user } = useAuth();
  return (
    <div className="app">
      {user && <Navbar />}
      <main className="main">
        <Routes>
          <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login />} />
          <Route path="/register" element={user ? <Navigate to="/" replace /> : <Register />} />
          <Route path="/" element={<RequireAuth><Dashboard /></RequireAuth>} />
          <Route path="/complaints" element={<RequireAuth><ComplaintsList mode="all" /></RequireAuth>} />
          <Route
            path="/complaints/new"
            element={
              <RequireAuth>
                <RequireRole roles={["customer", "admin", "supervisor"]}>
                  <ComplaintNew />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route path="/complaints/:id" element={<RequireAuth><ComplaintDetails /></RequireAuth>} />
          <Route
            path="/queue"
            element={
              <RequireAuth>
                <RequireRole roles={["agent", "supervisor", "admin"]}>
                  <ComplaintsList mode="queue" />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/escalations"
            element={
              <RequireAuth>
                <RequireRole roles={["supervisor", "admin"]}>
                  <ComplaintsList mode="escalations" />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/reports"
            element={
              <RequireAuth>
                <RequireRole roles={["supervisor", "admin"]}>
                  <Reports />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/users"
            element={
              <RequireAuth>
                <RequireRole roles={["supervisor", "admin"]}>
                  <Users />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route
            path="/analytics"
            element={
              <RequireAuth>
                <RequireRole roles={["supervisor", "admin"]}>
                  <Analytics />
                </RequireRole>
              </RequireAuth>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
