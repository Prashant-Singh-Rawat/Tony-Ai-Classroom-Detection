// frontend/src/components/Sidebar.tsx
// Professional University ERP Role-Based Sidebar Navigation
import React from 'react'
import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  Users,
  Video,
  UserCheck,
  Building2,
  BookMarked,
  School,
  ClipboardList,
  BookOpen,
  FileSpreadsheet,
  Settings,
  GraduationCap,
  ChevronLeft,
  ChevronRight,
  ShieldCheck,
  Clock,
  AlertTriangle,
  User,
} from 'lucide-react'
import { useAuth, type UserRole } from '../context/AuthContext'

interface SidebarProps {
  collapsed?: boolean
  onToggleCollapse?: () => void
}

interface NavItem {
  to: string
  label: string
  icon: React.ComponentType<{ className?: string }>
}

export const Sidebar: React.FC<SidebarProps> = ({
  collapsed = false,
  onToggleCollapse,
}) => {
  const { user } = useAuth()
  const role: UserRole = user?.role || 'ADMINISTRATOR'

  const getNavItemsForRole = (): NavItem[] => {
    if (role === 'FACULTY') {
      return [
        { to: '/faculty', label: 'Dashboard', icon: LayoutDashboard },
        { to: '/faculty/subjects', label: 'My Subjects', icon: BookMarked },
        { to: '/live', label: 'Live Classroom', icon: Video },
        { to: '/attendance', label: 'Attendance', icon: UserCheck },
        { to: '/lecture-notes', label: 'Lecture Notes', icon: BookOpen },
        { to: '/students', label: 'My Students', icon: Users },
        { to: '/reports', label: 'Reports', icon: FileSpreadsheet },
        { to: '/settings', label: 'My Profile', icon: User },
      ]
    } else if (role === 'INVIGILATOR') {
      return [
        { to: '/invigilator', label: 'Dashboard', icon: LayoutDashboard },
        { to: '/invigilator/halls', label: 'Assigned Exams', icon: School },
        { to: '/exam-monitoring', label: 'Live Monitoring', icon: Video },
        { to: '/invigilator/verify', label: 'Candidate Verification', icon: UserCheck },
        { to: '/invigilator/events', label: 'Detection Events', icon: AlertTriangle },
        { to: '/invigilator/review', label: 'Review Queue', icon: ClipboardList },
        { to: '/reports', label: 'Reports', icon: FileSpreadsheet },
        { to: '/settings', label: 'My Profile', icon: User },
      ]
    } else {
      // ADMINISTRATOR
      return [
        { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
        { to: '/students', label: 'Student Management', icon: Users },
        { to: '/admin/faculty', label: 'Faculty Management', icon: UserCheck },
        { to: '/admin/invigilators', label: 'Invigilator Management', icon: ShieldCheck },
        { to: '/admin/departments', label: 'Department & Courses', icon: Building2 },
        { to: '/admin/classrooms', label: 'Classroom Management', icon: School },
        { to: '/attendance', label: 'Attendance', icon: UserCheck },
        { to: '/exam-monitoring', label: 'Examination', icon: ClipboardList },
        { to: '/lecture-notes', label: 'Lecture Notes', icon: BookOpen },
        { to: '/reports', label: 'Reports & Analytics', icon: FileSpreadsheet },
        { to: '/settings', label: 'System Settings', icon: Settings },
      ]
    }
  }

  const navItems = getNavItemsForRole()

  const getPortalLabel = () => {
    switch (role) {
      case 'FACULTY':
        return 'Faculty Portal'
      case 'INVIGILATOR':
        return 'Invigilator Portal'
      default:
        return 'Administrator'
    }
  }

  const getPortalSubLabel = () => {
    switch (role) {
      case 'FACULTY':
        return 'Teaching & Lecture Tools'
      case 'INVIGILATOR':
        return 'Examination Supervision'
      default:
        return 'University Platform'
    }
  }

  return (
    <aside
      className={`relative flex flex-col border-r border-[#E2E8F0] bg-white transition-all duration-200 select-none z-20 ${
        collapsed ? 'w-16' : 'w-64'
      }`}
    >
      {/* ─── Header Branding ───────────────────────────────────────────── */}
      <div className="h-16 flex items-center justify-between px-4 border-b border-[#E2E8F0] bg-white">
        <div className="flex items-center gap-3 overflow-hidden">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#142B55] text-white shadow-xs">
            <GraduationCap className="h-5 w-5" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <h1 className="text-sm font-bold tracking-tight text-[#172033] truncate">ClassVision AI</h1>
              <p className="text-[10px] text-[#64748B] font-medium truncate">{getPortalLabel()}</p>
            </div>
          )}
        </div>
        {onToggleCollapse && !collapsed && (
          <button
            onClick={onToggleCollapse}
            className="p-1 rounded-lg text-[#94A3B8] hover:text-[#172033] hover:bg-[#F5F7FB] transition-colors"
            title="Collapse Sidebar"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* ─── Navigation Links ─────────────────────────────────────────── */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1.5">
        {navItems.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-semibold transition-all ${
                  isActive
                    ? 'bg-[#2563EB] text-white shadow-xs'
                    : 'text-[#64748B] hover:text-[#172033] hover:bg-[#F5F7FB]'
                }`
              }
              title={collapsed ? item.label : undefined}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{item.label}</span>}
            </NavLink>
          )
        })}
      </nav>

      {/* ─── Bottom Footer ────────────────────────────────────────────── */}
      <div className="p-3 border-t border-[#E2E8F0] bg-white">
        {collapsed ? (
          <button
            onClick={onToggleCollapse}
            className="w-full flex items-center justify-center p-2 rounded-lg text-[#94A3B8] hover:text-[#172033] hover:bg-[#F5F7FB] transition-colors"
            title="Expand Sidebar"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        ) : (
          <div className="px-2 py-1.5 rounded-lg bg-[#F5F7FB] border border-[#E2E8F0] flex items-center justify-between">
            <div className="min-w-0">
              <p className="text-[10px] font-bold text-[#172033] truncate">ClassVision AI v2.4.0</p>
              <p className="text-[9px] text-[#64748B] truncate">{getPortalSubLabel()}</p>
            </div>
            <span className="h-2 w-2 rounded-full bg-emerald-500 shrink-0" title="System Online" />
          </div>
        )}
      </div>
    </aside>
  )
}

export default Sidebar
