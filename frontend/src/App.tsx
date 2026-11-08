// frontend/src/App.tsx
// Professional University Classroom Intelligence App Router
import React from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import { ProtectedRoute } from './components/ProtectedRoute'
import { Layout } from './components/Layout'
import { ErrorBoundary } from './components/ErrorBoundary'
import { LandingPage } from './pages/LandingPage'
import { DashboardPage } from './pages/DashboardPage'
import { MonitoringPage } from './pages/MonitoringPage'
import { StudentsPage } from './pages/StudentsPage'
import { ExamMonitoringPage } from './pages/ExamMonitoringPage'
import { ReportsPage } from './pages/ReportsPage'
import { SettingsPage } from './pages/SettingsPage'
import { LectureNotesPage } from './pages/LectureNotesPage'
import { AgentCommandCenterPage } from './pages/AgentCommandCenterPage'
import { ModelStatusPage } from './pages/ModelStatusPage'
import { FacultyPortalPage } from './pages/FacultyPortalPage'
import { InvigilatorPortalPage } from './pages/InvigilatorPortalPage'
import { InstitutionalManagementPage } from './pages/InstitutionalManagementPage'

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ErrorBoundary fallbackTitle="Application Navigation Boundary">
          <Routes>
            {/* Public Landing & Authentication */}
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LandingPage />} />

            {/* Authenticated University Workspace Views */}
            <Route element={<Layout />}>
              {/* Administrator Dashboard */}
              <Route
                path="/dashboard"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Dashboard Module Error">
                      <DashboardPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />

              {/* Dedicated Faculty Portal & Sub-routes */}
              <Route
                path="/faculty"
                element={
                  <ProtectedRoute allowedRoles={['FACULTY', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Faculty Portal Error">
                      <FacultyPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/subjects"
                element={
                  <ProtectedRoute allowedRoles={['FACULTY', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Faculty Portal Error">
                      <FacultyPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/classrooms"
                element={
                  <ProtectedRoute allowedRoles={['FACULTY', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Faculty Portal Error">
                      <FacultyPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/upload"
                element={
                  <ProtectedRoute allowedRoles={['FACULTY', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Faculty Portal Error">
                      <FacultyPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/attendance-history"
                element={
                  <ProtectedRoute allowedRoles={['FACULTY', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Faculty Portal Error">
                      <FacultyPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />

              {/* Dedicated Examination Invigilator Console & Sub-routes */}
              <Route
                path="/invigilator"
                element={
                  <ProtectedRoute allowedRoles={['INVIGILATOR', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Invigilator Console Error">
                      <InvigilatorPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/invigilator/halls"
                element={
                  <ProtectedRoute allowedRoles={['INVIGILATOR', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Invigilator Console Error">
                      <InvigilatorPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/invigilator/start"
                element={
                  <ProtectedRoute allowedRoles={['INVIGILATOR', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Invigilator Console Error">
                      <InvigilatorPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/invigilator/verify"
                element={
                  <ProtectedRoute allowedRoles={['INVIGILATOR', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Invigilator Console Error">
                      <InvigilatorPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/invigilator/events"
                element={
                  <ProtectedRoute allowedRoles={['INVIGILATOR', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Invigilator Console Error">
                      <InvigilatorPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/invigilator/review"
                element={
                  <ProtectedRoute allowedRoles={['INVIGILATOR', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Invigilator Console Error">
                      <InvigilatorPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/invigilator/records"
                element={
                  <ProtectedRoute allowedRoles={['INVIGILATOR', 'ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Invigilator Console Error">
                      <InvigilatorPortalPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />

              {/* Institutional Management (Admin Portal) */}
              <Route
                path="/admin/institutional"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Institutional Management Error">
                      <InstitutionalManagementPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/faculty"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Institutional Management Error">
                      <InstitutionalManagementPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/invigilators"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Institutional Management Error">
                      <InstitutionalManagementPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/departments"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Institutional Management Error">
                      <InstitutionalManagementPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/courses"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Institutional Management Error">
                      <InstitutionalManagementPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/classrooms"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Institutional Management Error">
                      <InstitutionalManagementPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/users"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Institutional Management Error">
                      <InstitutionalManagementPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />

              {/* Live Classroom Feed & Telemetry */}
              <Route
                path="/live"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR', 'FACULTY']}>
                    <ErrorBoundary fallbackTitle="Live Classroom Module Error">
                      <MonitoringPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/monitoring"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR', 'FACULTY']}>
                    <ErrorBoundary fallbackTitle="Live Classroom Module Error">
                      <MonitoringPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />

              {/* Student Database & Biometric Rosters */}
              <Route
                path="/students"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR', 'FACULTY']}>
                    <ErrorBoundary fallbackTitle="Students & Attendance Module Error">
                      <StudentsPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/attendance"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR', 'FACULTY']}>
                    <ErrorBoundary fallbackTitle="Students & Attendance Module Error">
                      <StudentsPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />

              {/* Examination Hall Monitoring */}
              <Route
                path="/exam-monitoring"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR', 'INVIGILATOR']}>
                    <ErrorBoundary fallbackTitle="Exam Monitoring Module Error">
                      <ExamMonitoringPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />

              {/* Academic & Attendance Reports */}
              <Route
                path="/reports"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR', 'FACULTY', 'INVIGILATOR']}>
                    <ErrorBoundary fallbackTitle="Reports Module Error">
                      <ReportsPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />

              {/* System Settings & Device Config */}
              <Route
                path="/settings"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Settings Module Error">
                      <SettingsPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />

              {/* Multimodal Lecture Notes */}
              <Route
                path="/lecture-notes"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR', 'FACULTY']}>
                    <ErrorBoundary fallbackTitle="Lecture Notes Module Error">
                      <LectureNotesPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />

              {/* Developer & Model Diagnostics */}
              <Route
                path="/dev/agents"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Agent Command Center Error">
                      <AgentCommandCenterPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
              <Route
                path="/dev/model-status"
                element={
                  <ProtectedRoute allowedRoles={['ADMINISTRATOR']}>
                    <ErrorBoundary fallbackTitle="Model Status Error">
                      <ModelStatusPage />
                    </ErrorBoundary>
                  </ProtectedRoute>
                }
              />
            </Route>

            {/* Fallback */}
            <Route path="*" element={<Navigate to="/login" replace />} />
          </Routes>
        </ErrorBoundary>
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
