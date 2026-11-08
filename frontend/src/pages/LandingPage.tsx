// frontend/src/pages/LandingPage.tsx
// Professional University ERP Role-Based Authentication Portal
import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  GraduationCap,
  Eye,
  EyeOff,
  User,
  Check,
  Building,
  School,
  Lock,
} from 'lucide-react'
import { useAuth, type UserRole } from '../context/AuthContext'

export const LandingPage: React.FC = () => {
  const navigate = useNavigate()
  const { login } = useAuth()

  const [selectedRole, setSelectedRole] = useState<UserRole>('ADMINISTRATOR')
  const [userId, setUserId] = useState<string>('ADMIN-001')
  const [password, setPassword] = useState<string>('Admin@ClassVision2026!')
  const [showPassword, setShowPassword] = useState<boolean>(false)
  const [rememberMe, setRememberMe] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false)
  const [showForgotModal, setShowForgotModal] = useState<boolean>(false)

  // Role selector handler with pre-filled institutional credentials
  const handleRoleSelect = (role: UserRole) => {
    setSelectedRole(role)
    setError(null)
    if (role === 'ADMINISTRATOR') {
      setUserId('ADMIN-001')
      setPassword('Admin@ClassVision2026!')
    } else if (role === 'FACULTY') {
      setUserId('FAC-001')
      setPassword('Faculty@FAC0012026!')
    } else if (role === 'INVIGILATOR') {
      setUserId('INV-001')
      setPassword('Invigilator@INV0012026!')
    }
  }

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setIsSubmitting(true)

    const res = await login(userId.trim(), password, selectedRole)
    setIsSubmitting(false)

    if (res.success) {
      if (selectedRole === 'FACULTY') {
        navigate('/faculty')
      } else if (selectedRole === 'INVIGILATOR') {
        navigate('/invigilator')
      } else {
        navigate('/dashboard')
      }
    } else {
      setError(res.error || 'Authentication failed. Please verify institutional credentials.')
    }
  }

  return (
    <div className="min-h-screen w-screen flex flex-col lg:flex-row bg-[#F5F7FB] font-sans antialiased text-[#172033] select-none">
      {/* ─────────────────────────────────────────────────────────────
          LEFT PANEL: Enterprise Navy Brand & Feature Showcase
         ───────────────────────────────────────────────────────────── */}
      <div className="lg:w-1/2 bg-[#142B55] text-white p-8 lg:p-14 flex flex-col justify-between relative overflow-hidden">
        {/* Subtle decorative background circles */}
        <div className="absolute -top-32 -left-32 w-96 h-96 rounded-full bg-blue-500/10 blur-3xl pointer-events-none" />
        <div className="absolute -bottom-32 -right-32 w-96 h-96 rounded-full bg-blue-400/10 blur-3xl pointer-events-none" />

        {/* Top Branding */}
        <div className="relative z-10">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white/10 backdrop-blur-md border border-white/20 shadow-md">
              <GraduationCap className="h-6 w-6 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-white leading-tight">ClassVision AI</h1>
              <p className="text-xs text-blue-200/80 font-medium">University Classroom Intelligence Platform</p>
            </div>
          </div>
        </div>

        {/* Middle Value Proposition & Bullet Points */}
        <div className="my-10 lg:my-0 relative z-10 max-w-lg space-y-7">
          <h2 className="text-3xl lg:text-4xl font-extrabold tracking-tight text-white leading-snug">
            AI-Powered<br />
            Smart Classroom<br />
            &amp; Academic Management
          </h2>

          <div className="space-y-3.5">
            {[
              'Automated Attendance (Face + QR)',
              'Live Classroom Intelligence',
              'Examination Monitoring',
              'AI Lecture Notes Generation',
              'University Administration & Reports',
            ].map((feature, idx) => (
              <div key={idx} className="flex items-center gap-3">
                <div className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-blue-500 text-white shadow-xs">
                  <Check className="h-3 w-3 stroke-[3]" />
                </div>
                <span className="text-sm font-medium text-slate-100">{feature}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Bottom Campus Architectural Illustration */}
        <div className="relative z-10 pt-4">
          <div className="rounded-xl overflow-hidden border border-white/15 bg-gradient-to-t from-black/40 via-transparent to-transparent relative shadow-md">
            <div className="h-36 w-full bg-gradient-to-r from-blue-900/60 to-slate-900/80 flex items-end p-4 relative">
              <div className="absolute inset-0 opacity-25 mix-blend-overlay flex items-center justify-center pointer-events-none">
                <School className="h-44 w-44 text-white" />
              </div>
              <div className="relative z-10">
                <p className="text-xs font-semibold text-white/90">Institutional Campus Network &bull; Active Node</p>
                <p className="text-[11px] text-blue-200/80">Department of Computer Science &amp; Engineering</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────
          RIGHT PANEL: Clean University Login Card
         ───────────────────────────────────────────────────────────── */}
      <div className="lg:w-1/2 flex items-center justify-center p-6 lg:p-12">
        <div className="w-full max-w-[460px] bg-white rounded-2xl border border-[#E2E8F0] shadow-sm p-8 sm:p-10 space-y-6">
          {/* Form Header */}
          <div className="text-center space-y-1.5">
            <h2 className="text-2xl font-bold text-[#172033] tracking-tight">Welcome to ClassVision AI</h2>
            <p className="text-xs text-[#64748B]">Sign in to your university account</p>
          </div>

          {/* Role Selection Segmented Control */}
          <div>
            <div className="grid grid-cols-3 gap-2 p-1 bg-[#F5F7FB] rounded-xl border border-[#E2E8F0]">
              {[
                { id: 'ADMINISTRATOR', label: 'Administrator', icon: User },
                { id: 'FACULTY', label: 'Faculty', icon: User },
                { id: 'INVIGILATOR', label: 'Invigilator', icon: User },
              ].map((item) => {
                const IconComponent = item.icon
                const isSelected = selectedRole === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleRoleSelect(item.id as UserRole)}
                    className={`flex flex-col items-center justify-center py-2.5 px-2 rounded-lg text-xs font-semibold transition-all ${
                      isSelected
                        ? 'bg-white text-[#2563EB] shadow-xs border border-[#CBD5E1]'
                        : 'text-[#64748B] hover:text-[#172033] hover:bg-slate-200/50'
                    }`}
                  >
                    <IconComponent className={`h-4 w-4 mb-1 ${isSelected ? 'text-[#2563EB]' : 'text-[#64748B]'}`} />
                    <span>{item.label}</span>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Error Message */}
          {error && (
            <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 font-medium">
              {error}
            </div>
          )}

          {/* Login Form */}
          <form onSubmit={handleLogin} className="space-y-4">
            {/* User ID */}
            <div className="space-y-1.5">
              <label className="block text-xs font-semibold text-[#172033]">User ID</label>
              <div className="relative">
                <input
                  type="text"
                  required
                  value={userId}
                  onChange={(e) => setUserId(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-xs rounded-xl border border-[#E2E8F0] bg-white text-[#172033] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#2563EB] focus:border-transparent transition-all"
                  placeholder="Enter your User ID"
                />
              </div>
            </div>

            {/* Password */}
            <div className="space-y-1.5">
              <label className="block text-xs font-semibold text-[#172033]">Password</label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-3.5 py-2.5 pr-10 text-xs rounded-xl border border-[#E2E8F0] bg-white text-[#172033] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#2563EB] focus:border-transparent transition-all"
                  placeholder="Enter your password"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute inset-y-0 right-0 pr-3 flex items-center text-[#94A3B8] hover:text-[#64748B] transition-colors"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {/* Remember Me & Forgot Password */}
            <div className="flex items-center justify-between text-xs pt-1">
              <label className="flex items-center gap-2 cursor-pointer text-[#64748B]">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="h-4 w-4 rounded border-[#CBD5E1] text-[#2563EB] focus:ring-[#2563EB]"
                />
                <span>Remember me</span>
              </label>
              <button
                type="button"
                onClick={() => setShowForgotModal(true)}
                className="text-[#2563EB] hover:text-[#1D4ED8] font-medium transition-colors"
              >
                Forgot password?
              </button>
            </div>

            {/* Sign In Button */}
            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full py-2.5 px-4 rounded-xl bg-[#2563EB] text-white text-xs font-bold hover:bg-[#1D4ED8] active:bg-blue-800 transition-all shadow-xs flex items-center justify-center gap-2 disabled:opacity-50 mt-2"
            >
              {isSubmitting ? 'Authenticating...' : 'Sign In'}
            </button>
          </form>

          {/* Quick Autofill Pills for Demonstration */}
          <div className="pt-3 border-t border-[#E2E8F0] space-y-2">
            <p className="text-[10px] font-bold text-[#94A3B8] uppercase tracking-wider text-center">
              Quick Autofill Credentials
            </p>
            <div className="grid grid-cols-3 gap-1.5 text-[10px]">
              <button
                type="button"
                onClick={() => handleRoleSelect('ADMINISTRATOR')}
                className={`p-1.5 rounded-lg border text-center font-semibold transition-all ${
                  selectedRole === 'ADMINISTRATOR'
                    ? 'border-[#2563EB] bg-blue-50 text-[#2563EB]'
                    : 'border-[#E2E8F0] bg-[#F5F7FB] text-[#64748B] hover:bg-slate-100'
                }`}
              >
                ADMIN-001
              </button>
              <button
                type="button"
                onClick={() => handleRoleSelect('FACULTY')}
                className={`p-1.5 rounded-lg border text-center font-semibold transition-all ${
                  selectedRole === 'FACULTY'
                    ? 'border-[#2563EB] bg-blue-50 text-[#2563EB]'
                    : 'border-[#E2E8F0] bg-[#F5F7FB] text-[#64748B] hover:bg-slate-100'
                }`}
              >
                FAC-001
              </button>
              <button
                type="button"
                onClick={() => handleRoleSelect('INVIGILATOR')}
                className={`p-1.5 rounded-lg border text-center font-semibold transition-all ${
                  selectedRole === 'INVIGILATOR'
                    ? 'border-[#2563EB] bg-blue-50 text-[#2563EB]'
                    : 'border-[#E2E8F0] bg-[#F5F7FB] text-[#64748B] hover:bg-slate-100'
                }`}
              >
                INV-001
              </button>
            </div>
          </div>

          {/* Footer Subtitle */}
          <div className="text-center pt-2">
            <p className="text-[11px] text-[#94A3B8]">
              University Academic Intelligence System v2.4.0
            </p>
          </div>
        </div>
      </div>

      {/* Forgot Password Modal */}
      {showForgotModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl border border-slate-200 space-y-4">
            <h3 className="text-sm font-bold text-slate-900">Institutional Credential Recovery</h3>
            <p className="text-xs text-slate-600 leading-relaxed">
              To reset your credentials, please contact the University IT Services Directorate or use your departmental administrator key.
            </p>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs font-mono text-slate-600">
              Support Desk: it-support@classvision.edu<br />
              Ext: 4402 (Admin Block)
            </div>
            <div className="flex justify-end">
              <button
                onClick={() => setShowForgotModal(false)}
                className="px-4 py-1.5 text-xs font-bold text-white bg-[#2563EB] rounded-lg hover:bg-blue-700"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default LandingPage
