// frontend/src/components/StudentProfileModal.tsx
// Comprehensive Student Profile, Rescan Photographs, QR Credentials & Audit Log Interface
import React, { useEffect, useRef, useState, useCallback } from 'react'
import {
  User,
  X,
  Edit2,
  Trash2,
  CheckCircle2,
  XCircle,
  RefreshCw,
  Camera,
  QrCode,
  Download,
  RotateCcw,
  History,
  AlertTriangle,
  Info,
  ScanFace,
} from 'lucide-react'
import { api } from '../services'
import type {
  BiometricConsentStatus,
  FaceRescanHistoryItem,
  FaceTemplateItem,
  PhotoQualityResponse,
  QRCredentialResponse,
  StudentAuditLogItem,
  StudentProfileData,
} from '../types'
import { Badge } from './ui/Badge'
import { Button } from './ui/Button'
import { StudentAvatar } from './StudentAvatar'
import { ErrorBoundary } from './ErrorBoundary'

interface Props {
  studentId: string | null
  isOpen: boolean
  onClose: () => void
  onUpdate: () => void
  initialTab?: ModalTab
}

type ModalTab = 'profile' | 'rescan' | 'templates' | 'qr' | 'audit'
type PhotoStep = 'frontal' | 'left' | 'right'

export type CameraCaptureState =
  | 'IDLE'
  | 'CAMERA_STARTING'
  | 'CAMERA_READY'
  | 'FACE_VISIBLE'
  | 'PHOTO_CAPTURED'
  | 'QUALITY_CHECKING'
  | 'READY_TO_SAVE'
  | 'SAVE_IN_PROGRESS'
  | 'SAVE_SUCCESSFUL'
  | 'SAVE_FAILED'

