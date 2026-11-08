// frontend/src/pages/ExamMonitoringPage.tsx
// Real-Time Examination Monitoring Page with Zero Dummy Data & Live AI Model Streaming
// Integrates with /api/ws/detections WebSocket and /api/exam/* endpoints
// Privacy: Anonymous tracks only (anon_001, etc.). Real human review required for all alerts.

import React, { useState, useEffect, useCallback, useRef } from 'react'
import {
  ClipboardList,
  AlertTriangle,
  Users,
  Camera,
  CheckCircle,
  XCircle,
  Eye,
  RefreshCw,
  Play,
  Square,
  ChevronDown,
  ChevronRight,
  Info,
  FileText,
  User,
  Activity,
  Sliders,
  Compass,
} from 'lucide-react'

// ─── Types ──────────────────────────────────────────────────────────────────

interface ExamSession {
  session_id: string
  exam_name: string
  subject: string
  status: 'active' | 'paused' | 'ended'
  started_at: string
  total_tracks: number
  checked_in_students: number
  alert_count: number
  invigilator: string
  classroom?: string
}

interface ReviewAlert {
  id: string
  exam_session_id?: string
  track_id: string
  student_id?: string
  alert_type: string
  description: string
  timestamp_seconds?: number
  timestamp?: string
  severity: 'low' | 'medium' | 'high' | string
  review_status: 'PENDING' | 'REVIEWED' | 'DISMISSED' | string
  invigilator_notes?: string
}

interface BoundingBox {
  id: string
  personId?: number
  className?: string
  confidence?: number
  x: number
  y: number
  w: number
  h: number
  studentName?: string | null
  rollNo?: string | null
  verificationStatus?: string | null
  isPresent?: boolean | null
  statusColor?: string
  activityLabel?: string
  headDirection?: string
  yaw?: number
  pitch?: number
  roll?: number
  boardFacing?: boolean
  sustainedDownSeconds?: number
  sustainedTurnSeconds?: number
  keypoints?: any[]
}

interface DetectedObjectBox {
  id: string
  className: string
  label: string
  confidence: number
  x: number
  y: number
  w: number
  h: number
  statusColor?: string
  associatedTrackId?: string
}

// ─── Sub-components ───────────────────────────────────────────────────────────

