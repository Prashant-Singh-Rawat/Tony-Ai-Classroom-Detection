// frontend/src/pages/DashboardPage.tsx
// Professional University Overview Dashboard (Administrator Dashboard)
// Connected 100% to Real SQLite / PostgreSQL Database & Authentic System Health
import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Users,
  GraduationCap,
  ShieldCheck,
  School,
  CheckCircle2,
  Video,
  ArrowRight,
  RefreshCw,
  AlertCircle,
  Activity,
  Database,
  Camera,
  Cpu,
} from 'lucide-react'

interface UniversityStats {
  total_students: number
  total_faculty: number
  total_invigilators: number
  total_classrooms: number
  total_departments: number
  total_exams: number
  attendance: {
    present: number
    absent: number
    total_eligible: number
    percentage: number
    has_data: boolean
  }
  active_sessions: Array<{
    id: string
    title: string
    course_code: string
    classroom: string
    instructor: string
    status: string
  }>
  system_health: {
    face_engine: string
    camera_sensors: string
    ai_pipeline: string
    database: string
    device: string
    cuda_available: boolean
  }
  weekly_trend: Array<{ day: string; rate: number }>
}

export const DashboardPage: React.FC = () => {
  const [stats, setStats] = useState<UniversityStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadData = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch('/api/university/stats')
      if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`)
      const json: UniversityStats = await res.json()
      setStats(json)
    } catch (err: any) {
      console.error('Failed to load real university statistics:', err)
      setError('Unable to load real-time institutional metrics from database.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const totalStudents = stats?.total_students ?? 0
  const facultyMembers = stats?.total_faculty ?? 0
  const invigilatorsCount = stats?.total_invigilators ?? 0
  const classroomsCount = stats?.total_classrooms ?? 0

  const presentStudents = stats?.attendance?.present ?? 0
  const absentStudents = stats?.attendance?.absent ?? 0
  const attendanceRate = stats?.attendance?.percentage ?? 0
  const hasAttendanceData = stats?.attendance?.has_data ?? false

  const activeSessions = stats?.active_sessions ?? []
  const weeklyTrend = stats?.weekly_trend ?? []

  const systemHealth = stats?.system_health ?? {
    face_engine: 'Checking...',
    camera_sensors: 'Checking...',
    ai_pipeline: 'Checking...',
    database: 'Checking...',
    device: 'CPU Fallback',
    cuda_available: false,
  }

  const systemHealthItems = [
    { name: 'Face Engine (RetinaFace / ArcFace)', status: systemHealth.face_engine, icon: Activity },
    { name: 'Camera Sensors & Feeds', status: systemHealth.camera_sensors, icon: Camera },
    { name: 'YOLO26 & Pose Pipeline', status: systemHealth.ai_pipeline, icon: Cpu },
    { name: systemHealth.database, status: 'Online', icon: Database },
  ]

  return (
    <div className="space-y-6">
      {/* Real-time sync bar */}
      <div className="flex items-center justify-between pb-1">
        <div>
          <h2 className="text-xl font-extrabold text-[#172033] tracking-tight">Institutional Overview</h2>
          <p className="text-xs text-[#64748B] mt-0.5">Live database metrics & authentic service telemetry</p>
        </div>
        <button
          onClick={loadData}
          disabled={loading}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-[#142B55] bg-white border border-[#E2E8F0] rounded-xl hover:bg-slate-50 transition-colors shadow-2xs"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin text-blue-600' : ''}`} />
          <span>Refresh Database</span>
        </button>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* ─────────────────────────────────────────────────────────────
          1. TOP ROW: 4 STAT CARDS (REAL DATABASE COUNTS)
         ───────────────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        {/* Total Students */}
        <div className="p-5 rounded-2xl border border-[#E2E8F0] bg-white shadow-xs flex items-center justify-between">
          <div className="space-y-1">
            <p className="text-xs font-semibold text-[#64748B]">Total Students</p>
            <h3 className="text-2xl font-extrabold text-[#172033] tracking-tight">
              {loading ? '...' : totalStudents.toLocaleString()}
            </h3>
            <p className="text-[10px] text-slate-400 font-medium">Enrolled in Database</p>
          </div>
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-[#2563EB]">
            <Users className="h-6 w-6" />
          </div>
        </div>

        {/* Faculty Members */}
        <div className="p-5 rounded-2xl border border-[#E2E8F0] bg-white shadow-xs flex items-center justify-between">
          <div className="space-y-1">
            <p className="text-xs font-semibold text-[#64748B]">Faculty Members</p>
            <h3 className="text-2xl font-extrabold text-[#172033] tracking-tight">
              {loading ? '...' : facultyMembers}
            </h3>
            <p className="text-[10px] text-slate-400 font-medium">Registered Instructors</p>
          </div>
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-50 text-[#F59E0B]">
            <GraduationCap className="h-6 w-6" />
          </div>
        </div>

        {/* Invigilators */}
        <div className="p-5 rounded-2xl border border-[#E2E8F0] bg-white shadow-xs flex items-center justify-between">
          <div className="space-y-1">
            <p className="text-xs font-semibold text-[#64748B]">Invigilators</p>
            <h3 className="text-2xl font-extrabold text-[#172033] tracking-tight">
              {loading ? '...' : invigilatorsCount}
            </h3>
            <p className="text-[10px] text-slate-400 font-medium">Exam Supervisory Staff</p>
          </div>
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-cyan-50 text-[#06B6D4]">
            <ShieldCheck className="h-6 w-6" />
          </div>
        </div>

        {/* Classrooms */}
        <div className="p-5 rounded-2xl border border-[#E2E8F0] bg-white shadow-xs flex items-center justify-between">
          <div className="space-y-1">
            <p className="text-xs font-semibold text-[#64748B]">Classrooms</p>
            <h3 className="text-2xl font-extrabold text-[#172033] tracking-tight">
              {loading ? '...' : classroomsCount}
            </h3>
            <p className="text-[10px] text-slate-400 font-medium">Active Lecture Halls</p>
          </div>
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-50 text-[#9333EA]">
            <School className="h-6 w-6" />
          </div>
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────
          2. MIDDLE ROW: ATTENDANCE & ACTIVE SESSIONS
         ───────────────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Today's Attendance (Circular Donut Gauge) */}
        <div className="lg:col-span-6 p-6 rounded-2xl border border-[#E2E8F0] bg-white shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
            <h3 className="text-sm font-bold text-[#172033]">Today's Verified Attendance</h3>
            <span className="text-[11px] text-slate-500 font-medium">
              {hasAttendanceData ? 'Active Verification Records' : 'No Sessions Finalized Today'}
            </span>
          </div>

          {hasAttendanceData ? (
            <div className="flex flex-col sm:flex-row items-center justify-around gap-6 pt-2">
              <div className="relative flex items-center justify-center">
                <svg className="w-44 h-44 transform -rotate-90" viewBox="0 0 160 160">
                  <circle
                    cx="80"
                    cy="80"
                    r="62"
                    stroke="#F1F5F9"
                    strokeWidth="14"
                    fill="transparent"
                  />
                  <circle
                    cx="80"
                    cy="80"
                    r="62"
                    stroke="#16A34A"
                    strokeWidth="14"
                    strokeDasharray={`${Math.min(100, Math.max(0, attendanceRate / 100)) * (2 * Math.PI * 62)} ${2 * Math.PI * 62}`}
                    strokeLinecap="round"
                    fill="transparent"
                    className="transition-all duration-1000 ease-out"
                  />
                </svg>
                <div className="absolute flex flex-col items-center justify-center text-center">
                  <span className="text-3xl font-extrabold text-[#172033] tracking-tight">{attendanceRate}%</span>
                  <span className="text-xs font-semibold text-[#64748B]">Verified</span>
                </div>
              </div>

              <div className="space-y-3 min-w-[150px]">
                <div className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2 text-[#64748B]">
                    <span className="h-2.5 w-2.5 rounded-full bg-[#16A34A]" />
                    <span className="font-medium">Present</span>
                  </div>
                  <span className="font-bold text-[#172033]">{presentStudents.toLocaleString()}</span>
                </div>

                <div className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2 text-[#64748B]">
                    <span className="h-2.5 w-2.5 rounded-full bg-[#3B82F6]" />
                    <span className="font-medium">Absent</span>
                  </div>
                  <span className="font-bold text-[#172033]">{absentStudents.toLocaleString()}</span>
                </div>

                <div className="pt-2 border-t border-[#E2E8F0] flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2 text-[#172033] font-bold">
                    <span className="h-2.5 w-2.5 rounded-full bg-[#172033]" />
                    <span>Total Eligible</span>
                  </div>
                  <span className="font-extrabold text-[#172033]">{totalStudents.toLocaleString()}</span>
                </div>
              </div>
            </div>
          ) : (
            <div className="py-12 flex flex-col items-center justify-center text-center space-y-2">
              <div className="h-10 w-10 rounded-full bg-slate-100 flex items-center justify-center text-slate-400">
                <AlertCircle className="h-5 w-5" />
              </div>
              <h4 className="text-xs font-bold text-slate-700 tracking-wider uppercase">NO ATTENDANCE DATA AVAILABLE</h4>
              <p className="text-[11px] text-slate-400 max-w-xs">
                Attendance records will populate here automatically as students are identified through live camera sessions.
              </p>
              <Link
                to="/live"
                className="mt-2 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#2563EB] text-white text-xs font-semibold hover:bg-blue-700 transition-colors"
              >
                <Video className="h-3.5 w-3.5" />
                <span>Start Live Session</span>
              </Link>
            </div>
          )}
        </div>

        {/* Active Sessions List */}
        <div className="lg:col-span-6 p-6 rounded-2xl border border-[#E2E8F0] bg-white shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
            <h3 className="text-sm font-bold text-[#172033]">
              Active Sessions {activeSessions.length > 0 && `(${activeSessions.length})`}
            </h3>
            <Link to="/live" className="text-xs text-[#2563EB] hover:text-[#1D4ED8] font-semibold flex items-center gap-1">
              <span>Classroom View</span>
              <ArrowRight className="h-3 w-3" />
            </Link>
          </div>

          {activeSessions.length > 0 ? (
            <div className="space-y-3">
              {activeSessions.map((session) => (
                <div
                  key={session.id}
                  className="p-3.5 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] hover:bg-white hover:border-[#CBD5E1] transition-all flex items-center justify-between shadow-2xs"
                >
                  <div className="flex items-center gap-3">
                    <div className="h-9 w-9 rounded-lg bg-blue-100/70 text-[#2563EB] flex items-center justify-center font-bold text-xs uppercase">
                      {(session.course_code || 'CL').slice(0, 2)}
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-[#172033]">{session.course_code || session.title}</span>
                        <span className="text-[11px] text-[#64748B] font-medium">&bull; Room {session.classroom}</span>
                      </div>
                      <p className="text-[11px] text-[#64748B]">{session.instructor}</p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200">
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-600 animate-pulse" />
                      <span>Live</span>
                    </span>
                    <Link
                      to="/live"
                      className="p-1.5 text-slate-400 hover:text-[#2563EB] transition-colors"
                      title="Monitor Session"
                    >
                      <Video className="h-4 w-4" />
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="py-12 flex flex-col items-center justify-center text-center space-y-2">
              <div className="h-10 w-10 rounded-full bg-slate-100 flex items-center justify-center text-slate-400">
                <Video className="h-5 w-5" />
              </div>
              <h4 className="text-xs font-bold text-slate-700 tracking-wider uppercase">NO ACTIVE SESSIONS</h4>
              <p className="text-[11px] text-slate-400 max-w-xs">
                No active classroom streams are currently connected. Start a live session to begin monitoring.
              </p>
              <Link
                to="/live"
                className="mt-2 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#2563EB] text-white text-xs font-semibold hover:bg-blue-700 transition-colors"
              >
                <span>Launch Camera</span>
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────
          3. BOTTOM ROW: ATTENDANCE TREND & REAL SYSTEM HEALTH
         ───────────────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Attendance Trend */}
        <div className="lg:col-span-6 p-6 rounded-2xl border border-[#E2E8F0] bg-white shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
            <h3 className="text-sm font-bold text-[#172033]">Attendance Trend (This Week)</h3>
            <span className="text-[10px] text-slate-400 font-mono">SQLite Historical Log</span>
          </div>

          {weeklyTrend.length >= 2 ? (
            <div className="pt-2">
              <div className="h-48 flex items-end justify-between gap-3 px-2">
                {weeklyTrend.map((item, idx) => (
                  <div key={idx} className="flex-1 flex flex-col items-center gap-2 h-full justify-end">
                    <span className="text-[10px] font-bold text-[#64748B]">{item.rate}%</span>
                    <div className="w-full max-w-[38px] bg-slate-100 rounded-t-lg h-36 flex items-end overflow-hidden">
                      <div
                        className="w-full bg-[#2563EB] rounded-t-lg transition-all duration-700 hover:bg-[#1D4ED8]"
                        style={{ height: `${item.rate}%` }}
                      />
                    </div>
                    <span className="text-xs font-semibold text-[#172033]">{item.day}</span>
                  </div>
                ))}
              </div>
              <div className="pt-3 border-t border-[#F1F5F9] flex items-center justify-between text-[10px] text-[#94A3B8]">
                <span>0%</span>
                <span>20%</span>
                <span>40%</span>
                <span>60%</span>
                <span>80%</span>
                <span>100% Target</span>
              </div>
            </div>
          ) : (
            <div className="py-14 flex flex-col items-center justify-center text-center space-y-2">
              <div className="h-9 w-9 rounded-full bg-slate-100 flex items-center justify-center text-slate-400">
                <Activity className="h-4 w-4" />
              </div>
              <h4 className="text-xs font-bold text-slate-600 tracking-wider uppercase">NOT ENOUGH DATA TO GENERATE THIS GRAPH</h4>
              <p className="text-[11px] text-slate-400 max-w-xs">
                Multi-day trends require at least 2 distinct days of completed session attendance. Records will aggregate automatically.
              </p>
            </div>
          )}
        </div>

        {/* System Health (Real Backend Telemetry) */}
        <div className="lg:col-span-6 p-6 rounded-2xl border border-[#E2E8F0] bg-white shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
            <h3 className="text-sm font-bold text-[#172033]">System Health & Telemetry</h3>
            <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-700 border border-slate-200">
              <Cpu className="h-3 w-3 text-slate-500" />
              <span className="font-mono">{systemHealth.device}</span>
            </span>
          </div>

          <div className="divide-y divide-[#F1F5F9] pt-1">
            {systemHealthItems.map((svc, idx) => {
              const SvcIcon = svc.icon
              const isOnline = svc.status.toLowerCase().includes('online') || svc.status.toLowerCase().includes('connected') || svc.status.toLowerCase().includes('ready')
              return (
                <div key={idx} className="py-3 flex items-center justify-between first:pt-0 last:pb-0">
                  <div className="flex items-center gap-3">
                    <div className="h-8 w-8 rounded-lg bg-slate-100 text-[#142B55] flex items-center justify-center">
                      <SvcIcon className="h-4 w-4" />
                    </div>
                    <div>
                      <span className="text-xs font-semibold text-[#172033] block">{svc.name}</span>
                      <span className="text-[10px] text-slate-400">Local Environment</span>
                    </div>
                  </div>

                  <span
                    className={`inline-flex items-center gap-1 text-[11px] font-semibold ${
                      isOnline ? 'text-emerald-600' : 'text-amber-600'
                    }`}
                  >
                    <span className={`h-1.5 w-1.5 rounded-full ${isOnline ? 'bg-emerald-500' : 'bg-amber-500'}`} />
                    <span>{svc.status}</span>
                  </span>
                </div>
              )
            })}
          </div>
        </div>
      </div>
    </div>
  )
}
