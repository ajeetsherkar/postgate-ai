import { useState } from "react";
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
} from "react-router-dom";
import AppLayout from "./components/AppLayout";
import CreatePage from "./pages/CreatePage";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";
import PostDetailsPage from "./pages/PostDetailsPage";
import ReviewPage from "./pages/ReviewPage";
import type { DemoUser } from "./types/api";

export default function App() {
  const [user, setUser] = useState<DemoUser | null>(null);

  return (
    <BrowserRouter>
      <Routes>
        <Route
          path="/login"
          element={<LoginPage user={user} onLogin={setUser} />}
        />
        <Route element={<AppLayout />}>
          <Route
            index
            element={<Navigate to={user ? "/create" : "/login"} replace />}
          />
          <Route
            path="/create"
            element={user ? <CreatePage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/review"
            element={user ? <ReviewPage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/posts/:postId"
            element={user ? <PostDetailsPage /> : <Navigate to="/login" replace />}
          />
          <Route
            path="/dashboard"
            element={user ? <DashboardPage /> : <Navigate to="/login" replace />}
          />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
