// frontend/src/components/StudentDatasetPanel.tsx
// Verified Attendance, Dynamic Track Quick Action & Instant Student Registration Interface
import React, { useEffect, useState } from 'react'
import {
  Users,
  RefreshCw,
  Search,
  QrCode,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  Camera,
  UserCheck,
  UserPlus,
  Filter,
  RotateCcw,
  Unlink,
  AlertTriangle,
} from 'lucide-react'
import { api } from '../services'
import type {
  ActiveTracksResponse,
  AttendanceRosterItem,
  SessionAttendanceSummary,
} from '../types'
import { Badge } from './ui/Badge'
import { Button } from './ui/Button'
import { Card, CardContent } from './ui/Card'
import { StudentRegistrationModal } from './StudentRegistrationModal'
import { StudentProfileModal } from './StudentProfileModal'
import { StudentAvatar } from './StudentAvatar'

interface Props {
  sessionId?: string
  activeTracks?: string[]
}

export const StudentDatasetPanel: React.FC<Props> = ({
  sessionId = 'sess_live',
  activeTracks = [],
}) => {
  const [attendance, setAttendance] = useState<SessionAttendanceSummary | null>(null)
  const [activeTracksData, setActiveTracksData] = useState<ActiveTracksResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState<'all' | 'present' | 'absent' | 'tracked'>('all')

  // Modals state
  const [showRegistrationModal, setShowRegistrationModal] = useState(false)
  const [selectedProfileId, setSelectedProfileId] = useState<string | null>(null)
  const [showProfileModal, setShowProfileModal] = useState(false)
  const [profileModalTab, setProfileModalTab] = useState<'profile' | 'rescan' | 'qr' | 'audit'>('profile')
  const [verifyingStudent, setVerifyingStudent] = useState<AttendanceRosterItem | null>(null)
  const [selectedVerifyTrack, setSelectedVerifyTrack] = useState<string>('')
  const [unlinkingStudent, setUnlinkingStudent] = useState<AttendanceRosterItem | null>(null)

  // QR Checkin state
  const [showCheckinForm, setShowCheckinForm] = useState(false)
  const [checkinMethod, setCheckinMethod] = useState<'qr_token' | 'roll_no'>('qr_token')
  const [checkinToken, setCheckinToken] = useState('')
  const [checkinRoll, setCheckinRoll] = useState('')
  const [checkinTrack, setCheckinTrack] = useState('anon_001')

  const [notificationMsg, setNotificationMsg] = useState<{ text: string; success: boolean } | null>(null)
  const [actionInProgress, setActionInProgress] = useState<string | null>(null)

  // Fetch Attendance Roster & Active Tracks
  const fetchData = async () => {
    setLoading(true)
    try {
      const [attData, tracksData] = await Promise.all([
        api.getSessionAttendance(sessionId),
        api.getDatasetActiveTracks(sessionId).catch(() => null),
      ])
      setAttendance(attData)
      if (tracksData) {
        setActiveTracksData(tracksData)
      }
    } catch (err) {
      console.error('Failed to fetch attendance data:', err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
    const interval = setInterval(fetchData, 10000)
    return () => clearInterval(interval)
  }, [sessionId])

  // Derive all active tracks from props and API
  const mergedActiveTracks = Array.from(
    new Set([
      ...activeTracks.map(t => t.toLowerCase().replace('track_', 'anon_')),
      ...(activeTracksData?.active_tracks || []),
    ])
  ).filter(Boolean)

  // Determine unassigned tracks (not assigned to any student in roster)
  const assignedTrackMap: Record<string, string> = {}
  attendance?.roster.forEach(r => {
    if (r.anonymous_track_id) {
      const canon = r.anonymous_track_id.toLowerCase().replace('track_', 'anon_')
      assignedTrackMap[canon] = r.student_id
    }
  })

  const unassignedTracks = mergedActiveTracks.filter(t => !assignedTrackMap[t])

  useEffect(() => {
    if (unassignedTracks.length > 0) {
      setCheckinTrack(unassignedTracks[0])
    } else if (mergedActiveTracks.length > 0) {
      setCheckinTrack(mergedActiveTracks[0])
    }
  }, [mergedActiveTracks.length, unassignedTracks.length])

  // Toggle Attendance Checkbox
  const handleToggleAttendance = async (item: AttendanceRosterItem) => {
    const nextState = !item.is_present
    try {
      const res = await api.updateAttendance(sessionId, item.student_id, nextState)
      setAttendance(prev => {
        if (!prev) return prev
        const updated = prev.roster.map(r =>
          r.student_id === item.student_id
            ? {
                ...r,
                is_present: nextState,
                verification_status:
                  res.verification_status ||
                  (r.verification_status === 'VERIFIED'
                    ? 'VERIFIED'
                    : nextState
                    ? 'MANUAL_OVERRIDE'
                    : 'NOT_VERIFIED'),
              }
            : r
        )
        return {
          ...prev,
          present_count: updated.filter(u => u.is_present).length,
          roster: updated,
        }
      })
    } catch (err) {
      console.error('Failed to toggle attendance:', err)
    }
  }

  // Quick Action: Unlink Track
  const handleUnlinkTrack = async (stu: AttendanceRosterItem) => {
    setActionInProgress(stu.student_id)
    setNotificationMsg(null)
    try {
      await api.unlinkTrack(stu.student_id, sessionId)
      setNotificationMsg({
        text: `Unlinked camera track from ${stu.name} (Roll: ${stu.roll_no})`,
        success: true,
      })
      await fetchData()
    } catch (err: any) {
      setNotificationMsg({
        text: `Unlink failed: ${err.message || 'Error unlinking track'}`,
        success: false,
      })
    } finally {
      setActionInProgress(null)
    }
  }

  // Reset Session Tracks
  const handleResetSessionTracks = async () => {
    if (!window.confirm('Reset all camera-track associations for this session? Attendance counts will be preserved.')) {
      return
    }
    setLoading(true)
    try {
      await api.resetSessionTracks(sessionId)
      setNotificationMsg({
        text: 'Session camera track associations reset successfully.',
        success: true,
      })
      await fetchData()
    } catch (err: any) {
      setNotificationMsg({
        text: `Reset failed: ${err.message || 'Error resetting tracks'}`,
        success: false,
      })
    } finally {
      setLoading(false)
    }
  }

  // QR / Manual Verification Check-In
  const handleManualCheckIn = async (e: React.FormEvent) => {
    e.preventDefault()
    setActionInProgress('manual-checkin')
    setNotificationMsg(null)

    try {
      if (checkinMethod === 'qr_token') {
        if (!checkinToken.trim()) return
        const res = await api.verifyQRToken(
          checkinToken.trim(),
          sessionId,
          checkinTrack.trim() || undefined
        )
        setNotificationMsg({
          text: `QR Verified: ${res.name} (Roll: ${res.roll_no}) — Status: ${res.display_status} ${res.anonymous_track_id ? `[${res.anonymous_track_id}]` : ''}`,
          success: true,
        })
        setCheckinToken('')
      } else {
        if (!checkinRoll.trim()) return
        const res = await api.checkInStudent(
          checkinRoll.trim(),
          sessionId,
          'STUDENT_ID',
          checkinTrack.trim() || undefined
        )
        setNotificationMsg({
          text: `Verified ${res.student_name} (Roll: ${res.roll_no}) linked to camera track [${res.anonymous_track_id || 'none'}]`,
          success: true,
        })
        setCheckinRoll('')
      }
      await fetchData()
    } catch (err: any) {
      setNotificationMsg({
        text: `Verification failed: ${err.message || 'Invalid credential or student not found'}`,
        success: false,
      })
    } finally {
      setActionInProgress(null)
    }
  }

  const roster = attendance?.roster || []
  const totalStudents = attendance?.total_students || roster.length || 50
  const presentCount = attendance?.present_count ?? roster.filter(r => r.is_present).length
  const absentCount = Math.max(0, totalStudents - presentCount)
  const cameraLinkedCount = activeTracksData?.camera_linked_count ?? roster.filter(r => Boolean(r.anonymous_track_id) && r.camera_tracking_status === 'TRACKED').length

  const filteredRoster = roster.filter(r => {
    const matchesSearch =
      r.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      r.roll_no.toLowerCase().includes(searchTerm.toLowerCase())

    if (!matchesSearch) return false

    if (statusFilter === 'present') return r.is_present
    if (statusFilter === 'absent') return !r.is_present
    if (statusFilter === 'tracked') return Boolean(r.anonymous_track_id)
    return true
  })

  return (
    <Card className="border border-slate-200/80 shadow-xs bg-white rounded-2xl overflow-hidden mt-6">
      <CardContent className="p-6 space-y-5">
        {/* Header & Controls */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-100">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2.5">
              <div className="p-2 bg-blue-50 text-blue-600 rounded-xl">
                <Users className="h-5 w-5" />
              </div>
              <h2 className="text-lg font-bold text-slate-900 tracking-tight">
                Student Identity & Attendance Roster
              </h2>
              <Badge className="bg-emerald-50 text-emerald-700 border-emerald-200 font-mono text-xs font-bold">
                {presentCount} / {totalStudents} Present ({totalStudents > 0 ? ((presentCount / totalStudents) * 100).toFixed(0) : 0}%)
              </Badge>
              {unassignedTracks.length > 0 && (
                <Badge className="bg-blue-50 text-blue-700 border-blue-200 font-mono text-xs">
                  {unassignedTracks.length} Unassigned Track{unassignedTracks.length > 1 ? 's' : ''}
                </Badge>
              )}
            </div>
            <p className="text-xs text-slate-500">
              Zero facial recognition storage: identities link strictly via QR/ID check-in or teacher confirmation.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* REGISTER NEW STUDENT BUTTON */}
            <Button
              variant="primary"
              size="sm"
              onClick={() => setShowRegistrationModal(true)}
              className="text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white gap-1.5 shadow-xs"
            >
              <UserPlus className="h-3.5 w-3.5" />
              <span>REGISTER NEW STUDENT</span>
            </Button>

            <Button
              variant={showCheckinForm ? 'secondary' : 'outline'}
              size="sm"
              onClick={() => setShowCheckinForm(!showCheckinForm)}
              className="text-xs font-semibold gap-1.5"
            >
              <QrCode className="h-3.5 w-3.5" />
              <span>{showCheckinForm ? 'Hide Check-In' : 'QR / ID Check-In'}</span>
            </Button>

            <Button
              variant="outline"
              size="sm"
              onClick={handleResetSessionTracks}
              title="Reset temporary camera-track associations for this session"
              className="text-xs font-semibold gap-1.5 text-slate-600 hover:text-slate-900"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Reset Tracks</span>
            </Button>

            <Button
              variant="outline"
              size="sm"
              onClick={fetchData}
              disabled={loading}
              className="text-xs font-semibold gap-1.5"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </Button>
          </div>
        </div>

        {/* 4 Summary KPI Cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="p-3.5 rounded-xl border border-slate-200 bg-slate-50/60 flex items-center justify-between">
            <div>
              <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Total Enrolled</p>
              <p className="text-xl font-extrabold text-slate-900 mt-0.5">{totalStudents}</p>
            </div>
            <div className="p-2 bg-slate-200/70 text-slate-600 rounded-lg">
              <Users className="h-4 w-4" />
            </div>
          </div>

          <div className="p-3.5 rounded-xl border border-emerald-200 bg-emerald-50/50 flex items-center justify-between">
            <div>
              <p className="text-[11px] font-semibold text-emerald-700 uppercase tracking-wider">Present</p>
              <p className="text-xl font-extrabold text-emerald-800 mt-0.5">{presentCount}</p>
            </div>
            <div className="p-2 bg-emerald-100 text-emerald-700 rounded-lg">
              <CheckCircle2 className="h-4 w-4" />
            </div>
          </div>

          <div className="p-3.5 rounded-xl border border-rose-200 bg-rose-50/50 flex items-center justify-between">
            <div>
              <p className="text-[11px] font-semibold text-rose-700 uppercase tracking-wider">Absent</p>
              <p className="text-xl font-extrabold text-rose-800 mt-0.5">{absentCount}</p>
            </div>
            <div className="p-2 bg-rose-100 text-rose-700 rounded-lg">
              <XCircle className="h-4 w-4" />
            </div>
          </div>

          <div className="p-3.5 rounded-xl border border-blue-200 bg-blue-50/50 flex items-center justify-between">
            <div>
              <p className="text-[11px] font-semibold text-blue-700 uppercase tracking-wider">Camera Linked</p>
              <p className="text-xl font-extrabold text-blue-800 mt-0.5">{cameraLinkedCount}</p>
            </div>
            <div className="p-2 bg-blue-100 text-blue-700 rounded-lg">
              <Camera className="h-4 w-4" />
            </div>
          </div>
        </div>

        {/* Global Notification Banner */}
        {notificationMsg && (
          <div
            className={`p-3 rounded-xl text-xs font-medium border flex items-center justify-between gap-2 ${
              notificationMsg.success
                ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                : 'bg-rose-50 border-rose-200 text-rose-800'
            }`}
          >
            <div className="flex items-center gap-2">
              {notificationMsg.success ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-600 flex-shrink-0" />
              ) : (
                <XCircle className="h-4 w-4 text-rose-600 flex-shrink-0" />
              )}
              <span>{notificationMsg.text}</span>
            </div>
            <button
              onClick={() => setNotificationMsg(null)}
              className="text-slate-400 hover:text-slate-600 text-xs font-bold"
            >
              ×
            </button>
          </div>
        )}

        {/* Collapsible QR / Student ID Verification Form */}
        {showCheckinForm && (
          <div className="p-4 rounded-xl border border-blue-200 bg-blue-50/40 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-blue-600" />
                <h4 className="text-xs font-bold text-blue-900 uppercase tracking-wider">
                  Classroom Entry Verification & Track Association
                </h4>
              </div>
              <div className="flex items-center gap-1 bg-white p-0.5 rounded-lg border border-blue-200 text-[11px] font-bold">
                <button
                  type="button"
                  onClick={() => setCheckinMethod('qr_token')}
                  className={`px-2.5 py-1 rounded-md transition-all ${
                    checkinMethod === 'qr_token' ? 'bg-blue-600 text-white shadow-2xs' : 'text-slate-600'
                  }`}
                >
                  Scan QR Token
                </button>
                <button
                  type="button"
                  onClick={() => setCheckinMethod('roll_no')}
                  className={`px-2.5 py-1 rounded-md transition-all ${
                    checkinMethod === 'roll_no' ? 'bg-blue-600 text-white shadow-2xs' : 'text-slate-600'
                  }`}
                >
                  By Roll Number
                </button>
              </div>
            </div>

            <form onSubmit={handleManualCheckIn} className="flex flex-col sm:flex-row items-center gap-2.5">
              <div className="relative flex-1 w-full">
                {checkinMethod === 'qr_token' ? (
                  <input
                    type="text"
                    placeholder="Scan or paste QR Token (e.g. CV-QR-..., QR_18_ClassVision)"
                    value={checkinToken}
                    onChange={e => setCheckinToken(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-blue-500 font-mono shadow-2xs"
                    required
                  />
                ) : (
                  <input
                    type="text"
                    placeholder="Student Roll No (e.g. 18, 004, 25)"
                    value={checkinRoll}
                    onChange={e => setCheckinRoll(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-blue-500 font-mono shadow-2xs"
                    required
                  />
                )}
              </div>

              <div className="relative w-full sm:w-1/3">
                <input
                  type="text"
                  list="active-tracks-list"
                  placeholder="Target Track (optional, auto-matches)"
                  value={checkinTrack}
                  onChange={e => setCheckinTrack(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-blue-500 font-mono shadow-2xs"
                />
                <datalist id="active-tracks-list">
                  {mergedActiveTracks.map(t => (
                    <option key={t} value={t} />
                  ))}
                  <option value="anon_001" />
                  <option value="anon_002" />
                  <option value="anon_003" />
                </datalist>
              </div>

              <Button
                type="submit"
                disabled={actionInProgress === 'manual-checkin'}
                className="w-full sm:w-auto px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-lg shadow-xs"
              >
                <UserCheck className="h-3.5 w-3.5 mr-1.5" />
                <span>{actionInProgress === 'manual-checkin' ? 'Verifying...' : 'Verify Entry'}</span>
              </Button>
            </form>
          </div>
        )}

        {/* Live Automatic Face Recognition Indicator */}
        <div className="flex items-center justify-between px-3 py-2 bg-emerald-50/70 border border-emerald-200/80 rounded-xl text-xs text-emerald-800">
          <div className="flex items-center gap-2 font-medium">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
            </span>
            <span className="font-bold">Real-Time Face Recognition Active:</span>
            <span className="text-[11px] text-emerald-700">Enrolled students entering camera view are identified and recorded automatically without manual confirmation.</span>
          </div>
          <span className="text-[10px] font-mono font-bold bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-full border border-emerald-300">
            ARCFACE 512-D
          </span>
        </div>

        {/* Filter Bar */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-1">
          <div className="relative flex-1 max-w-sm">
            <Search className="h-3.5 w-3.5 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              placeholder="Search student name or roll number..."
              value={searchTerm}
              onChange={e => setSearchTerm(e.target.value)}
              className="w-full pl-9 pr-3 py-1.5 text-xs rounded-lg border border-slate-200 focus:outline-hidden focus:border-blue-500 bg-slate-50/50"
            />
          </div>

          <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-lg">
            <span className="text-[11px] font-semibold text-slate-500 px-2 flex items-center gap-1">
              <Filter className="h-3 w-3" />
              <span>Status:</span>
            </span>
            {(['all', 'present', 'absent', 'tracked'] as const).map(f => (
              <button
                key={f}
                type="button"
                onClick={() => setStatusFilter(f)}
                className={`px-2.5 py-1 text-xs font-semibold rounded-md transition-all ${
                  statusFilter === f
                    ? 'bg-white text-blue-700 shadow-2xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {f.charAt(0).toUpperCase() + f.slice(1)}
              </button>
            ))}
          </div>
        </div>

        {/* Full-Width Attendance Table */}
        <div className="border border-slate-200 rounded-xl overflow-hidden shadow-2xs">
          <div className="max-h-[460px] overflow-y-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead className="bg-slate-50/90 border-b border-slate-200 text-slate-600 font-bold sticky top-0 z-10 backdrop-blur-sm">
                <tr>
                  <th className="py-3 px-4 w-12 text-center">Present</th>
                  <th className="py-3 px-4">Student Name</th>
                  <th className="py-3 px-4">Roll Number</th>
                  <th className="py-3 px-4">Verification</th>
                  <th className="py-3 px-4">Camera Track</th>
                  <th className="py-3 px-4 text-center">Head Turns</th>
                  <th className="py-3 px-4 text-center">Hand Raises</th>
                  <th className="py-3 px-4 text-right">Quick Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-medium text-slate-700">
                {filteredRoster.map(stu => {
                  const hasTrack = Boolean(stu.anonymous_track_id)
                  const isCurrentAction = actionInProgress === stu.student_id

                  return (
                    <tr
                      key={stu.student_id}
                      className={`hover:bg-slate-50/80 transition-colors ${
                        stu.is_present ? 'bg-white' : 'bg-slate-50/40 text-slate-400'
                      }`}
                    >
                      {/* Checkbox Present */}
                      <td className="py-3 px-4 text-center">
                        <input
                          type="checkbox"
                          checked={stu.is_present}
                          onChange={() => handleToggleAttendance(stu)}
                          className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500 cursor-pointer"
                          title={stu.is_present ? 'Mark Absent' : 'Mark Present'}
                        />
                      </td>

                      {/* Student Name & Avatar */}
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2.5">
                          <StudentAvatar
                            name={stu.name}
                            photoUrl={stu.photo_url || `/api/dataset/photos/${stu.student_id}/frontal.jpg`}
                            size="sm"
                            showStatusDot={hasTrack}
                            statusDotColor={stu.verification_status === 'VERIFIED' ? 'emerald' : 'amber'}
                          />
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedProfileId(stu.student_id)
                              setProfileModalTab('profile')
                              setShowProfileModal(true)
                            }}
                            className="font-bold text-slate-900 hover:text-blue-600 hover:underline text-left"
                            title="Click to view and edit student profile"
                          >
                            {stu.name}
                          </button>
                        </div>
                      </td>

                      {/* Roll Number */}
                      <td className="py-3 px-4 font-mono font-semibold text-slate-600">
                        {stu.roll_no}
                      </td>

                      {/* Verification Badge (5 Standard States) */}
                      <td className="py-3 px-4">
                        <Badge
                          className={`text-[10px] font-bold px-2 py-0.5 border ${
                            stu.verification_status === 'VERIFIED'
                              ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                              : stu.verification_status === 'ASSOCIATION_REQUIRES_TEACHER_REVIEW'
                              ? 'bg-purple-50 text-purple-700 border-purple-200'
                              : stu.verification_status === 'MANUAL_OVERRIDE'
                              ? 'bg-blue-50 text-blue-700 border-blue-200'
                              : 'bg-slate-50 text-slate-500 border-slate-200'
                          }`}
                        >
                          {stu.verification_status === 'VERIFIED'
                            ? (stu.verification_method === 'FACE_RECOGNITION' || stu.verification_method === 'FACE'
                                ? 'FACE VERIFIED (AUTO)'
                                : stu.verification_method === 'QR'
                                ? 'QR VERIFIED'
                                : stu.verification_method === 'TEACHER'
                                ? 'TEACHER VERIFIED'
                                : 'IDENTITY VERIFIED')
                            : stu.verification_status === 'ASSOCIATION_REQUIRES_TEACHER_REVIEW'
                            ? 'NEEDS TEACHER REVIEW'
                            : (stu.verification_status || 'NOT IDENTIFIED')}
                        </Badge>
                      </td>

                      {/* Camera Track Link */}
                      <td className="py-3 px-4 font-mono text-[11px]">
                        {stu.anonymous_track_id ? (
                          <span className="inline-flex items-center gap-1 text-blue-700 font-semibold bg-blue-50 px-2 py-0.5 rounded border border-blue-200">
                            <Camera className="h-3 w-3 text-blue-500" />
                            <span>{stu.anonymous_track_id}</span>
                          </span>
                        ) : (
                          <span className="text-slate-400 italic">Not in frame</span>
                        )}
                      </td>

                      {/* Head Turns */}
                      <td className="py-3 px-4 text-center font-mono text-slate-600">
                        {stu.left_turns_count + stu.right_turns_count}
                      </td>

                      {/* Hand Raises */}
                      <td className="py-3 px-4 text-center font-mono text-slate-600">
                        {stu.hand_raise_count} ({stu.hand_raise_duration_sec.toFixed(0)}s)
                      </td>

                      {/* DYNAMIC QUICK ACTION BUTTON */}
                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          {hasTrack ? (
                            <Button
                              variant="ghost"
                              size="sm"
                              disabled={isCurrentAction}
                              onClick={() => setUnlinkingStudent(stu)}
                              className="text-[10px] h-6 px-1.5 text-rose-600 hover:text-rose-800 hover:bg-rose-50 border border-rose-200"
                              title="Unlink camera track"
                            >
                              <Unlink className="h-3 w-3 mr-0.5" />
                              <span>UNLINK</span>
                            </Button>
                          ) : unassignedTracks.length > 0 ? (
                            <Button
                              variant="outline"
                              size="sm"
                              disabled={isCurrentAction}
                              onClick={() => {
                                setVerifyingStudent(stu)
                                setSelectedVerifyTrack(unassignedTracks[0] || '')
                              }}
                              className="text-[10px] h-6 px-1.5 text-slate-600 hover:text-slate-900 border-dashed border-slate-300 gap-1 font-medium"
                              title="Manual Override / Fallback Link"
                            >
                              <ShieldCheck className="h-3 w-3 text-slate-400" />
                              <span>MANUAL LINK</span>
                            </Button>
                          ) : (
                            <span className="text-[10px] font-medium text-slate-400 bg-slate-50 px-1.5 py-0.5 rounded border border-slate-200/60">
                              AUTO-DETECTING
                            </span>
                          )}

                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              setSelectedProfileId(stu.student_id)
                              setProfileModalTab('rescan')
                              setShowProfileModal(true)
                            }}
                            className="text-[10px] h-6 px-1.5 text-slate-700 hover:text-blue-700 gap-1 border-slate-200"
                            title="Rescan student reference photographs"
                          >
                            <Camera className="h-3 w-3 text-slate-500" />
                            <span>RESCAN</span>
                          </Button>

                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => {
                              setSelectedProfileId(stu.student_id)
                              setProfileModalTab('profile')
                              setShowProfileModal(true)
                            }}
                            className="text-[10px] h-6 px-1.5 text-slate-600 hover:text-slate-900"
                            title="View Profile"
                          >
                            Profile
                          </Button>
                        </div>
                      </td>
                    </tr>
                  )
                })}

                {filteredRoster.length === 0 && (
                  <tr>
                    <td colSpan={8} className="py-12 text-center text-slate-400">
                      No students found matching current filters.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </CardContent>

      {/* Registration Modal */}
      <StudentRegistrationModal
        isOpen={showRegistrationModal}
        onClose={() => setShowRegistrationModal(false)}
        sessionId={sessionId}
        unassignedTracks={unassignedTracks}
        onSuccess={newStudent => {
          setNotificationMsg({
            text: `Student '${newStudent.name}' (Roll: ${newStudent.roll_no}) registered and verified!`,
            success: true,
          })
          fetchData()
        }}
      />

      {/* Profile Modal */}
      <StudentProfileModal
        studentId={selectedProfileId}
        isOpen={showProfileModal}
        initialTab={profileModalTab}
        onClose={() => {
          setShowProfileModal(false)
          setSelectedProfileId(null)
        }}
        onUpdate={fetchData}
      />

      {/* Verify Identity Modal */}
      {verifyingStudent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-200 space-y-4 animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-center gap-3">
              <div className="p-2.5 bg-blue-50 text-blue-600 rounded-xl">
                <ShieldCheck className="h-6 w-6" />
              </div>
              <div>
                <h3 className="font-bold text-slate-900 text-base">Manual Identity Override / Fallback Link</h3>
                <p className="text-xs text-slate-500">Optional teacher override when automatic face recognition is uncertain</p>
              </div>
            </div>

            <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 flex items-center gap-3">
              <StudentAvatar
                name={verifyingStudent.name}
                photoUrl={verifyingStudent.photo_url || `/api/dataset/photos/${verifyingStudent.student_id}/frontal.jpg`}
                size="md"
              />
              <div>
                <p className="font-bold text-slate-900 text-sm">{verifyingStudent.name}</p>
                <p className="text-xs text-slate-600 font-mono">
                  Roll No: <span className="font-bold">{verifyingStudent.roll_no}</span> • ID: {verifyingStudent.student_id}
                </p>
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-700 block">
                Select Active Camera Track to Associate:
              </label>
              <select
                value={selectedVerifyTrack}
                onChange={e => setSelectedVerifyTrack(e.target.value)}
                className="w-full text-xs font-mono font-bold px-3 py-2 rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-blue-500 shadow-2xs"
              >
                {unassignedTracks.map(t => (
                  <option key={t} value={t}>
                    {t.toUpperCase()} (Available unassigned track)
                  </option>
                ))}
              </select>
              <p className="text-[11px] text-slate-400">
                Associating will mark attendance as PRESENT and set status to VERIFIED.
              </p>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setVerifyingStudent(null)}
                className="text-xs"
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={async () => {
                  if (!verifyingStudent || !selectedVerifyTrack) return
                  setActionInProgress(verifyingStudent.student_id)
                  try {
                    const res = await api.associateStudentTrack(
                      verifyingStudent.student_id,
                      selectedVerifyTrack,
                      sessionId
                    )
                    if (res.success) {
                      setNotificationMsg({
                        text: `Successfully verified and linked ${verifyingStudent.name} to ${selectedVerifyTrack}.`,
                        success: true,
                      })
                      setVerifyingStudent(null)
                      await fetchData()
                    } else {
                      setNotificationMsg({
                        text: `Failed: ${res.message}`,
                        success: false,
                      })
                    }
                  } catch (err: any) {
                    setNotificationMsg({
                      text: `Failed to associate: ${err.message || 'Server error'}`,
                      success: false,
                    })
                  } finally {
                    setActionInProgress(null)
                  }
                }}
                className="text-xs bg-blue-600 hover:bg-blue-700 text-white font-bold"
              >
                Confirm Verification
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Unlink Confirmation Modal */}
      {unlinkingStudent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl max-w-sm w-full p-6 shadow-2xl border border-slate-200 space-y-4 animate-in fade-in zoom-in-95 duration-150">
            <div className="flex items-center gap-3">
              <div className="p-2.5 bg-rose-50 text-rose-600 rounded-xl">
                <AlertTriangle className="h-6 w-6" />
              </div>
              <div>
                <h3 className="font-bold text-slate-900 text-base">Unlink Camera Track</h3>
                <p className="text-xs text-slate-500">Release active track assignment</p>
              </div>
            </div>

            <p className="text-xs text-slate-600">
              Are you sure you want to unlink track <span className="font-mono font-bold text-slate-900">[{unlinkingStudent.anonymous_track_id}]</span> from <span className="font-bold text-slate-900">{unlinkingStudent.name}</span>? The student attendance will be preserved.
            </p>

            <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setUnlinkingStudent(null)}
                className="text-xs"
              >
                Cancel
              </Button>
              <Button
                variant="danger"
                size="sm"
                onClick={async () => {
                  const target = unlinkingStudent
                  setUnlinkingStudent(null)
                  await handleUnlinkTrack(target)
                }}
                className="text-xs bg-rose-600 hover:bg-rose-700 text-white font-bold"
              >
                Unlink Track
              </Button>
            </div>
          </div>
        </div>
      )}
    </Card>
  )
}
