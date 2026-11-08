// frontend/src/components/Topbar.tsx
// Professional University Topbar with Authentication & Notifications
import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Menu, LogOut, KeyRound, ChevronDown, Bell, User } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { NotificationsDropdown } from './NotificationsDropdown'
import { ChangePasswordModal } from './ChangePasswordModal'

interface TopbarProps {
  title: string
  subtitle?: string
  onToggleSidebar?: () => void
}

export const Topbar: React.FC<TopbarProps> = ({ title, subtitle, onToggleSidebar }) => {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [isProfileOpen, setIsProfileOpen] = useState(false)
  const [isPasswordModalOpen, setIsPasswordModalOpen] = useState(false)

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  const getUserDisplayName = () => {
    if (user?.name) return user.name
    if (user?.role === 'FACULTY') return 'Dr. Robert Vance'
    if (user?.role === 'INVIGILATOR') return 'Prof. Alan Turing'
    return 'Dr. Arthur Pendelton'
  }

  const getUserRoleLabel = () => {
    if (user?.role === 'FACULTY') return 'Faculty - CSE'
    if (user?.role === 'INVIGILATOR') return 'Examination Invigilator'
    return 'Administrator'
  }

  return (
    <>
      <header className="h-16 shrink-0 border-b border-[#E2E8F0] bg-white px-6 flex items-center justify-between z-10 select-none">
        {/* ─── Left: Mobile Menu & Page Title ────────────────────────────── */}
        <div className="flex items-center gap-3 min-w-0">
          {onToggleSidebar && (
            <button
              onClick={onToggleSidebar}
              className="p-1.5 -ml-1 rounded-lg text-[#64748B] hover:text-[#172033] hover:bg-[#F5F7FB] md:hidden transition-colors"
              aria-label="Toggle Navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
          )}
          <div className="min-w-0">
            <h1 className="text-base font-bold text-[#172033] tracking-tight truncate leading-tight">
              {title}
            </h1>
            {subtitle && (
              <p className="text-[11px] text-[#64748B] font-medium hidden sm:block truncate leading-tight">
                {subtitle}
              </p>
            )}
          </div>
        </div>

        {/* ─── Right: Notification Bell & User Profile ──────────────────── */}
        <div className="flex items-center gap-4">
          {/* Notifications Dropdown */}
          <NotificationsDropdown />

          {/* User Profile Popover / Card */}
          <div className="relative">
            <button
              onClick={() => setIsProfileOpen(!isProfileOpen)}
              className="flex items-center gap-2.5 p-1 pl-2 rounded-xl hover:bg-[#F5F7FB] transition-colors border border-transparent hover:border-[#E2E8F0]"
            >
              {/* Avatar Photo with Online Badge */}
              <div className="relative">
                <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#142B55] text-white font-bold text-xs shadow-xs overflow-hidden border border-slate-200">
                  <User className="h-5 w-5 text-blue-200" />
                </div>
                <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full bg-emerald-500 border-2 border-white" />
              </div>

              {/* User Name & Designation */}
              <div className="text-left hidden sm:block">
                <p className="text-xs font-bold text-[#172033] leading-tight">
                  {getUserDisplayName()}
                </p>
                <p className="text-[10px] text-[#64748B] font-medium leading-tight">
                  {getUserRoleLabel()}
                </p>
              </div>

              <ChevronDown className="h-3.5 w-3.5 text-[#94A3B8] hidden sm:block" />
            </button>

            {/* Profile Dropdown Menu */}
            {isProfileOpen && (
              <>
                <div className="fixed inset-0 z-40" onClick={() => setIsProfileOpen(false)} />
                <div className="absolute right-0 mt-2 w-60 rounded-2xl bg-white shadow-xl border border-[#E2E8F0] z-50 overflow-hidden animate-in fade-in zoom-in-95 duration-100">
                  <div className="p-4 border-b border-[#E2E8F0] bg-[#F5F7FB]">
                    <p className="text-xs font-bold text-[#172033]">{getUserDisplayName()}</p>
                    <p className="text-[11px] text-[#64748B] font-mono mt-0.5">{user?.email || 'admin@classvision.edu'}</p>
                    <div className="mt-2 flex items-center justify-between">
                      <span className="px-2 py-0.5 rounded-md text-[10px] font-bold bg-blue-100 text-[#2563EB] border border-blue-200">
                        {user?.role || 'ADMINISTRATOR'}
                      </span>
                      <span className="text-[10px] text-[#94A3B8] font-mono">
                        {user?.user_id || 'ADMIN-001'}
                      </span>
                    </div>
                  </div>

                  <div className="p-2 space-y-1">
                    <button
                      onClick={() => {
                        setIsProfileOpen(false)
                        setIsPasswordModalOpen(true)
                      }}
                      className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-medium text-[#172033] hover:bg-[#F5F7FB] rounded-lg transition-colors"
                    >
                      <KeyRound className="h-4 w-4 text-[#64748B]" />
                      <span>Change Password</span>
                    </button>
                    <button
                      onClick={handleLogout}
                      className="w-full flex items-center gap-2.5 px-3 py-2 text-xs font-semibold text-red-600 hover:bg-red-50 rounded-lg transition-colors"
                    >
                      <LogOut className="h-4 w-4 text-red-500" />
                      <span>Sign Out</span>
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      </header>

      <ChangePasswordModal
        isOpen={isPasswordModalOpen}
        onClose={() => setIsPasswordModalOpen(false)}
      />
    </>
  )
}

export default Topbar
