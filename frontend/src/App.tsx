import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Landing from "./landing/Landing";
import { LANDING_ONLY } from "./lib/config";
import { AuthProvider, useAuth } from "./lib/auth";
import AuthPage from "./pages/AuthPage";
import Dashboard from "./pages/Dashboard";
import DatasetDetail from "./pages/DatasetDetail";
import Datasets from "./pages/Datasets";
import History from "./pages/History";
import JobDetail from "./pages/JobDetail";

function Home() {
  const { user } = useAuth();
  return <Landing signedIn={!!user} />;
}

export default function App() {
  // The public (Vercel) build is just the landing page: no router, no auth, no API calls.
  if (LANDING_ONLY) return <BrowserRouter><Landing /></BrowserRouter>;

  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<AuthPage mode="login" />} />
          <Route path="/register" element={<AuthPage mode="register" />} />
          <Route path="/app" element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="datasets" element={<Datasets />} />
            <Route path="datasets/:id" element={<DatasetDetail />} />
            <Route path="jobs" element={<History />} />
            <Route path="jobs/:id" element={<JobDetail />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
