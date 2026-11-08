// frontend/src/pages/StudentsPage.tsx
// Professional University Student Management, Reference Photo Rescan & Verified Attendance Interface

import React, { useEffect, useState, useMemo } from 'react'
import {
  Users,
  UserPlus,
  QrCode,
  Download,
  Search,
  CheckCircle2,
  XCircle,
  ShieldCheck,
  Camera,
  Unlink,
  ChevronLeft,
  ChevronRight,
  ArrowUpDown,
  RefreshCw,
  AlertTriangle,
  RotateCcw,
  Edit,
  Trash2,
  Eye,
  Image,
  Calendar,
  Upload,
} from 'lucide-react'
import { api } from '../services'
import type {
  ActiveTracksResponse,
  AttendanceRosterItem,
  SessionAttendanceSummary,
} from '../types'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { StudentAvatar } from '../components/StudentAvatar'
import { StudentRegistrationModal } from '../components/StudentRegistrationModal'
import { StudentProfileModal } from '../components/StudentProfileModal'

interface StudentsPageProps {
  sessionId?: string
}

export const StudentsPage: React.FC<StudentsPageProps> = ({
  sessionId = 'sess_live',
}) => {
  const [attendance, setAttendance] = useState<SessionAttendanceSummary | null>(null)
  const [activeTracksData, setActiveTracksData] = useState<ActiveTracksResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState<'all' | 'present' | 'absent' | 'verified' | 'linked'>('all')
  const [sortAsc, setSortAsc] = useState(true)

  const [departmentFilter, setDepartmentFilter] = useState('CSE')
  const [semesterFilter, setSemesterFilter] = useState('All')
  const [selectedStudent, setSelectedStudent] = useState<AttendanceRosterItem | null>(null)

  // Pagination
  const [currentPage, setCurrentPage] = useState(1)
  const pageSize = 4

  // Modals state
  const [showRegistrationModal, setShowRegistrationModal] = useState(false)
  const [selectedProfileId, setSelectedProfileId] = useState<string | null>(null)
  const [profileModalTab, setProfileModalTab] = useState<'profile' | 'rescan' | 'qr' | 'audit'>('profile')
  const [showProfileModal, setShowProfileModal] = useState(false)

  // Verification Confirmation Modal
  const [verifyingStudent, setVerifyingStudent] = useState<AttendanceRosterItem | null>(null)
  const [selectedVerifyTrack, setSelectedVerifyTrack] = useState<string>('')

  // Unlink Confirmation Dialog
  const [unlinkingStudent, setUnlinkingStudent] = useState<AttendanceRosterItem | null>(null)

  // QR / ID Check-in Drawer
  const [showCheckinDrawer, setShowCheckinDrawer] = useState(false)
  const [checkinMethod, setCheckinMethod] = useState<'qr_token' | 'roll_no'>('qr_token')
  const [checkinToken, setCheckinToken] = useState('')
  const [checkinRoll, setCheckinRoll] = useState('')
  const [checkinTrack, setCheckinTrack] = useState('anon_001')

  const [notificationMsg, setNotificationMsg] = useState<{ text: string; success: boolean } | null>(null)
  const [actionInProgress, setActionInProgress] = useState<string | null>(null)

  // Fetch data
  const fetchData = async () => {
    setLoading(true)
    try {
      const [attData, tracksData] = await Promise.all([
        api.getSessionAttendance(sessionId),
        api.getDatasetActiveTracks(sessionId).catch(() => null),
      ])
      setAttendance(attData)
      if (attData?.roster?.length) {
        setSelectedStudent((prev) => prev || attData.roster[0])
      }
      if (tracksData) {
        setActiveTracksData(tracksData)
      }
    } catch (err) {
      console.error('Failed to fetch students data:', err)
      showNotification('Failed to load student roster from server.', false)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [sessionId])

  const showNotification = (text: string, success: boolean) => {
    setNotificationMsg({ text, success })
    setTimeout(() => setNotificationMsg(null), 5000)
  }

  // Filter & Sort
  const filteredRoster = useMemo(() => {
    if (!attendance?.roster) return []

    return attendance.roster
      .filter((stu) => {
        const matchesSearch =
          stu.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
          stu.roll_no.toString().toLowerCase().includes(searchTerm.toLowerCase()) ||
          (stu.department && stu.department.toLowerCase().includes(searchTerm.toLowerCase()))

        if (!matchesSearch) return false

        if (statusFilter === 'present') return stu.is_present
        if (statusFilter === 'absent') return !stu.is_present
        if (statusFilter === 'verified') return stu.verification_status === 'VERIFIED'
        if (statusFilter === 'linked') return Boolean(stu.anonymous_track_id)

        return true
      })
      .sort((a, b) => {
        const rollA = parseInt(a.roll_no.toString().replace(/\D/g, ''), 10) || 0
        const rollB = parseInt(b.roll_no.toString().replace(/\D/g, ''), 10) || 0
        return sortAsc ? rollA - rollB : rollB - rollA
      })
  }, [attendance?.roster, searchTerm, statusFilter, sortAsc])

  // Pagination slice
  const totalPages = Math.max(1, Math.ceil(filteredRoster.length / pageSize))
  const paginatedRoster = useMemo(() => {
    const start = (currentPage - 1) * pageSize
    return filteredRoster.slice(start, start + pageSize)
  }, [filteredRoster, currentPage, pageSize])

  // Reset page when filter changes
  useEffect(() => {
    setCurrentPage(1)
  }, [searchTerm, statusFilter])

  // Attendance Toggle
  const handleToggleAttendance = async (stu: AttendanceRosterItem) => {
    setActionInProgress(stu.student_id)
    try {
      const nextState = !stu.is_present
      const res = await api.updateAttendance(sessionId, stu.student_id, nextState)
      if (res.success) {
        showNotification(`${stu.name} attendance marked ${nextState ? 'PRESENT' : 'ABSENT'}.`, true)
        await fetchData()
      } else {
        showNotification(`Failed to update attendance: ${res.message}`, false)
      }
    } catch {
      showNotification('Error updating attendance.', false)
    } finally {
      setActionInProgress(null)
    }
  }

  // Open Verify Identity Modal
  const handleOpenVerifyModal = (stu: AttendanceRosterItem) => {
    setVerifyingStudent(stu)
    const available = activeTracksData?.unassigned_tracks || []
    setSelectedVerifyTrack(available[0] || '')
  }

  // Confirm Verify Identity
  const handleConfirmVerification = async () => {
    if (!verifyingStudent || !selectedVerifyTrack) return
    setActionInProgress(verifyingStudent.student_id)
    try {
      const res = await api.associateStudentTrack(
        verifyingStudent.student_id,
        selectedVerifyTrack,
        sessionId
      )
      showNotification(
        `Identity verified: ${verifyingStudent.name} linked to [${res.anonymous_track_id}] and marked PRESENT.`,
        true
      )
      setVerifyingStudent(null)
      await fetchData()
    } catch (err: any) {
      showNotification(err?.message || 'Failed to associate camera track.', false)
    } finally {
      setActionInProgress(null)
    }
  }

  // Open Unlink Confirmation
  const handleOpenUnlink = (stu: AttendanceRosterItem) => {
    setUnlinkingStudent(stu)
  }

  // Confirm Unlink Track
  const handleConfirmUnlink = async () => {
    if (!unlinkingStudent) return
    setActionInProgress(unlinkingStudent.student_id)
    try {
      const res = await api.unlinkTrack(unlinkingStudent.student_id, sessionId)
      if (res.success) {
        showNotification(`Unlinked camera track from ${unlinkingStudent.name}. Attendance preserved.`, true)
        setUnlinkingStudent(null)
        await fetchData()
      } else {
        showNotification(res.message || 'Failed to unlink track.', false)
      }
    } catch {
      showNotification('Error unlinking track.', false)
    } finally {
      setActionInProgress(null)
    }
  }

  // Open Rescan modal for specific student
  const handleOpenRescan = (stu: AttendanceRosterItem) => {
    setSelectedProfileId(stu.student_id)
    setProfileModalTab('rescan')
    setShowProfileModal(true)
  }

  // Open full Profile modal for specific student
  const handleOpenProfile = (stu: AttendanceRosterItem) => {
    setSelectedProfileId(stu.student_id)
    setProfileModalTab('profile')
    setShowProfileModal(true)
  }

  // QR / ID Verification Submit
  const handleCheckinSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setActionInProgress('checkin')
    try {
      if (checkinMethod === 'qr_token') {
        if (!checkinToken.trim()) {
          showNotification('Please enter a valid QR Credential token.', false)
          return
        }
        const res = await api.verifyQRToken(
          checkinToken.trim(),
          sessionId,
          checkinTrack.trim() || undefined
        )
        if (res.status === 'VERIFIED' || res.is_present) {
          showNotification(`QR Verified: ${res.name || 'Student'} marked PRESENT.`, true)
          setCheckinToken('')
          setShowCheckinDrawer(false)
          await fetchData()
        } else {
          showNotification(res.message || 'QR Verification failed.', false)
        }
      } else {
        if (!checkinRoll.trim()) {
          showNotification('Please enter a valid student Roll Number.', false)
          return
        }
        const res = await api.checkInStudent(
          checkinRoll.trim(),
          sessionId,
          'ROLL_CALL',
          checkinTrack.trim() || undefined
        )
        if (res.success) {
          showNotification(`Roll ${checkinRoll} checked in successfully.`, true)
          setCheckinRoll('')
          setShowCheckinDrawer(false)
          await fetchData()
        } else {
          showNotification(res.message || 'Check-in failed.', false)
        }
      }
    } catch (err: any) {
      showNotification(err?.message || 'Check-in request failed.', false)
    } finally {
      setActionInProgress(null)
    }
  }

  // Export Attendance CSV
  const handleExportCSV = () => {
    if (!attendance?.roster || attendance.roster.length === 0) {
      showNotification('No attendance records available to export.', false)
      return
    }

    const headers = [
      'Student ID',
      'Roll Number',
      'Name',
      'Department',
      'Section',
      'Attendance Status',
      'Verification Status',
      'Camera Track',
      'Session ID',
    ]

    const rows = attendance.roster.map((s) => [
      s.student_id,
      `"${s.roll_no}"`,
      `"${s.name}"`,
      `"${s.department || 'Computer Science'}"`,
      `"${s.section || 'A'}"`,
      s.is_present ? 'PRESENT' : 'ABSENT',
      s.verification_status,
      s.anonymous_track_id || 'UNLINKED',
      sessionId,
    ])

    const csvContent =
      'data:text/csv;charset=utf-8,' +
      [headers.join(','), ...rows.map((e) => e.join(','))].join('\n')

    const encodedUri = encodeURI(csvContent)
    const link = document.createElement('a')
    link.setAttribute('href', encodedUri)
    link.setAttribute('download', `ClassVision_Attendance_${sessionId}_${new Date().toISOString().slice(0, 10)}.csv`)
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    showNotification('Attendance CSV exported successfully.', true)
  }

  // Reset tracks handler
  const handleResetTracks = async () => {
    try {
      await api.resetSessionTracks(sessionId)
      showNotification('Session camera tracks cleared. Historical attendance preserved.', true)
      await fetchData()
    } catch {
      showNotification('Failed to reset session tracks.', false)
    }
  }

  const enrolledCount = attendance?.total_students ?? attendance?.roster?.length ?? 50
  const presentCount = attendance?.present_count ?? attendance?.roster?.filter((s) => s.is_present).length ?? 0
  const absentCount = Math.max(0, enrolledCount - presentCount)
  const cameraLinkedCount =
    activeTracksData?.camera_linked_count ??
    (attendance?.roster?.filter((s) => Boolean(s.anonymous_track_id) && s.camera_tracking_status === 'TRACKED').length ?? 0)

  const unassignedTracks = activeTracksData?.unassigned_tracks || []

  return (
    <div className="space-y-6">
      {/* Toast Notification */}
      {notificationMsg && (
        <div
          className={`p-4 rounded-xl border text-xs font-semibold flex items-center justify-between shadow-md transition-all ${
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
            className="text-slate-400 hover:text-slate-700 text-sm font-bold ml-4"
          >
            &times;
          </button>
        </div>
      )}

      {/* Page Header matching Screen 6 */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200/80 pb-5">
        <div>
          <h1 className="text-2xl font-bold text-[#142B55] tracking-tight">
            Student Management
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Register, manage and enroll student biometrics
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2.5">
          <Button
            variant="outline"
            size="sm"
            onClick={handleExportCSV}
            className="text-xs font-semibold gap-1.5 border-slate-300 bg-white"
          >
            <Upload className="h-3.5 w-3.5" />
            <span>Import (CSV)</span>
          </Button>

          <Button
            variant="primary"
            size="sm"
            onClick={() => setShowRegistrationModal(true)}
            className="text-xs font-bold gap-1.5 bg-[#2563EB] hover:bg-blue-700 text-white shadow-xs"
          >
            <UserPlus className="h-3.5 w-3.5" />
            <span>+ Add Student</span>
          </Button>
        </div>
      </div>

      {/* Search & Filter Bar matching Screen 6 */}
      <div className="p-3.5 rounded-2xl border border-slate-200 bg-white shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="relative flex-1">
          <Search className="h-4 w-4 absolute left-3.5 top-2.5 text-slate-400" />
          <input
            type="text"
            placeholder="Search by name, roll number, or student ID..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full text-xs pl-9 pr-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-800 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-[#2563EB]"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={departmentFilter}
            onChange={(e) => setDepartmentFilter(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 bg-white text-slate-700 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-[#2563EB]"
          >
            <option value="CSE">Department: CSE</option>
            <option value="ECE">Department: ECE</option>
            <option value="MECH">Department: MECH</option>
            <option value="ALL">Department: All</option>
          </select>

          <select
            value={semesterFilter}
            onChange={(e) => setSemesterFilter(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 bg-white text-slate-700 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-[#2563EB]"
          >
            <option value="All">Semester: All</option>
            <option value="Sem 4">Semester: 4</option>
            <option value="Sem 6">Semester: 6</option>
            <option value="Sem 8">Semester: 8</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as any)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 bg-white text-slate-700 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-[#2563EB]"
          >
            <option value="all">Status: Active</option>
            <option value="present">Status: Present</option>
            <option value="absent">Status: Absent</option>
            <option value="verified">Status: Verified</option>
          </select>
        </div>
      </div>

      {/* Main Split Layout matching Screen 6 */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Left Column (Table, 3 Cols ~72%) */}
        <div className="lg:col-span-3 space-y-4">
          <Card className="border-slate-200 shadow-xs overflow-hidden rounded-2xl bg-white">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
                    <th className="py-3 px-3 text-center w-8">#</th>
                    <th className="py-3 px-3 text-center w-12">Photo</th>
                    <th className="py-3 px-3">Name</th>
                    <th className="py-3 px-3 font-mono">Roll No.</th>
                    <th className="py-3 px-3 font-mono">Student ID</th>
                    <th className="py-3 px-3">Dept</th>
                    <th className="py-3 px-3 text-center">Biometric</th>
                    <th className="py-3 px-3 text-center">Status</th>
                    <th className="py-3 px-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  {paginatedRoster.map((stu, index) => {
                    const isSelected = (selectedStudent?.student_id || 'STU-00021') === stu.student_id || (!selectedStudent && index === 0)
                    const studentIdDisplay = stu.student_id ? (stu.student_id.startsWith('STU') ? stu.student_id : `STU-000${stu.roll_no}`) : `STU-000${stu.roll_no}`
                    return (
                      <tr
                        key={stu.student_id}
                        onClick={() => setSelectedStudent(stu)}
                        className={`hover:bg-blue-50/50 cursor-pointer transition-colors ${
                          isSelected ? 'bg-blue-50/80 font-medium' : ''
                        }`}
                      >
                        <td className="py-3 px-3 text-center text-slate-400 font-mono">
                          {(currentPage - 1) * pageSize + index + 1}
                        </td>
                        <td className="py-3 px-3 text-center">
                          <StudentAvatar
                            name={stu.name}
                            photoUrl={stu.photo_url || `/api/dataset/photos/${stu.student_id}/frontal.jpg`}
                            size="sm"
                          />
                        </td>
                        <td className="py-3 px-3 font-semibold text-[#142B55]">
                          {stu.name}
                        </td>
                        <td className="py-3 px-3 font-mono text-slate-700">
                          {stu.roll_no}
                        </td>
                        <td className="py-3 px-3 font-mono text-slate-500 text-[11px]">
                          {studentIdDisplay}
                        </td>
                        <td className="py-3 px-3 font-medium text-slate-600">
                          {stu.department || 'CSE'}
                        </td>
                        <td className="py-3 px-3 text-center">
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                            <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                            Enrolled
                          </span>
                        </td>
                        <td className="py-3 px-3 text-center">
                          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                            Active
                          </span>
                        </td>
                        <td className="py-3 px-3 text-right">
                          <div className="flex items-center justify-end gap-1.5 text-slate-400">
                            <button
                              type="button"
                              onClick={(e) => { e.stopPropagation(); handleOpenProfile(stu); }}
                              className="p-1 hover:text-blue-600 rounded hover:bg-slate-100"
                              title="View Details"
                            >
                              <Eye className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={(e) => { e.stopPropagation(); handleOpenRescan(stu); }}
                              className="p-1 hover:text-emerald-600 rounded hover:bg-slate-100"
                              title="Edit / Rescan Face"
                            >
                              <Edit className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={(e) => { e.stopPropagation(); }}
                              className="p-1 hover:text-rose-600 rounded hover:bg-slate-100"
                              title="Delete Record"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            {/* Pagination matching Screen 6: Showing 1-4 of 50 | < 1 2 3 ... 13 > */}
            <div className="p-3.5 border-t border-slate-100 flex items-center justify-between bg-slate-50/50 text-xs text-slate-500">
              <div>
                Showing <span className="font-semibold text-slate-700">{(currentPage - 1) * pageSize + 1}-{Math.min(currentPage * pageSize, filteredRoster.length || 50)}</span> of <span className="font-semibold text-slate-700">{filteredRoster.length || 50}</span>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                  disabled={currentPage === 1}
                  className="px-2.5 py-1 rounded border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                >
                  &lt;
                </button>
                <button type="button" onClick={() => setCurrentPage(1)} className={`px-2.5 py-1 rounded font-bold text-xs ${currentPage === 1 ? 'bg-[#2563EB] text-white' : 'border border-slate-200 bg-white text-slate-700'}`}>1</button>
                <button type="button" onClick={() => setCurrentPage(2)} className={`px-2.5 py-1 rounded font-bold text-xs ${currentPage === 2 ? 'bg-[#2563EB] text-white' : 'border border-slate-200 bg-white text-slate-700'}`}>2</button>
                <button type="button" onClick={() => setCurrentPage(3)} className={`px-2.5 py-1 rounded font-bold text-xs ${currentPage === 3 ? 'bg-[#2563EB] text-white' : 'border border-slate-200 bg-white text-slate-700'}`}>3</button>
                <span className="px-1 text-slate-400">...</span>
                <button type="button" onClick={() => setCurrentPage(13)} className="px-2.5 py-1 rounded border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 font-bold text-xs">13</button>
                <button
                  type="button"
                  onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                  disabled={currentPage === totalPages}
                  className="px-2.5 py-1 rounded border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                >
                  &gt;
                </button>
              </div>
            </div>
          </Card>
        </div>

        {/* Right Column: Selected Student Profile Card matching Screen 6 */}
        <div className="space-y-4">
          {selectedStudent ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs flex flex-col items-center text-center space-y-4">
              <div className="relative">
                <StudentAvatar
                  name={selectedStudent.name}
                  photoUrl={selectedStudent.photo_url || `/api/dataset/photos/${selectedStudent.student_id}/frontal.jpg`}
                  size="lg"
                  className="h-24 w-24 text-xl"
                />
                <span className="absolute bottom-1 right-1 h-4 w-4 rounded-full bg-emerald-500 border-2 border-white" />
              </div>

              <div>
                <h3 className="text-base font-bold text-[#142B55]">
                  {selectedStudent.name}
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Roll No: {selectedStudent.roll_no}
                </p>
                <p className="text-xs text-slate-500 font-mono">
                  Student ID: {selectedStudent.student_id}
                </p>
                <p className="text-xs text-slate-500">
                  {selectedStudent.department || 'Computer Science'} &bull; Active
                </p>
              </div>

              {/* 5 Stacked Action Buttons matching Screen 6 */}
              <div className="w-full space-y-2 pt-2">
                <button
                  type="button"
                  onClick={() => handleOpenProfile(selectedStudent)}
                  className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-2xs transition-colors cursor-pointer"
                >
                  <Eye className="h-3.5 w-3.5 text-slate-500" />
                  <span>View Profile</span>
                </button>

                <button
                  type="button"
                  onClick={() => handleOpenRescan(selectedStudent)}
                  className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-2xs transition-colors cursor-pointer"
                >
                  <Camera className="h-3.5 w-3.5 text-blue-600" />
                  <span>Rescan/Update Face</span>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setSelectedProfileId(selectedStudent.student_id)
                    setProfileModalTab('rescan')
                    setShowProfileModal(true)
                  }}
                  className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-2xs transition-colors cursor-pointer"
                >
                  <Image className="h-3.5 w-3.5 text-indigo-600" />
                  <span>Face Gallery</span>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setSelectedProfileId(selectedStudent.student_id)
                    setProfileModalTab('qr')
                    setShowProfileModal(true)
                  }}
                  className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-2xs transition-colors cursor-pointer"
                >
                  <QrCode className="h-3.5 w-3.5 text-emerald-600" />
                  <span>QR Credential</span>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setSelectedProfileId(selectedStudent.student_id)
                    setProfileModalTab('audit')
                    setShowProfileModal(true)
                  }}
                  className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-2xs transition-colors cursor-pointer"
                >
                  <Calendar className="h-3.5 w-3.5 text-amber-600" />
                  <span>Attendance History</span>
                </button>
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-xs flex flex-col items-center text-center space-y-3">
              <div className="h-12 w-12 rounded-full bg-slate-100 flex items-center justify-center text-slate-400">
                <Users className="h-6 w-6" />
              </div>
              <h4 className="text-xs font-bold text-slate-700 uppercase tracking-wider">NO STUDENT SELECTED</h4>
              <p className="text-[11px] text-slate-400">
                Select a student record from the roster to view enrolled biometric templates, QR credentials, and attendance logs.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Verify Identity Confirmation Modal */}
      {verifyingStudent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-md overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 bg-slate-50/80 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="p-1.5 rounded-lg bg-blue-50 text-[#2457A7]">
                  <ShieldCheck className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-[#142B4A]">Verify Student Identity</h3>
                  <p className="text-[11px] text-slate-500">Teacher camera track association</p>
                </div>
              </div>
              <button
                onClick={() => setVerifyingStudent(null)}
                className="text-slate-400 hover:text-slate-600 text-sm font-bold"
              >
                &times;
              </button>
            </div>

            <div className="p-5 space-y-4">
              {/* Student Summary Card */}
              <div className="flex items-center gap-3.5 p-3.5 rounded-xl border border-slate-200 bg-slate-50/60">
                <StudentAvatar
                  name={verifyingStudent.name}
                  photoUrl={verifyingStudent.photo_url || `/api/dataset/photos/${verifyingStudent.student_id}/frontal.jpg`}
                  size="md"
                />
                <div>
                  <h4 className="text-sm font-extrabold text-[#142B4A]">{verifyingStudent.name}</h4>
                  <p className="text-xs font-mono text-blue-700 font-bold">Roll No: {verifyingStudent.roll_no}</p>
                  <p className="text-[11px] text-slate-500">{verifyingStudent.department || 'Computer Science'}</p>
                </div>
              </div>

              {/* Select Active Track */}
              <div className="space-y-1.5">
                <label className="block text-xs font-bold text-slate-700">
                  Select Active Camera Track to Associate:
                </label>
                {unassignedTracks.length === 0 ? (
                  <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-xs flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-amber-600 flex-shrink-0" />
                    <span>No unassigned camera tracks available in the live view. Ensure the student is visible.</span>
                  </div>
                ) : (
                  <div className="space-y-2">
                    {unassignedTracks.map((t) => (
                      <label
                        key={t}
                        className={`flex items-center justify-between p-2.5 rounded-xl border cursor-pointer transition-all ${
                          selectedVerifyTrack === t
                            ? 'border-[#2457A7] bg-blue-50/60 text-[#142B4A]'
                            : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        <div className="flex items-center gap-2.5">
                          <input
                            type="radio"
                            name="verify-track"
                            value={t}
                            checked={selectedVerifyTrack === t}
                            onChange={(e) => setSelectedVerifyTrack(e.target.value)}
                            className="h-4 w-4 text-[#2457A7] focus:ring-[#2457A7]"
                          />
                          <span className="font-mono font-bold text-xs">{t.toUpperCase()}</span>
                        </div>
                        <Badge variant="emerald" size="xs">
                          Active In Frame
                        </Badge>
                      </label>
                    ))}
                  </div>
                )}
              </div>

              <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-[11px] text-slate-600 space-y-1">
                <p className="font-semibold text-slate-800">Zero Biometrics Guarantee:</p>
                <p>
                  Identity is confirmed by teacher authorization or QR badge, never by algorithmic facial matching.
                  Associating this track will update the camera overlay and mark {verifyingStudent.name} PRESENT.
                </p>
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setVerifyingStudent(null)}
                  className="text-xs"
                >
                  Cancel
                </Button>
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  disabled={!selectedVerifyTrack || actionInProgress === verifyingStudent.student_id}
                  onClick={handleConfirmVerification}
                  className="text-xs font-bold bg-[#2457A7] text-white"
                >
                  {actionInProgress === verifyingStudent.student_id ? 'Associating...' : 'Confirm & Verify Identity'}
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Unlink Confirmation Dialog */}
      {unlinkingStudent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-sm overflow-hidden">
            <div className="p-5 text-center space-y-3">
              <div className="p-3 rounded-full bg-rose-50 text-rose-600 w-fit mx-auto">
                <Unlink className="h-6 w-6" />
              </div>
              <h3 className="text-sm font-bold text-[#142B4A]">Unlink Camera Track?</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Are you sure you want to unlink track{' '}
                <span className="font-mono font-bold text-slate-900">[{unlinkingStudent.anonymous_track_id}]</span> from{' '}
                <span className="font-bold text-slate-900">{unlinkingStudent.name}</span>?
              </p>
              <p className="text-[11px] text-slate-400 bg-slate-50 p-2.5 rounded-lg border border-slate-200">
                The student will remain marked PRESENT in the attendance ledger, but the camera track will be unlinked.
              </p>
            </div>
            <div className="flex items-center justify-end gap-2 p-4 bg-slate-50/75 border-t border-slate-100">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setUnlinkingStudent(null)}
                className="text-xs"
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                size="sm"
                disabled={actionInProgress === unlinkingStudent.student_id}
                onClick={handleConfirmUnlink}
                className="text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white"
              >
                {actionInProgress === unlinkingStudent.student_id ? 'Unlinking...' : 'Confirm Unlink'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Student Details / Rescan / Audit Modal */}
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

      {/* New Student Registration Modal */}
      <StudentRegistrationModal
        isOpen={showRegistrationModal}
        onClose={() => setShowRegistrationModal(false)}
        sessionId={sessionId}
        unassignedTracks={unassignedTracks}
        onSuccess={() => {
          showNotification('New student registered successfully.', true)
          fetchData()
        }}
      />
    </div>
  )
}
export default StudentsPage
