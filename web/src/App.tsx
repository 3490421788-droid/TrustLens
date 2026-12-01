import { Navigate, Route, Routes } from "react-router-dom";

import { AppShell } from "./components/AppShell";
import { AnalysisPage } from "./pages/AnalysisPage";
import { CasePage } from "./pages/CasePage";
import { MethodPage } from "./pages/MethodPage";
import { ReportPage } from "./pages/ReportPage";
import { ReplayPage } from "./pages/ReplayPage";
import { HomePage } from "./pages/HomePage";
import { ReportArchivePage } from "./pages/ReportArchivePage";
import { EntryPage, SplashScreen } from "./pages/SplashScreen";
import { SubmissionPage } from "./pages/SubmissionPage";
import { PageTransitions } from "./components/PageTransitions";

export function App() {
  return (
    <PageTransitions>{(location) => <Routes location={location}>
      <Route index element={<EntryPage />} />
      <Route path="splash" element={<SplashScreen />} />
      <Route element={<AppShell />}>
        <Route path="home" element={<HomePage />} />
        <Route path="analyze" element={<SubmissionPage />} />
        <Route path="examples" element={<CasePage />} />
        <Route path="reports" element={<ReportArchivePage />} />
        <Route path="analysis/:runId" element={<AnalysisPage />} />
        <Route path="reports/:runId" element={<ReportPage />} />
        <Route path="replays" element={<ReplayPage />} />
        <Route path="replays/:runId" element={<ReportPage replay />} />
        <Route path="method" element={<MethodPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>}</PageTransitions>
  );
}
