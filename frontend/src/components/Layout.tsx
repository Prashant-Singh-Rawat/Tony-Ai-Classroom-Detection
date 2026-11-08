// frontend/src/components/Layout.tsx
// Professional University Classroom Layout
import React, { useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'

export const Layout: React.FC = () => {
  const location = useLocation()
  const [collapsed, setCollapsed] = useState(false)

  const getPageMeta = (pathname: string): { title: string; subtitle?: string } => {
    switch (pathname) {
      case '/':
      case '/dashboard':
        return {
          title: 'Administrator Dashboard',
          subtitle: 'Institutional Overview & Real-time Operations',
        }
      case '/faculty':
      case '/faculty/subjects':
      case '/faculty/classrooms':
      case '/faculty/upload':
      case '/faculty/attendance-history':
        return {
          title: 'Faculty Dashboard',
          subtitle: 'Welcome back, Dr. Robert Vance',
        }
      case '/invigilator':
      case '/invigilator/halls':
      case '/invigilator/start':
      case '/invigilator/verify':
      case '/invigilator/events':
      case '/invigilator/review':
      case '/invigilator/records':
        return {
          title: 'Examination Dashboard',
          subtitle: 'Examination Supervision & Integrity Monitoring',
        }
      case '/live':
      case '/monitoring':
        return {
          title: 'Live Classroom - CS-402 (CS-101)',
          subtitle: 'Real-time multi-person pose detection & automated attendance',
        }
      case '/students':
      case '/attendance':
        return {
          title: 'Student Management',
          subtitle: 'Register, manage and enroll student biometrics',
        }
      case '/lecture-notes':
        return {
          title: 'AI Lecture Notes Generator',
          subtitle: 'Upload lecture video to generate transcript, notes and study material',
        }
      case '/exam-monitoring':
        return {
          title: 'Examination Monitoring - EX-2026-041',
          subtitle: 'Live examination supervision, candidate verification & incident review',
        }
      case '/reports':
        return {
          title: 'Reports & Analytics',
          subtitle: 'Institutional reports, analytics and data exports',
        }
      case '/admin/institutional':
      case '/admin/faculty':
      case '/admin/invigilators':
      case '/admin/departments':
      case '/admin/courses':
      case '/admin/classrooms':
      case '/admin/users':
        return {
          title: 'Institutional Management',
          subtitle: 'Departmental hierarchy, faculty & invigilator directories, classrooms and camera mounts',
        }
      case '/settings':
        return {
          title: 'System Settings',
          subtitle: 'System parameters, camera feeds, privacy controls & edge telemetry',
        }
      default:
        return {
          title: 'ClassVision AI',
          subtitle: 'University Classroom Intelligence Platform',
        }
    }
  }

  const { title, subtitle } = getPageMeta(location.pathname)

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#F5F7FB] text-[#172033] font-sans antialiased">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed(!collapsed)}
      />
      <div className="flex flex-1 flex-col overflow-hidden min-w-0">
        <Topbar
          title={title}
          subtitle={subtitle}
          onToggleSidebar={() => setCollapsed(!collapsed)}
        />
        <main className="flex-1 overflow-y-auto overflow-x-hidden p-6 md:p-8">
          <div className="max-w-7xl mx-auto space-y-6">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}

export default Layout