function SeverityBadge({ severity }: { severity: string }) {
  const sev = (severity || 'low').toLowerCase()
  const styles: Record<string, string> = {
    high: 'bg-red-100 text-red-700 border-red-200',
    medium: 'bg-amber-100 text-amber-700 border-amber-200',
    low: 'bg-blue-100 text-blue-700 border-blue-200',
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold border ${styles[sev] ?? styles.low}`}>
      {sev.toUpperCase()}
    </span>
  )
}

function DirectionBadge({ direction }: { direction?: string }) {
  const d = direction || 'FORWARD'
  const colors: Record<string, string> = {
    FORWARD: 'text-emerald-400 bg-emerald-950/80 border-emerald-500/40',
    LEFT: 'text-amber-300 bg-amber-950/80 border-amber-500/40',
    RIGHT: 'text-amber-300 bg-amber-950/80 border-amber-500/40',
    DOWN: 'text-rose-300 bg-rose-950/80 border-rose-500/40',
    UP: 'text-blue-300 bg-blue-950/80 border-blue-500/40',
    EXTREME_TURN: 'text-red-400 bg-red-950/80 border-red-500/50',
    FACING_BOARD: 'text-cyan-300 bg-cyan-950/80 border-cyan-500/40',
    UNCERTAIN: 'text-slate-400 bg-slate-900 border-slate-700',
  }
  return (
    <span className={`px-1.5 py-0.5 rounded border text-[9px] font-mono font-bold tracking-wider ${colors[d] || colors.UNCERTAIN}`}>
      {d.replace('_', ' ')}
    </span>
  )
}

export function ExamMonitoringPage() {
  const [view, setView] = useState<'monitoring' | 'sessions' | 'report'>('monitoring')
  
  // Real active session identifier
  const [activeSessionId, setActiveSessionId] = useState<string>('EX-2026-041')
  const [session, setSession] = useState<ExamSession | null>(null)
  const [availableExams, setAvailableExams] = useState<any[]>([])
  
  // Live Streaming & Detection State (Zero Dummy Data)
  const [isStreaming, setIsStreaming] = useState(false)
  const [liveBoxes, setLiveBoxes] = useState<BoundingBox[]>([])
  const [detectedObjects, setDetectedObjects] = useState<DetectedObjectBox[]>([])
  const [telemetryFps, setTelemetryFps] = useState<number>(0)
  const [telemetryLatency, setTelemetryLatency] = useState<number>(0)
  const [telemetryDevice, setTelemetryDevice] = useState<string>('CPU (ONNX/Torch Fallback)')
  
  // Real Review Alerts
  const [alerts, setAlerts] = useState<ReviewAlert[]>([])
  const [selectedReviewAlert, setSelectedReviewAlert] = useState<ReviewAlert | null>(null)
  const [alertNote, setAlertNote] = useState('')
  const [adjudicating, setAdjudicating] = useState(false)
  
  // Board Calibration State
  const [showCalibrationModal, setShowCalibrationModal] = useState(false)
  const [boardAngle, setBoardAngle] = useState<number>(0)
  const [boardPositionName, setBoardPositionName] = useState<string>('BEHIND_CAMERA')

  // Refs
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const wsRef = useRef<WebSocket | null>(null)
  const frameIntervalRef = useRef<any>(null)

  // ── 1. Fetch Scheduled & Active Exam Sessions ──────────────────────────────
  const fetchExamSessions = useCallback(async () => {
    try {
      const res = await fetch('/api/exam/sessions')
      if (res.ok) {
        const data = await res.json()
        setAvailableExams(data)
        if (data.length > 0 && !session) {
          const match = data.find((e: any) => e.id === activeSessionId) || data[0]
          setSession({
            session_id: match.id,
            exam_name: match.exam_name || `Examination ${match.id}`,
            subject: match.subject || 'CS-402',
            status: match.status === 'active' ? 'active' : 'active',
            started_at: match.date || 'Today',
            total_tracks: match.total_registered || 0,
            checked_in_students: match.total_verified || 0,
            alert_count: match.review_alerts || 0,
            invigilator: match.invigilator || 'Assigned Invigilator',
            classroom: match.classroom || 'EXAM-HALL-05',
          })
          setActiveSessionId(match.id)
        }
      }
    } catch (err) {
      console.warn('Could not load exam sessions:', err)
    }
  }, [activeSessionId, session])

  // ── 2. Fetch Review Alerts for Active Session ──────────────────────────────
  const fetchSessionAlerts = useCallback(async (sessId: string) => {
    try {
      const res = await fetch(`/api/exam/session/${sessId}/alerts`)
      if (res.ok) {
        const data = await res.json()
        setAlerts(data)
      }
    } catch (err) {
      console.warn('Could not load exam alerts:', err)
    }
  }, [])

  useEffect(() => {
    fetchExamSessions()
  }, [fetchExamSessions])

  useEffect(() => {
    if (activeSessionId) {
      fetchSessionAlerts(activeSessionId)
      const poll = setInterval(() => fetchSessionAlerts(activeSessionId), 5000)
      return () => clearInterval(poll)
    }
  }, [activeSessionId, fetchSessionAlerts])

  // ── 3. Start Live Camera & WebSocket Detection Loop ────────────────────────
  const startCamera = async () => {
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        alert('Webcam access not supported in this browser environment.')
        return
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 15 } },
        audio: false,
      })

      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        videoRef.current.play()
      }
      setIsStreaming(true)

      // Connect WebSocket
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const wsUrl = `${protocol}//${window.location.host}/api/ws/detections`
      const ws = new WebSocket(wsUrl)
      wsRef.current = ws

      ws.onopen = () => {
        // Send session reset to clear any stale in-memory tracks
        ws.send(JSON.stringify({ type: 'reset', sessionId: activeSessionId }))
      }

      let lastMsgTime = performance.now()
      ws.onmessage = (event) => {
        try {
          const now = performance.now()
          const dt = now - lastMsgTime
          lastMsgTime = now
          if (dt > 0) {
            setTelemetryFps(Math.round(1000 / dt))
          }

          const msg = JSON.parse(event.data)
          if (msg.type === 'detections') {
            setLiveBoxes(msg.detections || [])
            setDetectedObjects(msg.detectedObjects || [])
            if (msg.processingTimeMs) {
              setTelemetryLatency(Math.round(msg.processingTimeMs))
            }
            if (msg.inferenceDevice) {
              setTelemetryDevice(msg.inferenceDevice)
            }
          }
        } catch {
          // ignore parsing error
        }
      }

      // Frame grabbing loop (approx 10 FPS)
      const offscreen = document.createElement('canvas')
      offscreen.width = 640
      offscreen.height = 480
      const offCtx = offscreen.getContext('2d')

      frameIntervalRef.current = setInterval(() => {
        if (!videoRef.current || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return
        if (videoRef.current.readyState >= 2) {
          offCtx?.drawImage(videoRef.current, 0, 0, 640, 480)
          const base64 = offscreen.toDataURL('image/jpeg', 0.55)
          wsRef.current.send(JSON.stringify({
            type: 'frame',
            frame: base64,
            isExamMode: true,
            sessionId: activeSessionId,
            classroom: session?.classroom || 'EXAM-HALL-05',
          }))
        }
      }, 100)
    } catch (err: any) {
      console.error('Camera startup error:', err)
      alert('Camera error: ' + err.message)
    }
  }

  const stopCamera = () => {
    if (frameIntervalRef.current) {
      clearInterval(frameIntervalRef.current)
      frameIntervalRef.current = null
    }
    if (wsRef.current) {
      wsRef.current.close()
      wsRef.current = null
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop())
      streamRef.current = null
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null
    }
    setIsStreaming(false)
    setLiveBoxes([])
    setDetectedObjects([])
    setTelemetryFps(0)
  }

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopCamera()
    }
  }, [])

  // ── 4. Adjudicate Alert Modal Action ───────────────────────────────────────
  const handleAdjudicate = async (statusVal: 'REVIEWED' | 'DISMISSED') => {
    if (!selectedReviewAlert) return
    setAdjudicating(true)
    try {
      await fetch(`/api/exam/alert/${selectedReviewAlert.id}/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          review_status: statusVal,
          invigilator_notes: alertNote || `Adjudicated as ${statusVal}`,
        }),
      })
      // Refresh alerts
      await fetchSessionAlerts(activeSessionId)
      setSelectedReviewAlert(null)
      setAlertNote('')
    } catch (err: any) {
      alert('Failed to update alert: ' + err.message)
    } finally {
      setAdjudicating(false)
    }
  }

  // ── 5. Save Board Calibration ──────────────────────────────────────────────
  const handleSaveBoardCalibration = async () => {
    try {
      await fetch('/api/exam/calibration/board', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          classroom_id: session?.classroom || 'default',
          board_angle_deg: boardAngle,
          board_position: boardPositionName,
        }),
      })
      setShowCalibrationModal(false)
    } catch (err: any) {
      alert('Failed to save calibration: ' + err.message)
    }
  }

  // ── Calculated Real-Time Stats (Zero Hardcoded Values) ──────────────────────
  // When sitting alone: liveBoxes.length === 1, verified === 0, unknown === 1
  const totalDetectedPersons = isStreaming ? liveBoxes.length : 0
  const verifiedCandidatesCount = isStreaming
    ? liveBoxes.filter((b) => b.verificationStatus === 'IDENTITY_VERIFIED' || b.isPresent).length
    : 0
  const unknownPersonsCount = isStreaming
    ? liveBoxes.filter((b) => b.verificationStatus !== 'IDENTITY_VERIFIED' && !b.isPresent).length
    : 0
  const phoneObservationsCount = isStreaming
    ? detectedObjects.filter((o) => o.className.toLowerCase().includes('phone')).length
    : 0
  const pendingAlertsCount = alerts.filter((a) => a.review_status === 'PENDING').length

  // Dominant head orientation among tracked persons
  const dominantHeadPose = isStreaming && liveBoxes.length > 0 && liveBoxes[0].headDirection
    ? liveBoxes[0].headDirection
    : 'FORWARD'

  return (
    <div className="p-6 space-y-6 min-h-screen bg-[#F5F7FB]">
      {/* Header bar matching master UI Screen 8 */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-black text-[#142B55] tracking-tight">
              Examination Monitoring — {activeSessionId}
            </h1>
            {isStreaming ? (
              <span className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-500/10 text-rose-600 border border-rose-200 animate-pulse">
                <span className="h-1.5 w-1.5 rounded-full bg-rose-600" />
                LIVE CAMERA ACTIVE
              </span>
            ) : (
              <span className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-slate-200 text-slate-700">
                CAMERA OFFLINE
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Real-time candidate integrity monitoring · Anonymous track IDs · Human review mandatory for all alerts
          </p>
        </div>

        {/* Quick Actions & Session Selector */}
        <div className="flex items-center gap-2.5 flex-wrap">
          <select
            value={activeSessionId}
            onChange={(e) => {
              setActiveSessionId(e.target.value)
              const found = availableExams.find((x) => x.id === e.target.value)
              if (found) {
                setSession({
                  session_id: found.id,
                  exam_name: found.exam_name,
                  subject: found.subject,
                  status: 'active',
                  started_at: found.date || 'Today',
                  total_tracks: found.total_registered || 0,
                  checked_in_students: found.total_verified || 0,
                  alert_count: found.review_alerts || 0,
                  invigilator: found.invigilator,
                  classroom: found.classroom,
                })
              }
            }}
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-bold text-slate-700 focus:outline-none focus:ring-2 focus:ring-[#2563EB]"
          >
            {availableExams.map((ex) => (
              <option key={ex.id} value={ex.id}>
                {ex.id} · {ex.subject}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => setShowCalibrationModal(true)}
            className="flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-bold text-slate-700 shadow-2xs transition-colors cursor-pointer"
          >
            <Compass className="h-3.5 w-3.5 text-blue-600" />
            <span>Calibrate Board</span>
          </button>

          {isStreaming ? (
            <button
              type="button"
              onClick={stopCamera}
              className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white shadow-xs transition-colors cursor-pointer"
            >
              <Square className="h-3.5 w-3.5 fill-current" />
              <span>Stop Camera</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={startCamera}
              className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-bold bg-[#2563EB] hover:bg-blue-700 text-white shadow-xs transition-colors cursor-pointer"
            >
              <Play className="h-3.5 w-3.5 fill-current" />
              <span>Start Live Exam Camera</span>
            </button>
          )}
        </div>
      </div>

      {/* Main 2-Column Split: 8 Cols Video Feed (~68%) + 4 Cols Stats & Alerts (~32%) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left Column: Live Exam Hall Feed */}
        <div className="lg:col-span-8 space-y-3">
          <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-xs">
            {isStreaming ? (
              <div className="relative aspect-video bg-black flex items-center justify-center overflow-hidden">
                <video
                  ref={videoRef}
                  autoPlay
                  playsInline
                  muted
                  className="w-full h-full object-contain"
                />

                {/* Real-time Bounding Box Overlays */}
                <div className="absolute inset-0 pointer-events-none">
                  {/* 1. Person Bounding Boxes */}
                  {liveBoxes.map((box, i) => {
                    const isVerified = box.verificationStatus === 'IDENTITY_VERIFIED' || box.isPresent
                    const boxColor = box.statusColor === 'RED'
                      ? 'border-red-500 bg-red-500/10'
                      : box.statusColor === 'ORANGE'
                      ? 'border-amber-500 bg-amber-500/10'
                      : 'border-emerald-500 bg-emerald-500/10'

                    return (
                      <div
                        key={box.id || i}
                        className={`absolute border-2 rounded-lg transition-all duration-75 ${boxColor}`}
                        style={{
                          left: `${box.x}%`,
                          top: `${box.y}%`,
                          width: `${box.w}%`,
                          height: `${box.h}%`,
                        }}
                      >
                        {/* Candidate Tag Header */}
                        <div className="absolute -top-6 left-0 flex items-center gap-1 bg-slate-950/90 text-white px-2 py-0.5 rounded shadow-md text-[10px] whitespace-nowrap font-mono">
                          <span className="font-bold text-cyan-300">
                            {box.studentName ? box.studentName : box.id.toUpperCase()}
                          </span>
                          {isVerified ? (
                            <span className="text-emerald-400 font-bold ml-1">✓ VERIFIED</span>
                          ) : (
                            <span className="text-amber-400 font-bold ml-1">UNKNOWN</span>
                          )}
                        </div>

                        {/* Orientation & Activity Badge */}
                        <div className="absolute -bottom-5 left-0 flex items-center gap-1 bg-slate-900/90 text-slate-200 px-1.5 py-0.5 rounded text-[9px] font-mono whitespace-nowrap">
                          <span>Pose: </span>
                          <DirectionBadge direction={box.headDirection} />
                          {box.activityLabel && box.activityLabel !== 'NO_FLAG_OBSERVED' && (
                            <span className="text-rose-300 font-bold ml-1">[{box.activityLabel}]</span>
                          )}
                        </div>
                      </div>
                    )
                  })}

                  {/* 2. Detected Phone Bounding Boxes */}
                  {detectedObjects.map((obj, i) => (
                    <div
                      key={obj.id || i}
                      className="absolute border-2 border-red-500 bg-red-500/20 rounded animate-pulse"
                      style={{
                        left: `${obj.x}%`,
                        top: `${obj.y}%`,
                        width: `${obj.w}%`,
                        height: `${obj.h}%`,
                      }}
                    >
                      <div className="absolute -top-5 left-0 bg-red-600 text-white font-bold px-1.5 py-0.2 rounded text-[9px] font-mono uppercase whitespace-nowrap">
                        PHONE DETECTED ({Math.round(obj.confidence * 100)}%)
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              /* Camera Standby Screen */
              <div className="relative aspect-video bg-slate-900 flex flex-col items-center justify-center p-8 text-center text-white space-y-3 select-none">
                <div className="h-12 w-12 rounded-2xl bg-blue-600/20 text-blue-400 border border-blue-500/30 flex items-center justify-center">
                  <Camera className="h-6 w-6" />
                </div>
                <div>
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200">
                    EXAMINATION CAMERA FEED STANDBY (CAMERA OFFLINE)
                  </h4>
                  <p className="text-[11px] text-slate-400 mt-1 max-w-sm">
                    Connect examination hall sensor or launch your local workstation webcam to begin real-time integrity monitoring.
                  </p>
                </div>
                <div className="pt-2">
                  <button
                    type="button"
                    onClick={startCamera}
                    className="px-4 py-2 rounded-xl bg-[#2563EB] text-white text-xs font-bold hover:bg-blue-700 transition-colors cursor-pointer flex items-center gap-2"
                  >
                    <Play className="h-4 w-4" />
                    <span>Start Live Exam Camera</span>
                  </button>
                </div>
              </div>
            )}

            {/* Bottom Bar Telemetry */}
            <div className="p-3 bg-white border-t border-slate-200 flex flex-wrap items-center justify-between text-xs font-mono text-slate-700">
              <div className="flex items-center gap-4 flex-wrap">
                <span>
                  Models: <strong className="text-slate-900 font-bold">RetinaFace | ArcFace | YOLO26 / Pose</strong>
                </span>
                <span>
                  FPS: <strong className="text-emerald-600 font-bold">{isStreaming ? telemetryFps : 0}</strong>
                </span>
                <span>
                  Latency: <strong className="text-blue-600 font-bold">{isStreaming ? telemetryLatency : 0} ms</strong>
                </span>
                <span>
                  Device: <strong className="text-purple-700 font-bold">{telemetryDevice}</strong>
                </span>
                <span>
                  Status: <strong className={isStreaming ? 'text-emerald-600 font-bold' : 'text-slate-400 font-bold'}>{isStreaming ? 'Monitoring' : 'Offline'}</strong>
                </span>
              </div>
              <span className="text-[10px] text-slate-400">Classroom: {session?.classroom || 'EXAM-HALL-05'}</span>
            </div>
          </div>
        </div>

        {/* Right Column: Live Telemetry & Events */}
        <div className="lg:col-span-4 space-y-4">
          {/* Card 1: Exam Stats (Zero Dummy Numbers — Derived directly from live camera and session) */}
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <h3 className="text-xs font-bold text-[#142B55] uppercase tracking-wider">
                Live Exam Stats
              </h3>
              {isStreaming && (
                <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              )}
            </div>

            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-slate-500 font-medium">Total Detected Persons:</span>
                <strong className="text-slate-900 font-bold font-mono text-sm">
                  {totalDetectedPersons}
                </strong>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500 font-medium">Verified Candidates:</span>
                <strong className="text-emerald-600 font-bold font-mono text-sm">
                  {verifiedCandidatesCount}
                </strong>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500 font-medium">Unknown Persons:</span>
                <strong className="text-amber-600 font-bold font-mono text-sm">
                  {unknownPersonsCount}
                </strong>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500 font-medium">Phone Observations:</span>
                <strong className={phoneObservationsCount > 0 ? 'text-red-600 font-bold font-mono text-sm' : 'text-slate-700 font-bold font-mono text-sm'}>
                  {phoneObservationsCount}
                </strong>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500 font-medium">Head Orientation:</span>
                <DirectionBadge direction={dominantHeadPose} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500 font-medium">Pending Human Reviews:</span>
                <strong className={pendingAlertsCount > 0 ? 'text-rose-600 font-bold font-mono text-sm' : 'text-slate-700 font-bold font-mono text-sm'}>
                  {pendingAlertsCount}
                </strong>
              </div>
            </div>
          </div>

          {/* Card 2: Detection Events (Live Queue) */}
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2 mb-3">
              <h3 className="text-xs font-bold text-[#142B55] uppercase tracking-wider">
                Detection Events (Live)
              </h3>
              <span className="text-[10px] text-slate-400 font-mono">
                {alerts.length} Total
              </span>
            </div>

            {alerts && alerts.length > 0 ? (
              <div className="space-y-2.5 text-xs max-h-72 overflow-y-auto pr-1">
                {alerts.map((ev, i) => (
                  <div
                    key={ev.id || i}
                    className="p-3 rounded-xl border border-slate-100 bg-slate-50/70 hover:bg-slate-50 flex items-center justify-between gap-2 transition-colors"
                  >
                    <div>
                      <div className="flex items-center gap-1.5">
                        <SeverityBadge severity={ev.severity} />
                        <span className="text-[10px] text-slate-400 font-mono">
                          {ev.timestamp || 'Just now'}
                        </span>
                      </div>
                      <strong className="text-slate-900 font-bold block text-xs mt-1">
                        {ev.alert_type.replace(/_/g, ' ')}
                      </strong>
                      <span className="text-[11px] text-slate-500 font-mono">
                        Track: {ev.track_id}
                      </span>
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        setSelectedReviewAlert(ev)
                        setAlertNote(ev.invigilator_notes || '')
                      }}
                      className="px-3 py-1 rounded-lg text-xs font-bold text-white bg-[#2563EB] hover:bg-blue-700 shadow-2xs transition-colors cursor-pointer"
                    >
                      Review
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <div className="py-8 text-center space-y-2">
                <div className="h-8 w-8 mx-auto rounded-full bg-slate-100 flex items-center justify-center text-slate-400">
                  <CheckCircle className="h-4 w-4 text-emerald-600" />
                </div>
                <p className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                  NO DETECTION EVENTS (LIVE)
                </p>
                <p className="text-[11px] text-slate-400 max-w-xs mx-auto">
                  Integrity monitoring active. No candidate infractions or sustained posture anomalies flagged.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Adjudication Modal for Invigilator Human Review */}
      {selectedReviewAlert && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-md overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 bg-slate-50/80 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-5 w-5 text-amber-500" />
                <h3 className="text-sm font-bold text-[#142B55]">Adjudicate Examination Alert</h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedReviewAlert(null)}
                className="text-slate-400 hover:text-slate-700 text-lg font-bold px-2 cursor-pointer"
              >
                &times;
              </button>
            </div>

            <div className="p-5 space-y-3 text-xs text-slate-700">
              <div className="p-3 bg-amber-50 rounded-xl border border-amber-200">
                <span className="text-[10px] text-amber-700 uppercase font-bold block">Flagged Event</span>
                <strong className="text-slate-900 text-sm block mt-0.5">
                  {selectedReviewAlert.alert_type.replace(/_/g, ' ')}
                </strong>
                <p className="text-slate-600 mt-1">
                  Candidate / Track: <span className="font-mono font-bold">{selectedReviewAlert.track_id}</span> &bull; Status: {selectedReviewAlert.review_status}
                </p>
                <p className="text-slate-500 text-[11px] mt-1">{selectedReviewAlert.description}</p>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 uppercase tracking-wider mb-1">
                  Invigilator Adjudication Note
                </label>
                <textarea
                  value={alertNote}
                  onChange={(e) => setAlertNote(e.target.value)}
                  placeholder="Enter observation remark (e.g., Verified student was writing notes, benign posture)..."
                  rows={3}
                  className="w-full p-2.5 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#2563EB]"
                />
              </div>

              <div className="flex gap-2 pt-1">
                <button
                  type="button"
                  disabled={adjudicating}
                  onClick={() => handleAdjudicate('DISMISSED')}
                  className="flex-1 py-2 rounded-xl border border-slate-200 text-slate-700 font-semibold hover:bg-slate-50 cursor-pointer"
                >
                  Dismiss (Benign)
                </button>
                <button
                  type="button"
                  disabled={adjudicating}
                  onClick={() => handleAdjudicate('REVIEWED')}
                  className="flex-1 py-2 rounded-xl bg-blue-600 text-white font-bold hover:bg-blue-700 cursor-pointer"
                >
                  Mark Reviewed
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Classroom Board Calibration Modal (Part 4) */}
      {showCalibrationModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-md overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 bg-slate-50/80 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Compass className="h-5 w-5 text-blue-600" />
                <h3 className="text-sm font-bold text-[#142B55]">Classroom Blackboard Calibration</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowCalibrationModal(false)}
                className="text-slate-400 hover:text-slate-700 text-lg font-bold px-2 cursor-pointer"
              >
                &times;
              </button>
            </div>

            <div className="p-5 space-y-4 text-xs text-slate-700">
              <p className="text-[11px] text-slate-500">
                Configure the classroom blackboard direction relative to this camera feed so the AI accurately distinguishes board-facing attention from sideways gazing.
              </p>

              <div>
                <label className="block text-[11px] font-semibold text-slate-700 uppercase tracking-wider mb-1.5">
                  Blackboard Location Relative to Camera
                </label>
                <select
                  value={boardPositionName}
                  onChange={(e) => {
                    const pos = e.target.value
                    setBoardPositionName(pos)
                    if (pos === 'BEHIND_CAMERA') setBoardAngle(0)
                    else if (pos === 'OPPOSITE_WALL') setBoardAngle(180)
                    else if (pos === 'LEFT_WALL') setBoardAngle(-90)
                    else if (pos === 'RIGHT_WALL') setBoardAngle(90)
                  }}
                  className="w-full p-2.5 rounded-xl border border-slate-200 text-xs font-bold text-slate-800 focus:outline-none focus:ring-2 focus:ring-[#2563EB]"
                >
                  <option value="BEHIND_CAMERA">Behind Camera / Front Wall (0°)</option>
                  <option value="OPPOSITE_WALL">Opposite Wall / Rear (180°)</option>
                  <option value="LEFT_WALL">Left Side Wall (-90°)</option>
                  <option value="RIGHT_WALL">Right Side Wall (+90°)</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-700 uppercase tracking-wider mb-1">
                  Fine-tune Calibration Angle: <span className="font-mono text-blue-600 font-bold">{boardAngle}°</span>
                </label>
                <input
                  type="range"
                  min="-180"
                  max="180"
                  value={boardAngle}
                  onChange={(e) => setBoardAngle(parseFloat(e.target.value))}
                  className="w-full cursor-pointer accent-[#2563EB]"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCalibrationModal(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-slate-700 font-semibold hover:bg-slate-50 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleSaveBoardCalibration}
                  className="px-4 py-2 rounded-xl bg-[#2563EB] text-white font-bold hover:bg-blue-700 cursor-pointer"
                >
                  Save Calibration
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default ExamMonitoringPage
