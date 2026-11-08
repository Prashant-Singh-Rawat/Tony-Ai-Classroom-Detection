// frontend/src/components/StudentRegistrationModal.tsx
// Instant Student Registration and Reference Face Photo Capture
// Strict Privacy Guarantee: Zero facial recognition, zero embeddings stored.
import React, { useEffect, useRef, useState } from 'react'
import {
  Camera,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  RefreshCw,
  UserPlus,
  X,
  Shield,
  ArrowRight,
  ArrowLeft,
  Sun,
  Eye,
  Info,
} from 'lucide-react'
import { api } from '../services'
import type { PhotoQualityResponse, StudentCaptureRegisterData } from '../types'
import { Badge } from './ui/Badge'
import { Button } from './ui/Button'

interface Props {
  isOpen: boolean
  onClose: () => void
  onSuccess: (newStudent: any) => void
  sessionId?: string
  unassignedTracks?: string[]
}

type PhotoStep = 'frontal' | 'left' | 'right'

export const StudentRegistrationModal: React.FC<Props> = ({
  isOpen,
  onClose,
  onSuccess,
  sessionId = 'sess_live',
  unassignedTracks = [],
}) => {
  const [currentStep, setCurrentStep] = useState<'photo' | 'details'>('photo')
  const [activePhotoTab, setActivePhotoTab] = useState<PhotoStep>('frontal')

  // Captured Photos (base64 Data URLs)
  const [frontalPhoto, setFrontalPhoto] = useState<string | null>(null)
  const [leftPhoto, setLeftPhoto] = useState<string | null>(null)
  const [rightPhoto, setRightPhoto] = useState<string | null>(null)

  // Quality Analysis State
  const [qualityResult, setQualityResult] = useState<PhotoQualityResponse | null>(null)
  const [analyzingQuality, setAnalyzingQuality] = useState(false)

  // Camera Stream
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const [cameraActive, setCameraActive] = useState(false)
  const [cameraError, setCameraError] = useState<string | null>(null)

  // Form Fields
  const [name, setName] = useState('')
  const [rollNo, setRollNo] = useState('')
  const [regNo, setRegNo] = useState('')
  const [department, setDepartment] = useState('Computer Science')
  const [semester, setSemester] = useState('6th')
  const [section, setSection] = useState('A')
  const [email, setEmail] = useState('')
  const [notes, setNotes] = useState('')
  const [biometricConsent, setBiometricConsent] = useState(true)
  const [selectedTrack, setSelectedTrack] = useState<string>(unassignedTracks[0] || '')
  const [markPresent, setMarkPresent] = useState(true)

  // Existing Student Conflict Resolution
  const [existingStudent, setExistingStudent] = useState<any | null>(null)
  const [isUpdateMode, setIsUpdateMode] = useState(false)

  // Submission State
  const [submitting, setSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  // Check if roll number already exists when typing
  useEffect(() => {
    const clean = rollNo.trim()
    if (!clean) {
      setExistingStudent(null)
      return
    }
    const timer = setTimeout(async () => {
      try {
        const found = await api.getStudentByRoll(clean)
        setExistingStudent(found)
      } catch {
        setExistingStudent(null)
      }
    }, 400)
    return () => clearTimeout(timer)
  }, [rollNo])

  const handleSelectUpdateExisting = () => {
    if (!existingStudent) return
    setIsUpdateMode(true)
    setName(existingStudent.name || name)
    setRegNo(existingStudent.reg_no || '')
    setDepartment(existingStudent.department || department)
    setSemester(existingStudent.semester || semester)
    setSection(existingStudent.section || section)
    setEmail(existingStudent.email || '')
    setNotes(existingStudent.notes || '')
    setErrorMessage(null)
  }

  // Start Camera Stream
  const startCamera = async () => {
    setCameraError(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' },
      })
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        videoRef.current.play()
        setCameraActive(true)
      }
    } catch (err: any) {
      console.error('Camera access failed:', err)
      setCameraError('Unable to access camera. Please verify device permissions.')
    }
  }

  // Stop Camera Stream
  const stopCamera = () => {
    if (videoRef.current && videoRef.current.srcObject) {
      const stream = videoRef.current.srcObject as MediaStream
      stream.getTracks().forEach(track => track.stop())
      videoRef.current.srcObject = null
      setCameraActive(false)
    }
  }

  useEffect(() => {
    if (isOpen && currentStep === 'photo') {
      startCamera()
    } else {
      stopCamera()
    }
    return () => stopCamera()
  }, [isOpen, currentStep])

  useEffect(() => {
    if (unassignedTracks.length > 0 && !selectedTrack) {
      setSelectedTrack(unassignedTracks[0])
    }
  }, [unassignedTracks])

  // Capture Frame from Video
  const handleCapturePhoto = async () => {
    if (!videoRef.current) return

    const video = videoRef.current
    const canvas = document.createElement('canvas')
    canvas.width = video.videoWidth || 640
    canvas.height = video.videoHeight || 480
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
    const dataUrl = canvas.toDataURL('image/jpeg', 0.90)

    if (activePhotoTab === 'frontal') {
      setFrontalPhoto(dataUrl)
    } else if (activePhotoTab === 'left') {
      setLeftPhoto(dataUrl)
    } else if (activePhotoTab === 'right') {
      setRightPhoto(dataUrl)
    }

    // Run quality validation on captured image
    setAnalyzingQuality(true)
    try {
      const quality = await api.checkPhotoQuality(dataUrl)
      setQualityResult(quality)
    } catch (err) {
      console.warn('Quality check API failed:', err)
    } finally {
      setAnalyzingQuality(false)
    }
  }

  const handleRetake = () => {
    if (activePhotoTab === 'frontal') setFrontalPhoto(null)
    else if (activePhotoTab === 'left') setLeftPhoto(null)
    else if (activePhotoTab === 'right') setRightPhoto(null)
    setQualityResult(null)
  }

  const handleProceedToDetails = () => {
    if (!frontalPhoto) {
      setErrorMessage('A frontal reference photo is required.')
      return
    }
    setErrorMessage(null)
    stopCamera()
    setCurrentStep('details')
  }

  const handleSubmitRegistration = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim() || !rollNo.trim()) {
      setErrorMessage('Student Full Name and Roll Number are required.')
      return
    }
    if (!frontalPhoto) {
      setErrorMessage('Please capture at least one frontal reference photograph.')
      return
    }

    setSubmitting(true)
    setErrorMessage(null)

    const payload: StudentCaptureRegisterData = {
      name: name.trim(),
      roll_no: rollNo.trim(),
      reg_no: regNo.trim() || undefined,
      department: department.trim(),
      semester: semester.trim(),
      section: section.trim(),
      email: email.trim() || undefined,
      biometric_consent: biometricConsent,
      notes: notes.trim() || undefined,
      photo_base64: frontalPhoto,
      photo_left_base64: leftPhoto || undefined,
      photo_right_base64: rightPhoto || undefined,
      session_id: sessionId,
      link_track_id: selectedTrack || undefined,
      mark_present: markPresent,
      update_if_exists: isUpdateMode,
    }

    try {
      const res = await api.captureRegisterStudent(payload)
      onSuccess(res)
      onClose()
    } catch (err: any) {
      console.error('Registration failed:', err)
      setErrorMessage(err.message || 'Failed to register student.')
    } finally {
      setSubmitting(false)
    }
  }

  if (!isOpen) return null

  const currentCapturedPhoto =
    activePhotoTab === 'frontal'
      ? frontalPhoto
      : activePhotoTab === 'left'
      ? leftPhoto
      : rightPhoto

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 backdrop-blur-xs p-4 overflow-y-auto">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/70">
          <div className="flex items-center gap-2.5">
            <div className="p-2 bg-emerald-50 text-emerald-600 rounded-xl">
              <UserPlus className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900">Instant Student Registration</h3>
              <p className="text-xs text-slate-500">
                Capture profile reference portrait & register student without model retraining
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 text-slate-400 hover:text-slate-600 hover:bg-slate-200/60 rounded-lg transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Step Indicator */}
        <div className="grid grid-cols-2 border-b border-slate-100 text-xs font-semibold">
          <button
            onClick={() => {
              if (currentStep === 'details') {
                setCurrentStep('photo')
                startCamera()
              }
            }}
            className={`py-3 text-center transition-colors border-b-2 flex items-center justify-center gap-2 ${
              currentStep === 'photo'
                ? 'border-emerald-500 text-emerald-700 bg-emerald-50/30'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <Camera className="h-4 w-4" />
            <span>Step 1: Capture Photo {frontalPhoto ? '✓' : ''}</span>
          </button>
          <button
            onClick={() => frontalPhoto && handleProceedToDetails()}
            disabled={!frontalPhoto}
            className={`py-3 text-center transition-colors border-b-2 flex items-center justify-center gap-2 ${
              currentStep === 'details'
                ? 'border-emerald-500 text-emerald-700 bg-emerald-50/30'
                : !frontalPhoto
                ? 'border-transparent text-slate-300 cursor-not-allowed'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <Info className="h-4 w-4" />
            <span>Step 2: Student Details & Track Link</span>
          </button>
        </div>

        {/* Error Alert */}
        {errorMessage && (
          <div className="mx-6 mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-center gap-2">
            <XCircle className="h-4 w-4 text-rose-600 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* STEP 1: Photo Capture Interface */}
        {currentStep === 'photo' && (
          <div className="p-6 space-y-4">
            {/* Multi-angle tabs */}
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-lg text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => {
                    setActivePhotoTab('frontal')
                    setQualityResult(null)
                  }}
                  className={`px-3 py-1 rounded-md transition-all ${
                    activePhotoTab === 'frontal'
                      ? 'bg-white text-emerald-700 shadow-2xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  Frontal Photo {frontalPhoto ? '✓' : '(Required)'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setActivePhotoTab('left')
                    setQualityResult(null)
                  }}
                  className={`px-3 py-1 rounded-md transition-all ${
                    activePhotoTab === 'left'
                      ? 'bg-white text-emerald-700 shadow-2xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  Left Angle {leftPhoto ? '✓' : '(Optional)'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setActivePhotoTab('right')
                    setQualityResult(null)
                  }}
                  className={`px-3 py-1 rounded-md transition-all ${
                    activePhotoTab === 'right'
                      ? 'bg-white text-emerald-700 shadow-2xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  Right Angle {rightPhoto ? '✓' : '(Optional)'}
                </button>
              </div>

              <div className="text-[11px] text-slate-500 flex items-center gap-1">
                <Shield className="h-3 w-3 text-slate-400" />
                <span>Zero facial biometric conversion</span>
              </div>
            </div>

            {/* Camera Viewfinder / Preview */}
            <div className="relative aspect-4/3 w-full max-w-lg mx-auto rounded-xl overflow-hidden bg-slate-950 border-2 border-slate-800 shadow-inner flex items-center justify-center">
              {currentCapturedPhoto ? (
                /* Captured Photo Review */
                <img
                  src={currentCapturedPhoto}
                  alt="Captured Portrait"
                  className="w-full h-full object-cover"
                />
              ) : (
                /* Live Camera Stream with Oval Framing Guide */
                <>
                  <video
                    ref={videoRef}
                    autoPlay
                    playsInline
                    muted
                    className="w-full h-full object-cover transform scale-x-[-1]"
                  />

                  {/* ID-Card Face Positioning Guide Oval */}
                  <div className="absolute inset-0 pointer-events-none flex items-center justify-center">
                    <div className="w-48 h-64 border-2 border-dashed border-emerald-400/80 rounded-[50%] shadow-[0_0_0_9999px_rgba(15,23,42,0.45)] flex flex-col items-center justify-between py-4">
                      <span className="text-[10px] font-bold text-emerald-300 bg-slate-950/80 px-2 py-0.5 rounded-full uppercase tracking-wider">
                        Position Face Here
                      </span>
                      <div className="w-12 h-0.5 bg-emerald-400/60" />
                      <span className="text-[10px] font-medium text-slate-300 bg-slate-950/80 px-2 py-0.5 rounded-full">
                        Look Straight Ahead
                      </span>
                    </div>
                  </div>
                </>
              )}

              {/* Camera Error Display */}
              {cameraError && !currentCapturedPhoto && (
                <div className="absolute inset-0 bg-slate-900/90 flex flex-col items-center justify-center p-6 text-center text-rose-300 text-xs">
                  <AlertTriangle className="h-8 w-8 text-rose-400 mb-2" />
                  <p className="font-semibold">{cameraError}</p>
                  <Button variant="outline" size="sm" onClick={startCamera} className="mt-3 text-xs">
                    Retry Access
                  </Button>
                </div>
              )}
            </div>

            {/* Quality Analysis Results */}
            {analyzingQuality && (
              <div className="p-3 rounded-xl border border-blue-200 bg-blue-50/50 text-xs flex items-center gap-2 text-blue-700">
                <RefreshCw className="h-4 w-4 animate-spin text-blue-600" />
                <span>Checking framing, lighting, and focus quality...</span>
              </div>
            )}
            {qualityResult && currentCapturedPhoto && !analyzingQuality && (
              <div
                className={`p-3 rounded-xl border text-xs space-y-1.5 ${
                  qualityResult.passed
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
                    : 'bg-amber-50 border-amber-200 text-amber-900'
                }`}
              >
                <div className="flex items-center justify-between font-bold">
                  <div className="flex items-center gap-1.5">
                    {qualityResult.passed ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    ) : (
                      <AlertTriangle className="h-4 w-4 text-amber-600" />
                    )}
                    <span>{qualityResult.passed ? 'Photo Quality Approved' : 'Quality Warning'}</span>
                  </div>
                  <span className="text-[11px] font-mono font-medium">
                    Brightness: {qualityResult.brightness} | Sharpness: {qualityResult.blur_score}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-[11px] text-slate-600 pt-1 border-t border-slate-200/60">
                  <div className="flex items-center gap-1">
                    <Sun className="h-3 w-3 text-amber-500" />
                    <span>Lighting: {qualityResult.brightness_status}</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <Eye className="h-3 w-3 text-blue-500" />
                    <span>Focus: {qualityResult.blur_status}</span>
                  </div>
                </div>
              </div>
            )}

            {/* Shutter / Confirmation Controls */}
            <div className="flex items-center justify-between pt-2">
              <div className="text-xs text-slate-500">
                {frontalPhoto ? (
                  <span className="text-emerald-600 font-semibold flex items-center gap-1">
                    <CheckCircle2 className="h-3.5 w-3.5" /> Frontal photo ready
                  </span>
                ) : (
                  <span>Capture frontal portrait to proceed</span>
                )}
              </div>

              <div className="flex items-center gap-2">
                {currentCapturedPhoto ? (
                  <>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={handleRetake}
                      className="text-xs font-semibold"
                    >
                      Retake Photo
                    </Button>
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={handleProceedToDetails}
                      className="text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white gap-1.5"
                    >
                      <span>Confirm & Proceed</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  </>
                ) : (
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={handleCapturePhoto}
                    disabled={!cameraActive || Boolean(cameraError)}
                    className="text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-2 rounded-xl shadow-xs gap-1.5"
                  >
                    <Camera className="h-4 w-4" />
                    <span>Capture Photo</span>
                  </Button>
                )}
              </div>
            </div>
          </div>
        )}

        {/* STEP 2: Student Details Form */}
        {currentStep === 'details' && (
          <form onSubmit={handleSubmitRegistration} className="p-6 space-y-4">
            <div className="flex items-center gap-3 p-3 bg-slate-50 border border-slate-200 rounded-xl">
              {frontalPhoto && (
                <img
                  src={frontalPhoto}
                  alt="Frontal Reference"
                  className="w-14 h-14 rounded-lg object-cover border border-slate-300 shadow-2xs"
                />
              )}
              <div className="flex-1 text-xs">
                <p className="font-bold text-slate-900">Reference Portrait Captured</p>
                <p className="text-slate-500">
                  Used strictly as an institutional visual reference for teacher verification.
                </p>
              </div>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => {
                  setCurrentStep('photo')
                  startCamera()
                }}
                className="text-xs text-blue-600 hover:text-blue-800"
              >
                Change Photo
              </Button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Student Full Name <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  placeholder="e.g. Rahul Sharma"
                  value={name}
                  onChange={e => setName(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-emerald-500 shadow-2xs"
                  required
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Roll Number / Student ID <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  placeholder="e.g. 71, 092, stu_25"
                  value={rollNo}
                  onChange={e => {
                    setRollNo(e.target.value)
                    setIsUpdateMode(false)
                  }}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-emerald-500 font-mono shadow-2xs"
                  required
                />
                {existingStudent && (
                  <div className="mt-2 p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1.5 animate-in fade-in duration-150">
                    <p className="font-bold flex items-center gap-1.5 text-amber-800">
                      <AlertTriangle className="h-3.5 w-3.5 text-amber-600 flex-shrink-0" />
                      Roll number is already registered to '{existingStudent.name}'!
                    </p>
                    <p className="text-[11px] text-amber-700">
                      Duplicate registration is prevented. You can update this student's profile and reference photographs instead.
                    </p>
                    {!isUpdateMode ? (
                      <button
                        type="button"
                        onClick={handleSelectUpdateExisting}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-amber-600 hover:bg-amber-700 text-white font-bold text-[11px] transition-colors"
                      >
                        <RefreshCw className="h-3 w-3" />
                        UPDATE EXISTING STUDENT ({existingStudent.name})
                      </button>
                    ) : (
                      <span className="inline-block text-[11px] font-bold text-emerald-700 bg-emerald-100 px-2 py-0.5 rounded">
                        ✓ Update Mode Active: Modifying existing student record
                      </span>
                    )}
                  </div>
                )}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Registration / Enrollment No. (Optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. REG-2026-038"
                  value={regNo}
                  onChange={e => setRegNo(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-emerald-500 font-mono shadow-2xs"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
                <input
                  type="text"
                  value={department}
                  onChange={e => setDepartment(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-emerald-500 shadow-2xs"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Semester & Section</label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={semester}
                    onChange={e => setSemester(e.target.value)}
                    placeholder="Semester (e.g. 6th)"
                    className="w-1/2 px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-emerald-500 shadow-2xs"
                  />
                  <input
                    type="text"
                    value={section}
                    onChange={e => setSection(e.target.value)}
                    placeholder="Section (e.g. A)"
                    className="w-1/2 px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-emerald-500 shadow-2xs"
                  />
                </div>
              </div>

              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">Email Address (Optional)</label>
                <input
                  type="email"
                  placeholder="student@institution.edu"
                  value={email}
                  onChange={e => setEmail(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-emerald-500 shadow-2xs"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">Teacher Notes / Remarks (Optional)</label>
                <input
                  type="text"
                  placeholder="Additional registration or verification notes"
                  value={notes}
                  onChange={e => setNotes(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-300 bg-white focus:outline-hidden focus:border-emerald-500 shadow-2xs"
                />
              </div>

              <div className="sm:col-span-2 p-3 bg-slate-50 border border-slate-200 rounded-lg flex items-start gap-2.5">
                <input
                  type="checkbox"
                  id="biometricConsent"
                  checked={biometricConsent}
                  onChange={e => setBiometricConsent(e.target.checked)}
                  className="mt-0.5 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500 h-4 w-4"
                />
                <label htmlFor="biometricConsent" className="text-xs text-slate-700 select-none cursor-pointer">
                  <span className="font-semibold text-slate-900 block">Biometric Face Recognition Consent (Active)</span>
                  Generate and store encrypted 512-d ArcFace mathematical templates in SQLite for continuous automatic attendance. Consent can be revoked at any time under institutional FERPA compliance.
                </label>
              </div>
            </div>

            {/* Associate Camera Track */}
            <div className="p-3.5 rounded-xl border border-blue-100 bg-blue-50/50 space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-bold text-blue-900 flex items-center gap-1.5">
                  <Camera className="h-3.5 w-3.5 text-blue-600" />
                  <span>Associate with Active Camera Track</span>
                </label>
                <Badge className="bg-blue-100 text-blue-800 text-[10px]">
                  {unassignedTracks.length} Unassigned Available
                </Badge>
              </div>

              <select
                value={selectedTrack}
                onChange={e => setSelectedTrack(e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-lg border border-blue-200 bg-white focus:outline-hidden focus:border-blue-500 font-mono shadow-2xs"
              >
                <option value="">Do not associate track yet</option>
                {unassignedTracks.map(t => (
                  <option key={t} value={t}>
                    {t} (Currently Unassigned in Live Camera)
                  </option>
                ))}
              </select>

              <div className="flex items-center gap-2 pt-1">
                <input
                  type="checkbox"
                  id="mark-present-checkbox"
                  checked={markPresent}
                  onChange={e => setMarkPresent(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500 cursor-pointer"
                />
                <label htmlFor="mark-present-checkbox" className="text-xs font-medium text-slate-700 cursor-pointer">
                  Mark Present for Current Session ({sessionId}) — Verified by Teacher
                </label>
              </div>
            </div>

            {/* Modal Footer Controls */}
            <div className="flex items-center justify-between pt-3 border-t border-slate-100">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  setCurrentStep('photo')
                  startCamera()
                }}
                className="text-xs font-semibold gap-1"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Back to Photo</span>
              </Button>

              <div className="flex items-center gap-2">
                <Button type="button" variant="ghost" size="sm" onClick={onClose} className="text-xs">
                  Cancel
                </Button>
                <Button
                  type="submit"
                  disabled={submitting}
                  className="text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-2 rounded-xl shadow-xs gap-1.5"
                >
                  {submitting ? (
                    <>
                      <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                      <span>Saving Student Profile...</span>
                    </>
                  ) : (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Complete Registration</span>
                    </>
                  )}
                </Button>
              </div>
            </div>
          </form>
        )}
      </div>
    </div>
  )
}