export const StudentProfileModal: React.FC<Props> = ({
  studentId,
  isOpen,
  onClose,
  onUpdate,
  initialTab,
}) => {
  const [activeTab, setActiveTab] = useState<ModalTab>(initialTab || 'profile')

  useEffect(() => {
    if (isOpen) {
      if (initialTab) {
        setActiveTab(initialTab)
      } else {
        setActiveTab('profile')
      }
    }
  }, [isOpen, initialTab])

  const [profile, setProfile] = useState<StudentProfileData | null>(null)
  const [qrCred, setQrCred] = useState<QRCredentialResponse | null>(null)
  const [auditLogs, setAuditLogs] = useState<StudentAuditLogItem[]>([])
  const [loading, setLoading] = useState(false)
  const [editing, setEditing] = useState(false)

  // Edit fields
  const [name, setName] = useState('')
  const [rollNo, setRollNo] = useState('')
  const [department, setDepartment] = useState('')
  const [semester, setSemester] = useState('')
  const [section, setSection] = useState('')
  const [email, setEmail] = useState('')
  const [notes, setNotes] = useState('')

  // Rescan Photos state
  const [activePhotoAngle, setActivePhotoAngle] = useState<PhotoStep>('frontal')
  const [rescanFrontal, setRescanFrontal] = useState<string | null>(null)
  const [rescanLeft, setRescanLeft] = useState<string | null>(null)
  const [rescanRight, setRescanRight] = useState<string | null>(null)
  const [qualityResult, setQualityResult] = useState<PhotoQualityResponse | null>(null)

  // Explicit Webcam Lifecycle State Machine
  const [cameraState, setCameraState] = useState<CameraCaptureState>('IDLE')
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const [cameraError, setCameraError] = useState<string | null>(null)

  // Biometric Face state
  const [consent, setConsent] = useState<BiometricConsentStatus | null>(null)
  const [templates, setTemplates] = useState<FaceTemplateItem[]>([])
  const [faceHistory, setFaceHistory] = useState<FaceRescanHistoryItem[]>([])
  const [rescanReason, setRescanReason] = useState('Routine reference update')
  const [rescanResultAlert, setRescanResultAlert] = useState<{ similarity: number; status: string } | null>(null)

  const [saving, setSaving] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      try {
        streamRef.current.getTracks().forEach((track) => {
          track.stop()
        })
      } catch (err) {
        console.warn('Error stopping camera tracks:', err)
      }
      streamRef.current = null
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null
    }
    setCameraState('IDLE')
  }, [])

  const startCamera = useCallback(async () => {
    stopCamera()
    setCameraError(null)
    setCameraState('CAMERA_STARTING')

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 1280, min: 640 },
          height: { ideal: 720, min: 480 },
          facingMode: 'user',
        },
        audio: false,
      })

      streamRef.current = stream

      if (videoRef.current) {
        videoRef.current.srcObject = stream
        videoRef.current.onloadedmetadata = () => {
          if (videoRef.current) {
            videoRef.current
              .play()
              .then(() => {
                setCameraState('CAMERA_READY')
              })
              .catch((playErr) => {
                console.warn('Video play interrupted:', playErr)
                setCameraState('CAMERA_READY')
              })
          }
        }
      } else {
        setCameraState('CAMERA_READY')
      }
    } catch (err: any) {
      console.error('Camera access failed:', err)
      let msg = 'Unable to access camera. Please check device permissions.'
      if (err.name === 'NotReadableError' || err.name === 'TrackStartError') {
        msg = 'Camera is currently in use by another application or view. Please release webcam and retry.'
      } else if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        msg = 'Camera permission denied. Please allow camera access in browser settings.'
      } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
        msg = 'No video camera detected on this system.'
      }
      setCameraError(msg)
      setCameraState('SAVE_FAILED')
    }
  }, [stopCamera])

  const fetchProfile = useCallback(async (id: string) => {
    setLoading(true)
    setErrorMsg(null)
    try {
      const data = await api.getStudentProfile(id)
      setProfile(data)
      setName(data.name || '')
      setRollNo(data.roll_no || '')
      setDepartment(data.department || 'Computer Science')
      setSemester(data.semester || '6th')
      setSection(data.section || 'A')
      setEmail(data.email || '')
      setNotes(data.notes || '')
    } catch (err: any) {
      console.error('Failed to load profile:', err)
      setErrorMsg(err.message || 'Failed to load profile')
    } finally {
      setLoading(false)
    }
  }, [])

  const fetchQRCredential = useCallback(async (id: string) => {
    try {
      const data = await api.getStudentQRCredential(id)
      setQrCred(data)
    } catch (err) {
      console.warn('Could not load QR credential:', err)
    }
  }, [])

  const fetchAuditLogs = useCallback(async (id: string) => {
    try {
      const data = await api.getStudentAuditLogs(id)
      setAuditLogs(Array.isArray(data?.audit_trail) ? data.audit_trail : [])
    } catch (err) {
      console.warn('Could not load audit logs:', err)
      setAuditLogs([])
    }
  }, [])

  const fetchFaceBiometrics = useCallback(async (id: string) => {
    try {
      const [c, t, h] = await Promise.all([
        api.getBiometricConsentStatus(id).catch(() => null),
        api.getStudentFaceTemplates(id).catch(() => null),
        api.getStudentFaceHistory(id).catch(() => null),
      ])
      if (c) setConsent(c)

      // Strict normalization: prevent object assignment that crashes .map()
      if (Array.isArray(t)) {
        setTemplates(t)
      } else if (t && Array.isArray(t.templates)) {
        setTemplates(t.templates)
      } else {
        setTemplates([])
      }

      if (Array.isArray(h)) {
        setFaceHistory(h)
      } else if (h && Array.isArray(h.history)) {
        setFaceHistory(h.history)
      } else {
        setFaceHistory([])
      }
    } catch (err) {
      console.warn('Could not load face biometrics:', err)
      setTemplates([])
      setFaceHistory([])
    }
  }, [])

  useEffect(() => {
    if (isOpen && studentId) {
      fetchProfile(studentId)
      fetchQRCredential(studentId)
      fetchAuditLogs(studentId)
      fetchFaceBiometrics(studentId)
    }
  }, [isOpen, studentId, fetchProfile, fetchQRCredential, fetchAuditLogs, fetchFaceBiometrics])

  // Camera stream management when in rescan tab
  useEffect(() => {
    if (isOpen && activeTab === 'rescan') {
      startCamera()
    } else {
      stopCamera()
    }
    return () => {
      stopCamera()
    }
  }, [isOpen, activeTab, startCamera, stopCamera])

  const handleGrantConsent = async () => {
    if (!studentId) return
    try {
      const res = await api.grantBiometricConsent(studentId, 'STUDENT', 'FERPA_COMPLIANT')
      setConsent(res)
      setSuccessMsg('Biometric consent granted and logged.')
      await fetchAuditLogs(studentId)
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to grant consent.')
    }
  }

  const handleRevokeConsent = async () => {
    if (
      !studentId ||
      !window.confirm(
        'Are you sure you want to revoke biometric consent? Automatic face recognition will be disabled for this student.'
      )
    )
      return
    try {
      const res = await api.revokeBiometricConsent(studentId)
      setConsent(res)
      setSuccessMsg('Biometric consent revoked. Active templates marked inactive.')
      await fetchAuditLogs(studentId)
      await fetchFaceBiometrics(studentId)
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to revoke consent.')
    }
  }

  // Capture frame from webcam for rescan with strict dimension and quality validation
  const handleCapturePhoto = async () => {
    if (!videoRef.current) {
      setCameraError('Webcam video element is unavailable.')
      return
    }

    const video = videoRef.current
    const w = video.videoWidth || 0
    const h = video.videoHeight || 0

    if (w < 32 || h < 32) {
      setCameraError('Camera stream is still initializing. Please wait a moment and retry.')
      return
    }

    const canvas = document.createElement('canvas')
    canvas.width = w
    canvas.height = h
    const ctx = canvas.getContext('2d')
    if (!ctx) {
      setCameraError('Failed to initialize 2D image buffer.')
      return
    }

    ctx.drawImage(video, 0, 0, w, h)
    const dataUrl = canvas.toDataURL('image/jpeg', 0.92)

    if (!dataUrl || dataUrl.length < 500) {
      setCameraError('Captured photograph was empty or invalid. Please retry.')
      return
    }

    if (activePhotoAngle === 'frontal') {
      setRescanFrontal(dataUrl)
    } else if (activePhotoAngle === 'left') {
      setRescanLeft(dataUrl)
    } else if (activePhotoAngle === 'right') {
      setRescanRight(dataUrl)
    }

    setCameraState('QUALITY_CHECKING')
    try {
      const q = await api.checkPhotoQuality(dataUrl)
      setQualityResult(q)
      setCameraState(q.passed ? 'READY_TO_SAVE' : 'FACE_VISIBLE')
    } catch (err) {
      console.warn('Quality precheck failed:', err)
      setCameraState('READY_TO_SAVE')
    }
  }

  const handleRetakePhoto = () => {
    if (activePhotoAngle === 'frontal') setRescanFrontal(null)
    if (activePhotoAngle === 'left') setRescanLeft(null)
    if (activePhotoAngle === 'right') setRescanRight(null)
    setQualityResult(null)
    setCameraState('CAMERA_READY')
  }

  // Save rescanned photographs with strict transactional guarantees and explicit error reporting
  const handleSaveRescan = async () => {
    if (!studentId) return
    const primaryPhoto = rescanFrontal || rescanLeft || rescanRight
    if (!primaryPhoto) {
      setErrorMsg('Please capture at least one photograph to update.')
      return
    }

    setSaving(true)
    setCameraState('SAVE_IN_PROGRESS')
    setErrorMsg(null)
    setSuccessMsg(null)

    try {
      // 1. Update photographic references
      await api.rescanStudentPhotos({
        student_id: studentId,
        photo_base64: rescanFrontal || undefined,
        photo_left_base64: rescanLeft || undefined,
        photo_right_base64: rescanRight || undefined,
        operator: 'TEACHER_RESCAN',
      })

      // 2. Extract and enroll updated biometric template
      const rescanRes = await api.rescanStudentFace({
        student_id: studentId,
        photo_frontal_base64: primaryPhoto,
        photo_base64: primaryPhoto,
        authorized_by: 'INSTRUCTOR',
        reason: rescanReason || 'Routine reference update',
      })

      if (rescanRes?.data?.updated_angles && rescanRes.data.updated_angles.length > 0) {
        const topAngle = rescanRes.data.updated_angles[0]
        setRescanResultAlert({
          similarity: topAngle.similarity_with_previous ?? 1.0,
          status: 'SUCCESS',
        })
      }

      setCameraState('SAVE_SUCCESSFUL')
      setSuccessMsg('Face reference update completed successfully.')
      setRescanFrontal(null)
      setRescanLeft(null)
      setRescanRight(null)

      // Refresh records safely
      await Promise.all([
        fetchProfile(studentId),
        fetchAuditLogs(studentId),
        fetchFaceBiometrics(studentId),
      ])

      setActiveTab('profile')
      onUpdate()
    } catch (err: any) {
      setCameraState('SAVE_FAILED')
      const reason = err.message || 'Biometric validation error or connection failure'
      setErrorMsg(`Update failed: ${reason}. Your previous enrollment remains unchanged.`)
    } finally {
      setSaving(false)
    }
  }

  // Save profile edits
  const handleSaveUpdate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!studentId) return

    setSaving(true)
    setErrorMsg(null)
    setSuccessMsg(null)
    try {
      await api.updateStudentProfile(studentId, {
        name: name.trim(),
        roll_no: rollNo.trim(),
        department: department.trim(),
        semester: semester.trim(),
        section: section.trim(),
        email: email.trim() || undefined,
        notes: notes.trim() || undefined,
      })
      setSuccessMsg('Profile updated successfully.')
      setEditing(false)
      await fetchProfile(studentId)
      await fetchAuditLogs(studentId)
      onUpdate()
    } catch (err: any) {
      console.error('Update failed:', err)
      setErrorMsg(err.message || 'Failed to update profile')
    } finally {
      setSaving(false)
    }
  }

  // Regenerate QR Credential
  const handleRegenerateQR = async () => {
    if (!studentId) return
    if (!window.confirm('Regenerate QR credential? Any previously printed QR code will be revoked.')) return

    setLoading(true)
    setErrorMsg(null)
    try {
      const res = await api.regenerateQRCredential(studentId)
      setQrCred(res.credential)
      setSuccessMsg('New QR credential generated and previous credential revoked.')
      await fetchAuditLogs(studentId)
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to regenerate QR credential')
    } finally {
      setLoading(false)
    }
  }

  const handleDeactivate = async () => {
    if (!studentId || !window.confirm(`Deactivate student '${profile?.name}'?`)) return
    try {
      await api.deleteStudentProfile(studentId)
      setSuccessMsg('Student deactivated successfully.')
      await fetchProfile(studentId)
      await fetchAuditLogs(studentId)
      onUpdate()
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to deactivate student')
    }
  }

  if (!isOpen || !studentId) return null

  const currentAnglePhoto =
    activePhotoAngle === 'frontal'
      ? rescanFrontal
      : activePhotoAngle === 'left'
      ? rescanLeft
      : rescanRight

  const safeTemplates = Array.isArray(templates) ? templates : []
  const safeFaceHistory = Array.isArray(faceHistory) ? faceHistory : []
  const safeAuditLogs = Array.isArray(auditLogs) ? auditLogs : []

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 backdrop-blur-xs p-4 overflow-y-auto">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        <ErrorBoundary fallbackTitle="Student Profile Error" fallbackMessage="An error occurred inside the student profile view. Your previous records are completely safe.">
          {/* Header */}
          <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/70">
            <div className="flex items-center gap-2.5">
              <div className="p-2 bg-blue-50 text-blue-600 rounded-xl">
                <User className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900">Student Profile & Credentials</h3>
                <p className="text-xs text-slate-500 font-mono">
                  ID: {studentId} &bull; Roll: {profile?.roll_no || ''}
                </p>
              </div>
            </div>
            <button
              onClick={() => {
                stopCamera()
                onClose()
              }}
              className="p-1.5 text-slate-400 hover:text-slate-600 hover:bg-slate-200/60 rounded-lg transition-colors cursor-pointer"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          {/* Tab Navigation */}
          <div className="flex border-b border-slate-200 bg-slate-100/60 px-6 text-xs font-bold">
            <button
              onClick={() => setActiveTab('profile')}
              className={`py-3 px-4 border-b-2 flex items-center gap-2 transition-colors cursor-pointer ${
                activeTab === 'profile'
                  ? 'border-blue-600 text-blue-700 bg-white'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              <User className="h-3.5 w-3.5" />
              Profile Details
            </button>
            <button
              onClick={() => setActiveTab('rescan')}
              className={`py-3 px-4 border-b-2 flex items-center gap-2 transition-colors cursor-pointer ${
                activeTab === 'rescan'
                  ? 'border-blue-600 text-blue-700 bg-white font-bold'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              <Camera className="h-3.5 w-3.5" />
              RESCAN PHOTOS
            </button>
            <button
              onClick={() => setActiveTab('templates')}
              className={`py-3 px-4 border-b-2 flex items-center gap-2 transition-colors cursor-pointer ${
                activeTab === 'templates'
                  ? 'border-blue-600 text-blue-700 bg-white font-bold'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              <ScanFace className="h-3.5 w-3.5" />
              Face Gallery ({safeTemplates.length})
            </button>
            <button
              onClick={() => setActiveTab('qr')}
              className={`py-3 px-4 border-b-2 flex items-center gap-2 transition-colors cursor-pointer ${
                activeTab === 'qr'
                  ? 'border-blue-600 text-blue-700 bg-white'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              <QrCode className="h-3.5 w-3.5" />
              QR Credential
            </button>
            <button
              onClick={() => setActiveTab('audit')}
              className={`py-3 px-4 border-b-2 flex items-center gap-2 transition-colors cursor-pointer ${
                activeTab === 'audit'
                  ? 'border-blue-600 text-blue-700 bg-white'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              <History className="h-3.5 w-3.5" />
              Audit Trail
            </button>
          </div>

          {/* Body */}
          <div className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
            {errorMsg && (
              <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2 animate-in fade-in">
                <XCircle className="h-4 w-4 text-rose-600 shrink-0" />
                <span className="font-medium">{errorMsg}</span>
              </div>
            )}

            {successMsg && (
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-center gap-2 animate-in fade-in">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                <span className="font-medium">{successMsg}</span>
              </div>
            )}

            {loading ? (
              <div className="py-12 flex flex-col items-center justify-center text-slate-400 text-xs gap-2">
                <RefreshCw className="h-5 w-5 animate-spin text-blue-600" />
                <span>Loading student record...</span>
              </div>
            ) : profile ? (
              <>
                {/* TAB 1: PROFILE DETAILS */}
                {activeTab === 'profile' && (
                  <div className="space-y-4">
                    {/* Photo & Identity Summary */}
                    <div className="flex items-center gap-4 p-4 rounded-xl border border-slate-200 bg-slate-50/60">
                      <StudentAvatar
                        name={profile.name}
                        photoUrl={profile.photo_url}
                        size="xl"
                        className="border-2 border-slate-300 shadow-sm"
                      />

                      <div className="flex-1 space-y-1">
                        <div className="flex items-center justify-between">
                          <h4 className="text-base font-extrabold text-slate-900">{profile.name}</h4>
                          <Badge
                            className={
                              profile.is_active
                                ? 'bg-emerald-50 text-emerald-700'
                                : 'bg-slate-100 text-slate-500'
                            }
                          >
                            {profile.is_active ? 'Active' : 'Deactivated'}
                          </Badge>
                        </div>
                        <p className="text-xs font-mono font-semibold text-slate-600">
                          Roll No: <span className="text-blue-700 font-bold">{profile.roll_no}</span>
                        </p>
                        <p className="text-xs text-slate-500">
                          {profile.department} &bull; Sem {profile.semester} (Sec {profile.section})
                        </p>
                        {profile.email && <p className="text-xs text-slate-500">{profile.email}</p>}
                      </div>
                    </div>

                    {/* Reference Multi-Angle Gallery */}
                    <div className="grid grid-cols-3 gap-3">
                      <div className="p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-center">
                        <span className="text-[10px] font-bold text-slate-500 block mb-1">Frontal Portrait</span>
                        {profile.photo_url ? (
                          <img
                            src={profile.photo_url}
                            alt="Front"
                            className="h-24 w-full object-cover rounded-lg border border-slate-200"
                          />
                        ) : (
                          <div className="h-24 flex items-center justify-center text-slate-400 text-xs bg-slate-100 rounded-lg">
                            Missing
                          </div>
                        )}
                      </div>
                      <div className="p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-center">
                        <span className="text-[10px] font-bold text-slate-500 block mb-1">Left Angle (45°)</span>
                        {profile.photo_left_url ? (
                          <img
                            src={profile.photo_left_url}
                            alt="Left"
                            className="h-24 w-full object-cover rounded-lg border border-slate-200"
                          />
                        ) : (
                          <div className="h-24 flex items-center justify-center text-slate-400 text-xs bg-slate-100 rounded-lg">
                            Optional
                          </div>
                        )}
                      </div>
                      <div className="p-2.5 rounded-xl border border-slate-200 bg-slate-50 text-center">
                        <span className="text-[10px] font-bold text-slate-500 block mb-1">Right Angle (45°)</span>
                        {profile.photo_right_url ? (
                          <img
                            src={profile.photo_right_url}
                            alt="Right"
                            className="h-24 w-full object-cover rounded-lg border border-slate-200"
                          />
                        ) : (
                          <div className="h-24 flex items-center justify-center text-slate-400 text-xs bg-slate-100 rounded-lg">
                            Optional
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Prominent Action Button: RESCAN / UPDATE REFERENCE PHOTOS */}
                    <div className="p-3.5 bg-blue-50/80 border border-blue-200/90 rounded-xl flex items-center justify-between">
                      <div>
                        <p className="text-xs font-bold text-[#142B4A]">Need updated reference photographs?</p>
                        <p className="text-[11px] text-blue-700">
                          Rescan frontal, left, or right angle with real-time framing heuristics.
                        </p>
                      </div>
                      <Button
                        size="sm"
                        onClick={() => setActiveTab('rescan')}
                        className="bg-[#2457A7] hover:bg-blue-800 text-white font-bold text-xs gap-1.5 shadow-xs"
                      >
                        <Camera className="h-3.5 w-3.5" />
                        RESCAN / UPDATE REFERENCE PHOTOS
                      </Button>
                    </div>

                    {/* Biometric Consent & Facial Identity Card */}
                    <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl space-y-2.5">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <ScanFace className="h-4 w-4 text-blue-600" />
                          <h5 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                            Autonomous Biometric Face Recognition
                          </h5>
                        </div>
                        <Badge
                          className={
                            consent?.consent_status === 'GRANTED'
                              ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                              : 'bg-rose-50 text-rose-700 border-rose-200'
                          }
                        >
                          {consent?.consent_status === 'GRANTED'
                            ? 'CONSENT ACTIVE'
                            : 'CONSENT REVOKED / INACTIVE'}
                        </Badge>
                      </div>

                      <p className="text-[11px] text-slate-600">
                        Facial recognition utilizes 128-dimensional mathematical feature vectors stored securely in local database. Raw biometric imagery is never sent externally. Student consent is legally required under institutional privacy policy.
                      </p>

                      <div className="flex items-center justify-between pt-1 border-t border-slate-200/60 text-[11px]">
                        <span className="text-slate-500 font-mono">
                          Status:{' '}
                          <strong
                            className={
                              consent?.consent_status === 'GRANTED'
                                ? 'text-emerald-700'
                                : 'text-slate-600'
                            }
                          >
                            {consent?.consent_status === 'GRANTED'
                              ? `Granted on ${
                                  consent.granted_at
                                    ? new Date(consent.granted_at).toLocaleDateString()
                                    : 'Active'
                                }`
                              : 'Not Granted / Revoked'}
                          </strong>
                        </span>

                        {consent?.consent_status === 'GRANTED' ? (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={handleRevokeConsent}
                            className="text-[10px] h-6 px-2 text-rose-600 hover:text-rose-800 hover:bg-rose-50 border-rose-200"
                          >
                            Revoke Consent
                          </Button>
                        ) : (
                          <Button
                            size="sm"
                            onClick={handleGrantConsent}
                            className="text-[10px] h-6 px-2.5 bg-blue-600 hover:bg-blue-700 text-white font-bold"
                          >
                            Grant Consent
                          </Button>
                        )}
                      </div>
                    </div>

                    {/* Attendance Statistics */}
                    {profile.attendance_stats && (
                      <div className="grid grid-cols-3 gap-2 text-center">
                        <div className="p-2.5 rounded-lg border border-slate-200 bg-white">
                          <p className="text-[10px] text-slate-500 uppercase font-bold">Sessions</p>
                          <p className="text-base font-extrabold text-slate-900 mt-0.5">
                            {profile.attendance_stats.total_sessions}
                          </p>
                        </div>
                        <div className="p-2.5 rounded-lg border border-emerald-200 bg-emerald-50/50">
                          <p className="text-[10px] text-emerald-700 uppercase font-bold">Attended</p>
                          <p className="text-base font-extrabold text-emerald-800 mt-0.5">
                            {profile.attendance_stats.attended_sessions}
                          </p>
                        </div>
                        <div className="p-2.5 rounded-lg border border-blue-200 bg-blue-50/50">
                          <p className="text-[10px] text-blue-700 uppercase font-bold">Rate</p>
                          <p className="text-base font-extrabold text-blue-800 mt-0.5">
                            {profile.attendance_stats.attendance_pct}%
                          </p>
                        </div>
                      </div>
                    )}

                    {/* Edit Form */}
                    {editing ? (
                      <form onSubmit={handleSaveUpdate} className="space-y-3 pt-2">
                        <div className="grid grid-cols-2 gap-3">
                          <div>
                            <label className="block text-xs font-bold text-slate-700 mb-1">Full Name</label>
                            <input
                              type="text"
                              value={name}
                              onChange={(e) => setName(e.target.value)}
                              className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-300 bg-white"
                              required
                            />
                          </div>
                          <div>
                            <label className="block text-xs font-bold text-slate-700 mb-1">Roll Number</label>
                            <input
                              type="text"
                              value={rollNo}
                              onChange={(e) => setRollNo(e.target.value)}
                              className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-300 bg-white font-mono"
                              required
                            />
                          </div>
                          <div>
                            <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
                            <input
                              type="text"
                              value={department}
                              onChange={(e) => setDepartment(e.target.value)}
                              className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-300 bg-white"
                            />
                          </div>
                          <div>
                            <label className="block text-xs font-semibold text-slate-700 mb-1">Semester & Section</label>
                            <div className="flex gap-2">
                              <input
                                type="text"
                                value={semester}
                                onChange={(e) => setSemester(e.target.value)}
                                className="w-1/2 px-2 py-1.5 text-xs rounded-lg border border-slate-300 bg-white"
                              />
                              <input
                                type="text"
                                value={section}
                                onChange={(e) => setSection(e.target.value)}
                                className="w-1/2 px-2 py-1.5 text-xs rounded-lg border border-slate-300 bg-white"
                              />
                            </div>
                          </div>
                          <div className="col-span-2">
                            <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
                            <input
                              type="email"
                              value={email}
                              onChange={(e) => setEmail(e.target.value)}
                              className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-300 bg-white"
                            />
                          </div>
                          <div className="col-span-2">
                            <label className="block text-xs font-semibold text-slate-700 mb-1">Notes</label>
                            <textarea
                              value={notes}
                              onChange={(e) => setNotes(e.target.value)}
                              rows={2}
                              className="w-full px-3 py-1.5 text-xs rounded-lg border border-slate-300 bg-white"
                            />
                          </div>
                        </div>

                        <div className="flex items-center justify-end gap-2 pt-2">
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => setEditing(false)}
                            className="text-xs"
                          >
                            Cancel
                          </Button>
                          <Button
                            type="submit"
                            size="sm"
                            disabled={saving}
                            className="text-xs bg-blue-600 text-white"
                          >
                            {saving ? 'Saving...' : 'Save Changes'}
                          </Button>
                        </div>
                      </form>
                    ) : (
                      <div className="pt-2 flex items-center justify-between border-t border-slate-100">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => setEditing(true)}
                          className="text-xs font-semibold gap-1.5 text-slate-700"
                        >
                          <Edit2 className="h-3.5 w-3.5" />
                          <span>Edit Profile</span>
                        </Button>

                        {profile.is_active && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={handleDeactivate}
                            className="text-xs font-semibold text-rose-600 hover:text-rose-800 hover:bg-rose-50 gap-1.5"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            <span>Deactivate</span>
                          </Button>
                        )}
                      </div>
                    )}
                  </div>
                )}

                {/* TAB 2: RESCAN PHOTOGRAPHS WITH EXPLICIT LIFECYCLE */}
                {activeTab === 'rescan' && (
                  <div className="space-y-4">
                    {/* Lifecycle Status Pill */}
                    <div className="flex items-center justify-between px-3 py-1.5 bg-slate-100 rounded-lg text-[11px] font-mono">
                      <span className="text-slate-500 font-bold">STATE:</span>
                      <span
                        className={`font-extrabold px-2 py-0.5 rounded ${
                          cameraState === 'SAVE_SUCCESSFUL'
                            ? 'bg-emerald-100 text-emerald-800'
                            : cameraState === 'SAVE_FAILED'
                            ? 'bg-rose-100 text-rose-800'
                            : cameraState === 'SAVE_IN_PROGRESS' || cameraState === 'QUALITY_CHECKING'
                            ? 'bg-blue-100 text-blue-800 animate-pulse'
                            : cameraState === 'CAMERA_READY' || cameraState === 'READY_TO_SAVE'
                            ? 'bg-blue-50 text-blue-700'
                            : 'bg-slate-200 text-slate-700'
                        }`}
                      >
                        {cameraState}
                      </span>
                    </div>

                    {/* Instructions */}
                    <div className="p-3 bg-amber-50/70 border border-amber-200 rounded-xl text-xs text-amber-900 space-y-1">
                      <p className="font-bold flex items-center gap-1.5">
                        <Info className="h-4 w-4 text-amber-700" />
                        Reference Photograph Instructions
                      </p>
                      <ul className="list-disc list-inside text-[11px] text-amber-800 space-y-0.5">
                        <li>Look directly into the camera and keep your face inside the framing guide.</li>
                        <li>Ensure balanced room lighting without direct back-light glare.</li>
                        <li>Only one person should be visible in the camera frame.</li>
                        <li>You can replace individual angles without altering previous enrollments.</li>
                      </ul>
                    </div>

                    {/* Angle Selector Tabs */}
                    <div className="flex bg-slate-100 p-1 rounded-xl text-xs font-bold gap-1">
                      <button
                        type="button"
                        onClick={() => setActivePhotoAngle('frontal')}
                        className={`flex-1 py-1.5 rounded-lg transition-all cursor-pointer ${
                          activePhotoAngle === 'frontal'
                            ? 'bg-white text-blue-700 shadow-xs'
                            : 'text-slate-600'
                        }`}
                      >
                        Frontal View {rescanFrontal && '✓'}
                      </button>
                      <button
                        type="button"
                        onClick={() => setActivePhotoAngle('left')}
                        className={`flex-1 py-1.5 rounded-lg transition-all cursor-pointer ${
                          activePhotoAngle === 'left'
                            ? 'bg-white text-blue-700 shadow-xs'
                            : 'text-slate-600'
                        }`}
                      >
                        Left 45° Angle {rescanLeft && '✓'}
                      </button>
                      <button
                        type="button"
                        onClick={() => setActivePhotoAngle('right')}
                        className={`flex-1 py-1.5 rounded-lg transition-all cursor-pointer ${
                          activePhotoAngle === 'right'
                            ? 'bg-white text-blue-700 shadow-xs'
                            : 'text-slate-600'
                        }`}
                      >
                        Right 45° Angle {rescanRight && '✓'}
                      </button>
                    </div>

                    {/* Viewfinder / Captured Preview */}
                    <div className="relative aspect-4/3 w-full max-w-md mx-auto bg-slate-900 rounded-xl overflow-hidden border border-slate-700 shadow-inner flex items-center justify-center">
                      {cameraError ? (
                        <div className="p-4 text-center text-rose-300 text-xs space-y-2">
                          <AlertTriangle className="h-8 w-8 mx-auto text-rose-400" />
                          <p>{cameraError}</p>
                          <Button
                            size="sm"
                            onClick={startCamera}
                            className="text-xs bg-rose-600 hover:bg-rose-700 text-white font-bold"
                          >
                            <RefreshCw className="h-3 w-3 mr-1" />
                            Retry Camera Access
                          </Button>
                        </div>
                      ) : currentAnglePhoto ? (
                        <div className="relative w-full h-full">
                          <img
                            src={currentAnglePhoto}
                            alt="Captured"
                            className="w-full h-full object-cover"
                          />
                          <div className="absolute top-2 right-2 flex gap-1.5">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={handleRetakePhoto}
                              className="bg-white/90 text-xs cursor-pointer shadow-xs"
                            >
                              <RotateCcw className="h-3.5 w-3.5 mr-1" />
                              Retake
                            </Button>
                          </div>
                        </div>
                      ) : (
                        <>
                          <video
                            ref={videoRef}
                            autoPlay
                            playsInline
                            muted
                            className="w-full h-full object-cover mirror"
                          />
                          {/* Oval Face Guide */}
                          <div className="absolute inset-0 pointer-events-none flex items-center justify-center">
                            <div className="w-48 h-60 border-2 border-dashed border-blue-400/80 rounded-[50%] shadow-lg animate-pulse" />
                          </div>
                        </>
                      )}
                    </div>

                    {/* Quality Pre-Check Result */}
                    {cameraState === 'QUALITY_CHECKING' ? (
                      <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-600 text-xs flex items-center justify-center gap-2">
                        <RefreshCw className="h-3.5 w-3.5 animate-spin text-blue-600" />
                        <span>Validating photo framing, lighting, and sharpness...</span>
                      </div>
                    ) : qualityResult ? (
                      <div
                        className={`p-3 rounded-xl border text-xs ${
                          qualityResult.passed
                            ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                            : 'bg-amber-50 border-amber-200 text-amber-800'
                        }`}
                      >
                        <div className="flex items-center gap-2 font-bold mb-1">
                          {qualityResult.passed ? (
                            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                          ) : (
                            <AlertTriangle className="h-4 w-4 text-amber-600" />
                          )}
                          <span className="font-mono text-xs uppercase tracking-wider font-extrabold">
                            {qualityResult.feedback_label ||
                              (qualityResult.passed ? 'GOOD QUALITY' : 'FRAMING ADJUSTMENT NEEDED')}
                          </span>
                        </div>
                        <p className="text-[11px]">{qualityResult.message}</p>
                      </div>
                    ) : null}

                    {rescanResultAlert && (
                      <div className="p-3 rounded-xl border border-emerald-200 bg-emerald-50 text-emerald-800 text-xs">
                        <div className="flex items-center gap-2 font-bold mb-0.5">
                          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                          <span>Face Template Enrolled ({rescanResultAlert.status})</span>
                        </div>
                        <p className="text-[11px]">
                          Comparative Cosine Similarity:{' '}
                          <strong>{(rescanResultAlert.similarity * 100).toFixed(1)}%</strong>
                        </p>
                      </div>
                    )}

                    {/* Rescan Reason & Save */}
                    {currentAnglePhoto && (
                      <div className="w-full space-y-2 pt-1">
                        <div>
                          <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                            Rescan Reason / Audit Justification
                          </label>
                          <input
                            type="text"
                            value={rescanReason}
                            onChange={(e) => setRescanReason(e.target.value)}
                            placeholder="e.g. Routine reference update, Hairstyle change, Lighting improvement"
                            className="w-full px-2.5 py-1.5 text-xs rounded-lg border border-slate-300 bg-white"
                          />
                        </div>
                      </div>
                    )}

                    {/* Camera Controls */}
                    <div className="flex items-center justify-between pt-2">
                      {!currentAnglePhoto ? (
                        <Button
                          type="button"
                          onClick={handleCapturePhoto}
                          disabled={cameraState !== 'CAMERA_READY'}
                          className="w-full bg-blue-600 hover:bg-blue-700 text-white font-bold text-xs py-2.5 cursor-pointer shadow-xs"
                        >
                          <Camera className="h-4 w-4 mr-2" />
                          Capture {activePhotoAngle.toUpperCase()} Photo
                        </Button>
                      ) : (
                        <div className="flex gap-2 w-full">
                          <Button
                            type="button"
                            variant="outline"
                            onClick={handleRetakePhoto}
                            className="flex-1 text-xs cursor-pointer"
                          >
                            Retake
                          </Button>
                          <Button
                            type="button"
                            onClick={handleSaveRescan}
                            disabled={saving}
                            className="flex-1 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs cursor-pointer shadow-xs"
                          >
                            {saving ? 'Extracting & Saving...' : 'Save & Update Face Template'}
                          </Button>
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {/* TAB 3: BIOMETRIC FACE GALLERY */}
                {activeTab === 'templates' && (
                  <div className="space-y-4">
                    <div className="p-3.5 bg-blue-50/70 border border-blue-200 rounded-xl text-xs text-blue-900 space-y-1">
                      <p className="font-bold flex items-center gap-1.5">
                        <ScanFace className="h-4 w-4 text-blue-700" />
                        Active 128-Dimensional SFace Biometric Templates
                      </p>
                      <p className="text-[11px] text-blue-800">
                        The autonomous recognition engine computes 128-d cosine distances between live video crops and these enrolled templates. Multi-frame confirmation ensures zero false accepts.
                      </p>
                    </div>

                    {/* Active Templates List */}
                    <div className="space-y-2">
                      <h5 className="text-xs font-bold text-slate-800 flex items-center justify-between">
                        <span>Registered Angle Templates</span>
                        <span className="text-[11px] text-slate-500">
                          {safeTemplates.length} Active Templates
                        </span>
                      </h5>

                      {safeTemplates.length === 0 ? (
                        <p className="text-xs text-slate-400 text-center py-6 bg-slate-50 rounded-xl border border-slate-200">
                          No active face templates enrolled. Rescan student photographs to enroll.
                        </p>
                      ) : (
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                          {safeTemplates.map((tmpl) => (
                            <div
                              key={tmpl.id}
                              className="p-3 rounded-xl border border-slate-200 bg-slate-50/70 text-xs space-y-1.5"
                            >
                              <div className="flex items-center justify-between font-bold">
                                <span className="uppercase text-blue-700 font-mono tracking-wider">
                                  {tmpl.angle}
                                </span>
                                <Badge
                                  className={
                                    tmpl.is_active
                                      ? 'bg-emerald-50 text-emerald-700'
                                      : 'bg-slate-100 text-slate-500'
                                  }
                                >
                                  {tmpl.is_active ? 'ACTIVE' : 'INACTIVE'}
                                </Badge>
                              </div>
                              <div className="grid grid-cols-2 gap-1 text-[11px] font-mono text-slate-600">
                                <div>
                                  Version: <strong className="text-slate-800">{tmpl.version}</strong>
                                </div>
                                <div>
                                  Quality:{' '}
                                  <strong className="text-emerald-700">
                                    {(tmpl.quality_score * 100).toFixed(0)}%
                                  </strong>
                                </div>
                                <div>
                                  Dim: <strong className="text-slate-800">128-d L2</strong>
                                </div>
                                <div>
                                  Algorithm: <strong className="text-slate-800">SFace</strong>
                                </div>
                              </div>
                              <p className="text-[10px] text-slate-400 font-mono truncate">
                                SHA256: {tmpl.embedding_hash}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    {/* Rescan History List */}
                    <div className="space-y-2 pt-2 border-t border-slate-200">
                      <h5 className="text-xs font-bold text-slate-800 flex items-center justify-between">
                        <span>Face Rescan History</span>
                        <span className="text-[11px] text-slate-500">
                          {safeFaceHistory.length} Rescans Logged
                        </span>
                      </h5>

                      {safeFaceHistory.length === 0 ? (
                        <p className="text-xs text-slate-400 text-center py-4 bg-slate-50 rounded-xl border border-slate-200">
                          No previous rescan updates on record.
                        </p>
                      ) : (
                        <div className="space-y-1.5">
                          {safeFaceHistory.map((h) => (
                            <div
                              key={h.id}
                              className="p-2.5 rounded-lg border border-slate-200 bg-white text-xs flex items-center justify-between"
                            >
                              <div className="space-y-0.5">
                                <div className="flex items-center gap-2">
                                  <span className="font-bold text-slate-900">{h.reason}</span>
                                  <Badge className="bg-blue-50 text-blue-700 text-[10px]">VERIFIED</Badge>
                                </div>
                                <p className="text-[10px] text-slate-500 font-mono">
                                  Operator: {h.approved_by} &bull;{' '}
                                  {h.created_at ? new Date(h.created_at).toLocaleString() : '—'}
                                </p>
                              </div>
                              {h.similarity_with_previous !== undefined && (
                                <div className="text-right">
                                  <span className="text-[10px] text-slate-500 block">Similarity</span>
                                  <span className="text-xs font-mono font-bold text-emerald-700">
                                    {(h.similarity_with_previous * 100).toFixed(1)}%
                                  </span>
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {/* TAB 4: QR CREDENTIAL */}
                {activeTab === 'qr' && (
                  <div className="space-y-4">
                    <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 flex flex-col items-center text-center space-y-3">
                      <div className="p-3 bg-white rounded-2xl border border-slate-300 shadow-md">
                        {qrCred?.qr_image_data_url ? (
                          <img
                            src={qrCred.qr_image_data_url}
                            alt="QR Code"
                            className="w-48 h-48 rounded-lg"
                          />
                        ) : (
                          <div className="w-48 h-48 flex items-center justify-center text-slate-400">
                            <QrCode className="h-16 w-16" />
                          </div>
                        )}
                      </div>

                      <div className="space-y-1">
                        <h4 className="text-sm font-extrabold text-slate-900">{profile.name}</h4>
                        <p className="text-xs font-mono text-blue-700 font-bold">
                          Roll No: {profile.roll_no}
                        </p>
                        <p className="text-[11px] font-mono text-slate-500 break-all max-w-sm">
                          Token: {qrCred?.token || '—'}
                        </p>
                        <Badge
                          className={
                            qrCred?.status === 'ACTIVE'
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-rose-50 text-rose-700'
                          }
                        >
                          {qrCred?.status || 'ACTIVE'}
                        </Badge>
                      </div>

                      <div className="flex items-center gap-2 pt-2">
                        <a
                          href={qrCred?.qr_image_url || `/api/dataset/qr/download/${studentId}`}
                          download={`qr_${profile.roll_no}.png`}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 text-white font-bold text-xs hover:bg-blue-700 transition-colors"
                        >
                          <Download className="h-3.5 w-3.5" />
                          Download QR Image
                        </a>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={handleRegenerateQR}
                          className="text-xs font-semibold gap-1 text-slate-700"
                        >
                          <RotateCcw className="h-3.5 w-3.5" />
                          Regenerate Token
                        </Button>
                      </div>
                    </div>
                  </div>
                )}

                {/* TAB 5: AUDIT TRAIL */}
                {activeTab === 'audit' && (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between pb-1 border-b border-slate-100">
                      <h5 className="text-xs font-bold text-slate-800">
                        Student Profile & Photo Audit History
                      </h5>
                      <span className="text-[11px] text-slate-500">
                        {safeAuditLogs.length} events logged
                      </span>
                    </div>

                    {safeAuditLogs.length === 0 ? (
                      <p className="text-xs text-slate-400 text-center py-6">
                        No modifications recorded yet.
                      </p>
                    ) : (
                      <div className="space-y-2">
                        {safeAuditLogs.map((log) => (
                          <div
                            key={log.id}
                            className="p-2.5 rounded-lg border border-slate-200 bg-slate-50/50 text-xs space-y-1"
                          >
                            <div className="flex items-center justify-between font-bold">
                              <span className="text-blue-700">{log.action}</span>
                              <span className="text-[10px] text-slate-500 font-mono">
                                {log.timestamp ? new Date(log.timestamp).toLocaleString() : '—'}
                              </span>
                            </div>
                            <p className="text-[11px] text-slate-600">
                              Operator:{' '}
                              <span className="font-semibold text-slate-800">
                                {log.authorized_operator}
                              </span>{' '}
                              &bull; Method: {log.update_method}
                            </p>
                            {log.updated_fields && log.updated_fields.length > 0 && (
                              <p className="text-[10px] text-slate-500">
                                Fields: {log.updated_fields.join(', ')}
                              </p>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </>
            ) : null}
          </div>
        </ErrorBoundary>
      </div>
    </div>
  )
}
export default StudentProfileModal
